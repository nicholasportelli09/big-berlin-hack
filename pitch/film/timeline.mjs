// The one timeline: capture, picture, sound and checks all read it. 128 BPM, 60 fps: 64 beats = exactly 1800 frames.
export const FPS = 60;
export const BPM = 128;
export const FRAMES = 1800;
export const BEAT = (60 / BPM) * FPS; // 28.125 frames
export const beat = (n) => Math.round(n * BEAT);

// Shots, in beats. Every cut is on a beat or a half beat; the big ones sit on the track's bar hits (8, 12, 16, 40, 48, 56).
export const SHOTS = {
  hook: [0, 8], title: [8, 12], talk: [12, 16], fly: [16, 19], slope: [19, 22], aval: [22, 25], trails: [25, 27.5],
  ridge: [27.5, 30], route: [30, 33], look: [33, 35], photo: [35, 40], sos: [40, 46], breath: [46, 48], arch: [48, 56], end: [56, 64],
};
export const ORDER = Object.keys(SHOTS);
export const at = (id) => beat(SHOTS[id][0]);
export const to = (id) => beat(SHOTS[id][1]);
export const len = (id) => to(id) - at(id);

// Events inside shots (film frames).
export const EV = {
  barsOff: [0.75, 1.25, 1.75, 2.25].map(beat), // the four bars go, last one first
  noService: beat(2.75),
  button: beat(5.5),                     // the talk button comes up where the bars were
  open: beat(8),                         // it opens onto the mountain
  phoneIn: beat(12),
  press: beat(12.5),
  words: [13.5, 14, 14.5].map(beat), // Fly / to / Zermatt
  release: beat(15.5),
  fly: beat(16),
  slope: beat(19),
  aval: beat(22),
  topo: beat(25),
  trailsOn: beat(25.6),
  ridge: beat(27.5),
  trace: beat(30),
  lines: beat(32),
  go: beat(33),
  ground: beat(34),
  photo: beat(35),
  shutter: beat(35.75),
  hazard: beat(36.5),
  around: beat(38.5),
  riserFrom: beat(37.5),
  hush: beat(39.6),
  sos: beat(40),
  grid: beat(42),
  call: beat(44),
  breath: beat(46),
  arch: beat(48),
  archCols: [47.6, 47.85, 48.1, 48.35, 48.6].map(beat), // in / router / models / data / out
  archFlow: beat(51),                    // the signal runs: on 51, 52.25, 53.5 and 54.75
  archOnline: beat(50.5),
  end: beat(56),
  tag: beat(57),
};

// The spoken lines of the feature roll: what is said, which part of the architecture answers, and how long it shows.
export const SAID = [
  { id: 'fly', text: 'Fly to Zermatt', model: 'Controller', from: beat(13), to: beat(22) },
  { id: 'slope', text: 'Steeper than 30°?', model: 'Controller', from: beat(19), to: beat(25) },
  { id: 'aval', text: 'Avalanche risk?', model: 'Knowledge', from: beat(22), to: beat(27.5) },
  { id: 'trails', text: 'Show trails', model: 'Controller', from: beat(25), to: beat(30) },
  { id: 'ridge', text: 'The Hörnli ridge', model: 'Controller', from: beat(27.5), to: beat(33) },
  { id: 'route', text: 'Find a route', model: 'Controller', from: beat(30), to: beat(35) },
  { id: 'look', text: 'Let’s go', model: 'Controller', from: beat(33), to: beat(40) },
  { id: 'photo', text: 'Photo check', model: 'Vision', from: beat(35), to: beat(40), camera: true },
  { id: 'sos', text: 'Emergency', model: 'Emergency', from: beat(40), to: beat(46) },
];

// Every caption: text, first and last film frame on screen. tools/check-captions.mjs applies the reading-time rule.
export const CAPTIONS = [
  { id: 'pain', text: '36 rescue patients a day.', from: beat(0) + 6, to: beat(7.5) },
  { id: 'nosig', text: 'No signal.', from: beat(3.25), to: beat(8) },
  { id: 'source', text: 'Rega, 2025', from: beat(0.5), to: beat(7.5) },
  { id: 'name', text: 'SUMMIT', from: beat(8.5), to: beat(14.5) },
  { id: 'tag', text: 'Talk to the mountain.', from: beat(8.5), to: beat(15) },
  ...SAID.map((s) => ({ id: 'say-' + s.id, text: s.text, from: s.from, to: s.to })),
  { id: 'core', text: 'Fully offline core', from: beat(48), to: beat(56) },
  { id: 'endname', text: 'SUMMIT', from: beat(56), to: 1800 },
  { id: 'nosigneed', text: 'No signal needed.', from: beat(57), to: 1800 },
  { id: 'small', text: 'Real app and map. Scripted voice and answers.', from: beat(54), to: 1800 },
  { id: 'credit', text: 'Map © swisstopo, OpenStreetMap · SLF', from: beat(55.5), to: 1800 },
];
