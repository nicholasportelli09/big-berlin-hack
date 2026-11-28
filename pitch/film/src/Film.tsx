import React from "react";
import { AbsoluteFill, Audio, Img, staticFile, useCurrentFrame } from "remotion";
import { EV, at, beat, to } from "../timeline.mjs";
import { C, Dot, FOOT, Phone, Rise, SANS, Shot, clamp, expoIn, expoOut, inOut, keys, lerp, pad, prog, soft } from "./kit";
import track from "./track.json";
import { Signal } from "./Signal";
import { Red } from "./Red";
import { End } from "./End";

type P = [number, number];
const T = track as unknown as Record<string, { M: P; H: P; Z: P }>;
export const pos = (f: number, k: "M" | "H" | "Z"): P => { const r = T[String(f)]?.[k] ?? [0.5, 0.5]; return [r[0] * 1920, r[1] * 1080]; };

/** The captured map. A second, blurred copy on top is the light that bright lines and lit rock throw. */
/** Frames where the replayed search starts its next wave: the old wave's light fades instead of snapping off. */
const POPS = [1038, 1105];
export const MapLayer: React.FC<{ f: number; bloom?: number; style?: React.CSSProperties }> = ({ f, bloom = 0.34, style }) => {
  const src = `${FOOT}map/${pad(f)}.jpg`;
  const pop = POPS.find((p) => f >= p && f < p + 9);
  return (
    <AbsoluteFill style={style}>
      <Img src={src} style={{ width: 1920, height: 1080 }} />
      {pop !== undefined && <Img src={`${FOOT}map/${pad(pop - 1)}.jpg`} style={{ position: "absolute", width: 1920, height: 1080, opacity: 1 - (f - pop + 1) / 10 }} />}
      {bloom > 0 && <Img src={src} style={{ position: "absolute", width: 1920, height: 1080, mixBlendMode: "screen", opacity: bloom, filter: "brightness(.62) contrast(2.1) saturate(1.25) blur(16px)" }} />}
    </AbsoluteFill>
  );
};
export const Vignette: React.FC<{ o?: number }> = ({ o = 0.5 }) => <AbsoluteFill style={{ background: `radial-gradient(120% 95% at 50% 46%, transparent 52%, rgba(2,3,7,${o}) 100%)` }} />;

/** What was said, in quotes, with the app's orange dot. Leaves with its shot. */
const Said: React.FC<{ f: number; a: number; b: number; text: string }> = ({ f, a, b, text }) => {
  if (f < a || f >= b) return null;
  const t = f - a, go = expoIn(prog(f, b - 5, b));
  return (
    <><AbsoluteFill style={{ opacity: (1 - go) * prog(t, 0, 8), background: "radial-gradient(72% 62% at 12% 100%, rgba(3,5,10,.82) 10%, rgba(3,5,10,.5) 45%, transparent 78%)" }} /><div style={{ position: "absolute", left: 112, bottom: 100, display: "flex", alignItems: "center", gap: 30, fontFamily: SANS, transform: `translateY(${-go * 60}px)`, opacity: 1 - go }}>
      <div style={{ width: 22, height: 22, borderRadius: 11, background: C.orange, transform: `scale(${1 + 0.5 * Math.exp(-t / 9) * Math.abs(Math.cos(t / 4))})`, boxShadow: "0 0 34px 5px rgba(255,90,31,.55)" }} />
      <Rise f={t + 3} each={3} dur={14} text={text} style={{ fontSize: 96, fontWeight: 400, letterSpacing: -2.2, color: "#fff", textShadow: "0 2px 44px rgba(3,5,10,.75), 0 1px 6px rgba(3,5,10,.45)" }} />
    </div></>
  );
};

