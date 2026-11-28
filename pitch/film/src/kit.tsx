import React from "react";
import { Easing, Img, delayRender, continueRender, staticFile } from "remotion";

/** Brand tokens from ios/Summit/Theme/Theme.swift. */
export const C = { snow: "#F4F6F8", glassEdge: "rgba(255,255,255,.62)", orange: "#FF5A1F", ink: "#0A0A0B", ink2: "rgba(10,10,11,.66)", sos: "#E2231A", sosBg: "#140504", sosLine: "#6B2A24" };
export const SANS = "Geist";
export const MONO = "Geist Mono";
const faces: [string, string, string][] = [[SANS, "200", "Geist-ExtraLight"], [SANS, "300", "Geist-Light"], [SANS, "400", "Geist-Regular"], [SANS, "500", "Geist-Medium"], [SANS, "600", "Geist-SemiBold"], [MONO, "400", "GeistMono-Regular"], [MONO, "500", "GeistMono-Medium"]];
if (typeof document !== "undefined") {
  const h = delayRender("fonts");
  Promise.all(faces.map(([f, w, n]) => new FontFace(f, `url(${staticFile(n + ".woff2")})`, { weight: w }).load().then((x) => (document.fonts as unknown as { add: (f: FontFace) => void }).add(x)))).then(() => continueRender(h));
}
/** Footage is served by tools/serve.mjs, outside the bundle (gigabytes of frames). */
export const FOOT = "http://127.0.0.1:4410/";
export const pad = (n: number) => String(n).padStart(5, "0");
export const clamp = (v: number, a = 0, b = 1) => Math.max(a, Math.min(b, v));
export const prog = (f: number, a: number, b: number) => clamp((f - a) / (b - a));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const expoOut = Easing.bezier(0.16, 1, 0.3, 1);
export const expoIn = Easing.bezier(0.7, 0, 0.84, 0);
export const inOut = Easing.bezier(0.65, 0, 0.2, 1);
export const soft = Easing.bezier(0.33, 0, 0.15, 1);
export const keys = (f: number, ks: [number, number, ((t: number) => number)?][]) => {
  if (f <= ks[0][0]) return ks[0][1];
  for (let i = 1; i < ks.length; i++) if (f <= ks[i][0]) return lerp(ks[i - 1][1], ks[i][1], (ks[i][2] ?? inOut)(prog(f, ks[i - 1][0], ks[i][0])));
  return ks[ks.length - 1][1];
};
/** Words rise out of their own baseline, one after another; blur only while moving. */
export const Rise: React.FC<{ f: number; text: string; each?: number; dur?: number; style?: React.CSSProperties; by?: "word" | "letter" }> = ({ f, text, each = 4, dur = 18, style, by = "word" }) => (
  <span style={{ whiteSpace: "pre", ...style }}>
    {(by === "word" ? text.split(/(?<= )/) : [...text]).map((w, i) => {
      const t = expoOut(prog(f - i * each, 0, dur));
      return <span key={i} style={{ display: "inline-block", whiteSpace: "pre", opacity: clamp((f - i * each) / 5), transform: `translateY(${(1 - t) * 0.5}em)`, filter: t < 0.97 ? `blur(${(1 - t) * 10}px)` : undefined }}>{w}</span>;
    })}
  </span>
);
/** A clean iPhone body around a 402 x 874 pt screen. `w` is the screen's width in px. */
export const Phone: React.FC<{ w: number; children: React.ReactNode; dark?: boolean; shadow?: string }> = ({ w, children, shadow = "0 60px 140px rgba(0,0,0,.5), 0 18px 40px rgba(0,0,0,.35)" }) => {
  const k = w / 402, h = 874 * k, r = 58 * k, b = 7.5 * k, m = 3.2 * k;
  return (
    <div style={{ position: "relative", width: w + 2 * (b + m), height: h + 2 * (b + m), borderRadius: r + b + m, boxShadow: shadow, background: "linear-gradient(115deg,#8d8f94 0%,#e9eaec 9%,#6d6f74 22%,#a9abb0 48%,#5c5e63 72%,#d7d8db 90%,#77797e 100%)" }}>
      <div style={{ position: "absolute", inset: m, borderRadius: r + b, background: "#020203", boxShadow: `inset 0 0 ${2 * k}px ${0.6 * k}px rgba(255,255,255,.14)` }} />
      <div style={{ position: "absolute", left: b + m, top: b + m, width: w, height: h, borderRadius: r, overflow: "hidden", background: "#000" }}>{children}</div>
    </div>
  );
};
export const Shot: React.FC<{ src: string; style?: React.CSSProperties }> = ({ src, style }) => <Img src={FOOT + src} style={{ position: "absolute", width: "100%", height: "100%", ...style }} />;
/** The object that runs through the film: the app's orange dot. */
export const Dot: React.FC<{ x: number; y: number; r: number; color?: string; glow?: number; ring?: number; stretch?: [number, number] }> = ({ x, y, r, color = C.orange, glow = 1, stretch = [0, 0] }) => {
  const v = Math.hypot(...stretch), a = Math.atan2(stretch[1], stretch[0]);
  return <div style={{ position: "absolute", left: x - r, top: y - r, width: 2 * r, height: 2 * r, borderRadius: "50%", background: color, transform: `rotate(${a}rad) scale(${1 + v / (r * 5)}, ${1 / (1 + v / (r * 14))})`, boxShadow: glow ? `0 0 ${r * 2.2 * glow}px ${r * 0.35 * glow}px rgba(255,90,31,${0.5 * glow})` : undefined }} />;
};
