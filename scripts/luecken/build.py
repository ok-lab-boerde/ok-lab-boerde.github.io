"""Datenlücken in der Börde: was gesucht wird, was in den offenen Karten fehlt und welche Daten nicht offen sind.

Erzeugt `luecken/index.html` und `luecken/data.json`.
- Suchanfragen: `scripts/luecken/suchanfragen.json`, von Hand aus der Google Search Console übernommen (nur Summen
  nach Thema und Gemeinde, keine einzelnen Anfragen zu Betrieben oder Personen).
- Lücken in OpenStreetMap: aus dem Zwischenspeicher von `scripts/orte` (läuft im Wochen-Workflow nach orte/build.py).
- Nicht offene Daten: Liste unten, von Hand gepflegt.
Nur Standardbibliothek. Aufruf: python scripts/luecken/build.py
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts" / "orte"))
import build as orte  # noqa: E402
from seiten import BASIS_URL, e, seite  # noqa: E402

OUT = ROOT / "luecken"

# Suchthema -> Branchen der Betriebsseiten (für den Vergleich gesucht / eingetragen)
THEMA_BRANCHEN = {
    "Gesundheit": ["gesundheit"],
    "Einkaufen": ["einkaufen", "landwirtschaft"],
    "Essen und Trinken": ["essen"],
    "Dienstleistung und Handwerk": ["dienstleistung", "handwerk"],
    "Übernachten": ["uebernachten"],
}

# Status: offen, teilweise, pdf, fehlt
DATENLAGE = [
    ("Betriebe, Orte, Haltestellen, Kitas und Schulen", "OpenStreetMap", "offen",
     "ODbL. Jede und jeder kann Einträge ergänzen.", "https://www.openstreetmap.org/"),
    ("Gemeindegrenzen", "Bundesamt für Kartographie und Geodäsie (VG250)", "offen", "Datenlizenz Deutschland 2.0.",
     "https://gdz.bkg.bund.de/"),
    ("Wahlergebnisse je Gemeinde seit 1990", "Statistisches Landesamt Sachsen-Anhalt", "offen",
     "Als Datei zum Herunterladen, Nutzung mit Quellenangabe.", "https://wahlergebnisse.sachsen-anhalt.de/"),
    ("Bodenfeuchte, Niederschlag, Temperatur", "Deutscher Wetterdienst", "offen", "Open Data des DWD (GeoNutzV).",
     "https://opendata.dwd.de/"),
    ("Verkehrsunfälle mit Personenschaden", "Statistische Ämter des Bundes und der Länder (Unfallatlas)", "offen",
     "Jährlich, mit Koordinaten.", "https://unfallatlas.statistikportal.de/"),
    ("Strom- und Solaranlagen", "Marktstammdatenregister der Bundesnetzagentur", "offen", "Täglich aktualisiert.",
     "https://www.marktstammdatenregister.de/"),
    ("Bodenrichtwerte", "Landesamt für Vermessung und Geoinformation Sachsen-Anhalt", "offen",
     "Datenlizenz Deutschland 2.0.", "https://www.lvermgeo.sachsen-anhalt.de/"),
    ("Fahrpläne von Bus und Bahn", "DELFI (bundesweiter Datensatz im GTFS-Format)", "offen",
     "Download nach kostenloser Registrierung.", "https://www.opendata-oepnv.de/"),
    ("Veranstaltungen", "Landkreis und einzelne Gemeinden", "teilweise",
     "Termine stehen auf einzelnen Websites. Einen gemeinsamen offenen Kalender für den Kreis gibt es nicht.", None),
    ("Ratsinformationen (Sitzungen, Vorlagen, Beschlüsse)", "Gemeinden und Landkreis", "teilweise",
     "Einzelne Gemeinden wie Wanzleben-Börde haben ein öffentliches Ratsinformationssystem. Eine offene Schnittstelle "
     "(OParl) für den Kreis ist uns nicht bekannt.", None),
    ("Trinkwasserqualität", "Trink- und Abwasserverband Börde und weitere Versorger", "pdf",
     "Jahresmittelwerte erscheinen im Amtsblatt des Landkreises.", None),
    ("Badegewässer", "Ministerium für Arbeit, Soziales, Gesundheit und Gleichstellung", "pdf",
     "Badegewässerprofile als PDF. Die EU-Einstufung ist bei der Europäischen Umweltagentur offen.", None),
    ("Haushalte von Kreis und Gemeinden", "Landkreis und Gemeinden", "pdf", "Haushaltspläne als PDF.", None),
    ("Freie Kita-Plätze", "Gemeinden und Träger", "fehlt", "", None),
    ("Sperrungen auf Landes- und Kreisstraßen", "Landesstraßenbaubehörde und Landkreis", "fehlt",
     "Für die Autobahnen A2 und A14 gibt es offene Daten der Autobahn GmbH.", None),
    ("Bevölkerungsprognose je Gemeinde bis 2040", "Statistisches Landesamt Sachsen-Anhalt", "fehlt",
     "Die 8. regionalisierte Bevölkerungsprognose gibt es je Gemeinde nur gegen Gebühr (16,75 € je Landkreis). "
     "Hilfreich wäre eine offene Veröffentlichung, zum Beispiel unter dl-de/by-2-0.", None),
    ("Praxisstandorte der Vertragsärzte, Altersstruktur der Hausärzte", "Kassenärztliche Vereinigung Sachsen-Anhalt (KVSA)",
     "fehlt",
     "Die Praxen lassen sich nur einzeln in der Arztsuche abfragen, einen offenen Datensatz gibt es nicht. Hilfreich wäre "
     "eine offene Veröffentlichung von Standorten und Fachrichtungen sowie der Altersgruppen gesammelt.", None),
]
STATUS = {"offen": "Offen", "teilweise": "Teilweise", "pdf": "Nur als PDF", "fehlt": "Keine offene Quelle bekannt"}


def zahl(n: float) -> str:
    return f"{n:,.0f}".replace(",", ".")


def prozent(a: int, b: int) -> str:
    return f"{round(100 * a / b)} %" if b else "–"


def main() -> None:
    such = json.loads((HIER / "suchanfragen.json").read_text("utf-8"))
    gemeinden = orte.gemeinden_laden()
    orte.ortsteile_laden(gemeinden)
    betriebe = orte.betriebe_laden(gemeinden)
    branchen = json.loads((ROOT / "scripts" / "orte" / "branchen.json").read_text("utf-8"))["branchen"]

    # Lücken je Gemeinde
    je = defaultdict(list)
    for b in betriebe:
        je[b["gemeinde"]["name"]].append(b)
    gem_daten = []
    for g in gemeinden:
        bs = je[g["name"]]
        n = len(bs)
        oz = sum(1 for b in bs if b["oh"])
        oz_aktuell = sum(1 for b in bs if b["oh"] and not b["oh_alt"])
        ot = [o for o in g["ortsteile"] if o["level"] == "9" and o["name"] != g["name"]]
        gem_daten.append({"name": g["name"], "slug": g["slug"], "betriebe": n, "oz": oz, "oz_aktuell": oz_aktuell,
                          "website": sum(1 for b in bs if b["website"]), "telefon": sum(1 for b in bs if b["telefon"]),
                          "ortsteile": len(ot), "suche": such["gemeinden"].get(g["name"], 0)})
    n_all = len(betriebe)
    oz_all = sum(1 for b in betriebe if b["oh"])
    oz_akt_all = sum(1 for b in betriebe if b["oh"] and not b["oh_alt"])
    oz_alt_all = oz_all - oz_akt_all
    ohne_ot = [g["name"] for g in gem_daten if g["ortsteile"] == 0]

    # Vergleich je Thema: Anteil der Suchen mit „Öffnungszeiten“ / Anteil der Betriebe mit aktuellen Zeiten
    vergleich = []
    for thema, bids in THEMA_BRANCHEN.items():
        bs = [b for b in betriebe if b["branche"] in bids]
        vergleich.append({"thema": thema, "suche_oz": such["oeffnungszeiten"]["themen"].get(thema, 0),
                          "suche": such["themen"].get(thema, [0, 0])[1], "betriebe": len(bs),
                          "oz_aktuell": sum(1 for b in bs if b["oh"] and not b["oh_alt"]),
                          "oz_alt": sum(1 for b in bs if b["oh"] and b["oh_alt"])})
    gesund = next(v for v in vergleich if v["thema"] == "Gesundheit")

    themen = sorted(such["themen"].items(), key=lambda kv: -kv[1][1])
    imp_tab = such["impressionen_tabelle"]
    mit_ort = sum(such["gemeinden"].values())
    top_gem = [n for n, _ in sorted(such["gemeinden"].items(), key=lambda kv: -kv[1])[:3]]
    sach = [k for k, _ in themen if k not in ("Ortsname", "Firmen nach Namen")][:2]
    def und(xs): return ", ".join(xs[:-1]) + " und " + xs[-1]

    OUT.mkdir(exist_ok=True)
    daten = {"quelle": "Suchanfragen: Google Search Console von oklab-boerde.de; Betriebe © OpenStreetMap-Mitwirkende (ODbL)",
             "zeitraum": such["zeitraum"], "themen": [[k, v[0], v[1]] for k, v in themen], "gemeinden": gem_daten,
             "vergleich": vergleich}
    (OUT / "data.json").write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")), "utf-8", newline="\n")

    def zeile_gem(g: dict) -> str:
        return (f'<tr><th scope="row"><a href="/orte/{g["slug"]}/">{e(g["name"])}</a></th><td>{zahl(g["suche"])}</td>'
                f'<td>{zahl(g["betriebe"])}</td><td>{prozent(g["oz_aktuell"], g["betriebe"])}</td>'
                f'<td>{prozent(g["website"], g["betriebe"])}</td><td>{g["ortsteile"] or "keine"}</td></tr>')

    tab_gem = "".join(zeile_gem(g) for g in sorted(gem_daten, key=lambda g: -g["suche"]))
    tab_orte = "".join(f"<li>{e(n)} <span class=\"lk-zahl\">{zahl(i)}</span></li>" for n, i in such["orte_top"])
    def wer(w: str, u: str | None) -> str:
        return f'<a href="{e(u)}">{e(w)}</a>' if u else e(w)
    tab_daten = "".join(
        f'<tr><th scope="row">{e(t)}</th><td><span class="lk-status lk-{s}">{STATUS[s]}</span></td>'
        f'<td>{wer(w, u)}{f"<span class=lk-hinweis>{e(h)}</span>" if h else ""}</td></tr>'
        for t, w, s, h, u in DATENLAGE)
    n_status = {s: sum(1 for d in DATENLAGE if d[2] == s) for s in STATUS}
    themen_tab = "".join(f"<tr><th scope=\"row\">{e(k)}</th><td>{zahl(v[0])}</td><td>{zahl(v[1])}</td>"
                         f"<td>{prozent(v[1], imp_tab)}</td></tr>" for k, v in themen)
    vergl_tab = "".join(f"<tr><th scope=\"row\">{e(v['thema'])}</th><td>{zahl(v['suche'])}</td><td>{zahl(v['suche_oz'])}</td>"
                        f"<td>{zahl(v['betriebe'])}</td><td>{prozent(v['oz_aktuell'], v['betriebe'])}</td>"
                        f"<td>{prozent(v['oz_alt'], v['betriebe'])}</td></tr>" for v in vergleich)

    faq = [
        ("Woher kennt das OK Lab die Suchanfragen?",
         "Aus der Google Search Console unserer eigenen Website. Sie zeigt, bei welchen Suchanfragen Seiten von "
         "oklab-boerde.de in den Ergebnissen erschienen sind. Google zeigt nur Anfragen, die mehrere Menschen gestellt "
         "haben; wer gesucht hat, sehen wir nicht. Auf unserer Website selbst messen wir nichts."),
        ("Warum zeigt die Seite keine einzelnen Suchanfragen zu Betrieben?",
         "Viele Anfragen nennen einen Betrieb, eine Praxis oder eine Person. Wir zeigen deshalb nur Summen nach Thema und "
         "Gemeinde und als Beispiele nur Suchanfragen nach Ortsnamen."),
        ("Was gilt als veraltete Öffnungszeit?",
         f"Öffnungszeiten, die seit mehr als zwei Jahren niemand in OpenStreetMap bestätigt oder bearbeitet hat. Sie können "
         f"noch stimmen, sind aber unsicher. Im Landkreis betrifft das {zahl(oz_alt_all)} von {zahl(oz_all)} eingetragenen Öffnungszeiten."),
        ("Wie kann ich eine Lücke schließen?",
         "Betriebe, Öffnungszeiten und Ortsteile lassen sich in OpenStreetMap ergänzen; unser Karten-Check zeigt, was fehlt. "
         "Kennen Sie eine offene Quelle für einen Datensatz, der hier als nicht offen steht? Schreiben Sie uns über die "
         "Feedback-Seite."),
    ]
    faq_html = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq)

    inhalt = f"""<header class="lk-kopf">
  <h1>Datenlücken in der Börde: Was gesucht wird und was fehlt</h1>
  <p class="lead">Wonach suchen Menschen im Landkreis Börde, und finden sie dazu verlässliche, offene Daten? Diese Seite stellt die Suchanfragen, die zu unserer Website führen, neben die Lücken in OpenStreetMap und zeigt, welche Daten im Kreis gar nicht offen zugänglich sind.</p>
