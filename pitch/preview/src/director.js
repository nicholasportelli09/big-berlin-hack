// The scripted pitch sequence. Every step: voice in -> tool call (the exact label from our dataset) -> map reacts.
import * as ui from './ui.js';

const CHAPTERS = ['Intro', 'Slopes', 'Fly to', 'Avalanche', 'Rescue', 'Results'];
const SPOKEN = { N: 'north', NE: 'north-east', E: 'east', SE: 'south-east', S: 'south', SW: 'south-west', W: 'west', NW: 'north-west' };
const TAU = Math.PI * 2;
class Abort extends Error {}
const easeInOut = (t) => (t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

export function createDirector(ctx) {
  const { rig, terrain, beam, labels, data } = ctx;
  const U = terrain.uniforms;
  let simT = 0, paused = false, runId = 0, step = 0, drift = 0.02;
  const tweens = new Set();

  // ---- tweening on the director's own clock (stops while paused, aborts when the chapter changes) ----
  function tween(obj, to, dur, onUpdate) {
    const id = runId;
    return new Promise((res, rej) => {
      const from = {};
      for (const k in to) from[k] = obj[k];
      tweens.add({ obj, from, to, t0: simT, dur, onUpdate, res, rej, id });
    });
  }
  const wait = (sec) => tween({}, {}, sec);
  const par = (...ps) => Promise.all(ps);

  function flyTo(p, o) {
    const s = { ...rig };
    const daz = ((((o.az - s.az + Math.PI) % TAU) + TAU) % TAU) - Math.PI;
    const bump = o.bump ?? Math.min(900, Math.hypot(p.x - s.tx, p.z - s.tz) * 0.45);
    return tween({ k: 0 }, { k: 1 }, o.dur ?? 3, (e) => {
      rig.tx = s.tx + (p.x - s.tx) * e; rig.ty = s.ty + (p.y - s.ty) * e; rig.tz = s.tz + (p.z - s.tz) * e;
      rig.dist = s.dist + (o.dist - s.dist) * e + bump * Math.sin(Math.PI * e);
      rig.az = s.az + daz * e; rig.pol = s.pol + (o.pol - s.pol) * e;
    });
  }
  const snap = (p, o) => Object.assign(rig, { tx: p.x, ty: p.y, tz: p.z, dist: o.dist, az: o.az, pol: o.pol });

  // ---- places and camera presets ----
  const at = (name) => labels.find((l) => l.name === name).pos;
  const hut = at('Hörnli hut'), peak = at('Matterhorn'), gorner = at('Gornergrat');
  const center = peak.clone().lerp(gorner, 0.5).setY(200);
  const SHOTS = {
    start: [center, { dist: 4700, az: 1.55, pol: 0.5 }],
    over: [center, { dist: 2700, az: 2.35, pol: 1.08 }],
    hut: [hut, { dist: 620, az: 2.25, pol: 1.2 }],
  };
  const hutP = data.places.find((p) => p.name === 'Hörnli hut'), peakP = data.places.find((p) => p.name === 'Matterhorn');
  const sosLL = { lat: hutP.lat + (peakP.lat - hutP.lat) * 0.3, lon: hutP.lon + (peakP.lon - hutP.lon) * 0.3 };
  const sos = terrain.toWorld(sosLL.lat, sosLL.lon);
  SHOTS.sos = [sos, { dist: 520, az: 2.7, pol: 1.02 }];

  const slf = data.slf;
  const lvl = ui.fillAvalanche(slf);
  ui.fillResults(data.results);
  ui.setFooter(slf);
  const until = new Date(slf.valid_to).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Zurich' });
  const aspects = ['W', 'NW', 'N', 'NE', 'E', 'SE', 'S', 'SW'].filter((d) => slf.aspects.includes(d)).map((d) => SPOKEN[d]);
  const problems = slf.problems.map((p) => p.replace(/_/g, ' ').replace('layers', 'layer'));
  const avalReply = `${lvl.name}, level ${lvl.num}${lvl.sub === '−' ? ' minus' : ''}. ${cap(problems.join(' and a '))} on `
    + `${aspects.slice(0, -1).join(', ')} and ${aspects.at(-1)} facing slopes above ${slf.lower_m} metres. Bulletin valid until ${until}.`;

  // ---- voice helpers ----
  async function hear(text, sos = false) {
    ui.setSos(sos);
    ui.show('call', false); ui.show('reply', false);
    const words = ui.setTranscript(text);
    ui.setVoice('listening', sos ? 'Emergency' : 'Listening');
    ui.show('voice');
    await wait(0.5);
    for (const w of words) { w.classList.add('in'); await wait(Math.max(0.2, w.textContent.length * 0.055)); }
    await wait(0.35);
    ui.setVoice('thinking', 'Understanding on device');
    await wait(0.65);
  }
  async function call(name, args) {
    ui.setCall(name, args);
    ui.show('call');
    ui.setVoice('idle', 'Heard');
    await wait(0.35);
  }
  const say = (text) => { ui.setReply(text); ui.show('reply'); };
  const hot = (name) => labels.forEach((l) => l.el.classList.toggle('hot', l.name === name));
  const labelsOn = (on) => labels.forEach((l) => { l.on = on; });

  // ---- state at the END of each chapter, so any chapter can be entered directly ----
  function setState(k, moveCamera) {
    U.uReveal.value = k >= 0 ? 9999 : 0; U.uRevealC.value.set(peak.x, peak.z);
    U.uSlope.value = k >= 1 && k < 3 ? 1 : 0; U.uSlopeR.value = 9999;
    U.uAval.value = k >= 3 ? (k >= 4 ? 0.3 : 1) : 0; U.uAvalR.value = 9999;
    U.uBeaconOn.value = k >= 4 ? 1 : 0; beam.material.uniforms.uOn.value = k >= 4 ? 1 : 0;
    U.uBeacon.value.copy(sos); beam.position.copy(sos);
    ui.show('hero', false); ui.show('results', false); ui.animateBars(false);
    ui.show('voice', false); ui.show('call', false); ui.show('reply', false);
    ui.show('card-aval', false); ui.show('card-sos', k >= 4);
    ui.show('legend', k >= 1 && k < 3);
    labelsOn(k >= 0); hot(k >= 2 && k < 4 ? 'Hörnli hut' : null);
    if (k >= 4) fillRescue();
    if (moveCamera) snap(...(k < 0 ? SHOTS.start : k < 2 ? SHOTS.over : k < 4 ? SHOTS.hut : SHOTS.sos));
  }
  function fillRescue() {
    const [e, n] = ctx.lv95(sosLL.lat, sosLL.lon);
    ui.fillRescue({ incident: 'Fall', casualties: '1 person', group: '2 people', injury: 'Leg', conscious: 'Yes',
      lat: sosLL.lat, lon: sosLL.lon, e, n, elev: sos.y * ctx.UNIT / ctx.EXAG + ctx.BASE,
      time: new Date().toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }) });
  }

  const STEPS = [
    async () => { // intro: contour hologram, imagery sweeps out from the Matterhorn
      drift = 0.035;
      ui.show('hero');
      const cam = flyTo(SHOTS.over[0], { ...SHOTS.over[1], dur: 8, bump: 0 });
      cam.catch(() => {});
      await wait(1.4);
      await tween(U.uReveal, { value: 2500 }, 5.2);
      U.uReveal.value = 9999;
      labelsOn(true);
      ui.show('hero', false);
      await cam;
      await wait(0.8);
    },
    async () => { // set_layer slope
      drift = 0.02;
      await hear('Show me the slopes steeper than thirty degrees');
      await call('set_layer', { layer: 'slope', visible: true });
      U.uSlopeC.value.set(rig.tx, rig.tz); U.uSlopeR.value = 0; U.uSlope.value = 1;
      ui.show('legend');
      await tween(U.uSlopeR, { value: 3200 }, 3.2);
      U.uSlopeR.value = 9999;
      await wait(1.6);
    },
    async () => { // fly_to Hörnli hut
      await hear('Fly to the Hörnli hut');
      await call('fly_to', { place: 'Hörnli hut' });
      hot('Hörnli hut');
      drift = 0.012;
      await flyTo(SHOTS.hut[0], { ...SHOTS.hut[1], dur: 4 });
      await wait(1.6);
    },
    async () => { // get_avalanche_forecast
      await hear("What's the avalanche danger here?");
      await call('get_avalanche_forecast', { place: 'my_position' });
      ui.show('card-aval'); ui.show('legend', false);
      U.uAvalC.value.set(hut.x, hut.z); U.uAvalR.value = 0; U.uAval.value = 1;
      say(avalReply);
      await par(
        tween(U.uSlope, { value: 0 }, 1.2),
        tween(U.uAvalR, { value: 2600 }, 3.4),
        tween(rig, { dist: 1150, pol: 1.08 }, 5),
      );
      U.uAvalR.value = 9999;
      await wait(3.6);
    },
    async () => { // create_emergency_report
      ui.show('card-aval', false); hot(null);
      await hear("Emergency. My friend fell, he's conscious but his leg is broken, there are two of us", true);
      await call('create_emergency_report', { incident_type: 'fall', casualties: 1, group_size: 2, injury: 'leg', conscious: true });
      fillRescue();
      drift = 0.03;
      await par(
        flyTo(SHOTS.sos[0], { ...SHOTS.sos[1], dur: 2.6 }),
        tween(U.uAval, { value: 0.3 }, 1.5),
        tween(U.uBeaconOn, { value: 1 }, 1),
        tween(beam.material.uniforms.uOn, { value: 1 }, 1.4),
      );
      ui.show('card-sos');
      say('Rescue report ready, with your position. Call 1414 now. If you cannot, it goes out by SMS the moment there is signal.');
      await wait(6.5);
    },
    async () => { // results slide over the overview
      ui.show('card-sos', false); ui.show('reply', false); ui.show('call', false); ui.show('voice', false); ui.setSos(false);
      drift = 0.05;
      await flyTo(SHOTS.over[0], { dist: 3300, az: rig.az + 0.5, pol: 0.92, dur: 3 });
      ui.show('results');
      await wait(0.4);
      ui.animateBars(true);
      await wait(11);
    },
  ];

  async function run(n, jump = false) {
    const id = ++runId;
    step = n;
    chapters.setCurrent(n);
    setState(n - 1, jump || n === 0);
    try {
      await STEPS[n]();
      if (id === runId) run((n + 1) % STEPS.length);
    } catch (e) {
      if (!(e instanceof Abort)) console.error(e);
    }
  }

  const chapters = ui.makeChapters(CHAPTERS, (i) => run(i, true), () => setPaused(!paused));
  const setPaused = (p) => { paused = p; chapters.setPaused(p); };
  setPaused(false);
  window.addEventListener('keydown', (e) => {
    if (e.code === 'Space') { e.preventDefault(); setPaused(!paused); }
    else if (e.code === 'ArrowRight') run((step + 1) % STEPS.length, true);
    else if (e.code === 'ArrowLeft') run((step + STEPS.length - 1) % STEPS.length, true);
    else if (/^Digit[1-6]$/.test(e.code)) run(Number(e.code.slice(5)) - 1, true);
  });

  function tick(dt) {
    if (!paused) simT += dt;
    if (!paused && !ctx.userBusy()) rig.az += drift * dt;
    for (const tw of tweens) {
      if (tw.id !== runId) { tweens.delete(tw); tw.rej(new Abort()); continue; }
      const p = tw.dur > 0 ? Math.min(1, (simT - tw.t0) / tw.dur) : 1;
      const e = easeInOut(p);
      for (const k in tw.to) tw.obj[k] = tw.from[k] + (tw.to[k] - tw.from[k]) * e;
      tw.onUpdate?.(e);
      if (p >= 1) { tweens.delete(tw); tw.res(); }
    }
  }
  return { run, tick };
}

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
