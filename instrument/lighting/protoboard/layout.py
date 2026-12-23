"""Draw the toolhead adapter protoboard placement (top view). Run: python3 layout.py"""
from pathlib import Path

P = 2.54                       # grid pitch, mm
COLS, ROWS = 54, 33
S, M = 20, 50                  # px per pitch, margin
HERE = Path(__file__).parent
out, boxes = [], {}

def X(x): return M + x * S
def Y(y): return M + 30 + y * S
def text(x, y, t, size=11, anchor="middle", color="#111", bold=False):
    out.append(f'<text x="{X(x):.1f}" y="{Y(y):.1f}" font-size="{size}" text-anchor="{anchor}" '
               f'fill="{color}" font-weight="{"bold" if bold else "normal"}">{t}</text>')
def body(name, x0, y0, x1, y1, fill, dash=False, check=True):
    if check: boxes[name] = (x0, y0, x1, y1)
    d = ' stroke-dasharray="6 4"' if dash else ""
    out.append(f'<rect x="{X(x0):.1f}" y="{Y(y0):.1f}" width="{(x1-x0)*S:.1f}" height="{(y1-y0)*S:.1f}" '
               f'rx="4" fill="{fill}" fill-opacity="0.75" stroke="#333"{d}/>')
HOLES = set()
def pin(x, y, color="#b8860b"):
    HOLES.add((x, y))
    out.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="5" fill="{color}" stroke="#333"/>')

def header(ref, label, x, y, n, vertical=False, skip=(), fill="#cfd8dc"):
    dx, dy = (0, 1) if vertical else (1, 0)
    body(ref, x - .5, y - .5, x + dx * (n - 1) + .5, y + dy * (n - 1) + .5, fill)
    for i in range(n):
        pin(x + dx * i, y + dy * i, "#fff" if i in skip else "#b8860b")
    pin(x, y, "#d32f2f")       # pin 1
    if vertical: text(x + 1, y + (n - 1) / 2 + .2, f"{ref} {label}", anchor="start")
    else:        text(x + (n - 1) / 2, y - .8, f"{ref} {label}")

def left_header(ref, label, x, y, n, fill="#cfd8dc"):
    """Vertical header on the right edge, labelled on its left."""
    body(ref, x - .5, y - .5, x + .5, y + n - .5, fill)
    for i in range(n):
        pin(x, y + i, "#d32f2f" if i == 0 else "#b8860b")
    if label: text(x - .8, y + (n - 1) / 2 + .2, f"{ref} {label}", anchor="end")

# LED banks, left to right
for k, colour in enumerate(("blue", "lime", "green", "red-orange"), 1):
    x0 = 10 * (k - 1)
    header(f"J1{k}", f"LED{k}", x0 + 1, 1, 2)   # straight above L+ and L−
    w = 21 / P
    pin_y = 10
    bottom = pin_y + 2.0 / P
    body(f"U{2*k}", x0, bottom - w, x0 + w, bottom, "#90caf9")
    text(x0 + w / 2, 5, f"U{2*k} BuckPuck", 13, bold=True)
    text(x0 + w / 2, 6, f"bank {k}: {colour}")
    for off, name in zip((1, 2, 3, 4, 5, 7), ("L+", "L−", "CTL", "REF", "V+", "V−")):
        pin(x0 + off, pin_y, "#d32f2f" if name == "V−" else "#b8860b")
        text(x0 + off, pin_y - .55, name, 9)
    # optocoupler: transistor side (pins 3, 4) up, LED side (1, 2) down
    body(f"U{2*k+1}", x0 + .5, 13.2, x0 + 2.5, 15.8, "#424242")
    for x in (x0 + 1, x0 + 2):
        pin(x, 13); pin(x, 16)
    text(x0 + 1.5, 14.7, f"U{2*k+1}", color="#fff")
    text(x0 + 1.5, 12.4, "4   3", 9)
    text(x0 + 3, 16.2, "1 2", 9)
    body(f"Q{k}", x0 + 2.5, 12.3, x0 + 5.5, 13.6, "#757575")   # C B E, left to right
    for x, c in ((x0 + 3, "C"), (x0 + 4, "B"), (x0 + 5, "E")):
        pin(x, 13); text(x, 14.1, c, 9)
    text(x0 + 4, 11.95, f"Q{k} 2N3906")
    body(f"R{2*k}", x0 + 4.6, 14.6, x0 + 7.4, 15.4, "#ffe0b2")
    pin(x0 + 4, 15); pin(x0 + 8, 15); text(x0 + 6, 16.2, f"R{2*k} 4.7k")
    body(f"R{2*k-1}", x0 + 1.6, 17.6, x0 + 4.4, 18.4, "#ffe0b2")
    pin(x0 + 1, 18); pin(x0 + 5, 18); text(x0 + 6.8, 18.2, f"R{2*k-1} 330")

