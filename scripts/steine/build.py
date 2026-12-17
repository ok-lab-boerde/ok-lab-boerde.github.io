"""Baut die Seite „Steinerne Zeugen in der Börde“ unter /steine/.

Liest scripts/steine/.cache/ (siehe fetch.py) und schreibt:
- steine/index.html  Karte mit Filtern, Liste und Erklärtext
- steine/daten.json  kompakte Liste aller Objekte

Mit --land entsteht aus .cache/land/ eine private Fassung für ganz Sachsen-Anhalt in docs/auftraege/steine/
(gitignored, nicht für die Website).
Fällt der Abruf aus, fehlt der Cache: Dann bleibt die vorhandene Seite stehen.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
ROOT = HIER.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "orte"))
from seiten import e, seite  # noqa: E402

# Nicht aus Stein oder kein Denkmal im handwerklichen Sinn
OHNE_MEMORIAL = {"stolperstein", "ghost_bike"}
OHNE_MATERIAL = {"brass", "metal", "bronze", "steel", "iron", "wood", "plastic", "copper", "aluminium", "glass"}

ARTEN = [  # Schlüssel, Anzeigename
    ("krieg", "Kriegerdenkmal"),
    ("gedenk", "Gedenkstein, Stele, Obelisk"),
    ("tafel", "Gedenktafel"),
    ("figur", "Figur, Büste, Skulptur"),
    ("kreuz", "Kreuz und Sühnekreuz"),
    ("bildstock", "Bildstock"),
    ("meile", "Meilenstein"),
    ("grenze", "Grenzstein"),
    ("grab", "Grabmal"),
    ("stein", "Sonstiger Stein"),
    ("monument", "Monument"),
]
MATERIALIEN = {
    "sandstone": "Sandstein", "granite": "Granit", "limestone": "Kalkstein", "marble": "Marmor",
    "stone": "Stein (nicht näher bestimmt)", "concrete": "Beton", "brick": "Ziegel", "basalt": "Basalt",
    "porphyry": "Porphyr", "slate": "Schiefer", "tuff": "Tuff", "diabase": "Diabas",
    "shell_limestone": "Muschelkalk", "greywacke": "Grauwacke", "gneiss": "Gneis",
    "sonstiges": "Sonstiges (z. B. Erde, gemischt)",
}
# Abweichende Schreibweisen in OSM auf einen Wert bringen
ALIAS = {
    "red sandstone": "sandstone", "red_sandstone": "sandstone", "sandstein": "sandstone",
    "reinforced_concrete": "concrete", "kalkstein": "limestone", "muschelkalk": "shell_limestone",
    "granit": "granite", "rock": "stone", "megalith": "stone", "dry_stone": "stone", "naturstein": "stone",
    "dolerite": "diabase",
}


def art(t: dict) -> str | None:
    h, m = t.get("historic"), t.get("memorial")
    if h == "memorial":
        if m in OHNE_MEMORIAL:
            return None
        return {"war_memorial": "krieg", "plaque": "tafel", "blue_plaque": "tafel", "statue": "figur",
                "sculpture": "figur", "bust": "figur", "cross": "kreuz", "grave": "grab"}.get(m, "gedenk")
    if h == "stone":
        return "kreuz" if t.get("stone_type") == "conciliation_cross" else "stein"
    return {"wayside_cross": "kreuz", "wayside_shrine": "bildstock", "milestone": "meile",
            "boundary_stone": "grenze", "tomb": "grab", "monument": "monument"}.get(h)


def commons_datei(t: dict, wd: dict) -> str:
    """Dateiname auf Wikimedia Commons, nur wenn eindeutig dort."""
    for wert in (t.get("wikimedia_commons", ""), t.get("image", "")):
        wert = wert.split(";")[0].strip()
        if wert.startswith("File:"):
            return wert[5:]
        treffer = re.search(r"commons\.wikimedia\.org/wiki/File:([^?#]+)", wert)
        if treffer:
            return treffer.group(1).replace("_", " ")
    return wd.get("bild", "") or ""


def jahr(t: dict, wd: dict) -> tuple[str, str]:
    """Entstehungszeit und ihre Quelle (o = OSM, w = Wikidata)."""
    sd = t.get("start_date", "").strip()
    if sd:
        return sd[:40], "o"
    if wd.get("jahr"):
        return wd["jahr"], "w"
    return "", ""


def daten(cache: Path) -> dict:
    roh_ganz = json.loads((cache / "osm.json").read_text(encoding="utf-8"))
    wikidata = json.loads((cache / "wikidata.json").read_text(encoding="utf-8"))
    gebiete: list[str] = []
    gesehen = set()
    objekte = []
    gebiet = -1
    for el in roh_ganz["elements"]:
        if el["type"] == "area":
            gebiete.append(el["tags"].get("name", "?"))
            gebiet = len(gebiete) - 1
            continue
        schluessel = (el["type"], el["id"])
        if schluessel in gesehen:      # liegt auf einer Grenze
            continue
        t = el.get("tags", {})
        a = art(t)
        mat = t.get("material", "").split(";")[0].strip().lower()
        mat = ALIAS.get(mat, mat)
        # Relationen fassen oft viele Steine zusammen (z. B. eine ganze Grenzlinie). Ihr Mittelpunkt
        # liegt irgendwo, die einzelnen Steine sind meist eigene Punkte. Deshalb nur Punkte und Linien.
        if not a or mat in OHNE_MATERIAL or el["type"] == "relation":
            continue
        if mat and mat not in MATERIALIEN:
            mat = "sonstiges"
        lat = el.get("lat", el.get("center", {}).get("lat"))
        lon = el.get("lon", el.get("center", {}).get("lon"))
        if lat is None:
            continue
        gesehen.add(schluessel)
        qid = t.get("wikidata", "").split(";")[0].strip()
        wd = wikidata.get(qid, {})
        j, jq = jahr(t, wd)
        objekte.append({
            "y": round(lat, 6), "x": round(lon, 6),
            "a": a, "k": gebiet,
            "n": t.get("name", "").strip(),
            "m": mat,
            "i": t.get("inscription", "").strip()[:400],
            "j": j, "jq": jq,
            "b": commons_datei(t, wd),
            "d": 1 if t.get("heritage") not in (None, "no") else 0,
            "w": qid,
            "o": f"{el['type'][0]}{el['id']}",
        })
    objekte.sort(key=lambda o: (gebiete[o["k"]], o["a"], o["n"], o["o"]))
    stand = roh_ganz.get("osm3s", {}).get("timestamp_osm_base", "")[:10]
    return {
        "stand": stand,
        "gebiete": gebiete,
        "arten": ARTEN,
        "materialien": {m: MATERIALIEN[m] for m in sorted({o["m"] for o in objekte if o["m"]})},
        "objekte": [{k: v for k, v in o.items() if v not in ("", 0) or k in ("k", "y", "x")} for o in objekte],
    }


def datum_de(iso: str) -> str:
    return f"{iso[8:10]}.{iso[5:7]}.{iso[0:4]}" if len(iso) == 10 else "unbekannt"


def inhalt(*, titel: str, lead: str, gebiet_label: str, alle_label: str, anzahl: int, stand: str,
           zusatz: str = "") -> str:
    return f"""    <h1>{e(titel)}</h1>
    <p class="lead">{lead}</p>
    {zusatz}
    <div class="st-raster">
      <form id="st-filter" role="search" aria-label="Steine filtern">
        <label>{e(gebiet_label)}
          <select id="st-gebiet"><option value="">{e(alle_label)}</option></select>
        </label>
        <label>Suche in Name und Inschrift
          <input type="search" id="st-suche" placeholder="z. B. Sühnekreuz, 1870, Bismarck">
        </label>
        <label>Material
          <select id="st-material"><option value="">Alle</option><option value="-">Nicht eingetragen</option></select>
        </label>
        <fieldset id="st-arten"><legend>Art</legend></fieldset>
        <fieldset><legend>Nur mit …</legend>
          <label><input type="checkbox" id="st-foto"> Foto auf Wikimedia Commons</label>
          <label><input type="checkbox" id="st-jahr"> Entstehungszeit</label>
          <label><input type="checkbox" id="st-denkmal"> Denkmalschutz-Vermerk in OSM</label>
        </fieldset>
        <button type="button" id="st-zurueck">Filter zurücksetzen</button>
      </form>
      <div>
        <div id="st-karte" role="region" aria-label="Karte der Steine"></div>
        <p id="st-anzahl" aria-live="polite">{anzahl} Steine. Die Karte braucht JavaScript.</p>
      </div>
    </div>
    <h2>Liste</h2>
    <p class="st-klein" id="st-listinfo"></p>
    <ul id="st-liste"></ul>

    <h2>Was hier zu sehen ist</h2>
    <p>Die Karte zeigt kleine Denkmale aus Stein, so wie sie in <a href="https://www.openstreetmap.org/">OpenStreetMap</a>
      eingetragen sind: Kriegerdenkmale, Gedenksteine, Kreuze, Meilen- und Grenzsteine. Gebäude, Stolpersteine und
      Objekte aus Metall oder Holz sind nicht dabei.</p>
    <ul>
      <li><b>Sühnekreuze</b> sind alte Steinkreuze, meist aus dem Mittelalter. Oft wurden sie als Buße für einen
        Totschlag aufgestellt.</li>
      <li><b>Meilensteine</b> zeigten an Landstraßen die Entfernung zum nächsten Ort an. Viele stammen aus dem
        18. und 19. Jahrhundert.</li>
      <li><b>Grenzsteine</b> markieren Grenzen von Ländern, Gemeinden, Feldern oder Wäldern.</li>
    </ul>
    <p>Der Vermerk zum Denkmalschutz stammt aus OpenStreetMap. Maßgeblich ist das Denkmalverzeichnis des Landes.</p>

    <h2>Lücken füllen</h2>
    <p>Bei den meisten Steinen fehlen Material oder Entstehungszeit. Wer einen Stein kennt, kann die Angaben selbst in
      OpenStreetMap ergänzen. Der Link „Ergänzen“ im Infofenster öffnet den Editor. Hilfreich sind diese Merkmale:</p>
    <ul>
      <li><code>material</code>, z. B. <code>sandstone</code> (Sandstein), <code>granite</code> (Granit) oder
        <code>limestone</code> (Kalkstein)</li>
      <li><code>start_date</code>: das Jahr der Aufstellung, z. B. <code>1872</code></li>
      <li><code>inscription</code>: die Inschrift, so wie sie auf dem Stein steht</li>
    </ul>
    <p>Wer keinen Zugang anlegen möchte, kann mit „Fehler melden“ einen Hinweis auf der Karte hinterlassen. Die
      Änderungen erscheinen hier nach dem nächsten wöchentlichen Abgleich.</p>
    <p class="st-klein">Fotos werden nur verlinkt, nicht eingebettet. So schickt diese Seite keine Daten an Wikimedia.
      Stand der OSM-Daten: {datum_de(stand)}.</p>

    <link rel="stylesheet" href="/assets/vendor/leaflet/leaflet.css">
    <link rel="stylesheet" href="/assets/vendor/markercluster/MarkerCluster.css">
    <link rel="stylesheet" href="/assets/vendor/markercluster/MarkerCluster.Default.css">
    <script src="/assets/vendor/leaflet/leaflet.js"></script>
    <script src="/assets/vendor/markercluster/leaflet.markercluster.js"></script>
    <script src="/assets/steine.js"></script>"""


QUELLE = ('Daten: © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a> '
          '(<a href="https://opendatacommons.org/licenses/odbl/">ODbL</a>), Entstehungszeit teils aus '
          '<a href="https://www.wikidata.org/">Wikidata</a> (CC0). Ohne Gewähr.')


def schreibe(pfad: Path, text: str) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    if not pfad.exists() or pfad.read_text(encoding="utf-8") != text:
        pfad.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    land = "--land" in sys.argv
    cache = HIER / ".cache" / ("land" if land else "")
    if not (cache / "osm.json").exists():
        print("Kein Cache, die vorhandene Seite bleibt stehen.")
        return
    d = daten(cache)
    n = len(d["objekte"])
    if land:
        ziel, pfad = ROOT / "docs" / "auftraege" / "steine", "/docs/auftraege/steine/"
        html = seite(
            titel="Steinerne Zeugen in Sachsen-Anhalt (private Vorschau)", pfad=pfad, index=False,
            beschreibung="Private Vorschau, nicht veröffentlicht.",
            brotkrumen=[("Start", "/"), ("Steinerne Zeugen", "/steine/"), ("Sachsen-Anhalt", None)],
            inhalt=inhalt(titel="Steinerne Zeugen in Sachsen-Anhalt", gebiet_label="Landkreis oder Stadt",
                          alle_label="Ganz Sachsen-Anhalt", anzahl=n, stand=d["stand"],
                          lead="Denkmale, Kreuze, Meilen- und Grenzsteine aus OpenStreetMap in allen Kreisen.",
                          zusatz='<p class="st-privat"><b>Private Vorschau.</b> Nicht verlinkt, nicht im Netz.</p>'),
            quelle=QUELLE, extra_head='<link rel="stylesheet" href="/assets/steine.css">')
        html = html.replace('<meta name="robots" content="noindex, follow">', '<meta name="robots" content="noindex, nofollow">')
    else:
        ziel, pfad = ROOT / "steine", "/steine/"
        html = seite(
            titel="Steinerne Zeugen in der Börde: Denkmale, Kreuze, Grenzsteine", pfad=pfad,
            beschreibung=(f"{n:,} Steine: ".replace(",", ".") + f"Kriegerdenkmale, Gedenksteine, Sühnekreuze, Meilen- und Grenzsteine im Landkreis "
                          "Börde auf einer Karte, mit Material, Inschrift und Entstehungszeit."),
            brotkrumen=[("Start", "/"), ("Steinerne Zeugen", None)],
            inhalt=inhalt(titel="Steinerne Zeugen in der Börde", gebiet_label="Gemeinde",
                          alle_label="Alle 34 Gemeinden", anzahl=n, stand=d["stand"],
                          lead=("Kriegerdenkmale, Gedenksteine, Sühnekreuze, Meilen- und Grenzsteine aus "
                                "OpenStreetMap. Für alle, die solche Steine pflegen, restaurieren oder "
                                "erforschen, und für alle, die wissen wollen, was in ihrem Ort steht.")),
            quelle=QUELLE, extra_head='<link rel="stylesheet" href="/assets/steine.css">')
    schreibe(ziel / "index.html", html)
    schreibe(ziel / "daten.json", json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{n} Steine in {len(d['gebiete'])} Gebieten: {ziel.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