const Title: React.FC<{ f: number }> = ({ f }) => {
  const a = EV.burst + Math.round(0.4 * 32), b = to("title");
  if (f < a || f >= b) return null;
  const go = expoIn(prog(f, b - 10, b));
  return (
    <><AbsoluteFill style={{ background: "linear-gradient(0deg, rgba(2,4,10,.86) 4%, rgba(2,4,10,.55) 20%, transparent 40%)", opacity: expoOut(prog(f, a - 6, a + 20)) * (1 - go) }} /><div style={{ position: "absolute", left: 0, right: 0, bottom: 84, textAlign: "center", fontFamily: SANS, fontSize: 84, fontWeight: 400, letterSpacing: -1, color: "#fff", opacity: 1 - go, transform: `translateY(${go * 40}px)`, textShadow: "0 2px 40px rgba(2,4,10,.9)" }}>
      <Rise f={f - a + 2} each={4} text="Talk to the mountain." />
    </div></>
  );
};

/** Soft focus towards an edge of the frame, like a macro lens. */
export const Focus: React.FC<{ from: string; blur?: number; a?: number; b?: number }> = ({ from, blur = 12, a = 55, b = 100 }) => {
  const m = `linear-gradient(${from}, transparent ${a}%, #000 ${b}%)`;
  return <AbsoluteFill style={{ backdropFilter: `blur(${blur}px)`, maskImage: m, WebkitMaskImage: m }} />;
};

/** The phone comes up under the mountain, the thumb goes down on the talk button, the words appear as they are said. */
const Talk: React.FC<{ f: number }> = ({ f }) => {
  const a = at("fly") - 18, b = EV.release + 24;
  if (f < a || f >= b) return null;
  const inT = expoOut(prog(f, a, a + 34)), drop = expoIn(prog(f, EV.release, b));
  const dip = f >= EV.press && f < EV.release ? 1 : 0;
  const W = 900; // screen width in px; the screen is 1957 px tall
  const y = keys(f, [[a, -985], [a + 40, -955], [EV.words[0] - 10, -985], [EV.words[2], -800, inOut], [EV.release, -770, (t) => t]]);
  const rx = keys(f, [[a, 30], [EV.press, 20, soft], [EV.words[2], 13, inOut], [EV.release, 9, (t) => t]]);
  const rz = keys(f, [[a, -9], [EV.press, -5, soft], [EV.words[2], -2.5, inOut], [EV.release, -1, (t) => t]]);
  const src = `phone/${pad(clamp(f, beat(14.5), beat(20) - 1))}.jpg`;
  const ripple = prog(f, EV.press, EV.press + 40);
  return (
    <AbsoluteFill style={{ perspective: 2300, perspectiveOrigin: "50% 40%" }}>
      <AbsoluteFill style={{ background: "linear-gradient(0deg, rgba(3,5,10,.72), rgba(3,5,10,.25))", opacity: inT * (1 - drop) }} />
      <div style={{ position: "absolute", left: 960 - W / 2 - 27, top: 0, transform: `translateY(${y + (1 - inT) * 1250 + drop * 1700}px) rotateX(${rx + drop * 22}deg) rotateZ(${rz}deg) scale(${1 - dip * 0.006})`, transformOrigin: "50% 80%", filter: drop > 0.02 ? `blur(${drop * 10}px)` : undefined }}>
        <Phone w={W}>
          <Shot src={src} />
          {f >= EV.press && f < EV.press + 12 && <Shot src={`phone/${pad(EV.press - 1)}.jpg`} style={{ opacity: (1 - prog(f, EV.press - 1, EV.press + 12)) ** 1.5 }} />}
          <div style={{ position: "absolute", left: W * 0.5 - 155, top: 28, width: 310, height: 92, borderRadius: 46, background: "#000" }} />
          {ripple > 0 && ripple < 1 && <div style={{ position: "absolute", left: W * 0.5 - 104, top: (796 / 874) * 1957 - 104, width: 208, height: 208, borderRadius: "50%", border: `${5 * (1 - ripple)}px solid ${C.orange}`, transform: `scale(${1 + expoOut(ripple) * 2.6})`, opacity: 1 - ripple }} />}
        </Phone>
      </div>
      <Focus from="0deg" blur={7} a={70} b={100} />
    </AbsoluteFill>
  );
};

