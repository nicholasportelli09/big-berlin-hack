// The cue sheet, from the same numbers that drive the picture (tools/mix.py and tools/sync.py read this).
// The music carries the film: at most one effect per event on screen, each set below the music (MIX_FX_DB in render.sh).
import { CUT, FPS, FRAMES, EV } from './timeline.mjs';
export { FPS };
export const FILM_FRAMES = FRAMES, MUSIC_START_S = 0, GAP = 8;
const c = (type, f, label, x = {}) => ({ type, f: Math.round(f), label, ...x });
export const cues = () => [
  c('land', 1, '36'),
  ...EV.barsOff.map((f, i) => c('tap', f, `bar ${4 - i} goes`)),
  c('land', EV.noService, 'No signal'),
  ...EV.needsOff.map((f, i) => c('tap', f, ['map goes', 'bulletin goes', 'call for help goes'][i])),
  c('swish', EV.button, 'talk button comes up'),
  c('riser', EV.button + 26, 'riser to the opening', { to: EV.open - GAP }),
  c('impact', EV.open, 'title opens onto the mountain'),
  c('swish', EV.phoneIn + 2, 'phone rises'),
  c('press', EV.press, 'talk button', { take: 0 }),
  c('press', EV.release, 'release', { take: 1 }),
  c('whip', EV.fly, 'flight starts'),
  c('burst', EV.slope, 'slope scan'),
  c('swish', EV.aval, 'avalanche ring', { dir: 'left' }),
  c('swish', EV.topo, 'topo map', { dir: 'right' }),
  c('land', EV.trailsOn, 'trails'),
  c('swish', EV.ridge, 'to the ridge', { dir: 'left' }),
  c('burst', EV.trace, 'route search floods'),
  c('patter', EV.lines, 'three lines', { steps: [0, 8, 8] }),
  c('zoom', EV.go + 8, 'dive to the line'),
  c('swish', EV.photo, 'camera opens', { dir: 'right' }),
  c('press', EV.shutter, 'shutter', { take: 0 }),
  c('land', EV.hazard + 6, 'hazard marked'),
  c('riser', EV.riserFrom, 'riser to red', { to: EV.sos - GAP }),
  c('impact', EV.sos, 'hero red spreads from SOS'),
  c('beat', EV.grid, 'heartbeat, position'),
  c('beat', EV.call, 'heartbeat, numbers'),
  c('inhale', EV.breath + 12, 'phone turns', { to: EV.arch - GAP }),
  c('impact', EV.arch, 'hero stack lands'),
  ...(CUT === 50 ? [c('land', EV.archOnline + 2, 'online extras')] : []),
  ...EV.archRuns.map((f, i) => c(i ? 'swish' : 'whip', f + 2, `signal ${i + 1}`, { dir: 'right' })),
  c('swish', EV.end, 'phone turns back', { dir: 'right' }),
  c('land', EV.tag + 4, 'No signal needed'),
];
export const allCues = cues;
