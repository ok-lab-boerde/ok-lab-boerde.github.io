"""Schreibt die Seite des Simulators „Was wäre, wenn …?“ für die Niedere Börde.

Liest nur die fertigen JSON-Dateien aus was-waere-wenn/<gemeinde>/ (für Kennzahlen im Text) und
schreibt was-waere-wenn/<gemeinde>/index.html. Das Rechnen übernimmt im Browser assets/simulator.js
mit dem Rechenkern assets/simulator-rechnen.js.

  python scripts/simulator/build.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

HIER = Path(__file__).resolve().parent
ROOT = HIER.parent.parent
sys.path.insert(0, str(HIER))
sys.path.insert(0, str(ROOT / "scripts" / "orte"))

import region  # noqa: E402
from seiten import e, seite  # noqa: E402

PFAD = f"/was-waere-wenn/{region.GEMEINDE_SLUG}/"
DATEN = ROOT / "was-waere-wenn" / region.GEMEINDE_SLUG

TITEL = "Was wäre, wenn …? Erreichbarkeit in der Niederen Börde | OK Lab Börde"
BESCHREIBUNG = ("Gedankenspiel für die Niedere Börde: Wie viele Menschen erreichen Hausarzt, Apotheke, "
                "Laden, Grundschule oder Kita noch in kurzer Zeit, wenn etwas wegfällt?")

# Belege für den Absatz zur KV-Einstufung (nur als Link, Lizenz nicht geprüft, deshalb nicht in QUELLEN)
BBSR_URL = ("https://www.bbsr.bund.de/BBSR/DE/forschung/raumbeobachtung/Raumabgrenzungen/deutschland/regionen/"
            "bbsr-mittelbereiche/Mittelbereiche.html")
KVSA_PDF = ("https://www.kvsa.de/fileadmin/user_upload/PDF/Praxis/Vertragsaerztliche_Taetigkeiten/Zulassung/"
            "Bedarfsplanung/Beschluss_2026-12-14_Lesefassung.pdf")
KVSA_SEITE = "https://www.kvsa.de/praxis/zulassung/bedarfsplanung/unterversorgung-2027"
KVSA_BEDARF = "https://www.kvsa.de/praxis/zulassung/bedarfsplanung"

ARTEN = [("hausarzt", "Hausarztpraxis"), ("apotheke", "Apotheke"), ("lebensmittel", "Lebensmittelgeschäft"),
         ("grundschule", "Grundschule"), ("kita", "Kita")]
VERKEHRSMITTEL = [("fuss", "zu Fuß"), ("rad", "Rad"), ("oev", "Bus und Bahn"), ("auto", "Auto")]


def rund(n: float) -> int:
    """Wie SimRechnen.rund: unter 1.000 auf 10, sonst auf 100."""
    schritt = 10 if n < 1000 else 100
    return int(round(n / schritt) * schritt)


def zahl(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def datum(iso: str) -> str:
    """2026-12-16 -> 16.12.2026; andere Texte bleiben, wie sie sind."""
    t = iso.split("-")
    return f"{t[2]}.{t[1]}.{t[0]}" if len(t) == 3 and all(x.isdigit() for x in t) else iso


WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
          "November", "Dezember"]


def abfahrt_text(iso: str) -> str:
    """2027-01-12T08:00:00+01:00 -> „Dienstag, 12. Januar 2027, 8:00 Uhr“."""
    t = datetime.fromisoformat(iso)
    return f"{WOCHENTAGE[t.weekday()]}, {t.day}. {MONATE[t.month - 1]} {t.year}, {t.hour}:{t.minute:02d} Uhr"


def linien_ohne_wirkung(zeiten: dict) -> list[str]:
    """Linien, deren Wegnehmen die Zeiten für Bus und Bahn gar nicht ändert (Datei gleich modi.oev)."""
    oev = zeiten.get("modi", {}).get("oev")
    pfad = DATEN / "linien.json"
    if not oev or not pfad.exists():
        return []
    ohne = []
    for linie in json.loads(pfad.read_text(encoding="utf-8")):
        datei = DATEN / "ohne-linie" / f"{linie['route_id']}.json"
        if datei.exists() and json.loads(datei.read_text(encoding="utf-8")).get("modi", {}).get("oev") == oev:
            ohne.append(linie["route_id"])
    return ohne


def quellen_html(modi: set[str]) -> str:
    """Nur öffentliche Felder (name, url, lizenz, stand); „intern“ wird nie ausgegeben."""
    zeilen = []
    for q in region.QUELLEN:
        if q.get("nur_mit_modus") and q["nur_mit_modus"] not in modi:
            continue
        zeilen.append(f'<li><a href="{e(q["url"])}">{e(q["name"])}</a>. Lizenz: {e(q["lizenz"])}. '
                      f'Stand: {e(q["stand"])}.</li>')
    return '<ul class="eintraege">' + "".join(zeilen) + "</ul>"


def inhalt(zellen: dict, einr: dict, zeiten: dict) -> str:
    ew = sum(z[2] for z in zellen["zellen"] if isinstance(z[2], (int, float)))
    n_zellen = len(zellen["zellen"])
    ortsteile = ", ".join(o["name"] for o in zellen["ortsteile"])
    begrenzt = zellen.get("ab65_begrenzt", 0)
    hat_oev = "oev" in zeiten.get("modi", {})
    abfahrt = zeiten.get("abfahrt") or region.OEV_ABFAHRT
    meta = json.dumps({"abfahrt_text": abfahrt_text(abfahrt) if hat_oev else "",
                       "linien_ohne_wirkung": linien_ohne_wirkung(zeiten), "k": region.TOP_K}, ensure_ascii=False)
    arten_opt = "".join(f'<option value="{k}">{e(t)}</option>' for k, t in ARTEN)
    schwellen_opt = "".join(f'<option value="{s}">{s} Minuten</option>' for s in region.SCHWELLEN_AUSWAHL)
    ot_opt = "".join(f'<option value="{i}">{e(o["name"])}</option>' for i, o in enumerate(zellen["ortsteile"]))
    modi_html = "".join(
        f'<label class="sim-radio"><input type="radio" name="sim-modus" value="{k}"> {e(t)}</label>'
        for k, t in VERKEHRSMITTEL)
    oev_methode = (f"<li><strong>Bus und Bahn:</strong> gerechnet für eine Abfahrt am {e(abfahrt_text(abfahrt))}, "
                   "einem Schultag außerhalb der Ferien, mit den Fußwegen zur Haltestelle und von dort zum Ziel. "
                   "Andere Tageszeiten rechnet der Simulator nicht.</li>\n" if hat_oev else "")
    oev_fehlt = ("" if hat_oev else
                 "<li><strong>Bus und Bahn</strong> sind noch nicht berechnet. Die Fahrpläne kommen als Nächstes "
                 "dazu, danach auch das Wegnehmen einzelner Buslinien.</li>\n")
    begrenzt_satz = (f" In {begrenzt} {'Zelle' if begrenzt == 1 else 'Zellen'} war die Zahl ab 65 größer als die "
                     "Einwohnerzahl, weil der Zensus kleine Werte zufällig verändert. Dort zählen wir höchstens so "
                     "viele Menschen ab 65, wie in der Zelle wohnen.") if begrenzt else ""
    note_url = "https://www.openstreetmap.org/note/new#map=13/52.235/11.53"

    return f"""<h1>Was wäre, wenn …? Erreichbarkeit in der Niederen Börde</h1>