# 24 V: top right
body("F1", 50.8, .8, 53.2, 9.2, "#fff9c4"); pin(52, 1); pin(52, 9)
text(50.4, 4.7, "F1 fuse", anchor="end"); text(50.4, 5.7, "3 A max", anchor="end")
header("J20", "24 V out", 43, 1, 4)
out.append(f'<circle cx="{X(44)}" cy="{Y(7)}" r="{5/P*S:.1f}" fill="#b0bec5" stroke="#333"/>')
boxes["C1"] = (42, 5, 46, 9); pin(43, 7, "#d32f2f"); pin(45, 7); text(44, 6, "C1 220 µF")
# buck module on the boundary: 24 V pads up, 5 V pads down
body("U1", 44.5 - 12.3/P/2, 14 - 17.5/P/2, 44.5 + 12.3/P/2, 14 + 17.5/P/2, "#a5d6a7")
for x, y, t in ((43, 11, "IN+"), (46, 11, "IN−"), (43, 17, "OUT+"), (46, 17, "OUT−")):
    pin(x, y, "#d32f2f" if "+" in t else "#b8860b"); text(x, y + (.95 if y == 11 else -.6), t, 9)
text(44.5, 13.8, "U1", 13, bold=True); text(44.5, 14.8, "5 V buck")
# printer cables, together at the right edge as on the toolhead board
left_header("J1", "24 V in (XH)", 52, 12, 2, fill="#ffcdd2")
left_header("J2", "USB (PH)", 52, 15, 3, fill="#ffcdd2")

# Pico, USB to the right: pins 1-20 on the upper row, right to left
px0, px1, top, bot = 21, 40, 21, 28
body("A1", px0 - .6, top - .65, px1 + .9, bot + .65, "#c8e6c9")
for i in range(20):
    pin(px0 + i, top, "#d32f2f" if i == 19 else "#b8860b"); pin(px0 + i, bot)
for n in (1, 4, 5, 6, 7, 9, 12, 20):
    text(px1 - (n - 1), top + 1.1, str(n), 9)
for n in (21, 29, 31, 36, 40):
    text(px0 + (n - 21), bot - .65, str(n), 9)
text(30.5, 24.3, "A1 Raspberry Pi Pico", 15, bold=True)
text(30.5, 25.5, "pins 4–7 = GP2–GP5 (banks 1–4)")
body("USB plug", 41, 22.6, 48, 26.4, "#eeeeee", dash=True)
text(44.5, 24.3, "micro-USB plug"); text(44.5, 25.3, "(keep clear)")
header("J3", "", 43, 20, 4)
for i, name in enumerate(("5V", "D−", "D+", "GND")):
    text(43 + i, 21.1, name, size=9)
header("J21", "5 V out", 43, 31, 4)

# signal headers along the bottom edge
header("J23", "motion (GP10–22)", 8, 31, 14)
header("J22", "banks 5–8 (GP6–9)", 25, 31, 5)
header("J24", "sensors", 33, 31, 5)

# boundary between the 24 V half (above) and the 5 V half (below)
pts = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in ((-.7, 19), (39.5, 19), (39.5, 14), (53.7, 14)))
out.append(f'<polyline points="{pts}" fill="none" stroke="#c62828" stroke-width="2" stroke-dasharray="10 6"/>')
text(.2, 20.2, "24 V above", 13, "start", "#c62828", True)
text(.2, 21.4, "5 V and 3.3 V below", 13, "start", "#c62828", True)

names = list(boxes)
for i, a in enumerate(names):
    ax0, ay0, ax1, ay1 = boxes[a]
    assert -.5 <= ax0 and ax1 <= COLS - .5 and -.5 <= ay0 and ay1 <= ROWS - .5, f"{a} off board"
    for b in names[i + 1:]:
        bx0, by0, bx1, by1 = boxes[b]
        if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
            print("OVERLAP", a, b)

W, H = M * 2 + (COLS - 1) * S, M * 2 + (ROWS - 1) * S + 60
holes = "".join(f'<circle cx="{X(c)}" cy="{Y(r)}" r="2.5" fill="#9e9e9e"/>' for c in range(COLS) for r in range(ROWS))
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="DejaVu Sans, sans-serif">'
       f'<rect width="100%" height="100%" fill="#fff"/>'
       f'<rect x="{X(-1)}" y="{Y(-1)}" width="{(COLS+1)*S}" height="{(ROWS+1)*S}" fill="#f1f8e9" stroke="#333"/>'
       f'<text x="{M}" y="30" font-size="18" font-weight="bold">Toolhead adapter protoboard, top view (mock-up, not built)</text>'
       f'{holes}{"".join(out)}'
       f'<text x="{M}" y="{H-20}" font-size="13">{COLS} × {ROWS} holes at 2.54 mm = {(COLS-1)*P:.0f} × {(ROWS-1)*P:.0f} mm between outer holes. '
       f'Red dot: pin 1 or the + / reference pin. Placement only: wiring not drawn.</text></svg>')
(HERE / "protoboard-layout.svg").write_text(svg)
