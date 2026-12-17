"""Zensus-Zellen der Gemeinde Niedere Börde für den Simulator.

Liest die 100-m-Gitterdateien des Zensus 2022 (Einwohner, Altersklasse „65 und älter“ als Zahl),
behält die Zellen, deren Mittelpunkt in der Gemeinde liegt, ordnet jede einem Ortsteil zu und schreibt
`was-waere-wenn/niedere-boerde/zellen.json`.

Aufruf im Repo-Wurzelordner: python scripts/simulator/zensus.py
Die ZIP-Dateien liegen in scripts/simulator/.cache/zensus/ (Namen in region.py, nicht im Repo).
Nur Standardbibliothek.

Zeichen in den Werte-Spalten (Datensatzbeschreibung, Zeichenerklärung): „–“ = „Genau Null oder auf Null
geändert“. Es wird als 0 gelesen, nicht als gesperrt. Jeder andere Wert, der keine Zahl ist, gilt als
gesperrt (None). In den aktuellen Dateien kommt das nicht vor.
"""
from __future__ import annotations

import io
import json
import sys
import zipfile
from pathlib import Path

HIER = Path(__file__).resolve().parent
ROOT = HIER.parent.parent
sys.path.insert(0, str(HIER))
sys.path.insert(0, str(ROOT / "scripts" / "orte"))

import geo  # scripts/orte/geo.py, nicht kopiert
import geo3035
import region

CACHE = HIER / ".cache" / "zensus"
ORTE_CACHE = ROOT / "scripts" / "orte" / ".cache"
AUSGABE = ROOT / "was-waere-wenn" / region.GEMEINDE_SLUG / "zellen.json"

NULL_ZEICHEN = "–"  # „–“: genau Null oder auf Null geändert
STAND = "Zensus 2022, Stichtag 15.05.2022"
RAND_M = 200  # Rand um die Gemeinde beim frühen Filtern, in Metern


def lies_gitter(pfad: Path, wertspalte: str, bbox: tuple[float, float, float, float] | None = None) -> dict:
    """Liest eine 100-m-Gitterdatei (CSV oder ZIP mit einer `*100m-Gitter.csv`).

    Schlüssel: (x_mp, y_mp) in EPSG:3035. Wert: Zahl, 0 für „–“, None für gesperrte Werte.
    bbox = (xmin, ymin, xmax, ymax) in EPSG:3035 filtert schon beim Lesen, damit die großen Dateien
    nicht komplett im Speicher landen.
    """
    pfad = Path(pfad)
    zf = None
    if pfad.suffix.lower() == ".zip":
        zf = zipfile.ZipFile(pfad)
        name = next((n for n in zf.namelist() if n.endswith("100m-Gitter.csv")), None)
        if name is None:
            zf.close()
            raise ValueError(f"{pfad.name}: keine Datei *100m-Gitter.csv im ZIP")
        roh = zf.open(name)
    else:
        roh = open(pfad, "rb")
    gitter: dict[tuple[int, int], int | None] = {}
    try:
        with io.TextIOWrapper(roh, encoding="utf-8", newline="") as f:
            kopf = f.readline().rstrip("\r\n").split(";")
            ix, iy, iw = kopf.index("x_mp_100m"), kopf.index("y_mp_100m"), kopf.index(wertspalte)
            for zeile in f:
                teile = zeile.rstrip("\r\n").split(";")
                if len(teile) <= max(ix, iy, iw):
                    continue
                x, y = int(teile[ix]), int(teile[iy])
                if bbox and not (bbox[0] <= x <= bbox[2] and bbox[1] <= y <= bbox[3]):
                    continue
                wert = teile[iw]
                if wert.isascii() and wert.isdigit():
                    gitter[(x, y)] = int(wert)
                elif wert == NULL_ZEICHEN:
                    gitter[(x, y)] = 0
                else:
                    gitter[(x, y)] = None
    finally:
        if zf:
            zf.close()
    return gitter


