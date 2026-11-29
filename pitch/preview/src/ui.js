// DOM overlays: voice capsule, tool-call chip, spoken reply, cards, place labels, results slide.
import { fill, html, raw } from './dom.js';

const $ = (id) => document.getElementById(id);
export const show = (id, on = true) => $(id).classList.toggle('on', on);

// ---- voice capsule ----
const BARS = 26;
const wave = $('wave');
for (let i = 0; i < BARS; i++) wave.appendChild(document.createElement('i'));
let waveLevel = 0;
export function setVoice(mode, label) { // mode: listening | thinking | idle, plus optional 'sos'
  const v = $('voice');
  v.classList.toggle('listening', mode === 'listening');
  v.classList.toggle('thinking', mode === 'thinking');
  if (label) $('vlabel').textContent = label;
  waveLevel = mode === 'listening' ? 1 : mode === 'thinking' ? .18 : 0;
}
export const setSos = (on) => $('voice').classList.toggle('sos', on);
export function tickWave(t) {
  [...wave.children].forEach((b, i) => {
    const n = Math.sin(t * 9 + i * .9) * .5 + Math.sin(t * 13.7 + i * 2.3) * .3 + Math.sin(t * 5.1 + i * .4) * .2;
    b.style.height = `${4 + Math.abs(n) * 24 * waveLevel}px`;
  });
}
export function setTranscript(text) {
  const el = $('transcript');
  el.replaceChildren(...text.split(' ').map((w) => Object.assign(document.createElement('span'), { textContent: w })));
  return [...el.children];
}

// ---- tool call chip ----
export function setCall(name, args) {
  const parts = Object.entries(args).map(([k, v]) => {
    const val = typeof v === 'string' ? html`<span class="s">"${v}"</span>` : html`<span class="n">${v}</span>`;
    return html`<span class="k">${k}</span><span class="p">: </span>${val}`;
  });
  const list = parts.map((p, i) => (i ? html`<span class="p">, </span>${p}` : p));
  fill($('callcode'), html`<span class="fn">${name}</span><span class="p">({ </span>${list}<span class="p"> })</span>`);
}
export const setReply = (text) => { $('replytext').textContent = text; };

// ---- avalanche card ----
const LEVELS = { low: [1, 'Low', '#ccff66'], moderate: [2, 'Moderate', '#ffff00'], considerable: [3, 'Considerable', '#ff9900'],
  high: [4, 'High', '#ff0000'], very_high: [5, 'Very high', '#ff0000'] };
const PROBLEMS = { wind_slab: 'Wind slab', persistent_weak_layers: 'Persistent weak layer', new_snow: 'New snow',
  wet_snow: 'Wet snow', gliding_snow: 'Gliding snow' };
const fmtTime = (iso) => new Date(iso).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Zurich' });

export function fillAvalanche(slf) {
  const [num, name, color] = LEVELS[slf.level] ?? [0, slf.level, '#999'];
  const sub = slf.subdivision === 'minus' ? '−' : slf.subdivision === 'plus' ? '+' : '';
  $('lvl-num').textContent = `${num}${sub}`;
  $('lvl-num').style.background = color;
  $('lvl-name').textContent = name;
  $('lvl-sub').textContent = `Danger level · ${slf.sector} region`;
  fill($('aval-facts'), html`${[
    ['Problems', slf.problems.map((p) => PROBLEMS[p] ?? p).join(', ')],
    ['Aspects', orderAspects(slf.aspects).join(' ')],
    ['Elevation', `above ${slf.lower_m} m`],
  ].map(([k, v]) => html`<li><b>${k}</b>${v}</li>`)}`);
  $('aval-valid').textContent = `Valid ${fmtTime(slf.valid_from)} to ${fmtTime(slf.valid_to)}`;
  drawRose(slf.aspects);
  return { num, name, sub };
}
const DIRS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
const orderAspects = (a) => ['W', 'NW', 'N', 'NE', 'E', 'SE', 'S', 'SW'].filter((d) => a.includes(d));
function drawRose(aspects) {
  const seg = DIRS.map((d, i) => {
    const a0 = (i * 45 - 22.5 - 90) * Math.PI / 180, a1 = (i * 45 + 22.5 - 90) * Math.PI / 180;
    const r0 = 18, r1 = 50, on = aspects.includes(d);
    const p = (r, a) => `${(r * Math.cos(a)).toFixed(2)} ${(r * Math.sin(a)).toFixed(2)}`;
    return html`<path d="M${p(r0, a0)} L${p(r1, a0)} A${r1} ${r1} 0 0 1 ${p(r1, a1)} L${p(r0, a1)} A${r0} ${r0} 0 0 0 ${p(r0, a0)}Z"
      fill="${on ? '#ff9900' : 'rgba(255,255,255,.07)'}" stroke="rgba(5,9,15,.9)" stroke-width="2"/>`;
  });
  const lab = ['N', 'E', 'S', 'W'].map((d, i) => {
    const a = (i * 90 - 90) * Math.PI / 180;
    return html`<text x="${57 * Math.cos(a)}" y="${57 * Math.sin(a) + 3.5}" text-anchor="middle" font-size="10" font-weight="700" fill="#93a4b5">${d}</text>`;
  });
  fill($('rose'), html`${seg}${lab}<circle r="16" fill="rgba(5,9,15,.9)"/>`);
}

