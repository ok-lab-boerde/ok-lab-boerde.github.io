"""Tests für die Zensus-Zellen: Projektion EPSG:3035, Gitterdateien, Zellen der Gemeinde."""
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import geo3035
import zensus

NULL = "–"  # Zeichen „–“ in den Zensus-Dateien: „genau Null oder auf Null geändert“


def quadrat(x0, y0, x1, y1):
    """Ein Polygon im Format [aussenring] mit [lon, lat]-Punkten."""
    return [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]


class ProjektionTest(unittest.TestCase):
    def test_projektionszentrum(self):
        lon, lat = geo3035.laea_zu_wgs84(4321000, 3210000)
        self.assertAlmostEqual(lon, 10.0, delta=1e-6)
        self.assertAlmostEqual(lat, 52.0, delta=1e-6)

    def test_bekannter_punkt(self):
        # EPSG Guidance Note 7-2, Beispiel Lambert Azimuthal Equal Area:
        # 50° N, 5° E  <->  E = 3962799.45, N = 2999718.85
        lon, lat = geo3035.laea_zu_wgs84(3962799.45, 2999718.85)
        self.assertAlmostEqual(lon, 5.0, delta=1e-6)
        self.assertAlmostEqual(lat, 50.0, delta=1e-6)

    def test_hin_und_zurueck(self):
        x, y = geo3035.wgs84_zu_laea(11.5, 52.1)
        lon, lat = geo3035.laea_zu_wgs84(x, y)
        self.assertAlmostEqual(lon, 11.5, delta=1e-7)
        self.assertAlmostEqual(lat, 52.1, delta=1e-7)


class GitterTest(unittest.TestCase):
    def schreibe(self, inhalt, spalten="GITTER_ID_100m;x_mp_100m;y_mp_100m;Einwohner"):
        ordner = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, ordner, ignore_errors=True)
        pfad = ordner / "test_100m-Gitter.csv"
        pfad.write_text(spalten + "\r\n" + inhalt, encoding="utf-8", newline="")
        return pfad

    def test_gesperrt_wird_none(self):
        # Andere Zeichen als Zahlen und „–“ gelten als gesperrt (Zensus nutzt sie hier nicht, die Prüfung bleibt).
        pfad = self.schreibe("A;4000050;3000050;x\r\nB;4000150;3000050;7\r\n")
        gitter = zensus.lies_gitter(pfad, "Einwohner")
        self.assertIsNone(gitter[(4000050, 3000050)])
        self.assertEqual(gitter[(4000150, 3000050)], 7)

    def test_null_zeichen_ist_null(self):
        pfad = self.schreibe(f"A;4000050;3000050;{NULL}\r\n")
        self.assertEqual(zensus.lies_gitter(pfad, "Einwohner")[(4000050, 3000050)], 0)

    def test_zip_ohne_gitterdatei_gibt_klare_meldung(self):
        zip_pfad = Path(tempfile.mkdtemp()) / "leer.zip"
        self.addCleanup(shutil.rmtree, zip_pfad.parent, ignore_errors=True)
        with zipfile.ZipFile(zip_pfad, "w") as z:
            z.writestr("nur_1km-Gitter.csv", "x")
        with self.assertRaisesRegex(ValueError, "100m-Gitter.csv"):
            zensus.lies_gitter(zip_pfad, "Einwohner")

    def test_nicht_ascii_ziffern_sind_gesperrt(self):
        pfad = self.schreibe("A;4000050;3000050;\u0663\r\n")  # arabisch-indische Ziffer 3
        self.assertIsNone(zensus.lies_gitter(pfad, "Einwohner")[(4000050, 3000050)])

    def test_bbox_filtert_frueh(self):
        pfad = self.schreibe("A;4000050;3000050;3\r\nB;4009950;3000050;4\r\n")
        gitter = zensus.lies_gitter(pfad, "Einwohner", bbox=(3999000, 2999000, 4001000, 3001000))
        self.assertEqual(list(gitter), [(4000050, 3000050)])

    def test_liest_aus_zip_und_waehlt_spalte(self):
        pfad = self.schreibe(f"A;4000050;3000050;10;{NULL};2;3;1;4\r\n",
                             spalten="GITTER_ID_100m;x_mp_100m;y_mp_100m;Insgesamt_Bevoelkerung;Unter18;a18bis29;a30bis49;a50bis64;a65undaelter")
        zip_pfad = pfad.with_suffix(".zip")
        self.addCleanup(zip_pfad.unlink)
        with zipfile.ZipFile(zip_pfad, "w") as z:
            z.write(pfad, "Unterordner/" + pfad.name)
            z.writestr("Unterordner/test_1km-Gitter.csv", "falsch")
        self.assertEqual(zensus.lies_gitter(zip_pfad, "a65undaelter")[(4000050, 3000050)], 4)


