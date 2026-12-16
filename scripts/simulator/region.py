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

# Dateinamen der Zensus-ZIPs in scripts/simulator/.cache/zensus/ (Gitter 100 m, EPSG:3035)
# einwohner: Spalte „Einwohner“; ab65: Spalte „a65undaelter“ (Zahl der Personen ab 65, keine Anteilsdatei)
ZENSUS_DATEIEN = {
    "einwohner": "Zensus2022_Bevoelkerungszahl.zip",
    "ab65": "Alter_in_5_Altersklassen.zip",
}

# Öffentlich gezeigt werden nur name, url, lizenz und stand. Interne Notizen gehören nach "intern"
# (wird nie ausgegeben); "nur_mit_modus" blendet eine Quelle aus, solange es diese Zeiten nicht gibt.
QUELLEN = [
    {
        "name": "Zensus 2022, Gitterzellen 100 m (Bevölkerungszahl; Alter in 5 Altersklassen)",
        "url": "https://www.destatis.de/DE/Themen/Gesellschaft-Umwelt/Bevoelkerung/Zensus2022/_inhalt.html",
        # Wortlaut aus den Datensatzbeschreibungen (XLSX) beider ZIPs, geprüft 16.12.2026.
        # Quellenvermerk dort: „© Statistische Ämter des Bundes und der Länder, 2024“ (Bevölkerungszahl)
        # bzw. „… 2025“ (Altersklassen).
        "lizenz": "© Statistische Ämter des Bundes und der Länder, Datenlizenz Deutschland – Namensnennung – Version 2.0 (dl-de/by-2-0)",
        "stand": "Stichtag 15.05.2022; Bevölkerungszahl Version 2 vom 30.09.2024, Altersklassen Version 2 vom 08.07.2025",
        "intern": "Lizenz und Quellenvermerk geprüft am 16.12.2026.",
        # Downloads; die XLSX nennt keine URL. Beide Adressen vom Controller mit HTTP 200 bestätigt.
        "download_einwohner": "https://www.destatis.de/static/DE/zensus/gitterdaten/Zensus2022_Bevoelkerungszahl.zip",
        "download_alter": "https://www.destatis.de/static/DE/zensus/gitterdaten/Alter_in_5_Altersklassen.zip",
    },
    {
        "name": "DELFI Sollfahrplandaten (GTFS)",
        "url": "https://www.opendata-oepnv.de/ht/de/organisation/delfi/startseite?tx_vrrkit_view%5Bdataset_name%5D=deutschlandweite-sollfahrplandaten-gtfs&tx_vrrkit_view%5Baction%5D=details&tx_vrrkit_view%5Bcontroller%5D=View",
        "lizenz": "CC BY (DELFI e.V.)",
        "stand": "Fahrplan 28.11.2026–31.03.2027, Export 12.12.2026",
        # Nur auf der Seite, wenn Zeiten für Bus und Bahn vorliegen (build.py)
        "nur_mit_modus": "oev",
        "intern": "CC-BY-Version in der Beschreibung nicht genannt. Beschreibung (PDF im ZIP): „Lizenz: CC-BY“, „Lizenzpflichtig (derzeit ohne Gebühren)“. Anmeldung auf opendata-oepnv.de nötig.",
    },
    {
        "name": "OpenStreetMap, Auszug Sachsen-Anhalt (Geofabrik) und Overpass",
        "url": "https://download.geofabrik.de/europe/germany/sachsen-anhalt.html",
        "lizenz": "© OpenStreetMap-Mitwirkende (ODbL)",
        "stand": "Geofabrik-Auszug vom 15.12.2026; Einrichtungen per Overpass, Stand 16.12.2026",
    },
    {
        "name": "Gemeindegrenze Niedere Börde, VG250",
        "url": "https://sgx.geodatenzentrum.de/wfs_vg250",
        "lizenz": "© GeoBasis-DE / BKG (VG250), dl-de/by-2-0",
        "stand": "21.11.2026",
    },
    {
        "name": "MOTIS (Routing-Software, lokal betrieben)",
        "url": "https://github.com/motis-project/motis",
        "lizenz": "MIT",
        "stand": "Version 2.11.4 vom 21.10.2026",
    },
]
