// The one timeline: capture, picture, sound and checks all read it. 120 BPM, 60 fps: 100 beats (25 bars) = exactly 3000 frames = 50.0 s.
export const FPS = 60;
export const BPM = 120;
export const FRAMES = 3000;
export const BEATS = 100;
export const BEAT = (60 / BPM) * FPS; // 30 frames
export const beat = (n) => Math.round(n * BEAT);

// Shots, in beats. Every change of scene sits on a beat; the big ones on the track's bar hits (16, 28, 40, 56, 72, 80).
export const SHOTS = {
  hook: [0, 16], title: [16, 22], talk: [22, 28], fly: [28, 34], slope: [34, 40], aval: [40, 46], trails: [46, 51],
  ridge: [51, 56], route: [56, 62], look: [62, 66], photo: [66, 72], sos: [72, 78], breath: [78, 80], arch: [80, 90], end: [90, 100],
};
export const ORDER = Object.keys(SHOTS);
export const at = (id) => beat(SHOTS[id][0]);
export const to = (id) => beat(SHOTS[id][1]);
export const len = (id) => to(id) - at(id);

// Events inside shots (film frames).
export const EV = {
  barsOff: [4, 5, 6, 7].map(beat),       // the four bars go, one a beat, last one first
  noService: beat(8),
  needs: beat(7.5),                      // what you need up there: map, bulletin, a call for help
  needsOff: [9, 10, 11].map(beat),       // and each one goes with the signal
  needsOut: beat(13.5),
  button: beat(12.5),                    // the talk button comes up where the bars were
  open: beat(16),                        // it opens onto the mountain
  phoneIn: beat(22),
  press: beat(23),
  words: [24, 25, 26].map(beat),         // Fly / to / Zermatt
  release: beat(27),
  fly: beat(28),
  slope: beat(34),
  aval: beat(40),
  topo: beat(46),
  trailsOn: beat(47),
  ridge: beat(51),
  trace: beat(56),
  lines: beat(59.5),
  go: beat(62),
  ground: beat(63.5),
  photo: beat(66),
  shutter: beat(67.5),
  hazard: beat(69),
  riserFrom: beat(69.5),
  sos: beat(72),
  grid: beat(74),
  call: beat(76),
  breath: beat(78),
  arch: beat(80),
  archCols: [79.6, 79.85, 80.1, 80.35, 80.6].map(beat), // in / router / models / data / out
  archOnline: beat(82),
  archRuns: [82.6, 84.4, 86.2, 88].map(beat),             // a signal through each model
  small: beat(90),
  end: beat(90),
  tag: beat(92),
  credit: beat(91.5),
};

// The spoken lines of the feature roll: what is said, which part of the architecture answers, and how long it shows.
export const SAID = [
  { id: 'fly', text: 'Fly to Zermatt', model: 'Controller', from: beat(23.5), to: beat(40) },
  { id: 'slope', text: 'Steeper than 30°?', model: 'Controller', from: beat(34), to: beat(46) },
  { id: 'aval', text: 'Avalanche danger?', model: 'Knowledge', from: beat(40), to: beat(51) },
  { id: 'trails', text: 'Show trails', model: 'Controller', from: beat(46), to: beat(56) },
  { id: 'ridge', text: 'The Hörnli ridge', model: 'Controller', from: beat(51), to: beat(62) },
  { id: 'route', text: 'Find a route', model: 'Controller', from: beat(56), to: beat(66) },
  { id: 'look', text: 'Let’s go', model: 'Controller', from: beat(62), to: beat(72) },
  { id: 'photo', text: 'Photo check', model: 'Vision', from: beat(66), to: beat(72), camera: true },
  { id: 'sos', text: 'Emergency', model: 'Emergency', from: beat(72), to: beat(78) },
];

// Every caption: text, first and last film frame on screen. tools/check-captions.mjs applies the reading-time rule.
export const CAPTIONS = [
  { id: 'pain', text: '36 rescue patients a day.', from: beat(0) + 6, to: beat(15) },
  { id: 'source', text: 'Rega, 2025', from: beat(0.5), to: beat(15) },
  { id: 'nosig', text: 'No signal.', from: beat(8), to: beat(16) },
  { id: 'need-when', text: 'Exactly when you need', from: EV.needs, to: EV.needsOut },
  { id: 'need-map', text: 'Map', from: EV.needs, to: EV.needsOut },
  { id: 'need-bulletin', text: 'Avalanche bulletin', from: EV.needs, to: EV.needsOut },
  { id: 'need-call', text: 'Call for help', from: EV.needs, to: EV.needsOut },
  { id: 'name', text: 'SUMMIT', from: beat(16.5), to: beat(25.5) },
  { id: 'tag', text: 'Talk to the mountain.', from: beat(17), to: beat(26) },
  ...SAID.map((s) => ({ id: 'say-' + s.id, text: s.text, from: s.from, to: s.to })),
  { id: 'core', text: 'Fully offline core', from: beat(80), to: beat(90) },
  { id: 'endname', text: 'SUMMIT', from: beat(90), to: FRAMES },
  { id: 'nosigneed', text: 'No signal needed.', from: EV.tag, to: FRAMES },
  { id: 'small', text: 'Real app and map. Scripted voice and answers.', from: EV.small, to: FRAMES },
  { id: 'credit', text: 'Map © swisstopo, OpenStreetMap · SLF', from: EV.credit, to: FRAMES },
];
