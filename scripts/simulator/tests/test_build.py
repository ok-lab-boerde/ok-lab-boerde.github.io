"""Prüft die Hilfen der Seite: Abfahrtszeit als Text und Linien ohne Wirkung."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

# Unter eigenem Namen laden: „build“ heißt auch scripts/orte/build.py (von einrichtungen.py genutzt).
_PFAD = Path(__file__).resolve().parent.parent / "build.py"
_spec = importlib.util.spec_from_file_location("simulator_build", _PFAD)
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)


class BuildTest(unittest.TestCase):
    def test_abfahrt_text(self):
        self.assertEqual(build.abfahrt_text("2027-01-12T08:00:00+01:00"), "Dienstag, 12. Januar 2027, 8:00 Uhr")
        self.assertEqual(build.abfahrt_text("2027-03-02T17:05:00+01:00"), "Dienstag, 2. März 2027, 17:05 Uhr")

    def test_linien_ohne_wirkung(self):
        oev = {"hausarzt": [[0, 20]], "ortsmitte": [[5, None]]}
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "ohne-linie").mkdir()
            (d / "linien.json").write_text(json.dumps([{"route_id": "1"}, {"route_id": "2"}, {"route_id": "3"}]))
            (d / "ohne-linie" / "1.json").write_text(json.dumps({"modi": {"oev": oev}}))
            (d / "ohne-linie" / "2.json").write_text(json.dumps({"modi": {"oev": {"hausarzt": [[0, 35]], "ortsmitte": [[5, None]]}}}))
            # Linie 3 hat keine Datei: zählt nicht als „ohne Wirkung“
            alt = build.DATEN
            build.DATEN = d
            try:
                self.assertEqual(build.linien_ohne_wirkung({"modi": {"oev": oev}}), ["1"])
                self.assertEqual(build.linien_ohne_wirkung({"modi": {}}), [])
            finally:
                build.DATEN = alt


if __name__ == "__main__":
    unittest.main()
