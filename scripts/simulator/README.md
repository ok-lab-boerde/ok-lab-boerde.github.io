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
Der Server läuft dann unter `http://localhost:8080`.
Genutzt werden `/api/v1/one-to-many` (zu Fuß, Rad, Auto; per POST, weil die Ziellisten zu lang für die Adresszeile sind)
und `/api/experimental/one-to-many-intermodal` (Bus und Bahn).

Tatsächlich genutzte Befehle (Windows, Git Bash; Arbeitsordner `scripts/simulator/.cache/motis/`):

```
# 1. Paket entpacken nach bin/ (motis-windows.zip, v2.11.4)
python -c "import zipfile;zipfile.ZipFile('motis-windows.zip').extractall('bin')"
# 2. config.yml erzeugen (nur OSM, Straßenrouting)
./bin/motis.exe config ../sachsen-anhalt-261215.osm.pbf
# 3. config.yml von Hand kürzen und Grenzen anheben (siehe unten), dann importieren (rund 6 Sekunden ohne Fahrplan)
./bin/motis.exe import
# 4. Server starten (Standard: Port 8080, Daten aus data/)
./bin/motis.exe server
```

Mit dem Fahrplan: in Schritt 2 die GTFS-Datei zusätzlich nennen (`motis config <osm> <gtfs.zip>`), Schritt 3 und 4 wie oben.

`config.yml` für die Wegezeiten (Kacheln und Geokodierung werden nicht gebraucht und sind ausgeschaltet):

```
osm: ../sachsen-anhalt-261215.osm.pbf
elevators: false
street_routing: true
osr_footpath: false
geocoding: false
reverse_geocoding: false
limits:
  onetomany_max_many: 2000        # Standard 128, wir fragen 844 Ziele auf einmal
  street_routing_max_direct_seconds: 21600   # Standard, mehr als die 5.400 s (90 Minuten) die wir brauchen
  max_max_matching_distance: 500  # Standard 250
```

Wichtig: Der Server liest `data/config.yml`, nicht die Datei daneben. `motis import` kopiert die `config.yml` dorthin.
Die Grenzen stehen unter `limits:` (nicht unter `server:`); wer sie nachträglich ändert, ändert sie in `data/config.yml`
und startet den Server neu. Den Server beenden: Prozess-ID mit `powershell -Command "(Get-Process motis).Id"` lesen und
`Stop-Process -Id <id>` ausführen.

## Reihenfolge der Wegezeiten

1. MOTIS wie oben starten.
2. `python scripts/simulator/zeiten.py`: rechnet `fuss`, `rad`, `auto` für alle Zellen und schreibt
   `was-waere-wenn/niedere-boerde/zeiten.json`. Fortschritt in `.cache/zeiten-alle-<modus>.json`; ein abgebrochener
   Lauf setzt dort fort. `--limit 10` ist ein Probelauf ohne Ausgabe. Rund 3,5 Minuten je Modus.
3. GTFS-Ausschnitt: das DELFI-GTFS (ganz Deutschland, 674 MB, `stop_times.txt` 4,8 GB) wird nicht ganz importiert.
   `python scripts/simulator/gtfs_linien.py ausschnitt .cache/<delfi>.zip .cache/gtfs/ausschnitt.zip` behält alle Fahrten
   mit mindestens einer Haltestelle in der Gemeinde-Box plus 40 km Rand (ganz, mit allen Halten) und nur, was sie
   brauchen (Haltestellen samt Eltern, Linien, Betreiber, Kalender, Frequenzen, Umstiege). shapes, pathways und levels
   entfallen. Dauer rund 3 Minuten, Ergebnis rund 6 MB.
4. MOTIS mit Fahrplan: `motis config <osm> ../../gtfs/ausschnitt.zip` in `.cache/motis/oev/`, `config.yml` kürzen
   (kein `tiles`, Geokodierung aus, `railviz: false`, `with_shapes: false`, `num_days: 120`, `limits.onetomany_max_many: 2000`,
   `server: {host: 127.0.0.1, port: 8080, n_threads: 8}`), dann `motis import -d data-oev` (rund 8 Sekunden) und
   `motis server -d data-oev`.
