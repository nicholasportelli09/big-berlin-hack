import React from "react";
import { EV, beat } from "../timeline.mjs";
import { C, Caps, Icon, MONO, PHONE_EDGE, Phone, SANS, SHADOW, SHINE, ease, glass, inOut, lerp, prog } from "./kit";
import type { IconName } from "./kit";

/** The architecture shot: the phone turns to landscape, its screen becomes the diagram, the online extras stay outside. */

// ── Poses (stage px). A: handed over at EV.breath. L: landscape, screen 1378 x 634. B: handed to the end card. ──
const A = { x: 1010, y: 540, w: 400 };
const L = { x: 960, y: 540, w: 634 };
const B = { x: 1450, y: 528, w: 420 };
const T_IN = EV.breath, T_ON = EV.arch, T_OUT = EV.end;
const MOVE_OUT = 40;   // frames of the move to pose B
const LEAVE = 8;       // frames the diagram and the outside chips take to go
const GROW = 1.6;      // the size change trails the turn, so the corners stay inside the frame
const SHRINK = 2.6;    // on the way out it leads the turn: the body stays above the small print (lowest point y 993)

const pose = (f: number) => {
  if (f <= T_ON) {
    const t = inOut(prog(f, T_IN, T_ON));
    return { x: lerp(A.x, L.x, t), y: A.y, w: lerp(A.w, L.w, t ** GROW), r: -90 * t };
  }
  if (f <= T_OUT) return { ...L, r: -90 };
  const u = inOut(prog(f, T_OUT, T_OUT + MOVE_OUT)), d = Math.max(0, f - T_OUT - MOVE_OUT);
  return { x: lerp(L.x, B.x, u) + 4 * Math.sin(d / 61), y: lerp(L.y, B.y, u) + 7 * Math.sin(d / 38), w: lerp(L.w, B.w, 1 - (1 - u) ** SHRINK), r: -90 * (1 - u) };
};
/** The kit's phone shadow, kept falling straight down while the body turns, and lighter when the phone lies flat. */
const phoneShadow = (r: number) => {
  const flat = -r / 90, a = (r * Math.PI) / 180;
  const part = (d: number, blur: number, alpha: number) => `${(d * Math.sin(a)).toFixed(2)}px ${(d * Math.cos(a)).toFixed(2)}px ${blur}px rgba(10,10,11,${alpha.toFixed(3)})`;
  return `${part(lerp(50, 26, flat), lerp(110, 80, flat), lerp(0.28, 0.13, flat))}, ${part(lerp(14, 8, flat), lerp(34, 24, flat), lerp(0.18, 0.09, flat))}`;
};

// ── The diagram, in px of the landscape screen (1378 x 634) ──
const SW = 1378, SH = 634;
const COL_X = [45, 257, 485, 813, 1101], COL_W = [168, 184, 284, 244, 232];
const TOP = 120, BLOCK = 432, GAP = 12;
const CAPS = ["", "TRAINED ON DISTIL LABS · FIVE MODELS", "", "LOCAL TOOLS AND DATA", ""];
const RISE = 20, ARRIVE = 14;

