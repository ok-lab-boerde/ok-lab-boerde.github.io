"""Prüft, dass die Festlegungen in region.py in sich stimmen."""
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import region


class RegionTest(unittest.TestCase):
    def test_region_konsistent(self):
        self.assertEqual(set(region.SCHWELLEN), set(region.MODI))
        for modus, minuten in region.SCHWELLEN.items():
            self.assertIn(minuten, region.SCHWELLEN_AUSWAHL, modus)
        self.assertEqual(region.KATEGORIEN,
                         ["hausarzt", "apotheke", "lebensmittel", "grundschule", "kita"])
        self.assertEqual(region.MODI, ["fuss", "rad", "oev", "auto"])
        for quelle in region.QUELLEN:
            self.assertTrue(quelle.get("url"), quelle)
            self.assertTrue(quelle.get("lizenz"), quelle)

    def test_gemeinde_und_zensus(self):
        self.assertEqual(region.GEMEINDE_AGS, "15083390")
        self.assertEqual(region.GEMEINDE_SLUG, "niedere-boerde")
        self.assertEqual(set(region.ZENSUS_DATEIEN), {"einwohner", "ab65"})

    def test_abfahrt_ist_dienstag_8_uhr(self):
        abfahrt = datetime.fromisoformat(region.OEV_ABFAHRT)
        self.assertEqual(abfahrt.weekday(), 1)  # Dienstag
        self.assertEqual((abfahrt.hour, abfahrt.minute), (8, 0))
        self.assertTrue(datetime(2027, 1, 4).date() <= abfahrt.date() <= datetime.fromisoformat(region.FAHRPLAN_GUELTIG_BIS).date())


if __name__ == "__main__":
    unittest.main()
