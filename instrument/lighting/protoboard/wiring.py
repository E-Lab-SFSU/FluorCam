"""Draw the protoboard wiring as seen from the solder side. Run: python3 wiring.py

Connections come from the schematic (needs kicad-cli); hole positions from layout.py.
Writes protoboard-wiring.svg and wiring-list.md."""
import heapq
import re
import subprocess
import tempfile
from pathlib import Path

import layout as L

HERE = Path(__file__).parent
SCH = HERE.parent / "schematic" / "toolhead-adapter.kicad_sch"

# ---- hole of every schematic pin: (column, row) seen from the component side
pos = {}
def row(ref, x, y, pins, dx=1, dy=0):
    for i, p in enumerate(pins):
        pos[f"{ref}.{p}"] = (x + dx * i, y + dy * i)

for k in range(1, 5):
    x0 = 10 * (k - 1)
    row(f"J1{k}", x0 + 1, 1, (1, 2))
    for p, off in zip((6, 5, 4, 3, 2, 1), (1, 2, 3, 4, 5, 7)):
        pos[f"U{2*k}.{p}"] = (x0 + off, 10)
    row(f"U{2*k+1}", x0 + 1, 16, (1, 2)); row(f"U{2*k+1}", x0 + 2, 13, (3, 4), dx=-1)
    row(f"Q{k}", x0 + 3, 13, (3, 2, 1))
    row(f"R{2*k}", x0 + 4, 15, (1, 2), dx=4)
    row(f"R{2*k-1}", x0 + 5, 18, (1, 2), dx=-4)
row("F1", 52, 9, (1, 2), dx=0, dy=-8)
row("C1", 43, 7, (1, 2), dx=2)
row("U1", 43, 11, (1, 2), dx=3); row("U1", 43, 17, (3, 4), dx=3)
row("J1", 52, 12, (1, 2), dx=0, dy=1)
row("J2", 52, 15, (1, 2, 3), dx=0, dy=1)
row("J3", 43, 20, (1, 2, 3, 5))           # micro-USB pin 4 (ID) has no hole
row("J20", 43, 1, (1, 2, 3, 4)); row("J21", 43, 31, (1, 2, 3, 4))
row("J22", 25, 31, range(1, 6)); row("J23", 8, 31, range(1, 15)); row("J24", 33, 31, range(1, 6))
row("A1", 40, 21, range(1, 21), dx=-1); row("A1", 21, 28, range(21, 41))

missing = set(pos.values()) - L.HOLES
assert not missing, f"not a pin hole in layout.py: {sorted(missing)}"

# ---- connections from the schematic
with tempfile.TemporaryDirectory() as tmp:
    net_file = Path(tmp) / "sch.net"
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", str(net_file), str(SCH)],
                   check=True, capture_output=True)
    netlist = net_file.read_text()
nets = {}
for blk in re.split(r"\(net\s+\(code", netlist)[1:]:
    name = re.search(r'\(name "([^"]*)"', blk)[1].lstrip("/")
    pins = [f"{a}.{b}" for a, b in re.findall(r'\(ref "([^"]*)"\)\s*\(pin "([^"]*)"', blk)]
    pins = [p for p in pins if not p.startswith("D")]                       # LEDs are off the board
    pins = [p for p in pins if not (name == "GND" and p.startswith("A1.") and p != "A1.3")]
    if len(pins) > 1 and not name.startswith("unconnected"):
        lost = [p for p in pins if p not in pos]
        assert not lost, f"no hole for {lost}"
        nets[name] = pins

# ---- bare bus wires, drawn by hand so they miss every other pin
BUS = {
    "+24V": [[(5, 8), (43, 8)], [(43, 1), (43, 11)], [(43, 1), (44, 1)], [(44, 1), (44, 2), (52, 2), (52, 1)]]
            + [[(10 * k + 5, 8), (10 * k + 5, 10)] for k in range(4)],
    "GND": [[(2, 11), (40, 11), (40, 12), (46, 12), (46, 11)]]
           + [[(10 * k + 7, 11), (10 * k + 7, 10)] for k in range(4)]
           # straight along row 17 for the optocouplers, with a tap up to each
           + [[(2, 17), (40, 17), (40, 12)]]
           + [[(10 * k + 2, 17), (10 * k + 2, 16)] for k in range(4)]
           # down column 46, then below the bottom headers, with a short tap up to each ground pin
           + [[(46, 11), (46, 32), (8, 32)]]
           + [[(x, 32), (x, 31)] for x in (45, 34, 25, 8)],
}

