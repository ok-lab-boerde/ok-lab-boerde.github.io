"""Einrichtungen aus OpenStreetMap für den Simulator der Gemeinde Niedere Börde.

Fragt per Overpass alle Hausarztpraxen, Apotheken, Lebensmittelgeschäfte, Grundschulen und Kitas
in der Gemeinde und im Umkreis von PUFFER_KM um die Gemeindegrenze ab, vergibt Bezeichnungen
„<Art> <Ort>“ (ohne Namen) und schreibt
- `was-waere-wenn/niedere-boerde/einrichtungen.json` (öffentlich, ohne Namen),
- die private Prüfliste `docs/auftraege/simulator-einrichtungen.md` im Hauptordner (nie committen).

Aufruf im Repo-Wurzelordner: python scripts/simulator/einrichtungen.py [--neu] [--pruefliste PFAD]
Die Overpass-Antwort liegt in scripts/simulator/.cache/ (nicht im Repo). Ohne --neu wird sie wiederverwendet.
Nur Standardbibliothek. Quelle: © OpenStreetMap-Mitwirkende (ODbL).
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

HIER = Path(__file__).resolve().parent
ROOT = HIER.parent.parent
sys.path.insert(0, str(HIER))
sys.path.insert(0, str(ROOT / "scripts" / "orte"))

import geo  # scripts/orte/geo.py, nicht kopiert
import region
from build import schulstufe  # scripts/orte/build.py
from zensus import gemeinde_laden  # Gemeindegrenze aus dem VG250-Cache

CACHE = HIER / ".cache"
ROHDATEI = CACHE / "overpass_einrichtungen.json"
AUSGABE = ROOT / "was-waere-wenn" / region.GEMEINDE_SLUG / "einrichtungen.json"
DUBLETTE_M = 50  # gleiche Einrichtung als Punkt und als Fläche liegt näher beieinander als 50 m


def pruefliste_pfad() -> Path:
    """Die private Liste liegt im Hauptordner (docs/auftraege/ ist gitignored), nicht im Worktree.
    Der Hauptordner ist das Elternverzeichnis von `git rev-parse --git-common-dir`."""
    aus = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()
    return Path(aus).parent / "docs" / "auftraege" / "simulator-einrichtungen.md"

# Wie scripts/orte/fetch.py: eigener User-Agent mit Link, mehrere Server, Wiederholung mit Pausen.
UA = {"User-Agent": "ok-lab-boerde-simulator/1.0 (+https://oklab-boerde.de/betriebe/ueber-die-daten/)"}
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]

ARTEN = {
    "hausarzt": "Hausarztpraxis",
    "apotheke": "Apotheke",
    "lebensmittel": "Lebensmittelgeschäft",
    "grundschule": "Grundschule",
    "kita": "Kita",
}
ARTEN_TITEL = {
    "hausarzt": "Hausarztpraxen",
    "apotheke": "Apotheken",
    "lebensmittel": "Lebensmittelgeschäfte",
    "grundschule": "Grundschulen",
    "kita": "Kitas",
}
ORTS_PLACES = {"village", "town", "suburb", "hamlet", "city"}
OHNE_FACHRICHTUNG_TITEL = "Arztpraxen ohne Fachrichtung (bitte prüfen)"


# ---------------------------------------------------------------- Kategorien
def _ist_arzt(t: dict) -> bool:
    return t.get("amenity") == "doctors" or t.get("healthcare") == "doctor"


def arzt_ohne_fachrichtung(t: dict) -> bool:
    """Arztpraxis ohne jede Angabe `healthcare:speciality` (die Eigentümerin kann sie in OSM ergänzen)."""
    return _ist_arzt(t) and not t.get("healthcare:speciality", "").strip()


def kategorie(t: dict) -> str | None:
    """Kategorie einer Einrichtung aus ihren OSM-Tags oder None."""
    if _ist_arzt(t):
        fach = [f.strip().lower() for f in t.get("healthcare:speciality", "").split(";")]
        return "hausarzt" if "general" in fach else None
    if t.get("amenity") == "pharmacy" or t.get("healthcare") == "pharmacy":
        return "apotheke"
    if t.get("shop") in ("supermarket", "convenience"):
        return "lebensmittel"
    if t.get("amenity") == "school":
        # „beides“ (Grundschule und weiterführend) zählt als Grundschule
        return "grundschule" if schulstufe(t) in ("grundschule", "beides") else None
    if t.get("amenity") == "kindergarten":
        return "kita"
    return None


# ---------------------------------------------------------------- Geometrie
def element_punkt(el: dict) -> tuple[float, float] | None:
    if "lon" in el and "lat" in el:
        return el["lon"], el["lat"]
    c = el.get("center")
    if c and "lon" in c and "lat" in c:
        return c["lon"], c["lat"]
    return None


def _distanz_punkt_strecke_m(lon, lat, a, b) -> float:
    """Abstand eines Punkts zur Strecke a-b in Metern (lokale ebene Näherung, genügt für 25 km)."""
    kx = 111320 * math.cos(math.radians(lat))
    ky = 110540
    px, py = 0.0, 0.0
    ax, ay = (a[0] - lon) * kx, (a[1] - lat) * ky
    bx, by = (b[0] - lon) * kx, (b[1] - lat) * ky
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(ax + t * dx - px, ay + t * dy - py)


def distanz_zur_grenze_m(lon: float, lat: float, polys: list) -> float:
    """0 für Punkte in der Gemeinde, sonst Abstand zur nächsten Grenzstrecke in Metern."""
    if geo.punkt_in_multipolygon(lon, lat, polys):
        return 0.0
    best = math.inf
    for poly in polys:
        for ring in poly:
            for a, b in zip(ring, ring[1:]):
                best = min(best, _distanz_punkt_strecke_m(lon, lat, a, b))
    return best


def bbox_mit_puffer(polys: list, puffer_km: float) -> tuple[float, float, float, float]:
    """(süd, west, nord, ost) der Gemeinde, um den Puffer erweitert (mit 2 % Reserve)."""
    w, s, o, n = geo.bbox(polys)
    dlat = puffer_km / 110.54 * 1.02
    dlon = puffer_km / (111.32 * math.cos(math.radians((s + n) / 2))) * 1.02
    return s - dlat, w - dlon, n + dlat, o + dlon


# ---------------------------------------------------------------- Ort und Bezeichnung
def ort_bestimmen(tags: dict, lon: float, lat: float, orte: list[dict],
                  gemeinde_name: str = region.GEMEINDE_NAME) -> str | None:
    """addr:city, dann addr:suburb; der Gemeindename zählt nicht (zu grob). Sonst der nächste OSM-Ortspunkt."""
    for schluessel in ("addr:city", "addr:suburb"):
        wert = tags.get(schluessel, "").strip()
        if wert and wert.casefold() != gemeinde_name.casefold():
            return wert
    if not orte:
        return None
    return min(orte, key=lambda o: (geo.distanz_m(lon, lat, o["lon"], o["lat"]), o["name"]))["name"]


def _id_sortschluessel(id_: str) -> tuple[int, str]:
    typ, _, nr = id_.partition("/")
    return int(nr), typ


def bezeichnungen(einr: list[dict]) -> list[dict]:
    """Setzt `label`: „<Art> <Ort>“, bei mehreren je Art und Ort „… 1, 2 …“ aufsteigend nach OSM-ID."""
    gruppen: dict[tuple[str, str], list[dict]] = {}
    for x in einr:
        gruppen.setdefault((x["kat"], x["ort"]), []).append(x)
    ergebnis = []
    for (kat, ort), mitglieder in gruppen.items():
        mitglieder = sorted(mitglieder, key=lambda x: _id_sortschluessel(x["id"]))
        for i, x in enumerate(mitglieder, 1):
            label = f"{ARTEN[kat]} {ort}" + (f" {i}" if len(mitglieder) > 1 else "")
            ergebnis.append({**x, "label": label})
    return ergebnis


# ---------------------------------------------------------------- Aufbereiten und Ausgabe
def _name_norm(name: str) -> str:
    return " ".join(name.split()).casefold()


def zusammenfuehren(eintraege: list[dict]) -> tuple[list[dict], list[tuple[dict, dict]]]:
    """Führt Doppelte zusammen: gleiche Kategorie, unter DUBLETTE_M Abstand und gleicher (normalisierter)
    Name oder mindestens einer ohne Name. Behalten wird der Punkt (node), sonst die kleinere OSM-ID.
    Gibt (behaltene, [(behalten, entfallen), ...]) zurück."""
    def rang(x):
        typ, nr = x["id"].split("/")
        return (typ != "node", int(nr), typ)

    behalten: list[dict] = []
    paare: list[tuple[dict, dict]] = []
    for x in sorted(eintraege, key=lambda x: (x["kat"], rang(x))):
        treffer = next((b for b in behalten if b["kat"] == x["kat"]
                        and geo.distanz_m(b["lon"], b["lat"], x["lon"], x["lat"]) < DUBLETTE_M
                        and (not b["name"] or not x["name"] or _name_norm(b["name"]) == _name_norm(x["name"]))), None)
        if treffer is None:
            behalten.append(x)
        else:  # durch die Sortierung hat `treffer` immer den besseren Rang
            paare.append((treffer, x))
    return behalten, paare


def aufbereiten(antwort: dict, gemeinde_polys: list, puffer_km: float = region.PUFFER_KM,
                gemeinde_name: str = region.GEMEINDE_NAME) -> dict:
    """Aus der Overpass-Antwort: Einrichtungen im Umkreis (mit Label), Arztpraxen ohne Fachrichtung, Stand."""
    stand = antwort.get("osm3s", {}).get("timestamp_osm_base", "")[:10]
    orte, roh, ohne = [], [], []
    for el in antwort.get("elements", []):
        t = el.get("tags", {})
        p = element_punkt(el)
        if p is None:
            continue
        if t.get("place") in ORTS_PLACES and t.get("name"):
            orte.append({"name": t["name"], "lon": p[0], "lat": p[1]})
            continue
        kat = kategorie(t)
        ist_ohne = arzt_ohne_fachrichtung(t)
        if kat is None and not ist_ohne:
            continue
        d = distanz_zur_grenze_m(p[0], p[1], gemeinde_polys)
        if d > puffer_km * 1000:
            continue
        eintrag = {"id": f"{el['type']}/{el['id']}", "kat": kat, "lon": round(p[0], 6), "lat": round(p[1], 6),
                   "name": t.get("name", ""), "innen": d == 0.0, "tags": t}
        (roh if kat else ohne).append(eintrag)
    roh, doppelt = zusammenfuehren(roh)
    for x in roh + ohne:
        x["ort"] = ort_bestimmen(x.pop("tags"), x["lon"], x["lat"], orte, gemeinde_name) or "ohne Ortsangabe"
    einrichtungen = sorted(bezeichnungen(roh), key=lambda x: (x["kat"], x["id"]))
    ohne.sort(key=lambda x: (not x["innen"], x["id"]))
    doppelt = [{"kat": b["kat"], "label": next(e["label"] for e in einrichtungen if e["id"] == b["id"]),
                "behalten": b["id"], "entfallen": x["id"], "innen": b["innen"] or x["innen"]} for b, x in doppelt]
    return {"stand": stand, "einrichtungen": einrichtungen, "ohne_fachrichtung": ohne, "doppelt": doppelt}


def export_daten(einr: list[dict], stand: str) -> dict:
    """Öffentliche Daten: nur id, kat, label, lon, lat (kein Name), sortiert nach kat, dann id."""
    felder = ("id", "kat", "label", "lon", "lat")
    liste = sorted(({k: x[k] for k in felder} for x in einr), key=lambda x: (x["kat"], x["id"]))
    return {"stand": stand, "einrichtungen": liste}


def export_text(daten: dict) -> str:
    return json.dumps(daten, ensure_ascii=False, separators=(",", ":")) + "\n"


def _tabelle(zeilen: list[dict]) -> list[str]:
    out = ["| Label | Name aus OSM | Ort | OSM-Link | geprüft |", "|---|---|---|---|---|"]
    for x in zeilen:
        name = (x["name"] or "(ohne Namen)").replace("|", "\\|")
        out.append(f"| {x.get('label', '-')} | {name} | {x['ort']} | https://www.openstreetmap.org/{x['id']} |  |")
    return out


def pruefliste_text(res: dict) -> str:
    einr, ohne = res["einrichtungen"], res["ohne_fachrichtung"]
    z = [
        "# Prüfliste Einrichtungen für den Simulator Niedere Börde",
        "",
        f"OSM-Stand: {res['stand']}. Privat, nicht committen. Quelle: © OpenStreetMap-Mitwirkende (ODbL).",
        "Die öffentliche Datei enthält nur das Label, keine Namen. Bitte je Zeile in OSM prüfen und „geprüft“ ausfüllen.",
        "",
        "## Anzahl je Kategorie",
        "",
        "| Kategorie | in der Gemeinde | im Umkreis (außerhalb) |",
        "|---|---|---|",
    ]
    for kat in region.KATEGORIEN:
        innen = sum(1 for x in einr if x["kat"] == kat and x["innen"])
        aussen = sum(1 for x in einr if x["kat"] == kat and not x["innen"])
        z.append(f"| {ARTEN_TITEL[kat]} | {innen} | {aussen} |")
    z.append(f"| {OHNE_FACHRICHTUNG_TITEL} | {sum(1 for x in ohne if x['innen'])} | {sum(1 for x in ohne if not x['innen'])} |")
    for kat in region.KATEGORIEN:
        sortiert = sorted((x for x in einr if x["kat"] == kat), key=lambda x: (not x["innen"], x["ort"], x["label"]))
        for titel, auswahl in (("in der Gemeinde", [x for x in sortiert if x["innen"]]),
                               ("im Umkreis", [x for x in sortiert if not x["innen"]])):
            z += ["", f"## {ARTEN_TITEL[kat]}, {titel} ({len(auswahl)})", ""]
            z += _tabelle(auswahl)
    z += ["", f"## {OHNE_FACHRICHTUNG_TITEL} ({len(ohne)})", "",
          "Ohne `healthcare:speciality`. Gilt die Praxis als Hausarztpraxis, in OSM `healthcare:speciality=general` "
          "ergänzen. Diese Praxen stehen nicht in `einrichtungen.json`.", ""]
    z += _tabelle([{**x, "label": "-"} for x in ohne])
    dop = res.get("doppelt", [])
    z += ["", f"## Doppelt in OSM (zusammengeführt) ({len(dop)})", "",
          "Dieselbe Einrichtung ist in OSM zweimal erfasst (Punkt und Fläche, unter 50 m, gleicher oder fehlender Name). "
          "In `einrichtungen.json` steht nur die behaltene. Zum Aufräumen in OSM: eine der beiden Erfassungen entfernen "
          "oder zusammenlegen.", "",
          "| Label | Kategorie | behalten | entfallen | in der Gemeinde |", "|---|---|---|---|---|"]
    for d in sorted(dop, key=lambda d: (not d["innen"], d["kat"], d["behalten"])):
        z.append(f"| {d['label']} | {d['kat']} | https://www.openstreetmap.org/{d['behalten']} | "
                 f"https://www.openstreetmap.org/{d['entfallen']} | {'ja' if d['innen'] else 'nein'} |")
    return "\n".join(z) + "\n"


# ---------------------------------------------------------------- Overpass
def abfrage(box: tuple[float, float, float, float]) -> str:
    b = ",".join(f"{v:.5f}" for v in box)
    return f"""[out:json][timeout:300][bbox:{b}];
