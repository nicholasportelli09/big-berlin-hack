import React from "react";
import { AbsoluteFill, Audio, Img, staticFile, useCurrentFrame } from "remotion";
import { BEAT, EV, SAID, at, beat } from "../timeline.mjs";
import { C, Caps, FOOT, Icon, IconName, MONO, Phone, Rise, SANS, SHADOW, SHINE, TalkButton, Wordmark, clamp, ease, easeIn, glass, inOut, keys, lerp, pad, prog } from "./kit";
import { Arch } from "./Arch";

/** The wide take: the real map, drawn by the page, with the film's camera. */
const WIDE0 = 212, WIDE1 = 1135;
const Wide: React.FC<{ f: number; style?: React.CSSProperties }> = ({ f, style }) => <Img src={`${FOOT}wide/${pad(clamp(f, WIDE0, WIDE1))}.jpg`} style={{ position: "absolute", width: 1920, height: 1080, ...style }} />;
/** The phone take: the page as the app shows it, with its own interface and camera. */
const phoneFrame = (f: number) => (f >= 1560 ? Math.min(f, 1799) : clamp(f, 320, 1299));
/** iOS draws these, not Summit: time, airplane mode, battery and the island. Light or dark with the screen under them. */
const PLANE = "M21.5 15.4v-1.9l-7.7-4.8V3.4c0-.8-.7-1.4-1.5-1.4s-1.5.6-1.5 1.4v5.3l-7.7 4.8v1.9l7.7-2.4v5.2l-2 1.5v1.5l3.5-1 3.5 1v-1.5l-2-1.5V13l7.7 2.4z";
const DARK: [number, number][] = [[EV.press + 4, EV.fly + 8], [EV.photo + 6, beat(37.3)], [beat(38.3), EV.sos], [EV.sos, EV.end]];
export const Screen: React.FC<{ f: number; w: number; hold?: number }> = ({ f, w, hold }) => {
  const k = w / 402, g = hold ?? phoneFrame(f), white = DARK.some(([a, b]) => f >= a && f < b), ink = white ? "#fff" : C.ink;
  return (
    <>
      <Img src={`${FOOT}phone/${pad(g)}.jpg`} style={{ position: "absolute", left: 0, top: 0, width: w, height: 874 * k }} />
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
const HERO = { x: 1440, y: 545, w: 430 }, DOCK = { x: 1582, y: 540, w: 404 }, MID = { x: 960, y: 540, w: 400 };
const pose = (f: number) => {
  const up = ease(prog(f, EV.phoneIn, EV.phoneIn + 30)), dock = inOut(prog(f, EV.release + 4, EV.fly + 22)), near = inOut(prog(f, EV.photo - 4, EV.photo + 24)), mid = inOut(prog(f, EV.sos - 2, EV.sos + 22));
  const a = { x: lerp(HERO.x, DOCK.x, dock), y: lerp(HERO.y, DOCK.y, dock), w: lerp(HERO.w, DOCK.w, dock) };
  const n = { x: 1470, y: 542, w: 424 };
  const b = { x: lerp(a.x, n.x, near), y: lerp(a.y, n.y, near), w: lerp(a.w, n.w, near) };
  return { x: lerp(b.x, MID.x, mid), y: lerp(b.y, MID.y, mid) + (1 - up) * 1150, w: lerp(b.w, MID.w, mid) };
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
const MODEL: Record<string, IconName> = { Controller: "mountain", Knowledge: "layers", Vision: "eye", Emergency: "warn" };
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
      const x = sos ? lerp(96, 96, 1) : 96, y = 1080 - 96 - 92 - up * 106;
      const fresh = prog(f, routed + 26, routed + 44);
      return (
        <div key={s.id} style={{ position: "absolute", left: x, top: y, height: 92, display: "flex", alignItems: "center", gap: 18, padding: "0 20px 0 18px", borderRadius: 46, ...glass("panel"), background: up > 0.5 ? "rgba(255,255,255,.5)" : C.glassStrong, transformOrigin: "0 50%", transform: `translateY(${(1 - ease(prog(t, 0, 16))) * 60 - go * 30}px) scale(${lerp(1, 0.86, clamp(up))})`, opacity: clamp(t / 5) * (1 - go) * lerp(1, 0.78, clamp(up)), fontFamily: SANS }}>
          {s.camera ? <div style={{ width: 56, height: 56, borderRadius: 28, display: "grid", placeItems: "center", background: on ? C.orange : C.white, border: `1.5px solid ${C.orange}`, color: on ? "#fff" : C.orange }}><Icon name="camera" size={26} /></div> : <TalkButton size={56} on={on} t={fly ? f - EV.press : t} blur={false} style={{ background: on ? C.orange : C.white }} />}
          <span style={{ fontSize: 40, fontWeight: 400, color: C.ink, whiteSpace: "pre" }}>
            {s.camera ? s.text : <>“{fly ? s.text.split(" ").map((w, j, all) => <span key={j} style={{ opacity: f >= EV.words[j] ? 1 : 0.22 }}>{w}{j < all.length - 1 ? " " : ""}</span>) : s.text}”</>}
          </span>
          <div style={{ display: "flex", alignItems: "center", gap: 12, overflow: "hidden", maxWidth: r * 380, opacity: r }}>
            <svg width="34" height="14" viewBox="0 0 34 14"><path d="M1 7h30M25 2l6 5-6 5" fill="none" stroke={C.ink3} strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
            <div style={{ display: "flex", alignItems: "center", gap: 10, height: 52, padding: "0 18px 0 14px", borderRadius: 26, background: fresh < 1 ? C.orangeSoft : "rgba(10,10,11,.05)", border: `1.5px solid ${fresh < 1 ? C.orange : C.line2}`, color: fresh < 1 ? C.orangeInk : C.ink }}>
              <Icon name={MODEL[s.model]} size={24} />
              <span style={{ fontSize: 24, fontWeight: 500, whiteSpace: "pre" }}>{s.model}</span>
            </div>
          </div>
        </div>
      );
    })}
  </>
);

