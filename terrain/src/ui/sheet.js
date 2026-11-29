// Bottom sheet: peek (the last answer), half and full (Bulletin / Routes / Layers). Detail on demand, one tap deep.
import { icon as icons } from './icons.js';
import { fill, html, rawAll } from './dom.js';
import { formatZurich, hoursText, thin } from '../summit.js';
import { ASPECTS, ASPECT_WORDS } from '../geo.js';

const icon = rawAll(icons);
const $ = (id) => document.getElementById(id);
const TABS = { bulletin: ['Bulletin', icon.snow], routes: ['Routes', icon.route], layers: ['Layers', icon.layers] };
const HINT = 'Hold the button and ask. Try: “What is the avalanche danger here?”';

export function makeSheet({ summit, layers, on }) {
  const el = $('sheet');
  const head = $('sheet-head');
  const pane = $('pane');
  let state = 'peek';
  let tab = 'bulletin';
  let route = null; // what ui.onRoute last sent
  let here = null; // { place, ...pointInfo } for the bulletin's "where you are" card
  let geom = { full: 400, half: 300, peek: 90 };

  for (const b of document.querySelectorAll('#tabs button')) {
    const [name, svg] = TABS[b.dataset.tab];
    fill(b, html`${svg}${name}`);
    b.onclick = () => open(b.dataset.tab, state === 'peek' ? 'half' : state);
  }
  $('answer').textContent = HINT;

  // ---- geometry: a floating card that grows upward from just above the buttons ----
  function measure() {
    const dockTop = $('dock').getBoundingClientRect().top;
    const topBottom = $('top').getBoundingClientRect().bottom;
    geom.full = Math.round(dockTop - topBottom - 20);
    // The head is taller in the peek state (transcript + chips), so measure it as if peeking.
    const was = document.body.dataset.sheet;
    document.body.dataset.sheet = 'peek';
    geom.peek = head.offsetHeight;
    document.body.dataset.sheet = was;
    geom.half = Math.min(geom.full, Math.max(geom.peek + 56 + 120, Math.round(window.innerHeight * 0.45)));
    return { dockTop, topBottom };
  }

  function place(drag = null) {
    const { dockTop, topBottom } = measure();
    const visible = drag ?? geom[state];
    el.style.height = `${visible}px`;
    document.documentElement.style.setProperty('--peek', `${geom.peek}px`);
    if (drag == null) {
      document.body.dataset.sheet = state;
      on.cover(topBottom, window.innerHeight - dockTop + visible);
    }
  }

  function set(next) {
    state = next;
    $('dock-layers').setAttribute('aria-pressed', String(state !== 'peek' && tab === 'layers'));
    place();
  }

  function open(t, s = 'half') {
    tab = t;
    for (const b of document.querySelectorAll('#tabs button')) b.setAttribute('aria-selected', String(b.dataset.tab === tab));
    render();
    set(s);
  }

  // ---- drag the head between the three states; a tap steps peek <-> half ----
  let drag = null;
  head.addEventListener('pointerdown', (e) => {
    drag = { y: e.clientY, start: geom[state], moved: false, t: performance.now(), last: e.clientY, v: 0 };
    head.setPointerCapture(e.pointerId);
  });
  head.addEventListener('pointermove', (e) => {
    if (!drag) return;
    const dy = e.clientY - drag.y;
    if (Math.abs(dy) > 6) drag.moved = true;
    if (!drag.moved) return;
    const now = performance.now();
    drag.v = (e.clientY - drag.last) / Math.max(1, now - drag.t);
    drag.last = e.clientY;
    drag.t = now;
    el.classList.add('drag');
    drag.h = Math.max(geom.peek, Math.min(geom.full, drag.start - dy));
    place(drag.h);
  });
  const end = () => {
    if (!drag) return;
    el.classList.remove('drag');
    if (!drag.moved) set(state === 'peek' ? 'half' : 'peek');
    else {
      const h = drag.h - drag.v * 180; // a flick carries on
      const order = ['peek', 'half', 'full'];
      set(order.reduce((a, k) => (Math.abs(geom[k] - h) < Math.abs(geom[a] - h) ? k : a), 'peek'));
    }
    drag = null;
  };
  head.addEventListener('pointerup', end);
  head.addEventListener('pointercancel', end);

  // ---- panes ----
  const onAct = (e) => {
    const t = e.target.closest('[data-act]');
    if (!t) return;
    const [act, arg] = t.dataset.act.split(':');
    if (act === 'line') {
      // A numbered button on the map: its card comes up from the bottom; the same button again puts it away.
      const o = route?.options?.[Number(arg)];
      if (!o) return;
      if (o.selected && cardOpen) cardOpen = false;
      else { cardOpen = true; if (!o.selected) return route.onSelect(Number(arg)); }
      return renderLines();
    }
    if (act === 'closeline') { cardOpen = false; return renderLines(); }
    if (t.closest('#linecard')) {
      cardOpen = false;
      if (act === 'edit') { nav.editing = true; renderLines(); return open('routes', 'half'); }
      renderLines();
    }
    if (act === 'layer') on.apply({ name: 'set_layer', arguments: { layer: arg, visible: !layers.isOn(arg) } });
    else if (act === 'base') on.apply({ name: 'set_layer', arguments: { layer: arg, visible: true } });
    else if (act === 'contours') { layers.target.contours = layers.target.contours ? 0 : 1; on.invalidate(); render(); }
    else if (act === 'select') route?.onSelect?.(Number(arg));
    else if (act === 'show') on.apply({ name: 'show_route', arguments: { route: arg } });
    else if (act === 'clear') on.apply({ name: 'clear_route', arguments: {} });
    else if (act === 'max') { nav.max = Number(arg); render(); }
    else if (act === 'trace' && nav.to) {
      nav.editing = false;
      on.apply({ name: 'trace_route', arguments: { to: nav.to, ...(nav.via && { via: nav.via }), ...(nav.avoid && { avoid: nav.avoid }), ...(nav.max && { max_slope_deg: nav.max }) } });
    }
    else if (act === 'go') on.apply({ name: 'ui_action', arguments: { action: 'start_route' } });
    else if (act === 'edit') { nav.editing = true; render(); }
    else if (act === 'back') { nav.editing = false; render(); }
  };
  pane.addEventListener('click', onAct);

  // ---- the traced lines as numbered buttons on the map, and the chosen line's card ----
  // The buttons stand on the left edge so the map stays in view; a tap brings that line's card up from the bottom.
  const lines = document.createElement('div');
  lines.id = 'lines';
  const card = document.createElement('div');
  card.id = 'linecard';
  card.setAttribute('role', 'dialog');
  document.body.append(lines, card);
  lines.addEventListener('click', onAct);
  card.addEventListener('click', onAct);
  let cardOpen = false;
  function renderLines() {
    const r = route?.kind === 'traced' ? route : null;
    if (!r) cardOpen = false;
    lines.hidden = !r;
    fill(lines, html`${r ? r.options.map((o, i) => html`<button data-act="line:${i}" class="${o.selected ? 'sel' : ''}" aria-pressed="${!!(o.selected && cardOpen)}" aria-label="Line ${i + 1}: ${o.label}" style="--c:${o.color}">${i + 1}</button>`) : ''}`);
    const i = r ? r.options.findIndex((o) => o.selected) : -1;
    const show = cardOpen && i >= 0;
    card.classList.toggle('on', show);
    card.setAttribute('aria-hidden', String(!show));
    // The card is filled whenever there is a chosen line, shown or not: its height is always the same (the warning
    // line keeps its row when it has nothing to say), so the buttons above it have one place and stay there.
    if (i >= 0) {
      const o = r.options[i];
      card.setAttribute('aria-label', `Line ${i + 1}`);
      fill(card, html`
        <div class="lc-head"><span class="no" style="background:${o.color}">${i + 1}</span><span class="ttl">${o.label}<small>${o.why}</small></span><button class="x" data-act="closeline" aria-label="Close">${icon.close}</button></div>
        <div class="stats">
          <div><span class="num">${(o.length_m / 1000).toFixed(1)} km</span><span class="cap">Distance</span></div>
          <div><span class="num">${thin(o.ascent_m)} m</span><span class="cap">Climb</span></div>
          <div><span class="num">${hoursText(o.hours, true)}</span><span class="cap">Time</span></div>
          <div><span class="num">${o.max_slope_deg}°</span><span class="cap">Steepest</span></div>
        </div>
        <div class="zone">${o.bulletin_zone_m >= 50 ? `▲ ${thin(Math.round(o.bulletin_zone_m / 50) * 50)} m on slopes the bulletin names` : html`&nbsp;`}</div>
        <p class="note">Possible line, worked out from steepness only. It knows nothing about snow, ice, crevasses or closures. Check it yourself.</p>
        <div class="lc-btns">${r.going ? '' : html`<button class="btn pri" data-act="go">${icon.nav}Go</button>`}<button class="btn" data-act="edit">Change</button><button class="btn" data-act="clear">${icon.close}End</button></div>`);
    }
    document.body.dataset.line = show ? 'open' : '';
    if (i >= 0) document.documentElement.style.setProperty('--linecard', `${card.offsetHeight}px`);
  }
  // Navigation: where to, through where, what to keep away from, how steep at most.
  const nav = { to: '', via: '', avoid: '', max: 0, editing: false };
  pane.addEventListener('change', (e) => {
    const k = e.target.dataset?.nav;
    if (!k) return;
    nav[k] = e.target.value;
    render();
  });

  function whereTo() {
    const names = summit.places.map((p) => p.name);
    const opts = (cur, none, skip = []) => html`<option value="">${none}</option>${names.filter((n) => !skip.includes(n)).map((n) => (n === cur ? html`<option selected>${n}</option>` : html`<option>${n}</option>`))}`;
    return html`<div class="navhead"><h3>Where to?</h3><button class="go" data-act="trace" aria-label="Show possible lines" ${nav.to ? '' : 'disabled'}>${icon.nav}</button></div>
      <div class="navform">
        <label class="navrow"><span class="cap">To</span><select data-nav="to" aria-label="Destination">${opts(nav.to, 'Choose a place')}</select></label>
        <label class="navrow"><span class="cap">Through</span><select data-nav="via" aria-label="Go through">${opts(nav.via, 'No stop on the way', [nav.to])}</select></label>
        <label class="navrow"><span class="cap">Keep away</span><select data-nav="avoid" aria-label="Keep away from">${opts(nav.avoid, 'From nothing', [nav.to, nav.via])}</select></label>
        <div class="navrow chips"><span class="cap">Steepest</span><div class="opts">${[0, 25, 30, 35].map((d) => html`<button data-act="max:${d}" aria-pressed="${nav.max === d}">${d ? d + '°' : 'Any'}</button>`)}</div></div>
        ${route ? html`<button class="btn wide" data-act="back">${icon.back}Back to the lines</button>` : ''}
      </div>
      <p class="note">Or say it: “Find a route to the Gandegg hut through Trockener Steg, nothing steeper than 25 degrees.”</p>`;
  }

  function render() {
    const panes = { bulletin, routes, layers: layersPane };
    fill(pane, panes[tab]());
    pane.scrollTop = 0;
  }

  function bulletin() {
    const b = summit.bulletinInfo();
    if (!b?.level) return html`<p>No avalanche bulletin is stored on this phone. Check the SLF bulletin when you have signal.</p>`;
    const h = here;
    const hereTxt = h
      ? `About ${thin(Math.round(h.elev / 10) * 10)} m, the ground faces ${ASPECT_WORDS[h.aspect]}: ${h.inZone ? 'inside the aspects and elevations the bulletin names' : 'outside the aspects and elevations the bulletin names. That does not rule out danger'}. Slope here about ${Math.round(h.slope)}°.`
      : '';
    return html`
      <div class="bul-top">
        <div class="bul-lvl" style="background:${b.level.color}"><b>${b.level.n}</b></div>
        <div><strong>${cap(b.level.word)}</strong>
          <div class="meta">SLF bulletin · ${b.region}<br>Issued <span class="num">${formatZurich(b.issued)}</span><br>Valid to <span class="num">${formatZurich(b.validUntil)}</span></div>
        </div>
      </div>
      ${b.stale ? html`<div class="warnline" style="margin-bottom:12px">${icon.warn}<span>This bulletin is out of date. Conditions may have changed.</span></div>` : ''}
      <div class="bul-grid">
        ${rose(b.aspects, b.level.color)}
        <div class="bul-facts">
          <div class="fact"><span class="cap">Problem</span><span>${cap(b.problems.join(', '))}</span></div>
          <div class="fact"><span class="cap">Slopes facing</span><span>${cap(b.arc)}</span></div>
          <div class="fact"><span class="cap">Elevation</span><span class="num">${b.lower ? `above ${thin(b.lower)} m` : 'all elevations'}</span></div>
        </div>
      </div>
      ${h ? html`<div class="here"><span class="cap">${h.place}</span><span>${hereTxt}</span></div>` : ''}
      <button class="btn wide ${layers.isOn('avalanche') ? '' : 'pri'}" data-act="layer:avalanche">${icon.eye}${layers.isOn('avalanche') ? 'Hide on the map' : 'Show these slopes on the map'}</button>
      <p class="note" style="margin-top:12px">Official SLF bulletin stored on this phone. The map marks the slopes the bulletin names; it is not our own assessment. Summit is an aid, not a replacement for training, a guide or the bulletin.</p>`;
  }

  function routes() {
    const r = route;
    if (nav.editing) return whereTo();
    if (r?.kind === 'traced') {
      return html`<h3>${r.title}</h3>${r.options.map((o, i) => html`
        <button class="route ${o.selected ? 'sel' : ''}" data-act="select:${i}" aria-pressed="${o.selected}">
          <span class="no" style="background:${o.color}">${i + 1}</span>
          <span>
            <span class="ttl">${o.label}<small>${o.why}</small></span>
            <span class="stats">
              <div><span class="num">${(o.length_m / 1000).toFixed(1)} km</span><span class="cap">Distance</span></div>
              <div><span class="num">${thin(o.ascent_m)} m</span><span class="cap">Climb</span></div>
              <div><span class="num">${hoursText(o.hours, true)}</span><span class="cap">Time</span></div>
              <div><span class="num">${o.max_slope_deg}°</span><span class="cap">Steepest</span></div>
            </span>
            ${o.bulletin_zone_m >= 50 ? html`<span class="zone">▲ ${thin(Math.round(o.bulletin_zone_m / 50) * 50)} m on slopes the bulletin names</span>` : ''}
          </span>
        </button>`)}
        <p class="note">Possible lines, worked out from steepness only. They know nothing about snow, ice, crevasses or closures. Check them yourself.</p>
        ${r.going ? '' : html`<button class="btn wide pri" data-act="go">${icon.nav}Go with line ${r.options.findIndex((o) => o.selected) + 1}</button>`}
        <div class="btnrow"><button class="btn" data-act="edit">Change</button><button class="btn" data-act="clear">${icon.close}End</button></div>`;
    }
    if (r?.kind === 'known') {
      return html`<h3><i class="known-sw" style="background:${r.color || '#fff'}"></i>${r.title}</h3>
        <div class="stats" style="grid-template-columns:repeat(3,auto);margin-bottom:14px">
          <div><span class="num">${r.length_km} km</span><span class="cap">Distance</span></div>
          <div><span class="num">${thin(r.ascent_m)} m</span><span class="cap">Climb</span></div>
          <div><span class="num">${thin(r.descent_m)} m</span><span class="cap">Descent</span></div>
        </div>
        <div class="kv">
          ${r.time ? html`<span class="cap">Time</span><span>${r.time}</span>` : ''}
          ${r.difficulty ? html`<span class="cap">Grade</span><span>${r.difficulty}</span>` : ''}
          ${r.requires.length ? html`<span class="cap">Needs</span><span>${r.requires.join(', ')}</span>` : ''}
          ${r.dangers.length ? html`<span class="cap">Possible dangers</span><span>${r.dangers.join(', ')}</span>` : ''}
        </div>
        <p class="note">From stored route notes. Conditions change. Check them yourself.</p>
        <button class="btn wide" data-act="clear">${icon.close}Clear route</button>`;
    }
    return html`${whereTo()}<div class="cap" style="margin:14px 0 8px">Stored routes</div>${summit.routes.features.map((f) => html`<button class="rowbtn" data-act="show:${f.properties.name}"><span>${f.properties.name}<small>${f.properties.length_km} km · ${thin(f.properties.ascent_m)} m climb</small></span>${icon.back}</button>`)}`;
  }

  function layersPane() {
    const sat = layers.isOn('satellite');
    const row = (act, on_, svg, name, sub) => html`<button class="layer" data-act="${act}" aria-pressed="${on_}">${svg}<span><span class="name">${name}</span><span class="sub">${sub}</span></span><span class="switch"></span></button>`;
    return html`
      <div class="seg"><button data-act="base:satellite" aria-pressed="${sat}">Aerial photo</button><button data-act="base:topo" aria-pressed="${!sat}">Topo map</button></div>
      ${row('layer:slope', layers.isOn('slope'), icon.slope, 'Slope angle', html`<span><i style="background:#f5e400"></i>30°</span><span><i style="background:#ff9800"></i>35°</span><span><i style="background:#f02020"></i>40°</span><span><i style="background:#a020f0"></i>45°+</span>`)}
      ${row('layer:avalanche', layers.isOn('avalanche'), icon.snow, 'Avalanche bulletin', 'Slopes the SLF bulletin names')}
      ${row('layer:routes', layers.isOn('routes'), icon.route, 'Trails and ski tours', html`<span><i style="background:#fbc100"></i>trail</span><span><i style="background:#fd0000"></i>mountain trail</span><span><i style="background:#6e8bff"></i>ski tour</span>`)}
      ${row('contours', layers.target.contours > 0.5, icon.contour, 'Contour lines', 'Every 100 m, bold every 500 m')}
      <p class="note">Map data © swisstopo. Avalanche bulletin © SLF. All of it is stored on this phone.</p>`;
  }

  window.addEventListener('resize', () => place());

  return {
    get state() { return state; },
    get tab() { return tab; },
    set,
    open,
    place,
    refresh: render,
    get editing() { return nav.editing; },
    setRoute(r) { route = r; if (r) nav.editing = false; if (tab === 'routes') render(); renderLines(); },
    setHere(h) { here = h; if (tab === 'bulletin') render(); },
    // { said?, text, call?, acts?, hint? }
    setAnswer(a) {
      $('said').textContent = a.said ? `You said: “${a.said}”` : '';
      $('answer').classList.toggle('hint', !!a.hint);
      fill($('answer'), html`${a.speaking ? html`<span class="speaking"><i></i><i></i><i></i></span>` : ''}${a.text || HINT}`);
      $('acts').replaceChildren();
      place();
    },
    quiet() { $('answer').querySelector('.speaking')?.remove(); },
  };
}

