import React from "react";
import { AbsoluteFill, Audio, Img, staticFile, useCurrentFrame } from "remotion";
import { BEAT, CUT, EV, FRAMES, K, SAID, beat } from "../timeline.mjs";
import { C, Caps, FOOT, Icon, IconName, MONO, Phone, Rise, SANS, SHADOW, SHINE, TalkButton, Wordmark, clamp, ease, easeIn, glass, inOut, keys, lerp, pad, prog } from "./kit";
import { Arch } from "./Arch";

/** The wide take: the real map, drawn by the page, with the film's camera. */
const WIDE0 = EV.open - 14, WIDE1 = EV.sos + 23;
const Wide: React.FC<{ f: number; style?: React.CSSProperties }> = ({ f, style }) => <Img src={`${FOOT}wide-${CUT}/${pad(clamp(f, WIDE0, WIDE1))}.jpg`} style={{ position: "absolute", width: 1920, height: 1080, ...style }} />;
/** The phone take: the page as the app shows it, with its own interface and camera. */
const phoneFrame = (f: number) => (f >= EV.end - 15 ? Math.min(f, FRAMES - 1) : clamp(f, EV.phoneIn - 20, EV.arch + 11));
const PHONE = `${FOOT}phone-${CUT}/`;
/** iOS draws these, not Summit: time, airplane mode, battery and the island. Light or dark with the screen under them. */
const PLANE = "M21.5 15.4v-1.9l-7.7-4.8V3.4c0-.8-.7-1.4-1.5-1.4s-1.5.6-1.5 1.4v5.3l-7.7 4.8v1.9l7.7-2.4v5.2l-2 1.5v1.5l3.5-1 3.5 1v-1.5l-2-1.5V13l7.7 2.4z";
const DARK: [number, number][] = [[EV.press + 4, EV.fly + 8], [EV.photo + 6, EV.end]];
export const Screen: React.FC<{ f: number; w: number; hold?: number }> = ({ f, w, hold }) => {
  const k = w / 402, g = hold ?? phoneFrame(f), white = DARK.some(([a, b]) => f >= a && f < b), ink = white ? "#fff" : C.ink;
  return (
    <>
      <Img src={`${PHONE}${pad(g)}.jpg`} style={{ position: "absolute", left: 0, top: 0, width: w, height: 874 * k }} />
      <div style={{ position: "absolute", left: 0, top: 0, width: 402, height: 60, transform: `scale(${k})`, transformOrigin: "0 0", fontFamily: SANS, color: ink }}>
        <div style={{ position: "absolute", left: 52, top: 20, fontSize: 16.5, fontWeight: 600, letterSpacing: 0 }}>9:41</div>
        <div style={{ position: "absolute", left: 138, top: 11, width: 126, height: 37, borderRadius: 19, background: "#000" }} />
        <svg viewBox="0 0 24 24" style={{ position: "absolute", left: 296, top: 21, width: 19, height: 19, transform: "rotate(90deg)" }}><path d={PLANE} fill={ink} /></svg>
        <div style={{ position: "absolute", left: 326, top: 22.5, width: 25, height: 12.5, borderRadius: 4, border: `1px solid ${white ? "rgba(255,255,255,.45)" : "rgba(10,10,11,.4)"}` }}><div style={{ position: "absolute", inset: 1.5, borderRadius: 2, background: ink }} /></div>
        <div style={{ position: "absolute", left: 352.5, top: 27, width: 1.6, height: 4.5, borderRadius: 1, background: white ? "rgba(255,255,255,.45)" : "rgba(10,10,11,.4)" }} />
      </div>
    </>
  );
};