<p class="lead">Ein Gedankenspiel: Wie viele Menschen in der Gemeinde Niedere Börde erreichen eine Hausarztpraxis, eine Apotheke, ein Lebensmittelgeschäft, eine Grundschule oder eine Kita in kurzer Zeit? Und was ändert sich, wenn eine Einrichtung wegfällt oder eine dazukommt? Sie wählen selbst, was wegfällt. Beim Aufruf ist nichts weggenommen. Das ist keine echte Planung und keine angekündigte Schließung.</p>
<p class="sim-vorschau"><strong>Vorschau.</strong> Diese Seite ist noch nicht öffentlich verlinkt. Die Liste der Einrichtungen wird noch geprüft.</p>
<noscript><p class="sim-vorschau">Der Simulator rechnet im Browser und braucht dafür JavaScript.</p></noscript>
<script type="application/json" id="sim-meta">{meta}</script>
<p class="sim-hinweis" id="sim-hinweis" role="status" aria-live="polite" hidden></p>

<form class="sim-bedienung" id="sim-form" aria-label="Gedankenspiel einstellen">
  <fieldset class="sim-feld">
    <legend>Was soll man erreichen?</legend>
    <label class="sim-label" for="sim-kat">Art der Einrichtung</label>
    <select id="sim-kat">{arten_opt}</select>
  </fieldset>

  <fieldset class="sim-feld">
    <legend>Unterwegs</legend>
    <div class="sim-modi" id="sim-modi">{modi_html}</div>
    <p class="klein" id="sim-oev-hinweis" hidden>Bus und Bahn: Berechnung folgt.</p>
    <label class="sim-label" for="sim-schwelle">Höchstens</label>
    <select id="sim-schwelle">{schwellen_opt}</select>
  </fieldset>

  <fieldset class="sim-feld sim-weg">
    <legend>Was fällt weg?</legend>
    <p class="klein" id="sim-weg-info"></p>
    <label class="sim-label" for="sim-filter">Liste durchsuchen</label>
    <input type="search" id="sim-filter" autocomplete="off" placeholder="Ort, z. B. Samswegen">
    <label class="sim-schalter"><input type="checkbox" id="sim-alle"> <span id="sim-alle-text">Alle zeigen</span></label>
    <div class="sim-liste" id="sim-liste" role="group" aria-label="Einrichtungen zum Wegnehmen"></div>
    <div class="sim-linie" id="sim-linie-feld">
      <label class="sim-label" for="sim-linie">Buslinie wegnehmen</label>
      <select id="sim-linie" disabled><option value="">keine</option></select>
      <p class="klein" id="sim-linie-hinweis">Buslinien: Berechnung folgt.</p>
    </div>
  </fieldset>

  <fieldset class="sim-feld">
    <legend>Was kommt dazu?</legend>
    <p class="klein">Eine neue Einrichtung der gewählten Art in der Ortsmitte eines Ortsteils.</p>
    <label class="sim-label" for="sim-ot">Ortsteil</label>
    <div class="sim-zeile">
      <select id="sim-ot">{ot_opt}</select>
      <button type="button" class="mehr" id="sim-neu">Dazunehmen</button>
    </div>
  </fieldset>
