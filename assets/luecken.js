// Datenlücken in der Börde: Balken für Suchthemen und Öffnungszeiten, Karte je Gemeinde. Speichert nichts.
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const zahl = (n) => Math.round(n).toLocaleString("de-DE");
  const proz = (a, b) => (b ? Math.round((100 * a) / b) + " %" : "–");

  function el(tag, attrs, parent, ns) {
    const n = ns ? document.createElementNS(NS, tag) : document.createElement(tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }

  // Ein Balken je Zeile; segmente: [[wert, farbe, text], ...], max = 100 %-Breite
  function balken(box, zeilen, max, legende) {
    box.textContent = "";
    if (legende) {
      const leg = el("div", { class: "lk-leg" }, box);
      legende.forEach(([t, f]) => { const s = el("span", { style: `--sw:${f}` }, leg); s.textContent = t; });
    }
    zeilen.forEach((z) => {
      const r = el("div", { class: "lk-zeile", tabindex: "0", title: z.tip }, box);
      el("span", { class: "lk-name" }, r).textContent = z.name;
      const spur = el("div", { class: "lk-spur" }, r);
      z.seg.forEach(([w, f]) => { if (w > 0) el("div", { class: "lk-seg", style: `width:${(100 * w) / max}%;background:${f}` }, spur); });
      el("span", { class: "lk-wert" }, r).textContent = z.wert;
    });
  }

  async function start() {
    let d;
    try { d = await fetch("/luecken/data.json").then((r) => r.json()); } catch (e) { return; }

    // Suchthemen
    const themen = document.getElementById("lk-themen");
    if (themen) {
      const summe = d.themen.reduce((a, t) => a + t[2], 0);
      const max = Math.max(...d.themen.map((t) => t[2]));
      balken(themen, d.themen.map(([name, n, i]) => ({
        name, wert: proz(i, summe), seg: [[i, "var(--lk-4)"]],
        tip: `${name}: ${zahl(i)} Einblendungen aus ${zahl(n)} Suchanfragen`,
      })), max);
    }

    // Öffnungszeiten je Thema (Anteile, gestapelt)
    const vgl = document.getElementById("lk-vergleich");
    if (vgl) {
      balken(vgl, d.vergleich.map((v) => ({
        name: v.thema, wert: proz(v.oz_aktuell, v.betriebe) + " aktuell",
        seg: [[v.oz_aktuell / v.betriebe, "var(--lk-aktuell)"], [v.oz_alt / v.betriebe, "var(--lk-alt)"],
          [1 - (v.oz_aktuell + v.oz_alt) / v.betriebe, "var(--lk-ohne)"]],
        tip: `${v.thema}: ${zahl(v.betriebe)} Betriebe, ${proz(v.oz_aktuell, v.betriebe)} mit aktuellen, ${proz(v.oz_alt, v.betriebe)} mit veralteten Öffnungszeiten`,
      })), 1, [["aktuelle Öffnungszeiten", "var(--lk-aktuell)"], ["veraltet (über zwei Jahre)", "var(--lk-alt)"], ["keine", "var(--lk-ohne)"]]);
    }

    // Karte
    const box = document.getElementById("lk-karte");
    if (!box) return;
    let geo;
    try { geo = await fetch("/zeitschichten/gemeinden.geojson").then((r) => r.json()); } catch (e) { return; }
    const nachName = {};
    d.gemeinden.forEach((g) => { nachName[g.name] = g; });
    const ringe = (g) => (g.type === "Polygon" ? [g.coordinates] : g.coordinates);
    let lon0 = Infinity, lon1 = -Infinity, lat0 = Infinity, lat1 = -Infinity;
    geo.features.forEach((f) => ringe(f.geometry).forEach((p) => p.forEach((r) => r.forEach(([x, y]) => {
      lon0 = Math.min(lon0, x); lon1 = Math.max(lon1, x); lat0 = Math.min(lat0, y); lat1 = Math.max(lat1, y);
    }))));
    const k = Math.cos(((lat0 + lat1) / 2) * Math.PI / 180);
    const W = 600, H = Math.round(W * ((lat1 - lat0) / ((lon1 - lon0) * k)));
    const P = (x, y) => [((x - lon0) / (lon1 - lon0)) * W, ((lat1 - y) / (lat1 - lat0)) * H];
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Karte der 34 Gemeinden im Landkreis Börde" }, box, true);
    const tip = el("div", { class: "lk-tip", hidden: "" }, box.parentNode);
    const flaechen = [];
    geo.features.forEach((f) => {
      const g = nachName[f.properties.name];
      const dPfad = ringe(f.geometry).map((poly) => poly.map((ring) => ring.map(([x, y], i) => {
        const [a, b] = P(x, y); return (i ? "L" : "M") + a.toFixed(1) + "," + b.toFixed(1);
      }).join("") + "Z").join("")).join("");
      const p = el("path", { d: dPfad, tabindex: "0" }, svg, true);
      flaechen.push({ p, g, name: f.properties.name });
      p.addEventListener("click", () => { if (g) location.href = `/orte/${g.slug}/`; });
      p.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && g) location.href = `/orte/${g.slug}/`; });
    });

    const EBENEN = {
      suche: {
        wert: (g) => g.suche, grenzen: [1, 10, 30, 90, 150],
        label: ["1–9", "10–29", "30–89", "90–149", "150 und mehr"],
        text: "Einblendungen von Suchanfragen mit Ortsbezug je Gemeinde.",
        tip: (g) => `${zahl(g.suche)} Einblendungen mit Ortsbezug`,
      },
      oz: {
        wert: (g) => (g.betriebe ? (100 * g.oz_aktuell) / g.betriebe : null), grenzen: [0.5, 10, 20, 30, 40],
        label: ["1–9 %", "10–19 %", "20–29 %", "30–39 %", "40 % und mehr"],
        text: "Anteil der Betriebe mit aktuellen Öffnungszeiten in OpenStreetMap je Gemeinde.",
        tip: (g) => `${proz(g.oz_aktuell, g.betriebe)} von ${zahl(g.betriebe)} Betrieben mit aktuellen Öffnungszeiten`,
      },
    };
    const stufe = (v, gr) => { if (v === null || v === undefined || v < gr[0]) return 0; let s = 1; for (let i = 1; i < gr.length; i++) if (v >= gr[i]) s = i + 1; return s; };
    const farbe = (s) => (s ? `var(--lk-${s})` : "var(--lk-leer)");
    let ebene = "suche";

    function zeichnen() {
      const e = EBENEN[ebene];
      flaechen.forEach(({ p, g, name }) => {
        const v = g ? e.wert(g) : null;
        p.style.fill = farbe(stufe(v, e.grenzen));
        p.setAttribute("aria-label", g ? `${name}: ${e.tip(g)}` : name);
      });
      const leg = document.getElementById("lk-legende");
      leg.textContent = "";
      e.label.forEach((t, i) => { const s = el("span", {}, leg); el("i", { style: `background:${farbe(i + 1)}` }, s); s.appendChild(document.createTextNode(t)); });
      { const s = el("span", {}, leg); el("i", { style: `background:${farbe(0)}` }, s); s.appendChild(document.createTextNode("keine")); }
      document.getElementById("lk-karte-text").textContent = e.text + " Klick öffnet den Ortssteckbrief.";
    }
    function zeigeTip(ev, f) {
      if (!f.g) return;
      tip.innerHTML = `<b>${f.name}</b>${EBENEN[ebene].tip(f.g)}`;
      tip.hidden = false;
      const r = box.parentNode.getBoundingClientRect();
      const x = ev.clientX - r.left, y = ev.clientY - r.top;
      tip.style.left = Math.min(x + 14, r.width - tip.offsetWidth - 4) + "px";
      tip.style.top = Math.max(0, y - tip.offsetHeight - 10) + "px";
    }
    flaechen.forEach((f) => {
      f.p.addEventListener("mousemove", (ev) => zeigeTip(ev, f));
      f.p.addEventListener("mouseleave", () => { tip.hidden = true; });
      f.p.addEventListener("focus", () => {
        const b = f.p.getBoundingClientRect();
        zeigeTip({ clientX: b.left + b.width / 2, clientY: b.top + b.height / 2 }, f);
      });
      f.p.addEventListener("blur", () => { tip.hidden = true; });
    });
    document.querySelectorAll(".lk-schalter button").forEach((b) => b.addEventListener("click", () => {
      document.querySelectorAll(".lk-schalter button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      ebene = b.dataset.ebene;
      zeichnen();
    }));
    zeichnen();
  }
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", start) : start();
})();
