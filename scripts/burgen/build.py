"""Baut die Seite „Burgen und Schlösser in der Börde“ unter /burgen/.

Liest scripts/burgen/.cache/ (siehe fetch.py) und schreibt:
- burgen/index.html  Karte, Liste nach Gemeinde und Erklärtext
- burgen/daten.json  kompakte Liste aller Objekte für die Karte

Fällt der Abruf aus, fehlt der Cache: Dann bleibt die vorhandene Seite stehen.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
ROOT = HIER.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "orte"))
from seiten import e, seite  # noqa: E402

ARTEN = [  # Schlüssel, Anzeigename, Buchstabe auf der Karte
    ("burg", "Burg", "B"),
    ("schloss", "Schloss", "S"),
    ("herrenhaus", "Herrenhaus, Gutshaus", "H"),
    ("burgstall", "Burgstelle (Burgstall)", "W"),
    ("sonst", "Burg oder Schloss, Art nicht angegeben", "?"),
]
# Wikidata-Typen → Art (nur für Einträge, die in OSM fehlen)
WD_ART = {"Q1015644": "burgstall", "Q23413": "burg", "Q17715832": "burg", "Q91312": "burg",
          "Q751876": "schloss", "Q879050": "herrenhaus", "Q21092604": "herrenhaus"}
ABSTAND_TEIL = 150  # Meter: Objekte ohne Wikidata so nah an einem mit Wikidata gelten als Bauteil


def art(t: dict, name: str) -> str:
    """Erst das OSM-Merkmal castle_type, sonst der Name."""
    ct = t.get("castle_type", "")
    if t.get("historic") == "manor" or ct == "manor":
        return "herrenhaus"
    if ct in ("stately", "palace"):
        return "schloss"
    if ct in ("defensive", "fortress", "castrum"):
        return "burg"
    if ct == "burgstall":
        return "burgstall"
    n = name.lower()
    if "schlo" in n or "palais" in n:
        return "schloss"
    if "burg" in n or "turm" in n:
        return "burg"
    if "gut" in n or "herrenhaus" in n:
        return "herrenhaus"
    return "sonst"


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


def meter(a: dict, b: dict) -> float:
    dy = (a["y"] - b["y"]) * 111_320
    dx = (a["x"] - b["x"]) * 111_320 * math.cos(math.radians(a["y"]))
    return math.hypot(dx, dy)


def daten(cache: Path) -> dict:
    roh = json.loads((cache / "osm.json").read_text(encoding="utf-8"))
    wikidata = json.loads((cache / "wikidata.json").read_text(encoding="utf-8"))
    gebiete: list[str] = []
    ags_index: dict[str, int] = {}
    gesehen = set()
    kandidaten = []
    ohne_name = []
    gebiet = -1
    for el in roh["elements"]:
        t = el.get("tags", {})
        if el["type"] == "area":
            gebiete.append(t.get("name", "?"))
            gebiet = len(gebiete) - 1
            ags_index[t.get("de:amtlicher_gemeindeschluessel", "")] = gebiet
            continue
        if (el["type"], el["id"]) in gesehen:      # liegt auf einer Gemeindegrenze
            continue
        gesehen.add((el["type"], el["id"]))
        lat = el.get("lat", el.get("center", {}).get("lat"))
        lon = el.get("lon", el.get("center", {}).get("lon"))
        if lat is None:
            continue
        qid = t.get("wikidata", "").split(";")[0].strip()
        wd = wikidata.get(qid, {})
        name = t.get("name", "").strip() or wd.get("name", "")
        o = {"y": round(lat, 6), "x": round(lon, 6), "k": gebiet, "o": f"{el['type'][0]}{el['id']}"}
        if not name:
            ohne_name.append(o)
            continue
        sd = t.get("start_date", "").strip()
        o.update({
            "a": art(t, name), "n": name,
            "r": 1 if t.get("historic") == "ruins" or t.get("ruins") in ("yes", "castle") else 0,
            "j": sd[:40] if sd else wd.get("jahr", ""), "jq": "o" if sd else ("w" if wd.get("jahr") else ""),
            "b": commons_datei(t, wd),
            "d": 1 if t.get("heritage") not in (None, "no") or wd.get("denkmal") else 0,
            "w": qid, "p": wd.get("wiki", ""),
            "_typ": "nwr".index(el["type"][0]),
        })
        kandidaten.append(o)

    # Bauteile und doppelte Einträge: gleiche Wikidata-ID nur einmal (Fläche vor Punkt), Objekte ohne
    # Wikidata in unmittelbarer Nähe eines Objekts mit Wikidata weglassen.
    kandidaten.sort(key=lambda o: (not o["w"], -o["_typ"]))
    objekte, qids, teile = [], set(), []
    for o in kandidaten:
        if o["w"] and o["w"] in qids:
            continue
        if not o["w"] and any(m["w"] and meter(o, m) < ABSTAND_TEIL for m in objekte):
            teile.append(o["n"])
            continue
        objekte.append(o)
        qids.add(o["w"])

    # Einträge, die nur in Wikidata stehen (oft Burgstellen ohne sichtbares Gebäude)
    for qid, wd in wikidata.items():
        if not wd.get("kandidat") or qid in qids or "y" not in wd or wd.get("ags") not in ags_index:
            continue
        typen = wd.get("typen", [])
        # Burgstall vor Burg: Viele Einträge tragen beide Typen, sichtbar ist dann aber kaum etwas.
        a = ("burgstall" if "Q1015644" in typen else next((WD_ART[t] for t in typen if t in WD_ART), "")
             or art({}, wd.get("name", "")))
        objekte.append({
            "y": round(wd["y"], 6), "x": round(wd["x"], 6), "k": ags_index[wd["ags"]],
            "a": a, "n": wd.get("name", qid),
            "r": 1 if "Q17715832" in wd.get("typen", []) else 0,
            "j": wd.get("jahr", ""), "jq": "w" if wd.get("jahr") else "",
            "b": wd.get("bild", ""), "d": 1 if wd.get("denkmal") else 0,
            "w": qid, "p": wd.get("wiki", ""), "o": "",
        })

    objekte.sort(key=lambda o: (gebiete[o["k"]], o["n"], o["o"]))
    for o in objekte:
        o.pop("_typ", None)
    if teile:
        print("  als Bauteil ausgelassen:", ", ".join(sorted(teile)))
    stand = roh.get("osm3s", {}).get("timestamp_osm_base", "")[:10]
    return {
        "stand": stand,
        "gebiete": gebiete,
        "arten": [[k, n, b] for k, n, b in ARTEN],
        "objekte": [{k: v for k, v in o.items() if v not in ("", 0) or k in ("k", "y", "x")} for o in objekte],
        "ohne_name": len(ohne_name),
    }


def datum_de(iso: str) -> str:
    return f"{iso[8:10]}.{iso[5:7]}.{iso[0:4]}" if len(iso) == 10 else "unbekannt"


def liste(d: dict) -> str:
    """Statische Liste nach Gemeinde, lesbar auch ohne JavaScript."""
    artname = {k: n for k, n, _ in d["arten"]}
    teile = []
    for k, gemeinde in sorted(enumerate(d["gebiete"]), key=lambda x: x[1]):
        eintraege = [(i, o) for i, o in enumerate(d["objekte"]) if o["k"] == k]
        if not eintraege:
            continue
        zeilen = []
        for i, o in eintraege:
            angaben = [artname[o["a"]]] + (["Ruine"] if o.get("r") else []) + ([o["j"]] if o.get("j") else [])
            if o.get("d"):
                angaben.append("Kulturdenkmal")
            links = []
            if o.get("p"):
                links.append(f'<a href="https://de.wikipedia.org/wiki/{e(o["p"].replace(" ", "_"))}">Wikipedia</a>')
            if o.get("o"):
                typ = {"n": "node", "w": "way", "r": "relation"}[o["o"][0]]
                links.append(f'<a href="https://www.openstreetmap.org/{typ}/{o["o"][1:]}">OpenStreetMap</a>')
            else:
                links.append('<span class="bu-luecke">fehlt in OpenStreetMap</span>')
            zeilen.append(f'        <li><b>{e(o["n"])}</b> <button type="button" class="bu-zeige" data-i="{i}" hidden>'
                          f'auf der Karte</button><br><span class="st-klein">{e(", ".join(angaben))}</span>'
                          f'<br><span class="bu-links">{" · ".join(links)}</span></li>')
        teile.append(f'    <h3>{e(gemeinde)}</h3>\n    <ul class="bu-liste">\n' + "\n".join(zeilen) + "\n    </ul>")
    return "\n".join(teile)


def inhalt(d: dict) -> str:
    n = len(d["objekte"])
    zahl = {k: sum(1 for o in d["objekte"] if o["a"] == k) for k, _, _ in ARTEN}
    nur_wd = sum(1 for o in d["objekte"] if not o.get("o"))
    ohne_jahr = sum(1 for o in d["objekte"] if not o.get("j"))
    legende = "".join(f'<li><span class="bu-zeichen" aria-hidden="true">{b}</span> {e(name)}</li>'
                      for k, name, b in ARTEN if zahl[k])
    legende += ('<li><span class="bu-zeichen bu-marker bu-ruine" aria-hidden="true">B</span> '
                'weiß mit gestricheltem Rand: Ruine</li>')
    return f"""    <h1>Burgen und Schlösser in der Börde</h1>
    <p class="lead">{n} Burgen, Schlösser, Herrenhäuser und Burgstellen im Landkreis Börde auf einer Karte,
      aus OpenStreetMap und Wikidata. Mit Hinweis auf Ruinen, Entstehungszeit und Denkmalstatus, soweit die
      Quellen sie nennen.</p>
    <div class="st-raster">
      <form id="bu-filter" aria-label="Burgen filtern">
        <fieldset id="bu-arten"><legend>Art</legend></fieldset>
        <fieldset><legend>Nur …</legend>
          <label><input type="checkbox" id="bu-ruine"> Ruinen</label>
          <label><input type="checkbox" id="bu-foto"> mit Foto auf Wikimedia Commons</label>
        </fieldset>
        <p class="st-klein">Zeichen auf der Karte:</p>
        <ul class="bu-legende">{legende}</ul>
      </form>
      <div>
        <div id="bu-karte" role="region" aria-label="Karte der Burgen und Schlösser"></div>
        <p id="bu-anzahl" aria-live="polite">{n} Orte. Die Karte braucht JavaScript, die Liste unten nicht.</p>
      </div>
    </div>

    <h2>Liste nach Gemeinde</h2>
{liste(d)}

    <h2>Was hier zu sehen ist</h2>
    <ul>
      <li><b>Burgen</b> wurden im Mittelalter zum Schutz gebaut, oft mit Mauer, Turm und Graben. Eine
        <b>Wasserburg</b> ist von Wasser umgeben.</li>
      <li><b>Schlösser</b> sind Wohnsitze von Adligen ohne Wehrzweck. Viele entstanden aus älteren Burgen.</li>
      <li><b>Herrenhäuser</b> und <b>Gutshäuser</b> waren das Wohnhaus auf einem Rittergut oder Gut.</li>
      <li>Eine <b>Burgstelle</b> (Burgstall) ist der Ort einer früheren Burg, von der kaum etwas übrig ist,
        oft nur Wall oder Graben.</li>
    </ul>
    <p>Die Art stammt aus dem OSM-Merkmal <code>castle_type</code>, sonst aus dem Namen. Der Vermerk
      „Kulturdenkmal“ stammt aus OpenStreetMap oder Wikidata. Maßgeblich ist das Denkmalverzeichnis des Landes.
      Viele Anlagen sind in Privatbesitz und nicht zu besichtigen. Bitte auf Schilder und Wege achten.</p>
    <p>Mehr zur Geschichte der Börde zeigt die Karte <a href="/zeitschichten/">Zeitschichten</a>. Kleine Denkmale,
      Kreuze und Grenzsteine stehen bei den <a href="/steine/">Steinernen Zeugen</a>.</p>

    <h2>Lücken füllen</h2>
    <ul>
      <li>{ohne_jahr} von {n} Orten haben keine Entstehungszeit. In OpenStreetMap heißt das Merkmal
        <code>start_date</code>, in Wikidata „Gründung, Gründungsdatum oder Entstehungszeit“ (P571).</li>
      <li>{nur_wd} Orte stehen nur in Wikidata und fehlen in OpenStreetMap.</li>
      <li>{d["ohne_name"]} Burgen oder Herrenhäuser sind in OpenStreetMap ohne Namen eingetragen und
        deshalb nicht in der Liste.</li>
    </ul>
    <p>Wer eine Anlage kennt, kann die Angaben in OpenStreetMap ergänzen (Link „Ergänzen“ im Infofenster) oder
      mit „Fehler melden“ einen Hinweis auf der Karte hinterlassen. Die Änderungen erscheinen hier nach dem
      nächsten wöchentlichen Abgleich.</p>
    <p class="st-klein">Fotos werden nur verlinkt, nicht eingebettet. So schickt diese Seite keine Daten an
      Wikimedia. Stand der OSM-Daten: {datum_de(d["stand"])}.</p>

    <link rel="stylesheet" href="/assets/vendor/leaflet/leaflet.css">
    <script src="/assets/vendor/leaflet/leaflet.js"></script>
    <script src="/assets/burgen.js"></script>"""


QUELLE = ('Daten: © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a> '
          '(<a href="https://opendatacommons.org/licenses/odbl/">ODbL</a>) und '
          '<a href="https://www.wikidata.org/">Wikidata</a> (CC0). Fotos auf Wikimedia Commons unter der '
          'jeweils dort genannten Lizenz. Ohne Gewähr.')


def schreibe(pfad: Path, text: str) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    if not pfad.exists() or pfad.read_text(encoding="utf-8") != text:
        pfad.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    cache = HIER / ".cache"
    if not (cache / "osm.json").exists() or not (cache / "wikidata.json").exists():
        print("Kein Cache, die vorhandene Seite bleibt stehen.")
        return
    d = daten(cache)
    n = len(d["objekte"])
    html = seite(
        titel="Burgen und Schlösser in der Börde: Karte mit Ruinen und Gutshäusern", pfad="/burgen/",
        beschreibung=(f"{n} Burgen, Schlösser, Herrenhäuser und Burgstellen im Landkreis Börde auf einer Karte, "
                      "nach Gemeinde, mit Ruinen und Denkmalstatus."),
        brotkrumen=[("Start", "/"), ("Burgen und Schlösser", None)],
        inhalt=inhalt(d), quelle=QUELLE,
        extra_head='<link rel="stylesheet" href="/assets/steine.css"><link rel="stylesheet" href="/assets/burgen.css">')
    ziel = ROOT / "burgen"
    schreibe(ziel / "index.html", html)
    schreibe(ziel / "daten.json", json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{n} Burgen und Schlösser in {len(d['gebiete'])} Gemeinden: {ziel.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
