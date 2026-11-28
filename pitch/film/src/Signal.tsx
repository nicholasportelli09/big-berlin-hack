import React from "react";
import { AbsoluteFill } from "remotion";
import { EV, beat } from "../timeline.mjs";
import { C, MONO, Rise, clamp, expoIn, expoOut, inOut, keys, lerp, prog } from "./kit";

const SF = "-apple-system, 'SF Pro Display', 'Helvetica Neue', sans-serif";
/** Macro on a phone's status bar. The bars go one per beat; the last one is the orange dot the film carries. */
export const Signal: React.FC<{ f: number }> = ({ f }) => {
  const out = expoIn(prog(f, beat(6.9), beat(8) + 10));
  const u = prog(f, 0, beat(8));
  const open = expoOut(prog(f, -10, 40));
  const ns = expoOut(prog(f, EV.noService, EV.noService + 22));
  const bar = (i: number) => { const off = EV.barsOff[3 - i]; return f < off ? 1 : lerp(1, 0.13, expoOut(prog(f, off, off + 14))); };
  const flick = (i: number) => { const off = EV.barsOff[3 - i]; const d = f - off; return d > -7 && d < 0 ? (d % 3 === 0 ? 0.35 : 1) : 1; };
  return (
    <AbsoluteFill style={{ opacity: 1 - out, perspective: 1700, perspectiveOrigin: "52% 45%" }}>
      <AbsoluteFill style={{ background: "#05070b", opacity: 1 - inOut(prog(f, beat(6), beat(7.2))) }} />
      <div style={{ position: "absolute", left: -330, top: -20, width: 2500, height: 1700, transform: `translate3d(${lerp(70, -130, u) - out * 300}px, ${lerp(24, -28, u) - out * 620}px, ${lerp(-70, 150, u) + out * 500}px) rotateY(${lerp(-19, -13, u)}deg) rotateX(${lerp(13, 9, u)}deg) rotateZ(-2.5deg)`, borderRadius: 260, background: "linear-gradient(160deg,#17191d 0%,#090a0d 30%,#050608 70%)", boxShadow: "inset 0 0 0 5px #34373d, inset 0 0 0 16px #0a0b0d, inset 0 0 0 18px rgba(255,255,255,.07), 0 0 140px rgba(90,120,200,.10)", opacity: open }}>
        {/* the light along the glass edge */}
        <div style={{ position: "absolute", inset: 0, borderRadius: 260, background: `linear-gradient(${lerp(96, 118, u)}deg, transparent ${lerp(6, 62, u)}%, rgba(170,195,255,.15) ${lerp(18, 74, u)}%, transparent ${lerp(32, 88, u)}%)` }} />
        <div style={{ position: "absolute", left: 860, top: 150, width: 760, height: 218, borderRadius: 109, background: "#000", boxShadow: "inset 0 0 0 2px rgba(255,255,255,.045)" }} />
        <div style={{ position: "absolute", left: 470, top: 190, fontFamily: SF, fontWeight: 600, fontSize: 118, color: "#fff", letterSpacing: -1 }}>9:41</div>
        <div style={{ position: "absolute", left: 1700, top: 182, width: 420, height: 160 }}>
          {[0, 1, 2, 3].map((i) => {
            const h = [52, 82, 114, 148][i];
            return <div key={i} style={{ position: "absolute", left: 10 + i * 56, bottom: 8, width: 40, height: h, borderRadius: 11, background: "#fff", opacity: bar(i) * flick(i) * (1 - ns), transform: `scaleY(${lerp(0.72, 1, bar(i))})`, transformOrigin: "50% 100%", boxShadow: bar(i) > 0.5 ? "0 0 46px rgba(255,255,255,.28)" : undefined }} />;
          })}
          <div style={{ position: "absolute", left: 4, top: 46, whiteSpace: "nowrap", fontFamily: SF, fontWeight: 600, fontSize: 74, letterSpacing: -1, color: "#fff", opacity: ns * 0.92, filter: ns < 0.97 ? `blur(${(1 - ns) * 9}px)` : undefined }}>No Service</div>
        </div>
      </div>
      <AbsoluteFill style={{ opacity: 1 - inOut(prog(f, beat(6), beat(7.2))), background: "linear-gradient(0deg, rgba(5,7,11,.92) 6%, rgba(5,7,11,.45) 46%, transparent 70%)" }} />
      {/* type */}
      <div style={{ position: "absolute", left: 150, top: 545, color: "#fff", transform: `translateY(${-out * 220}px)` }}>
        <div style={{ fontSize: 112, fontWeight: 300, letterSpacing: -3.4, lineHeight: 1.1, opacity: keys(f, [[0, 1], [EV.noService, 1], [EV.noService + 20, 0.42]]) }}>{f >= 4 && <Rise f={f - 4} each={4} dur={20} text="36 rescue patients a day." />}</div>
        <div style={{ fontSize: 112, fontWeight: 500, letterSpacing: -3.4, lineHeight: 1.22, marginTop: 14, height: 140 }}>{f >= EV.noService && <><Rise f={f - EV.noService} each={5} dur={18} text="No signal" /><span style={{ display: "inline-block", width: 22, height: 22, borderRadius: 11, marginLeft: 12, background: C.orange, opacity: f < EV.contours - 6 ? clamp((f - EV.noService - 8) / 6) : 0, transform: `scale(${expoOut(prog(f, EV.noService + 8, EV.noService + 26))})`, boxShadow: "0 0 34px 5px rgba(255,90,31,.5)" }} /></>}</div>
      </div>
      <div style={{ position: "absolute", left: 156, top: 900, fontFamily: MONO, fontSize: 32, color: "rgba(255,255,255,.66)", opacity: clamp((f - beat(1)) / 14) }}>Rega, 2025</div>
    </AbsoluteFill>
  );
};
