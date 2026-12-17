"""Tests für zeiten.py (ohne MOTIS-Server)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import zeiten


class TopKTest(unittest.TestCase):
    def test_top_k_sortiert_und_kuerzt(self):
        self.assertEqual(zeiten.top_k([(0, 12.4), (1, None), (2, 3.6), (3, 30.0)], 2), [2, 4, 0, 12])

    def test_top_k_alles_none(self):
        self.assertEqual(zeiten.top_k([(0, None), (1, None)], 5), [])

    def test_top_k_leer(self):
        self.assertEqual(zeiten.top_k([], 5), [])

    def test_top_k_ueber_hoechstzeit_entfaellt(self):
        self.assertEqual(zeiten.top_k([(0, 90.4), (1, 91.0), (2, 89.6)], 5), [2, 90, 0, 90])


class HilfenTest(unittest.TestCase):
    def test_minuten_aus_antwort(self):
        # Sekunden -> Minuten; leeres Objekt = keine Route
        self.assertEqual(zeiten.minuten_aus_antwort([{"duration": 600}, {}, {"duration": 91}]), [10.0, None, 91 / 60])

    def test_antwortlaenge_falsch_gibt_klare_meldung(self):
        with self.assertRaises(RuntimeError) as ctx:
            zeiten.minuten_aus_antwort([{"duration": 60}], 3, "Zelle 7, Modus rad")
        self.assertIn("Zelle 7, Modus rad", str(ctx.exception))
        with self.assertRaises(RuntimeError) as ctx:
            zeiten.minuten_aus_antwort({"error": "x"}, 3, "Zelle 2, Modus auto")
        self.assertIn("Zelle 2, Modus auto", str(ctx.exception))

    def test_minuten_oev_minimum(self):
        antwort = {
            "street_durations": [{"duration": 1200}, {}, {}],
            "transit_durations": [[{"duration": 600, "transfers": 0}], [], [{"duration": 900}, {"duration": 700}]],
        }
        self.assertEqual(zeiten.minuten_aus_oev(antwort, 3, "Zelle 1, Modus oev"), [10.0, None, 700 / 60])

    def test_oev_antwortlaenge_falsch_gibt_klare_meldung(self):
        gut = {"street_durations": [{}, {}], "transit_durations": [[], []]}
        self.assertEqual(zeiten.minuten_aus_oev(gut, 2, "Zelle 4, Modus oev"), [None, None])
        for schlecht in ({"street_durations": [{}], "transit_durations": [[], []]},
                         {"street_durations": [{}, {}], "transit_durations": [[]]},
                         {"error": "x"}, []):
            with self.assertRaises(RuntimeError) as ctx:
                zeiten.minuten_aus_oev(schlecht, 2, "Zelle 4, Modus oev")
            self.assertIn("Zelle 4, Modus oev", str(ctx.exception))

    def test_ort_param(self):
        self.assertEqual(zeiten.ort_param(11.5, 52.25), "52.25;11.5")

    def test_zeile_baut_top_k_und_ortsmitte(self):
        # 3 Einrichtungen (kat a: idx 0,2; kat b: idx 1), 2 Ortsmitten
        kat_idx = {"a": [0, 2], "b": [1]}
        minuten = [5.0, None, 10.0, 7.0, None]  # 3 Einrichtungen + 2 Ortsmitten
        zeile = zeiten.zeile(minuten, kat_idx, 3, 5)
        self.assertEqual(zeile["a"], [0, 5, 2, 10])
        self.assertEqual(zeile["b"], [])
        self.assertEqual(zeile["ortsmitte"], [7, None])


if __name__ == "__main__":
    unittest.main()
