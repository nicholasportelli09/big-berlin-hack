// Instrument overlays on the map: avalanche chip, legend, compass with the altitude under it, scale bar, zoom rail.
import { icon, compassRose } from './icons.js';
import { fill, html, raw } from './dom.js';
import { formatZurich, thin } from '../summit.js';

const WINDS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];

const $ = (id) => document.getElementById(id);
const NICE = [20, 50, 100, 200, 500, 1000, 2000, 5000, 10000];

export function makeHud({ summit, director, layers, camera, markers, on }) {
  fill($('rose'), raw(compassRose));
  fill($('nav'), raw(icon.nav));
  fill($('look'), raw(icon.look));
  fill($('zoom-in'), raw(icon.plus));
  fill($('zoom-out'), raw(icon.minus));
  const rose = $('rose').firstElementChild;

  // Avalanche level: number + word + issue time, always on screen. Colour is the official scale, never the only signal.
  const b = summit.bulletinInfo();
  const avy = $('avy');
  if (b?.level) {
    $('avy-n').textContent = b.level.n;
    $('avy-n').parentElement.style.background = b.level.color;
    $('avy-title').textContent = `${cap(b.level.word)} · level ${b.level.n}`;
    const issued = `issued ${formatZurich(b.issued)}`;
    // Short enough to fit beside the level on one line; the issue and validity times are in the bulletin pane.
    $('avy-sub').textContent = b.stale ? 'Out of date' : `SLF ${formatZurich(b.issued)}`;
    avy.classList.toggle('stale', b.stale);
    avy.setAttribute('aria-label', `Avalanche danger ${b.level.n}, ${b.level.word}. SLF bulletin ${issued}${b.stale ? ', out of date' : ''}. Open details.`);
  } else {
    $('avy-title').textContent = 'No avalanche bulletin';
    $('avy-sub').textContent = 'none stored on this phone';
  }
  avy.onclick = on.bulletin;
  avy.addEventListener('pointerdown', (e) => e.stopPropagation()); // a tap on it is not a tap on the sheet's head
  $('sos').onclick = on.sos;
  // The compass: north up, or, while a tapped point's altitude shows under it, that point is put away first.
  $('compass').onclick = () => { if (pinned) { pin(null); on.invalidate?.(); } else director.northUp(); };
  $('nav').onclick = on.nav;
  $('look').onclick = on.look;
  $('zoom-in').onclick = () => director.zoom(0.5);
  $('zoom-out').onclick = () => director.zoom(2);

  function legend() {
    const rows = [];
    if (layers.isOn('slope')) rows.push(html`<div class="row"><b>SLOPE</b><span><i style="background:#f5e400"></i>30°</span><span><i style="background:#ff9800"></i>35°</span><span><i style="background:#f02020"></i>40°</span><span><i style="background:#a020f0"></i>45°+</span></div>`);
    if (layers.isOn('avalanche') && b?.level) rows.push(html`<div class="row"><b>BULLETIN</b><span><i style="background:${b.level.color}"></i>named slopes over 30°</span></div>`);
    if (layers.isOn('routes')) rows.push(html`<div class="row"><b>ROUTES</b><span><i style="background:#fbc100"></i>trail</span><span><i style="background:#fd0000"></i>mountain</span><span><i style="background:#6e8bff"></i>ski</span></div>`);
    fill($('legend'), html`${rows}`);
  }
  legend();

  let sent = '';
  let pinned = null;
  let shownAlt = '';
  // The position's altitude on the map, in metres (worked out again only when the position moves).
  let at = { key: '', m: 0 };
  const here = () => {
    const key = `${summit.me.lat},${summit.me.lon}`;
    if (key !== at.key) { const s = summit.meScene(); at = { key, m: Math.round(summit.geo.heightAt(s.x, s.z)) }; }
    return at.m;
  };
  let scale = { scale_m: 0, scale_px: 0 };
  const tellView = (brg) => {
    if (!on.view) return;
    const v = { bearing: brg, ...scale, mode: on.mode?.() ?? 'map', altitude_m: here() };
    const key = JSON.stringify(v);
    if (key !== sent) { sent = key; on.view(v); }
  };
  // Under the compass: the altitude of the tapped point while one is marked, otherwise of the position.
  function showAltitude() {
    const alt = `${thin(pinned ? pinned.elev : here())} m`;
    if (alt !== shownAlt) { shownAlt = alt; $('alt').textContent = alt; }
  }
  function tick() {
    const brg = Math.round(director.bearing()) % 360;
    rose.style.transform = `rotate(${-director.bearing()}deg)`;
    $('brg').textContent = String(brg).padStart(3, '0') + '°';
    $('dir').textContent = WINDS[Math.round(brg / 45) % 8];
    showAltitude();
    const hit = director.probe();
    if (!hit) { $('scale').style.visibility = 'hidden'; return tellView(brg); } // looking at the sky

    // Scale bar: metres per pixel at the centre of the view.
    const mpp = (2 * hit.dist * Math.tan((camera.fov * Math.PI) / 360)) / director.size.h;
    const m = [...NICE].reverse().find((v) => v / mpp <= 104) || NICE[0];
    $('scale').style.visibility = '';
    $('scale-bar').style.width = `${Math.max(12, Math.round(m / mpp))}px`;
    $('scale-txt').textContent = m >= 1000 ? `${m / 1000} km` : `${m} m`;
    scale = { scale_m: m, scale_px: Math.max(12, Math.round(m / mpp)) };
    tellView(brg);
  }

  // No crosshair on the map: tap a point and it is marked, with its altitude under the compass. Tap the compass to
  // put it away.
  function pin(p) {
    markers.setPin(p);
    pinned = p ? { elev: Math.round(summit.geo.heightAt(p.x, p.z)) } : null;
    $('compass').classList.toggle('pinned', !!pinned);
    showAltitude();
    $('compass').setAttribute('aria-label', pinned ? `Marked point, ${thin(pinned.elev)} metres. Tap to put it away.` : 'Compass, tap for north up');
  }

  return { tick, legend, pin, pinned: () => !!pinned };

}

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
export const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
