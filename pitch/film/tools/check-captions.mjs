// Reading-time rule on every caption, and the words the film may not use.
import { CAPTIONS, FPS, FRAMES, BEAT, BEATS, SHOTS } from '../timeline.mjs'; import fs from 'node:fs';
let bad = 0;
for (const c of CAPTIONS) { const held = (c.to - c.from) / FPS, words = c.text.trim().split(/\s+/).length, need = Math.max(0.5 + 0.3 * words, c.text.length / 15 + 1.5); const ok = held >= need; bad += !ok; console.log(ok ? 'ok  ' : 'FAIL', c.id.padEnd(10), held.toFixed(2), '>=', need.toFixed(2), c.text); }
const dir = new URL('../src/', import.meta.url); const src = fs.readdirSync(dir).filter((n) => n.endsWith('.tsx')).map((n) => fs.readFileSync(new URL(n, dir), 'utf8')).join('') + JSON.stringify(CAPTIONS);
if (/\bsafe|live\b.*phone|profit/i.test(src)) { console.log('FAIL banned word'); bad++; }
console.log(Math.abs(BEATS * BEAT - FRAMES) < 1e-9 && [30, 50].includes(FRAMES / FPS) ? `ok   ${FRAMES} frames, ${BEATS} beats, ${FRAMES / FPS} s` : 'FAIL length'); process.exit(bad ? 1 : 0);
