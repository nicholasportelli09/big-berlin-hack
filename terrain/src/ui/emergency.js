// Emergency report: its own full-screen, high-contrast red state. Everything on it is stored on the phone;
// nothing is sent by itself. Facts nobody said are shown as "Not stated", never guessed.
import { icon as icons } from './icons.js';
import { fill, html, rawAll } from './dom.js';
import { thin } from '../summit.js';

const icon = rawAll(icons);
const el = () => document.getElementById('emergency');
// 144 is the main rescue number in canton Valais (Zermatt); 1414 is Rega; 112 works on any network.
const NUMBERS = [['144', 'Rescue, Valais'], ['1414', 'Rega air rescue'], ['112', 'Any network']];

export function makeEmergency({ post, speak, on }) {
  let view = null;

  function open(v) {
    view = v;
    const r = v.report;
    const yn = (b) => (b == null ? 'Not stated' : b ? 'Yes' : 'No');
    const src = v.positionSource === 'gps' ? `GPS${r.accuracy_m != null ? ` ±${Math.round(r.accuracy_m)} m` : ''}` : 'Demo position, no GPS fix yet';
    fill(el(), html`
      <header>
        <div class="row"><span class="cap">Emergency report · ready</span><button id="em-close">Close</button></div>
        <h1>${v.incident}${v.injury ? ` · ${injuryTitle(v.injury)}` : ''}</h1>
        <p>Call and read this out. Nothing is sent by itself.</p>
      </header>
      <div id="em-body">
        <div class="em-pos">
          <span class="cap">Your position · Swiss grid LV95</span>
          <div class="big">${thin(r.lv95[0])} / ${thin(r.lv95[1])}</div>
          <span class="num">${r.lat.toFixed(5)}° N  ${r.lon.toFixed(5)}° E${r.elevation_m != null ? ` · ${thin(r.elevation_m)} m` : ''}</span>
          <span>${v.near ? `Near ${v.near} · ` : ''}${src}</span>
        </div>
        <div class="em-facts">
          <div><span class="cap">People hurt</span><strong>${r.casualties ?? 'Not stated'}</strong></div>
          <div><span class="cap">Group size</span><strong>${r.group_size ?? 'Not stated'}</strong></div>
          <div><span class="cap">Conscious</span><strong>${yn(r.conscious)}</strong></div>
          <div><span class="cap">Breathing</span><strong>${yn(r.breathing)}</strong></div>
        </div>
        ${r.transcript ? html`<div class="em-said">You said: “${r.transcript}”</div>` : ''}
      </div>
      <div id="em-actions">
        ${NUMBERS.map(([n, t]) => html`<a href="tel:${n}" data-call="${n}"><b>${n}</b><span>${t}</span></a>`)}
        <button class="wide" id="em-read">${icon.speaker}Read the report aloud</button>
        <a class="wide ghost" id="em-sms" href="sms:?&body=${encodeURIComponent(v.readout)}">${icon.sms}Text message draft</a>
      </div>`);
    el().classList.add('open');
    document.body.dataset.mode = 'emergency';
    el().querySelector('#em-close').onclick = close;
    el().querySelector('#em-read').onclick = () => { post({ type: 'speak', text: v.readout }); speak(v.readout); };
    el().querySelector('#em-sms').onclick = () => post({ type: 'sms', body: v.readout });
    for (const a of el().querySelectorAll('[data-call]')) a.onclick = () => post({ type: 'call', number: a.dataset.call });
  }

  function close() {
    if (!el().classList.contains('open')) return;
    el().classList.remove('open');
    document.body.dataset.mode = 'map';
    on.closed?.();
  }

  // The same three buttons, for a spoken command.
  const isOpen = () => el().classList.contains('open');
  const read = () => { if (!isOpen()) return false; post({ type: 'speak', text: view.readout }); speak(view.readout); return true; };
  const sms = () => { if (!isOpen()) return false; post({ type: 'sms', body: view.readout }); return true; };
  const call = (number) => post({ type: 'call', number: String(number) });

  return { open, close, read, sms, call, get isOpen() { return isOpen(); }, get view() { return view; } };
}

const injuryTitle = (w) => (['bleeding', 'hypothermia', 'buried', 'altitude sickness'].includes(w) ? w : w === 'other' ? 'injury' : `${w} injury`);