</header>

<div class="kacheln lk-kacheln">
  <div class="kachel"><span class="zahl">{zahl(such["anfragen"])}</span><span>verschiedene Suchanfragen</span></div>
  <div class="kachel"><span class="zahl">{prozent(mit_ort, imp_tab)}</span><span>davon mit Ortsbezug</span></div>
  <div class="kachel"><span class="zahl">{prozent(n_all - oz_akt_all, n_all)}</span><span>der Betriebe ohne aktuelle Öffnungszeiten</span></div>
  <div class="kachel"><span class="zahl">{n_status["pdf"] + n_status["fehlt"]} von {len(DATENLAGE)}</span><span>Datensätzen nicht offen</span></div>
</div>

<section aria-labelledby="lk-suche">
  <h2 id="lk-suche">Was die Leute suchen</h2>
  <p>Gezählt sind die Einblendungen von oklab-boerde.de in der Google-Suche nach Thema der Suchanfrage. Am häufigsten suchen Menschen nach einem Ort oder einem bestimmten Betrieb. Danach folgen {e(und(sach))}. {zahl(such["oeffnungszeiten"]["anfragen"])} Anfragen fragen ausdrücklich nach Öffnungszeiten.</p>
  <figure class="lk-figur">
    <div id="lk-themen" class="lk-balken" role="img" aria-label="Balkendiagramm: Einblendungen nach Thema der Suchanfrage"></div>
    <figcaption>Einblendungen in der Google-Suche nach Thema, {e(such["zeitraum"])}. Ein Thema je Anfrage.</figcaption>
  </figure>
  <details class="lk-tabelle"><summary>Als Tabelle</summary>
  <div class="tabelle-scroll" tabindex="0" role="region" aria-label="Tabelle: Suchanfragen nach Thema">
  <table class="daten"><thead><tr><th scope="col">Thema</th><th scope="col">Anfragen</th><th scope="col">Einblendungen</th><th scope="col">Anteil</th></tr></thead><tbody>{themen_tab}</tbody></table></div>
  </details>

  <h3>Nach welchen Gemeinden gesucht wird</h3>
  <p>{prozent(mit_ort, imp_tab)} der Einblendungen gehören zu Suchanfragen, die einen Ort im Landkreis nennen. Am häufigsten fallen Orte in {e(und(top_gem))}. Die Karte zählt jede Anfrage bei der Gemeinde, zu der der genannte Ort gehört.</p>
  <div class="lk-schalter" role="group" aria-label="Kartenansicht wählen">
    <button type="button" data-ebene="suche" aria-pressed="true">Suchanfragen</button>
    <button type="button" data-ebene="oz" aria-pressed="false">Aktuelle Öffnungszeiten</button>
  </div>
  <figure class="lk-figur">
    <div id="lk-karte" class="lk-karte"><noscript>Die Karte braucht JavaScript. Die Tabelle unten enthält dieselben Zahlen.</noscript></div>
    <div id="lk-legende" class="lk-legende" aria-hidden="true"></div>
    <figcaption id="lk-karte-text">Einblendungen von Suchanfragen mit Ortsbezug je Gemeinde.</figcaption>
  </figure>
  <h3>Die meistgesuchten Orte</h3>
  <ol class="lk-orte">{tab_orte}</ol>
