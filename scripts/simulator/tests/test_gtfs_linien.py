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


class SeitenlisteTest(unittest.TestCase):
    def test_gruppiert_nach_kurzname_und_sortiert_natuerlich(self):
        roh = [{"route_id": "x|20:1", "kurzname": "20", "haltestellen_im_gebiet": 1},
               {"route_id": "x|3:1", "kurzname": "3", "haltestellen_im_gebiet": 1},
               {"route_id": "x|3:2", "kurzname": "3", "haltestellen_im_gebiet": 2},
               {"route_id": "y", "kurzname": "R/1", "haltestellen_im_gebiet": 1}]
        aus = gtfs_linien.linien_fuer_seite(roh)
        self.assertEqual([l["kurzname"] for l in aus], ["3", "20", "R/1"])
        self.assertEqual(aus[0]["gtfs_ids"], ["x|3:1", "x|3:2"])
        self.assertEqual([l["route_id"] for l in aus], ["3", "20", "R_1"])

    def test_ohne_mehrere_routen(self):
        with tempfile.TemporaryDirectory() as tmp:
            ein, aus = Path(tmp) / "e.zip", Path(tmp) / "a.zip"
            baue_gtfs(ein)
            gtfs_linien.gtfs_ohne_linie(ein, ["A", "B"], aus)
            with zipfile.ZipFile(aus) as z:
                self.assertNotIn("tA1", z.read("trips.txt").decode())
                self.assertNotIn("tB1", z.read("trips.txt").decode())
                self.assertIn("tC1", z.read("trips.txt").decode())


class AusschnittTest(unittest.TestCase):
    DATEN = {
        "agency.txt": "agency_id,agency_name\nx,Test\ny,Fern\n",
        "stops.txt": ("stop_id,stop_name,stop_lat,stop_lon,location_type,parent_station\n"
                      "P,Bahnhof,52.20,11.50,1,\n"
                      "s1,Drin,52.20,11.50,0,P\n"
                      "s2,Draussen,53.50,12.50,0,\n"
                      "s3,Drin2,52.21,11.51,0,\n"
                      "s4,Fern,54.00,13.00,0,\n"),
        "routes.txt": "route_id,agency_id,route_short_name,route_type\nA,x,100,3\nB,y,200,3\n",
        "trips.txt": "route_id,service_id,trip_id\nA,d,tA1\nB,e,tB1\n",
        "stop_times.txt": ("trip_id,stop_id,stop_sequence,arrival_time,departure_time\n"
                           "tA1,s1,1,08:00:00,08:00:00\ntA1,s2,2,09:00:00,09:00:00\n"
                           "tB1,s4,1,08:00:00,08:00:00\n"),
        "calendar.txt": "service_id,monday\nd,1\ne,1\n",
        "calendar_dates.txt": "service_id,date,exception_type\nd,20270112,2\ne,20270112,2\n",
        "frequencies.txt": "trip_id,start_time,end_time,headway_secs\ntA1,05:00:00,20:00:00,60\ntB1,05:00:00,20:00:00,60\n",
        "transfers.txt": ("from_stop_id,to_stop_id,transfer_type\n"
                          "s1,s2,2\ns1,s3,2\ns2,s4,2\n"),
        "shapes.txt": "shape_id,shape_pt_lat\n1,52.2\n",
        "pathways.txt": "pathway_id\n1\n",
        "levels.txt": "level_id\n1\n",
        "feed_info.txt": "feed_publisher_name\nDELFI\n",
    }

    def test_ausschnitt(self):
        with tempfile.TemporaryDirectory() as tmp:
            ein, aus = Path(tmp) / "ein.zip", Path(tmp) / "aus.zip"
            with zipfile.ZipFile(ein, "w") as z:
                for n, t in self.DATEN.items():
                    z.writestr(n, t)
            ergebnis = gtfs_linien.gtfs_ausschnitt(ein, BBOX, aus)
            with zipfile.ZipFile(aus) as z:
                self.assertEqual(sorted(z.namelist()), sorted(
                    ["agency.txt", "stops.txt", "routes.txt", "trips.txt", "stop_times.txt",
                     "calendar.txt", "calendar_dates.txt", "frequencies.txt", "transfers.txt", "feed_info.txt"]))
                lies = lambda n: z.read(n).decode()
                # Fahrt tA1 bleibt ganz (auch die Haltestelle s2 außerhalb der Box), tB1 entfällt
                self.assertIn("tA1,s2,2", lies("stop_times.txt"))
                self.assertNotIn("tB1", lies("stop_times.txt"))
                self.assertNotIn("tB1", lies("trips.txt"))
                self.assertNotIn("tB1", lies("frequencies.txt"))
                self.assertIn("\nA,x,", lies("routes.txt"))
                self.assertNotIn("\nB,", lies("routes.txt"))
                self.assertNotIn("Fern", lies("agency.txt"))
                # Haltestellen: s1, s2, Eltern P; nicht s3 (unbenutzt) und s4
                stops = lies("stops.txt")
                for sid in ("\nP,", "\ns1,", "\ns2,"):
                    self.assertIn(sid, stops)
                self.assertNotIn("\ns4,", stops)
                self.assertNotIn("\ns3,", stops)
                # Umstiege nur zwischen behaltenen Haltestellen
                self.assertEqual(lies("transfers.txt"), "from_stop_id,to_stop_id,transfer_type\ns1,s2,2\n")
                self.assertEqual(lies("calendar.txt"), "service_id,monday\nd,1\n")
                self.assertEqual(lies("feed_info.txt"), self.DATEN["feed_info.txt"])
            self.assertEqual(ergebnis, {"trips": 1, "stops": 3, "routes": 1})


if __name__ == "__main__":
    unittest.main()
