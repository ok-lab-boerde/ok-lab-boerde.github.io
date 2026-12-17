# OK Lab Börde – Hinweise für Claude

Offenes Daten-Lab für den Landkreis Börde (AGS 15083). Die Website liegt unter https://oklab-boerde.de
(GitHub Pages, Repo `ok-lab-boerde/ok-lab-boerde.github.io`). Was wo liegt, steht in der [README.md](README.md).
Für Datenquellen, Lizenzen und die Lab-Strategie gibt es den Skill `oklab-opendata`.
Schwesterprojekt mit demselben Aufbau: OK Lab Harz (`ok-lab-harz/ok-lab-harz.github.io`). Dort steht alles
Kreisbezogene in `scripts/region.py`. Hier in der Börde sind diese Werte noch fest in den Skripten eingetragen.

## Grundsätze

- **Statisch, ohne Build-Schritt.** HTML, CSS und JS liegen direkt im Repo. Python-Skripte unter `scripts/`
  rechnen die Daten vor und schreiben JSON und HTML. Kein Server, keine Datenbank, keine Nutzerkonten.
- **Kein Tracking, keine Fremdschriften, keine externen Skripte.** Bibliotheken liegen in `assets/vendor/`.
  Kartenkacheln von OpenStreetMap sind die einzige Ausnahme.
- **Keine personenbezogenen Daten erheben.** Kein eigenes Eintragsformular, wenn OpenStreetMap den Zweck erfüllt.
  Besucherzahlen werden nicht ausgewertet. Nur die Search Console wird monatlich von Hand gelesen.
- **Neutral bleiben.** Keinen Betrieb, keine Partei und keine Gemeinde bevorzugen. Messwerte mit Quelle zeigen,
  ohne sie zu deuten.
- **Nichts erfinden oder ergänzen.** Gezeigt wird nur, was in der Quelle steht. Fehlt etwas, sagt die Seite das
  und verlinkt, wo man es ergänzt (OSM-Editor, OSM-Hinweis).
- **Quellenangabe und Lizenz auf jeder Seite**, die Daten zeigt (z. B. „© OpenStreetMap-Mitwirkende (ODbL)“,
  „© GeoBasis-DE / BKG (VG250), dl-de/by-2-0“).

## Erzeugte Seiten

Große Teile der Website erzeugen Skripte: `betriebe/`, `orte/`, `regional/`, `feuerwehr/`, `leben/`, `luecken/`,
`quiz/`, `wahlen/`, `duerre/`, `veranstaltungen/`, `ratskarte/`, `steine/`, `sitemap.xml`.
**Diese Dateien nicht von Hand ändern.** Stattdessen das Skript ändern, sonst überschreibt der nächste
Workflow-Lauf die Änderung. Den Generator nennt die README.

**Achtung, lokale Caches sind veraltet.** Ein kompletter lokaler Build überschreibt die neueren Daten der
Workflows. Deshalb entweder
- den Generator ändern und dieselbe Änderung gezielt auf die vorhandenen HTML-Dateien anwenden, oder
- lokal nur zum Testen bauen und die erzeugten Dateien danach mit `git checkout -- <pfad>` zurücksetzen.

Gemeinsamer Kopf, Fuß, Quellenhinweis, JSON-LD und `robots`-Meta stehen in `scripts/orte/seiten.py` (`seite()`).

## Suchmaschinen

Im Herbst 2026 machten rund 1.400 dünne, gleichartige Betriebsseiten aus OSM etwa 90 % der Sitemap aus.
Google hat daraufhin die ganze Domain abgewertet. Seitdem gilt:
- Einzelne Betriebsseiten und Branchenlisten sind `noindex, follow` und stehen nicht in der Sitemap.
- Neue Massenseiten aus Rohdaten ohne eigenen Text bekommen ebenfalls `noindex`.
- Titel 60–70 Zeichen, bei längeren ohne Zusatz „| OK Lab Börde“. Beschreibung höchstens 160 Zeichen.
- Strukturierte Daten nur mit Feldern, die die Quelle hergibt. Fehlende Felder nicht erfinden.

## Workflows (`.github/workflows/`)

| Workflow | Rhythmus |
|---|---|
| Veranstaltungen | täglich 04:17 UTC |
| Dürremonitor (DWD) | täglich 10:40 UTC |
| Betriebe, Orte, Datenlücken, Ratskarte, Steinerne Zeugen (OSM, VG250, Wikidata) | montags 03:41 UTC |
| Energiewende (MaStR) | am 3. jedes Monats |
| Unfallatlas | jährlich am 15. August |

Workflows committen nur bei Änderungen, oft täglich. Vor einem eigenen Push deshalb `git fetch` und den
Stand prüfen. Nicht einfach pullen, wenn gerade andere Sitzungen im selben Ordner arbeiten.
Rohdaten und Zwischenspeicher (`scripts/*/.cache/`) kommen nicht ins Repo.

## Abrufen fremder Seiten

- Aussagekräftiger User-Agent mit Link auf die Lab-Seite, Wiederholung bei Fehlern, Pausen zwischen Abrufen
  (mindestens 2 s, bei `Crawl-delay` dessen Wert).
- `robots.txt` wird beachtet. Ist der Abruf gesperrt, wird die Quelle nicht genutzt, sondern um Freigabe gebeten.
- Fällt eine Quelle aus, bleiben die zuletzt bekannten Daten stehen.

## Arbeitsweise

- Sprache: Deutsch, in Texten, Code-Kommentaren und Commit-Meldungen. Commit-Betreff als kurzer Satz
  („Bereich: was sich ändert“), ohne Präfixe wie `feat:`.
- Texte einfach und kurz. Fachwörter beim ersten Auftreten erklären. Barrierearm: Tastatur, Kontraste,
  Alternativtexte, Farbe nie als einziges Merkmal.
- Vorschau lokal: `python -m http.server 8000` im Repo-Wurzelordner.
- Vor dem Bauen eines neuen Projekts Quelle und Lizenz prüfen und das Ergebnis zeigen. Adressen und
  Dateinamen abrufen, nicht raten.
- Committen und pushen sind zwei Schritte, jeder braucht ein eigenes Ja.
- Änderungen an Seiten immer in der Vorschau im Browser prüfen.
- `docs/auftraege/` ist privat (gitignored) und wird nie committet. Öffentliche Ideen stehen in
  `docs/projektideen.md`.
- Neues Projekt: Projektkarte auf der Startseite, Eintrag in `docs/projektideen.md` und in der README-Tabelle,
  bei Bedarf eine eigene README im Projektordner.
