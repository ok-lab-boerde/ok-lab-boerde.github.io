/* Rechenkern für „Was wäre, wenn …“ (Niedere Börde).
   Reines Rechnen, kein DOM. Im Browser: window.SimRechnen, in Node: module.exports.
   Rechnet jedes Szenario aus den vorgerechneten Wegezeiten (siehe scripts/simulator/). */
(function (wurzel, fabrik) {
  var api = fabrik();
  if (typeof module === "object" && module.exports) module.exports = api;
  else wurzel.SimRechnen = api;
})(typeof window !== "undefined" ? window : this, function () {
  "use strict";

  var KATEGORIEN = ["hausarzt", "apotheke", "lebensmittel", "grundschule", "kita"];
  var MODI = ["fuss", "rad", "oev", "auto"];
  var SCHWELLEN = { fuss: 15, rad: 15, oev: 30, auto: 15 };
  var SCHWELLEN_AUSWAHL = [10, 15, 20, 30, 45, 60];

  function standardSzenario() {
    return { modus: "oev", kat: "hausarzt", schwelle: SCHWELLEN.oev, weg: [], neu: [], linie: null };
  }

  // Unter 1.000 auf 10, sonst auf 100.
  function rund(n) {
    var schritt = n < 1000 ? 10 : 100;
    return Math.round(n / schritt) * schritt;
  }

  function endlich(x) {
    return typeof x === "number" && isFinite(x);
  }

  // Rechnet ein Szenario gegen einen Zeiten-Satz (zeiten = {fuss:{…}, rad:…, oev:…, auto:…}).
  // oevErsatz: optional andere Zeiten nur für „oev“ (Netz ohne gewählte Linie).
  function rechne(daten, zeiten, sz, oevErsatz) {
    var zellen = daten.zellen.zellen;
    var anzOt = daten.zellen.ortsteile.length;
    var modusZeiten = sz.modus === "oev" && oevErsatz ? oevErsatz : (zeiten || {})[sz.modus] || {};
    var katZeiten = modusZeiten[sz.kat] || [];
    var ortsmitte = modusZeiten.ortsmitte || [];
    var einr = daten.einrichtungen;
    var weg = {};
    (sz.weg || []).forEach(function (id) { weg[id] = true; });
    // Neue Einrichtungen: je Ortsteil, nur Kategorie des Szenarios zählt.
    var neueOt = [];
    (sz.neu || []).forEach(function (n) {
      if (n && n.kat === sz.kat && n.ot >= 0 && n.ot < anzOt) neueOt.push(n.ot);
    });

    // k = Länge der gespeicherten Top-Liste (Einrichtungen je Zelle). Aus den Daten (daten.k),
    // sonst die längste Liste dieses Satzes.
    var k = endlich(daten.k) ? daten.k : 0;
    if (!k) katZeiten.forEach(function (l) { if (l && l.length / 2 > k) k = Math.floor(l.length / 2); });

    var erg = {
      ew: 0, ab65: 0, ab65Unvollstaendig: false,
      jeOrtsteil: [], erreicht: new Uint8Array(zellen.length),
      // „unklar“: alle k gespeicherten weggenommen, die Liste war voll und auch die k-te lag in der Schwelle.
      // Ob eine weitere Einrichtung erreichbar ist, wissen die Daten nicht. Zählt weder als erreicht noch als verloren.
      unklar: new Uint8Array(zellen.length), unklarEw: 0, unklarAb65: 0, k: k,
    };
    for (var o = 0; o < anzOt; o++) erg.jeOrtsteil.push({ ew: 0, ab65: 0, unklarEw: 0 });

    for (var i = 0; i < zellen.length; i++) {
      var z = zellen[i];
      var ok = false;
      // Erste nicht entfernte Einrichtung der Top-k-Liste (aufsteigend nach Minuten).
      // Sind alle k weggenommen: Lag die k-te schon über der Schwelle oder war die Liste kürzer als k,
      // gibt es sicher keine weitere in der Zeit (nicht erreicht). Sonst ist die Zelle „unklar“.
      var liste = katZeiten[i] || [];
      var alleWeg = liste.length > 0;
      for (var j = 0; j + 1 < liste.length; j += 2) {
        var e = einr[liste[j]];
        if (e && weg[e.id]) continue;
        alleWeg = false;
        if (endlich(liste[j + 1]) && liste[j + 1] <= sz.schwelle) ok = true;
        break;
      }
      var letzte = liste[liste.length - 1];
      var unklar = !ok && alleWeg && k > 0 && liste.length >= 2 * k && endlich(letzte) && letzte <= sz.schwelle;
      if (!ok && neueOt.length) {
        var om = ortsmitte[i] || [];
        for (var n = 0; n < neueOt.length; n++) {
          var t = om[neueOt[n]];
          if (endlich(t) && t <= sz.schwelle) { ok = true; break; }
        }
      }
      var ew = endlich(z[2]) ? z[2] : 0;
      var ab = endlich(z[3]) ? z[3] : 0;
      if (!ok && unklar) {
        erg.unklar[i] = 1;
        erg.unklarEw += ew;
        erg.unklarAb65 += ab;
        if (erg.jeOrtsteil[z[4]]) erg.jeOrtsteil[z[4]].unklarEw += ew;
        continue;
      }
      if (!ok) continue;
      erg.erreicht[i] = 1;
      if (!endlich(z[3])) erg.ab65Unvollstaendig = true;
      erg.ew += ew;
      erg.ab65 += ab;
      var ot = erg.jeOrtsteil[z[4]];
      if (ot) { ot.ew += ew; ot.ab65 += ab; }
    }
    return erg;
  }

  function bilanz(daten, szenario) {
    var leer = { modus: szenario.modus, kat: szenario.kat, schwelle: szenario.schwelle, weg: [], neu: [], linie: null };
    var vorher = rechne(daten, daten.zeiten, leer, null);
    // Die Linie wirkt nur bei Bus und Bahn und nur auf „nachher“; unbekannte Linie = keine Linie.
    var ersatz = null;
    if (szenario.linie && szenario.modus === "oev" && daten.ohneLinie && daten.ohneLinie[szenario.linie]) {
      ersatz = daten.ohneLinie[szenario.linie];
    }
    var nachher = rechne(daten, daten.zeiten, szenario, ersatz);
    return { vorher: vorher, nachher: nachher };
  }

  // ---- Links: #m=oev&k=hausarzt&s=30&w=node/1,way/2&n=hausarzt:3&l=<route_id> ----

  function kodiere(wert) {
    return encodeURIComponent(wert).replace(/%2F/gi, "/").replace(/%3A/gi, ":");
  }

  function zuLink(s) {
    var teile = ["m=" + kodiere(s.modus), "k=" + kodiere(s.kat), "s=" + kodiere(String(s.schwelle))];
    if (s.weg && s.weg.length) teile.push("w=" + s.weg.map(kodiere).join(","));
    if (s.neu && s.neu.length) teile.push("n=" + s.neu.map(function (n) { return kodiere(n.kat) + ":" + n.ot; }).join(","));
    if (s.linie) teile.push("l=" + kodiere(s.linie));
    return "#" + teile.join("&");
  }

  function dekodiere(text) {
    try { return decodeURIComponent(text); } catch (e) { return null; }
  }

  function ausLink(hash, daten) {
    var sz = standardSzenario();
    var verworfen = 0;
    var text = String(hash || "").replace(/^#/, "");
    var teile = {};
    text.split("&").forEach(function (p) {
      if (!p) return;
      var g = p.indexOf("=");
      if (g < 0) return;
      teile[p.slice(0, g)] = p.slice(g + 1);
    });
    var has = Object.prototype.hasOwnProperty;

    if (has.call(teile, "m")) {
      var m = dekodiere(teile.m);
      if (MODI.indexOf(m) >= 0) sz.modus = m; else verworfen++;
    }
    sz.schwelle = SCHWELLEN[sz.modus];
    if (has.call(teile, "k")) {
      var k = dekodiere(teile.k);
      if (KATEGORIEN.indexOf(k) >= 0) sz.kat = k; else verworfen++;
    }
    if (has.call(teile, "s")) {
      var sRoh = dekodiere(teile.s);
      var sNum = sRoh !== null && /^\d+$/.test(sRoh) ? Number(sRoh) : NaN;
      if (SCHWELLEN_AUSWAHL.indexOf(sNum) >= 0) sz.schwelle = sNum; else verworfen++;
    }
    if (has.call(teile, "w") && teile.w !== "") {
      var bekannt = {};
      (daten.einrichtungen || []).forEach(function (e) { bekannt[e.id] = true; });
      var gesehen = {};
      teile.w.split(",").forEach(function (roh) {
        var id = dekodiere(roh);
        if (id === null || !has.call(bekannt, id)) { verworfen++; return; }
        if (gesehen[id]) return;
        gesehen[id] = true;
        sz.weg.push(id);
      });
    }
    if (has.call(teile, "n") && teile.n !== "") {
      var anzOt = daten.zellen.ortsteile.length;
      teile.n.split(",").forEach(function (roh) {
        var t = dekodiere(roh);
        var m2 = t === null ? null : /^([^:]+):(\d+)$/.exec(t);
        var ot = m2 ? Number(m2[2]) : -1;
        if (!m2 || KATEGORIEN.indexOf(m2[1]) < 0 || ot >= anzOt) { verworfen++; return; }
        sz.neu.push({ kat: m2[1], ot: ot });
      });
    }
    if (has.call(teile, "l")) {
      var l = dekodiere(teile.l);
      if (l && daten.ohneLinie && has.call(daten.ohneLinie, l)) sz.linie = l; else verworfen++;
    }
    return { szenario: sz, verworfen: verworfen };
  }

  return {
    KATEGORIEN: KATEGORIEN, MODI: MODI, SCHWELLEN: SCHWELLEN, SCHWELLEN_AUSWAHL: SCHWELLEN_AUSWAHL,
    standardSzenario: standardSzenario, bilanz: bilanz, rund: rund, zuLink: zuLink, ausLink: ausLink,
  };
});