// ---- rescue card ----
export function fillRescue(f) {
  fill($('sos-fields'), html`${[
    ['Incident', f.incident], ['Injured', f.casualties], ['Group', f.group], ['Injury', f.injury],
    ['Conscious', f.conscious, 'ok'], ['Breathing', 'not stated'],
  ].map(([k, v, c]) => html`<dt>${k}</dt>${c ? html`<dd class="${c}">${v}</dd>` : html`<dd>${v}</dd>`}`)}`);
  fill($('sos-coords'), html`<div><b>GPS</b>${f.lat.toFixed(5)}° N, ${f.lon.toFixed(5)}° E</div>
    <div><b>LV95</b>${fmtCh(f.e)} / ${fmtCh(f.n)}</div><div><b>Alt</b>${Math.round(f.elev)} m &middot; ${f.time}</div>`);
}
const fmtCh = (v) => Math.round(v).toLocaleString('de-CH').replace(/[’'’]/g, '’');

// ---- results slide ----
export function fillResults(rows) {
  const pretty = (l) => l.replace(/^base-/, 'Base ').replace(/^tuned-/, 'Fine-tuned ').replace(/-(Q\d.*)$/, ' ($1)');
  const em = (r) => r.per_tool?.create_emergency_report;
  const tuned = rows.filter((r) => r.label.startsWith('tuned-'));
  const base = rows.filter((r) => r.label.startsWith('base-')).sort((a, b) => a.exact_match - b.exact_match);
  const bars = base.map((r) => bar(pretty(r.label), r.exact_match, `emergency reports ${em(r)}`, ''));
  if (tuned.length) tuned.forEach((r) => bars.push(bar(pretty(r.label), r.exact_match, `emergency reports ${em(r)}`, 'tuned')));
  else bars.push(html`<div class="bar pending"><div class="name">Fine-tuned Qwen3.5 2B<small>distil labs, training today</small></div>
    <div class="track"></div><div class="val">Measured tonight</div></div>`);
  fill($('bars'), html`${bars}`);
  const b2 = base.find((r) => r.label.includes('2B'));
  fill($('rnote'), b2 ? html`Off the shelf, the 2B model fills in rescue details nobody said (for example <b>"0 casualties"</b>,
    <b>"breathing: yes"</b>) and gets <b>${em(b2)}</b> emergency reports exactly right. Every number here is measured on the
    same 50 held-out commands, fully offline on a laptop.` : html``);
}
function bar(name, v, sub, cls) {
  return html`<div class="bar ${cls}"><div class="name">${name}<small>${sub}</small></div>
    <div class="track"><div class="fill" data-w="${(v * 100).toFixed(0)}%"></div></div><div class="val">${Math.round(v * 100)}%<small>exact match</small></div></div>`;
}
export function animateBars(on) {
  document.querySelectorAll('#bars .fill').forEach((f) => { f.style.width = on ? f.dataset.w : '0'; });
}

// ---- place labels ----
export function makeLabels(places) {
  const root = $('labels');
  return places.map((p) => {
    const el = document.createElement('div');
    el.className = `plabel ${p.kind === 'peak' ? 'peak' : ''}`;
    fill(el, html`<div class="t">${p.name}<em>${Math.round(p.elevation_m).toLocaleString('en-US')} m</em></div><div class="stem"></div><div class="dot"></div>`);
    root.appendChild(el);
    return { ...p, el, visible: false };
  });
}

// ---- chapters + footer ----
export function makeChapters(names, onPick, onToggle) {
  const nav = $('chapters');
  const play = Object.assign(document.createElement('button'), { className: 'play', title: 'Pause / play (space)' });
  play.onclick = onToggle;
  nav.appendChild(play);
  const btns = names.map((n, i) => {
    const b = Object.assign(document.createElement('button'), { title: n });
    b.append(`${i + 1}`, Object.assign(document.createElement('span'), { textContent: ` ${n}` }));
    b.onclick = () => onPick(i);
    nav.appendChild(b);
    return b;
  });
  return {
    setCurrent: (i) => btns.forEach((b, k) => b.classList.toggle('cur', k === i)),
    setPaused: (p) => { fill(play, p ? raw('<svg viewBox="0 0 10 10"><path d="M2 1l7 4-7 4z"/></svg>') : raw('<svg viewBox="0 0 10 10"><path d="M2 1h2v8H2zm4 0h2v8H6z"/></svg>')); },
  };
}
export function setFooter(slf) {
  fill($('foot'), html`© swisstopo (swissALTI3D, SWISSIMAGE) &middot; Avalanche bulletin © SLF, valid until ${fmtTime(slf.valid_to)}<br>
    Pitch preview: scripted voice sequence on real terrain and bulletin data &middot; relief ×1.3`);
}
