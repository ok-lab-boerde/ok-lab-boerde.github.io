// Tests für den Rechenkern (assets/simulator-rechnen.js). Aufruf: node --test scripts/simulator/tests/
const test = require("node:test");
const assert = require("node:assert/strict");
const R = require("../../../assets/simulator-rechnen.js");

// Kleine Testdaten: 3 Zellen, 3 Einrichtungen, 2 Ortsteile.
function daten() {
  const leer = () => [[], [], []];
  const modus = (hausarzt, ortsmitte) => ({
    hausarzt, apotheke: leer(), lebensmittel: leer(), grundschule: leer(), kita: leer(), ortsmitte,
  });
  return {
    zellen: {
      stand: "test",
      ortsteile: [{ name: "A-Dorf", lon: 11, lat: 52 }, { name: "B-Dorf", lon: 11.1, lat: 52.1 }],
      zellen: [
        [11.0, 52.0, 100, 20, 0],
        [11.0, 52.1, 200, null, 0],
        [11.1, 52.1, 50, 10, 1],
      ],
      gesperrt: { ew: 0, ab65: 1 },
      ab65_begrenzt: true,
    },
    einrichtungen: [
      { id: "node/1", kat: "hausarzt", label: "Hausarzt A-Dorf 1", lon: 11, lat: 52 },
      { id: "way/2", kat: "hausarzt", label: "Hausarzt A-Dorf 2", lon: 11, lat: 52 },
      { id: "node/3", kat: "hausarzt", label: "Hausarzt B-Dorf", lon: 11.1, lat: 52.1 },
    ],
    zeiten: {
      fuss: modus([[0, 10], [1, 40], []], [[5, null], [10, null], [null, 12]]),
      rad: modus([[0, 5], [1, 20], []], [[2, null], [4, null], [null, 6]]),
      oev: modus(
        [[0, 10, 1, 20], [0, 25, 1, 35], []],
        [[5, null], [10, null], [null, 12]]
      ),
      auto: modus([[0, 3], [1, 8], [2, 4]], [[1, null], [2, null], [null, 2]]),
    },
    ohneLinie: {
      "linie-7": modus([[0, 50], [0, 55], []], [[5, null], [10, null], [null, 12]]),
    },
  };
}
const szen = (teil) => Object.assign(R.standardSzenario(), teil);

test("nichts weggenommen: vorher gleich nachher", () => {
  const b = R.bilanz(daten(), szen({ schwelle: 30 }));
  assert.deepEqual(b.vorher, b.nachher);
  assert.equal(b.vorher.ew, 300);
  assert.equal(b.vorher.ab65, 20);
  assert.equal(b.vorher.erreicht.length, 3);
});

test("naechstbeste greift: schnellste weg, zweite unter Schwelle", () => {
  // Zelle 0: node/1 (10) weg, way/2 (20) <= 30 -> bleibt erreicht
  const b = R.bilanz(daten(), szen({ schwelle: 30, weg: ["node/1"] }));
  assert.equal(b.nachher.erreicht[0], 1);
  // Zelle 1: node/1 (25) weg, way/2 (35) > 30 -> nicht mehr erreicht
  assert.equal(b.nachher.erreicht[1], 0);
  assert.equal(b.nachher.ew, 100);
  assert.equal(b.vorher.ew, 300);
});

test("alle weg: nachher 0 ohne NaN", () => {
  const b = R.bilanz(daten(), szen({ schwelle: 60, weg: ["node/1", "way/2", "node/3"] }));
  assert.equal(b.nachher.ew, 0);
  assert.equal(b.nachher.ab65, 0);
  assert.equal(b.nachher.ab65Unvollstaendig, false);
  for (const o of b.nachher.jeOrtsteil) {
    assert.equal(o.ew, 0);
    assert.equal(o.ab65, 0);
  }
  assert.ok(!Number.isNaN(b.nachher.ew));
});

test("nicht erreichbar: leere Top-k-Liste zählt nie als erreicht", () => {
  const b = R.bilanz(daten(), szen({ schwelle: 60 }));
  assert.equal(b.vorher.erreicht[2], 0);
  assert.equal(b.vorher.ew, 300); // nur Zellen 0 und 1
});