/** 0-8: giant words on the beats while the bars go, one by one. Where the signal was, the talk button comes up. */
const HX = 1612, HY = 318; // where the bars stand, then the button; the film opens from here
const Hook: React.FC<{ f: number }> = ({ f }) => {
  if (f >= EV.open + 26) return null;
  const leave = easeIn(prog(f, EV.button - 12, EV.button + 2)), out = easeIn(prog(f, beat(7.5) - 9, beat(7.5) + 5)), out2 = easeIn(prog(f, EV.open - 10, EV.open + 2));
  const up = ease(prog(f, EV.button - 2, EV.button + 24)), on = f >= EV.open - 3, grow = ease(prog(f, EV.open - 3, EV.open + 20));
  const dim = prog(f, beat(4) - 4, beat(4) + 16);
  const H = [66, 112, 158, 204];
  const ring = (b0: number) => { const u = prog(f, b0, b0 + 40); return u > 0 && u < 1 ? <div style={{ position: "absolute", left: HX - 80, top: HY - 80, width: 160, height: 160, borderRadius: "50%", border: `1.5px solid ${C.orange}`, transform: `scale(${1 + 1.6 * ease(u)})`, opacity: 0.7 * (1 - u) }} /> : null; };
  // the phone looks for a signal: one bar after another tries, and fails
  const seek = (i: number) => { const t = f - beat(3.5) - i * (BEAT / 4); const u = (((t % BEAT) + BEAT) % BEAT) / (BEAT / 2); return f > beat(3.5) && u < 1 ? 0.2 * Math.sin(u * Math.PI) : 0; };
  const word = (b0: number, text: string) => { const t = f - beat(b0), e = ease(prog(t, 0, 16)); return <span style={{ display: "inline-block", whiteSpace: "pre", opacity: clamp(t / 4), transform: `translateY(${(1 - e) * 0.3}em) scale(${lerp(1.08, 1, e)})`, transformOrigin: "0 80%" }}>{text}</span>; };
  const line: React.CSSProperties = { position: "absolute", left: 150, fontSize: 128, fontWeight: 300, lineHeight: "140px", color: C.ink, whiteSpace: "pre" };
  return (
    <AbsoluteFill style={{ fontFamily: SANS, transform: `scale(${1 + 0.05 * (f / EV.open)})`, transformOrigin: "700px 560px" }}>
      <div style={{ ...line, top: 330, opacity: lerp(1, 0.4, dim) * (1 - out), transform: `translateY(${-out * 50}px)` }}>{word(0, "36 ")}{word(1, "rescue patients")}</div>
      <div style={{ ...line, top: 470, opacity: lerp(1, 0.4, dim) * (1 - out), transform: `translateY(${-out * 50}px)` }}>{word(2, "a day.")}</div>
      <div style={{ ...line, top: 640, opacity: 1 - out2, transform: `translateY(${-out2 * 50}px)` }}>{word(3.25, "No signal.")}</div>
      <div style={{ position: "absolute", left: 154, top: 836, fontFamily: MONO, fontSize: 22, color: C.ink3, opacity: prog(f, beat(0.5), beat(0.5) + 10) * (1 - out) }}>Rega, 2025</div>
      <div style={{ position: "absolute", left: HX - 121, top: HY - 102, width: 242, height: 204, opacity: 1 - leave, transform: `translateY(${-leave * 50}px)` }}>
        {H.map((h, i) => { const dead = EV.barsOff[3 - i], k = prog(f, dead, dead + 9); return <div key={i} style={{ position: "absolute", left: i * 66, bottom: 0, width: 44, height: h, borderRadius: 11, background: C.ink, opacity: lerp(1, 0.13, k) + seek(i), transform: `translateY(${Math.sin(k * Math.PI) * 6}px)` }} />; })}
      </div>
      <div style={{ position: "absolute", left: HX - 200, width: 400, top: HY + 128, textAlign: "center", opacity: prog(f, EV.noService, EV.noService + 8) * (1 - leave) }}><Caps size={20} color={C.ink2}>No Service</Caps></div>
      {ring(EV.button + 10)}{ring(beat(6.5) + 6)}{ring(beat(7))}{ring(beat(7.5))}
      <div style={{ position: "absolute", left: HX - 80, top: HY - 80, opacity: clamp((f - EV.button + 2) / 8) * (1 - prog(f, EV.open + 2, EV.open + 12)), transform: `translateY(${(1 - up) * 70}px) scale(${lerp(0.7, 1, up) * (1 + grow * 0.5)})` }}><TalkButton size={160} on={on} t={f - EV.open + 3} blur={false} style={{ background: on ? C.orange : C.white }} /></div>
    </AbsoluteFill>
  );
};

