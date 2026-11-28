// The cue sheet, from the same numbers that drive the picture (tools/mix.py and tools/sync.py read this).
import { FPS, FRAMES, EV, at, to, beat, BEAT } from './timeline.mjs';
export { FPS };
export const FILM_FRAMES = FRAMES, MUSIC_START_S = 0, GAP = 14;
const c = (type, f, label, x = {}) => ({ type, f: Math.round(f), label, ...x });
export const cues = () => [
  ...EV.barsOff.map((f, i) => c('tap', f, `bar ${4 - i} goes`)),
  c('land', EV.noService, 'No Service'),
  c('inhale', EV.contours - 6, 'dot to summit', { to: EV.contours + 26 }),
  c('riser', EV.contours + 30, 'riser to the burst', { to: EV.burst - GAP }),
  c('impact', EV.burst, 'title burst'),
  c('swish', at('fly') - 6, 'phone rises'),
  c('press', EV.press, 'talk button', { take: 0 }),
  c('press', EV.release, 'release', { take: 1 }),
  c('whip', EV.release + 16, 'phone drops, flight starts'),
  c('zoom', beat(20.3), 'over the ridge'),
  c('burst', EV.sweep, 'slope colours'),
  c('whip', EV.card, 'bulletin card', { dir: 'left' }),
  c('swish', to('bulletin') - 2, 'card leaves', { dir: 'right' }),
  c('land', EV.trace, 'search starts'),
  c('patter', EV.lines, 'three lines', { steps: [0, 12, 12] }),
  c('zoom', EV.look + 22, 'dive to the ridge'),
  c('riser', EV.riserFrom, 'riser to red', { to: EV.red - GAP }),
  c('impact', EV.red, 'hero red cut'),
  c('beat', EV.grid, 'heartbeat'),
  c('whip', EV.call + 4, 'to 1414'),
  c('beat', beat(45), 'heartbeat'),
  c('cut', EV.pull, 'out of red'),
  c('impact', EV.mark, 'mark'),
  c('tap', beat(50), 'No signal needed'),
];
export const allCues = cues;
