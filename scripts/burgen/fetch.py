"""Lädt Burgen, Schlösser, Herrenhäuser und Burgruinen im Landkreis Börde nach scripts/burgen/.cache/.

Quellen:
- OpenStreetMap über die Overpass API (ODbL, © OpenStreetMap-Mitwirkende): historic=castle und manor,
  dazu Ruinen, deren Name oder Merkmale auf eine Burg oder ein Schloss deuten
- Wikidata (CC0): Burgen und Schlösser, die in OSM fehlen (vor allem Burgställe), sowie Bild (P18),
  Entstehungszeit (P571) und Denkmalstatus (P1435)

Aufruf:  python scripts/burgen/fetch.py   → .cache/osm.json, .cache/wikidata.json
Danach:  python scripts/burgen/build.py
Nur Standardbibliothek. Höchstens einmal pro Woche ausführen (Overpass schonen).
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parent / ".cache"
KREIS_RELATION = 62359          # Landkreis Börde, ermittelt über de:amtlicher_gemeindeschluessel=15083
KREIS_AGS = "15083"
UA = {"User-Agent": "ok-lab-boerde-burgen/1.0 (+https://oklab-boerde.de/burgen/)"}
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
WIKIDATA = "https://www.wikidata.org/w/api.php"
SPARQL = "https://query.wikidata.org/sparql"

# Für jede Gemeinde erst die Fläche selbst ausgeben, dann ihre Objekte.
ABFRAGE = f"""[out:json][timeout:600];
area({3600000000 + KREIS_RELATION})->.gross;
rel(area.gross)["boundary"="administrative"]["admin_level"="8"];
map_to_area->.teile;
foreach.teile->.t(
  .t out tags;
  (
    nwr["historic"~"^(castle|manor)$"](area.t);
    nwr["historic"="ruins"]["castle_type"](area.t);
    nwr["historic"="ruins"]["ruins"="castle"](area.t);
    nwr["historic"="ruins"]["name"~"[Bb]urg|[Ss]chlo"](area.t);
  );
  out center tags;
);"""

# Basistypen samt Unterklassen: Burg, Schloss, Gutshaus, Herrenhaus, Burgruine, Burgstall, Wohnturm
TYPEN = "wd:Q23413 wd:Q751876 wd:Q879050 wd:Q21092604 wd:Q17715832 wd:Q1015644 wd:Q91312"
SPARQL_ABFRAGE = f"""SELECT DISTINCT ?i ?ags WHERE {{
  ?kreis wdt:P440 "{KREIS_AGS}".
  ?i wdt:P131+ ?kreis; wdt:P31 ?typ.
  VALUES ?basis {{ {TYPEN} }}
  ?typ wdt:P279* ?basis.
  OPTIONAL {{ ?i wdt:P131* ?g. ?g wdt:P439 ?ags. FILTER(STRSTARTS(?ags, "{KREIS_AGS}") && STRLEN(?ags) = 8) }}
}}"""


def http(url: str, data: bytes | None = None, timeout: int = 600, kopf: dict | None = None) -> bytes:
    req = urllib.request.Request(url, data=data, headers={**UA, **(kopf or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def overpass(query: str) -> dict:
    data = urllib.parse.urlencode({"data": query}).encode()
    fehler = None
    for versuch in range(3):
        for url in OVERPASS:
            try:
                return json.loads(http(url, data))
            except Exception as e:  # noqa: BLE001 – nächster Server, dann neuer Versuch
                fehler = e
                print(f"  {url}: {e}", file=sys.stderr)
                time.sleep(5)
        time.sleep(30 * (versuch + 1))
    raise RuntimeError(f"Overpass nicht erreichbar: {fehler}")


def sparql() -> dict[str, str]:
    """QID → Gemeindeschlüssel (leer, wenn Wikidata keine Gemeinde kennt)."""
    url = f"{SPARQL}?{urllib.parse.urlencode({'query': SPARQL_ABFRAGE})}"
    for versuch in range(3):
        try:
            antwort = json.loads(http(url, timeout=120, kopf={"Accept": "application/sparql-results+json"}))
            break
        except Exception as e:  # noqa: BLE001
            print(f"  SPARQL: {e}", file=sys.stderr)
            time.sleep(20 * (versuch + 1))
    else:
        raise RuntimeError("Wikidata-SPARQL nicht erreichbar")
    ergebnis: dict[str, str] = {}
    for b in antwort["results"]["bindings"]:
        qid = b["i"]["value"].rsplit("/", 1)[1]
        ags = b.get("ags", {}).get("value", "")
        if ags or qid not in ergebnis:
            ergebnis[qid] = ags
    return ergebnis


def zeit(claims: dict) -> str:
    for c in claims.get("P571", [])[:1]:
        z = c["mainsnak"].get("datavalue", {}).get("value", {})
        # Genauigkeit 9 = Jahr, 8 = Jahrzehnt, 7 = Jahrhundert
        jahr = z.get("time", "")[1:5].lstrip("0")
        if not jahr or z.get("time", "").startswith("-"):
            return ""
        if z.get("precision", 0) >= 9:
            return jahr
        if z.get("precision") == 8:
            return jahr[:-1] + "0er"
        if z.get("precision") == 7:
            return f"{(int(jahr) - 1) // 100 + 1}. Jahrhundert"
    return ""


def wikidata(ids: list[str]) -> dict:
    """Holt Name, Bild, Entstehungszeit, Denkmalstatus, Typ, Koordinaten und deutschen Wikipedia-Artikel."""
    ergebnis = {}
    for i in range(0, len(ids), 50):
        teil = ids[i:i + 50]
        q = urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(teil),
                                    "props": "labels|claims|sitelinks", "languages": "de",
                                    "sitefilter": "dewiki", "format": "json"})
        for versuch in range(3):
            try:
                antwort = json.loads(http(f"{WIKIDATA}?{q}", timeout=60))
                break
            except Exception as e:  # noqa: BLE001
                print(f"  Wikidata: {e}", file=sys.stderr)
                time.sleep(10 * (versuch + 1))
        else:
            continue
        for qid, ent in antwort.get("entities", {}).items():
            claims = ent.get("claims", {})
            eintrag = {"name": ent.get("labels", {}).get("de", {}).get("value", "")}
            for c in claims.get("P18", [])[:1]:
                eintrag["bild"] = c["mainsnak"].get("datavalue", {}).get("value", "")
            eintrag["jahr"] = zeit(claims)
            eintrag["denkmal"] = bool(claims.get("P1435"))
            eintrag["typen"] = [c["mainsnak"].get("datavalue", {}).get("value", {}).get("id", "")
                                for c in claims.get("P31", [])]
            for c in claims.get("P625", [])[:1]:
                wert = c["mainsnak"].get("datavalue", {}).get("value", {})
                if "latitude" in wert:
                    eintrag["y"], eintrag["x"] = wert["latitude"], wert["longitude"]
            eintrag["wiki"] = ent.get("sitelinks", {}).get("dewiki", {}).get("title", "")
            ergebnis[qid] = {k: v for k, v in eintrag.items() if v not in ("", [], False)}
        time.sleep(2)
    return ergebnis


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    print("Overpass: Landkreis Börde je Gemeinde …")
    roh = overpass(ABFRAGE)
    elemente = roh["elements"]
    if not any(e["type"] != "area" for e in elemente):
        raise RuntimeError("Overpass lieferte keine Objekte. Die alten Daten bleiben stehen.")
    print(f"  {len(elemente)} Elemente")

    print("Wikidata: Burgen und Schlösser im Kreis …")
    time.sleep(2)
    kandidaten = sparql()
    print(f"  {len(kandidaten)} Einträge")
    ids = sorted({e["tags"]["wikidata"].split(";")[0].strip() for e in elemente
                  if e.get("type") != "area" and e.get("tags", {}).get("wikidata", "").startswith("Q")}
                 | set(kandidaten))
    wd = wikidata(ids)
    for qid, ags in kandidaten.items():
        if qid in wd:
            wd[qid]["kandidat"] = True
            if ags:
                wd[qid]["ags"] = ags
            elif "y" in wd[qid]:
                # Wikidata kennt keine Gemeinde: über die Koordinate in OSM nachsehen
                time.sleep(2)
                q = (f'[out:json][timeout:60];is_in({wd[qid]["y"]},{wd[qid]["x"]})->.a;'
                     'rel(pivot.a)["boundary"="administrative"]["admin_level"="8"];out tags;')
                for el in overpass(q).get("elements", []):
                    schluessel = el.get("tags", {}).get("de:amtlicher_gemeindeschluessel", "")
                    if schluessel.startswith(KREIS_AGS):
                        wd[qid]["ags"] = schluessel
    (CACHE / "osm.json").write_text(json.dumps(roh, ensure_ascii=False), encoding="utf-8")
    (CACHE / "wikidata.json").write_text(json.dumps(wd, ensure_ascii=False), encoding="utf-8")
    print(f"  {len(wd)} Wikidata-Einträge gespeichert")


if __name__ == "__main__":
    main()