def _bbox_und_flaeche(ot: dict) -> tuple[list[float], float]:
    flaeche = sum(geo.flaeche_und_schwerpunkt(p[0])[0] for p in ot["polys"])
    return geo.bbox(ot["polys"]), flaeche


def zellen_fuer_gemeinde(ew: dict, ab65: dict, gemeinde_polys: list, ortsteile: list[dict],
                         zaehler: dict | None = None) -> list[dict]:
    """Zellen, deren Mittelpunkt in der Gemeinde liegt, mit Einwohnern, Ab-65 und Ortsteil.

    ortsteile: Liste von {"name", "lon", "lat", "polys"}; `ot` ist der Index in dieser Liste.
    Zelle ohne Einwohnerzahl (None) fällt raus. Zelle mit Einwohnern aber ohne Ab-65-Wert (None oder
    Zeile fehlt) bleibt, mit ab65 = None. Zelle ohne Einwohner (0) fällt still raus.
    zaehler (wird ergänzt): "ew" und "ab65" = Zellen mit gesperrtem bzw. fehlendem Wert,
    "ab65_begrenzt" = Zellen, in denen ab65 größer als ew war und auf ew gesetzt wurde,
    "ohne_ortsteil" = Zellen, die in keinem Ortsteil-Polygon liegen (nächste Ortsmitte).
    """
    if zaehler is None:
        zaehler = {}
    gebiet = geo.bbox(gemeinde_polys)
    infos = [_bbox_und_flaeche(o) for o in ortsteile]
    zellen = []
    for schluessel in sorted(ew):
        wert = ew[schluessel]
        lon, lat = geo3035.laea_zu_wgs84(*schluessel)
        if not (gebiet[0] <= lon <= gebiet[2] and gebiet[1] <= lat <= gebiet[3]):
            continue
        if not geo.punkt_in_multipolygon(lon, lat, gemeinde_polys):
            continue
        if wert is None:
            zaehler["ew"] = zaehler.get("ew", 0) + 1
            continue
        if wert == 0:
            continue
        alt = ab65.get(schluessel)
        if alt is None:
            zaehler["ab65"] = zaehler.get("ab65", 0) + 1
        elif alt > wert:
            # Der Zensus verändert kleine Werte zufällig (Cell-Key-Methode): ab65 darf nicht über ew liegen.
            alt = wert
            zaehler["ab65_begrenzt"] = zaehler.get("ab65_begrenzt", 0) + 1
        treffer = [i for i, (o, (bb, _)) in enumerate(zip(ortsteile, infos))
                   if bb[0] <= lon <= bb[2] and bb[1] <= lat <= bb[3] and geo.punkt_in_multipolygon(lon, lat, o["polys"])]
        if treffer:
            ot = min(treffer, key=lambda i: infos[i][1])  # bei Überlappung der kleinste Ortsteil
        else:
            zaehler["ohne_ortsteil"] = zaehler.get("ohne_ortsteil", 0) + 1
            ot = min(range(len(ortsteile)), key=lambda i: (
                geo.distanz_m(lon, lat, ortsteile[i]["lon"], ortsteile[i]["lat"]), i))
        zellen.append({"lon": round(lon, 5), "lat": round(lat, 5), "ew": wert, "ab65": alt, "ot": ot})
    return zellen


def gemeinde_laden() -> list:
    fc = json.loads((ORTE_CACHE / "gemeinden_vg250.json").read_text(encoding="utf-8"))
    for f in fc["features"]:
        if f["properties"]["ags"] == region.GEMEINDE_AGS:
            return geo.geojson_zu_polys(f["geometry"])
    raise SystemExit(f"Gemeinde {region.GEMEINDE_AGS} nicht in gemeinden_vg250.json")