/** The app's own bulletin screen, standing in front of the hatched mountain. */
const Bulletin: React.FC<{ f: number }> = ({ f }) => {
  const a = at("bulletin") - 4, b = to("bulletin") + 10;
  if (f < a || f >= b) return null;
  const i = expoOut(prog(f, a, a + 36)), o = expoIn(prog(f, b - 24, b)), u = prog(f, a, b);
  const W = 640;
  return (
    <AbsoluteFill style={{ perspective: 2000, perspectiveOrigin: "30% 50%" }}>
      <AbsoluteFill style={{ background: "linear-gradient(270deg, rgba(3,5,10,.5) 10%, transparent 62%)", opacity: i * (1 - o) }} />
      <div style={{ position: "absolute", left: 1120, top: -330, transform: `translate3d(${(1 - i) * 1000 + o * 1150 - u * 46}px, ${lerp(60, -40, u)}px, 0) rotateY(${lerp(-34, -15, i) + u * 5 - o * 22}deg) rotateX(5deg) rotateZ(2deg)`, filter: i < 0.9 ? `blur(${(1 - i) * 14}px)` : o > 0.1 ? `blur(${o * 14}px)` : undefined }}>
        <Phone w={W}><Shot src="app/bulletin-2.png" /></Phone>
      </div>
    </AbsoluteFill>
  );
};

/** Orange dot that falls from the dead phone onto the summit. */
const Seed: React.FC<{ f: number }> = ({ f }) => {
  if (f < EV.contours - 6 || f > EV.burst + 4) return null;
  const [mx, my] = pos(Math.max(f, 205), "M");
  const t = inOut(prog(f, EV.contours - 6, EV.contours + 26));
  const x = lerp(676, mx, t), y = lerp(790, my, t) - Math.sin(t * Math.PI) * 190;
  const beatPulse = Math.exp(-((f - EV.contours) % 32) / 9);
  return <Dot x={x} y={y} r={lerp(11, 7, t) + 2.5 * beatPulse * t + expoIn(prog(f, EV.burst - 14, EV.burst)) * 22} glow={1 + beatPulse} />;
};

export const Film: React.FC = () => {
  const f = useCurrentFrame();
  const map = f >= 206 && f < at("red");
  const shake = f >= EV.burst ? Math.exp(-(f - EV.burst) / 9) : 0;
  const push = 1 + 0.022 * shake;
  return (
    <AbsoluteFill style={{ background: "#05070b", fontFamily: SANS, overflow: "hidden" }}>
      {map && <MapLayer f={f} style={{ transform: `scale(${push})` }} />}
      {map && <Vignette o={0.55} />}
      {f < at("title") + 14 && <Signal f={f} />}
      <Seed f={f} />
      {f >= EV.burst && f < EV.burst + 26 && (() => { const [x, y] = pos(f, "M"), k = prog(f, EV.burst, EV.burst + 26); return <AbsoluteFill style={{ mixBlendMode: "screen", opacity: (1 - k) ** 2 * 0.75, background: `radial-gradient(${260 + 900 * expoOut(k)}px ${200 + 560 * expoOut(k)}px at ${x}px ${y}px, rgba(255,150,90,.95), rgba(255,90,31,.35) 40%, transparent 72%)` }} />; })()}
      <Title f={f} />
      <Talk f={f} />
      <Said f={f} a={at("slope")} b={to("slope")} text="Steeper than 30°?" />
      <Bulletin f={f} />
      <Said f={f} a={at("bulletin")} b={to("bulletin")} text="Avalanche danger?" />
      <Said f={f} a={at("route")} b={EV.look + 4} text="Find a route" />
      {f >= at("red") && f < to("red") && <Red f={f} />}
      {f >= at("end") && <End f={f} />}
      <Audio src={staticFile("mix.wav")} />
    </AbsoluteFill>
  );
};
