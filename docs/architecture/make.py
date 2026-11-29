"""Draws docs/architecture/architecture.svg. Every box is something in the code; scores from model/specialists/RESULTS.md."""
from html import escape
from pathlib import Path
W, H = 1400, 1720
BLUE, ORANGE, PURPLE, TEAL, GREEN, PINK, GREY = "#4c86f0", "#f0a03c", "#a05cf5", "#45b3a0", "#58c06a", "#e0559b", "#8b8f98"
out = []
def rect(x, y, w, h, c, fill=0.10, dash=False, r=16, sw=1.6):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}" fill-opacity="{fill}" stroke="{c}" stroke-width="{sw}"{" stroke-dasharray=\'7 6\'" if dash else ""}/>')
def text(x, y, s, size=17, c="#b4b7bd", w=400, a="middle", sp=0):
    out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{w}" text-anchor="{a}"{f" letter-spacing=\'{sp}\'" if sp else ""}>{escape(s)}</text>')
def box(x, y, w, h, c, title, *lines, score=None, ts=22, ls=16.5, **k):
    rect(x, y, w, h, c, **k)
    n = len(lines) + (1 if score else 0); lh = ls + 6.5
    top = y + (h - (ts + n * lh)) / 2 + ts * 0.82
    text(x + w / 2, top, title, ts, "#f4f5f7", 600)
    for i, l in enumerate(lines): text(x + w / 2, top + (i + 1) * lh + 1, l, ls)
    if score: text(x + w / 2, top + (len(lines) + 1) * lh + 3, score, 17, c, 600)
