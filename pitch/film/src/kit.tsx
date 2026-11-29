import React from "react";
import { Easing, Img, delayRender, continueRender, staticFile } from "remotion";
// The product's own icon set: the film draws no icon of its own.
import { icon } from "../../../terrain/src/ui/icons.js";

/** Summit brand tokens: terrain/src/ui/app.css and ios/Summit/Theme/Theme.swift (main glass/white, second orange, third black). */
export const C = {
  white: "#FFFFFF", snow: "#F4F6F8", sky: "#CCDEF0",
  glass: "rgba(255,255,255,.26)", glassPanel: "rgba(255,255,255,.6)", glassStrong: "rgba(255,255,255,.84)", glassEdge: "rgba(255,255,255,.62)",
  ink: "#0A0A0B", ink2: "rgba(10,10,11,.66)", ink3: "rgba(10,10,11,.5)", line: "rgba(10,10,11,.1)", line2: "rgba(10,10,11,.22)",
  orange: "#FF5A1F", orangeInk: "#C2410C", orangeSoft: "rgba(255,90,31,.12)",
  sos: "#E2231A", sosBg: "#140504", sosLine: "#6B2A24",
};
export const SHINE = "inset 0 1px 0 rgba(255,255,255,.75), inset 0 -1px 0 rgba(255,255,255,.12)";
export const SHADOW = "0 6px 24px rgba(10,10,11,.16)";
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
/** The kit's one ease (app.css --ease), and its in-out partner for moves that both start and stop on screen. */
export const ease = Easing.bezier(0.2, 0.8, 0.2, 1);
export const inOut = Easing.bezier(0.6, 0, 0.2, 1);
export const easeIn = Easing.bezier(0.7, 0, 0.84, 0);
export const keys = (f: number, ks: [number, number, ((t: number) => number)?][]) => {
  if (f <= ks[0][0]) return ks[0][1];
  for (let i = 1; i < ks.length; i++) if (f <= ks[i][0]) return lerp(ks[i - 1][1], ks[i][1], (ks[i][2] ?? inOut)(prog(f, ks[i - 1][0], ks[i][0])));
  return ks[ks.length - 1][1];
};
/** Glass as the product draws it: panel (cards, chips) or button (floating circles). */
export const glass = (kind: "panel" | "button" | "strong" = "panel", blur = true): React.CSSProperties => ({
  background: kind === "button" ? C.glass : kind === "strong" ? C.glassStrong : C.glassPanel,
  backdropFilter: blur ? `blur(${kind === "button" ? 22 : 30}px) saturate(180%)` : undefined,
  WebkitBackdropFilter: blur ? `blur(${kind === "button" ? 22 : 30}px) saturate(180%)` : undefined,
  border: `1px solid ${C.glassEdge}`, boxShadow: `${SHINE}, ${SHADOW}`, color: C.ink,
});
export type IconName = keyof typeof icon;
export const Icon: React.FC<{ name: IconName; size: number; color?: string; style?: React.CSSProperties }> = ({ name, size, color = "currentColor", style }) => (
  <span style={{ display: "inline-block", width: size, height: size, color, lineHeight: 0, flex: "none", ...style }} dangerouslySetInnerHTML={{ __html: icon[name].replace("<svg ", `<svg width="${size}" height="${size}" `) }} />
);
/** The wordmark as the app sets it: caps, Geist Light, half an em of tracking. */
export const Wordmark: React.FC<{ size: number; color?: string; style?: React.CSSProperties; children?: React.ReactNode }> = ({ size, color = C.ink, style, children }) => (
  <span style={{ fontFamily: SANS, fontWeight: 300, fontSize: size, letterSpacing: "0.5em", marginRight: "-0.5em", color, whiteSpace: "pre", ...style }}>{children ?? "SUMMIT"}</span>
);
/** Small caps label: 500, +0.14em (app.css). */
export const Caps: React.FC<{ size?: number; color?: string; style?: React.CSSProperties; children: React.ReactNode }> = ({ size = 13, color = C.ink3, style, children }) => (
  <span style={{ fontFamily: SANS, fontWeight: 500, fontSize: size, letterSpacing: "0.14em", textTransform: "uppercase", color, whiteSpace: "pre", ...style }}>{children}</span>
);
/** The talk button: a glass circle with a 1.5 px orange ring; filled orange with two 1 px rings while listening. `t` = frames since the press. */
export const TalkButton: React.FC<{ size: number; on?: boolean; t?: number; blur?: boolean; style?: React.CSSProperties }> = ({ size, on = false, t = 0, blur = true, style }) => {
  const k = size / 84;
  const ring = (d: number) => { const u = (((t - d) % 84) + 84) % 84 / 84; return <div style={{ position: "absolute", inset: 0, borderRadius: "50%", border: `${Math.max(1, k)}px solid ${C.orange}`, transform: `scale(${1 + 0.9 * (1 - (1 - u) ** 2)})`, opacity: 0.7 * (1 - u) }} />; };
  return (
    <div style={{ position: "relative", width: size, height: size, borderRadius: "50%", display: "grid", placeItems: "center", ...glass("button", blur), background: on ? C.orange : C.glass, border: `${1.5 * k}px solid ${C.orange}`, boxShadow: `0 0 0 ${6 * k}px rgba(255,90,31,.1), ${SHINE}, ${SHADOW}`, color: on ? "#fff" : C.orange, ...style }}>
      {on && ring(0)}{on && ring(42)}
      <Icon name="mic" size={32 * k} />
    </div>
  );
};
/** Words rise out of their own baseline, one after another, on the kit's ease. No blur, no shadow. */
export const Rise: React.FC<{ f: number; text: string; each?: number; dur?: number; style?: React.CSSProperties; by?: "word" | "letter" }> = ({ f, text, each = 3, dur = 22, style, by = "word" }) => (
  <span style={{ whiteSpace: "pre", ...style }}>
    {(by === "word" ? text.split(/(?<= )/) : [...text]).map((w, i) => {
      const t = ease(prog(f - i * each, 0, dur));
      return <span key={i} style={{ display: "inline-block", whiteSpace: "pre", opacity: clamp((f - i * each) / 6), transform: `translateY(${(1 - t) * 0.42}em)` }}>{w}</span>;
    })}
  </span>
);
/** A clean iPhone body around a 402 x 874 pt screen. `w` is the screen's width in px. */
export const Phone: React.FC<{ w: number; children: React.ReactNode; shadow?: string; style?: React.CSSProperties }> = ({ w, children, shadow = "0 50px 110px rgba(10,10,11,.28), 0 14px 34px rgba(10,10,11,.18)", style }) => {
  const k = w / 402, h = 874 * k, r = 58 * k, b = 7.5 * k, m = 3.2 * k;
  return (
    <div style={{ position: "relative", width: w + 2 * (b + m), height: h + 2 * (b + m), borderRadius: r + b + m, boxShadow: shadow, background: "linear-gradient(115deg,#c9cbd0 0%,#f4f5f6 9%,#b4b6bb 22%,#dcdde0 48%,#a9abb0 72%,#eeeff0 90%,#bfc1c5 100%)", ...style }}>
      <div style={{ position: "absolute", inset: m, borderRadius: r + b, background: "#020203" }} />
      <div style={{ position: "absolute", left: b + m, top: b + m, width: w, height: h, borderRadius: r, overflow: "hidden", background: C.sky }}>{children}</div>
    </div>
  );
};
export const PHONE_EDGE = (w: number) => (w / 402) * 10.7; // body thickness around the screen
export const Shot: React.FC<{ src: string; style?: React.CSSProperties }> = ({ src, style }) => <Img src={FOOT + src} style={{ position: "absolute", width: "100%", height: "100%", ...style }} />;