test("neue ortsmitte: Zelle erreicht, obwohl alle Einrichtungen weg", () => {
  const weg = ["node/1", "way/2", "node/3"];
  // Ortsteil 0: Zellen 0 (5 min) und 1 (10 min); Ortsteil 1: Zelle 2 (12 min)
  const b = R.bilanz(daten(), szen({ schwelle: 30, weg, neu: [{ kat: "hausarzt", ot: 0 }] }));
  assert.deepEqual(Array.from(b.nachher.erreicht), [1, 1, 0]);
  const b2 = R.bilanz(daten(), szen({ schwelle: 10, weg, neu: [{ kat: "hausarzt", ot: 0 }] }));
  assert.deepEqual(Array.from(b2.nachher.erreicht), [1, 1, 0]);
  const b3 = R.bilanz(daten(), szen({ schwelle: 10, weg, neu: [{ kat: "hausarzt", ot: 1 }] }));
  assert.deepEqual(Array.from(b3.nachher.erreicht), [0, 0, 0]); // 12 > 10
  // neu mit anderer Kategorie wirkt nicht
  const b4 = R.bilanz(daten(), szen({ schwelle: 30, weg, neu: [{ kat: "kita", ot: 0 }] }));
  assert.equal(b4.nachher.ew, 0);
});

test("linie nur bei oev", () => {
  const d = daten();
  const ohne = R.bilanz(d, szen({ modus: "fuss", schwelle: 15 }));
  const mit = R.bilanz(d, szen({ modus: "fuss", schwelle: 15, linie: "linie-7" }));
  assert.deepEqual(mit, ohne);
  const oev = R.bilanz(d, szen({ modus: "oev", schwelle: 30, linie: "linie-7" }));
  assert.equal(oev.vorher.ew, 300);  // vorher immer aus daten.zeiten
  assert.equal(oev.nachher.ew, 0);   // ohne Linie: 50/55 min > 30
});

test("linie unbekannt: wie keine Linie", () => {
  const d = daten();
  const a = R.bilanz(d, szen({ schwelle: 30 }));
  const b = R.bilanz(d, szen({ schwelle: 30, linie: "gibt-es-nicht" }));
  assert.deepEqual(b, a);
});

test("ab65 unvollstaendig: Zelle mit null zählt nicht mit", () => {
  const b = R.bilanz(daten(), szen({ schwelle: 30 }));
  assert.equal(b.vorher.ab65Unvollstaendig, true);
  assert.equal(b.vorher.ab65, 20); // Zelle 1 (null) trägt 0 bei
  // Wenn die Zelle mit null nicht erreicht wird, ist die Summe vollständig
  const c = R.bilanz(daten(), szen({ schwelle: 15 }));
  assert.equal(c.vorher.ab65Unvollstaendig, false);
});

test("ortsteil-summen: jeOrtsteil ergibt die Gesamtsummen", () => {
  const b = R.bilanz(daten(), szen({ modus: "auto", schwelle: 15 }));
  for (const e of [b.vorher, b.nachher]) {
    assert.equal(e.jeOrtsteil.length, 2);
    assert.equal(e.jeOrtsteil.reduce((s, o) => s + o.ew, 0), e.ew);
    assert.equal(e.jeOrtsteil.reduce((s, o) => s + o.ab65, 0), e.ab65);
  }
  assert.equal(b.vorher.jeOrtsteil[0].ew, 300);
  assert.equal(b.vorher.jeOrtsteil[1].ew, 50);
});

test("rund", () => {
  assert.equal(R.rund(994), 990);
  assert.equal(R.rund(1349), 1300);
  assert.equal(R.rund(0), 0);
  assert.equal(R.rund(999), 1000);
  assert.equal(R.rund(1000), 1000);
});

test("konstanten und standardszenario", () => {
  assert.deepEqual(R.KATEGORIEN, ["hausarzt", "apotheke", "lebensmittel", "grundschule", "kita"]);
  assert.deepEqual(R.MODI, ["fuss", "rad", "oev", "auto"]);
  assert.deepEqual(R.SCHWELLEN, { fuss: 15, rad: 15, oev: 30, auto: 15 });
  assert.deepEqual(R.SCHWELLEN_AUSWAHL, [10, 15, 20, 30, 45, 60]);
  assert.deepEqual(R.standardSzenario(),
    { modus: "oev", kat: "hausarzt", schwelle: 30, weg: [], neu: [], linie: null });
});

test("link hin und zurück", () => {
  const d = daten();
  const s = { modus: "oev", kat: "hausarzt", schwelle: 45, weg: ["node/1", "way/2"],
    neu: [{ kat: "hausarzt", ot: 1 }, { kat: "kita", ot: 0 }], linie: "linie-7" };
  const l = R.zuLink(s);
  assert.equal(l, "#m=oev&k=hausarzt&s=45&w=node/1,way/2&n=hausarzt:1,kita:0&l=linie-7");
  const r = R.ausLink(l, d);
  assert.deepEqual(r.szenario, s);
  assert.equal(r.verworfen, 0);
  // Linie bleibt auch bei anderem Verkehrsmittel erhalten
  const s2 = Object.assign({}, s, { modus: "fuss", schwelle: 15 });
  assert.deepEqual(R.ausLink(R.zuLink(s2), d).szenario, s2);
  // Standard: leere Teile fehlen
  assert.equal(R.zuLink(R.standardSzenario()), "#m=oev&k=hausarzt&s=30");
  // Sonderzeichen in der Linien-ID
  const s3 = Object.assign(R.standardSzenario(), { linie: "a b&c" });
  const d2 = daten(); d2.ohneLinie["a b&c"] = d2.ohneLinie["linie-7"];
  assert.deepEqual(R.ausLink(R.zuLink(s3), d2).szenario, s3);
});