/** 8-15: the name, as the app sets it, in the sky over the summit. It moves left with the mountain when the phone comes up. */
const Title: React.FC<{ f: number }> = ({ f }) => {
  if (f < EV.open || f >= beat(15)) return null;
  const x = lerp(960, 610, inOut(prog(f, EV.phoneIn - 8, EV.phoneIn + 34)));
  const o1 = 1 - easeIn(prog(f, beat(14.5) - 12, beat(14.5))), o2 = 1 - easeIn(prog(f, beat(15) - 12, beat(15)));
  return (
    <div style={{ position: "absolute", left: x - 700, width: 1400, top: 112, textAlign: "center", fontFamily: SANS }}>
      <div style={{ opacity: o1, transform: `translateY(${-(1 - o1) * 24}px)` }}><Wordmark size={118}><Rise f={f - EV.open - 16} text="SUMMIT" by="letter" each={2.4} dur={26} /></Wordmark></div>
      <div style={{ marginTop: 14, fontSize: 46, fontWeight: 300, color: C.ink, opacity: o2 * 0.86, transform: `translateY(${-(1 - o2) * 24}px)` }}><Rise f={f - beat(8.5)} text="Talk to the mountain." each={3} /></div>
    </div>
  );
};

/** Two parts of the real emergency screen, shown larger beside the phone: the position, then the numbers to call. */
const Lens: React.FC<{ f: number; from: number; rect: [number, number, number, number]; cx: number; cy: number; z: number }> = ({ f, from, rect, cx, cy, z }) => {
  if (f < from || f >= EV.breath + 10) return null;
  const [x, y, w, h] = rect, t = ease(prog(f, from, from + 18)), go = easeIn(prog(f, EV.breath - 8, EV.breath + 6));
  return (
    <div style={{ position: "absolute", left: cx - (w * z) / 2, top: cy - (h * z) / 2, width: w * z, height: h * z, borderRadius: 26, overflow: "hidden", boxShadow: `0 0 0 1px ${C.sosLine}, 0 24px 60px rgba(20,5,4,.45)`, opacity: t * (1 - go), transform: `translateX(${(1 - t) * (cx < 960 ? 80 : -80) + (cx < 960 ? -1 : 1) * 14 * prog(f, from, EV.breath)}px) scale(${lerp(0.9, 1, t) + 0.02 * prog(f, from, EV.breath)})` }}>
      <Img src={`${FOOT}phone/${pad(phoneFrame(f))}.jpg`} style={{ position: "absolute", left: -x * z, top: -y * z, width: 402 * z, height: 874 * z }} />
    </div>
  );
};

