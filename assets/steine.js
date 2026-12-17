/* Steinerne Zeugen: Karte, Filter und Liste. Daten aus daten.json neben der Seite (erzeugt von scripts/steine/build.py). */
(() => {
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const TYP = {n: 'node', w: 'way', r: 'relation'};
  const zahl = n => n.toLocaleString('de-DE');
  let D, artName, gefiltert = [], alles;
  // Markerfarbe = Hauptfarbe der Website (Börde blau, Harz waldgrün)
  const farbe = getComputedStyle(document.documentElement).getPropertyValue('--blue').trim() || '#0d4a8f';

  const karte = L.map('st-karte', {preferCanvas: true});
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19,
    attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a>'}).addTo(karte);
  const cluster = L.markerClusterGroup({chunkedLoading: true, maxClusterRadius: 50});
  karte.addLayer(cluster);

  const fehlt = '<span class="st-fehlt">nicht eingetragen</span>';
  const popup = o => {
    const typ = TYP[o.o[0]], id = o.o.slice(1);
    const zeilen = [
      ['Art', esc(artName[o.a])],
      ['Material', o.m ? esc(D.materialien[o.m] || o.m) : fehlt],
      ['Entstanden', o.j ? esc(o.j) + (o.jq === 'w' ? ' (laut Wikidata)' : '') : fehlt],
      ['Ort', esc(D.gebiete[o.k])],
    ];
    if (o.d) zeilen.push(['Denkmal', 'in OSM als Denkmal vermerkt']);
    const links = [
      `<a href="https://www.openstreetmap.org/${typ}/${id}">In OpenStreetMap</a>`,
      `<a href="https://www.openstreetmap.org/edit?${typ}=${id}">Ergänzen</a>`,
      `<a href="https://www.openstreetmap.org/note/new#map=19/${o.y}/${o.x}">Fehler melden</a>`,
    ];
    if (o.b) links.push(`<a href="https://commons.wikimedia.org/wiki/File:${encodeURIComponent(o.b.replace(/ /g, '_'))}">Foto</a>`);
    if (o.w) links.push(`<a href="https://www.wikidata.org/wiki/${encodeURIComponent(o.w)}">Wikidata</a>`);
    return `<div class="st-pop"><h2>${o.n ? esc(o.n) : '<span class="st-fehlt">ohne Namen</span>'}</h2>
      <dl>${zeilen.map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join('')}</dl>
      ${o.i ? `<div class="st-inschrift" aria-label="Inschrift">${esc(o.i)}</div>` : ''}
      <p class="st-links">${links.join('')}</p></div>`;
  };

  const zeichnen = () => {
    const gebiet = $('st-gebiet').value, q = $('st-suche').value.trim().toLowerCase(), mat = $('st-material').value;
    const arten = new Set([...document.querySelectorAll('#st-arten input:checked')].map(el => el.value));
    // Erst alle Filter außer der Art: Daraus kommen die Zahlen neben den Arten.
    const passend = D.objekte.filter(o =>
      (gebiet === '' || o.k === +gebiet) &&
      (mat === '' || (mat === '-' ? !o.m : o.m === mat)) &&
      (!$('st-foto').checked || o.b) && (!$('st-jahr').checked || o.j) && (!$('st-denkmal').checked || o.d) &&
      (!q || (o.n || '').toLowerCase().includes(q) || (o.i || '').toLowerCase().includes(q)));
    const zaehl = {};
    passend.forEach(o => zaehl[o.a] = (zaehl[o.a] || 0) + 1);
    document.querySelectorAll('#st-arten .st-zahl').forEach(s => s.textContent = zahl(zaehl[s.dataset.a] || 0));
    gefiltert = passend.filter(o => arten.has(o.a));

    cluster.clearLayers();
    cluster.addLayers(gefiltert.map(o => {
      o._m = o._m || L.circleMarker([o.y, o.x], {radius: 6, color: '#fff', weight: 1.5, fillColor: farbe, fillOpacity: .9})
        .bindPopup(() => popup(o), {minWidth: 240, maxWidth: 320});
      return o._m;
    }));
    $('st-anzahl').textContent = gefiltert.length === 1 ? '1 Stein' : `${zahl(gefiltert.length)} Steine`;
    const max = 200;
    $('st-listinfo').textContent = gefiltert.length > max
      ? `Die ersten ${max} von ${zahl(gefiltert.length)} Treffern. Filter eingrenzen, um mehr zu sehen.` : '';
    $('st-liste').innerHTML = gefiltert.slice(0, max).map((o, i) =>
      `<li><button type="button" data-i="${i}">${o.n ? esc(o.n) : 'ohne Namen'}</button>
       <span class="st-klein">${esc(artName[o.a])}, ${esc(D.gebiete[o.k])}${o.m ? ', ' + esc(D.materialien[o.m] || o.m) : ''}${o.j ? ', ' + esc(o.j) : ''}</span></li>`).join('');
    if (gefiltert.length && gebiet !== '') karte.fitBounds(L.latLngBounds(gefiltert.map(o => [o.y, o.x])), {maxZoom: 14, padding: [20, 20]});
  };

  $('st-liste').addEventListener('click', ev => {
    const b = ev.target.closest('button[data-i]');
    if (!b) return;
    const o = gefiltert[+b.dataset.i];
    $('st-karte').scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'center'});
    cluster.zoomToShowLayer(o._m, () => o._m.openPopup());
  });
  $('st-zurueck').addEventListener('click', () => {
    $('st-filter').reset();
    document.querySelectorAll('#st-arten input').forEach(el => el.checked = true);
    karte.fitBounds(alles);
    zeichnen();
  });
  let warte;
  $('st-filter').addEventListener('input', () => { clearTimeout(warte); warte = setTimeout(zeichnen, 250); });
  $('st-filter').addEventListener('submit', ev => ev.preventDefault());

  fetch('daten.json').then(r => r.json()).then(d => {
    D = d;
    artName = Object.fromEntries(D.arten);
    const vorhanden = new Set(D.objekte.map(o => o.a));
    $('st-arten').insertAdjacentHTML('beforeend', D.arten.filter(([k]) => vorhanden.has(k)).map(([k, n]) =>
      `<label><input type="checkbox" value="${k}" checked> ${esc(n)} <span class="st-zahl" data-a="${k}"></span></label>`).join(''));
    D.gebiete.map((n, i) => [n, i]).sort((a, b) => a[0].localeCompare(b[0], 'de'))
      .forEach(([n, i]) => $('st-gebiet').insertAdjacentHTML('beforeend', `<option value="${i}">${esc(n)}</option>`));
    Object.entries(D.materialien).sort((a, b) => a[1].localeCompare(b[1], 'de'))
      .forEach(([k, n]) => $('st-material').insertAdjacentHTML('beforeend', `<option value="${esc(k)}">${esc(n)}</option>`));
    alles = L.latLngBounds(D.objekte.map(o => [o.y, o.x])).pad(0.03);
    karte.fitBounds(alles);
    zeichnen();
  }).catch(() => { $('st-anzahl').textContent = 'Die Daten konnten nicht geladen werden.'; });
})();