class ZellenTest(unittest.TestCase):
    # Gemeinde: Quadrat um (11.5, 52.1); zwei Ortsteile, links und rechts
    GEMEINDE = [quadrat(11.0, 52.0, 12.0, 52.2)]
    OT = [
        {"name": "West", "lon": 11.25, "lat": 52.1, "polys": [quadrat(11.0, 52.0, 11.5, 52.2)]},
        {"name": "Ost", "lon": 11.75, "lat": 52.1, "polys": [quadrat(11.5, 52.0, 12.0, 52.2)]},
    ]

    def zelle(self, lon, lat):
        x, y = geo3035.wgs84_zu_laea(lon, lat)
        return (round(x / 100) * 100 + 50, round(y / 100) * 100 + 50)

    def test_zelle_ohne_ew_faellt_raus(self):
        a, b = self.zelle(11.2, 52.1), self.zelle(11.3, 52.1)
        gesperrt = {}
        zellen = zensus.zellen_fuer_gemeinde({a: 5, b: None}, {a: 1, b: 1}, self.GEMEINDE, self.OT, gesperrt)
        self.assertEqual(len(zellen), 1)
        self.assertEqual(zellen[0]["ew"], 5)
        self.assertEqual(gesperrt["ew"], 1)

    def test_ab65_none_bleibt_none(self):
        a = self.zelle(11.2, 52.1)
        gesperrt = {}
        zellen = zensus.zellen_fuer_gemeinde({a: 5}, {a: None}, self.GEMEINDE, self.OT, gesperrt)
        self.assertEqual(len(zellen), 1)
        self.assertIsNone(zellen[0]["ab65"])
        self.assertEqual(gesperrt["ab65"], 1)

    def test_ab65_aus_zahlspalte(self):
        # ab65 wird unverändert aus der Zahlspalte „a65undaelter“ übernommen, nicht aus einem Anteil gerechnet.
        a = self.zelle(11.2, 52.1)
        zellen = zensus.zellen_fuer_gemeinde({a: 12}, {a: 4}, self.GEMEINDE, self.OT, {})
        self.assertEqual(zellen[0]["ab65"], 4)
        self.assertEqual(zellen[0]["ew"], 12)

    def test_ab65_groesser_ew_wird_begrenzt(self):
        # Der Zensus verändert kleine Werte zufällig; dann kann ab65 größer als ew sein. Begrenzung auf ew.
        a, b = self.zelle(11.2, 52.1), self.zelle(11.3, 52.1)
        zaehler = {}
        zellen = zensus.zellen_fuer_gemeinde({a: 3, b: 5}, {a: 4, b: 5}, self.GEMEINDE, self.OT, zaehler)
        self.assertEqual(sorted((z["ew"], z["ab65"]) for z in zellen), [(3, 3), (5, 5)])
        self.assertEqual(zaehler["ab65_begrenzt"], 1)

    def test_zelle_mit_null_einwohnern_faellt_raus(self):
        a, b = self.zelle(11.2, 52.1), self.zelle(11.3, 52.1)
        zaehler = {}
        zellen = zensus.zellen_fuer_gemeinde({a: 0, b: 2}, {a: 0, b: 1}, self.GEMEINDE, self.OT, zaehler)
        self.assertEqual([z["ew"] for z in zellen], [2])
        self.assertEqual(zaehler.get("ew", 0), 0)

    def test_ab65_fehlende_zeile_zaehlt_als_gesperrt(self):
        a = self.zelle(11.2, 52.1)
        gesperrt = {}
        zellen = zensus.zellen_fuer_gemeinde({a: 5}, {}, self.GEMEINDE, self.OT, gesperrt)
        self.assertIsNone(zellen[0]["ab65"])
        self.assertEqual(gesperrt["ab65"], 1)

    def test_zelle_ausserhalb_der_gemeinde_faellt_raus(self):
        draussen = self.zelle(13.0, 52.1)
        zellen = zensus.zellen_fuer_gemeinde({draussen: 9}, {draussen: 1}, self.GEMEINDE, self.OT, {})
        self.assertEqual(zellen, [])

    def test_ortsteil_nach_polygon(self):
        west, ost = self.zelle(11.2, 52.1), self.zelle(11.8, 52.1)
        zellen = zensus.zellen_fuer_gemeinde({west: 1, ost: 2}, {west: 0, ost: 0}, self.GEMEINDE, self.OT, {})
        je_ew = {z["ew"]: z["ot"] for z in zellen}
        self.assertEqual(je_ew, {1: 0, 2: 1})

    def test_zelle_ohne_ortsteil_nimmt_naechste_ortsmitte(self):
        # Ortsteile decken nur den Westen ab; Zelle im Osten gehört dann zur nächsten Ortsmitte.
        ot = [dict(self.OT[0]), {"name": "Nah", "lon": 11.9, "lat": 52.1, "polys": [quadrat(11.85, 52.05, 11.95, 52.15)]}]
        osten = self.zelle(11.7, 52.1)
        gesperrt = {}
        zellen = zensus.zellen_fuer_gemeinde({osten: 3}, {osten: 0}, self.GEMEINDE, ot, gesperrt)
        self.assertEqual(zellen[0]["ot"], 1)
        self.assertEqual(gesperrt["ohne_ortsteil"], 1)


if __name__ == "__main__":
    unittest.main()
