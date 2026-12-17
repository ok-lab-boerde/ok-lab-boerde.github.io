/* Bedienung, Karte und Tabellen für „Was wäre, wenn …?“ (Niedere Börde).
   Rechnet nichts selbst: alle Zahlen kommen aus window.SimRechnen (assets/simulator-rechnen.js).
   Daten werden relativ zur Seite geladen; Buslinien erst, wenn eine gewählt wird. */
(function () {
  "use strict";
  var R = window.SimRechnen;
  var $ = function (id) { return document.getElementById(id); };

  var ARTEN = {
    hausarzt: { name: "Hausarztpraxis", mehr: "Hausarztpraxen", akk: "eine Hausarztpraxis" },
    apotheke: { name: "Apotheke", mehr: "Apotheken", akk: "eine Apotheke" },
    lebensmittel: { name: "Lebensmittelgeschäft", mehr: "Lebensmittelgeschäfte", akk: "ein Lebensmittelgeschäft" },
    grundschule: { name: "Grundschule", mehr: "Grundschulen", akk: "eine Grundschule" },
    kita: { name: "Kita", mehr: "Kitas", akk: "eine Kita" },
  };
  var VM = { fuss: "zu Fuß", rad: "mit dem Rad", oev: "mit Bus und Bahn", auto: "mit dem Auto" };
  var OSM = "https://www.openstreetmap.org/";

  var daten = null;       // {zellen, einrichtungen, zeiten, ohneLinie}
  var linien = null;      // Inhalt von linien.json oder null, wenn es sie noch nicht gibt
  var modiDa = [];        // Verkehrsmittel, für die Zeiten vorliegen
  var sz = null;          // aktuelles Szenario
  var ortsteilName = {};  // Name -> Index
  var karte = null, zellLayer = [], markerLayer = null;
  var meta = {};
  var linieFehler = "";   // Meldung, wenn eine Linien-Datei fehlt (bleibt bis zur nächsten Linienwahl)          // aus build.py: abfahrt_text, linien_ohne_wirkung

  // ---------- Hilfen ----------

  function fmt(n) { return n.toLocaleString("de-DE"); }

  // Gerundete Zahl für Tabellen: 0 bleibt 0, sehr kleine Werte „unter 5“.
  function zelle(n) {
    if (n <= 0) return "0";
    var r = R.rund(n);
    return r === 0 ? "unter 5" : fmt(r);
  }

  function menschen(n) {
    if (n <= 0) return "keine Menschen";
    var r = R.rund(n);
    return r === 0 ? "weniger als 5 Menschen" : "rund " + fmt(r) + " Menschen";
  }

  function gross(t) { return t.charAt(0).toUpperCase() + t.slice(1); }

  function el(tag, attrs, text) {
    var x = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "class") x.className = attrs[k];
      else x.setAttribute(k, attrs[k]);
    });
    if (text != null) x.textContent = text;
    return x;
  }

  function ladeJson(pfad) {
    return fetch(pfad).then(function (r) {
      if (!r.ok) throw new Error(pfad + ": " + r.status);
      return r.json();
    });
  }

  function rohParam(hash, name) {
    var teile = String(hash || "").replace(/^#/, "").split("&");
    for (var i = 0; i < teile.length; i++) {
      var g = teile[i].indexOf("=");
      if (g > 0 && teile[i].slice(0, g) === name) {
        try { return decodeURIComponent(teile[i].slice(g + 1)); } catch (e) { return null; }
      }
    }
    return null;
  }

  function ortVon(label) {
    return label.replace(/^\S+\s+/, "").replace(/\s+\d+$/, "");
  }

  function linienName(id) {
    var l = (linien || []).filter(function (x) { return x.route_id === id; })[0];
    return l ? l.kurzname : id;
  }

  function standardModus() {
    if (modiDa.indexOf("fuss") >= 0) return "fuss";
    return modiDa[0];
  }

  // ---------- Daten laden ----------

  function ladeLinie(id) {
    if (daten.ohneLinie[id]) return Promise.resolve(true);
    return ladeJson("ohne-linie/" + encodeURIComponent(id) + ".json").then(function (j) {
      var oev = j && j.modi && j.modi.oev;
      if (!oev) return false;
      daten.ohneLinie[id] = oev;
      return true;
    }).catch(function () { return false; });
  }

  function linieBekannt(id) {
    return !!(linien && linien.some(function (l) { return l.route_id === id; }));
  }

  // Szenario aus der Adresse; fehlende Verkehrsmittel fallen auf das Standard-Verkehrsmittel zurück.
  function ausAdresse() {
    var hash = location.hash;
    var l = rohParam(hash, "l");
    var vorab = l && linieBekannt(l) ? ladeLinie(l) : Promise.resolve();
    return vorab.then(function () {
      var r = R.ausLink(hash, daten);
      var s = r.szenario, verworfen = r.verworfen;
      if (modiDa.indexOf(s.modus) < 0) {
        // Ersatz-Verkehrsmittel mit seiner eigenen Standardschwelle; eine Schwelle aus dem Link
        // gehörte zum alten Verkehrsmittel und gilt nicht weiter.
        if (rohParam(hash, "m") !== null) verworfen++;
        s.modus = standardModus();
        s.schwelle = R.SCHWELLEN[s.modus];
      }
      return { szenario: s, verworfen: verworfen };
    });
  }

  function hinweis(verworfen) {
    var h = $("sim-hinweis");
    if (verworfen > 0) {
      h.textContent = "Ein Teil des Links passt nicht mehr zu den Daten und wurde nicht übernommen. Der Rest des Gedankenspiels gilt.";
      h.hidden = false;
    } else {
      h.textContent = "";
      h.hidden = true;
    }
  }

  // ---------- Bedienung ----------

  function bedienungSetzen() {
    $("sim-kat").value = sz.kat;
    $("sim-schwelle").value = String(sz.schwelle);
    Array.prototype.forEach.call(document.querySelectorAll('input[name="sim-modus"]'), function (r) {
      r.checked = r.value === sz.modus;
    });
    var sel = $("sim-linie");
    sel.value = sz.linie || "";
    sel.disabled = !linien || sz.modus !== "oev";
    var lh = $("sim-linie-hinweis");
    if (linieFehler) lh.textContent = linieFehler;
    else if (!linien) lh.textContent = "Buslinien: Berechnung folgt.";
    else if (sz.modus !== "oev") lh.textContent = "Eine Buslinie wirkt nur bei Bus und Bahn.";
    else lh.textContent = "Je Linie ist ein eigener Fahrplan ohne diese Linie gerechnet" +
      (meta.abfahrt_text ? ", mit Abfahrt " + meta.abfahrt_text + "." : ".");
  }

  // Einrichtungen, die für das gewählte Verkehrsmittel in irgendeiner Zelle zu den 5 schnellsten gehören.
  function relevante() {
    var menge = {};
    var liste = ((daten.zeiten[sz.modus] || {})[sz.kat]) || [];
    liste.forEach(function (l) { for (var j = 0; j < l.length; j += 2) menge[l[j]] = true; });
    return menge;
  }

  function listeBauen() {
    var box = $("sim-liste");
    box.textContent = "";
    var alle = $("sim-alle").checked;
    var such = $("sim-filter").value.trim().toLowerCase();
    var rel = relevante();
    var weg = {};
    sz.weg.forEach(function (id) { weg[id] = true; });
    var art = ARTEN[sz.kat];
    var gesamt = 0, gezeigt = 0;
    var innen = [], aussen = [];
    daten.einrichtungen.forEach(function (e, i) {
      if (e.kat !== sz.kat) return;
      gesamt++;
      var passt = such ? e.label.toLowerCase().indexOf(such) >= 0 : (alle || rel[i] || weg[e.id]);
      if (!passt) return;
      gezeigt++;
      (ortsteilName.hasOwnProperty(ortVon(e.label)) ? innen : aussen).push(i);
    });
    var sortiere = function (a, b) {
      return daten.einrichtungen[a].label.localeCompare(daten.einrichtungen[b].label, "de", { numeric: true });
    };
    innen.sort(sortiere);
    aussen.sort(sortiere);
    var nRel = Object.keys(rel).length;
    $("sim-alle-text").textContent = "Alle " + gesamt + " " + art.mehr + " im Umkreis zeigen";
    $("sim-weg-info").textContent = such
      ? gezeigt + " von " + gesamt + " " + art.mehr + " passen zur Suche."
      : alle
        ? "Alle " + gesamt + " " + art.mehr + " im Umkreis von 25 km."
        : nRel + " von " + gesamt + " " + art.mehr + " im Umkreis gezeigt: die, die von der Gemeinde aus " +
          VM[sz.modus] + " am schnellsten erreichbar sind. Nur diese ändern das Ergebnis.";
    [["In der Niederen Börde", innen], ["In der Umgebung", aussen]].forEach(function (g) {
      if (!g[1].length) return;
      var gruppe = el("div", { class: "sim-gruppe", role: "group", "aria-label": g[0] });
      gruppe.appendChild(el("p", { class: "sim-gruppe-titel" }, g[0]));
      g[1].forEach(function (i) {
        var e = daten.einrichtungen[i];
        var zeile = el("div", { class: "sim-eintrag" });
        var cb = el("input", { type: "checkbox", id: "sim-w-" + i, value: e.id });
        cb.checked = !!weg[e.id];
        zeile.appendChild(cb);
        zeile.appendChild(el("label", { for: "sim-w-" + i }, e.label + " wegnehmen"));
        var a = el("a", { href: OSM + e.id, class: "sim-osm" }, "in OSM ansehen");
        a.appendChild(el("span", { class: "sim-sr" }, ": " + e.label));
        zeile.appendChild(a);
        gruppe.appendChild(zeile);
      });
      box.appendChild(gruppe);
    });
    if (!gezeigt) box.appendChild(el("p", { class: "leer" }, "Keine passende Einrichtung."));
  }

  function auswahlBauen() {
    var ul = $("sim-auswahl");
    ul.textContent = "";
    var index = {};
    daten.einrichtungen.forEach(function (e) { index[e.id] = e; });
    var eintraege = [];
    sz.weg.forEach(function (id, n) {
      eintraege.push([(index[id] ? index[id].label : id) + " fällt weg", "Wieder dazunehmen", function () {
        sz.weg.splice(n, 1);
      }]);
    });
    sz.neu.forEach(function (x, n) {
      eintraege.push(["Neu: " + ARTEN[x.kat].name + " in der Ortsmitte " + daten.zellen.ortsteile[x.ot].name, "Wieder entfernen", function () {
        sz.neu.splice(n, 1);
      }]);
    });
    if (sz.linie) {
      var l = (linien || []).filter(function (x) { return x.route_id === sz.linie; })[0];
      eintraege.push(["Buslinie " + (l ? l.kurzname : sz.linie) + " fällt weg", "Wieder dazunehmen", function () {
        sz.linie = null;
      }]);
    }
    if (!eintraege.length) {
      ul.appendChild(el("li", { class: "leer" }, "Noch nichts weggenommen oder dazugenommen."));
      return;
    }
    eintraege.forEach(function (x) {
      var li = el("li", { class: "sim-auswahl-zeile" });
      li.appendChild(el("span", null, x[0]));
      var b = el("button", { type: "button", class: "sim-klein-knopf" }, x[1]);
      b.appendChild(el("span", { class: "sim-sr" }, ": " + x[0]));
      b.addEventListener("click", function () {
        x[2]();
        aendern(true);
        $("h-auswahl").focus();
      });
      li.appendChild(b);
      ul.appendChild(li);
    });
  }

  // ---------- Ergebnis ----------

  // Zellen, die vorher erreichbar waren und nachher nicht (weg), und umgekehrt (neu).
  function vergleich(b) {
    var z = daten.zellen.zellen;
    var x = { weg: { ew: 0, ab65: 0, ot: {} }, neu: { ew: 0, ab65: 0, ot: {} }, unklar: { ew: 0, ab65: 0, ot: {} } };
    for (var i = 0; i < z.length; i++) {
      var v = b.vorher.erreicht[i], n = b.nachher.erreicht[i];
      if (v === n) continue;
      // Nicht sicher (Grenze der Top-Liste): zählt nicht als „nicht mehr erreichbar“
      var t = v ? (b.nachher.unklar[i] ? x.unklar : x.weg) : x.neu;
      t.ew += typeof z[i][2] === "number" ? z[i][2] : 0;
      t.ab65 += typeof z[i][3] === "number" ? z[i][3] : 0;
      t.ot[z[i][4]] = true;
    }
    return x;
  }

  function ab65Teil(n) {
    var r = R.rund(n);
    return r > 0 ? ", davon mindestens rund " + fmt(r) + " ab 65" : "";
  }

  function ortsteilListe(menge) {
    return Object.keys(menge).map(function (i) { return daten.zellen.ortsteile[i].name; })
      .sort(function (a, b) { return a.localeCompare(b, "de"); }).join(", ");
  }

  function ergebnisZeigen(b) {
    var box = $("sim-ergebnis");
    box.textContent = "";
    var art = ARTEN[sz.kat];
    var wie = "in " + sz.schwelle + " Minuten " + VM[sz.modus];
    box.appendChild(el("p", { class: "sim-titel" }, art.name + " " + wie));
    var dl = el("dl", { class: "sim-zahlen" });
    dl.appendChild(el("dt", null, "vorher"));
    dl.appendChild(el("dd", null, menschen(b.vorher.ew)));
    dl.appendChild(el("dt", null, "nachher"));
    dl.appendChild(el("dd", null, menschen(b.nachher.ew) +
      (b.nachher.unklarEw > 0 ? ", dazu " + menschen(b.nachher.unklarEw) + ", bei denen es nicht sicher ist" : "")));
    box.appendChild(dl);
    box.appendChild(el("p", { class: "klein" }, "Gezählt sind Menschen in der Gemeinde, die " + art.akk + " " + wie + " erreichen können."));

    var x = vergleich(b);
    var leer = !sz.weg.length && !sz.neu.length && !sz.linie;
    // Linie ohne jede Wirkung bei der gerechneten Abfahrt (in build.py aus den Daten bestimmt)
    var linieOhne = sz.linie && sz.modus === "oev" && (meta.linien_ohne_wirkung || []).indexOf(sz.linie) >= 0;
    var linieSatz = linieOhne ? "Ohne Linie " + linienName(sz.linie) + " ändern sich die Wegezeiten bei Abfahrt " +
      (meta.abfahrt_text || "zur gerechneten Zeit") + " nicht. Zu anderen Tageszeiten kann die Linie wichtig sein; das rechnet der Simulator nicht." : "";
    if (leer) {
      box.appendChild(el("p", { class: "sim-satz" }, "Noch ist nichts weggenommen oder dazugekommen. Wählen Sie oben, was wegfallen oder dazukommen soll."));
    } else if (!x.weg.ew && !x.neu.ew && !x.unklar.ew) {
      if (linieOhne && !sz.weg.length && !sz.neu.length) {
        box.appendChild(el("p", { class: "sim-satz" }, linieSatz));
        linieSatz = "";
      } else {
        box.appendChild(el("p", { class: "sim-satz" }, "Keine Änderung: Wer vorher " + art.akk + " " + wie + " erreichen konnte, kann das auch nachher."));
      }
    }
    if (x.weg.ew > 0) {
      box.appendChild(el("p", { class: "sim-satz" }, gross(menschen(x.weg.ew)) + " können " + art.akk + " nicht mehr " + wie + " erreichen" + ab65Teil(x.weg.ab65) + "."));
      box.appendChild(el("p", { class: "klein" }, "Sie wohnen in: " + ortsteilListe(x.weg.ot) + "."));
    }
    if (x.unklar.ew > 0) {
      box.appendChild(el("p", { class: "sim-satz" }, "Für " + menschen(x.unklar.ew) + " lässt sich das nicht sicher sagen: " +
        "Die Rechnung kennt je Ort nur die nächsten " + b.nachher.k + " " + art.mehr + ", und die sind alle weggenommen."));
      box.appendChild(el("p", { class: "klein" }, "Sie wohnen in: " + ortsteilListe(x.unklar.ot) +
        ". Auf der Karte sind diese Zellen grau und gekreuzt."));
    }
    if (x.neu.ew > 0) {
      box.appendChild(el("p", { class: "sim-satz" }, gross(menschen(x.neu.ew)) + " können " + art.akk + " neu " + wie + " erreichen" + ab65Teil(x.neu.ab65) + "."));
      box.appendChild(el("p", { class: "klein" }, "Sie wohnen in: " + ortsteilListe(x.neu.ot) + "."));
    }
    if (linieSatz) box.appendChild(el("p", { class: "klein" }, linieSatz));
    if (sz.modus === "oev" && meta.abfahrt_text) {
      box.appendChild(el("p", { class: "klein" }, "Gerechnet für Bus und Bahn mit Abfahrt " + meta.abfahrt_text + "."));
    }
    if (sz.linie && sz.modus !== "oev") {
      box.appendChild(el("p", { class: "klein" }, "Die gewählte Buslinie wirkt nur bei Bus und Bahn."));
    }
    return x;
  }

  function tabelle(tab, kopf, zeilen) {
    tab.textContent = "";
    var thead = el("thead"), tr = el("tr");
    kopf.forEach(function (k) { tr.appendChild(el("th", { scope: "col" }, k)); });
    thead.appendChild(tr);
    tab.appendChild(thead);
    var tbody = el("tbody");
    zeilen.forEach(function (z) {
      var r = el("tr", z.klasse ? { class: z.klasse } : null);
      r.appendChild(el("th", { scope: "row" }, z.werte[0]));
      z.werte.slice(1).forEach(function (w) { r.appendChild(el("td", null, w)); });
      tbody.appendChild(r);
    });
    tab.appendChild(tbody);
  }

  function artenZeigen() {
    var unklar = false;
    var zeilen = R.KATEGORIEN.map(function (k) {
      var s = { modus: sz.modus, kat: k, schwelle: sz.schwelle, weg: sz.weg, neu: sz.neu, linie: sz.linie };
      var b = R.bilanz(daten, s);
      var gew = k === sz.kat;
      if (b.nachher.unklarEw > 0) unklar = true;
      return { klasse: gew ? "sim-gewaehlt" : "", werte: [ARTEN[k].name + (gew ? " (gewählt)" : ""), zelle(b.vorher.ew), zelle(b.nachher.ew), zelle(b.nachher.unklarEw)] };
    });
    var kopf = ["Art, in " + sz.schwelle + " Min. " + VM[sz.modus], "vorher, rund", "nachher, rund"];
    if (unklar) kopf.push("nicht sicher, rund");
    else zeilen.forEach(function (z) { z.werte.pop(); });
    tabelle($("sim-arten"), kopf, zeilen);
  }

  function ortsteileZeigen(b) {
    var zeilen = daten.zellen.ortsteile.map(function (o, i) {
      var v = b.vorher.jeOrtsteil[i], n = b.nachher.jeOrtsteil[i];
      return { werte: [o.name, zelle(v.ew), zelle(n.ew), zelle(n.ab65), zelle(n.unklarEw)] };
    });
    zeilen.push({ klasse: "sim-summe", werte: ["Gemeinde", zelle(b.vorher.ew), zelle(b.nachher.ew), zelle(b.nachher.ab65), zelle(b.nachher.unklarEw)] });
    var kopf = ["Ortsteil", "vorher, rund", "nachher, rund", "nachher ab 65, mindestens rund"];
    if (b.nachher.unklarEw > 0) kopf.push("nicht sicher, rund");
    else zeilen.forEach(function (z) { z.werte.pop(); });
    tabelle($("sim-ortsteile"), kopf, zeilen);
  }

  // ---------- Karte ----------

  var KLASSEN = ["sim-z-ja", "sim-z-weg", "sim-z-neu", "sim-z-nein", "sim-z-unklar"];

  function karteBauen() {
    var div = $("sim-karte");
    if (typeof L === "undefined") { div.hidden = true; return; }
    karte = L.map(div, { scrollWheelZoom: false, zoomSnap: 0.5 });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a>',
    }).addTo(karte);
    karte.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
    karte.on("click focus", function () { karte.scrollWheelZoom.enable(); });
    var renderer = L.svg();
    var grenzen = [];
    daten.zellen.zellen.forEach(function (z) {
      var dLat = 50 / 111320, dLon = 50 / (111320 * Math.cos(z[1] * Math.PI / 180));
      var b = [[z[1] - dLat, z[0] - dLon], [z[1] + dLat, z[0] + dLon]];
      grenzen.push(b[0], b[1]);
      zellLayer.push(L.rectangle(b, { renderer: renderer, interactive: false, weight: 1, fillOpacity: 1 }).addTo(karte));
    });
    karte.fitBounds(L.latLngBounds(grenzen), { padding: [10, 10] });
    markerLayer = L.layerGroup().addTo(karte);
    legendeBauen();
  }

  function symbol(html, klasse) {
    return L.divIcon({ html: html, className: "sim-symbol " + klasse, iconSize: [20, 20] });
  }

  function karteZeigen(b) {
    if (!karte) return;
    zellLayer.forEach(function (r, i) {
      var v = b.vorher.erreicht[i], n = b.nachher.erreicht[i];
      var k = v && n ? "sim-z-ja" : v ? (b.nachher.unklar[i] ? "sim-z-unklar" : "sim-z-weg") : n ? "sim-z-neu" : "sim-z-nein";
      var p = r.getElement();
      if (!p) return;
      KLASSEN.forEach(function (c) { p.classList.remove(c); });
      p.classList.add(k);
    });
    markerLayer.clearLayers();
    var rel = relevante();
    var weg = {};
    sz.weg.forEach(function (id) { weg[id] = true; });
    daten.einrichtungen.forEach(function (e, i) {
      if (e.kat !== sz.kat || !(rel[i] || weg[e.id])) return;
      var m = weg[e.id]
        ? L.marker([e.lat, e.lon], { icon: symbol("×", "sim-s-weg"), keyboard: false })
        : L.marker([e.lat, e.lon], { icon: symbol("", "sim-s-da"), keyboard: false });
      var a = el("a", { href: OSM + e.id }, e.label + (weg[e.id] ? " (weggenommen)" : ""));
      m.bindPopup(a);
      markerLayer.addLayer(m);
    });
    sz.neu.forEach(function (x) {
      if (x.kat !== sz.kat) return;
      var o = daten.zellen.ortsteile[x.ot];
      markerLayer.addLayer(L.marker([o.lat, o.lon], { icon: symbol("+", "sim-s-neu"), keyboard: false })
        .bindPopup(el("span", null, "Neu: " + ARTEN[x.kat].name + " in der Ortsmitte " + o.name)));
    });
  }

  function legendeBauen() {
    var ul = $("sim-legende");
    var ns = "http://www.w3.org/2000/svg";
    // Muster für Karte und Legende (ein gemeinsames, unsichtbares SVG)
    var defs = '<svg class="sim-muster" width="0" height="0" aria-hidden="true" focusable="false"><defs>' +
      '<pattern id="sim-schraffur" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">' +
      '<rect width="6" height="6" fill="#1a2230"/><line x1="0" y1="0" x2="0" y2="6" stroke="#ffffff" stroke-width="2"/></pattern>' +
      '<pattern id="sim-punkte" width="6" height="6" patternUnits="userSpaceOnUse">' +
      '<rect width="6" height="6" fill="#2f8a2a"/><circle cx="3" cy="3" r="1.4" fill="#ffffff"/></pattern>' +
      '<pattern id="sim-kreuz" width="6" height="6" patternUnits="userSpaceOnUse">' +
      '<rect width="6" height="6" fill="#c9ced6"/><path d="M0 0L6 6M6 0L0 6" stroke="#5a6575" stroke-width="1"/></pattern>' +
      "</defs></svg>";
    ul.insertAdjacentHTML("beforebegin", defs);
    [
      ["sim-z-ja", "erreichbar, vorher wie nachher (blau, voll)"],
      ["sim-z-weg", "nicht mehr erreichbar (dunkel, schraffiert)"],
      ["sim-z-neu", "neu erreichbar (grün, gepunktet)"],
      ["sim-z-nein", "schon vorher nicht erreichbar (nur Rand, gestrichelt)"],
      ["sim-z-unklar", "nicht sicher, siehe Ergebnis (grau, gekreuzt)"],
    ].forEach(function (x) {
      var li = el("li");
      var svg = document.createElementNS(ns, "svg");
      svg.setAttribute("width", "22"); svg.setAttribute("height", "22"); svg.setAttribute("aria-hidden", "true");
      var r = document.createElementNS(ns, "rect");
      r.setAttribute("x", "2"); r.setAttribute("y", "2"); r.setAttribute("width", "18"); r.setAttribute("height", "18");
      r.setAttribute("class", "sim-z " + x[0]);
      svg.appendChild(r);
      li.appendChild(svg);
      li.appendChild(el("span", null, x[1]));
      ul.appendChild(li);
    });
    [["sim-s-da", "", "Einrichtung der gewählten Art"], ["sim-s-weg", "×", "weggenommen"], ["sim-s-neu", "+", "neu dazugenommen"]]
      .forEach(function (x) {
        var li = el("li");
        li.appendChild(el("span", { class: "sim-symbol " + x[0], "aria-hidden": "true" }, x[1]));
        li.appendChild(el("span", null, x[2]));
        ul.appendChild(li);
      });
  }

  // ---------- Ablauf ----------

  function zeigen() {
    bedienungSetzen();
    auswahlBauen();
    var b = R.bilanz(daten, sz);
    ergebnisZeigen(b);
    artenZeigen();
    ortsteileZeigen(b);
    karteZeigen(b);
    history.replaceState(null, "", R.zuLink(sz));
  }

  function aendern(listeNeu) {
    if (listeNeu) listeBauen();
    zeigen();
  }

  function verbinden() {
    $("sim-form").addEventListener("submit", function (ev) { ev.preventDefault(); });
    $("sim-kat").addEventListener("change", function () {
      sz.kat = this.value;
      $("sim-filter").value = "";
      aendern(true);
    });
    Array.prototype.forEach.call(document.querySelectorAll('input[name="sim-modus"]'), function (r) {
      r.addEventListener("change", function () {
        if (!this.checked) return;
        sz.modus = this.value;
        sz.schwelle = R.SCHWELLEN[sz.modus];
        aendern(true);
      });
    });
    $("sim-schwelle").addEventListener("change", function () {
      sz.schwelle = Number(this.value);
      aendern(false);
    });
    $("sim-filter").addEventListener("input", function () { listeBauen(); });
    $("sim-alle").addEventListener("change", function () { listeBauen(); });
    $("sim-liste").addEventListener("change", function (ev) {
      var cb = ev.target;
      if (!cb || cb.type !== "checkbox") return;
      var i = sz.weg.indexOf(cb.value);
      if (cb.checked && i < 0) sz.weg.push(cb.value);
      if (!cb.checked && i >= 0) sz.weg.splice(i, 1);
      aendern(false);
    });
    $("sim-neu").addEventListener("click", function () {
      sz.neu.push({ kat: sz.kat, ot: Number($("sim-ot").value) });
      aendern(false);
    });
    $("sim-linie").addEventListener("change", function () {
      var id = this.value;
      linieFehler = "";
      if (!id) { sz.linie = null; aendern(false); return; }
      var sel = this;
      ladeLinie(id).then(function (ok) {
        if (ok) { sz.linie = id; linieFehler = ""; } else {
          sel.value = "";
          linieFehler = "Die Zeiten für Linie " + linienName(id) + " ließen sich nicht laden.";
        }
        aendern(false);
      });
    });
    $("sim-zurueck").addEventListener("click", function () {
      sz.weg = []; sz.neu = []; sz.linie = null;
      hinweis(0);
      aendern(true);
    });
    $("sim-kopieren").addEventListener("click", function () {
      var url = location.href, ziel = $("sim-kopiert");
      var gut = function () { ziel.textContent = "Link kopiert."; };
      var schlecht = function () { ziel.textContent = "Kopieren ging nicht. Der Link lautet: " + url; };
      // Ersatzweg für Browser ohne Zugriff auf die Zwischenablage
      var alt = function () {
        var t = el("textarea", { readonly: "", class: "sim-sr" });
        t.value = url;
        document.body.appendChild(t);
        t.select();
        var ok = false;
        try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
        t.remove();
        $("sim-kopieren").focus();
        (ok ? gut : schlecht)();
      };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(gut, alt);
      else alt();
    });
    window.addEventListener("hashchange", function () {
      if (location.hash === R.zuLink(sz)) return;
      ausAdresse().then(function (r) { sz = r.szenario; hinweis(r.verworfen); aendern(true); });
    });
  }

  function linienBedienung() {
    var sel = $("sim-linie");
    if (!linien) return;
    linien.forEach(function (l) {
      sel.appendChild(el("option", { value: l.route_id }, "Linie " + l.kurzname));
    });
  }

  // Ohne Daten wirkt keine Bedienung: Formular, Tabellen und Karte ausblenden, kurz sagen, warum.
  function fehler() {
    ["sim-form", "sim-auswahl-bereich", "sim-arten-titel", "sim-arten-bereich", "sim-karte-bereich", "sim-ortsteile-bereich"].forEach(function (id) {
      var x = $(id);
      if (x) x.hidden = true;
    });
    $("sim-ergebnis").textContent = "Die Daten fehlen gerade. Wir sind dran.";
  }

  function start() {
    if (!R) { fehler(); return; }
    try { meta = JSON.parse($("sim-meta").textContent) || {}; } catch (e) { meta = {}; }
    Promise.all([ladeJson("zellen.json"), ladeJson("einrichtungen.json"), ladeJson("zeiten.json")])
      .then(function (j) {
        daten = { zellen: j[0], einrichtungen: j[1].einrichtungen, zeiten: j[2].modi || {}, ohneLinie: {},
          k: j[2].k || meta.k };
        modiDa = R.MODI.filter(function (m) { return daten.zeiten[m]; });
        daten.zellen.ortsteile.forEach(function (o, i) { ortsteilName[o.name] = i; });
        Array.prototype.forEach.call(document.querySelectorAll('input[name="sim-modus"]'), function (r) {
          if (modiDa.indexOf(r.value) < 0) {
            r.disabled = true;
            r.parentNode.classList.add("sim-aus");
            if (r.value === "oev") $("sim-oev-hinweis").hidden = false;
          }
        });
        // Buslinien gibt es nur zusammen mit Zeiten für Bus und Bahn; vorher nicht abfragen (kein 404).
        if (!daten.zeiten.oev) return null;
        return ladeJson("linien.json").then(function (l) { linien = Array.isArray(l) && l.length ? l : null; },
          function () { linien = null; });
      })
      .then(function () {
        linienBedienung();
        return ausAdresse();
      })
      .then(function (r) {
        sz = r.szenario;
        hinweis(r.verworfen);
        karteBauen();
        verbinden();
        aendern(true);
      })
      .catch(function (err) {
        if (window.console) console.error(err);  // Fehler sichtbar lassen, nicht verschlucken
        fehler();
      });
  }

  start();
})();