def cells(a, b):
    (x0, y0), (x1, y1) = a, b
    assert x0 == x1 or y0 == y1, (a, b)
    return {(x, y) for x in range(min(x0, x1), max(x0, x1) + 1) for y in range(min(y0, y1), max(y0, y1) + 1)}

owner = {pos[p]: n for n, ps in nets.items() for p in ps}
bus_cells = {}
for name, lines in BUS.items():
    bus_cells[name] = set().union(*(cells(a, b) for ln in lines for a, b in zip(ln, ln[1:])))
    for hole in bus_cells[name] & L.HOLES:
        assert owner.get(hole) == name, f"{name} bus crosses a pin at {hole} ({owner.get(hole)})"
assert not bus_cells["+24V"] & bus_cells["GND"], "bus wires touch"
for name, cs in bus_cells.items():                              # each bus is one piece of wire
    seen, todo = set(), [next(iter(cs))]
    while todo:
        x, y = todo.pop()
        if (x, y) in cs and (x, y) not in seen:
            seen.add((x, y))
            todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    assert seen == cs, f"{name} bus is in separate pieces"

def dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])

def links(name, pins):
    """Shortest tree of insulated jumpers joining the pins not already on a bus."""
    done = [p for p in pins if pos[p] in bus_cells.get(name, set())] or pins[:1]
    todo = [p for p in pins if p not in done]
    out = []
    while todo:
        a, b = min(((a, b) for a in done for b in todo), key=lambda ab: dist(pos[ab[0]], pos[ab[1]]))
        out.append((a, b)); done.append(b); todo.remove(b)
    return out

def colour(name):
    for pattern, c in ((r"\+24V", "#d32f2f"), (r"GND", "#111111"), (r"\+5V", "#ef6c00"), (r"\+3V3", "#e91e63"),
                       (r"USB_DM", "#90a4ae"), (r"USB_DP", "#2e7d32"), (r"LED\d[+-]", "#7b1fa2"),
                       (r"LED\d_ON", "#f9a825"), (r"GP\d+", "#00838f")):
        if re.match(pattern, name):
            return c
    return "#1565c0"                                            # driver control: REF, CTL, base

# ---- drawing, mirrored left to right
S, M = L.S, L.M
X = lambda x: M + (L.COLS - 1 - x) * S
# The strip between the Pico and the bottom headers is stretched so that every
# expansion wire gets its own row.
def is_expansion(a, b):
    return a.startswith("A1.") != b.startswith("A1.") and 31 in (pos[a][1], pos[b][1])
fan = []                                                        # (net, Pico pin, header pin)
for name, pins in nets.items():
    if re.match(r"(GP\d+|\+3V3)$", name):
        for a, b in links(name, pins):
            if is_expansion(a, b):
                fan.append((name, a, b) if a.startswith("A1.") else (name, b, a))
fan.sort(key=lambda w: pos[w[2]][0])
LANE, FIRST = 17, 26                                            # px
EXTRA = FIRST + LANE * len(fan) + 10 - 3 * S
def Y(y):
    return L.Y(y) + (EXTRA if y > 29 else 0)
CYCLE = ("#00838f", "#c2185b", "#5d4037", "#3949ab", "#558b2f", "#e65100")
svg = []
def poly(points, c, width, extra=""):
    p = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in points)
    svg.append(f'<polyline points="{p}" fill="none" stroke="{c}" stroke-width="{width}" '
               f'stroke-linecap="round" stroke-linejoin="round" {extra}/>')
def text(px, py, t, size=11, anchor="middle", c="#111", bold=False):
    svg.append(f'<text x="{px:.1f}" y="{py:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{c}" '
               f'font-weight="{"bold" if bold else "normal"}">{t}</text>')

svg.append(f'<rect x="{M-10}" y="{L.Y(28)+10}" width="{(L.COLS-1)*S+20}" height="{Y(31)-L.Y(28)-22}" fill="#f5f5f5"/>')
text(X(L.COLS - 1), L.Y(28) + 28, "stretched strip: one row per wire", 12, "start", "#616161", True)
for c in range(L.COLS):
    for r in (r for r in range(L.ROWS) if r not in (29, 30)):
        svg.append(f'<circle cx="{X(c)}" cy="{Y(r)}" r="2.5" fill="#bdbdbd"/>')