5. `python scripts/simulator/zeiten.py --nur-oev` (ergänzt `modi.oev` in `zeiten.json`). Der Endpunkt
   `/api/experimental/one-to-many-intermodal` kennt nur GET; die Ziele gehen in Stapeln zu 280 (Adresszeile höchstens
   etwa 8.000 Zeichen). Abfrage: `one`, `many`, `time` (= `OEV_ABFAHRT`), `arriveBy=false`, `maxTravelTime=90`,
   `maxMatchingDistance=250`, `preTransitModes=WALK`, `postTransitModes=WALK`, `directMode=WALK`. Antwort:
   `street_durations` und `transit_durations`, je ein Eintrag je Ziel (wird geprüft); es gilt das Minimum.
6. `python scripts/simulator/gtfs_linien.py linien .cache/gtfs/ausschnitt.zip --out was-waere-wenn/niedere-boerde/linien.json`
   schreibt die Buslinien in der Gemeinde. Routen mit gleichem Kurznamen (Richtungen, Varianten) gelten als eine Linie.
   `route_id` ist der dateisichere Kurzname (Buchstaben, Ziffern, `-`, `_`), `gtfs_ids` nennt die Routen im Fahrplan.

Schonender Betrieb (Rechner nicht überlasten): `zeiten.py --parallel 2` (Standard), MOTIS-Server mit `n_threads: 8`
(Hälfte der 16 logischen Kerne), MOTIS und Python mit Windows-Priorität „Unter normal“.

### Linien-Szenario (Buslinie wegnehmen)

`python scripts/simulator/linien_lauf.py --bericht <datei.md>` erledigt für jede Linie aus `linien.json`:
GTFS ohne die Linie (`gtfs_ohne_linie`, alle `gtfs_ids`) erzeugen, MOTIS auf Port 8081 neu importieren und starten
(`data-ohne`, Priorität „Unter normal“), `zeiten.py --nur-oev --ohne-linie <route_id>` mit `MOTIS_URL=http://127.0.0.1:8081`
laufen lassen, Server beenden, 60 Sekunden Pause. Ergebnis: `was-waere-wenn/niedere-boerde/ohne-linie/<route_id>.json`
(nur Modus `oev`). Der Lauf setzt fort: Linien mit vorhandener Ausgabedatei werden übersprungen, innerhalb einer Linie
zählt der Zellen-Cache. Logs je Linie unter `.cache/logs/`. Der erste Basis-Server (Port 8080) muss dafür nicht laufen.

## Format von `zeiten.json`

`{"stand", "abfahrt", "modi": {"<modus>": {"<kategorie>": [je Zelle], "ortsmitte": [je Zelle]}}}`.
Je Zelle und Kategorie eine flache Liste `[idx, minuten, idx, minuten, …]`, aufsteigend nach Minuten, höchstens 5 Paare.
`idx` zählt in der gesamten Liste `einrichtungen` aus `einrichtungen.json` (nicht in der Kategorie). Minuten sind ganze
Zahlen, Höchstzeit 90; Ziele, die länger dauern oder nicht erreichbar sind, fehlen. `ortsmitte` je Zelle:
Minuten oder `null` je Ortsteil, in der Reihenfolge von `zellen.json` → `ortsteile`.

## Offene Punkte

- Zensus: Lizenz (dl-de/by-2-0), Quellenvermerk, Spalten und EPSG:3035 sind aus den Datensatzbeschreibungen bestätigt.
  „–“ in den Werte-Spalten heißt dort „genau Null oder auf Null geändert“ und wird als 0 gelesen. Gesperrte Werte
  kommen in den Dateien nicht vor (andere Nicht-Zahlen würden als gesperrt gelesen). Die Download-Adressen beider ZIPs
  stehen in `region.py`. Offen: die amtliche Einwohnerzahl der Gemeinde (Zensus 2022) ist noch nicht aus einer Primärquelle belegt.
- DELFI-GTFS: Anmeldung auf opendata-oepnv.de nötig; Download-URL, Dateiname und Version von CC BY sind offen.
- Geofabrik-Auszug: nur von Hand laden (siehe oben).
- MOTIS: Straßenrouting geprüft (Fuß, Rad, Auto); Bus und Bahn erst mit dem DELFI-Fahrplan prüfbar.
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
3. `zeiten.py` und `gtfs_linien.py`: siehe unten.

## Neuberechnung

Zweimal im Jahr: nach Fahrplanwechsel im Dezember und im Sommer. Dann Fahrplandatum `OEV_ABFAHRT`
neu wählen (Dienstag, Schultag, im Fahrplanzeitraum) und alle Schritte neu laufen lassen.

## Tests

`python -m unittest discover -s scripts/simulator/tests`
