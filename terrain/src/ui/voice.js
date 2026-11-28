// Push-to-talk: the listening screen, the waveform, and (in a desktop browser) a scripted stand-in for the models.
// In the iOS app Swift owns the microphone: the page posts { type: 'talk', state: 'start' | 'end' } and Swift
// answers with summit.voice({ state, transcript, level }) and then the tool calls through summit.apply().
import { icon } from './icons.js';

const $ = (id) => document.getElementById(id);

// Scripted commands for the browser, in the tool-call format the specialists are trained on (CONTRACT section 1).
const call = (name, args) => ({ name, arguments: args });
export const DEMO = [
  { say: 'Where is it steeper than thirty degrees?', cmds: [call('set_layer', { layer: 'slope', visible: true })] },
  { say: 'What is the avalanche danger here?', cmds: [call('set_layer', { layer: 'slope', visible: false }), call('set_layer', { layer: 'avalanche', visible: true }), call('get_avalanche_forecast', { place: 'my_position' })] },
  { say: 'Find a route to the Gandegg hut', cmds: [call('set_layer', { layer: 'avalanche', visible: false }), call('trace_route', { to: 'Gandegg hut' })] },
  { say: 'Option two', cmds: [call('ui_action', { action: 'select_route', option: 2 })] },
  { say: 'Not that way. Go through Trockener Steg, nothing steeper than twenty-five degrees.', cmds: [call('trace_route', { to: 'Gandegg hut', via: 'Trockener Steg', max_slope_deg: 25 })] },
  { say: 'Let’s go', cmds: [call('ui_action', { action: 'start_route' })] },
  { say: 'Look around', cmds: [call('ui_action', { action: 'look_around' })] },
  { say: 'Back to the map', cmds: [call('ui_action', { action: 'map_view' })] },
  { say: 'Fly to the Matterhorn', cmds: [call('fly_to', { place: 'Matterhorn' })] },
  { say: 'North up', cmds: [call('ui_action', { action: 'north_up' })] },
  { say: 'Show the trails on the topo map', cmds: [call('set_layer', { layer: 'topo', visible: true }), call('set_layer', { layer: 'routes', visible: true })] },
  { say: 'Emergency. My friend fell, his leg is broken, he is conscious. There are two of us.', cmds: [call('create_emergency_report', { incident_type: 'fall', casualties: 1, group_size: 2, injury: 'leg', conscious: true })] },
];

// On the emergency and camera screens the talk button stays, and the scripted voice presses their buttons.
const action = (say, name) => ({ say, cmds: [call('ui_action', { action: name })] });
const SCREEN_DEMO = {
  emergency: [action('Read the report aloud', 'read_report'), action('Close', 'close')],
  camera: [action('Take the photo', 'take_photo'), action('Close', 'close')],
};

