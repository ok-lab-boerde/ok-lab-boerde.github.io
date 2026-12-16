# Simulator „Was wäre, wenn …“ (Niedere Börde)

Zeigt, wie viele Menschen eine Einrichtung oder Buslinie in der gewählten Zeit erreichen können, und was sich ändert,
wenn man sie wegnimmt. Die Skripte rechnen die Wegezeiten vor, die Seite rechnet im Browser nur noch nach.
Alles Gemeindebezogene steht in `region.py`. Die Seite ist in der Vorschau-Phase (`noindex`).

## Quellen

| Quelle | Lizenz | Stand der Prüfung |
|---|---|---|
| Zensus 2022, Gitterzellen 100 m (Einwohner, Anteil ab 65), Statistische Ämter des Bundes und der Länder | Open Data, freie Nutzung mit Quellenangabe (Wortlaut noch zu prüfen) | 16.12.2026 |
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

- Zensus: Wortlaut des Quellenvermerks, Spaltennamen, Kennzeichen für gesperrte Werte und Koordinatensystem sind nur aus der
  Datensatzbeschreibung (XLSX) oder dem ZIP zu bestätigen. Bisher nur Drittquellen (EPSG:3035).
- Die Ab-65-Datei enthält einen Anteil, keine Zahl. Entscheidung nötig, ob eine Altersgruppen-Datei mit Zahlen besser passt.
- DELFI-GTFS: Anmeldung auf opendata-oepnv.de nötig; Download-URL, Dateiname und Version von CC BY sind offen.
- Geofabrik-Auszug: nur von Hand laden (siehe oben).
- MOTIS: Startbefehle und Serverwerte (z. B. Höchstzahl der Ziele) sind noch nicht geprüft.
- Ferientermine Sachsen-Anhalt: nur aus Ferienportalen, amtliche Seite war nicht abrufbar.

## Reihenfolge der Skripte

Folgt mit den nächsten Aufgaben (Zensus-Zellen, Einrichtungen aus OSM, Wegezeiten, Ausgabe als JSON).

## Neuberechnung

Zweimal im Jahr: nach Fahrplanwechsel im Dezember und im Sommer. Dann Fahrplandatum `OEV_ABFAHRT`
neu wählen (Dienstag, Schultag, im Fahrplanzeitraum) und alle Schritte neu laufen lassen.

## Tests

`python -m unittest discover -s scripts/simulator/tests`
