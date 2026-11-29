// The one timeline: capture, picture, sound and checks all read it. Two cuts of the same film:
//   50 s: 120 BPM, 100 beats (25 bars) = 3000 frames.   30 s: 128 BPM, 64 beats (16 bars) = 1800 frames.
// cut.mjs says which one is built (sh tools/cut.sh 30|50).
import { CUT } from './cut.mjs';
export { CUT };
const LONG = CUT === 50;
export const FPS = 60;
export const BPM = LONG ? 120 : 128;
export const BEATS = LONG ? 100 : 64;
export const BEAT = (60 / BPM) * FPS; // 30 or 28.125 frames
export const FRAMES = Math.round(BEATS * BEAT);
export const beat = (n) => Math.round(n * BEAT);
/** Frame offsets written for the 50 s cut, shortened for the 30 s one. */
export const K = LONG ? 1 : 0.72;

// Every event, in beats. Scene changes sit on beats; the big ones on the track's bar hits.
const B = LONG ? {
  stat: [0, 1, 2], barsOff: [4, 5, 6, 7], noService: 8, needs: 8.1, needsOff: [10, 11, 12], needsOut: 14, statOut: 15,
  button: 13.5, rings: [14.5, 15, 15.5], open: 16, nameIn: 16.5, nameOut: 25.5, tagIn: 17, tagOut: 26,
  phoneIn: 22, press: 23, words: [24, 25, 26], release: 27, fly: 28, slope: 34, aval: 40, topo: 46, trailsOn: 47,
  ridge: 51, trace: 56, lines: 59.5, go: 62, ground: 63.2, photo: 65, shutter: 66, hazard: 67.2, riserFrom: 69.5,
  sos: 72, grid: 74, call: 76, breath: 78, arch: 80, archCols: [79.4, 79.55, 79.7, 79.85, 80], archOnline: 82,
  archRuns: [82.6, 84.4, 86.2, 88], scores: 82.3, small: 90, end: 90, credit: 91.5, tag: 92,
} : {
  stat: [0, 0.75, 1.5], barsOff: [1.5, 2, 2.5, 3], noService: 3.5, needs: 3.1, needsOff: [5, 6, 7], needsOut: 9.6, statOut: 11,
  button: 9.25, rings: [10.5, 11, 11.5], open: 12, nameIn: 12.4, nameOut: 17.5, tagIn: 12.3, tagOut: 18.5,
  phoneIn: 15, press: 15.5, words: [16, 16.5, 17], release: 17.5, fly: 18, slope: 21, aval: 24, topo: 27, trailsOn: 27.8,
  ridge: 29.5, trace: 32, lines: 34, go: 35.5, ground: 36.5, photo: 37.5, shutter: 38.25, hazard: 39, riserFrom: 41.5,
  sos: 44, grid: 45.5, call: 47.5, breath: 50, arch: 52, archCols: [51.6, 51.75, 51.9, 52.05, 52.2], archOnline: 53.2,
  archRuns: [53.6, 54.7, 55.8, 56.9], scores: 999, small: 54.3, end: 58, credit: 55.5, tag: 58.3,
};
export const EV = { stat: B.stat.map(beat), barsOff: B.barsOff.map(beat), noService: beat(B.noService), needs: beat(B.needs), needsOff: B.needsOff.map(beat), needsOut: beat(B.needsOut), statOut: beat(B.statOut), button: beat(B.button), rings: B.rings.map(beat), open: beat(B.open), nameIn: beat(B.nameIn), nameOut: beat(B.nameOut), tagIn: beat(B.tagIn), tagOut: beat(B.tagOut), phoneIn: beat(B.phoneIn), press: beat(B.press), words: B.words.map(beat), release: beat(B.release), fly: beat(B.fly), slope: beat(B.slope), aval: beat(B.aval), topo: beat(B.topo), trailsOn: beat(B.trailsOn), ridge: beat(B.ridge), trace: beat(B.trace), lines: beat(B.lines), go: beat(B.go), ground: beat(B.ground), photo: beat(B.photo), shutter: beat(B.shutter), hazard: beat(B.hazard), riserFrom: beat(B.riserFrom), sos: beat(B.sos), grid: beat(B.grid), call: beat(B.call), breath: beat(B.breath), arch: beat(B.arch), archCols: B.archCols.map(beat), archOnline: beat(B.archOnline), archRuns: B.archRuns.map(beat), scores: beat(B.scores), small: beat(B.small), end: beat(B.end), credit: beat(B.credit), tag: beat(B.tag) };