</section>

<section aria-labelledby="lk-oz">
  <h2 id="lk-oz">Gesucht, aber nicht eingetragen</h2>
  <p>Wer nach einer Arztpraxis oder einem Geschäft sucht, will meist wissen, ob gerade geöffnet ist. Genau diese Angabe fehlt in den offenen Daten oft. Von {zahl(n_all)} Betrieben im Landkreis haben {zahl(oz_all)} Öffnungszeiten in OpenStreetMap, und bei {zahl(oz_alt_all)} davon hat sie seit über zwei Jahren niemand bestätigt. Aktuelle Zeiten haben damit nur {prozent(oz_akt_all, n_all)} der Betriebe. Bei Gesundheit, dem Thema mit den meisten Fragen nach Öffnungszeiten, sind es {prozent(gesund["oz_aktuell"], gesund["betriebe"])}.</p>
  <figure class="lk-figur">
    <div id="lk-vergleich" class="lk-balken" role="img" aria-label="Balkendiagramm: Anteil der Betriebe mit aktuellen und veralteten Öffnungszeiten je Thema"></div>
    <figcaption>Anteil der Betriebe je Thema mit aktuellen und mit veralteten Öffnungszeiten in OpenStreetMap.</figcaption>
  </figure>
  <details class="lk-tabelle"><summary>Als Tabelle</summary>
  <div class="tabelle-scroll" tabindex="0" role="region" aria-label="Tabelle: Suchanfragen und Öffnungszeiten je Thema">
  <table class="daten"><thead><tr><th scope="col">Thema</th><th scope="col">Einblendungen</th><th scope="col">davon „Öffnungszeiten“</th><th scope="col">Betriebe</th><th scope="col">aktuelle Zeiten</th><th scope="col">veraltete Zeiten</th></tr></thead><tbody>{vergl_tab}</tbody></table></div>
  </details>
  <p>Auch die Orte selbst sind nicht überall vollständig: Für {e(", ".join(ohne_ot))} sind in OpenStreetMap keine Ortsteile eingetragen. Welche Angaben bei jedem einzelnen Betrieb fehlen, zeigt der <a href="/betriebe/karten-check/">Karten-Check</a>.</p>
  <div class="tabelle-scroll" tabindex="0" role="region" aria-label="Tabelle: Suchanfragen und Datenlage je Gemeinde">
  <table class="daten lk-gem"><thead><tr><th scope="col">Gemeinde</th><th scope="col">Einblendungen</th><th scope="col">Betriebe</th><th scope="col">aktuelle Öffnungszeiten</th><th scope="col">mit Website</th><th scope="col">Ortsteile in OSM</th></tr></thead><tbody>{tab_gem}</tbody></table></div>