/** Where the phone stands (centre and screen width) until the architecture shot takes it over. */
const HERO = { x: 1420, y: 540, w: 470 }, DOCK = { x: 1560, y: 540, w: 452 }, SIDE = { x: 1650, y: 540, w: 372 }, NEAR = { x: 1390, y: 540, w: 470 }, MID = { x: 1010, y: 540, w: 400 };
const mixPose = (a: { x: number; y: number; w: number }, b: { x: number; y: number; w: number }, t: number) => ({ x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t), w: lerp(a.w, b.w, t) });
const pose = (f: number) => {
  const up = ease(prog(f, EV.phoneIn, EV.phoneIn + 30));
  let p = mixPose(HERO, DOCK, inOut(prog(f, EV.release + 4, EV.fly + 22)));  // back to the side when the flight starts
  p = mixPose(p, SIDE, inOut(prog(f, EV.go, EV.ground + 6)));                 // out of the way of the ground view
  p = mixPose(p, NEAR, inOut(prog(f, EV.photo - 2, EV.photo + 24)));           // forward for the photo check
  p = mixPose(p, MID, inOut(prog(f, EV.sos - 2, EV.sos + 22)));                // to the middle for the report
  return { ...p, y: p.y + (1 - up) * 1150 };
};
/** In the emergency the phone keeps coming closer, with a small pulse on each heartbeat; it is back at rest when the architecture shot takes it. */
const sosPush = (f: number) => (f < EV.sos ? 0 : (0.03 * prog(f, EV.sos + 10, EV.breath - 16) + [EV.grid, EV.call].reduce((v, b) => v + (f >= b ? 0.012 * Math.exp(-(f - b) / 9) : 0), 0)) * (1 - inOut(prog(f, EV.breath - 16, EV.breath))));
const Device: React.FC<{ f: number }> = ({ f }) => {
  if (f < EV.phoneIn || f >= EV.breath) return null;
  const p = pose(f), k = p.w / 402, edge = 10.7 * k;
  // a small nod each time a new line is said
  const nod = SAID.reduce((v, s) => v + (f >= s.from ? 0.012 * Math.exp(-(f - s.from) / 7) : 0), 0) + sosPush(f);
  return (
    <div style={{ position: "absolute", left: p.x - p.w / 2 - edge, top: p.y - (874 * k) / 2 - edge, transform: `scale(${1 + nod})` }}>
      <Phone w={p.w}><Screen f={f} w={p.w} /></Phone>
    </div>
  );
};

/** The four specialised models, with the product's own icons. */
const MODEL: Record<string, IconName> = { Controller: "nav", Knowledge: "layers", Vision: "eye", Emergency: "warn" };
/** What was said, and which model took it: one glass pill per line, the newest at the bottom. */
const Pills: React.FC<{ f: number }> = ({ f }) => (
  <>
    {SAID.map((s, i) => {
      if (f < s.from || f >= s.to) return null;
      const t = f - s.from, go = easeIn(prog(f, s.to - 8, s.to));
      // each newer line pushes this one up
      const up = SAID.slice(i + 1).reduce((v, n) => v + ease(prog(f, n.from, n.from + 16)), 0);
      const fly = s.id === "fly", routed = fly ? EV.release + 6 : s.from + 10, r = ease(prog(f, routed, routed + 14));
      const on = fly ? f >= EV.press && f < EV.release : t < 14;
      const sos = s.id === "sos";
      const x = 150, y = 1080 - 64 - 92 - up * 104, old = clamp(up);
      const fresh = prog(f, routed + 26, routed + 44);
      return (
        <div key={s.id} style={{ position: "absolute", left: x, top: y, height: 92, display: "flex", alignItems: "center", gap: 18, padding: "0 20px 0 18px", borderRadius: 46, ...glass("strong"), transformOrigin: "0 50%", transform: `translateY(${(1 - ease(prog(t, 3, 19))) * 70 - go * 30}px) scale(${lerp(1, 0.74, old)})`, opacity: clamp((t - 3) / 5) * (1 - go), fontFamily: SANS }}>
          {s.camera ? <div style={{ width: 56, height: 56, borderRadius: 28, display: "grid", placeItems: "center", background: on ? C.orange : C.white, border: `1.5px solid ${C.orange}`, color: on ? "#fff" : C.orange }}><Icon name="camera" size={26} /></div> : <TalkButton size={56} on={on} t={fly ? f - EV.press : t} blur={false} style={{ background: on ? C.orange : C.white }} />}
          <span style={{ fontSize: 40, fontWeight: 400, color: old > 0.5 ? C.ink2 : C.ink, whiteSpace: "pre" }}>
            {s.camera ? s.text : <>“{fly ? s.text.split(" ").map((w, j, all) => <span key={j} style={{ opacity: f >= EV.words[j] ? 1 : 0.22 }}>{w}{j < all.length - 1 ? " " : ""}</span>) : s.text}”</>}
          </span>
          <div style={{ display: s.model ? "flex" : "none", alignItems: "center", gap: 12, overflow: "hidden", maxWidth: r * 380, opacity: r }}>
            <svg width="34" height="14" viewBox="0 0 34 14"><path d="M1 7h30M25 2l6 5-6 5" fill="none" stroke={C.ink3} strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
            <div style={{ display: "flex", alignItems: "center", gap: 10, height: 52, padding: "0 18px 0 14px", borderRadius: 26, background: "rgba(10,10,11,.05)", border: `1.5px solid ${fresh < 1 ? C.orange : C.line2}`, color: fresh < 1 ? C.orangeInk : old > 0.5 ? C.ink2 : C.ink }}>
              <Icon name={MODEL[s.model] ?? "mic"} size={24} />
              <span style={{ fontSize: 24, fontWeight: 500, whiteSpace: "pre" }}>{s.model}</span>
            </div>
          </div>
        </div>
      );
    })}
  </>
);

