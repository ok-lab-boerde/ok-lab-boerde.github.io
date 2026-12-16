"""Meshtastic in der Börde: Einstiegsseite zum offenen Funk-Mesh ohne Handynetz.

Erzeugt `mesh/index.html`. Reiner Text, keine Daten. Die technischen Angaben stammen aus der Meshtastic-Dokumentation
(Stand Dezember 2026, Doku-Version 2.8) und stehen gesammelt in EINSTELLUNGEN, damit sie leicht nachzuprüfen sind.
Läuft im Wochen-Workflow mit, damit Kopf und Fuß aktuell bleiben. Aufruf: python scripts/mesh/build.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "orte"))
from seiten import BASIS_URL, e, seite  # noqa: E402

OUT = ROOT / "mesh"

DOKU_LORA = "https://meshtastic.org/docs/configuration/radio/lora/"
DOKU_FUNK = "https://meshtastic.org/docs/overview/radio-settings/"
DOKU_LAENDER = "https://meshtastic.org/docs/configuration/region-by-country/"
DOKU_KRYPTO = "https://meshtastic.org/docs/overview/encryption/"
DOKU_GERAETE = "https://meshtastic.org/docs/hardware/devices/"
DOKU_GRUPPEN = "https://meshtastic.org/docs/community/local-groups"
FLASHER = "https://flasher.meshtastic.org/"
FIRMWARE = "https://github.com/meshtastic/firmware"
PM_LAND = ("https://mid.sachsen-anhalt.de/fileadmin/tsa_rssinclude/ministerium-fuer-infrastruktur-und-digitales_06_06_2026_"
           "pressemitteilung_sachsen-anhalter-gewinnt-cio-innovationswettbewerb-2026.pdf")

# (Einstellung, Wert, Erklärung, Quelle)
EINSTELLUNGEN = [
    ("Region", "EU_868", "Für Deutschland vorgesehen. EU_433 ist auch erlaubt, darf aber nur mit viel weniger Leistung senden.", DOKU_LAENDER),
    ("Frequenz", "869,525 MHz", "Die Mitte des Kanals, den die Voreinstellung LongFast in Europa nutzt. Alle Geräte mit Werkseinstellung treffen sich hier.", DOKU_FUNK),
    ("Frequenzbereich", "869,4 bis 869,65 MHz", "Ein schmales Band, das in Europa ohne Lizenz genutzt werden darf.", DOKU_LORA),
    ("Sendeleistung", "höchstens 27 dBm (0,5 Watt)", "Grenze für dieses Band. Viele Geräte senden mit weniger.", DOKU_LORA),
    ("Sendezeit", "höchstens 10 Prozent", "Jedes Gerät darf in einer Stunde höchstens sechs Minuten senden. Die Firmware achtet selbst darauf.", DOKU_LORA),
    ("Voreinstellung", "LongFast", "Gute Mischung aus Reichweite und Tempo, etwa 1 Kilobit pro Sekunde. Für kurze Textnachrichten reicht das.", DOKU_FUNK),
    ("Weiterleitungen", "3", "So oft wird eine Nachricht höchstens von anderen Geräten weitergegeben (Hops).", DOKU_LORA),
]

FAQ = [
    ("Ist Meshtastic in Deutschland erlaubt?",
     "Ja. Meshtastic nutzt ein Frequenzband, das in Europa ohne Lizenz und ohne Anmeldung genutzt werden darf. Dafür sind "
     "Sendeleistung und Sendezeit begrenzt. Mit der Region EU_868 hält die Firmware diese Grenzen ein."),
    ("Wie weit reicht ein Gerät?",
     "Das hängt vor allem von der Höhe der Antenne ab. Zwischen zwei Geräten in Bodennähe sind es oft nur wenige Kilometer, "
     "in Häusern noch weniger. Von einem Dach, Turm oder Hügel aus reicht ein Gerät deutlich weiter. In der flachen Börde "
     "helfen schon wenige hoch angebrachte Geräte, die Nachrichten weitergeben."),
    ("Brauche ich Internet, eine SIM-Karte oder einen Vertrag?",
     "Nein. Die Geräte funken direkt miteinander. Das Smartphone verbindet sich nur per Bluetooth mit dem eigenen Gerät und "
     "dient als Tastatur und Bildschirm. Laufende Kosten gibt es nicht."),
    ("Kann jemand meine Nachrichten mitlesen?",
     "Auf dem voreingestellten Hauptkanal ja: Sein Schlüssel ist öffentlich bekannt, alle Geräte können ihn lesen. "
     "Direktnachrichten an ein bestimmtes Gerät sind dagegen Ende-zu-Ende verschlüsselt. Für eine Gruppe lässt sich ein "
     "eigener Kanal mit eigenem Schlüssel anlegen."),
    ("Ersetzt Meshtastic den Notruf?",
     "Nein. Meshtastic ist kein Notrufsystem, und niemand ist verpflichtet, Nachrichten zu lesen oder weiterzugeben. "
     "Wenn das Telefon funktioniert, wählen Sie im Notfall 112. Bei einem Stromausfall kann das Mesh helfen, Familie, "
     "Nachbarn oder den Verein zu erreichen."),
    ("Was ist der Unterschied zu LoRaWAN und The Things Network?",
     "Beide nutzen dieselbe Funktechnik LoRa. LoRaWAN bringt Messwerte von Sensoren über feste Gateways ins Internet. "
     "Meshtastic verbindet Geräte direkt miteinander, ohne Gateway und ohne Internet, und ist für Textnachrichten gedacht."),
    ("Zeigt das OK Lab, wo Geräte in der Börde stehen?",
     "Nein. Namen und genaue Positionen der Geräte gehören oft zu Privatleuten. Wir planen höchstens eine grobe "
     "Abdeckungskarte, die zeigt, in welchen Gegenden schon ein Mesh empfangen wird, ohne Namen und ohne genaue Orte."),
]


def a(url: str, text: str) -> str:
    return f'<a href="{e(url)}">{e(text)}</a>'


def main() -> None:
    OUT.mkdir(exist_ok=True)
    tab = "".join(
        f'<tr><th scope="row">{e(n)}</th><td><strong>{e(w)}</strong><span class="ms-hinweis">{e(h)}</span></td>'
        f'<td>{a(q, "Doku")}</td></tr>' for n, w, h, q in EINSTELLUNGEN)
    faq_html = "".join(f"<details><summary>{e(q)}</summary><p>{e(t)}</p></details>" for q, t in FAQ)

    inhalt = f"""<header class="ms-kopf">
  <h1>Meshtastic in der Börde: Nachrichten ohne Handynetz</h1>
  <p class="lead">Kleine Funkgeräte, die Textnachrichten von Gerät zu Gerät weiterreichen, ohne Mobilfunk, ohne Internet und ohne Vertrag. Diese Seite erklärt, was Meshtastic ist, wozu es im Landkreis Börde taugt und wie Sie einsteigen.</p>
