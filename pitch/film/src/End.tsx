import React from "react";
import { AbsoluteFill, Img } from "remotion";
import { EV, at, beat } from "../timeline.mjs";
import { C, FOOT, MONO, Phone, Rise, Shot, clamp, expoOut, inOut, keys, lerp, pad, prog, soft } from "./kit";
import { pos } from "./Film";

/** Matterhorn's summit on the app's own opening screen (pt), read from the capture. */
const APP_M = { x: 171, y: 162 };
const PLANE = "M21.5 15.4v-1.9l-7.7-4.8V3.4c0-.8-.7-1.4-1.5-1.4s-1.5.6-1.5 1.4v5.3l-7.7 4.8v1.9l7.7-2.4v5.2l-2 1.5v1.5l3.5-1 3.5 1v-1.5l-2-1.5V13l7.7 2.4z";

/** Pull back until the mountain sits inside the phone. Outside the glass it is night, with the film's first lines. */
export const End: React.FC<{ f: number }> = ({ f }) => {
  const a = at("end"), P0 = a, P1 = EV.phone;
  const t = inOut(prog(f, P0 + 2, P1 + 6)), settle = prog(f, P1 - 20, 1800) ** 0.8;
  const W = Math.exp(lerp(Math.log(2500), Math.log(520), t)) * (1 + settle * 0.06);
  const k = W / 402, H = 874 * k, fr = 10.7 * k;
  const X = lerp(960, 1400, inOut(prog(f, P0 + 26, P1 + 12))), Y = lerp(540, 606, t) - settle * 4 ;
  const img = lerp(1080, H, inOut(prog(f, P0 + 20, P1 + 6)));  // map height in px; ends as tall as the screen
  const ui = inOut(prog(f, P1 - 8, P1 + 14));
  const [mx, my] = pos(f, "M");
  // centre crop at first, then the summit slides to where the app shows it
  const s = img / 1080, ax = inOut(prog(f, P0 + 14, P1 + 4));
  const cx = W / 2 - 960 * s, cy = H / 2 - 540 * s;
  const dx = lerp(cx, APP_M.x * k - mx * s, ax), dy = lerp(cy, APP_M.y * k - my * s, ax);
  const dark = prog(f, P0, P1);
  const ry = lerp(0, -9, inOut(prog(f, P1 - 34, P1 + 20))) + settle * 14;
  const name = f - EV.mark;
  return (
    <AbsoluteFill style={{ background: "#06080c", perspective: 2400, perspectiveOrigin: "60% 50%" }}>
      <AbsoluteFill style={{ opacity: 0.9 * inOut(dark), transform: `scale(${1.05 + settle * 0.34})` }}>
        <Img src={`${FOOT}map/00286.jpg`} style={{ width: 1920, height: 1080, filter: "blur(1.2px)" }} />
      </AbsoluteFill>
      <AbsoluteFill style={{ background: "radial-gradient(46% 62% at 71% 52%, rgba(120,150,210,.20), transparent 72%), linear-gradient(90deg, rgba(6,8,12,.88) 8%, rgba(6,8,12,.15) 70%)" }} />
      {/* one ring per two beats leaves the full stop and crosses the contours, like the layer sweep on the map */}
      {f >= EV.mark + 16 && [0, 1, 2, 3].map((i) => {
        const q = prog(f, EV.mark + 16 + i * 2 * 32.142857, EV.mark + 16 + i * 2 * 32.142857 + 150);
        if (q <= 0 || q >= 1) return null;
        const r = 20 + 1500 * q ** 0.8;
        return <div key={i} style={{ position: "absolute", left: 1040 - r, top: 521 - r, width: 2 * r, height: 2 * r, borderRadius: "50%", boxShadow: `inset 0 0 0 ${2.5 * (1 - q) + 1}px rgba(255,90,31,${0.6 * (1 - q) ** 1.4}), inset 0 0 ${60 + 160 * q}px rgba(255,110,50,${0.22 * (1 - q)})` }} />;
      })}
      <div style={{ position: "absolute", left: X - W / 2 - fr, top: Y - H / 2 - fr, transform: `rotateY(${ry}deg) rotateX(${lerp(0, 2, t)}deg)` }}>
        <Phone w={W}>
          <Img src={`${FOOT}map/${pad(Math.min(f, 1799))}.jpg`} style={{ position: "absolute", left: dx, top: dy, width: 1920 * s, height: 1080 * s, maxWidth: "none" }} />
          <div style={{ position: "absolute", inset: 0, opacity: ui }}><Shot src="app/home-nowifi.png" /></div>
          <div style={{ position: "absolute", left: (402 / 2 - 62) * k, top: 11 * k, width: 124 * k, height: 37 * k, borderRadius: 19 * k, background: "#000" }} />
          <svg viewBox="0 0 24 24" style={{ position: "absolute", left: 286 * k, top: 22.6 * k, width: 19 * k, height: 19 * k, opacity: ui }}><path d={PLANE} fill="#0A0A0B" transform="rotate(90 12 12)" /></svg>
        </Phone>
      </div>
      <AbsoluteFill style={{ background: "linear-gradient(0deg, rgba(6,8,12,.88) 4%, rgba(6,8,12,.5) 16%, transparent 30%)", opacity: clamp((f - a) / 10) * (1 - t) }} />
      {f >= EV.mark && (
        <div style={{ position: "absolute", left: 150, top: 352, color: "#fff" }}>
          <div style={{ fontSize: 196, fontWeight: 600, letterSpacing: 8, lineHeight: 1, display: "flex", alignItems: "baseline" }}>
            <Rise f={name + 2} by="letter" each={2.5} dur={26} text="SUMMIT" />
            <span style={{ width: 30, height: 30, borderRadius: 15, background: C.orange, marginLeft: 2, opacity: clamp((name - 14) / 4), transform: `scale(${expoOut(prog(name, 14, 34)) + 0.5 * Math.exp(-Math.max(0, name - 14) / 8)})`, boxShadow: "0 0 44px 7px rgba(255,90,31,.55)" }} />
          </div>
          <div style={{ fontSize: 88, fontWeight: 300, letterSpacing: -1.6, marginTop: 34 }}>{f >= beat(50) && <Rise f={f - beat(50) + 3} each={5} dur={18} text="No signal needed." />}</div>
        </div>
      )}
      <div style={{ position: "absolute", left: 156, bottom: 84, fontSize: 33, color: "rgba(255,255,255,.86)", opacity: clamp((f - (a + 10)) / 10), textShadow: "0 1px 18px rgba(0,0,0,.9)" }}>
        Real app and map. Scripted voice and answers.
        <div style={{ fontFamily: MONO, fontSize: 25, marginTop: 12, color: "rgba(255,255,255,.66)", opacity: clamp((f - beat(48)) / 10) }}>Map © swisstopo, OpenStreetMap · SLF</div>
      </div>
    </AbsoluteFill>
  );
};