/** 0-16: the pain. The words on the beats, the bars going one by one, and what goes with them: the map, the bulletin, the call for help. Then, where the signal was, the talk button. */
const HX = 1500, HY = 230; // where the bars stand, then the button; the film opens from here
const NEEDS: [IconName, string][] = [["mountain", "Map"], ["snow", "Avalanche bulletin"], ["phone", "Call for help"]];
const Hook: React.FC<{ f: number }> = ({ f }) => {
  if (f >= EV.open + 26) return null;
  const leave = easeIn(prog(f, EV.button - 16, EV.button - 2)), out = easeIn(prog(f, EV.statOut - 12, EV.statOut)), out2 = prog(f, EV.open - 2, EV.open + 7); // gone before the opening view reaches it
  const up = ease(prog(f, EV.button - 2, EV.button + 24)), on = f >= EV.open - 3, grow = ease(prog(f, EV.open - 3, EV.open + 20));
  const shrink = inOut(prog(f, EV.needs - 19, EV.needs + 1)); // the bars step back for what they cost
  const dim = prog(f, EV.noService - 4, EV.noService + 16) * 0.4, back = inOut(prog(f, EV.noService - 2, EV.noService + 24));
  const needsGo = easeIn(prog(f, EV.needsOut - 14, EV.needsOut));
  const H = [66, 112, 158, 204];
  const ring = (b0: number) => { const u = prog(f, b0, b0 + 40); return u > 0 && u < 1 ? <div style={{ position: "absolute", left: HX - 80, top: HY - 80, width: 160, height: 160, borderRadius: "50%", border: `1.5px solid ${C.orange}`, transform: `scale(${1 + 1.6 * ease(u)})`, opacity: 0.7 * (1 - u) }} /> : null; };
  // the phone looks for a signal: one bar after another tries, and fails
  const seek = (i: number) => { const t = f - EV.noService - i * (BEAT / 4); const u = (((t % BEAT) + BEAT) % BEAT) / (BEAT / 2); return f > EV.noService && u < 1 ? 0.2 * Math.sin(u * Math.PI) : 0; };
  const word = (f0: number, text: string) => { const t = f - f0, e = ease(prog(t, 0, 16)); return <span style={{ display: "inline-block", whiteSpace: "pre", opacity: clamp(t / 4), transform: `translateY(${(1 - e) * 0.3}em) scale(${lerp(1.08, 1, e)})`, transformOrigin: "0 80%" }}>{text}</span>; };
  const line: React.CSSProperties = { position: "absolute", left: 150, fontSize: 128, fontWeight: 300, lineHeight: "140px", color: C.ink, whiteSpace: "pre" };
  let climb = 0; const steps = Math.round(EV.open / BEAT); for (let k = 1; k < steps; k++) climb += ease(prog(f, beat(k) - 2, beat(k) + 12)); // the type climbs a step on every beat
  const BK = 1.7; // the bars are large: each one going is an event
  return (
    <AbsoluteFill style={{ fontFamily: SANS, transform: `scale(${1 + 0.05 * (f / EV.open)})`, transformOrigin: "700px 560px" }}>
      <div style={{ position: "absolute", left: 0, top: 0, transform: `translateY(${(90 - climb * (150 / steps)).toFixed(2)}px)` }}>
      <div style={{ ...line, top: 300, opacity: lerp(1, 0.4, dim) * (1 - out), transformOrigin: "0 100%", transform: `translateY(${-out * 50 - back * 26}px) scale(${1 - 0.07 * back})` }}>{word(EV.stat[0], "36 ")}{word(EV.stat[1], "rescue patients")}</div>
      <div style={{ ...line, top: 440, opacity: lerp(1, 0.4, dim) * (1 - out), transformOrigin: "0 100%", transform: `translateY(${-out * 50 - back * 36}px) scale(${1 - 0.07 * back})` }}>{word(EV.stat[2], "a day.")}</div>
      <div style={{ ...line, top: 620, opacity: 1 - out2, transformOrigin: "0 60%", transform: `translateY(${-out2 * 50 - back * 30}px) scale(${1 + 0.2 * inOut(prog(f, EV.noService, EV.noService + 110 * K))})` }}>{word(EV.noService, "No signal.")}</div>
      <div style={{ position: "absolute", left: 154, top: 846, fontFamily: MONO, fontSize: 24, color: C.ink3, whiteSpace: "pre", opacity: prog(f, beat(0.5), beat(0.5) + 10) * (1 - out) }}>Rega, 2025</div>
      </div>
      <div style={{ position: "absolute", left: HX - 121, top: HY - 102, width: 242, height: 204, opacity: 1 - leave, transform: `translateY(${-leave * 50 + lerp(70, 0, shrink)}px) scale(${lerp(BK, 1, shrink)})` }}>
        {H.map((h, i) => { const dead = EV.barsOff[3 - i], k = prog(f, dead, dead + 9); return <div key={i} style={{ position: "absolute", left: i * 66, bottom: 0, width: 44, height: h, borderRadius: 11, background: C.ink, opacity: lerp(1, 0.13, k) + seek(i), transform: `translateY(${Math.sin(k * Math.PI) * 6}px)` }} />; })}
      </div>
      <div style={{ position: "absolute", left: HX - 200, width: 400, top: HY + 118, textAlign: "center", opacity: prog(f, EV.noService + 2, EV.noService + 10) * (1 - leave) }}><Caps size={20} color={C.ink2}>No Service</Caps></div>
      <div style={{ position: "absolute", left: HX - 290, top: 404, opacity: prog(f, EV.needs, EV.needs + 10) * (1 - needsGo) }}><Caps size={23} color={C.ink2}>Exactly when you need</Caps></div>
      {NEEDS.map(([ic, label], i) => {
        const t0 = EV.needs + i * 5, off = EV.needsOff[i];
        if (f < t0 || f >= EV.needsOut) return null;
        const inn = ease(prog(f, t0, t0 + 18)), dead = prog(f, off, off + 12), shake = f >= off ? 6 * Math.exp(-(f - off) / 5) * Math.sin((f - off) * 1.3) : 0;
        return (
          <div key={label} style={{ position: "absolute", left: HX - 290, top: 452 + i * 136, width: 580, height: 120, borderRadius: 24, boxSizing: "border-box", display: "flex", alignItems: "center", gap: 24, padding: "0 34px", background: C.white, border: `1px solid ${C.glassEdge}`, boxShadow: `${SHINE}, 0 6px 24px rgba(10,10,11,${(0.16 * (1 - dead)).toFixed(3)})`, opacity: clamp((f - t0) / 6) * (1 - needsGo) * lerp(1, 0.5, dead), transform: `translate(${shake.toFixed(2)}px, ${((1 - inn) * 30 - needsGo * 30).toFixed(2)}px)` }}>
            <Icon name={ic} size={44} color={C.ink} />
            <span style={{ position: "relative", fontSize: 44, fontWeight: 400, color: C.ink, whiteSpace: "pre" }}>{label}<span style={{ position: "absolute", left: -6, top: "54%", height: 2, width: `calc(${(ease(dead) * 100).toFixed(1)}% + ${(ease(dead) * 12).toFixed(1)}px)`, background: C.ink }} /></span>
          </div>
        );
      })}
      {ring(EV.button + 12)}{EV.rings.map((r) => <React.Fragment key={r}>{ring(r)}</React.Fragment>)}
      <div style={{ position: "absolute", left: HX - 80, top: HY - 80, opacity: clamp((f - EV.button + 2) / 8) * (1 - prog(f, EV.open, EV.open + 8)), transform: `translateY(${(1 - up) * 70}px) scale(${lerp(0.7, 1, up) * (1 + grow * 0.5)})` }}><TalkButton size={160} on={on} t={f - EV.open + 3} blur={false} style={{ background: on ? C.orange : C.white }} /></div>
    </AbsoluteFill>
  );
};