for name, (x0, y0, x1, y1) in L.boxes.items():
    if name == "USB plug":
        continue
    svg.append(f'<rect x="{X(x1):.1f}" y="{Y(y0):.1f}" width="{(x1-x0)*S:.1f}" height="{Y(y1)-Y(y0):.1f}" '
               f'fill="none" stroke="#9e9e9e" stroke-dasharray="4 3"/>')
    text(X((x0 + x1) / 2), Y(y0) + 12, name, 11, c="#616161", bold=True)

order = list(nets)
# ---- route the insulated jumpers
# The router works on a half-hole grid, so a wire can pass between pins. A wire never
# touches a pin hole other than its own two ends, and avoids running on top of another.
H2 = lambda p: (int(round(p[0] * 2)), int(round(p[1] * 2)))
PINS = {H2(p) for p in L.HOLES}
SMALL = [(n, b) for n, b in L.boxes.items() if n not in ("USB plug", "A1") and not re.match(r"U[2468]$", n)]
used = {}                                                       # half-grid edge -> net using it
def occupy(points, name):
    for p, q in zip(points, points[1:]):
        (x0, y0), (x1, y1) = H2(p), H2(q)
        n = max(abs(x1 - x0), abs(y1 - y0))
        cellsq = [(x0 + (x1 - x0) * i // n, y0 + (y1 - y0) * i // n) for i in range(n + 1)]
        for e in zip(cellsq, cellsq[1:]):
            used[frozenset(e)] = name

def inside(node, ends):
    """Is this point over a small part that neither end of the wire belongs to?"""
    x, y = node[0] / 2, node[1] / 2
    return any(n not in ends and x0 <= x <= x1 and y0 <= y <= y1 for n, (x0, y0, x1, y1) in SMALL)

def route(a, b, name):
    start, goal = H2(pos[a]), H2(pos[b])
    ends = {a.split(".")[0], b.split(".")[0]}
    queue, best = [(0, 0, start, None, [start])], {}
    n = 0
    while queue:
        cost, _, node, heading, path = heapq.heappop(queue)
        if node == goal:
            return path
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (node[0] + d[0], node[1] + d[1])
            if not (0 <= nxt[0] <= 2 * (L.COLS - 1) and 0 <= nxt[1] <= 2 * (L.ROWS - 1)):
                continue
            if nxt in PINS and nxt != goal:
                continue
            edge = frozenset((node, nxt))
            c = cost + 1
            c += 2 if heading and d != heading else 0            # prefer few bends
            c += 30 if edge in used else 0                       # do not run on another wire
            c += 4 if inside(nxt, ends) else 0                   # go around parts
            c += 0.3 if (node[0] % 2 and d[1]) or (node[1] % 2 and d[0]) else 0
            if c < best.get((nxt, d), 1e9):
                best[(nxt, d)] = c
                n += 1
                heapq.heappush(queue, (c, n, nxt, d, path + [nxt]))
    raise SystemExit(f"no route for {name}: {a} to {b}")

for name, lines in BUS.items():
    for ln in lines:
        poly(ln, colour(name), 6, 'opacity="0.55"')
        occupy(ln, name)
for _, a, b in fan:                                             # reserve the expansion drops
    (ax, ay), (bx, by) = pos[a], pos[b]
    if ay < 28:
        occupy([(ax - .5, ay + .5), (ax - .5, 29)], a)
    else:
        occupy([(ax, ay), (ax, 29)], a)
    occupy([(bx, 29), (bx, by)], a)

jumpers = [(name, a, b) for name, pins in nets.items() for a, b in links(name, pins)
           if not any({a, b} == {w[1], w[2]} for w in fan)]
jumpers.sort(key=lambda j: dist(pos[j[1]], pos[j[2]]))         # short wires first
for name, a, b in jumpers:
    path = [(x / 2, y / 2) for x, y in route(a, b, name)]
    crossed = [p for p in path[1:-1] if H2(p) in PINS]
    assert not crossed, f"{name} passes through a pin at {crossed}"
    corners = [path[0]] + [q for p, q, r in zip(path, path[1:], path[2:])
                           if (q[0] - p[0], q[1] - p[1]) != (r[0] - q[0], r[1] - q[1])] + [path[-1]]
    poly(corners, colour(name), 2.2)
    occupy(path, name)
labels = []
MARGIN = 210
W = M * 2 + (L.COLS - 1) * S + MARGIN
for i, (name, a, b) in enumerate(fan):
    (ax, ay), (bx, by) = pos[a], pos[b]
    c, ly = CYCLE[i % len(CYCLE)], L.Y(28) + FIRST + LANE * (i + 1)
    if ay < 28:        # upper Pico row: step half a hole aside to pass between the lower pins
        pts = [(X(ax), Y(ay)), (X(ax - .5), Y(ay + .5)), (X(ax - .5), ly)]
    else:
        pts = [(X(ax), Y(ay)), (X(ax), ly)]
    pts += [(X(bx), ly), (X(bx), Y(by))]
    svg.append('<polyline points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) +
               f'" fill="none" stroke="{c}" stroke-width="2.4" stroke-linejoin="round"/>')
    pin_no = a.split(".")[1]
    label = f"{name.lstrip('+')}: Pico {pin_no} to {b.replace('.', ' pin ')}"
    left, right = sorted((pts[-3][0], pts[-2][0]))
    labels.append((left, right, ly, label, c))
for left, right, ly, label, c in labels:                        # in the margin, level with its wire
    svg.append(f'<line x1="{right:.1f}" y1="{ly}" x2="{W-MARGIN}" y2="{ly}" stroke="{c}" stroke-width="1" stroke-dasharray="2 4"/>')
    text(W - MARGIN + 6, ly + 4, label, 11, "start", c, True)
for p, (x, y) in pos.items():
    used = any(p in ps for ps in nets.values())
    svg.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="4.5" fill="{"#ffd54f" if used else "#fff"}" stroke="#333"/>')
for ref in ("J1", "J2", "J3", "J20", "J21", "J22", "J23", "J24", "J11", "J12", "J13", "J14"):
    x, y = pos[f"{ref}.1"]
    text(X(x), Y(y) - 8, "1", 10, c="#d32f2f", bold=True)

legend = (("24 V", "#d32f2f"), ("ground", "#111111"), ("5 V", "#ef6c00"), ("3.3 V", "#e91e63"), ("D−", "#90a4ae"),
          ("D+", "#2e7d32"), ("LED", "#7b1fa2"), ("driver control", "#1565c0"), ("bank on/off", "#f9a825"),
          ("GPIO (labelled)", "#00838f"))
H = M * 2 + (L.ROWS - 1) * S + 100 + EXTRA
for i, (label, c) in enumerate(legend):
    x = M + i * 108
    svg.append(f'<rect x="{x}" y="{H-52}" width="18" height="6" fill="{c}"/>')
    text(x + 22, H - 45, label, 11, "start")
text(M, H - 20, "Thick lines: bare bus wire. Thin lines: insulated wire (only the two ends connect). "
     "Red 1: pin 1. LED chains plug into J11–J14.", 13, "start")
text(M, 30, "Toolhead adapter wiring, SOLDER SIDE (mirrored: flip the board left to right). Not built.", 18, "start", bold=True)
(HERE / "protoboard-wiring.svg").write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="DejaVu Sans, sans-serif">'
    f'<rect width="100%" height="100%" fill="#fff"/>{"".join(svg)}</svg>')

# ---- checklist
md = ["# Toolhead adapter wiring list", "",
      "Generated by `wiring.py` from the schematic. Holes are (column, row) from the top left of the "
      "**component side**, starting at 0.", ""]
for name, ps in nets.items():
    bus = [p for p in ps if pos[p] in bus_cells.get(name, set())]
    md.append(f"## {name}")
    if bus:
        md.append(f"- [ ] bus wire: " + ", ".join(f"{p} {pos[p]}" for p in bus))
    md += [f"- [ ] {a} {pos[a]} to {b} {pos[b]}" for a, b in links(name, ps)]
    md.append("")
(HERE / "wiring-list.md").write_text("\n".join(md))
print(f"{len(nets)} nets, {len(jumpers) + len(fan)} jumpers")
