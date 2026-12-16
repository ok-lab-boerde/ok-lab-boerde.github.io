# Simulator „Was wäre, wenn …“ (Niedere Börde)

Zeigt, wie viele Menschen eine Einrichtung oder Buslinie in der gewählten Zeit erreichen können, und was sich ändert,
wenn man sie wegnimmt. Die Skripte rechnen die Wegezeiten vor, die Seite rechnet im Browser nur noch nach.
Alles Gemeindebezogene steht in `region.py`. Die Seite ist in der Vorschau-Phase (`noindex`).

## Quellen

| Quelle | Lizenz | Stand der Prüfung |
|---|---|---|
| Zensus 2022, Gitterzellen 100 m (Einwohner; Alter in 5 Altersklassen, Spalte „65 und älter“ als Zahl), © Statistische Ämter des Bundes und der Länder | dl-de/by-2-0 (Datensatzbeschreibung), Stichtag 15.05.2022 | 16.12.2026 |
| DELFI-Sollfahrplandaten (GTFS), opendata-oepnv.de, Anmeldung nötig | CC BY | 16.12.2026, Fahrpläne bis 31.03.2027 |
| OpenStreetMap, Auszug Sachsen-Anhalt von Geofabrik und Overpass | © OpenStreetMap-Mitwirkende (ODbL) | 16.12.2026 |
| Gemeindegrenze, VG250 | © GeoBasis-DE / BKG, dl-de/by-2-0 | Cache vom 21.11.2026 |
| MOTIS (Routing, lokal) | MIT | v2.11.4 |

Rohdaten kommen nach `scripts/simulator/.cache/` (nicht im Repo).

## MOTIS lokal starten

MOTIS v2.11.4 hat ein Windows-Paket (`motis-windows.zip`), WSL oder Docker sind nicht nötig.
Es braucht den OSM-Auszug (`sachsen-anhalt-latest.osm.pbf`, Geofabrik, 170 MB) und die DELFI-GTFS-Datei.
Die robots.txt von Geofabrik sperrt `*.osm.pbf` für automatische Abrufe. Die Datei deshalb von Hand im Browser laden
oder bei Geofabrik um Erlaubnis bitten. Kein Skript darf sie automatisch abrufen.
Ablauf (Befehle nach dem ersten echten Lauf hier ergänzen): entpacken, `motis config <osm> <gtfs>`,
`motis import`, `motis server`. Der Server läuft dann unter `http://localhost:8080`.
Genutzt werden `/api/v1/one-to-many` (zu Fuß, Rad, Auto) und `/api/experimental/one-to-many-intermodal` (Bus und Bahn).

## Offene Punkte

- Zensus: Lizenz (dl-de/by-2-0), Quellenvermerk, Spalten und EPSG:3035 sind aus den Datensatzbeschreibungen bestätigt.
  „–“ in den Werte-Spalten heißt dort „genau Null oder auf Null geändert“ und wird als 0 gelesen. Gesperrte Werte
  kommen in den Dateien nicht vor (andere Nicht-Zahlen würden als gesperrt gelesen). Die Download-Adressen beider ZIPs
  stehen in `region.py`. Offen: die amtliche Einwohnerzahl der Gemeinde (Zensus 2022) ist noch nicht aus einer Primärquelle belegt.
- DELFI-GTFS: Anmeldung auf opendata-oepnv.de nötig; Download-URL, Dateiname und Version von CC BY sind offen.
- Geofabrik-Auszug: nur von Hand laden (siehe oben).
- MOTIS: Startbefehle und Serverwerte (z. B. Höchstzahl der Ziele) sind noch nicht geprüft.
- Ferientermine Sachsen-Anhalt: nur aus Ferienportalen, amtliche Seite war nicht abrufbar.

## So wird gerechnet (Zensus-Zellen)

Der Zensus verändert kleine Werte zufällig (Cell-Key-Methode). Deshalb kann in einzelnen Zellen die Zahl ab 65 größer
sein als die Einwohnerzahl. Sie wird dann auf die Einwohnerzahl begrenzt; die Zahl dieser Zellen steht in
`zellen.json` als `ab65_begrenzt`.

## Reihenfolge der Skripte

1. `python scripts/simulator/zensus.py`: liest die Zensus-ZIPs aus `.cache/zensus/` und schreibt
   `was-waere-wenn/niedere-boerde/zellen.json` (Zellen der Gemeinde mit Einwohnern, Ab-65 und Ortsteil).
   Braucht die Caches `scripts/orte/.cache/` (Gemeindegrenze, Ortsteile, Ortspunkte).
2. `python scripts/simulator/einrichtungen.py`: fragt Overpass (Gemeinde-Bounding-Box plus 25 km) nach Hausarztpraxen,
   Apotheken, Lebensmittelgeschäften, Grundschulen und Kitas, behält alles bis 25 km um die Gemeindegrenze und schreibt
   `was-waere-wenn/niedere-boerde/einrichtungen.json` (nur Label, keine Namen). Die Overpass-Antwort liegt in
   `.cache/overpass_einrichtungen.json` und wird wiederverwendet; `--neu` fragt neu ab. Schreibt außerdem die private
   Prüfliste `docs/auftraege/simulator-einrichtungen.md` im Hauptordner (nie committen). Hausarzt heißt:
   Arztpraxis mit `healthcare:speciality` = `general`; Praxen ganz ohne Fachrichtung stehen nur in der Prüfliste.
3. Folgt mit den nächsten Aufgaben (Wegezeiten, Ausgabe als JSON).

## Neuberechnung

Zweimal im Jahr: nach Fahrplanwechsel im Dezember und im Sommer. Dann Fahrplandatum `OEV_ABFAHRT`
neu wählen (Dienstag, Schultag, im Fahrplanzeitraum) und alle Schritte neu laufen lassen.

## Tests

`python -m unittest discover -s scripts/simulator/tests`