/** 8-15: the name, as the app sets it, in the sky over the summit. It moves left with the mountain when the phone comes up. */
const Title: React.FC<{ f: number }> = ({ f }) => {
  if (f < EV.open || f >= EV.tagOut) return null;
  const x = lerp(960, 580, inOut(prog(f, EV.phoneIn - 24, EV.phoneIn + 18)));
  const o1 = 1 - easeIn(prog(f, EV.nameOut - 12, EV.nameOut)), o2 = 1 - easeIn(prog(f, EV.tagOut - 12, EV.tagOut));
  return (
    <div style={{ position: "absolute", left: x - 700, width: 1400, top: 112, textAlign: "center", fontFamily: SANS }}>
      <div style={{ opacity: o1, transform: `translateY(${-(1 - o1) * 24}px)` }}><Wordmark size={118}><Rise f={f - EV.open - 16} text="SUMMIT" by="letter" each={2.4} dur={26} /></Wordmark></div>
      <div style={{ marginTop: 14, fontSize: 46, fontWeight: 300, color: C.ink, opacity: o2 * 0.86, transform: `translateY(${-(1 - o2) * 24}px)` }}><Rise f={f - EV.tagIn} text="Talk to the mountain." each={3} /></div>
    </div>
  );
};

/** Two rows of the real emergency screen, shown larger beside the phone at their own height, a hairline joining them to it. */
const Lens: React.FC<{ f: number; from: number; rect: [number, number, number, number]; left: boolean; z: number }> = ({ f, from, rect, left, z }) => {
  if (f < from || f >= EV.breath) return null;
  const [x, y, w, h] = rect, t = ease(prog(f, from, from + 18)), go = easeIn(prog(f, EV.breath - 20, EV.breath - 6));
  const k = MID.w / 402, gap = 64, edge = 10.7 * k, cy = MID.y - 437 * k + (y + h / 2) * k;
  const cx = left ? MID.x - MID.w / 2 - edge - gap - (w * z) / 2 : MID.x + MID.w / 2 + edge + gap + (w * z) / 2;
  const drift = (left ? -1 : 1) * 10 * prog(f, from, EV.breath);
  return (
    <div style={{ position: "absolute", left: 0, top: 0, opacity: t * (1 - go), transform: `translateX(${(1 - t) * (left ? 60 : -60) + drift}px)` }}>
      <div style={{ position: "absolute", left: left ? cx + (w * z) / 2 : cx - (w * z) / 2 - gap, top: cy, width: gap + 14, height: 1.5, background: "rgba(255,255,255,.7)" }} />
      <div style={{ position: "absolute", left: cx - (w * z) / 2, top: cy - (h * z) / 2, width: w * z, height: h * z, borderRadius: 26, overflow: "hidden", boxShadow: `0 0 0 1px ${C.sosLine}, 0 24px 60px rgba(20,5,4,.45)` }}>
        <Img src={`${PHONE}${pad(phoneFrame(f))}.jpg`} style={{ position: "absolute", left: -x * z, top: -y * z, width: 402 * z, height: 874 * z }} />
      </div>
    </div>
  );
};