</header>

<section class="ms-text" aria-labelledby="ms-was">
  <h2 id="ms-was">Was ist Meshtastic?</h2>
  <p>Meshtastic ist freie Software für kleine Funkplatinen. Die Geräte nutzen <strong>LoRa</strong>, eine Funktechnik für große Reichweite bei sehr wenig Strom. Dafür ist sie langsam: Es passen nur kurze Texte hindurch, keine Fotos und keine Sprache.</p>
  <p>Jedes Gerät empfängt Nachrichten und gibt sie an andere Geräte in Reichweite weiter. So entsteht ein <strong>Mesh</strong>, ein Netz ohne Mittelpunkt: Fällt ein Gerät aus, laufen die Nachrichten über andere. Bedient wird das Gerät meist mit der Meshtastic-App auf dem Smartphone, verbunden per Bluetooth.</p>
  <p>Die Firmware ist Open Source unter der Lizenz GPL-3.0 ({a(FIRMWARE, "Quellcode auf GitHub")}). Hinter Meshtastic steht keine Firma, die Geld für den Betrieb verlangt.</p>
</section>

<section class="ms-text" aria-labelledby="ms-wozu">
  <h2 id="ms-wozu">Wozu in der Börde?</h2>
  <ul>
    <li><strong>Funklöcher:</strong> Zwischen den Dörfern, in der Colbitz-Letzlinger Heide, im Flechtinger Höhenzug oder im Drömling ist das Handynetz nicht überall gut. Das Mesh braucht keinen Sendemast.</li>
    <li><strong>Stromausfall:</strong> Die Geräte brauchen so wenig Strom, dass eine Powerbank oder ein kleines Solarmodul tagelang reicht. Wenn Handynetz und Internet ausfallen, bleibt das Mesh in Betrieb.</li>
    <li><strong>Draußen unterwegs:</strong> Auf dem Feld, beim Wandern, Radfahren oder bei Veranstaltungen kann eine Gruppe auf einem eigenen Kanal Kontakt halten.</li>
    <li><strong>Technik lernen:</strong> Funk, Antennen, Verschlüsselung und Netze lassen sich hier anfassen und ausprobieren, auch in der Schule oder im Verein.</li>
  </ul>
  <p>Die flache Börde ist für Funk günstig: Wenige Hindernisse, und ein Gerät auf einem Dach oder Turm erreicht viele Orte. Damit ein Mesh trägt, braucht es aber Menschen, die Geräte dauerhaft laufen lassen, am besten erhöht und mit Strom versorgt.</p>
  <p>Auch das Land Sachsen-Anhalt hat die Idee entdeckt: Ein Notrufnetz auf Basis von Meshtastic aus dem Burgenlandkreis hat den CIO-Innovationswettbewerb des Landes 2026 gewonnen ({a(PM_LAND, "Pressemitteilung des Ministeriums, PDF")}).</p>
