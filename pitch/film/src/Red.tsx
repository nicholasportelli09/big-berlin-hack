import React from "react";
import { AbsoluteFill } from "remotion";
import { EV, at, beat, to } from "../timeline.mjs";
import { C, Phone, Rise, Shot, expoIn, expoOut, inOut, keys, lerp, prog } from "./kit";

/** The app's emergency report, as it is. Position first, then 1414. */
export const Red: React.FC<{ f: number }> = ({ f }) => {
  const t = f - at("red"), u = prog(f, at("red"), to("red"));
  const hit = Math.exp(-t / 7), pulse = Math.exp(-((t % 64.28) / 64.28) * 5);
  const W = keys(f, [[at("red"), 1130], [EV.call - 6, 1180, (x) => x], [EV.call + 16, 1250, inOut], [to("red"), 1290, (x) => x]]);
  const k = W / 402;
  // the point of the screen (pt) that the lens looks at
  const cy = keys(f, [[at("red"), 300], [EV.call - 8, 322, (x) => x], [EV.call + 18, 640, inOut], [to("red"), 655, (x) => x]]);
  const cx = keys(f, [[at("red"), 186], [EV.call - 8, 200, (x) => x], [EV.call + 18, 205, inOut], [to("red"), 206, (x) => x]]);
  const v = Math.abs(cy - keys(f - 1, [[at("red"), 300], [EV.call - 8, 322, (x) => x], [EV.call + 18, 640, inOut], [to("red"), 655, (x) => x]])) * k;
  const leave = expoIn(prog(f, to("red") - 12, to("red")));
  return (
    <AbsoluteFill style={{ background: `radial-gradient(120% 120% at 66% 34%, #F0382C 0%, ${C.sos} 34%, #b3160f 72%, #7a0f0a 100%)`, perspective: 2100, perspectiveOrigin: "40% 50%" }}>
      <AbsoluteFill style={{ background: `radial-gradient(60% 70% at 70% 50%, rgba(255,120,100,${0.22 * pulse + 0.2 * hit}), transparent 70%)` }} />
      <div style={{ position: "absolute", left: 0, top: 0, transform: `translate3d(${1395 - cx * k - 32 + hit * 70}px, ${560 - cy * k}px, 0) rotateY(${lerp(-17, -11, u)}deg) rotateX(${lerp(7, 3, u)}deg) rotateZ(${lerp(2.4, 1.2, u)}deg) scale(${1 + hit * 0.05 - leave * 0.05})`, transformOrigin: `${cx * k}px ${cy * k}px`, filter: v > 3 ? `blur(${Math.min(5, v * 0.09)}px)` : undefined }}>
        <Phone w={W} shadow="0 80px 180px rgba(30,0,0,.6), 0 20px 50px rgba(30,0,0,.45)"><Shot src="app/emergency-2.png" /></Phone>
      </div>
      <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(150,18,11,.96) 0%, rgba(150,18,11,.8) 30%, transparent 47%)" }} />
      <div style={{ position: "absolute", left: 112, top: 458, color: "#fff", fontSize: 116, fontWeight: 300, letterSpacing: -3.6, display: "flex", alignItems: "baseline" }}>
        <Rise f={t + 8} dur={12} text="Emergency" />
        <span style={{ width: 22, height: 22, borderRadius: 11, marginLeft: 10, background: "#fff", boxShadow: `0 0 ${20 + 50 * pulse}px ${4 + 14 * pulse}px rgba(255,255,255,${0.25 + 0.35 * pulse})` }} />
      </div>
      <AbsoluteFill style={{ boxShadow: "inset 0 0 320px rgba(60,0,0,.4)" }} />
    </AbsoluteFill>
  );
};
