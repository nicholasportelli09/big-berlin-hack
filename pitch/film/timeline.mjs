// The one timeline: capture, picture, sound and checks all read it. 112 BPM, 60 fps: 56 beats = exactly 1800 frames.
export const FPS = 60;
export const BPM = 112;
export const FRAMES = 1800;
export const BEAT = (60 / BPM) * FPS; // 32.142857 frames
export const beat = (n) => Math.round(n * BEAT);

// Shots, in beats. Every cut is on a beat.
export const SHOTS = {
  signal: [0, 8], title: [8, 15], fly: [15, 22], slope: [22, 27], bulletin: [27, 32], route: [32, 41], red: [41, 47], end: [47, 56],
};
export const at = (id) => beat(SHOTS[id][0]);
export const to = (id) => beat(SHOTS[id][1]);
export const len = (id) => to(id) - at(id);

// Events inside shots (film frames).
export const EV = {
  barsOff: [1.25, 1.75, 2.25, 2.75].map(beat), // the four bars go, last one first
  noService: beat(3.25),
  contours: beat(6.5),   // the lines start to draw from the summit
  burst: beat(9),        // the photo bursts in
  press: beat(15.5),     // thumb down on the talk button
  words: [16, 16.5, 17, 17.5, 18].map(beat), // Fly / to / the / Hörnli / hut
  release: beat(18.5),   // and the flight begins
  hut: beat(21),
  sweep: beat(22),
  card: beat(27),
  trace: beat(32),
  lines: beat(35.5),
  look: beat(37.5),      // the dive starts
  ground: beat(38.5),
  riserFrom: beat(38.5),
  hush: beat(40.5),
  red: beat(41),
  grid: beat(42),
  call: beat(43),
  pull: beat(47),
  phone: beat(49.5),
  mark: beat(49),
};

// Every caption: text, first and last film frame on screen. tools/check.mjs applies the reading-time rule.
export const CAPTIONS = [
  { id: 'pain', text: '36 rescue patients a day.', from: beat(0) + 6, to: beat(7) },
  { id: 'nosig', text: 'No signal.', from: beat(3.25), to: beat(7.5) },
  { id: 'source', text: 'Rega, 2025', from: beat(1), to: beat(7) },
  { id: 'name', text: 'SUMMIT', from: beat(9), to: beat(15) },
  { id: 'tag', text: 'Talk to the mountain.', from: beat(9.5), to: beat(15) },
  { id: 'say-fly', text: 'Fly to the Hörnli hut', from: beat(16), to: beat(22) },
  { id: 'say-slope', text: 'Steeper than 30°?', from: beat(22), to: beat(27) },
  { id: 'say-aval', text: 'Avalanche danger?', from: beat(27), to: beat(32) },
  { id: 'say-route', text: 'Find a route', from: beat(32), to: beat(37.5) },
  { id: 'emergency', text: 'Emergency.', from: beat(41), to: beat(47) },
  { id: 'endname', text: 'SUMMIT', from: beat(49), to: 1800 },
  { id: 'nosigneed', text: 'No signal needed.', from: beat(50), to: 1800 },
  { id: 'small', text: 'Real app and map. Scripted voice and answers.', from: beat(47) + 10, to: 1800 },
  { id: 'credit', text: 'Map © swisstopo, OpenStreetMap · SLF', from: beat(48), to: 1800 },
];
