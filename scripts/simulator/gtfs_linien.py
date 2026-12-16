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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "orte"))
import geo  # scripts/orte/geo.py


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


def linien_im_gebiet(gtfs_zip: Path, bbox, polys=None) -> list[dict]:
    """Bus-Routen mit mindestens einer Haltestelle in bbox = (lon_min, lat_min, lon_max, lat_max).

    polys (optional, Gemeindegrenze als Liste von Polygonen): zählt nur Haltestellen, die wirklich
    darin liegen; die bbox bleibt als schneller Vorfilter.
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
            if lon0 <= lon <= lon1 and lat0 <= lat <= lat1 and \
                    (polys is None or geo.punkt_in_multipolygon(lon, lat, polys)):
                drin.add(f[sp["stop_id"]])

        sp, zeilen = _tabelle(z, "routes.txt")
        bus = {}
        for f, _ in zeilen:
            if _ist_bus(f[sp["route_type"]]):
                kurz = f[sp["route_short_name"]].strip() if "route_short_name" in sp and len(f) > sp["route_short_name"] else ""
                lang = f[sp["route_long_name"]].strip() if "route_long_name" in sp and len(f) > sp["route_long_name"] else ""
                bus[f[sp["route_id"]]] = kurz or lang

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


def linien_fuer_seite(linien: list[dict]) -> list[dict]:
    """Fasst Routen mit gleichem Kurznamen (Richtungen, Varianten) zu einer Linie zusammen.

    Rückgabe für linien.json, sortiert nach Kurzname (Zahlen als Zahlen):
    [{"route_id": <dateisicherer Schlüssel>, "kurzname", "gtfs_ids": [...]}].
    route_id ist der Kurzname mit allem außer Buchstaben, Ziffern, "-" und "_" durch "_" ersetzt; die Seite
    lädt ohne-linie/<route_id>.json. Bei Namensgleichheit nach dem Ersetzen hängt ein Zähler an.
    """
    import re
    gruppen: dict[str, list[str]] = {}
    for l in linien:
        gruppen.setdefault(l["kurzname"], []).append(l["route_id"])

    def schluessel(name: str):
        return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.findall(r"\d+|\D+", name)]
    aus, vergeben = [], set()
    for name in sorted(gruppen, key=schluessel):
        sicher = re.sub(r"[^A-Za-z0-9_-]", "_", name) or "linie"
        kandidat, n = sicher, 2
        while kandidat in vergeben:
            kandidat, n = f"{sicher}_{n}", n + 1
        vergeben.add(kandidat)
        aus.append({"route_id": kandidat, "kurzname": name, "gtfs_ids": sorted(gruppen[name])})
    return aus


def gtfs_ohne_linie(gtfs_in: Path, route_id, gtfs_out: Path) -> None:
    """Schreibt eine Kopie des Fahrplans ohne die Route, ihre Trips und deren stop_times.

    Alles andere bleibt Byte für Byte gleich (Zeilen werden unverändert durchgereicht).
    route_id ist eine einzelne Route oder eine Sammlung von Routen (z. B. beide Richtungen einer Linie).
    """
    ids = {route_id} if isinstance(route_id, str) else set(route_id)
    with zipfile.ZipFile(gtfs_in) as z_in:
        sp, zeilen = _tabelle(z_in, "trips.txt")
        entfernt = {f[sp["trip_id"]] for f, _ in zeilen if f[sp["route_id"]] in ids}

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
                           (info.filename != "stop_times.txt" and wert in ids):
                            continue
                        ziel.write(roh)


def _kopf(z: zipfile.ZipFile, name: str):
    """Rohkopfzeile und Spaltenindizes (Name -> Position) einer GTFS-Datei."""
    with z.open(name) as f:
        roh = f.readline()
    kopf = next(csv.reader([roh.decode("utf-8-sig").rstrip("\r\n")]))
    return roh, {n.strip(): i for i, n in enumerate(kopf)}


def _roh_zeilen(z: zipfile.ZipFile, name: str):
    """Alle Datenzeilen als bytes (ohne Kopf), gepuffert gelesen."""
    with z.open(name) as f:
        r = io.BufferedReader(f, 1 << 22)
        r.readline()
        yield from r


def _felder(roh: bytes) -> list[str]:
    return next(csv.reader([roh.decode("utf-8").rstrip("\r\n")]))


def _wert(b: bytes) -> bytes:
    return b.strip().strip(b'"')


def gtfs_ausschnitt(gtfs_in: Path, bbox, gtfs_out: Path) -> dict:
    """Regionaler GTFS-Auszug: alle Fahrten mit mindestens einer Haltestelle in bbox, vollständig.

    bbox = (lon_min, lat_min, lon_max, lat_max). Behalten werden die Fahrten ganz (alle stop_times),
    dazu nur, was diese Fahrten brauchen: stops (samt Eltern-Haltestellen), routes, agency, calendar,
    calendar_dates, frequencies und transfers (beide Haltestellen behalten). shapes, pathways und levels
    entfallen, feed_info bleibt unverändert. Gelesen wird zeilenweise; stop_times (mehrere GB) zweimal.
    Rückgabe: Anzahl behaltener trips, stops, routes.
    """
    lon0, lat0, lon1, lat1 = bbox
    with zipfile.ZipFile(gtfs_in) as z:
        # 1. Alle Haltestellen laden (Rohzeile, Eltern), die in der Box merken
        kopf_stops, sp = _kopf(z, "stops.txt")
        stops: dict[bytes, tuple[bytes, bytes]] = {}  # id -> (Rohzeile, Eltern-id oder b"")
        drin: set[bytes] = set()
        for roh in _roh_zeilen(z, "stops.txt"):
            if not roh.strip():
                continue
            f = _felder(roh)
            sid = f[sp["stop_id"]].encode()
            eltern = f[sp["parent_station"]].encode() if "parent_station" in sp and len(f) > sp["parent_station"] else b""
            stops[sid] = (roh, eltern)
            try:
                lat, lon = float(f[sp["stop_lat"]]), float(f[sp["stop_lon"]])
            except (ValueError, IndexError):
                continue
            if lon0 <= lon <= lon1 and lat0 <= lat <= lat1:
                drin.add(sid)

        # 2. stop_times Durchlauf 1: Fahrten mit mindestens einer Haltestelle in der Box
        kopf_st, st = _kopf(z, "stop_times.txt")
        ti, si = st["trip_id"], st["stop_id"]
        n = max(ti, si) + 1
        fahrten: set[bytes] = set()
        for roh in _roh_zeilen(z, "stop_times.txt"):
            teile = roh.split(b",", n)
            if _wert(teile[si]) in drin:
                fahrten.add(_wert(teile[ti]))

        # 3. trips: behaltene Fahrten, deren Linien und Dienste
        kopf_tr, tr = _kopf(z, "trips.txt")
        routen: set[bytes] = set()
        dienste: set[bytes] = set()
        trips_zeilen = []
        for roh in _roh_zeilen(z, "trips.txt"):
            if not roh.strip():
                continue
            f = _felder(roh)
            if f[tr["trip_id"]].encode() in fahrten:
                trips_zeilen.append(roh)
                routen.add(f[tr["route_id"]].encode())
                dienste.add(f[tr["service_id"]].encode())
        fahrten_vorhanden = {_felder(r)[tr["trip_id"]].encode() for r in trips_zeilen}

        with zipfile.ZipFile(gtfs_out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as aus:
            def schreibe(name: str, kopf: bytes, zeilen):
                with aus.open(name, "w", force_zip64=True) as ziel:
                    ziel.write(kopf)
                    for r in zeilen:
                        ziel.write(r)

            schreibe("trips.txt", kopf_tr, trips_zeilen)

            # 4. stop_times Durchlauf 2: Zeilen der behaltenen Fahrten schreiben, genutzte Haltestellen sammeln
            genutzt: set[bytes] = set()
            with aus.open("stop_times.txt", "w", force_zip64=True) as ziel:
                ziel.write(kopf_st)
                for roh in _roh_zeilen(z, "stop_times.txt"):
                    teile = roh.split(b",", n)
                    if _wert(teile[ti]) in fahrten_vorhanden:
                        ziel.write(roh)
                        genutzt.add(_wert(teile[si]))

            # Eltern-Haltestellen dazu
            for sid in list(genutzt):
                while sid in stops and stops[sid][1] and stops[sid][1] not in genutzt:
                    sid = stops[sid][1]
                    genutzt.add(sid)
            schreibe("stops.txt", kopf_stops, (stops[s][0] for s in stops if s in genutzt))

            # 5. routes, agency
            kopf_ro, ro = _kopf(z, "routes.txt")
            agenturen: set[bytes] = set()
            zeilen = []
            for roh in _roh_zeilen(z, "routes.txt"):
                if not roh.strip():
                    continue
                f = _felder(roh)
                if f[ro["route_id"]].encode() in routen:
                    zeilen.append(roh)
                    if "agency_id" in ro:
                        agenturen.add(f[ro["agency_id"]].encode())
            schreibe("routes.txt", kopf_ro, zeilen)

            if "agency.txt" in z.namelist():
                kopf_ag, ag = _kopf(z, "agency.txt")
                zeilen = [roh for roh in _roh_zeilen(z, "agency.txt") if roh.strip() and
                          ("agency_id" not in ag or _felder(roh)[ag["agency_id"]].encode() in agenturen
                           or not agenturen)]
                schreibe("agency.txt", kopf_ag, zeilen)

            # 6. calendar, calendar_dates, frequencies
            for name in ("calendar.txt", "calendar_dates.txt"):
                if name in z.namelist():
                    kopf, sp2 = _kopf(z, name)
                    schreibe(name, kopf, (roh for roh in _roh_zeilen(z, name) if roh.strip()
                                          and _felder(roh)[sp2["service_id"]].encode() in dienste))
            if "frequencies.txt" in z.namelist():
                kopf, sp2 = _kopf(z, "frequencies.txt")
                schreibe("frequencies.txt", kopf, (roh for roh in _roh_zeilen(z, "frequencies.txt") if roh.strip()
                                                   and _felder(roh)[sp2["trip_id"]].encode() in fahrten_vorhanden))

            # 7. transfers: beide Haltestellen behalten; Linien-/Fahrtbezüge müssen ebenfalls behalten sein
            if "transfers.txt" in z.namelist():
                kopf, sp2 = _kopf(z, "transfers.txt")

                def transfer_ok(roh: bytes) -> bool:
                    f = _felder(roh)
                    if f[sp2["from_stop_id"]].encode() not in genutzt or f[sp2["to_stop_id"]].encode() not in genutzt:
                        return False
                    for spalte, menge in (("from_route_id", routen), ("to_route_id", routen),
                                          ("from_trip_id", fahrten_vorhanden), ("to_trip_id", fahrten_vorhanden)):
                        if spalte in sp2 and len(f) > sp2[spalte] and f[sp2[spalte]] and f[sp2[spalte]].encode() not in menge:
                            return False
                    return True
                schreibe("transfers.txt", kopf, (roh for roh in _roh_zeilen(z, "transfers.txt")
                                                 if roh.strip() and transfer_ok(roh)))

            # 8. feed_info unverändert; shapes, pathways, levels und Unbekanntes entfallen
            if "feed_info.txt" in z.namelist():
                with z.open("feed_info.txt") as q, aus.open("feed_info.txt", "w") as ziel:
                    ziel.write(q.read())
    return {"trips": len(trips_zeilen), "stops": len(genutzt), "routes": len(routen)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="befehl", required=True)
    a = sub.add_parser("linien", help="Buslinien im Gebiet als JSON ausgeben")
    a.add_argument("gtfs", type=Path)
    a.add_argument("--bbox", type=float, nargs=4, metavar=("LON0", "LAT0", "LON1", "LAT1"),
                   help="Vorfilter; ohne Angabe die Box der Gemeindegrenze")
    a.add_argument("--out", type=Path)
    c = sub.add_parser("ausschnitt", help="regionalen GTFS-Auszug schreiben (Gemeinde-Box plus Rand)")
    c.add_argument("gtfs", type=Path)
    c.add_argument("out", type=Path)
    c.add_argument("--rand-km", type=float, default=40)
    b = sub.add_parser("ohne", help="GTFS ohne eine Linie schreiben")
    b.add_argument("gtfs", type=Path)
    b.add_argument("route_id")
    b.add_argument("out", type=Path)
    args = ap.parse_args()
    if args.befehl == "linien":
        import zensus  # Gemeindegrenze wie in zensus.py laden
        polys = zensus.gemeinde_laden()
        bbox = tuple(args.bbox) if args.bbox else tuple(geo.bbox(polys))
        text = json.dumps(linien_fuer_seite(linien_im_gebiet(args.gtfs, bbox, polys)), ensure_ascii=False, indent=1)
        if args.out:
            args.out.write_text(text, encoding="utf-8")
        else:
            print(text)
    elif args.befehl == "ausschnitt":
        import math
        import zensus
        b = geo.bbox(zensus.gemeinde_laden())
        dlat = args.rand_km / 111.2
        dlon = args.rand_km / (111.2 * math.cos(math.radians((b[1] + b[3]) / 2)))
        box = (b[0] - dlon, b[1] - dlat, b[2] + dlon, b[3] + dlat)
        print("bbox", box, flush=True)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        print(gtfs_ausschnitt(args.gtfs, box, args.out))
    else:
        gtfs_ohne_linie(args.gtfs, args.route_id, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