// Shots, in beats.
export const SHOTS = {
  hook: [0, B.open], title: [B.open, B.phoneIn], talk: [B.phoneIn, B.fly], fly: [B.fly, B.slope], slope: [B.slope, B.aval], aval: [B.aval, B.topo],
  trails: [B.topo, B.ridge], ridge: [B.ridge, B.trace], route: [B.trace, B.go], look: [B.go, B.photo], photo: [B.photo, B.sos], sos: [B.sos, B.breath],
  breath: [B.breath, B.arch], arch: [B.arch, B.end], end: [B.end, BEATS],
};
export const ORDER = Object.keys(SHOTS);
export const at = (id) => beat(SHOTS[id][0]);
export const to = (id) => beat(SHOTS[id][1]);
export const len = (id) => to(id) - at(id);

// The spoken lines of the feature roll: what is said, which part of the architecture answers, and how long it shows.
// Each stays, smaller, through the next one, so every line meets the reading-time rule.
/** @param {string} id @param {string} text @param {string} model @param {number} from @param {number} until @param {boolean} [camera] */
const said = (id, text, model, from, until, camera = false) => ({ id, text, model, from: beat(from), to: beat(until), camera });
export const SAID = [
  said('fly', 'Fly to Zermatt', 'Controller', B.words[0] - 0.5, B.aval),
  said('slope', 'Steeper than 30°?', 'Controller', B.slope, B.topo),
  said('aval', 'Avalanche danger?', 'Knowledge', B.aval, LONG ? B.ridge : B.ridge + 0.5),
  said('trails', 'Show trails', 'Controller', B.topo, B.trace),
  said('ridge', 'The Hörnli ridge', 'Controller', B.ridge, LONG ? B.go : B.go),
  said('route', 'Find a route', 'Controller', B.trace, B.photo),
  said('look', 'Let’s go', '', B.go, B.sos), // a fixed phrase: no model
  said('photo', 'Photo check', 'Vision', B.photo, B.sos, true),
  said('sos', 'Emergency', 'Emergency', B.sos, B.breath),
];

// Every caption: text, first and last film frame on screen. tools/check-captions.mjs applies the reading-time rule.
export const CAPTIONS = [
  { id: 'pain', text: '36 rescue patients a day.', from: beat(0) + 6, to: EV.statOut },
  { id: 'source', text: 'Rega, 2025', from: beat(0.5), to: EV.statOut },
  { id: 'nosig', text: 'No signal.', from: EV.noService, to: EV.open },
  { id: 'need-when', text: 'Exactly when you need', from: EV.needs, to: EV.needsOut },
  { id: 'need-map', text: 'Map', from: EV.needs, to: EV.needsOut },
  { id: 'need-bulletin', text: 'Avalanche bulletin', from: EV.needs, to: EV.needsOut },
  { id: 'need-call', text: 'Call for help', from: EV.needs, to: EV.needsOut },
  { id: 'name', text: 'SUMMIT', from: EV.nameIn, to: EV.nameOut },
  { id: 'tag', text: 'Talk to the mountain.', from: EV.tagIn, to: EV.tagOut },
  ...SAID.map((s) => ({ id: 'say-' + s.id, text: s.text, from: s.from, to: s.to })),
  { id: 'core', text: 'Fully offline core', from: EV.arch, to: EV.end },
  ...(LONG ? [['e2e', '41.8% → 90.1%'], ['router', '65.4% → 97.6%'], ['controller', '67.0% → 96.8%'], ['emergency', '34.8% → 82.6%'], ['knowledge', '58.9% → 90.6%']].map(([id, text]) => ({ id: 'score-' + id, text, from: EV.scores, to: EV.end })) : []),
  ...(LONG ? [{ id: 'score-legend', text: 'End to end · untrained → fine-tuned', from: EV.scores, to: EV.end }] : []),
  { id: 'endname', text: 'SUMMIT', from: EV.end, to: FRAMES },
  { id: 'nosigneed', text: 'No signal needed.', from: EV.tag, to: FRAMES },
  { id: 'small', text: 'Real map, recorded in a browser.', from: EV.small, to: FRAMES },
  ...(LONG ? [{ id: 'local', text: 'All models and the app run locally on your iPhone.', from: EV.end + 8, to: FRAMES }] : []),
  { id: 'credit', text: 'Map © swisstopo, OpenStreetMap · SLF', from: EV.credit, to: FRAMES },
];
