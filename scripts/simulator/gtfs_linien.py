"""Buslinien aus einem GTFS-Fahrplan: Linien im Gemeindegebiet finden und eine Linie entfernen.

Nur Standardbibliothek. Die Dateien werden zeilenweise gelesen, damit auch der große
DELFI-Fahrplan (stop_times.txt) nicht ganz in den Speicher muss.
Grenze: Felder mit Zeilenumbruch in Anführungszeichen kommen in DELFI-Daten nicht vor und
werden nicht unterstützt.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import zipfile
from pathlib import Path


def _ist_bus(route_type: str) -> bool:
    """Bus: route_type 3 oder erweiterte Typen 700–799."""
    try:
        t = int(route_type)
    except (TypeError, ValueError):
        return False
    return t == 3 or 700 <= t <= 799


def _zeilen(z: zipfile.ZipFile, name: str):
    """Liefert (Kopfspalten, Rohzeile als bytes) je Zeile; Kopf zuerst als Liste."""
    with z.open(name) as f:
        roh = io.BufferedReader(f)
        kopf_roh = roh.readline()
        kopf = next(csv.reader([kopf_roh.decode("utf-8-sig").rstrip("\r\n")]))
        yield kopf, kopf_roh
        for zeile in roh:
            yield None, zeile


def _tabelle(z: zipfile.ZipFile, name: str):
    """Gibt (spalten, iterator über (felder, rohzeile)) zurück."""
    it = _zeilen(z, name)
    kopf, _ = next(it)
    spalten = {n.strip(): i for i, n in enumerate(kopf)}

    def felder():
        for _, roh in it:
            text = roh.decode("utf-8").rstrip("\r\n")
            if not text:
                continue
            yield next(csv.reader([text])), roh
    return spalten, felder()


def linien_im_gebiet(gtfs_zip: Path, bbox) -> list[dict]:
    """Bus-Routen mit mindestens einer Haltestelle in bbox = (lon_min, lat_min, lon_max, lat_max).

    Rückgabe: [{"route_id", "kurzname", "haltestellen_im_gebiet"}], sortiert nach route_id.
    """
    lon0, lat0, lon1, lat1 = bbox
    with zipfile.ZipFile(gtfs_zip) as z:
        sp, zeilen = _tabelle(z, "stops.txt")
        drin = set()
        for f, _ in zeilen:
            try:
                lat, lon = float(f[sp["stop_lat"]]), float(f[sp["stop_lon"]])
            except (ValueError, IndexError):
                continue
            if lon0 <= lon <= lon1 and lat0 <= lat <= lat1:
                drin.add(f[sp["stop_id"]])

        sp, zeilen = _tabelle(z, "routes.txt")
        bus = {}
        for f, _ in zeilen:
            if _ist_bus(f[sp["route_type"]]):
                bus[f[sp["route_id"]]] = f[sp["route_short_name"]] if "route_short_name" in sp else ""

        sp, zeilen = _tabelle(z, "trips.txt")
        trip_route = {f[sp["trip_id"]]: f[sp["route_id"]] for f, _ in zeilen if f[sp["route_id"]] in bus}

        sp, zeilen = _tabelle(z, "stop_times.txt")
        halte: dict[str, set] = {}
        for f, _ in zeilen:
            if f[sp["stop_id"]] in drin:
                route = trip_route.get(f[sp["trip_id"]])
                if route is not None:
                    halte.setdefault(route, set()).add(f[sp["stop_id"]])
    return [{"route_id": r, "kurzname": bus[r], "haltestellen_im_gebiet": len(halte[r])}
            for r in sorted(halte)]


def gtfs_ohne_linie(gtfs_in: Path, route_id: str, gtfs_out: Path) -> None:
    """Schreibt eine Kopie des Fahrplans ohne die Route, ihre Trips und deren stop_times.

    Alles andere bleibt Byte für Byte gleich (Zeilen werden unverändert durchgereicht).
    """
    with zipfile.ZipFile(gtfs_in) as z_in:
        sp, zeilen = _tabelle(z_in, "trips.txt")
        entfernt = {f[sp["trip_id"]] for f, _ in zeilen if f[sp["route_id"]] == route_id}

        with zipfile.ZipFile(gtfs_out, "w", zipfile.ZIP_DEFLATED) as z_out:
            for info in z_in.infolist():
                if info.filename not in ("routes.txt", "trips.txt", "stop_times.txt"):
                    with z_in.open(info) as quelle, z_out.open(info.filename, "w", force_zip64=True) as ziel:
                        while block := quelle.read(1 << 20):
                            ziel.write(block)
                    continue
                spalte = {"routes.txt": "route_id", "trips.txt": "route_id", "stop_times.txt": "trip_id"}[info.filename]
                sp, zeilen = _tabelle(z_in, info.filename)
                kopf_roh = next(_zeilen(z_in, info.filename))[1]
                with z_out.open(info.filename, "w", force_zip64=True) as ziel:
                    ziel.write(kopf_roh)
                    for f, roh in zeilen:
                        wert = f[sp[spalte]]
                        if (info.filename == "stop_times.txt" and wert in entfernt) or \
                           (info.filename != "stop_times.txt" and wert == route_id):
                            continue
                        ziel.write(roh)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="befehl", required=True)
    a = sub.add_parser("linien", help="Buslinien im Gebiet als JSON ausgeben")
    a.add_argument("gtfs", type=Path)
    a.add_argument("--bbox", type=float, nargs=4, metavar=("LON0", "LAT0", "LON1", "LAT1"), required=True)
    a.add_argument("--out", type=Path)
    b = sub.add_parser("ohne", help="GTFS ohne eine Linie schreiben")
    b.add_argument("gtfs", type=Path)
    b.add_argument("route_id")
    b.add_argument("out", type=Path)
    args = ap.parse_args()
    if args.befehl == "linien":
        text = json.dumps(linien_im_gebiet(args.gtfs, tuple(args.bbox)), ensure_ascii=False, indent=1)
        if args.out:
            args.out.write_text(text, encoding="utf-8")
        else:
            print(text)
    else:
        gtfs_ohne_linie(args.gtfs, args.route_id, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