</section>

<section aria-labelledby="lk-offen">
  <h2 id="lk-offen">Welche Daten nicht offen sind</h2>
  <p>Für unsere Projekte nutzen wir offene Daten. Manche Daten, die im Alltag wichtig wären, gibt es im Landkreis aber nur als PDF oder gar nicht öffentlich. Die Liste gibt unseren Kenntnisstand vom Dezember 2026 wieder.</p>
  <div class="tabelle-scroll" tabindex="0" role="region" aria-label="Tabelle: Datenlage im Landkreis Börde">
  <table class="daten links lk-daten"><thead><tr><th scope="col">Daten</th><th scope="col">Status</th><th scope="col">Wer sie hat</th></tr></thead><tbody>{tab_daten}</tbody></table></div>
  <p>Kennen Sie eine offene Quelle, die hier fehlt, oder hat sich etwas geändert? Dann schreiben Sie uns über die <a href="/feedback/">Feedback-Seite</a>.</p>
</section>

<section class="lk-text" aria-labelledby="lk-wie">
  <h2 id="lk-wie">Wie wir zählen</h2>
  <p>Die Suchanfragen stammen aus der Google Search Console von oklab-boerde.de. Erfasst sind nur Anfragen, bei denen unsere Website in den Ergebnissen erschien, nicht alle Suchen zur Börde. Google blendet seltene Anfragen aus; von {zahl(such["impressionen_gesamt"])} Einblendungen im Zeitraum sind {zahl(imp_tab)} einer Anfrage zugeordnet. Die Themen ordnen wir über Stichwörter zu, Ortsnamen über die Liste der Gemeinden, Ortsteile und Dörfer. Die Zahlen übernehmen wir einmal im Monat.</p>
  <p>Die Angaben zu Betrieben und Öffnungszeiten stammen aus OpenStreetMap und werden jede Woche aktualisiert.</p>