test("ausLink mit leerem hash: Standard, verworfen 0", () => {
  for (const h of ["", "#"]) {
    const r = R.ausLink(h, daten());
    assert.deepEqual(r.szenario, R.standardSzenario());
    assert.equal(r.verworfen, 0);
  }
});

test("link mit unbekannter id: verworfen gezählt, Rest gilt", () => {
  const r = R.ausLink("#m=fuss&k=kita&s=17&w=node/1,node/999,node/1&n=kita:9,xyz:0,hausarzt:1&l=nix&foo=bar", daten());
  assert.deepEqual(r.szenario,
    { modus: "fuss", kat: "kita", schwelle: 15, weg: ["node/1"], neu: [{ kat: "hausarzt", ot: 1 }], linie: null });
  // s=17, node/999, kita:9, xyz:0, l=nix -> 5 (foo wird nicht gezählt)
  assert.equal(r.verworfen, 5);
  const r2 = R.ausLink("m=quatsch&k=auch", daten());
  assert.deepEqual(r2.szenario, R.standardSzenario());
  assert.equal(r2.verworfen, 2);
  // kaputte Prozent-Kodierung stürzt nicht ab
  const r3 = R.ausLink("#w=%E0%A4%A", daten());
  assert.equal(r3.verworfen, 1);
});

// ---- Grenze der Top-Liste („unklar“) ----
// In den Testdaten hat oev je Zelle höchstens 2 Paare; mit k = 2 ist die Liste von Zelle 0 und 1 voll.

test("volle Liste, alle weg, letzte Zeit in der Schwelle: unklar, nicht verloren", () => {
  const d = Object.assign(daten(), { k: 2 });
  // Zelle 0: [node/1 10, way/2 20], beide weg, 20 <= 30 -> unklar
  const b = R.bilanz(d, szen({ modus: "oev", schwelle: 30, weg: ["node/1", "way/2"] }));
  assert.equal(b.vorher.erreicht[0], 1);
  assert.equal(b.nachher.erreicht[0], 0);
  assert.equal(b.nachher.unklar[0], 1);
  assert.equal(b.nachher.unklarEw, 100);
  assert.equal(b.nachher.unklarAb65, 20);
  assert.equal(b.nachher.jeOrtsteil[0].unklarEw, 100);
  assert.equal(b.vorher.unklarEw, 0);
});

test("volle Liste, alle weg, letzte Zeit über der Schwelle: verloren", () => {
  const d = Object.assign(daten(), { k: 2 });
  // Zelle 0 bei Schwelle 15: letzte Zeit 20 > 15 -> keine weitere in der Zeit möglich
  const b = R.bilanz(d, szen({ modus: "oev", schwelle: 15, weg: ["node/1", "way/2"] }));
  assert.equal(b.vorher.erreicht[0], 1);
  assert.equal(b.nachher.erreicht[0], 0);
  assert.equal(b.nachher.unklar[0], 0);
  assert.equal(b.nachher.unklarEw, 0);
});

test("kurze Liste, alle weg: verloren (es gibt keine weitere)", () => {
  const d = Object.assign(daten(), { k: 5 });
  // Liste hat 2 von 5 Plätzen: alle Einrichtungen in 90 Min. sind bekannt
  const b = R.bilanz(d, szen({ modus: "oev", schwelle: 30, weg: ["node/1", "way/2"] }));
  assert.equal(b.nachher.erreicht[0], 0);
  assert.equal(b.nachher.unklar[0], 0);
  assert.equal(b.nachher.unklarEw, 0);
});

test("unklare Zelle, aber neue Einrichtung in der Ortsmitte erreichbar: erreicht", () => {
  const d = Object.assign(daten(), { k: 2 });
  // Zelle 0 erreicht Ortsmitte 0 mit oev in 5 Min.
  const b = R.bilanz(d, szen({ modus: "oev", schwelle: 30, weg: ["node/1", "way/2"], neu: [{ kat: "hausarzt", ot: 0 }] }));
  assert.equal(b.nachher.erreicht[0], 1);
  assert.equal(b.nachher.unklar[0], 0);
});

test("ohne k in den Daten: k ist die längste Liste des Satzes", () => {
  const b = R.bilanz(daten(), szen({ modus: "oev", schwelle: 30, weg: ["node/1", "way/2"] }));
  assert.equal(b.nachher.k, 2);
  assert.equal(b.nachher.unklar[0], 1);
});