</form>

<section class="sim-auswahl" id="sim-auswahl-bereich" aria-labelledby="h-auswahl">
  <h2 id="h-auswahl" tabindex="-1">Ihr Gedankenspiel</h2>
  <ul class="eintraege" id="sim-auswahl"></ul>
  <p class="sim-zeile"><button type="button" class="mehr" id="sim-zurueck">Alles zurücksetzen</button>
  <button type="button" class="mehr" id="sim-kopieren">Link kopieren</button></p>
  <p class="klein" id="sim-kopiert" role="status" aria-live="polite"></p>
</section>

<section class="sim-ergebnis" aria-labelledby="h-ergebnis">
  <h2 id="h-ergebnis">Ergebnis</h2>
  <div id="sim-ergebnis" aria-live="polite" aria-atomic="true"><p class="klein">Die Daten werden geladen …</p></div>
  <h3 id="sim-arten-titel">Alle Arten von Einrichtungen</h3>
  <div class="tabelle-scroll" id="sim-arten-bereich" tabindex="0" role="region" aria-label="Ergebnis je Art der Einrichtung">
    <table class="daten" id="sim-arten"></table>
  </div>
</section>

<section id="sim-karte-bereich" aria-labelledby="h-karte">
  <h2 id="h-karte">Karte</h2>
  <p class="klein">Jedes Quadrat ist eine bewohnte Zensus-Zelle von 100 mal 100 Metern.</p>
  <div class="ok-karte sim-karte" id="sim-karte" role="region" aria-label="Karte der bewohnten Zellen"></div>
  <ul class="sim-legende" id="sim-legende" aria-label="Legende"></ul>
</section>

<section id="sim-ortsteile-bereich" aria-labelledby="h-ortsteile">
  <h2 id="h-ortsteile">Je Ortsteil</h2>
  <div class="tabelle-scroll" tabindex="0" role="region" aria-label="Ergebnis je Ortsteil">
    <table class="daten" id="sim-ortsteile"></table>
  </div>
</section>