</section>

<section class="lk-text" aria-labelledby="lk-faq">
  <h2 id="lk-faq">Häufige Fragen</h2>
  <div class="lk-faq">{faq_html}</div>
</section>"""

    jsonld = [
        {"@context": "https://schema.org", "@type": "Dataset", "name": "Datenlücken im Landkreis Börde",
         "description": "Suchanfragen nach Thema und Gemeinde, Vollständigkeit der Öffnungszeiten in OpenStreetMap und "
                        "Übersicht über offene und nicht offene Daten im Landkreis Börde.",
         "url": f"{BASIS_URL}/luecken/", "inLanguage": "de", "isAccessibleForFree": True,
         "spatialCoverage": {"@type": "Place", "name": "Landkreis Börde, Sachsen-Anhalt"},
         "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{BASIS_URL}/luecken/data.json"},
         "creator": {"@type": "Organization", "name": "OK Lab Börde", "url": f"{BASIS_URL}/"}},
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
    ]
    quelle = ('Suchanfragen: Google Search Console von oklab-boerde.de. Betriebe und Ortsteile: © '
              '<a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a> (ODbL). Gemeindegrenzen: '
              '© GeoBasis-DE / BKG (VG250), <a href="https://www.govdata.de/dl-de/by-2-0">dl-de/by-2-0</a>. Ohne Gewähr.')
    html = seite(titel="Datenlücken in der Börde: Was gesucht wird und was fehlt | OK Lab Börde",
                 beschreibung=("Wonach Menschen im Landkreis Börde suchen, wo Öffnungszeiten und Ortsteile in den offenen "
                               "Daten fehlen und welche Daten nur als PDF oder gar nicht offen sind."),
                 pfad="/luecken/", inhalt=inhalt, brotkrumen=[("Start", "/"), ("Datenlücken", None)], jsonld=jsonld,
                 extra_head='<link rel="stylesheet" href="/assets/luecken.css">\n  <script defer src="/assets/luecken.js"></script>',
                 quelle=quelle)
    (OUT / "index.html").write_text(html, "utf-8", newline="\n")
    print(f"{n_all} Betriebe, {oz_all} mit Öffnungszeiten, {oz_akt_all} aktuell; Gesundheit {gesund['oz_aktuell']}/{gesund['betriebe']}; "
          f"ohne Ortsteile: {', '.join(ohne_ot)}")


if __name__ == "__main__":
    main()