type Kind = "tall" | "model" | "chip";
type Node = { id: string; col: number; x: number; y: number; w: number; h: number; kind: Kind; icon: IconName; title: string; sub?: string; at: number; pillar?: boolean };
const stack = (col: number, kind: Kind, each: number, rows: [string, IconName, string, string?][]): Node[] => {
  const h = (BLOCK - GAP * (rows.length - 1)) / rows.length;
  return rows.map(([id, icon, title, sub], i) => ({ id, col, x: COL_X[col], y: TOP + i * (h + GAP), w: COL_W[col], h, kind, icon, title, sub, at: EV.archCols[col] + 2 + i * each, pillar: col === 1 }));
};
// The router takes what is said to three specialists; a photo goes straight to Vision, under the router.
const ROUTER_H = 3 * 99 + 2 * GAP;
const NODES: Node[] = ([
  ...stack(0, "tall", 3, [["whisper", "mic", "WhisperKit", "Voice input"], ["camera", "camera", "Camera", "Image input"]]),
  ...stack(1, "tall", 3, [["router", "route", "Task router", "Picks the\nspecialised model"]]),
  ...stack(2, "model", 3, [["controller", "nav", "Controller", "Navigation & commands"], ["emergency", "warn", "Emergency", "Rescue reports"], ["knowledge", "layers", "Knowledge", "Alpine knowledge"], ["vision", "eye", "Vision", "Photo hazard check"]]),
  ...stack(3, "chip", 2, [["gps", "locate", "GPS & compass"], ["slf", "snow", "SLF bulletins"], ["topo", "contour", "Swisstopo maps"], ["packs", "layers", "Knowledge packs"], ["cached", "check", "Cached Tavily research"], ["reports", "sms", "Emergency reports"]]),
  ...stack(4, "tall", 3, [["phonon", "speaker", "Gradium Phonon", "Offline speech"], ["visual", "look", "Visual interface", "Maps, reports\n& guidance"]]),
] as Node[]).map((n) => (n.id === "router" ? { ...n, h: ROUTER_H } : n));
const node = (id: string) => NODES.find((n) => n.id === id) as Node;
const inCol = (c: number) => NODES.filter((n) => n.col === c);