<section aria-labelledby="h-rechnen">
  <h2 id="h-rechnen">So wird gerechnet</h2>
  <ul class="eintraege">
    <li><strong>Menschen:</strong> Zensus 2022, Gitter mit Zellen von 100 mal 100 Metern. Gezählt werden die {zahl(n_zellen)} bewohnten Zellen in der Gemeinde, zusammen rund {zahl(rund(ew))} Menschen. Ortsteile: {e(ortsteile)}.</li>
    <li><strong>Wege:</strong> Für jede Zelle sind die Zeiten auf echten Wegen gerechnet, nicht in Luftlinie: zu Fuß, mit dem Rad und mit dem Auto über das Straßen- und Wegenetz aus OpenStreetMap. Gerechnet hat die freie Software MOTIS.</li>
    {oev_methode}    <li><strong>Erreichbar</strong> heißt: Die schnellste noch vorhandene Einrichtung liegt innerhalb der gewählten Zeit. Gespeichert sind je Zelle die {region.TOP_K} schnellsten Einrichtungen jeder Art. Sind alle {region.TOP_K} weggenommen und lag schon die langsamste davon über der gewählten Zeit, zählt die Zelle als nicht mehr erreichbar. Lag sie noch innerhalb der Zeit, kann es eine weitere Einrichtung geben, die die Rechnung nicht kennt. Diese Menschen weist die Seite getrennt als „nicht sicher“ aus.</li>
    <li><strong>Einrichtungen jenseits der Gemeindegrenze</strong> zählen mit, bis 25 Kilometer um die Gemeinde.</li>
    <li><strong>Neue Einrichtung:</strong> Sie steht an der Ortsmitte des gewählten Ortsteils. Es zählt die Zeit dorthin.</li>
    <li><strong>Gerundet:</strong> Der Zensus verändert kleine Werte leicht, damit niemand erkennbar ist. Deshalb sind alle Zahlen gerundet: unter 1.000 auf 10, ab 1.000 auf 100.</li>
    <li><strong>Ab 65:</strong> Sehr kleine Werte setzt der Zensus auf null. Die Zahl der Menschen ab 65 ist darum eher zu niedrig, wir schreiben „mindestens“.{begrenzt_satz}</li>
    <li><strong>Schulen und Kitas:</strong> Welche Schule ein Kind besucht, regelt der Schulbezirk. Einen Kita-Platz vergeben Gemeinde und Träger. Schulbezirke und Plätze zählen hier nicht, gerechnet wird nur die Erreichbarkeit.</li>
  </ul>
</section>

<section aria-labelledby="h-fehlt">
  <h2 id="h-fehlt">Was fehlt</h2>
  <ul class="eintraege">
    {oev_fehlt}    <li><strong>Keine Prognose:</strong> Wie sich die Bevölkerung bis 2040 je Gemeinde entwickelt, ist nicht als offene Daten verfügbar.</li>
    <li><strong>Keine Daten der Kassenärztlichen Vereinigung:</strong> Praxisstandorte und das Alter der Hausärztinnen und Hausärzte sind nicht offen. Die Praxen stammen deshalb aus OpenStreetMap.</li>
    <li><strong>Hofläden und Automaten</strong> zählen nicht als Lebensmittelgeschäft.</li>
    <li><strong>Prüfung der Einrichtungen:</strong> Die Einrichtungen stammen aus OpenStreetMap (Stand {e(datum(einr.get("stand", "")))}). Ob die Liste vollständig ist, prüfen wir noch.</li>
  </ul>
  <p class="klein">Mehr zu fehlenden offenen Daten steht auf der Seite <a href="/luecken/">Datenlücken</a>.</p>
</section>

<section class="korrektur" aria-labelledby="h-eintragen">
  <h2 id="h-eintragen">Einrichtung fehlt?</h2>
  <p>Die Einrichtungen kommen aus <a href="https://www.openstreetmap.org">OpenStreetMap</a>, der freien Karte, die alle bearbeiten können. Fehlt eine Praxis, eine Apotheke, ein Laden, eine Schule oder eine Kita, oder gibt es eine nicht mehr, lässt sich das dort ändern:</p>
  <ol class="schritte">
    <li>Mit <a href="https://mapcomplete.org/">MapComplete</a> eintragen. Das geht im Browser und auf dem Handy, ein kostenloses OpenStreetMap-Konto genügt.</li>
    <li>Nur eintragen, was man selbst gesehen hat, zum Beispiel am Schild. Keine privaten Angaben.</li>
    <li>Ohne Konto geht es über einen <a href="{note_url}" rel="nofollow">Hinweis an der Karte</a>.</li>
  </ol>
  <p class="klein">Neue Einträge erscheinen hier erst nach der nächsten Neuberechnung.</p>
</section>

