// The Explore page: the map of filming locations (shown first), and browse by subject.
// Content comes from data/explore.json (built by scripts/build_explore.py),
// the map from assets/data/canada-map.json (made by scripts/make_map.py).
(() => {
  const data = fetch('/data/explore.json', { cache: 'no-cache' }).then(r => r.json());
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const PLAY = '<path d="M8 5v14l11-7z"/>';

  // ---------- browse by subject ----------

  const results = document.querySelector('.explore__results');
  const hint = results.innerHTML;
  const chips = [...document.querySelectorAll('[data-subject]')];
  let shown = null, swapping = 0;

  const episodeCard = (slug, ep) => `
        <li class="episode-card">
          <a href="/episodes/${esc(slug)}/" data-episode="${esc(slug)}">
            <div class="episode-card__thumb">
              <img src="/assets/img/youtube/${esc(ep.youtube)}.jpg" alt="" loading="lazy" width="1280" height="720">
              <svg class="episode-card__play" viewBox="0 0 24 24" aria-hidden="true">${PLAY}</svg>
            </div>
            <h3 class="episode-card__title">${esc(ep.title)}</h3>
          </a>
        </li>`;

  // "The Rideau Canal · Part 2 of 13", or "Part 1 of 2" for a two-parter
  const partLabel = p => `${p.series ? `${p.series} · ` : ''}Part ${p.n} of ${p.of}`;

  const shortCard = (key, s) => `
        <li class="short-card">
          <a href="${esc(s.page)}" data-short="${esc(key)}">
            <div class="short-card__thumb">
              <img src="${esc(s.cover)}" alt="" loading="lazy" width="540" height="960">
              <svg class="short-card__play" viewBox="0 0 24 24" aria-hidden="true">${PLAY}</svg>
            </div>
            ${s.part ? `<span class="short-card__part">${esc(partLabel(s.part))}</span>` : ''}
            <h3 class="short-card__title">${esc(s.title)}</h3>
          </a>
        </li>`;

  const DATE = new Intl.DateTimeFormat('en-CA', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' });
  const postCard = p => `
        <li class="bts-card">
          <a href="${esc(p.url)}">
            <div class="bts-card__thumb">${p.image
              ? `<img src="${esc(p.image)}" alt="" loading="lazy">`
              : '<img class="bts-card__logo" src="/assets/img/logo.png" alt="" loading="lazy">'}</div>
            <div class="bts-card__body">
              <time class="bts-card__date" datetime="${esc(p.published.slice(0, 10))}">${DATE.format(new Date(p.published))}</time>
              <h3 class="bts-card__title">${esc(p.title)}</h3>
              ${p.preview ? `<p class="bts-card__preview">${esc(p.preview)}</p>` : ''}
              <span class="bts-card__more">Continue reading on Patreon <span aria-hidden="true">&rarr;</span></span>
            </div>
          </a>
        </li>`;

  const section = (heading, count, grid, cards) => `
    <section class="shorts-section">
      <header class="shorts-section__head">
        <h2>${heading}</h2>
        <p class="shorts-section__meta">${count}</p>
      </header>
      <ul class="${grid}">${cards}</ul>
    </section>`;

  async function showSubject(slug) {
    const d = await data;
    const subject = d.subjects.find(s => s.slug === slug) || null;
    if ((subject && subject.slug) === shown) return;
    shown = subject && subject.slug;
    chips.forEach(c => c.setAttribute('aria-current', String(c.dataset.subject === shown)));
    const chip = chips.find(c => c.dataset.subject === shown);   // on phones the chips scroll sideways
    if (chip) chip.parentElement.parentElement.scrollTo({
      left: chip.offsetLeft - 60, behavior: 'smooth' });

    let html = hint;
    if (subject) {
      const n = (k, one, many) => `${k} ${k === 1 ? one : many}`;
      html = '';
      if (subject.episodes.length) {
        html += section('Episodes', n(subject.episodes.length, 'episode', 'episodes'), 'episode-grid',
          subject.episodes.map(s => episodeCard(s, d.episodes[s])).join(''));
      }
      if (subject.shorts.length) {
        html += section('Shorts', n(subject.shorts.length, 'short', 'shorts'), 'short-grid',
          subject.shorts.map(k => shortCard(k, d.shorts[k])).join(''));
      }
      if (subject.posts && subject.posts.length) {
        html += section('Posts', n(subject.posts.length, 'post', 'posts'), 'bts-grid',
          subject.posts.map(id => postCard(d.posts[id])).join(''));
      }
    }

    // fade the old cards out, swap, and fade the new ones in
    const turn = ++swapping;
    results.classList.add('is-fading');
    await new Promise(r => setTimeout(r, 150));
    if (turn !== swapping) return;               // another subject was picked meanwhile
    results.innerHTML = html;
    void results.offsetWidth;                    // let the browser see the faded state first
    results.classList.remove('is-fading');
    const nav = document.querySelector('.explore-nav').getBoundingClientRect();
    if (results.getBoundingClientRect().top < nav.bottom) results.scrollIntoView();
  }

  chips.forEach(chip => chip.addEventListener('click', e => {
    e.preventDefault();
    const slug = chip.dataset.subject;
    if (slug === shown) return;
    history.pushState(null, '', '#' + slug);
    showSubject(slug);
  }));

  // episodes and Shorts in the results play in the pop-up, like on the map
  results.addEventListener('click', e => {
    const a = e.target.closest('a[data-episode], a[data-short]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return;   // let new-tab clicks through
    e.preventDefault();
    openPlace(null, [a.dataset.episode ? { type: 'episode', id: a.dataset.episode } : { type: 'short', id: a.dataset.short }]);
  });

  // ---------- Browse / Map tabs ----------
  // The address says what's showing: /explore/ (Map; old #map links too) or /explore/#birds (Browse).

  const tabs = [...document.querySelectorAll('.explore-tabs__tab')];
  function showTab(name) {
    tabs.forEach(tab => {
      const on = tab.id === `tab-${name}`;
      tab.setAttribute('aria-selected', String(on));
      tab.tabIndex = on ? 0 : -1;
      document.getElementById(tab.getAttribute('aria-controls')).hidden = !on;
    });
    if (name === 'map') startMap();
  }
  function route() {
    const hash = location.hash.slice(1);
    if (!hash || hash === 'map') { showTab('map'); return; }
    showTab('browse');
    showSubject(hash || (chips[0] && chips[0].dataset.subject));   // the first subject until one is picked
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => {
      const name = tab.id.slice(4);
      if (tab.getAttribute('aria-selected') === 'true') return;
      history.pushState(null, '', name === 'map' ? location.pathname : '#' + (shown || (chips[0] && chips[0].dataset.subject)));
      route();
    });
    tab.addEventListener('keydown', e => {                    // arrow keys move between tabs
      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
      const next = tabs[(i + (e.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
      next.focus(); next.click();
    });
  });
  window.addEventListener('popstate', route);

  // ---------- the map ----------

  // Lambert conformal conic, the same numbers as scripts/make_map.py.
  // Map units are 100 m; Leaflet zoom levels roughly match ordinary web maps.
  const R = 6371, rad = Math.PI / 180;
  const phi1 = 49 * rad, phi2 = 77 * rad, phi0 = 63.390675 * rad, lam0 = -91.866667 * rad;
  const tanq = phi => Math.tan(Math.PI / 4 + phi / 2);
  const n = Math.log(Math.cos(phi1) / Math.cos(phi2)) / Math.log(tanq(phi2) / tanq(phi1));
  const F = Math.cos(phi1) * Math.pow(tanq(phi1), n) / n;
  const rho0 = R * F / Math.pow(tanq(phi0), n);
  const project = (lat, lng) => {
    const rho = R * F / Math.pow(tanq(lat * rad), n), t = n * (lng * rad - lam0);
    return L.latLng((rho0 - rho * Math.cos(t)) * 10, rho * Math.sin(t) * 10);
  };
  const crs = L.extend({}, L.CRS.Simple, {
    scale: z => Math.pow(2, z) / 900,
    zoom: s => Math.log(s * 900) / Math.LN2,
  });

  const el = document.getElementById('explore-map');
  const touch = matchMedia('(pointer: coarse)').matches;
  let map = null, pinGroup = null;
  function startMap() {                // drawn the first time the Map tab is opened
  if (map) return;
  map = L.map(el, {
    crs, renderer: L.canvas({ padding: 0.5 }), attributionControl: false,
    zoomSnap: 0.25, zoomDelta: 0.5, maxZoom: 12,
    scrollWheelZoom: false,          // until the map is clicked, so scrolling the page doesn't zoom it
    dragging: !touch,                // on phones one finger scrolls the page; two move the map
  });
  map.on('click', () => map.scrollWheelZoom.enable());
  el.addEventListener('mouseleave', () => map.scrollWheelZoom.disable());
  // outline the map when it's reached with the Tab key, not when it's clicked
  el.addEventListener('keyup', e => { if (e.key === 'Tab') el.classList.add('is-keyboard'); });
  el.addEventListener('mousedown', () => el.classList.remove('is-keyboard'));

  const COLORS = { land: '#a74d4a', neighbours: '#d3c1c0', water: '#ffffff', border: '#e2dfdf' };
  const pairs = a => { const out = []; for (let i = 0; i < a.length; i += 2) out.push([a[i + 1], a[i]]); return out; };
  const shapes = (list, style) => L.polygon(list.map(rings => rings.map(pairs)),
    { interactive: false, stroke: false, fillOpacity: 1, ...style });
  const lines = (list, style) => L.polyline(list.map(pairs),
    { interactive: false, color: COLORS.water, opacity: 1, lineCap: 'round', ...style });

  const layers = {};
  let borders, detailLoading = false;

  function showDetail() {
    const z = map.getZoom();
    if (z >= 4.5 && !detailLoading) {
      detailLoading = true;
      fetch('/assets/data/canada-map-detail.json').then(r => r.json()).then(d => {
        layers.lakes5 = shapes(d.lakes['5'], { fillColor: COLORS.water });
        layers.rivers5 = lines(d.rivers['5'], { weight: 1 });
        layers.lakes7 = shapes(d.lakes['7'], { fillColor: COLORS.water });
        layers.rivers7 = lines(d.rivers['7'], { weight: 0.7 });
        showDetail();
      });
    }
    const want = { lakes5: z >= 5, rivers5: z >= 5, lakes7: z >= 6.5, rivers7: z >= 6.5 };
    for (const k in want) {
      if (!layers[k]) continue;
      if (want[k] && !map.hasLayer(layers[k])) map.addLayer(layers[k]);
      if (!want[k] && map.hasLayer(layers[k])) map.removeLayer(layers[k]);
    }
    if (borders) borders.bringToFront();
  }

  fetch('/assets/data/canada-map.json').then(r => r.json()).then(m => {
    shapes(m.neighbours, { fillColor: COLORS.neighbours }).addTo(map);   // the US and Greenland
    const canada = shapes(m.canada, { fillColor: COLORS.land, stroke: true, color: COLORS.land, weight: 0.5 }).addTo(map);
    shapes(m.lakes['0'], { fillColor: COLORS.water }).addTo(map);
    lines(m.rivers['0'], { weight: 1.4 }).addTo(map);
    borders = lines(m.borders, { color: COLORS.border, weight: 0.8, opacity: 0.6, dashArray: '4 4' }).addTo(map);
    const bounds = canada.getBounds();
    map.fitBounds(bounds, { padding: [10, 10] });
    map.setMinZoom(map.getZoom() - 0.5);
    map.setMaxBounds(bounds.pad(0.25));
    map.on('zoomend', showDetail);
    placePins();
  });
  pinGroup = L.layerGroup().addTo(map);
  }

  // ---------- pins (close ones are grouped until you zoom in) ----------

  const PIN = '<svg viewBox="0 0 30 40" aria-hidden="true"><path d="M15 38.5S27.5 24.5 27.5 14.5a12.5 12.5 0 0 0-25 0C2.5 24.5 15 38.5 15 38.5z" fill="#121212" stroke="#fff" stroke-width="2"/><circle cx="15" cy="14.5" r="4.8" fill="#fff"/></svg>';
  let pins = [], pinsReady;
  const pinsPlaced = new Promise(r => { pinsReady = r; });

  async function placePins() {
    const d = await data;
    pins = d.pins.map(p => ({ ...p, ll: project(p.lat, p.lng) }));
    groupPins();
    map.on('zoomend', groupPins);
    pinsReady();
  }

  // ---------- the list of places under the map ----------

  // a place's name (or pin icon): fly to it, close enough that its pin stands alone, then open it
  async function goToPlace(i) {
    await pinsPlaced;
    const p = pins[i];
    const gap = o => Math.hypot(o.ll.lat - p.ll.lat, o.ll.lng - p.ll.lng);   // in map units (100 m)
    const nearest = Math.min(...pins.filter(o => o !== p).map(gap));
    const zoom = Math.min(map.getMaxZoom(), Math.max(map.getZoom(), 5, Math.log2(50 * 900 / nearest)));
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    let opened = false;
    const open = () => { if (!opened) { opened = true; openPlace(p.name, p.items); } };
    map.once('moveend', () => setTimeout(open, 150));
    setTimeout(open, 1600);                       // in case the map was already there
    map.flyTo(p.ll, zoom, { duration: 0.9 });
  }

  document.querySelector('.explore-places').addEventListener('click', async e => {
    const name = e.target.closest('.place__name');
    if (name) { goToPlace(+name.dataset.pin); return; }
    const a = e.target.closest('a[data-item]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return;   // let new-tab clicks through
    e.preventDefault();
    const d = await data, pin = d.pins[+a.dataset.pin];   // a title: straight to its player
    place = { name: pin.name, items: pin.items };
    play(pin.items[+a.dataset.item]);
  });

  function marker(ll, icon, label, onClick, tooltip) {
    // clicking opens a pop-up, so the mouse never "leaves" the pin: put it back to rest first
    // (label hidden, no longer raised above the others)
    const m = L.marker(ll, { icon, keyboard: true, riseOnHover: true })
      .on('click', e => {
        onClick(e);
        setTimeout(() => { m.fire('mouseout'); m.closeTooltip(); });   // after Leaflet reopens the label on click
      });
    m.on('add', () => { const e = m.getElement(); e.setAttribute('aria-label', label); e.setAttribute('role', 'button'); });
    if (tooltip) m.bindTooltip(tooltip, { direction: 'top', offset: [0, -38] });
    return m;
  }

  const GROUP_PX = 38;   // pins closer than this on screen are grouped (a pin is 30px wide)
  function groupPins() {
    pinGroup.clearLayers();
    const groups = [];
    for (const p of pins) {
      const pt = map.latLngToLayerPoint(p.ll);
      const near = groups.find(g => g.pt.distanceTo(pt) < GROUP_PX);
      if (near) near.pins.push(p); else groups.push({ pt, pins: [p] });
    }
    for (const g of groups) {
      if (g.pins.length === 1) {
        const p = g.pins[0];
        const icon = L.divIcon({ className: 'map-pin', html: PIN, iconSize: [30, 40], iconAnchor: [15, 39] });
        pinGroup.addLayer(marker(p.ll, icon, `${p.name}: ${p.items.length} ${p.items.length === 1 ? 'video' : 'videos'}`,
          () => openPlace(p.name, p.items), esc(p.name)));
      } else {
        const bounds = L.latLngBounds(g.pins.map(p => p.ll));
        const icon = L.divIcon({ className: 'map-cluster', html: `<div>${g.pins.length}</div>`, iconSize: [38, 38] });
        const names = g.pins.map(p => p.name).join(', ');
        pinGroup.addLayer(marker(bounds.getCenter(), icon, `${g.pins.length} places: ${names}`, () => {
          // zoom in until they separate; if they're too close to ever separate, list them all
          const sep = Math.min(...g.pins.flatMap((a, i) => g.pins.slice(i + 1).map(b =>
            Math.hypot(a.ll.lat - b.ll.lat, a.ll.lng - b.ll.lng))));
          const apart = Math.log2((GROUP_PX + 12) * 900 / sep);               // zoom where they separate
          const fit = map.getBoundsZoom(bounds, false, L.point(180, 180));   // the whole group in view
          const zoom = Math.min(fit, apart);
          if (apart > map.getMaxZoom() && map.getZoom() >= map.getMaxZoom() - 0.5) {
            openPlace(g.pins.map(p => p.name).join(' & '), g.pins.flatMap(p => p.items));
          } else {
            map.flyTo(bounds.getCenter(), Math.min(map.getMaxZoom(), Math.max(zoom, map.getZoom() + 1)), { duration: 0.7 });
          }
        }, esc(names)));
      }
    }
  }

  // ---------- the map pop-up ----------

  const dialog = document.querySelector('.map-player');
  const view = dialog.querySelector('.map-player__view');
  let place = null, shortText = null;
  let home = null;   // the page's own address, to put back when the pop-up closes

  // while a short is playing, the address bar shows its own page, to copy and share
  function setAddress(page) {
    if (page) {
      if (home === null) home = location.href;
      history.replaceState(history.state, '', page);
    } else if (home !== null) {
      history.replaceState(history.state, '', home);
      home = null;
    }
  }

  function setView(kind, html) {
    const wide = matchMedia('(min-width: 761px)').matches;
    const before = dialog.open && wide ? dialog.getBoundingClientRect() : null;
    dialog.className = `short-player map-player is-${kind}`;
    view.innerHTML = html;
    view.scrollTop = 0;
    if (!dialog.open) dialog.showModal();
    if (before) {                                   // reshape smoothly from the old size to the new one
      const after = dialog.getBoundingClientRect();
      dialog.animate([{ width: `${before.width}px`, height: `${before.height}px` },
                      { width: `${after.width}px`, height: `${after.height}px` }],
                     { duration: 280, easing: 'cubic-bezier(.2,.7,.3,1)' });
      view.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 280, easing: 'ease-in' });
    }
  }

  async function openPlace(name, items) {
    place = { name, items };
    if (items.length === 1) await play(items[0]); else await showList();
  }

  async function showList() {
    setAddress(null);
    const d = await data;
    const rows = place.items.map((it, i) => {
      const ep = it.type === 'episode' ? d.episodes[it.id] : null;
      const s = ep ? null : d.shorts[it.id];
      // the halves of a two-parter share a title, so say which is which
      const kind = ep ? 'Episode' : s.part && !s.part.series ? `Short · ${esc(partLabel(s.part))}` : 'Short';
      const img = ep ? `/assets/img/youtube/${esc(ep.youtube)}.jpg` : esc(s.cover);
      return `<li><button type="button" data-item="${i}">
          <span class="map-list__thumb is-${it.type}"><img src="${img}" alt="" loading="lazy"></span>
          <span><span class="map-list__kind">${kind}</span>
          <span class="map-list__title">${esc((ep || s).title)}</span></span>
        </button></li>`;
    }).join('');
    setView('list', `<div class="map-list">
        <p class="short-player__group">Filmed here</p>
        <h2 class="short-player__title" id="map-player-title">${esc(place.name)}</h2>
        <ul>${rows}</ul>
      </div>`);
  }

  async function play(item) {
    const d = await data;
    const back = place.items.length > 1
      ? `<button class="map-player__back" type="button">&larr; All videos from ${esc(place.name)}</button>` : '';
    const allow = 'autoplay; encrypted-media; picture-in-picture; web-share';

    if (item.type === 'episode') {
      const ep = d.episodes[item.id];
      setView('episode', `<div class="map-episode">
          <div class="map-episode__video"><iframe src="https://www.youtube-nocookie.com/embed/${esc(ep.youtube)}?autoplay=1&rel=0"
            title="${esc(ep.title)}" allow="${allow}" allowfullscreen></iframe></div>
          <div class="map-episode__info">${back}
            <p class="short-player__group">Episode</p>
            <h2 class="short-player__title" id="map-player-title">${esc(ep.title)}</h2>
            ${ep.about ? `<p>${esc(ep.about)}</p>` : ''}
            <p class="short-player__link"><a href="/episodes/${esc(item.id)}/">Go to the episode page &rarr;</a></p>
          </div>
        </div>`);
      return;
    }

    try {
      shortText = shortText || await (await fetch('/data/shorts-text.json', { cache: 'no-cache' })).json();
    } catch (e) { shortText = {}; }
    const s = shortText[item.id] || { ...d.shorts[item.id], group: 'Short' };
    const step = (key, html) => key && shortText[key]
      ? `<button class="short-player__${html[0]}" type="button" data-short-part="${esc(key)}">${html[1]}</button>` : '';
    const steps = s.prev || s.next ? `<span class="short-player__steps">${
      step(s.prev, ['prev', '<span aria-hidden="true">&larr;</span> Prev in series'])}${
      step(s.next, ['next', 'Next in series <span aria-hidden="true">&rarr;</span>'])}</span>` : '';
    const src = s.platform === 'youtube'
      ? `https://www.youtube-nocookie.com/embed/${esc(s.video)}?autoplay=1&rel=0`
      : `https://www.instagram.com/p/${esc(s.video)}/embed/`;
    setView('short', `<div class="short-player__inner">
        <div class="short-player__video is-${esc(s.platform)}"><iframe src="${src}" title="${esc(s.title)}" allow="${allow}" allowfullscreen></iframe></div>
        <div class="short-player__info">${back}
          <div class="short-player__head"><p class="short-player__group">${esc(s.group)}</p>${steps}</div>
          <h2 class="short-player__title" id="map-player-title">${esc(s.title)}</h2>
          <div class="short-player__caption">${s.caption || ''}</div>
          ${s.notes ? `<div class="short-player__notes"><h3>Notes</h3>${s.notes}</div>` : ''}
          ${s.episode ? `<p class="short-player__episode">From the episode <a href="${esc(s.episode.url)}">${esc(s.episode.title)}</a></p>` : ''}
          ${s.transcript ? `<details class="short-player__transcript"><summary>Transcript</summary><div>${s.transcript}</div></details>` : ''}
          <p class="short-player__link"><a href="${esc(s.url)}">${s.platform === 'youtube' ? 'Watch on YouTube' : 'View on Instagram'} &rarr;</a></p>
        </div>
      </div>`);
    setAddress(s.page);
  }

  view.addEventListener('click', e => {
    const row = e.target.closest('[data-item]');
    const other = e.target.closest('[data-short-part]');
    const link = e.target.closest('a[data-short]');   // a link to another short, in the notes
    if (link) {
      if (e.metaKey || e.ctrlKey || e.shiftKey) return;   // let new-tab clicks through
      e.preventDefault();
      play({ type: 'short', id: link.dataset.short });
      return;
    }
    // following a link out of the pop-up: put the address back first, so Back returns to this page
    if (e.target.closest('a[href]') && !e.metaKey && !e.ctrlKey && !e.shiftKey) setAddress(null);
    if (other) play({ type: 'short', id: other.dataset.shortPart });
    else if (row) play(place.items[+row.dataset.item]);
    else if (e.target.closest('.map-player__back')) showList();
  });
  const close = () => { setAddress(null); dialog.close(); };
  dialog.querySelector('.short-player__close').addEventListener('click', close);
  dialog.addEventListener('click', e => { if (e.target === dialog) close(); });
  window.addEventListener('popstate', () => { home = null; if (dialog.open) dialog.close(); });   // Back button
  dialog.addEventListener('close', () => { if (!dialog.open) { setAddress(null); view.innerHTML = ''; } });   // stops the video
  route();
})();