def arrow(pts, c=GREY, dash=False):
    d = "M" + " L".join(f"{x} {y}" for x, y in pts)
    out.append(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="1.8" marker-end="url(#a)"{" stroke-dasharray=\'6 6\'" if dash else ""}/>')

text(W / 2, 46, "SUMMIT", 30, "#f4f5f7", 600, sp=10)
text(W / 2, 78, "The models pick an action. They never write the answer. End to end: 41.8 → 90.1 % exact on 292 held-out requests.", 18)
text(W / 2, 122, "BEFORE THE TRIP, WITH SIGNAL", 14, GREY, 600, sp=2)
box(40, 138, 1320, 92, PINK, "Tavily", "reads ten official pages and searches the weather; dated quotes with their source are stored on the phone")
arrow([(W / 2, 230), (W / 2, 262)])
rect(40, 264, 1320, 1190, "#7d8794", 0.04, r=22)
text(W / 2, 296, "FULLY OFFLINE CORE, ON THE iPHONE", 16, "#f4f5f7", 600, sp=2)

A, B, C = (62, 250), (350, 570), (960, 378)
box(A[0], 318, A[1], 96, BLUE, "Buttons and SOS", "a tap, no model")
box(B[0], 318, B[1], 96, BLUE, "WhisperKit", "speech to text on the phone (English)")
box(C[0], 318, C[1], 96, BLUE, "Camera", "a photo of the ground ahead")
box(A[0] + 56, 456, A[1] - 56, 96, TEAL, "Fixed phrases", "“north up”, “close”", ts=20)
arrow([(B[0] + 60, 414), (B[0] + 60, 504), (A[0] + A[1] + 3, 504)])
text(B[0] + 72, 470, "a fixed phrase?  yes", 15, a="start")
box(C[0], 456, C[1], 96, ORANGE, "Photo check", "Qwen3.5-0.8B as is, nine yes/no questions", ls=16)
arrow([(C[0] + C[1] / 2, 414), (C[0] + C[1] / 2, 454)])

rect(336, 596, 1010, 388, PURPLE, 0.06, r=20)
text(360, 628, "TRAINED ON DISTIL LABS", 17, PURPLE, 600, a="start", sp=2)
text(360, 653, "one Qwen3.5-2B in memory, five 87 MB adapters swapped", 15.5, a="start")
text(360, 674, "per request, run by llama.cpp", 15.5, a="start")
R = (B[0] + 8, 690, B[1] - 8, 92)
box(*R, PURPLE, "Task router", "picks one or two specialists, or none; emergency always alone", score="65.4 → 97.6 %", fill=0.16, ls=16)
arrow([(B[0] + 500, 414), (B[0] + 500, 688)])
text(B[0] + 488, 440, "no", 15, a="end")
w = 178; xs = [R[0] + i * (w + 14) for i in range(3)]
for x, t, l1, l2, s in ((xs[0], "Controller", "map, layers,", "views, routes", "67.0 → 96.8 %"), (xs[1], "Knowledge", "which stored", "answer fits", "58.9 → 90.6 %"), (xs[2], "Emergency", "the rescue report", "from your words", "34.8 → 82.6 %")):
    box(x, 820, w, 142, PURPLE, t, l1, l2, score=s, fill=0.16, ts=21, ls=16)
    arrow([(x + w / 2, 782), (x + w / 2, 818)])
box(C[0] + 8, 820, C[1] - 16, 142, PURPLE, "Vision interpreter", "which hazard, how serious, what to do;", "knows place, goal, avalanche level", "in the app, held-out photos: 57 → 150 of 228", score="28.2 → 86.7 %", fill=0.16, ts=20, ls=15)
arrow([(C[0] + C[1] / 2, 552), (C[0] + C[1] / 2, 818)])
arrow([(R[0] + R[2], 736), (940, 736), (940, 366), (C[0] - 3, 366)], PURPLE, True)
text(948, 580, "asks for a photo", 14.5, a="start")

box(350, 1014, 988, 70, "#9aa3ad", "Every call is checked", "grammar while the model writes, then the schema in shared/tools.json", ts=20, ls=16)
for x in [a + w / 2 for a in xs] + [C[0] + C[1] / 2]: arrow([(x, 962), (x, 1012)])
arrow([(88, 414), (88, 1112)])
ph = A[0] + 56 + (A[1] - 56) / 2
arrow([(ph, 552), (ph, 1112)])
text(ph + 12, 800, "no model", 15, a="start")
arrow([(844, 1084), (844, 1112)])
rect(62, 1114, 1276, 168, TEAL, 0.10)
text(W / 2, 1148, "Local tools and data: where every answer comes from", 22, "#f4f5f7", 600)
items = [("GPS and compass", "position, height, Swiss grid"), ("swisstopo 3D map", "slopes, trails, route search"), ("SLF avalanche bulletin", "official, always with its date"),
         ("Knowledge packs", "hazards, first aid, gear; sourced"), ("Rescue report", "to read to 144, 1414 or 112"), ("Stored Tavily quotes", "on screen only, no model reads them")]
for i, (t, l) in enumerate(items):
    x, y = 275 + (i % 3) * 425, 1186 + (i // 3) * 54
    text(x, y, t, 18, "#e6e8eb", 600); text(x, y + 22, l, 15.5)
arrow([(375, 1282), (375, 1322)]); arrow([(1025, 1282), (1025, 1322)])
box(62, 1324, 628, 104, GREEN, "Gradium Phonon", "speaks the answer, no signal needed (English)")
box(710, 1324, 628, 104, GREEN, "Screen", "3D map, bulletin, routes, hazard marks, rescue report")
arrow([(W / 2, 1454), (W / 2, 1486)])
text(W / 2, 1512, "ONLY WHEN THERE IS SIGNAL", 14, GREY, 600, sp=2)
box(40, 1528, 428, 110, PINK, "Vonage", "after your tap, texts the report to your", "contacts; waits on the phone until then")
box(486, 1528, 428, 110, GREEN, "Gradium API", "speaks instead of Phonon; silent for", "1.5 s: Phonon says the sentence")
box(932, 1528, 428, 110, TEAL, "SLF refresh", "fetches a newer official bulletin", "when the stored one is due")
x = 190
for c, t in ((BLUE, "Input"), (PURPLE, "Trained models (untrained → fine-tuned)"), (ORANGE, "Untrained model"), (TEAL, "App code and data"), (GREEN, "Output"), (PINK, "Online service")):
    out.append(f'<circle cx="{x}" cy="1682" r="6" fill="{c}"/>'); text(x + 14, 1687, t, 15, a="start"); x += 40 + len(t) * 7.1
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="-apple-system, 'SF Pro Text', Inter, 'Segoe UI', Helvetica, Arial, sans-serif">
<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M1 1 L9 5 L1 9" fill="none" stroke="#a4a8b0" stroke-width="1.6"/></marker></defs>
<rect width="{W}" height="{H}" fill="#15161a"/>
{chr(10).join(out)}
</svg>'''
Path(__file__).with_name("architecture.svg").write_text(svg)