/** The answer, as the app gives it: that part of the real screen, larger, beside the phone at its own height. */
const ANSWERS: { from: number; to: number; rect: [number, number, number, number]; z?: number }[] = [
  { from: EV.fly + 40 * K, to: EV.slope - 4, rect: [12, 664, 378, 78] },          // Zermatt, 1,620 metres.
  { from: EV.slope + 36 * K, to: EV.aval - 4, rect: [14, 143, 302, 158], z: 1.5 }, // SLOPE SCAN: hectares in each steepness band
  { from: EV.aval + 44 * K, to: EV.topo - 4, rect: [14, 498, 378, 96] },          // 2 Moderate, SLF bulletin, issued, valid to
  { from: EV.trailsOn + 20 * K, to: EV.ridge - 4, rect: [12, 676, 378, 66] },     // Showing trails and ski-touring routes.
  { from: EV.ridge + 44 * K, to: EV.trace - 4, rect: [12, 494, 378, 74] },        // Hörnli ridge: 1.9 km, 1 240 m, 30 m
  { from: EV.trace + 24 * K, to: EV.lines + 10 * K, rect: [14, 143, 302, 98], z: 1.5 }, // ROUTE SEARCH: cells examined
  { from: EV.lines + 16 * K, to: EV.go - 4, rect: [12, 642, 378, 100] },          // 3 possible lines; then the line that is picked
  { from: EV.go + 22 * K, to: EV.photo - 4, rect: [12, 642, 378, 100], z: 1.3 },  // On the way ... Check it yourself.
  { from: EV.hazard + 18 * K, to: EV.sos - 6, rect: [14, 566, 378, 140], z: 1.3 }, // AVOID: Possible crevasse ahead
].map((a) => ({ ...a, from: Math.round(a.from), to: Math.round(a.to) }) as { from: number; to: number; rect: [number, number, number, number]; z?: number });
const Answers: React.FC<{ f: number }> = ({ f }) => (
  <>
    {ANSWERS.map((a, i) => {
      if (f < a.from || f >= a.to) return null;
      const [x, y, w, h] = a.rect, z = a.z ?? 1.45, p = pose(f), k = p.w / 402, edge = 10.7 * k, gap = 44;
      const t = ease(prog(f, a.from, a.from + 14)), go = prog(f, a.to - 6, a.to);
      const right = p.x - p.w / 2 - edge - gap, cy = p.y - 437 * k + (y + h / 2) * k;
      return (
        <div key={i} style={{ position: "absolute", left: 0, top: 0, opacity: clamp((f - a.from) / 6) * (1 - go), transform: `translateX(${(1 - t) * 70}px)` }}>
          <div style={{ position: "absolute", left: right, top: cy, width: gap + 12, height: 1.5, background: "rgba(255,255,255,.8)" }} />
          <div style={{ position: "absolute", left: right - w * z, top: cy - (h * z) / 2, width: w * z, height: h * z, borderRadius: 22 * z, overflow: "hidden", border: `1px solid ${C.glassEdge}`, boxShadow: SHADOW, transformOrigin: "100% 50%", transform: `scale(${lerp(0.82, 1, t)})` }}>
            <Img src={`${PHONE}${pad(phoneFrame(f))}.jpg`} style={{ position: "absolute", left: -x * z, top: -y * z, width: 402 * z, height: 874 * z }} />
          </div>
        </div>
      );
    })}
  </>
);