<section aria-labelledby="h-kv">
  <h2 id="h-kv">Einstufung der Kassenärztlichen Vereinigung</h2>
  <p>Die Kassenärztliche Vereinigung (KV) plant die Zahl der Hausarztsitze in Planungsgebieten, den Mittelbereichen. Laut <a href="{BBSR_URL}">Bundesinstitut für Bau-, Stadt- und Raumforschung (BBSR)</a> gehört die Niedere Börde zum Mittelbereich Magdeburg. Für Hausärzte teilt der <a href="{KVSA_BEDARF}">Bedarfsplan der KV Sachsen-Anhalt</a> diesen Bereich in Magdeburg-Stadt und Magdeburg-Umland. Die Niedere Börde gehört zu Magdeburg-Umland, zusammen mit Barleben, Hohe Börde, Sülzetal, Wanzleben-Börde und Wolmirstedt. In den <a href="{KVSA_PDF}">Beschlüssen der KV Sachsen-Anhalt</a>, die ab 1. Januar 2027 gelten, steht für Magdeburg-Umland bei Hausärzten weder Unterversorgung noch drohende Unterversorgung.</p>
  <p>Diese Einstufung vergleicht die Zahl der Ärztinnen und Ärzte mit der Zahl der Einwohner im ganzen Bereich. Der Simulator rechnet dagegen Wegezeiten. Beides misst etwas anderes.</p>
  <p class="klein">Quellen: <a href="{BBSR_URL}">BBSR, Mittelbereiche</a> (Stand: Referenztabelle 2025); <a href="{KVSA_BEDARF}">KV Sachsen-Anhalt, Bedarfsplanung</a> (Zuordnung zu Magdeburg-Umland laut Auskunft der Geschäftsstelle des Landesausschusses, Dezember 2026); <a href="{KVSA_PDF}">KV Sachsen-Anhalt, Beschluss vom 14.12.2026 (Lesefassung, PDF)</a>, verlinkt auf der Seite <a href="{KVSA_SEITE}">Unterversorgung 2027</a>.</p>
</section>

<section aria-labelledby="h-quellen">
  <h2 id="h-quellen">Quellen</h2>
  {quellen_html(set(zeiten.get("modi", {})))}
  <p class="klein">Alle Angaben ohne Gewähr. Rechenwege und Skripte stehen im <a href="https://github.com/ok-lab-boerde/ok-lab-boerde.github.io/tree/main/scripts/simulator">Quellcode</a>.</p>
</section>"""


def version(datei: str) -> str:
    """Kurzer Prüfwert der Datei für die Adresse: Nach einer Änderung lädt der Browser die neue Fassung
    statt einer alten aus dem Zwischenspeicher (sonst passen Rechenkern und Seite nicht zusammen)."""
    return hashlib.sha256((ROOT / "assets" / datei).read_bytes()).hexdigest()[:10]


def bauen() -> Path:
    zellen = json.loads((DATEN / "zellen.json").read_text(encoding="utf-8"))
    einr = json.loads((DATEN / "einrichtungen.json").read_text(encoding="utf-8"))
    zeiten = json.loads((DATEN / "zeiten.json").read_text(encoding="utf-8"))
    # Fahrpläne nur nennen, wenn Zeiten für Bus und Bahn auf der Seite stehen
    delfi = "DELFI-Sollfahrplandaten (CC BY); " if "oev" in zeiten.get("modi", {}) else ""
    quelle = ("Daten: © Statistische Ämter des Bundes und der Länder (Zensus 2022, dl-de/by-2-0); "
              '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a> (ODbL); '
              f"{delfi}© GeoBasis-DE / BKG (VG250), dl-de/by-2-0. Ohne Gewähr.")
    html = seite(titel=TITEL, beschreibung=BESCHREIBUNG, pfad=PFAD, inhalt=inhalt(zellen, einr, zeiten),
                 brotkrumen=[("Start", "/"), ("Was wäre, wenn …?", None)], index=not region.VORSCHAU,
                 karte=True, quelle=quelle,
                 extra_head=(f'<link rel="stylesheet" href="/assets/simulator.css?v={version("simulator.css")}">\n'
                             f'  <script src="/assets/simulator-rechnen.js?v={version("simulator-rechnen.js")}" defer></script>\n'
                             f'  <script src="/assets/simulator.js?v={version("simulator.js")}" defer></script>'))
    ziel = DATEN / "index.html"
    ziel.write_text(html, encoding="utf-8", newline="\n")
    return ziel


if __name__ == "__main__":
    assert 60 <= len(TITEL) <= 70, len(TITEL)
    assert len(BESCHREIBUNG) <= 160, len(BESCHREIBUNG)
    print(f"geschrieben: {bauen().relative_to(ROOT)} (Titel {len(TITEL)}, Beschreibung {len(BESCHREIBUNG)} Zeichen)")