// Aspect rose: the sectors the bulletin names are filled in the danger colour and also hatched (not colour alone).
function rose(aspects, color) {
  const pt = (deg, r) => `${(Math.sin((deg * Math.PI) / 180) * r).toFixed(1)} ${(-Math.cos((deg * Math.PI) / 180) * r).toFixed(1)}`;
  const sectors = ASPECTS.map((a, i) => {
    const on = aspects.includes(a);
    const d = `M0 0 L${pt(i * 45 - 22.5, 50)} A50 50 0 0 1 ${pt(i * 45 + 22.5, 50)} Z`;
    return html`<path d="${d}" fill="${on ? color : 'rgba(10,10,11,0.08)'}"/>${on ? html`<path d="${d}" fill="url(#hatch)"/>` : ''}`;
  });
  const label = `Aspects named in the bulletin: ${aspects.map((a) => ASPECT_WORDS[a]).join(', ')}`;
  return html`<svg viewBox="-62 -62 124 124" role="img" aria-label="${label}">
    <defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0v6" stroke="rgba(0,0,0,0.4)" stroke-width="2"/></pattern></defs>
    <g stroke="#ffffff" stroke-width="2">${sectors}</g>
    <circle r="13" fill="#ffffff"/>
    ${['N', 'E', 'S', 'W'].map((t, i) => html`<text x="${pt(i * 90, 57).split(' ')[0]}" y="${+pt(i * 90, 57).split(' ')[1] + 3.5}" fill="${t === 'N' ? '#0a0a0b' : 'rgba(10,10,11,0.5)'}" font-size="10" font-weight="700" text-anchor="middle">${t}</text>`)}
  </svg>`;
}

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
