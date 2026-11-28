// Reading-time rule on every caption, and the words the film may not use.
import { CAPTIONS, FPS, FRAMES, BEAT, SHOTS } from '../timeline.mjs'; import fs from 'node:fs';
let bad = 0;
for (const c of CAPTIONS) { const held = (c.to - c.from) / FPS, words = c.text.trim().split(/\s+/).length, need = Math.max(0.5 + 0.3 * words, c.text.length / 15 + 1.5); const ok = held >= need; bad += !ok; console.log(ok ? 'ok  ' : 'FAIL', c.id.padEnd(10), held.toFixed(2), '>=', need.toFixed(2), c.text); }
const src = ['Film', 'Signal', 'Red', 'End'].map((n) => fs.readFileSync(new URL(`../src/${n}.tsx`, import.meta.url), 'utf8')).join('') + JSON.stringify(CAPTIONS);
if (/\bsafe\b|live\b.*phone|profit/i.test(src)) { console.log('FAIL banned word'); bad++; }
console.log(FRAMES === 1800 && Math.abs(56 * BEAT - 1800) < 1e-9 ? 'ok   1800 frames, 56 beats' : 'FAIL length'); process.exit(bad ? 1 : 0);