// ── Connectors: hairlines on the half pixel. Straight into and out of the router; a comb where two stacks meet. ──
type Pt = [number, number];
const snap = (v: number) => Math.floor(v) + 0.5;
const mid = (n: Node) => snap(n.y + n.h / 2);
const trunk = (c: number) => snap((COL_X[c] + COL_W[c] + COL_X[c + 1]) / 2);
const wire = (a: Node, b: Node): Pt[] => {
  const xa = a.x + a.w, xb = b.x, ya = a.pillar ? mid(b) : mid(a), yb = b.pillar ? mid(a) : mid(b);
  return ya === yb ? [[xa, ya], [xb, yb]] : [[xa, ya], [trunk(a.col), ya], [trunk(a.col), yb], [xb, yb]];
};
const length = (p: Pt[]) => p.slice(1).reduce((s, q, i) => s + Math.hypot(q[0] - p[i][0], q[1] - p[i][1]), 0);
/** The part of a polyline between two distances along it. */
const cut = (p: Pt[], from: number, to: number): Pt[] | null => {
  const out: Pt[] = [];
  let acc = 0;
  for (let i = 1; i < p.length; i++) {
    const [x0, y0] = p[i - 1], [x1, y1] = p[i], l = Math.hypot(x1 - x0, y1 - y0), s = Math.max(from, acc), e = Math.min(to, acc + l);
    if (e > s) {
      const at = (v: number): Pt => [lerp(x0, x1, (v - acc) / l), lerp(y0, y1, (v - acc) / l)];
      if (!out.length) out.push(at(s));
      out.push(at(e));
    }
    acc += l;
  }
  return out.length ? out : null;
};
const d = (p: Pt[]) => p.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(2)} ${y.toFixed(2)}`).join("");

/** The resting hairlines of one gap, drawn on from the column that is already there. */
const Links: React.FC<{ gap: number; f: number }> = ({ gap, f }) => {
  const s = EV.archCols[gap + 1], left = inCol(gap), right = inCol(gap + 1);
  if (f < s) return null;
  const lines: Pt[][] = [];
  if (left[0].pillar || right[0].pillar) {
    const t = ease(prog(f, s, s + 12));
    for (const n of (left[0].pillar ? right : left).filter((m) => m.id !== "camera" && m.id !== "vision")) { const [p, q] = left[0].pillar ? wire(left[0], n) : wire(n, right[0]); lines.push([p, [lerp(p[0], q[0], t), p[1]]]); }
  } else {
    const x = trunk(gap), ys = [...left, ...right].map(mid), c = snap(TOP + BLOCK / 2);
    const t1 = ease(prog(f, s, s + 6)), t2 = inOut(prog(f, s + 3, s + 11)), t3 = ease(prog(f, s + 8, s + 14));
    for (const n of left) lines.push([[n.x + n.w, mid(n)], [lerp(n.x + n.w, x, t1), mid(n)]]);
    if (t2 > 0) lines.push([[x, lerp(c, Math.min(...ys), t2)], [x, lerp(c, Math.max(...ys), t2)]]);
    if (t3 > 0) for (const n of right) if (n.id !== "cached") lines.push([[x, mid(n)], [lerp(x, n.x, t3), mid(n)]]); // no model reads the stored Tavily quotes
  }
  return <>{lines.map((p, i) => <path key={i} d={d(p)} stroke={C.line2} strokeWidth={1} fill="none" />)}</>;
};

// ── The signal: a short orange segment that runs the hairlines; each tile it reaches takes the active state. ──
const RUN = 22, PULSE = 36, HOLD = 12, RELAX = 8;
const sigEase = (t: number) => 0.6 * t + 0.4 * inOut(t);
const makeRun = (start: number, ids: string[]) => {
  const nodes = ids.map(node), wires = nodes.slice(1).map((n, i) => wire(nodes[i], n));
  const offs = wires.map((_, i) => wires.slice(0, i).reduce((s, w) => s + length(w), 0));
  const total = wires.reduce((s, w) => s + length(w), 0);
  const head = (f: number) => (total + PULSE) * sigEase(prog(f, start + 2, start + 2 + RUN));
  const hit = nodes.map((_, j) => {
    if (j === 0) return start;
    let g = start + 2;
    while (head(g) < offs[j - 1] + length(wires[j - 1]) && g < start + 2 + RUN) g++;
    return g;
  });
  return { start, nodes, wires, offs, total, head, hit };
};
const RUNS = [
  makeRun(EV.archRuns[0], ["whisper", "router", "emergency", "reports", "phonon"]), // the phone arrives with the report on it
  makeRun(EV.archRuns[1], ["whisper", "router", "controller", "topo", "visual"]),
  makeRun(EV.archRuns[2], ["whisper", "router", "knowledge", "slf", "phonon"]),
  makeRun(EV.archRuns[3], ["camera", "vision", "topo", "visual"]),
];
const lit = (f: number, n: Node) => Math.max(0, ...RUNS.map((r) => {
  const j = r.nodes.indexOf(n), t = j < 0 ? -1 : f - r.hit[j];
  return t < 0 ? 0 : Math.min(prog(t, 0, 3), 1 - inOut(prog(t, HOLD, HOLD + RELAX)));
}));
const Signals: React.FC<{ f: number }> = ({ f }) => (
  <>
    {RUNS.map((r, k) => {
      const end = r.start + 2 + RUN;
      if (f < r.start + 2 || f > end + 20) return null;
      const h = r.head(f), trail = 0.6 * (1 - inOut(prog(f, end + 2, end + 20)));
      return (
        <g key={k} stroke={C.orange} fill="none" strokeLinecap="round">
          {r.wires.map((w, i) => { const p = cut(w, 0, Math.min(h, r.total) - r.offs[i]); return p && <path key={"t" + i} d={d(p)} strokeWidth={2} opacity={trail} />; })}
          {f < end && r.wires.map((w, i) => { const p = cut(w, h - PULSE - r.offs[i], h - r.offs[i]); return p && <path key={"p" + i} d={d(p)} strokeWidth={4} />; })}
        </g>
      );
    })}
  </>
);

// Measured scores, untrained -> fine-tuned (exact match on the team's test requests; table from the model lane, 29 Nov).
const SCORES: Record<string, [string, string]> = { router: ["65.4%", "97.6%"], controller: ["67.0%", "96.8%"], emergency: ["34.8%", "82.6%"], knowledge: ["58.9%", "90.6%"] }; // no score on Vision: its figure is for the interpreter, mostly on written descriptions
const SCORE_ORDER = ["router", "controller", "emergency", "vision", "knowledge"];
const E2E: [string, string] = ["41.8%", "90.1%"];

// ── Tiles ──
const INK: [number, number, number] = [10, 10, 11], ORANGE: [number, number, number] = [255, 90, 31];
const mix = (t: number) => `rgb(${INK.map((v, i) => Math.round(lerp(v, ORANGE[i], t))).join(",")})`;
const arrive = (f: number, at: number, rise = RISE): React.CSSProperties => ({ opacity: prog(f, at, at + 8), transform: `translateY(${((1 - ease(prog(f, at, at + ARRIVE))) * rise).toFixed(2)}px)` });
const TEXT: React.CSSProperties = { fontFamily: SANS, color: C.ink, letterSpacing: 0, whiteSpace: "pre" };

const Tile: React.FC<{ n: Node; f: number; shadow?: boolean }> = ({ n, f, shadow }) => {
  if (f < n.at) return null;
  const radius = n.kind === "chip" ? 12 : 20;
  const pop = n.pillar ? 0 : 0.035 * lit(f, n), base = arrive(f, n.at);
  const box: React.CSSProperties = { position: "absolute", left: n.x, top: n.y, width: n.w, height: n.h, borderRadius: radius, boxSizing: "border-box", ...base, transform: `${base.transform} scale(${(1 + pop).toFixed(4)})` };
  if (shadow) return <div style={{ ...box, boxShadow: SHADOW }} />;
  const on = lit(f, n), ink = mix(on);
  const title = (size: number, lh: number) => <div style={{ ...TEXT, fontSize: size, lineHeight: `${lh}px`, fontWeight: 500 }}>{n.title}</div>;
  const sc = SCORES[n.id], st = sc ? ease(prog(f, EV.scores + SCORE_ORDER.indexOf(n.id) * 3, EV.scores + SCORE_ORDER.indexOf(n.id) * 3 + 12)) : 0;
  const sub = n.sub && (
    <div style={{ position: "relative", marginTop: 2 }}>
      <div style={{ ...TEXT, fontSize: 18, lineHeight: "22px", fontWeight: 400, color: C.ink2, opacity: 1 - st }}>{n.sub}</div>
      {sc && st > 0 && <div style={{ position: "absolute", left: 0, top: 0, fontFamily: MONO, fontSize: n.kind === "model" ? 20 : 17, lineHeight: "22px", whiteSpace: "pre", opacity: st, transform: `translateY(${((1 - st) * 8).toFixed(2)}px)` }}><span style={{ color: C.ink3 }}>{sc[0]} → </span><span style={{ color: ink, fontWeight: 500 }}>{sc[1]}</span></div>}
    </div>
  );
  return (
    <div style={{ ...box, background: C.white, border: `1px solid ${C.glassEdge}`, boxShadow: SHINE, display: "flex", ...(n.kind === "tall" ? { flexDirection: "column", justifyContent: "center", padding: "0 19px" } : { alignItems: "center", padding: n.kind === "model" ? "0 20px" : "0 16px", gap: n.kind === "model" ? 14 : 10 }) }}>
      {on > 0 && <div style={{ position: "absolute", inset: -1, borderRadius: radius, background: n.pillar ? undefined : C.orangeSoft, boxShadow: `inset 0 0 0 2px ${C.orange}`, opacity: on }} />}
      {n.kind !== "chip" && <Icon name={n.icon} size={n.kind === "model" ? 32 : 28} color={ink} style={n.kind === "tall" ? { marginBottom: 16 } : undefined} />}
      {n.kind === "tall" ? <>{title(24, 28)}{sub}</> : n.kind === "model" ? <div>{title(32, 36)}{sub}</div> : title(20, 24)}
    </div>
  );
};

const Diagram: React.FC<{ f: number }> = ({ f }) => (
  <>
    <Caps size={27} color={C.ink} style={{ position: "absolute", left: COL_X[0], top: 34, lineHeight: "32px", ...arrive(f, EV.archCols[0] - 2, 12) }}>FULLY OFFLINE CORE</Caps>
    {f >= EV.scores && (
      <div style={{ position: "absolute", right: SW - (COL_X[4] + COL_W[4]), top: 34, height: 32, display: "flex", alignItems: "center", gap: 18, ...arrive(f, EV.scores, 12) }}>
        <Caps size={15} color={C.ink2}>End to end · untrained → fine-tuned</Caps>
        <span style={{ fontFamily: MONO, fontSize: 30, lineHeight: "32px", whiteSpace: "pre" }}><span style={{ color: C.ink3 }}>{E2E[0]} → </span><span style={{ color: C.ink, fontWeight: 500 }}>{E2E[1]}</span></span>
      </div>
    )}
    {CAPS.map((c, i) => c && f >= EV.archCols[i] && <Caps key={c} size={16} color={C.ink2} style={{ position: "absolute", left: COL_X[i], top: 95, lineHeight: "18px", ...arrive(f, EV.archCols[i], 12) }}>{c}</Caps>)}
    {NODES.map((n) => <Tile key={"s" + n.id} n={n} f={f} shadow />)}
    <svg width={SW} height={SH} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
      {f >= EV.archCols[1] && <rect x={COL_X[1] - 14.5} y={80.5} width={COL_X[2] + COL_W[2] + 10 - (COL_X[1] - 14)} height={TOP + BLOCK + 40 - 80} rx={24} fill="rgba(10,10,11,.025)" stroke={C.line2} strokeWidth={1.5} opacity={prog(f, EV.archCols[1], EV.archCols[1] + 10)} />}
      {[0, 1, 2, 3].map((g) => <Links key={g} gap={g} f={f} />)}
      {f >= EV.archCols[2] && (() => { const w = wire(node("camera"), node("vision")), p = cut(w, 0, length(w) * ease(prog(f, EV.archCols[2], EV.archCols[2] + 14))); return p && <path d={d(p)} stroke={C.line2} strokeWidth={1} fill="none" />; })()}
      <Signals f={f} />
    </svg>
    {NODES.map((n) => <Tile key={n.id} n={n} f={f} />)}
    {f >= EV.archCols[2] + 12 && <div style={{ position: "absolute", left: COL_X[2], top: TOP + BLOCK + 12, fontFamily: SANS, fontSize: 19, lineHeight: "22px", color: C.ink2, whiteSpace: "pre", ...arrive(f, EV.archCols[2] + 12, 10) }}>Local inference via llama.cpp</div>}
  </>
);

// ── Outside the phone: what needs a connection. Stage px. ──
const EDGE = PHONE_EDGE(L.w), BODY_TOP = L.y - L.w / 2 - EDGE, BODY_BOTTOM = L.y + L.w / 2 + EDGE;
const LEAD = 34, CHIP_H = 78;
type Extra = { x: number; w: number; above: boolean; title: string; sub: string; at: number };
const ON = EV.archOnline;
const C4 = Math.round(L.x - SW / 2) + COL_X[3] + COL_W[3] / 2, C5 = Math.round(L.x - SW / 2) + COL_X[4] + COL_W[4] / 2; // over the data, under the data and the output
const EXTRAS: Extra[] = [
  { x: C4 - 136, w: 272, above: true, title: "Tavily", sub: "Online research, cached", at: ON + 2 },
  { x: C4 - 132, w: 264, above: false, title: "Vonage", sub: "Share incident reports", at: ON + 7 },
  { x: C5 - 132, w: 264, above: false, title: "Gradium API", sub: "Online real-time voice", at: ON + 10 },
];
const EXTRA_CAPS = [
  { right: C4 - 136 - 20, above: true, text: "BEFORE DEPARTURE", at: ON },
  { right: C4 - 132 - 20, above: false, text: "WHEN CONNECTIVITY IS AVAILABLE", at: ON + 5 },
];
const chipTop = (above: boolean) => (above ? Math.round(BODY_TOP) - LEAD - CHIP_H : Math.round(BODY_BOTTOM) + LEAD);

const Outside: React.FC<{ f: number }> = ({ f }) => {
  if (f < ON) return null;
  const go = prog(f, T_OUT - 8, T_OUT), away = go * go; // gone before the phone turns
  const leave = (above: boolean): React.CSSProperties => ({ position: "absolute", opacity: 1 - go, transform: `translateY(${((above ? 1 : -1) * 22 * away).toFixed(2)}px)` });
  return (
    <>
      {EXTRA_CAPS.map((c) => f >= c.at && (
        <div key={c.text} style={{ ...leave(c.above), right: 1920 - c.right, top: chipTop(c.above), height: CHIP_H, display: "flex", alignItems: "center" }}>
          <Caps size={17} color={C.ink2} style={arrive(f, c.at, 16)}>{c.text}</Caps>
        </div>
      ))}
      {EXTRAS.map((e) => {
        if (f < e.at) return null;
        const top = chipTop(e.above), lead = LEAD * ease(prog(f, e.at + 6, e.at + 18));
        return (
          <div key={e.title} style={{ ...leave(e.above), left: e.x, top, width: e.w, height: CHIP_H }}>
            <svg width={1} height={LEAD} style={{ position: "absolute", left: e.w / 2, top: e.above ? CHIP_H : -LEAD, overflow: "visible" }}>
              <line x1={0.5} x2={0.5} y1={e.above ? 0 : LEAD} y2={e.above ? lead : LEAD - lead} stroke={C.ink3} strokeWidth={1.5} strokeDasharray="5 5" />
            </svg>
            <div style={{ ...glass("strong", false), border: `1.5px dashed ${C.ink3}`, boxShadow: "none", position: "absolute", inset: 0, boxSizing: "border-box", borderRadius: 16, padding: "0 18px", display: "flex", flexDirection: "column", justifyContent: "center", ...arrive(f, e.at, 16) }}>
              <div style={{ ...TEXT, fontSize: 25, lineHeight: "30px", fontWeight: 500 }}>{e.title}</div>
              <div style={{ ...TEXT, fontSize: 19, lineHeight: "24px", fontWeight: 400, color: C.ink2 }}>{e.sub}</div>
            </div>
          </div>
        );
      })}
    </>
  );
};

/** A screen laid out at 402 x 874 pt, scaled to the phone's screen. */
const Screen: React.FC<{ k: number; opacity?: number; children: React.ReactNode }> = ({ k, opacity = 1, children }) => (
  <div style={{ position: "absolute", left: 0, top: 0, width: 402, height: 874, transform: `scale(${k})`, transformOrigin: "0 0", opacity }}>{children}</div>
);

export const Arch: React.FC<{ f: number; before?: React.ReactNode; after?: React.ReactNode }> = ({ f, before, after }) => {
  if (f < T_IN) return null;
  const p = pose(f), k = p.w / 402, edge = PHONE_EDGE(p.w), bw = p.w + 2 * edge, bh = 874 * k + 2 * edge;
  const snow = prog(f, EV.archCols[0] - 8, EV.archCols[0] + 1), next = prog(f, T_OUT + 1, T_OUT + 12); // the screen is never empty: the report stays through the turn, the map is back as the diagram goes
  const go = prog(f, T_OUT, T_OUT + LEAVE), still = p.r === -90 && go === 0;
  return (
    <div style={{ position: "absolute", left: 0, top: 0, width: 1920, height: 1080, overflow: "hidden", fontFamily: SANS }}>
      <div style={{ position: "absolute", left: p.x - bw / 2, top: p.y - bh / 2, transform: p.r ? `rotate(${p.r}deg)` : undefined }}>
        <Phone w={p.w} shadow={phoneShadow(p.r)}>
          {snow < 1 && <Screen k={k}>{before}</Screen>}
          {snow > 0 && <div style={{ position: "absolute", inset: 0, background: C.snow, opacity: snow }} />}
          {next > 0 && <Screen k={k} opacity={next}>{after}</Screen>}
        </Phone>
      </div>
      <Outside f={f} />
      {f >= EV.archCols[0] - 2 && go < 1 && (
        <div style={{ position: "absolute", left: Math.round(p.x - SW / 2), top: Math.round(p.y - SH / 2), width: SW, height: SH, opacity: 1 - go, transform: still ? undefined : `rotate(${p.r + 90}deg) scale(${(p.w / L.w) * (1 - 0.05 * go * go)})` }}>
          <Diagram f={f} />
        </div>
      )}
    </div>
  );
};
