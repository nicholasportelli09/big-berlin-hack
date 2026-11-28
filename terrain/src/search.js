// The route search, shown while it is worked out. Nothing here is decoration: it replays the planner's own A*
// searches (src/planner.js), in the order the cells were examined, slowed down so it can be followed. The ground
// lights up as the search reaches it, ground it had to leave out turns red, and a small readout counts along.
import * as THREE from 'three';

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const num = (n) => Math.round(n).toLocaleString('en-US');
// How long the replay runs: all searches together, and the least and most one search (one wave) may take, in seconds.
const TOTAL = 8, WAVE_MIN = 1.5, WAVE_MAX = 2.6;

export class SearchView {
  constructor({ uniforms, invalidate, top = () => 0 }) {
    Object.assign(this, { u: uniforms, invalidate, top });
    this.run = 0;
  }

  panel() {
    if (this.box) return this.box;
    const b = (this.box = el('div'));
    b.id = 'search';
    b.setAttribute('role', 'status');
    b.setAttribute('aria-live', 'off');
    b.append((this.head = el('div', 'h')), (this.call = el('div', 'call')), (this.rows = el('div', 'rows')), (this.bar = el('div', 'bar')));
    this.bar.append((this.fill = el('i')));
    document.body.append(b);
    return b;
  }

  // records: one per search (planner.plan with trace). planner: for the grid size. call: the tool call that asked.
  // Resolves when the replay is over (about 8 s, three times the first version); with reduced motion it does not run at all.
  async play(records, planner, { call = '', reduced = false, found = 0 } = {}) {
    const run = ++this.run;
    if (reduced || !records.length) return;
    const { W, H } = planner;
    if (!this.tex || this.tex.image.width !== W) {
      this.tex?.dispose();
      this.tex = new THREE.DataTexture(new Uint8Array(W * H * 4), W, H, THREE.RGBAFormat);
      this.tex.magFilter = this.tex.minFilter = THREE.NearestFilter; // the planner's own 20 m cells, unsmoothed
    }
    const data = this.tex.image.data;
    const box = this.panel();
    box.style.top = `${this.top()}px`;
    box.classList.add('on');
    // While the search plays, the map is alone on the screen: every button and card steps aside (app.css).
    document.body.classList.add('searching');
    this.head.textContent = `ROUTE SEARCH · A* · ${num(planner.W * planner.H)} cells`;
    this.call.textContent = call;
    this.u.uSearch.value = this.tex;
    const colors = [0x4cc9ff, 0x7df9c1, 0xc86bff, 0xffd166];
    const total = records.reduce((s, r) => s + r.examined, 0);
    let done = 0;
    for (let k = 0; k < records.length && run === this.run; k++) {
      const r = records[k];
      // Each cell's turn, as 16 bits; the picture is stored south row first, like the map's own textures.
      data.fill(0);
      for (let row = 0; row < H; row++) {
        const o = (H - 1 - row) * W * 4;
        for (let c = 0; c < W; c++) {
          const i = row * W + c;
          const at = r.seen[i] || r.out[i];
          if (!at) continue;
          const t = Math.min(65535, Math.round((at / r.examined) * 65535));
          const j = o + c * 4;
          data[j] = t >> 8;
          data[j + 1] = t & 255;
          data[j + 2] = r.seen[i] ? 0 : 255;
          data[j + 3] = 255;
        }
      }
      this.tex.needsUpdate = true;
      this.u.uSearchCol.value.setHex(colors[k % colors.length]);
      const secs = Math.min(WAVE_MAX, Math.max(WAVE_MIN, TOTAL * (r.examined / total)));
      const line = el('div', 'row');
      const name = el('b', null, `${k + 1}/${records.length} ${r.label}`);
      const stat = el('span');
      line.append(name, stat);
      this.rows.append(line);
      while (this.rows.children.length > 4) this.rows.firstChild.remove();
      await new Promise((resolve) => {
        const t0 = performance.now();
        const step = (now) => {
          if (run !== this.run) return resolve();
          const p = Math.min(1, (now - t0) / (secs * 1000));
          // The share of cells shown grows with the square of time, so the front rolls outward at an even, slow pace
          // (ground covered grows with the square of the distance reached).
          const e = p * p;
          this.u.uSearchT.value = e;
          this.u.uSearchOp.value = Math.min(1, p * 12);
          stat.textContent = `≤ ${Math.round(r.limit)}° · examined ${num(r.examined * e)} · ruled out ${num(r.ruledOut * e)}`;
          this.fill.style.width = `${((done + r.examined * e) / total) * 100}%`;
          this.invalidate();
          if (p < 1) requestAnimationFrame(step);
          else resolve();
        };
        requestAnimationFrame(step);
      });
      stat.textContent = r.found
        ? `≤ ${Math.round(r.limit)}° · ${num(r.examined)} cells · ${(r.length_m / 1000).toFixed(1)} km, +${num(r.ascent_m)} m`
        : `≤ ${Math.round(r.limit)}° · ${num(r.examined)} cells · no way through`;
      line.classList.add(r.found ? 'ok' : 'no');
      done += r.examined;
    }
    if (run !== this.run) return;
    this.rows.append(el('div', 'row sum', `${num(total)} cells examined · ${found} possible line${found === 1 ? '' : 's'} kept`));
    while (this.rows.children.length > 5) this.rows.firstChild.remove();
    document.body.classList.remove('searching');
    document.body.classList.add('searched'); // they fade back in
    setTimeout(() => document.body.classList.remove('searched'), 450);
    // The lit ground fades away as the lines draw; the readout stays a moment longer.
    const t0 = performance.now();
    const fade = (now) => {
      if (run !== this.run) return;
      const p = Math.min(1, (now - t0) / 900);
      this.u.uSearchOp.value = 1 - p;
      this.invalidate();
      if (p < 1) requestAnimationFrame(fade);
    };
    requestAnimationFrame(fade);
    // The answer panel opens next: the readout shrinks to its last line, then goes.
    setTimeout(() => { if (run === this.run) while (this.rows.children.length > 1) this.rows.firstChild.remove(); }, 1300);
    setTimeout(() => { if (run === this.run) { box.classList.remove('on'); this.rows.replaceChildren(); } }, 4200);
  }

  stop() {
    this.run++;
    document.body.classList.remove('searching');
    this.u.uSearchOp.value = 0;
    this.box?.classList.remove('on');
    this.rows?.replaceChildren();
    this.invalidate();
  }
}