(
  nwr["amenity"~"^(doctors|pharmacy|school|kindergarten)$"];
  nwr["healthcare"~"^(doctor|pharmacy)$"];
  nwr["shop"~"^(supermarket|convenience)$"];
  node["place"~"^(city|town|village|suburb|hamlet)$"]["name"];
);
out center tags;"""


def overpass_holen(query: str) -> dict:
    body = urllib.parse.urlencode({"data": query}).encode()
    letzter: Exception | None = None
    for endpoint in OVERPASS:
        for versuch in range(4):
            try:
                req = urllib.request.Request(endpoint, data=body, headers=UA)
                with urllib.request.urlopen(req, timeout=300) as resp:
                    parsed = json.loads(resp.read())
                if parsed.get("remark") and "error" in parsed["remark"].lower():
                    raise RuntimeError(parsed["remark"])
                print(f"Overpass: {len(parsed.get('elements', []))} Elemente ({endpoint})", file=sys.stderr)
                return parsed
            except Exception as exc:  # noqa: BLE001
                letzter = exc
                if versuch == 3:  # letzter Versuch dieses Servers: nicht mehr warten
                    print(f"  Overpass: {exc} – Server aufgegeben", file=sys.stderr)
                    break
                warte = 20 * (versuch + 1)
                if getattr(exc, "code", None) == 429:  # zu viele Anfragen: länger warten
                    warte = max(60, warte)
                print(f"  Overpass: {exc} – neuer Versuch in {warte}s", file=sys.stderr)
                time.sleep(warte)
    raise SystemExit(f"Overpass-Abfrage fehlgeschlagen: {letzter}")


def main() -> None:
    args = sys.argv[1:]
    pruefliste = pruefliste_pfad()
    if "--pruefliste" in args:
        pruefliste = Path(args[args.index("--pruefliste") + 1])
    gebiet = gemeinde_laden()
    if "--neu" in args or not ROHDATEI.exists():
        antwort = overpass_holen(abfrage(bbox_mit_puffer(gebiet, region.PUFFER_KM)))
        CACHE.mkdir(parents=True, exist_ok=True)
        ROHDATEI.write_text(json.dumps(antwort, ensure_ascii=False), encoding="utf-8", newline="\n")
    else:
        antwort = json.loads(ROHDATEI.read_text(encoding="utf-8"))
    res = aufbereiten(antwort, gebiet)
    AUSGABE.parent.mkdir(parents=True, exist_ok=True)
    AUSGABE.write_text(export_text(export_daten(res["einrichtungen"], res["stand"])), encoding="utf-8", newline="\n")
    pruefliste.parent.mkdir(parents=True, exist_ok=True)
    pruefliste.write_text(pruefliste_text(res), encoding="utf-8", newline="\n")
    print(f"OSM-Stand: {res['stand']}")
    for kat in region.KATEGORIEN:
        i = sum(1 for x in res["einrichtungen"] if x["kat"] == kat and x["innen"])
        a = sum(1 for x in res["einrichtungen"] if x["kat"] == kat and not x["innen"])
        print(f"  {kat}: Gemeinde {i}, Umkreis {a}")
    print(f"  Arztpraxen ohne Fachrichtung: Gemeinde {sum(1 for x in res['ohne_fachrichtung'] if x['innen'])}, "
          f"Umkreis {sum(1 for x in res['ohne_fachrichtung'] if not x['innen'])}")
    print(f"  zusammengeführte Doppelte: {len(res['doppelt'])} Paare")
    print(f"geschrieben: {AUSGABE} ({AUSGABE.stat().st_size} Bytes), Prüfliste {pruefliste}")


if __name__ == "__main__":
    main()