export function makeVoice({ native, post, run, reduced }) {
  const body = document.body;
  const talk = $('talk');
  const wave = $('wave');
  const ctx = wave.getContext('2d');
  talk.innerHTML = icon.mic;
  let level = 0.5;
  let demo = 0;
  let screenStep = {};
  let script = null;
  let timer = null;
  let raf = 0;
  let pressedAt = 0;
  let latched = false;
  const api = { said: '' };

  const setState = (s, label) => {
    body.dataset.voice = s;
    $('listen-state').textContent = label || { listening: 'Listening', thinking: 'Working on it' }[s] || '';
    talk.setAttribute('aria-pressed', String(s === 'listening'));
    if (s === 'listening') startWave();
    else cancelAnimationFrame(raf);
  };

  const setTranscript = (text, rest = '') => {
    $('transcript').innerHTML = `${escape(text)}<span class="dim">${escape(rest)}</span>`;
    api.said = text;
  };

  // ---- waveform: 44 bars, cheap 2D canvas, only runs while listening ----
  const bars = new Float32Array(44);
  function drawWave(t) {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = wave.clientWidth;
    const h = wave.clientHeight;
    if (wave.width !== w * dpr) { wave.width = w * dpr; wave.height = h * dpr; }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = '#ff5a1f';
    const step = w / bars.length;
    for (let i = 0; i < bars.length; i++) {
      const centre = 1 - Math.abs(i / (bars.length - 1) - 0.5) * 1.3;
      const target = reduced() ? centre * (0.25 + 0.6 * Math.abs(Math.sin(i * 1.7) * Math.sin(i * 0.6 + 1))) : level * centre * (0.25 + 0.75 * Math.abs(Math.sin(t / 130 + i * 1.7) * Math.sin(t / 310 + i * 0.6)));
      bars[i] += (target - bars[i]) * (reduced() ? 1 : 0.3);
      const bh = Math.max(3, bars[i] * h);
      ctx.fillRect(i * step + step * 0.25, (h - bh) / 2, step * 0.5, bh);
    }
  }
  function startWave() {
    cancelAnimationFrame(raf);
    const loop = (t) => {
      drawWave(t);
      if (!reduced()) raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
  }

  // ---- start / stop ----
  function start() {
    if (body.dataset.voice === 'listening') return;
    setTranscript('');
    setState('listening');
    post({ type: 'talk', state: 'start' });
    if (native) return;
    // Browser: "hear" the next scripted command, word by word.
    const here = SCREEN_DEMO[body.dataset.mode];
    if (here) { script = here[(screenStep[body.dataset.mode] = (screenStep[body.dataset.mode] ?? -1) + 1) % here.length]; }
    else { script = DEMO[demo++ % DEMO.length]; screenStep = {}; }
    const words = script.say.split(' ');
    let n = 0;
    clearInterval(timer);
    timer = setInterval(() => {
      n++;
      level = 0.5 + Math.random() * 0.5;
      setTranscript(words.slice(0, n).join(' '), n < words.length ? ' …' : '');
      if (n >= words.length) clearInterval(timer);
    }, reduced() ? 1 : 170);
  }

  async function stop() {
    if (body.dataset.voice !== 'listening') return;
    clearInterval(timer);
    post({ type: 'talk', state: 'end' });
    if (native) { setState('thinking'); return; }
    setTranscript(script.say);
    setState('thinking');
    await new Promise((r) => setTimeout(r, reduced() ? 1 : 520));
    await run(script.cmds, script.say);
  }

  // Hold to talk; a short tap latches (easier with gloves): tap once to start, tap again to send.
  talk.addEventListener('pointerdown', (e) => {
    e.preventDefault();
    talk.setPointerCapture(e.pointerId);
    pressedAt = performance.now();
    if (latched) return;
    start();
  });
  const release = () => {
    if (!pressedAt) return;
    const held = performance.now() - pressedAt;
    pressedAt = 0;
    if (latched) { latched = false; stop(); return; }
    if (held < 350) { latched = true; $('listen').querySelector('.foot span').textContent = 'Tap again to send'; return; }
    stop();
  };
  talk.addEventListener('pointerup', release);
  talk.addEventListener('pointercancel', release);
  talk.addEventListener('contextmenu', (e) => e.preventDefault());

  // Swift (or the simulator) drives the screen: summit.voice({ state: 'listening'|'thinking'|'speaking'|'idle', transcript?, level? })
  api.set = ({ state, transcript, level: lv } = {}) => {
    if (lv != null) level = Math.max(0.05, Math.min(1, lv));
    if (transcript != null) setTranscript(transcript);
    if (state) {
      if (state === 'listening') $('listen').querySelector('.foot span').textContent = 'Release to send';
      setState(state);
    }
    return { ok: true };
  };
  api.idle = () => { latched = false; setState('idle'); };
  api.fake = (text, done = false) => { setTranscript(text, done ? '' : ' …'); setState('listening'); };
  return api;
}

const escape = (s) => String(s).replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