/** 56-64: the name and the line, beside the phone the architecture shot hands back. */
const End: React.FC<{ f: number }> = ({ f }) => {
  if (f < EV.end) return null;
  const t = f - EV.end;
  return (
    <div style={{ position: "absolute", left: 150, top: 388, fontFamily: SANS, transform: `scale(${1 + 0.02 * prog(f, EV.end, FRAMES)})`, transformOrigin: "0 50%" }}>
      <Wordmark size={132}><Rise f={t - 10} text="SUMMIT" by="letter" each={2.4} dur={26} /></Wordmark>
      <div style={{ marginTop: 26, fontSize: 54, fontWeight: 300, color: C.ink }}><Rise f={f - EV.tag} text="No signal needed." each={4} /></div>
      {CUT === 50 && <div style={{ marginTop: 22, fontSize: 30, fontWeight: 400, color: C.ink2 }}><Rise f={f - EV.end - 8} text="All models and the app run locally on your iPhone." each={2} /></div>}
    </div>
  );
};
const Small: React.FC<{ f: number }> = ({ f }) => (
  <div style={{ position: "absolute", left: 150, right: 120, bottom: 34, display: "flex", justifyContent: "space-between", fontFamily: SANS, fontSize: 20, fontWeight: 400, color: C.ink2 }}>
    <span style={{ opacity: prog(f, EV.small, EV.small + 12) }}>Real map, recorded in a browser.</span>
    <span style={{ opacity: prog(f, EV.credit, EV.credit + 12) }}>Map © swisstopo, OpenStreetMap · SLF</span>
  </div>
);