/** 56-64: the name and the line, beside the phone the architecture shot hands back. */
const End: React.FC<{ f: number }> = ({ f }) => {
  if (f < EV.end) return null;
  const t = f - EV.end;
  return (
    <div style={{ position: "absolute", left: 190, top: 388, fontFamily: SANS, transform: `scale(${1 + 0.02 * prog(f, EV.end, 1800)})`, transformOrigin: "0 50%" }}>
      <Wordmark size={132}><Rise f={t - 10} text="SUMMIT" by="letter" each={2.4} dur={26} /></Wordmark>
      <div style={{ marginTop: 26, fontSize: 54, fontWeight: 300, color: C.ink2 }}><Rise f={f - EV.tag} text="No signal needed." each={4} /></div>
    </div>
  );
};
const Small: React.FC<{ f: number }> = ({ f }) => (
  <div style={{ position: "absolute", left: 96, right: 96, bottom: 34, display: "flex", justifyContent: "space-between", fontFamily: SANS, fontSize: 19, fontWeight: 400, color: C.ink3 }}>
    <span style={{ opacity: prog(f, beat(54), beat(54) + 12) }}>Real app and map. Scripted voice and answers.</span>
    <span style={{ opacity: prog(f, beat(55.5), beat(55.5) + 12) }}>Map © swisstopo, OpenStreetMap · SLF</span>
  </div>
);

export const Film: React.FC = () => {
  const f = useCurrentFrame();
  const iris = Math.sqrt(inOut(prog(f, EV.open - 3, EV.open + 31))) * 2300; // the area grows evenly: no jump in brightness
  // the emergency red spreads from the phone's own SOS button
  const p = pose(f), k = p.w / 402, sx = p.x - p.w / 2 + 361 * k, sy = p.y - 437 * k + 36 * k;
  const red = Math.sqrt(inOut(prog(f, EV.sos - 2, EV.sos + 18))) * 2400, snow = Math.sqrt(inOut(prog(f, EV.breath - 6, EV.breath + 54))) * 2300;
  return (
    <AbsoluteFill style={{ background: C.snow }}>
      {f >= EV.open - 3 && f < EV.sos + 20 && <AbsoluteFill style={{ clipPath: f < EV.open + 31 ? `circle(${iris}px at ${HX * 1.05 - 35}px ${HY * 1.05 - 28}px)` : undefined }}><Wide f={f} /></AbsoluteFill>}
      {f >= EV.sos - 2 && f < EV.breath + 56 && <AbsoluteFill style={{ background: C.sos, clipPath: f < EV.sos + 18 ? `circle(${red}px at ${sx}px ${sy}px)` : undefined }} />}
      {f >= EV.breath - 6 && f < EV.breath + 56 && <AbsoluteFill style={{ background: C.snow, opacity: prog(f, EV.breath - 6, EV.breath + 4), clipPath: `circle(${snow}px at 960px 540px)` }} />}
      <Hook f={f} />
      <Title f={f} />
      <Lens f={f} from={EV.grid} rect={[10, 212, 382, 126]} cx={404} cy={452} z={1.62} />
      <Lens f={f} from={EV.call} rect={[10, 624, 382, 82]} cx={1516} cy={610} z={1.62} />
      <Device f={f} />
      <AbsoluteFill style={{ transform: `scale(${1 + 0.022 * prog(f, EV.arch, EV.end) * (1 - prog(f, EV.end, EV.end + 10))})`, transformOrigin: "960px 540px" }}><Arch f={f} before={<Screen f={f} w={402} />} after={<Screen f={f} w={402} />} /></AbsoluteFill>
      <Pills f={f} />
      <End f={f} />
      <Small f={f} />
      <Audio src={staticFile("mix.wav")} />
    </AbsoluteFill>
  );
};
