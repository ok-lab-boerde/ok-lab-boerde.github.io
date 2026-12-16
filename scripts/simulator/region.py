"""Festlegungen für den Simulator „Was wäre, wenn …“ der Gemeinde Niedere Börde.

Alles Gemeindebezogene steht hier, nicht in den anderen Skripten.
Stand der Quellenprüfung: 16.12.2026 (siehe README.md).
"""

GEMEINDE_AGS = "15083390"  # Amtlicher Gemeindeschlüssel, VG250 (scripts/orte/.cache/gemeinden_vg250.json)
GEMEINDE_SLUG = "niedere-boerde"
GEMEINDE_NAME = "Niedere Börde"

PUFFER_KM = 25  # Einrichtungen bis 25 km um die Gemeindegrenze
TOP_K = 5       # je Zelle, Verkehrsmittel und Kategorie die 5 schnellsten Einrichtungen

KATEGORIEN = ["hausarzt", "apotheke", "lebensmittel", "grundschule", "kita"]
MODI = ["fuss", "rad", "oev", "auto"]  # oev = „Bus und Bahn“

# Voreingestellte Schwellen in Minuten
SCHWELLEN = {"fuss": 15, "rad": 15, "oev": 30, "auto": 15}
SCHWELLEN_AUSWAHL = [10, 15, 20, 30, 45, 60]

# Abfahrt für Bus und Bahn: Dienstag, Schultag in Sachsen-Anhalt, außerhalb der Ferien,
# im Fahrplanzeitraum der DELFI-Daten (bis einschließlich 31.03.2027).
# Winterferien Sachsen-Anhalt 2027: 01.02. bis 06.02. (Ferienportale, amtliche Seite nicht abrufbar).
OEV_ABFAHRT = "2027-01-12T08:00:00+01:00"
FAHRPLAN_GUELTIG_BIS = "2027-03-31"  # letzter Tag der DELFI-Fahrpläne (Stand 12.12.2026)

MOTIS_URL = "http://localhost:8080"

# Vorschau-Phase: noindex, keine Kachel, nicht in der Sitemap (öffentlich erst in Task 8)
VORSCHAU = True

# Dateinamen der Zensus-ZIPs in scripts/simulator/.cache/ (Gitter 100 m, EPSG:3035)
ZENSUS_DATEIEN = {
    "einwohner": "Zensus2022_Bevoelkerungszahl.zip",
    "ab65": "Anteil_ab_65-jaehrige_in_Gitterzellen.zip",
}

QUELLEN = [
    {
        "name": "Zensus 2022, Gitterzellen (Bevölkerungszahl, Anteil ab 65-Jährige)",
        "url": "https://www.destatis.de/DE/Themen/Gesellschaft-Umwelt/Bevoelkerung/Zensus2022/_inhalt.html",
        # Lizenzwortlaut steht nur in der Datensatzbeschreibung (XLSX); hier der bestätigte Stand der Seite.
        "lizenz": "Open Data, freie Nutzung mit Quellenangabe: Statistische Ämter des Bundes und der Länder (Wortlaut noch zu prüfen)",
        "stand": "2026-12-16, Lizenzwortlaut offen",
    },
    {
        "name": "DELFI Sollfahrplandaten (GTFS)",
        "url": "https://www.opendata-oepnv.de/ht/de/organisation/delfi/startseite?tx_vrrkit_view%5Bdataset_name%5D=deutschlandweite-sollfahrplandaten-gtfs&tx_vrrkit_view%5Baction%5D=details&tx_vrrkit_view%5Bcontroller%5D=View",
        # Offen: Anmeldung nötig, Download-URL, Dateiname und CC-BY-Version sind noch nicht bestätigt.
        "lizenz": "CC BY (Creative Commons Namensnennung), Version offen",
        "stand": "2026-12-12 (Fahrpläne bis 31.03.2027), Download offen: Anmeldung, URL, Dateiname",
    },
    {
        "name": "OpenStreetMap, Auszug Sachsen-Anhalt (Geofabrik) und Overpass",
        "url": "https://download.geofabrik.de/europe/germany/sachsen-anhalt.html",
        "lizenz": "© OpenStreetMap-Mitwirkende (ODbL)",
        "stand": "2026-12-15 (Geofabrik-Auszug)",
    },
    {
        "name": "Gemeindegrenze Niedere Börde, VG250",
        "url": "https://sgx.geodatenzentrum.de/wfs_vg250",
        "lizenz": "© GeoBasis-DE / BKG (VG250), dl-de/by-2-0",
        "stand": "2026-11-21",
    },
    {
        "name": "MOTIS (Routing-Software, lokal betrieben)",
        "url": "https://github.com/motis-project/motis",
        "lizenz": "MIT",
        "stand": "v2.11.4 (2026-10-21)",
    },
]
