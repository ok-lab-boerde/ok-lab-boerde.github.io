"""Wegezeiten je Zensus-Zelle zu allen Einrichtungen und Ortsmitten, berechnet mit einem lokalen MOTIS.

Schreibt was-waere-wenn/<slug>/zeiten.json (Format siehe README, Abschnitt Wegezeiten).
Nur Standardbibliothek. Der MOTIS-Server muss laufen (region.MOTIS_URL).

  python scripts/simulator/zeiten.py                  # fuss, rad, auto
  python scripts/simulator/zeiten.py --nur-oev        # Bus und Bahn, ergänzt zeiten.json
  python scripts/simulator/zeiten.py --nur-oev --ohne-linie <route_id>   # Szenario ohne Linie
  python scripts/simulator/zeiten.py --limit 10       # Probelauf, schreibt nichts nach zeiten.json

Der Fortschritt liegt in .cache/zeiten-<name>.json; ein abgebrochener Lauf setzt dort fort.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import region

MOTIS_URL = os.environ.get("MOTIS_URL", region.MOTIS_URL)  # überschreibbar, z. B. für einen zweiten Server

HOCHSTZEIT_MIN = 90
MATCHING_M = 250  # Zelle/Einrichtung darf bis 250 m vom Straßennetz entfernt liegen
MODUS_MOTIS = {"fuss": "WALK", "rad": "BIKE", "auto": "CAR"}

WURZEL = Path(__file__).resolve().parent.parent.parent
DATEN = WURZEL / "was-waere-wenn" / region.GEMEINDE_SLUG
CACHE = Path(__file__).resolve().parent / ".cache"


# ---------- reine Funktionen (getestet) ----------

def runde(minuten: float) -> int:
    """Auf ganze Minuten runden (0,5 auf, nicht banker's rounding)."""
    return int(math.floor(minuten + 0.5))


def top_k(zeiten: list, k: int) -> list:
    """zeiten: [(idx, minuten|None)] -> flache Liste [idx, min, idx, min, ...].

    Aufsteigend nach Minuten, bei Gleichstand nach idx. None und alles über der Höchstzeit entfällt.
    """
    gueltig = [(m, i) for i, m in zeiten if m is not None and runde(m) <= HOCHSTZEIT_MIN]
    gueltig.sort()
    flach = []
    for m, i in gueltig[:k]:
        flach += [i, runde(m)]
    return flach


def ort_param(lon: float, lat: float) -> str:
    return f"{lat};{lon}"


def minuten_aus_antwort(antwort, erwartet: int | None = None, wo: str = "") -> list:
    """one-to-many: [{duration: s} | {}] -> Minuten oder None, Reihenfolge wie `many`.

    Prüft Typ und Länge (erwartet) und nennt bei Abweichung `wo` (Zelle und Modus) in der Meldung.
    """
    if not isinstance(antwort, list):
        raise RuntimeError(f"MOTIS-Antwort ist keine Liste ({wo}): {str(antwort)[:200]}")
    if erwartet is not None and len(antwort) != erwartet:
        raise RuntimeError(f"MOTIS-Antwort hat {len(antwort)} statt {erwartet} Einträge ({wo})")
    return [a["duration"] / 60 if a and a.get("duration") is not None else None for a in antwort]


def minuten_aus_oev(antwort: dict, n: int, wo: str = "") -> list:
    """one-to-many-intermodal: Minimum aus Straße (street_durations) und Fahrplan (transit_durations).

    Beide Listen müssen genau n Einträge haben (ein Eintrag je Ziel), sonst Fehler mit `wo`.
    """
    if not isinstance(antwort, dict):
        raise RuntimeError(f"MOTIS-Antwort ist kein Objekt ({wo}): {str(antwort)[:200]}")
    strasse = antwort.get("street_durations")
    transit = antwort.get("transit_durations")
    for name, liste in (("street_durations", strasse), ("transit_durations", transit)):
        if not isinstance(liste, list) or len(liste) != n:
            laenge = len(liste) if isinstance(liste, list) else "keine Liste"
            raise RuntimeError(f"MOTIS-Antwort: {name} hat {laenge} statt {n} Einträge ({wo})")
    aus = []
    for i in range(n):
        werte = []
        if i < len(strasse) and strasse[i] and strasse[i].get("duration") is not None:
            werte.append(strasse[i]["duration"])
        if i < len(transit):
            werte += [t["duration"] for t in transit[i] if t and t.get("duration") is not None]
        aus.append(min(werte) / 60 if werte else None)
    return aus


def zeile(minuten: list, kat_idx: dict, n_einr: int, k: int) -> dict:
    """Eine Zelle: minuten = Zeiten zu den Einrichtungen (global indiziert), danach zu den Ortsmitten."""
    aus = {kat: top_k([(i, minuten[i]) for i in idx], k) for kat, idx in kat_idx.items()}
    aus["ortsmitte"] = [None if m is None or runde(m) > HOCHSTZEIT_MIN else runde(m) for m in minuten[n_einr:]]
    return aus


def niedrige_prioritaet() -> None:
    """Unter Windows mit Priorität „Unter normal“ laufen, damit der Rechner bedienbar bleibt."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)


# ---------- MOTIS ----------

def _post(pfad: str, koerper: dict) -> dict | list:
    return _anfrage(urllib.request.Request(
        MOTIS_URL + pfad, json.dumps(koerper).encode(), {"Content-Type": "application/json"}))


def _get(pfad: str, params: dict):
    from urllib.parse import urlencode
    return _anfrage(urllib.request.Request(MOTIS_URL + pfad + "?" + urlencode(params)))


def _anfrage(req, versuche: int = 4):
    for v in range(versuche):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.load(r)
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code < 500:
                raise RuntimeError(f"MOTIS lehnt die Abfrage ab: {e.code} {e.read()[:300]!r}") from e
            if v == versuche - 1:
                raise
            time.sleep(2 * (v + 1))


def abfrage_strasse(modus: str, zelle: tuple, ziele: list, zellen_nr: int | str = "?") -> list:
    """Zeiten (Minuten|None) von der Zelle zu allen Zielen für fuss/rad/auto."""
    antwort = _post("/api/v1/one-to-many", {
        "one": ort_param(*zelle), "many": [ort_param(*z) for z in ziele], "mode": MODUS_MOTIS[modus],
        "max": HOCHSTZEIT_MIN * 60, "maxMatchingDistance": MATCHING_M, "arriveBy": False})
    return minuten_aus_antwort(antwort, len(ziele), f"Zelle {zellen_nr}, Modus {modus}")


OEV_BATCH = 280  # Ziele je GET-Abfrage: die Adresszeile verträgt etwa 8.000 Zeichen (400 Ziele scheitern)


def ort_param_kurz(lon: float, lat: float) -> str:
    """Wie ort_param, aber auf 5 Nachkommastellen (rund 1 m), damit mehr Ziele in die Adresszeile passen."""
    return f"{lat:.5f};{lon:.5f}"


def abfrage_oev(zelle: tuple, ziele: list, zellen_nr: int | str = "?") -> list:
    """Bus und Bahn: Minuten (oder None) von der Zelle zu allen Zielen.

    Der Endpunkt /api/experimental/one-to-many-intermodal kennt nur GET; die Ziele gehen deshalb in
    Stapeln von OEV_BATCH. Die Antwort jedes Stapels wird auf Länge geprüft.
    """
    aus: list = []
    for start in range(0, len(ziele), OEV_BATCH):
        stapel = ziele[start:start + OEV_BATCH]
        antwort = _get("/api/experimental/one-to-many-intermodal", {
            "one": ort_param_kurz(*zelle), "many": ",".join(ort_param_kurz(*z) for z in stapel),
            "time": region.OEV_ABFAHRT, "arriveBy": "false", "maxTravelTime": HOCHSTZEIT_MIN,
            "maxMatchingDistance": MATCHING_M, "preTransitModes": "WALK", "postTransitModes": "WALK",
            "directMode": "WALK"})
        aus += minuten_aus_oev(antwort, len(stapel), f"Zelle {zellen_nr}, Modus oev, Ziele ab {start}")
    return aus


# ---------- Lauf ----------

def eingabe_hash() -> str:
    h = hashlib.sha256()
    for n in ("zellen.json", "einrichtungen.json"):
        h.update((DATEN / n).read_bytes())
    return h.hexdigest()[:16]


def lade_eingaben():
    z = json.loads((DATEN / "zellen.json").read_text(encoding="utf-8"))
    e = json.loads((DATEN / "einrichtungen.json").read_text(encoding="utf-8"))
    return z, e


def rechne_modus(modus: str, zellen: dict, einr: dict, cache_pfad: Path, limit: int | None, arbeiter: int) -> list:
    """Gibt je Zelle ein Dict {kat: top_k, ortsmitte: [...]} zurück; setzt aus dem Cache fort."""
    liste = einr["einrichtungen"]
    ziele = [(e["lon"], e["lat"]) for e in liste] + [(o["lon"], o["lat"]) for o in zellen["ortsteile"]]
    kat_idx = {k: [i for i, e in enumerate(liste) if e["kat"] == k] for k in region.KATEGORIEN}
    schluessel = {"zellen": len(zellen["zellen"]), "einrichtungen": len(liste), "stand": einr.get("stand"),
                  "abfahrt": region.OEV_ABFAHRT if modus == "oev" else None}
    eingabe = eingabe_hash()
    fertig: dict[str, dict] = {}
    if cache_pfad.exists():
        c = json.loads(cache_pfad.read_text(encoding="utf-8"))
        # Alter Cache ohne "eingabe" (vor dem Hash) wird einmalig übernommen und dann mit Hash gespeichert.
        if c.get("schluessel") == schluessel and c.get("eingabe", eingabe) == eingabe:
            fertig = c["zeilen"]
        else:
            print(f"  Cache {cache_pfad.name} passt nicht zu den Eingaben und wird verworfen")
    todo = [i for i in range(len(zellen["zellen"][:limit])) if str(i) not in fertig]
    print(f"{modus}: {len(fertig)} aus dem Cache, {len(todo)} zu rechnen")

    def einzel(i: int):
        zl = zellen["zellen"][i]
        pos = (zl[0], zl[1])
        m = abfrage_oev(pos, ziele, i) if modus == "oev" else abfrage_strasse(modus, pos, ziele, i)
        return i, zeile(m, kat_idx, len(liste), region.TOP_K)

    def sichern():
        cache_pfad.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache_pfad.with_suffix(".tmp")
        tmp.write_text(json.dumps({"schluessel": schluessel, "eingabe": eingabe, "zeilen": fertig}), encoding="utf-8")
        tmp.replace(cache_pfad)

    t0 = time.time()
    try:
        with ThreadPoolExecutor(arbeiter) as pool:
            futures = [pool.submit(einzel, i) for i in todo]
            try:
                for n, f in enumerate(as_completed(futures), 1):
                    i, z = f.result()
                    fertig[str(i)] = z
                    if n % 20 == 0:
                        sichern()
                        print(f"  {modus}: {n}/{len(todo)} nach {time.time() - t0:.0f} s", flush=True)
            except BaseException:
                for f in futures:
                    f.cancel()
                raise
    finally:
        if todo:
            sichern()  # auch nach Abbruch: fertige Zellen nicht verlieren
    return [fertig[str(i)] for i in range(len(zellen["zellen"][:limit]))]


def in_ausgabe(zeilen: list) -> dict:
    """Je Zelle ein Dict -> {kat: [liste je Zelle], ortsmitte: [...]}."""
    return {k: [z[k] for z in zeilen] for k in region.KATEGORIEN + ["ortsmitte"]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modi", default="fuss,rad,auto", help="Kommaliste aus fuss, rad, oev, auto")
    ap.add_argument("--nur-oev", action="store_true", help="nur Bus und Bahn rechnen und in zeiten.json ergänzen")
    ap.add_argument("--ohne-linie", metavar="ROUTE_ID", help="Szenario ohne Linie (MOTIS muss mit dem GTFS ohne diese Linie laufen)")
    ap.add_argument("--limit", type=int, help="nur die ersten N Zellen (Probelauf, schreibt keine Ausgabe)")
    ap.add_argument("--parallel", type=int, default=2, help="parallele Abfragen (Standard 2, schont den Rechner)")
    args = ap.parse_args()
    niedrige_prioritaet()

    modi = ["oev"] if (args.nur_oev or args.ohne_linie) else [m.strip() for m in args.modi.split(",") if m.strip()]
    for m in modi:
        if m not in region.MODI:
            ap.error(f"unbekannter Modus: {m}")
    zellen, einr = lade_eingaben()
    name = f"ohne-{args.ohne_linie}" if args.ohne_linie else "alle"

    ergebnis = {}
    for m in modi:
        zeilen = rechne_modus(m, zellen, einr, CACHE / f"zeiten-{name}-{m}.json", args.limit, args.parallel)
        ergebnis[m] = in_ausgabe(zeilen)
    if args.limit:
        print(f"Probelauf mit {args.limit} Zellen, nichts geschrieben.")
        return 0

    stand = date.today().isoformat()
    if args.ohne_linie:
        ziel = DATEN / "ohne-linie" / f"{args.ohne_linie}.json"
        ziel.parent.mkdir(parents=True, exist_ok=True)
        inhalt = {"stand": stand, "abfahrt": region.OEV_ABFAHRT, "k": region.TOP_K, "route_id": args.ohne_linie,
                  "modi": ergebnis}
    else:
        ziel = DATEN / "zeiten.json"
        inhalt = {"stand": stand, "abfahrt": region.OEV_ABFAHRT, "k": region.TOP_K, "modi": {}}
        if ziel.exists():  # bereits berechnete andere Modi behalten
            inhalt["modi"] = json.loads(ziel.read_text(encoding="utf-8")).get("modi", {})
        inhalt["modi"].update(ergebnis)
        inhalt["modi"] = {m: inhalt["modi"][m] for m in region.MODI if m in inhalt["modi"]}
    ziel.write_text(json.dumps(inhalt, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{ziel} geschrieben, {ziel.stat().st_size / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
