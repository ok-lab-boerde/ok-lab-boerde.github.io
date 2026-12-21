/* Burgen und Schlösser: Karte und Filter. Daten aus daten.json neben der Seite (erzeugt von scripts/burgen/build.py).
   Die Liste steht fest im HTML. Dieses Skript blendet dort nur die Knöpfe „auf der Karte“ ein. */
(() => {
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const TYP = {n: 'node', w: 'way', r: 'relation'};
  let D, artName, zeichen, alles;

  const karte = L.map('bu-karte');
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19,
    attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a>'}).addTo(karte);
  const ebene = L.layerGroup().addTo(karte);

  const fehlt = '<span class="st-fehlt">nicht eingetragen</span>';
  const popup = o => {
    const zeilen = [
      ['Art', esc(artName[o.a]) + (o.r ? ', Ruine' : '')],
      ['Entstanden', o.j ? esc(o.j) + (o.jq === 'w' ? ' (laut Wikidata)' : '') : fehlt],
      ['Gemeinde', esc(D.gebiete[o.k])],
    ];
    if (o.d) zeilen.push(['Denkmal', 'als Kulturdenkmal vermerkt']);
    const links = [];
    if (o.p) links.push(`<a href="https://de.wikipedia.org/wiki/${encodeURIComponent(o.p.replace(/ /g, '_'))}">Wikipedia</a>`);
    if (o.o) {
      const typ = TYP[o.o[0]], id = o.o.slice(1);
      links.push(`<a href="https://www.openstreetmap.org/${typ}/${id}">In OpenStreetMap</a>`,
        `<a href="https://www.openstreetmap.org/edit?${typ}=${id}">Ergänzen</a>`);
    } else {
      links.push(`<a href="https://www.openstreetmap.org/edit#map=18/${o.y}/${o.x}">In OSM eintragen</a>`);
    }
    links.push(`<a href="https://www.openstreetmap.org/note/new#map=18/${o.y}/${o.x}">Fehler melden</a>`);
    if (o.b) links.push(`<a href="https://commons.wikimedia.org/wiki/File:${encodeURIComponent(o.b.replace(/ /g, '_'))}">Foto</a>`);
    if (o.w) links.push(`<a href="https://www.wikidata.org/wiki/${encodeURIComponent(o.w)}">Wikidata</a>`);
    return `<div class="st-pop"><h2>${esc(o.n)}</h2>
      <dl>${zeilen.map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join('')}</dl>
      ${o.o ? '' : '<p class="st-klein">Steht nur in Wikidata, fehlt in OpenStreetMap.</p>'}
      <p class="st-links">${links.join('')}</p></div>`;
  };

  const marker = o => {
    o._m = o._m || L.marker([o.y, o.x], {
      title: o.n, alt: o.n,
      icon: L.divIcon({className: 'bu-marker' + (o.r ? ' bu-ruine' : ''), html: esc(zeichen[o.a]),
        iconSize: [24, 24], iconAnchor: [12, 12], popupAnchor: [0, -10]}),
    }).bindPopup(() => popup(o), {minWidth: 240, maxWidth: 320});
    return o._m;
  };

  const zeichnen = () => {
    const arten = new Set([...document.querySelectorAll('#bu-arten input:checked')].map(el => el.value));
    const ruine = $('bu-ruine').checked, foto = $('bu-foto').checked;
    const sichtbar = D.objekte.filter(o => arten.has(o.a) && (!ruine || o.r) && (!foto || o.b));
    ebene.clearLayers();
    sichtbar.forEach(o => ebene.addLayer(marker(o)));
    $('bu-anzahl').textContent = sichtbar.length === 1 ? '1 Ort auf der Karte' : `${sichtbar.length} Orte auf der Karte`;
  };

  document.addEventListener('click', ev => {
    const b = ev.target.closest('button.bu-zeige');
    if (!b) return;
    const o = D.objekte[+b.dataset.i];
    if (!ebene.hasLayer(marker(o))) ebene.addLayer(o._m);
    $('bu-karte').scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'center'});
    karte.setView([o.y, o.x], 15);
    o._m.openPopup();
  });
  $('bu-filter').addEventListener('input', zeichnen);
  $('bu-filter').addEventListener('submit', ev => ev.preventDefault());

  fetch('daten.json').then(r => r.json()).then(d => {
    D = d;
    artName = Object.fromEntries(D.arten.map(([k, n]) => [k, n]));
    zeichen = Object.fromEntries(D.arten.map(([k, , b]) => [k, b]));
    const zahl = {};
    D.objekte.forEach(o => zahl[o.a] = (zahl[o.a] || 0) + 1);
    $('bu-arten').insertAdjacentHTML('beforeend', D.arten.filter(([k]) => zahl[k]).map(([k, n, b]) =>
      `<label><input type="checkbox" value="${k}" checked> <span class="bu-zeichen" aria-hidden="true">${esc(b)}</span> ${esc(n)} <span class="st-zahl">${zahl[k]}</span></label>`).join(''));
    document.querySelectorAll('button.bu-zeige').forEach(b => b.hidden = false);
    alles = L.latLngBounds(D.objekte.map(o => [o.y, o.x])).pad(0.05);
    karte.fitBounds(alles);
    zeichnen();
  }).catch(() => { $('bu-anzahl').textContent = 'Die Kartendaten konnten nicht geladen werden. Die Liste unten bleibt lesbar.'; });
})();