</section>

<section class="ms-text" aria-labelledby="ms-start">
  <h2 id="ms-start">So steigen Sie ein</h2>
  <ol class="ms-schritte">
    <li><strong>Gerät besorgen.</strong> Meshtastic läuft auf vielen Platinen verschiedener Hersteller. Wichtig ist die Ausführung für 868 MHz und eine passende Antenne. Welche Geräte unterstützt werden, steht in der {a(DOKU_GERAETE, "Geräteliste von Meshtastic")}.</li>
    <li><strong>Firmware aufspielen.</strong> Das geht im Browser mit dem {a(FLASHER, "Meshtastic Web Flasher")}, über ein USB-Kabel. Viele Geräte werden schon mit Meshtastic verkauft.</li>
    <li><strong>App verbinden.</strong> Die Meshtastic-App gibt es für Android und iPhone. Sie verbindet sich per Bluetooth mit dem Gerät.</li>
    <li><strong>Region einstellen.</strong> Als Region <strong>EU_868</strong> wählen. Ohne Region sendet das Gerät nicht. Die Voreinstellung LongFast nicht ändern, sonst hören Sie die anderen Geräte nicht.</li>
    <li><strong>Namen und Position festlegen.</strong> Einen Namen wählen, der nicht Ihren vollen Namen oder Ihre Adresse verrät. Steht das Gerät zu Hause, die Position ungenau stellen oder gar nicht senden (siehe unten).</li>
  </ol>
  <p>Sendet das Gerät zum ersten Mal, tauchen in der App nach und nach andere Geräte in Reichweite auf. Bleibt die Liste leer, hilft ein höherer Standort oder eine bessere Antenne.</p>
</section>

<section aria-labelledby="ms-werte">
  <h2 id="ms-werte">Die Einstellungen für Deutschland</h2>
  <p>Die Werte stammen aus der Meshtastic-Dokumentation (Stand Dezember 2026). Die Firmware hält sie mit der Region EU_868 von selbst ein.</p>
  <div class="tabelle-scroll" tabindex="0" role="region" aria-label="Tabelle: Meshtastic-Einstellungen für Deutschland">
  <table class="daten links ms-tabelle"><thead><tr><th scope="col">Einstellung</th><th scope="col">Wert</th><th scope="col">Quelle</th></tr></thead><tbody>{tab}</tbody></table></div>
