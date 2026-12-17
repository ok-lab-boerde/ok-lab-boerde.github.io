"""Tests für die Einrichtungen aus OpenStreetMap: Kategorien, Bezeichnungen, Export, Ort."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import einrichtungen as e


class KategorieTest(unittest.TestCase):
    def test_hausarzt(self):
        self.assertEqual(e.kategorie({"amenity": "doctors", "healthcare:speciality": "general;internal"}), "hausarzt")
        self.assertEqual(e.kategorie({"healthcare": "doctor", "healthcare:speciality": "general"}), "hausarzt")
        self.assertIsNone(e.kategorie({"amenity": "doctors"}))
        self.assertIsNone(e.kategorie({"healthcare": "doctor", "healthcare:speciality": "gynaecology"}))
        # nur ein ganzer Eintrag „general“ zählt, nicht ein Teilstück
        self.assertIsNone(e.kategorie({"amenity": "doctors", "healthcare:speciality": "generalist_surgery"}))

    def test_apotheke(self):
        self.assertEqual(e.kategorie({"amenity": "pharmacy"}), "apotheke")
        self.assertEqual(e.kategorie({"healthcare": "pharmacy"}), "apotheke")

    def test_lebensmittel(self):
        self.assertEqual(e.kategorie({"shop": "supermarket"}), "lebensmittel")
        self.assertEqual(e.kategorie({"shop": "convenience"}), "lebensmittel")
        self.assertIsNone(e.kategorie({"shop": "farm"}))
        self.assertIsNone(e.kategorie({"amenity": "vending_machine"}))

    def test_grundschule(self):
        self.assertEqual(e.kategorie({"amenity": "school", "name": "Grundschule Am Park"}), "grundschule")
        self.assertEqual(e.kategorie({"amenity": "school", "isced:level": "1;2"}), "grundschule")  # „beides“
        self.assertIsNone(e.kategorie({"amenity": "school", "name": "Sekundarschule Nord"}))
        self.assertIsNone(e.kategorie({"amenity": "school"}))

    def test_kita(self):
        self.assertEqual(e.kategorie({"amenity": "kindergarten"}), "kita")

    def test_ohne_fachrichtung(self):
        self.assertTrue(e.arzt_ohne_fachrichtung({"amenity": "doctors"}))
        self.assertTrue(e.arzt_ohne_fachrichtung({"healthcare": "doctor"}))
        self.assertFalse(e.arzt_ohne_fachrichtung({"amenity": "doctors", "healthcare:speciality": "dermatology"}))
        self.assertFalse(e.arzt_ohne_fachrichtung({"amenity": "pharmacy"}))


def einr(id_, kat, ort, lon=11.0, lat=52.2):
    return {"id": id_, "kat": kat, "ort": ort, "lon": lon, "lat": lat, "name": "Dr. Geheim"}


class BezeichnungTest(unittest.TestCase):
    def test_nummerierung(self):
        liste = [einr("node/12", "hausarzt", "Samswegen"), einr("node/9", "hausarzt", "Samswegen")]
        out = {x["id"]: x["label"] for x in e.bezeichnungen(liste)}
        self.assertEqual(out["node/9"], "Hausarztpraxis Samswegen 1")
        self.assertEqual(out["node/12"], "Hausarztpraxis Samswegen 2")

    def test_einzeln_ohne_nummer(self):
        out = e.bezeichnungen([einr("node/1", "apotheke", "Samswegen"), einr("node/2", "kita", "Samswegen")])
        self.assertEqual(sorted(x["label"] for x in out), ["Apotheke Samswegen", "Kita Samswegen"])

    def test_arten_texte(self):
        out = e.bezeichnungen([einr("node/1", "lebensmittel", "A"), einr("node/2", "grundschule", "B")])
        self.assertEqual(sorted(x["label"] for x in out), ["Grundschule B", "Lebensmittelgeschäft A"])

    def test_nummer_numerisch_nicht_textlich(self):
        liste = [einr("node/100", "kita", "X"), einr("node/20", "kita", "X")]
        out = {x["id"]: x["label"] for x in e.bezeichnungen(liste)}
        self.assertEqual(out["node/20"], "Kita X 1")


class ExportTest(unittest.TestCase):
    def test_kein_name_im_export(self):
        liste = e.bezeichnungen([einr("node/2", "kita", "X"), einr("node/1", "apotheke", "Y")])
        daten = e.export_daten(liste, "2026-12-16")
        for x in daten["einrichtungen"]:
            self.assertNotIn("name", x)
            self.assertEqual(set(x), {"id", "kat", "label", "lon", "lat"})
        self.assertEqual(daten["stand"], "2026-12-16")

    def test_sortierung(self):
        liste = e.bezeichnungen([einr("node/2", "kita", "X"), einr("node/9", "apotheke", "Y"), einr("node/1", "kita", "X")])
        ids = [x["id"] for x in e.export_daten(liste, "s")["einrichtungen"]]
        self.assertEqual(ids, ["node/9", "node/1", "node/2"])

    def test_deterministisch_kompakt(self):
        liste = e.bezeichnungen([einr("node/1", "kita", "Börde")])
        t = e.export_text(e.export_daten(liste, "2026-12-16"))
        self.assertIn("Börde", t)
        self.assertNotIn(", ", t)
        self.assertEqual(t, e.export_text(e.export_daten(liste, "2026-12-16")))


class OrtTest(unittest.TestCase):
    ORTE = [{"name": "Samswegen", "lon": 11.5, "lat": 52.2}, {"name": "Colbitz", "lon": 11.7, "lat": 52.3}]

    def test_addr_city(self):
        self.assertEqual(e.ort_bestimmen({"addr:city": "Wolmirstedt"}, 11.5, 52.2, self.ORTE), "Wolmirstedt")

    def test_gemeindename_faellt_auf_naechsten_ort(self):
        t = {"addr:city": "Niedere Börde"}
        self.assertEqual(e.ort_bestimmen(t, 11.51, 52.21, self.ORTE), "Samswegen")

    def test_suburb_vor_gemeindename(self):
        t = {"addr:city": "Niedere Börde", "addr:suburb": "Colbitz"}
        self.assertEqual(e.ort_bestimmen(t, 11.5, 52.2, self.ORTE), "Colbitz")

    def test_gemeindename_ohne_gross_klein(self):
        t = {"addr:city": "niedere börde"}
        self.assertEqual(e.ort_bestimmen(t, 11.51, 52.21, self.ORTE), "Samswegen")

    def test_naechster_place(self):
        self.assertEqual(e.ort_bestimmen({}, 11.69, 52.29, self.ORTE), "Colbitz")


class PfadTest(unittest.TestCase):
    def test_pruefliste_pfad(self):
        p = e.pruefliste_pfad()
        self.assertEqual(p.name, "simulator-einrichtungen.md")
        self.assertEqual(p.parent.name, "auftraege")


class GrenzeTest(unittest.TestCase):
    QUADRAT = [[[[11.0, 52.0], [11.1, 52.0], [11.1, 52.1], [11.0, 52.1], [11.0, 52.0]]]]

    def test_innen_null(self):
        self.assertEqual(e.distanz_zur_grenze_m(11.05, 52.05, self.QUADRAT), 0.0)

    def test_aussen_etwa_richtig(self):
        # 0,1 Grad Breite nördlich der Nordkante: etwa 11,1 km
        d = e.distanz_zur_grenze_m(11.05, 52.2, self.QUADRAT)
        self.assertAlmostEqual(d, 11120, delta=200)

    def test_ecke(self):
        d = e.distanz_zur_grenze_m(11.2, 52.2, self.QUADRAT)
        self.assertGreater(d, 11120)


def ant(*elemente):
    return {"osm3s": {"timestamp_osm_base": "2026-12-16T09:30:00Z"}, "elements": list(elemente)}


ORT_A = {"type": "node", "id": 99, "lon": 11.05, "lat": 52.05, "tags": {"place": "village", "name": "Ort A"}}


class DubletteTest(unittest.TestCase):
    def test_dublette_node_und_way_wird_zusammengefuehrt(self):
        a = {"type": "way", "id": 5, "center": {"lon": 11.0501, "lat": 52.0501},
             "tags": {"amenity": "pharmacy", "name": "Löwen  Apotheke"}}
        b = {"type": "node", "id": 700, "lon": 11.05, "lat": 52.05,
             "tags": {"amenity": "pharmacy", "name": "löwen apotheke", "addr:city": "Ort B"}}
        res = e.aufbereiten(ant(a, b, ORT_A), GrenzeTest.QUADRAT)
        self.assertEqual([x["id"] for x in res["einrichtungen"]], ["node/700"])
        self.assertEqual(res["einrichtungen"][0]["label"], "Apotheke Ort B")  # Tags des Punkts, keine Nummer
        self.assertEqual([(d["behalten"], d["entfallen"]) for d in res["doppelt"]], [("node/700", "way/5")])

    def test_dublette_ohne_name_wird_zusammengefuehrt(self):
        a = {"type": "way", "id": 5, "center": {"lon": 11.0501, "lat": 52.0501}, "tags": {"amenity": "kindergarten"}}
        b = {"type": "way", "id": 3, "center": {"lon": 11.05, "lat": 52.05},
             "tags": {"amenity": "kindergarten", "name": "Kita X"}}
        res = e.aufbereiten(ant(a, b, ORT_A), GrenzeTest.QUADRAT)
        self.assertEqual([x["id"] for x in res["einrichtungen"]], ["way/3"])  # kleinere ID, beide Flächen

    def test_nachbarn_mit_verschiedenem_namen_bleiben(self):
        a = {"type": "node", "id": 1, "lon": 11.0501, "lat": 52.0501, "tags": {"amenity": "pharmacy", "name": "Alpha"}}
        b = {"type": "node", "id": 2, "lon": 11.05, "lat": 52.05, "tags": {"amenity": "pharmacy", "name": "Beta"}}
        res = e.aufbereiten(ant(a, b, ORT_A), GrenzeTest.QUADRAT)
        self.assertEqual(len(res["einrichtungen"]), 2)
        self.assertEqual(res["doppelt"], [])

    def test_dublette_ueber_50m_bleibt(self):
        # 0,001 Grad Breite = rund 111 m
        a = {"type": "node", "id": 1, "lon": 11.05, "lat": 52.051, "tags": {"amenity": "pharmacy", "name": "Gleich"}}
        b = {"type": "way", "id": 2, "center": {"lon": 11.05, "lat": 52.05}, "tags": {"amenity": "pharmacy", "name": "Gleich"}}
        res = e.aufbereiten(ant(a, b, ORT_A), GrenzeTest.QUADRAT)
        self.assertEqual(len(res["einrichtungen"]), 2)

    def test_andere_kategorie_bleibt(self):
        a = {"type": "node", "id": 1, "lon": 11.05, "lat": 52.05, "tags": {"amenity": "pharmacy"}}
        b = {"type": "node", "id": 2, "lon": 11.05, "lat": 52.05, "tags": {"amenity": "kindergarten"}}
        self.assertEqual(len(e.aufbereiten(ant(a, b, ORT_A), GrenzeTest.QUADRAT)["einrichtungen"]), 2)


class ElementeTest(unittest.TestCase):
    def test_punkt_und_center(self):
        self.assertEqual(e.element_punkt({"type": "node", "lon": 1, "lat": 2}), (1, 2))
        self.assertEqual(e.element_punkt({"type": "way", "center": {"lon": 3, "lat": 4}}), (3, 4))
        self.assertIsNone(e.element_punkt({"type": "relation"}))

    def test_aufbereiten(self):
        antwort = {"osm3s": {"timestamp_osm_base": "2026-12-16T09:30:00Z"}, "elements": [
            {"type": "node", "id": 1, "lon": 11.05, "lat": 52.05, "tags": {"amenity": "pharmacy", "name": "Apo"}},
            {"type": "node", "id": 2, "lon": 11.05, "lat": 52.06, "tags": {"amenity": "doctors", "name": "Dr. X"}},
            {"type": "way", "id": 3, "center": {"lon": 11.2, "lat": 52.05}, "tags": {"shop": "supermarket"}},
            {"type": "node", "id": 4, "lon": 15.0, "lat": 52.05, "tags": {"shop": "supermarket"}},
            {"type": "node", "id": 5, "lon": 11.06, "lat": 52.05, "tags": {"place": "village", "name": "Ort A"}},
        ]}
        poly = GrenzeTest.QUADRAT
        res = e.aufbereiten(antwort, poly, puffer_km=25, gemeinde_name="Niedere Börde")
        self.assertEqual(res["stand"], "2026-12-16")
        ids = {x["id"]: x for x in res["einrichtungen"]}
        self.assertEqual(set(ids), {"node/1", "way/3"})  # node/4 zu weit, node/2 ohne Fachrichtung
        self.assertTrue(ids["node/1"]["innen"])
        self.assertFalse(ids["way/3"]["innen"])
        self.assertEqual(ids["node/1"]["ort"], "Ort A")
        self.assertEqual([x["id"] for x in res["ohne_fachrichtung"]], ["node/2"])


if __name__ == "__main__":
    unittest.main()