export const Film: React.FC = () => {
  const f = useCurrentFrame();
  const iris = Math.sqrt(inOut(prog(f, EV.open - 3, EV.open + 31))) * 2300; // the area grows evenly: no jump in brightness
  // the emergency red spreads from the phone's own SOS button
  const p = pose(f), k = p.w / 402, sx = p.x - p.w / 2 + 361 * k, sy = p.y - 437 * k + 36 * k;
  const red = Math.sqrt(inOut(prog(f, EV.sos - 2, EV.sos + 18))) * 2400, snow = Math.sqrt(inOut(prog(f, EV.breath - 6, EV.breath + 54))) * 2300, cx0 = lerp(MID.x, 960, inOut(prog(f, EV.breath, EV.arch)));
  return (
    <AbsoluteFill style={{ background: C.snow }}>
      {f >= EV.open - 3 && f < EV.sos + 20 && <AbsoluteFill style={{ clipPath: f < EV.open + 31 ? `circle(${iris}px at ${700 + (HX - 700) * 1.05}px ${560 + (HY - 560) * 1.05}px)` : undefined }}><Wide f={f} /></AbsoluteFill>}
      {f >= EV.sos - 2 && f < EV.breath + 56 && <AbsoluteFill style={{ background: C.sos, clipPath: f < EV.sos + 18 ? `circle(${red}px at ${sx}px ${sy}px)` : undefined }} />}
      {f >= EV.breath - 6 && f < EV.breath + 56 && <AbsoluteFill style={{ background: C.snow, opacity: prog(f, EV.breath - 6, EV.breath + 4), clipPath: `circle(${snow}px at ${cx0}px 540px)` }} />}
      <Hook f={f} />
      <Title f={f} />
      <Lens f={f} from={EV.grid} rect={[10, 212, 382, 114]} left z={1.5} />
      <Lens f={f} from={EV.call} rect={[10, 624, 382, 82]} left={false} z={1.5} />
      <Answers f={f} />
      <Device f={f} />
      <AbsoluteFill style={{ transform: `scale(${1 + 0.045 * prog(f, EV.breath + 30, EV.end) * (1 - prog(f, EV.end, EV.end + 10))})`, transformOrigin: "960px 540px" }}><Arch f={f} before={<Screen f={f} w={402} />} after={<Screen f={f} w={402} />} /></AbsoluteFill>
      <Pills f={f} />
      <End f={f} />
      <Small f={f} />
      <Audio src={staticFile("mix.wav")} />
    </AbsoluteFill>
  );
};