</section>

<section class="ms-text" aria-labelledby="ms-schutz">
  <h2 id="ms-schutz">Datenschutz und Sicherheit</h2>
  <ul>
    <li><strong>Der Hauptkanal ist öffentlich.</strong> Sein Schlüssel ist bekannt, jedes Gerät kann mitlesen ({a(DOKU_KRYPTO, "Doku zur Verschlüsselung")}). Dort nichts Vertrauliches schreiben.</li>
    <li><strong>Direktnachrichten sind verschlüsselt.</strong> Nachrichten an ein einzelnes Gerät kann nur dieses lesen. Für eine Gruppe lässt sich ein eigener Kanal mit eigenem Schlüssel anlegen.</li>
    <li><strong>Die Position ist sichtbar.</strong> Viele Geräte senden regelmäßig ihren Standort, und alle in Reichweite sehen ihn. Für ein Gerät zu Hause die Genauigkeit der Position herabsetzen oder das Senden der Position abschalten.</li>
    <li><strong>Geräte hören auch Fremde.</strong> Wer ein Gerät betreibt, sieht Namen und Signale anderer Geräte. Diese Angaben bitte nicht sammeln oder veröffentlichen.</li>
  </ul>
</section>

<section class="ms-text" aria-labelledby="ms-wer">
  <h2 id="ms-wer">Wer macht mit?</h2>
  <p>Eine feste Meshtastic-Gruppe für die Börde oder Magdeburg kennen wir noch nicht. Regionale Gruppen in Deutschland stehen in der {a(DOKU_GRUPPEN, "Liste der lokalen Gruppen")} bei Meshtastic. Wer in der Börde ein Gerät betreibt oder aufstellen möchte, kann sich gern über unsere {a("/feedback/", "Feedback-Seite")} melden. Wir veröffentlichen dabei keine Namen und keine Standorte.</p>
  <p>Als Nächstes möchte das OK Lab eine grobe Abdeckungskarte bauen: In welchen Gegenden der Börde wird schon ein Mesh empfangen, und wo fehlt es noch? Dabei zeigen wir nur zusammengefasste Flächen, keine einzelnen Geräte.</p>
</section>

<section class="ms-text" aria-labelledby="ms-faq">
  <h2 id="ms-faq">Häufige Fragen</h2>
  <div class="ms-faq">{faq_html}</div>
</section>"""

    jsonld = [
        {"@context": "https://schema.org", "@type": "Article",
         "headline": "Meshtastic in der Börde: Nachrichten ohne Handynetz", "inLanguage": "de",
         "url": f"{BASIS_URL}/mesh/", "about": "Meshtastic, LoRa-Mesh-Funk im Landkreis Börde",
         "publisher": {"@type": "Organization", "name": "OK Lab Börde", "url": f"{BASIS_URL}/"}},
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": t}} for q, t in FAQ]},
    ]
    quelle = (f'Technische Angaben: {a("https://meshtastic.org/docs/", "Meshtastic-Dokumentation")}, Stand Dezember 2026. '
              'Ohne Gewähr. Meshtastic® ist eine eingetragene Marke von Meshtastic LLC.')
    html = seite(titel="Meshtastic in der Börde: Nachrichten ohne Handynetz | OK Lab Börde",
                 beschreibung=("Was Meshtastic ist, wozu Funk-Mesh ohne Handynetz und Internet in der Börde taugt, "
                               "wie Sie einsteigen und welche Einstellungen in Deutschland gelten."),
                 pfad="/mesh/", inhalt=inhalt, brotkrumen=[("Start", "/"), ("Meshtastic", None)], jsonld=jsonld,
                 extra_head='<link rel="stylesheet" href="/assets/mesh.css">', quelle=quelle)
    (OUT / "index.html").write_text(html, "utf-8", newline="\n")
    print("mesh/index.html geschrieben")


if __name__ == "__main__":
    main()
