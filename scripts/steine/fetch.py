"""Lädt kleine steinerne Denkmale nach scripts/steine/.cache/.

Gemeint sind Denkmale, Kreuze, Meilen- und Grenzsteine, Gedenksteine und Grabmale. Gebäude gehören nicht dazu.

Quellen:
- OpenStreetMap über die Overpass API (ODbL, © OpenStreetMap-Mitwirkende)
- Wikidata (CC0): Bild (P18) und Entstehungszeit (P571) für Objekte mit wikidata-Tag

Aufruf:  python scripts/steine/fetch.py          Landkreis Börde, je Gemeinde  → .cache/osm.json
         python scripts/steine/fetch.py --land   ganz Sachsen-Anhalt, je Kreis → .cache/land/osm.json (privat)
Danach:  python scripts/steine/build.py [--land]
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
UA = {"User-Agent": "ok-lab-boerde-steine/1.0 (+https://oklab-boerde.de/steine/)"}
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
WIKIDATA = "https://www.wikidata.org/w/api.php"

ARTEN = "memorial|monument|wayside_cross|wayside_shrine|milestone|boundary_stone|stone|tomb"


def abfrage(gebiet: str, ebene: int) -> str:
    """Für jedes Teilgebiet (Gemeinde bzw. Kreis) erst die Fläche selbst ausgeben, dann ihre Objekte."""
    return f"""[out:json][timeout:600];
{gebiet}->.gross;
rel(area.gross)["boundary"="administrative"]["admin_level"="{ebene}"];
map_to_area->.teile;
foreach.teile->.t(
  .t out tags;
  nwr["historic"~"^({ARTEN})$"](area.t);
  out center tags;
);"""


def http(url: str, data: bytes | None = None, timeout: int = 600) -> bytes:
    req = urllib.request.Request(url, data=data, headers=UA)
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


def wikidata(ids: list[str]) -> dict:
    """Holt Bild und Entstehungszeit in Gruppen zu 50, mit Pause zwischen den Abrufen."""
    ergebnis = {}
    for i in range(0, len(ids), 50):
        teil = ids[i:i + 50]
        q = urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(teil), "props": "claims",
                                    "format": "json"})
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
            eintrag = {}
            for c in claims.get("P18", [])[:1]:
                eintrag["bild"] = c["mainsnak"].get("datavalue", {}).get("value")
            for c in claims.get("P571", [])[:1]:
                zeit = c["mainsnak"].get("datavalue", {}).get("value", {})
                # Genauigkeit 9 = Jahr, 8 = Jahrzehnt. Gröber (Jahrhundert) zeigen wir nicht.
                if zeit.get("precision", 0) >= 9:
                    eintrag["jahr"] = zeit["time"][1:5].lstrip("0")
                elif zeit.get("precision") == 8:
                    eintrag["jahr"] = zeit["time"][1:4].lstrip("0") + "0er"
            if eintrag:
                ergebnis[qid] = eintrag
        time.sleep(2)
    return ergebnis


def main() -> None:
    land = "--land" in sys.argv
    ziel = CACHE / "land" if land else CACHE
    ziel.mkdir(parents=True, exist_ok=True)
    if land:
        print("Overpass: Sachsen-Anhalt je Kreis …")
        roh = overpass(abfrage('area["ISO3166-2"="DE-ST"]["admin_level"="4"]', 6))
    else:
        print("Overpass: Landkreis Börde je Gemeinde …")
        roh = overpass(abfrage(f"area({3600000000 + KREIS_RELATION})", 8))
    elemente = roh["elements"]
    if not any(e["type"] != "area" for e in elemente):
        raise RuntimeError("Overpass lieferte keine Objekte. Die alten Daten bleiben stehen.")
    (ziel / "osm.json").write_text(json.dumps(roh, ensure_ascii=False), encoding="utf-8")
    print(f"  {len(elemente)} Elemente")

    ids = sorted({e["tags"]["wikidata"].split(";")[0].strip() for e in elemente
                  if e.get("type") != "area" and e.get("tags", {}).get("wikidata", "").startswith("Q")})
    print(f"Wikidata: {len(ids)} Einträge …")
    wd = wikidata(ids)
    (ziel / "wikidata.json").write_text(json.dumps(wd, ensure_ascii=False), encoding="utf-8")
    print(f"  {len(wd)} mit Bild oder Jahr")


if __name__ == "__main__":
    main()
