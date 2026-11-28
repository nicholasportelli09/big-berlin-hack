// Camera hazard check. In the iOS app Swift owns the camera and the vision models: the page posts
// { type: 'camera', state: 'open' | 'shutter' | 'close' }, Swift may show its frame with summit.ui.photo(url),
// and the answer arrives as an assess_hazards tool call. In a desktop browser a sample photo and a scripted
// answer stand in. Wording: "possible", and always "check it yourself".
import { icon } from './icons.js';
import { esc } from './hud.js';
import { CAMERA_NOTE } from '../summit.js';

const el = () => document.getElementById('hazcam');
const SAMPLE = { src: 'img/sample-crevasse.jpg', credit: 'Sample photo: Thomas Guthruf, CC BY-SA 4.0', call: { name: 'assess_hazards', arguments: { hazard: 'crevasse', level: 'avoid', action: 'go_around', reroute_to: 'Hörnli hut' } } };
const BADGE = { caution: ['CAUTION', '', icon.warn], avoid: ['AVOID', 'avoid', icon.warn], none_seen: ['NOTHING RECOGNISED', 'none', icon.eye] };

export function makeHazcam({ native, post, run, reduced, on }) {
  let photo = SAMPLE.src;

  function view(inner, frame = true) {
    el().innerHTML = `
      <img alt="Camera view of the terrain ahead" src="${photo}">
      <div class="shade"></div>
      ${frame ? '<div class="frame" id="hc-frame"><i></i><i></i><i></i><i></i></div>' : ''}
      <div id="hc-top"><button id="hc-back">${icon.back}Map</button><span id="hc-credit">${!native && photo === SAMPLE.src ? SAMPLE.credit : ''}</span></div>
      <div id="hc-bottom">${inner}</div>`;
    el().querySelector('#hc-back').onclick = close;
  }

  function open() {
    view(`<div id="hc-hint">Point at the ground ahead, then take the photo.<br>Checked on this phone, no signal needed.</div><button id="hc-shoot" aria-label="Take photo"></button>`);
    el().classList.add('open');
    document.body.dataset.mode = 'camera';
    post({ type: 'camera', state: 'open' });
    el().querySelector('#hc-shoot').onclick = shoot;
  }

  async function shoot() {
    el().querySelector('#hc-frame').classList.add('scan');
    el().querySelector('#hc-bottom').innerHTML = '<div id="hc-hint">Looking at the photo…</div>';
    post({ type: 'camera', state: 'shutter' });
    if (native) return; // Swift answers with an assess_hazards call
    await new Promise((r) => setTimeout(r, reduced() ? 1 : 1100));
    await run([SAMPLE.call]);
  }

  // h = what ui.onHazard sends: { none, level, title, action?, rerouted?, say }
  function result(h) {
    const [word, cls, svg] = BADGE[h.none ? 'none_seen' : h.level] || BADGE.caution;
    if (!el().classList.contains('open')) { el().classList.add('open'); document.body.dataset.mode = 'camera'; }
    view(`<div id="hc-card">
        <span class="badge ${cls}">${svg}${word}</span>
        <h2>${esc(h.title)}</h2>
        <p>${h.none ? '' : `${esc(h.action)}. `}${CAMERA_NOTE}</p>
        ${h.rerouted ? `<p class="note">Marked on the map about 150 m ahead. A possible line around it to ${esc(h.rerouted)} is traced.</p>` : h.none ? '' : '<p class="note">Marked on the map about 150 m ahead of you.</p>'}
        <div class="btns"><button id="hc-again">Check again</button><button class="pri" id="hc-map">${h.none ? 'Back to map' : 'Show on map'}</button></div>
      </div>`, false);
    el().querySelector('#hc-again').onclick = open;
    el().querySelector('#hc-map').onclick = close;
  }

  function close() {
    if (!el().classList.contains('open')) return;
    el().classList.remove('open');
    document.body.dataset.mode = 'map';
    post({ type: 'camera', state: 'close' });
    on.closed?.();
  }

  return { open, close, result, shoot, get isOpen() { return el().classList.contains('open'); }, get canShoot() { return !!el().querySelector('#hc-shoot'); }, setPhoto(url) { photo = url || SAMPLE.src; const img = el().querySelector('img'); if (img) img.src = photo; } };
}