def ortsteile_laden(gemeinde_polys: list) -> list[dict]:
    """Ortsteile der Gemeinde wie scripts/orte/build.py `ortsteile_laden`, alphabetisch.

    Ortsmitte (lon, lat): der OSM-Ortspunkt (place=*) mit gleichem Namen, sonst `innerer_punkt` des Polygons.
    """
    rels = json.loads((ORTE_CACHE / "ortsteile.json").read_text(encoding="utf-8"))["elements"]
    punkte = json.loads((ORTE_CACHE / "ortspunkte.json").read_text(encoding="utf-8"))["elements"]
    ot_liste = []
    for r in sorted(rels, key=lambda r: r["id"]):
        polys = geo.ringe_aus_osm(r.get("members", []))
        if not polys:
            continue
        x, y = geo.innerer_punkt(polys)
        if not geo.punkt_in_multipolygon(x, y, gemeinde_polys):
            continue
        name = r["tags"].get("name", "?")
        kandidaten = sorted((p for p in punkte if p.get("tags", {}).get("name") == name
                             and p["tags"].get("place") and "lat" in p
                             and geo.punkt_in_multipolygon(p["lon"], p["lat"], gemeinde_polys)),
                            key=lambda p: p["id"])
        if kandidaten:
            lon, lat = kandidaten[0]["lon"], kandidaten[0]["lat"]
        else:
            lon, lat = x, y
        ot_liste.append({"name": name, "lon": lon, "lat": lat, "polys": polys, "osm": r["id"],
                         "ortspunkt": bool(kandidaten)})
    ot_liste.sort(key=lambda o: (o["name"], o["osm"]))
    return ot_liste


def bbox_3035(gemeinde_polys: list, rand: float = RAND_M) -> tuple[float, float, float, float]:
    xs, ys = [], []
    for poly in gemeinde_polys:
        for lon, lat in poly[0]:
            x, y = geo3035.wgs84_zu_laea(lon, lat)
            xs.append(x)
            ys.append(y)
    return min(xs) - rand, min(ys) - rand, max(xs) + rand, max(ys) + rand


def main() -> None:
    gebiet = gemeinde_laden()
    ortsteile = ortsteile_laden(gebiet)
    box = bbox_3035(gebiet)
    ew = lies_gitter(CACHE / region.ZENSUS_DATEIEN["einwohner"], "Einwohner", box)
    ab65 = lies_gitter(CACHE / region.ZENSUS_DATEIEN["ab65"], "a65undaelter", box)
    zaehler = {"ew": 0, "ab65": 0, "ab65_begrenzt": 0, "ohne_ortsteil": 0}
    zellen = zellen_fuer_gemeinde(ew, ab65, gebiet, ortsteile, zaehler)
    daten = {
        "stand": STAND,
        "ortsteile": [{"name": o["name"], "lon": round(o["lon"], 5), "lat": round(o["lat"], 5)} for o in ortsteile],
        "zellen": [[z["lon"], z["lat"], z["ew"], z["ab65"], z["ot"]] for z in zellen],
        "gesperrt": {"ew": zaehler["ew"], "ab65": zaehler["ab65"]},
        "ab65_begrenzt": zaehler["ab65_begrenzt"],
    }
    AUSGABE.parent.mkdir(parents=True, exist_ok=True)
    AUSGABE.write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    ab = [z["ab65"] for z in zellen if z["ab65"] is not None]
    print(f"Zellen: {len(zellen)}  Einwohner: {sum(z['ew'] for z in zellen)}  ab 65: {sum(ab)}")
    print(f"gesperrt: ew {zaehler['ew']}, ab65 {zaehler['ab65']}; ab65 auf ew begrenzt: {zaehler['ab65_begrenzt']}; ohne Ortsteil-Polygon: {zaehler['ohne_ortsteil']}")
    for i, o in enumerate(ortsteile):
        n = sum(1 for z in zellen if z["ot"] == i)
        print(f"  {i} {o['name']} (OSM {o['osm']}, Mitte aus {'Ortspunkt' if o['ortspunkt'] else 'Polygon'}): {n} Zellen")
    print(f"geschrieben: {AUSGABE} ({AUSGABE.stat().st_size} Bytes)")


if __name__ == "__main__":
    main()
