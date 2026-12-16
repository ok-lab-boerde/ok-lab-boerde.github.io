"""Tests für gtfs_linien.py mit einem selbst gebauten Mini-GTFS."""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import gtfs_linien

DATEIEN = {
    "agency.txt": "agency_id,agency_name\nx,Test\n",
    "stops.txt": ("stop_id,stop_name,stop_lat,stop_lon\n"
                  "s1,Drin,52.20,11.50\n"
                  "s2,Draussen,53.50,12.50\n"
                  "s3,Bahnhof,52.21,11.51\n"),
    "routes.txt": ("route_id,agency_id,route_short_name,route_type\n"
                   "A,x,100,3\n"
                   "B,x,200,3\n"
                   "C,x,RE1,2\n"
                   "D,x,300,714\n"),
    "trips.txt": ("route_id,service_id,trip_id\n"
                  "A,d,tA1\nA,d,tA2\nB,d,tB1\nC,d,tC1\nD,d,tD1\n"),
    "stop_times.txt": ("trip_id,stop_id,stop_sequence,arrival_time,departure_time\n"
                       "tA1,s1,1,08:00:00,08:00:00\ntA2,s2,1,09:00:00,09:00:00\n"
                       "tB1,s2,1,08:00:00,08:00:00\ntC1,s3,1,08:00:00,08:00:00\n"
                       "tD1,s1,1,10:00:00,10:00:00\n"),
    "calendar.txt": "service_id,monday\nd,1\n",
}
BBOX = (11.4, 52.1, 11.6, 52.3)  # lon_min, lat_min, lon_max, lat_max


def baue_gtfs(pfad: Path) -> None:
    with zipfile.ZipFile(pfad, "w", zipfile.ZIP_DEFLATED) as z:
        for name, inhalt in DATEIEN.items():
            z.writestr(name, inhalt)


class GtfsLinienTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.gtfs = self.dir / "mini.zip"
        baue_gtfs(self.gtfs)

    def tearDown(self):
        self.tmp.cleanup()

    def test_linien_im_gebiet(self):
        linien = gtfs_linien.linien_im_gebiet(self.gtfs, BBOX)
        # A (Bus, Haltestelle drin) und D (Bus 714, drin); B liegt draußen, C ist Bahn
        self.assertEqual([l["route_id"] for l in linien], ["A", "D"])
        self.assertEqual(linien[0], {"route_id": "A", "kurzname": "100", "haltestellen_im_gebiet": 1})

    def test_polygon_schliesst_haltestelle_in_box_aus(self):
        # Dreieck in der Box, das s1 (52.20, 11.50) nicht enthält
        poly = [[[[11.41, 52.11], [11.45, 52.11], [11.45, 52.15], [11.41, 52.11]]]]
        self.assertEqual(gtfs_linien.linien_im_gebiet(self.gtfs, BBOX, poly), [])
        # Viereck um s1 zählt wieder
        poly = [[[[11.45, 52.15], [11.55, 52.15], [11.55, 52.25], [11.45, 52.25], [11.45, 52.15]]]]
        self.assertEqual([l["route_id"] for l in gtfs_linien.linien_im_gebiet(self.gtfs, BBOX, poly)], ["A", "D"])

    def test_kurzname_faellt_auf_langnamen_zurueck(self):
        d = self.dir / "lang.zip"
        mod = dict(DATEIEN)
        mod["routes.txt"] = ("route_id,agency_id,route_short_name,route_long_name,route_type\n"
                             "A,x,,Linie Lang,3\n")
        with zipfile.ZipFile(d, "w") as z:
            for n, t in mod.items():
                z.writestr(n, t)
        self.assertEqual(gtfs_linien.linien_im_gebiet(d, BBOX)[0]["kurzname"], "Linie Lang")

    def test_ohne_linie(self):
        aus = self.dir / "ohne.zip"
        gtfs_linien.gtfs_ohne_linie(self.gtfs, "A", aus)
        with zipfile.ZipFile(self.gtfs) as vorher, zipfile.ZipFile(aus) as nachher:
            self.assertEqual(sorted(vorher.namelist()), sorted(nachher.namelist()))
            routes = nachher.read("routes.txt").decode()
            self.assertNotIn("\nA,", routes)
            self.assertIn("\nB,x,200,3\n", routes)
            trips = nachher.read("trips.txt").decode()
            self.assertNotIn("tA1", trips)
            self.assertNotIn("tA2", trips)
            self.assertIn("tB1", trips)
            st = nachher.read("stop_times.txt").decode()
            self.assertNotIn("tA1", st)
            self.assertNotIn("tA2", st)
            # Route B, C, D Byte für Byte gleich: Zeilen aus dem Original bleiben unverändert
            for zeile in ("tB1,s2,1,08:00:00,08:00:00\n", "tC1,s3,1,08:00:00,08:00:00\n"):
                self.assertIn(zeile, st)
            for zeile in ("B,x,200,3\n", "C,x,RE1,2\n", "D,x,300,714\n"):
                self.assertIn(zeile, routes)
            # Dateien ohne Bezug zur Route sind Byte für Byte gleich
            for name in ("agency.txt", "stops.txt", "calendar.txt"):
                self.assertEqual(vorher.read(name), nachher.read(name), name)


if __name__ == "__main__":
    unittest.main()
