// Instrument overlays on the map: avalanche chip, legend, compass, crosshair readout, scale bar, zoom rail.
import { icon, compassRose } from './icons.js';
import { formatZurich, thin } from '../summit.js';

const $ = (id) => document.getElementById(id);
const NICE = [20, 50, 100, 200, 500, 1000, 2000, 5000, 10000];

export function makeHud({ summit, director, layers, camera, markers, on }) {
  $('rose').innerHTML = compassRose;
  $('locate').innerHTML = icon.locate;
  $('pov').innerHTML = icon.pov;
  $('look').innerHTML = icon.look;
  $('zoom-in').innerHTML = icon.plus;
  $('zoom-out').innerHTML = icon.minus;
  const rose = $('rose').firstElementChild;

  // Avalanche level: number + word + issue time, always on screen. Colour is the official scale, never the only signal.
  const b = summit.bulletinInfo();
  const avy = $('avy');
  if (b?.level) {
    $('avy-n').textContent = b.level.n;
    $('avy-n').parentElement.style.background = b.level.color;
    $('avy-title').textContent = `${cap(b.level.word)} · level ${b.level.n}`;
    const issued = `issued ${formatZurich(b.issued)}`;
    $('avy-sub').textContent = b.stale ? `Out of date · ${formatZurich(b.issued)}` : `SLF · ${issued}`;
    avy.classList.toggle('stale', b.stale);
    avy.setAttribute('aria-label', `Avalanche danger ${b.level.n}, ${b.level.word}. SLF bulletin ${issued}${b.stale ? ', out of date' : ''}. Open details.`);
  } else {
    $('avy-title').textContent = 'No avalanche bulletin';
    $('avy-sub').textContent = 'none stored on this phone';
  }
  avy.onclick = on.bulletin;
  $('sos').onclick = on.sos;
  $('compass').onclick = () => director.northUp();
  $('locate').onclick = on.locate;
  $('pov').onclick = on.pov;
  $('look').onclick = on.look;
  $('zoom-in').onclick = () => director.zoom(0.5);
  $('zoom-out').onclick = () => director.zoom(2);

  function legend() {
    const rows = [];
    if (layers.isOn('slope')) rows.push('<div class="row"><b>SLOPE</b><span><i style="background:#f5e400"></i>30°</span><span><i style="background:#ff9800"></i>35°</span><span><i style="background:#f02020"></i>40°</span><span><i style="background:#a020f0"></i>45°+</span></div>');
    if (layers.isOn('avalanche') && b?.level) rows.push(`<div class="row"><b>BULLETIN</b><span><i style="background:${b.level.color}"></i>named slopes over 30°</span></div>`);
    if (layers.isOn('routes')) rows.push('<div class="row"><b>ROUTES</b><span><i style="background:#fbc100"></i>trail</span><span><i style="background:#fd0000"></i>mountain</span><span><i style="background:#6e8bff"></i>ski</span></div>');
    $('legend').innerHTML = rows.join('');
  }
  legend();

  let sent = '';
  let scale = { scale_m: 0, scale_px: 0 };
  const tellView = (brg) => {
    if (!on.view) return;
    const v = { bearing: brg, ...scale, mode: on.mode?.() ?? 'map' };
    const key = JSON.stringify(v);
    if (key !== sent) { sent = key; on.view(v); }
  };
  function tick() {
    const brg = Math.round(director.bearing()) % 360;
    rose.style.transform = `rotate(${-director.bearing()}deg)`;
    $('brg').textContent = String(brg).padStart(3, '0') + '°';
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

  // No crosshair on the map: tap a point and its numbers show in a small chip; tap the chip to put it away.
  function pin(p) {
    const el = $('readout');
    markers.setPin(p);
    if (!p) { el.hidden = true; return; }
    const i = summit.pointInfo(p.x, p.z);
    el.innerHTML = `<span class="l1">${thin(i.elev)} m · ${Math.round(i.slope)}° · ${i.aspect}</span>`
      + `<small>${thin(i.e)} / ${thin(i.n)}${i.near ? ' · ' + esc(i.near) : ''}</small>`
      + (i.steepInZone ? '<span class="zone">▲ SLOPE THE BULLETIN NAMES</span>' : '');
    el.hidden = false;
  }
  $('readout').onclick = () => { pin(null); on.invalidate?.(); };

  return { tick, legend, pin };
}

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
export const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
