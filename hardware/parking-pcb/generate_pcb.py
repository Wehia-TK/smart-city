"""Parking-node (access node) PCB: a carrier board for the ESP32 DevKit V1 (30-pin) with labelled headers
for every sensor, servo and spot LED on the model, the eight LED resistors, the servo supply terminal and
its bulk capacitor. Same pins as firmware/compound-node/config.h and the access-node schematic.

Run with KiCad's own Python (it ships the pcbnew module):
    D:\\KICAD\\bin\\python.exe hardware\\parking-pcb\\generate_pcb.py
Writes parking-node.kicad_pcb next to this file. Tracks are routed by the small grid router below
(two layers, 45-degree moves, vias), then both layers get a GND pour.
"""
import heapq
import math
import os
import random

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "parking-node.kicad_pcb")
FP = r"D:\KICAD\share\kicad\footprints"
for cand in (os.environ.get("KICAD10_FOOTPRINT_DIR", ""), os.environ.get("KICAD_FOOTPRINT_DIR", "")):
    if cand and os.path.isdir(cand):
        FP = cand

MM = pcbnew.FromMM
W, H = 101.6, 76.2                         # board outline (mm)
GRID = 0.635                               # router grid (mm)
TRACK, POWER_TRACK, CLEAR = 0.3, 0.6, 0.2  # mm
VIA_D, VIA_DRILL = 0.6, 0.3
POWER_NETS = {"+5V", "GND", "+3V3"}

board = pcbnew.BOARD()
nets = {}


def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]


def load(lib, name):
    fp = pcbnew.FootprintLoad(os.path.join(FP, lib + ".pretty"), name)
    if fp is None:
        raise SystemExit(f"footprint not found: {lib}:{name}")
    return fp


def pt(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def place(lib, name, ref, value, pin1, orient=0.0, along=None, pin_nets=None):
    """Place a footprint so its pad 1 sits at pin1. along=(dx, dy) asks pad 2 to lie in that direction
    from pad 1 (the orientation is flipped 180 degrees if needed)."""
    fp = load(lib, name)
    board.Add(fp)
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetOrientationDegrees(orient)

    def pads():
        return {p.GetNumber(): p for p in fp.Pads()}

    def move_pad1_to(x, y):
        p1 = pads()["1"].GetPosition()
        fp.SetPosition(fp.GetPosition() + pt(x, y) - p1)

    move_pad1_to(*pin1)
    if along and "2" in pads():
        # try the four orientations and keep the one that points pad 2 most along `along`
        best = None
        for o in (0, 90, 180, 270):
            fp.SetOrientationDegrees(orient + o)
            d = pads()["2"].GetPosition() - pads()["1"].GetPosition()
            score = d.x * along[0] + d.y * along[1]
            if best is None or score > best[0]:
                best = (score, o)
        fp.SetOrientationDegrees(orient + best[1])
        move_pad1_to(*pin1)
    for num, nname in (pin_nets or {}).items():
        if nname:
            for p in fp.Pads():
                if p.GetNumber() == str(num):
                    p.SetNet(net(nname))
    return fp


def silk(text, x, y, size=1.0, layer=pcbnew.F_SilkS, bold=False, justify_left=True):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(pt(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(max(0.12, size * (0.2 if bold else 0.15))))
    if justify_left:
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(t)


# ---------------------------------------------------------------- outline and mounting holes
for (x1, y1), (x2, y2) in (((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pt(x1, y1))
    s.SetEnd(pt(x2, y2))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(MM(0.1))
    board.Add(s)
for i, (x, y) in enumerate(((3.81, 3.81), (W - 3.81, 3.81), (3.81, H - 3.81), (W - 3.81, H - 3.81))):
    hole = load("MountingHole", "MountingHole_3.2mm_M3")
    board.Add(hole)
    hole.SetReference(f"H{i + 1}")
    hole.SetValue("M3")
    hole.SetPosition(pt(x, y))
    hole.Reference().SetVisible(False)
    hole.Value().SetVisible(False)

# ---------------------------------------------------------------- ESP32 DevKit V1 sockets (antenna up, USB down)
ESP_LEFT = ["EN", "VP", "VN", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13", "GND", "VIN"]
ESP_RIGHT = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "TX2", "RX2", "D4", "D2", "D15", "GND", "3V3"]
SIG = {  # ESP32 pin -> net
    "D32": "SPOT1", "D33": "SPOT2", "D13": "SPOT3", "D14": "SPOT4",
    "D25": "ILK_GATE", "D26": "ILK_P1", "D27": "EXIT_GATE", "D15": "EXIT_P1",
    "D21": "SERVO_GATE", "D18": "SERVO_P1",
    "D23": "LED1_G", "D22": "LED1_R", "D19": "LED2_G", "D4": "LED2_R",
    "RX2": "LED3_G", "TX2": "LED3_R", "D5": "LED4_G", "D2": "LED4_R",
    "GND": "GND", "3V3": "+3V3",
}
EXL, EXR, EY = 40.64, 66.04, 15.24
place("Connector_PinSocket_2.54mm", "PinSocket_1x15_P2.54mm_Vertical", "U1A", "ESP32 left", (EXL, EY), along=(0, 1),
      pin_nets={i + 1: SIG.get(n) for i, n in enumerate(ESP_LEFT)})
place("Connector_PinSocket_2.54mm", "PinSocket_1x15_P2.54mm_Vertical", "U1B", "ESP32 right", (EXR, EY), along=(0, 1),
      pin_nets={i + 1: SIG.get(n) for i, n in enumerate(ESP_RIGHT)})
for i, n in enumerate(ESP_LEFT):
    silk(n, EXL + 2.2, EY + 2.54 * i, 0.8)
for i, n in enumerate(ESP_RIGHT):
    silk(n, EXR - 2.2 - 0.75 * len(n), EY + 2.54 * i, 0.8)
silk("ESP32 DevKit V1 (30-pin)", EXL + 2.5, EY - 3.8, 1.0, bold=True)
silk("antenna", EXL + 9.5, EY + 3.5, 0.8)
silk("USB", EXL + 11.0, EY + 37.5, 1.0)

# ---------------------------------------------------------------- sensor headers (left edge): 3V3, GND, signal
sensors = [("J1", "SPOT1", "P1-01 spot"), ("J2", "SPOT2", "P1-02 spot"), ("J3", "ILK_GATE", "Gate under-arm"),
           ("J4", "ILK_P1", "P1 under-arm"), ("J5", "EXIT_GATE", "Gate exit"), ("J6", "SPOT4", "P1-04 spot"),
           ("J7", "SPOT3", "P1-03 spot"), ("J8", "EXIT_P1", "P1 exit")]
for k, (ref, sig, label) in enumerate(sensors):
    y = 10.16 + 7.62 * k
    place("Connector_PinHeader_2.54mm", "PinHeader_1x03_P2.54mm_Vertical", ref, label, (5.08, y), along=(1, 0),
          pin_nets={1: "+3V3", 2: "GND", 3: sig})
    silk(f"{ref} {label}", 3.6, y - 3.1, 1.0)
    silk("V  G  S", 4.3, y + 2.6, 0.8)
silk("IR sensors (TCRT5000)", 9.0, 3.3, 1.0, bold=True)

# ---------------------------------------------------------------- LED resistors (middle right)
res = [("R1", "LED1_G", "120"), ("R2", "LED1_R", "220"), ("R3", "LED2_G", "120"), ("R7", "LED4_G", "120"),
       ("R6", "LED3_R", "220"), ("R5", "LED3_G", "120"), ("R4", "LED2_R", "220"), ("R8", "LED4_R", "220")]
for k, (ref, sig, val) in enumerate(res):
    y = 13.97 + 3.81 * k
    place("Resistor_THT", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", ref, val, (73.66, y), along=(1, 0),
          pin_nets={1: sig, 2: sig + "_K"})
silk("220 red / 120 green", 72.4, 9.4, 0.8)

# ---------------------------------------------------------------- spot LED headers (right edge): R, A(3V3), G, B
for k, spot in enumerate(("P1-01", "P1-02", "P1-03", "P1-04")):
    y = 12.7 + 7.62 * k
    n = k + 1
    place("Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical", f"J{9 + k}", f"LED {spot}", (88.9, y),
          along=(1, 0), pin_nets={1: f"LED{n}_R_K", 2: "+3V3", 3: f"LED{n}_G_K", 4: None})
    silk(f"J{9 + k} LED {spot}", 87.6, y - 3.1, 0.9)
    silk("R  A  G  B", 88.2, y + 2.6, 0.8)
silk("LEDs: common anode", 86.4, 6.0, 0.8)

# ---------------------------------------------------------------- servo headers: signal, +5V, GND (servo plug order)
for k, (ref, sig, label) in enumerate((("J13", "SERVO_GATE", "Gate servo"), ("J14", "SERVO_P1", "P1 servo"))):
    y = 46.99 + 7.62 * k
    place("Connector_PinHeader_2.54mm", "PinHeader_1x03_P2.54mm_Vertical", ref, label, (88.9, y), along=(1, 0),
          pin_nets={1: sig, 2: "+5V", 3: "GND"})
    silk(f"{ref} {label}", 87.6, y - 3.1, 0.9)
    silk("S  +  -", 88.3, y + 2.6, 0.8)

# ---------------------------------------------------------------- servo supply terminal + bulk capacitor
place("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal", "J15",
      "5 V servo supply", (85.09, 69.85), along=(1, 0), pin_nets={1: "+5V", 2: "GND"})
silk("J15 servo 5V in", 82.6, 63.6, 0.8)
place("Capacitor_THT", "CP_Radial_D10.0mm_P5.00mm", "C1", "1000uF 16V", (72.39, 69.85), along=(1, 0),
      pin_nets={1: "+5V", 2: "GND"})
silk("Smart Compound - parking node (gate-node-01)  rev 1", 9.0, H - 2.4, 1.0, bold=True)
silk("all grounds common; ESP32 powered from its own USB; J15: Arduino 5V or a 5 V adapter", 9.0, H - 4.6, 0.8)

# ================================================================= grid router
NX, NY = int(round(W / GRID)) + 1, int(round(H / GRID)) + 1
EDGE = 1.0                                   # keep copper this far from the board edge (mm)
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)
pads = [p for fp in board.GetFootprints() for p in fp.Pads()]


def cell_xy(i, j):
    return i * GRID, j * GRID


def pad_box(p, grow):
    bb = p.GetBoundingBox()
    return (pcbnew.ToMM(bb.GetLeft()) - grow, pcbnew.ToMM(bb.GetTop()) - grow,
            pcbnew.ToMM(bb.GetRight()) + grow, pcbnew.ToMM(bb.GetBottom()) + grow)


def cells_in_box(box):
    x1, y1, x2, y2 = box
    for i in range(max(0, math.ceil(x1 / GRID)), min(NX - 1, math.floor(x2 / GRID)) + 1):
        for j in range(max(0, math.ceil(y1 / GRID)), min(NY - 1, math.floor(y2 / GRID)) + 1):
            yield i, j


def build_static():
    """blocked[(l, i, j)] = net name that owns the cell ('#' = nothing may enter)."""
    owner = {}
    for i in range(NX):
        for j in range(NY):
            x, y = cell_xy(i, j)
            if x < EDGE or y < EDGE or x > W - EDGE or y > H - EDGE:
                for l in (0, 1):
                    owner[(l, i, j)] = "#"
    for fp in board.GetFootprints():
        if fp.GetReference().startswith("H"):
            cx, cy = pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)
            for i, j in cells_in_box((cx - 3.6, cy - 3.6, cx + 3.6, cy + 3.6)):
                for l in (0, 1):
                    owner[(l, i, j)] = "#"
    pad_core = {}
    for p in pads:
        nname = p.GetNetname() or "#"
        for i, j in cells_in_box(pad_box(p, CLEAR + POWER_TRACK / 2)):
            for l in (0, 1):
                if owner.get((l, i, j), nname) != nname:
                    owner[(l, i, j)] = "#"      # two pads' keep-outs overlap: nobody routes here
                else:
                    owner[(l, i, j)] = nname
        core = list(cells_in_box(pad_box(p, -0.05)))
        if not core:
            x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
            core = [(int(round(x / GRID)), int(round(y / GRID)))]
        pad_core[id(p)] = core
    return owner, pad_core


STATIC, PAD_CORE = build_static()

# connector and socket references are already printed as readable labels: hide the footprint copies
for fp in board.GetFootprints():
    if fp.GetReference().startswith(("J", "U1")):
        fp.Reference().SetVisible(False)
    elif fp.GetReference().startswith("R"):          # resistor labels sit on the body, not between rows
        ps = [q.GetPosition() for q in fp.Pads()]
        fp.Reference().SetPosition(pcbnew.VECTOR2I((ps[0].x + ps[1].x) // 2, ps[0].y))
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8)))
        fp.Reference().SetTextThickness(MM(0.12))

if os.environ.get("PCB_DEBUG"):
    # For each pad: how many of its core cells are routable for its own net, and how many free cells
    # surround it. A pad with no free neighbours can never be reached.
    for p in pads:
        nname = p.GetNetname()
        if not nname:
            continue
        core = PAD_CORE[id(p)]
        own = sum(1 for c in core if STATIC.get((0, *c)) == nname)
        ring = set()
        for i, j in core:
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    if (i + di, j + dj) not in core:
                        ring.add((i + di, j + dj))
        exits = sum(1 for c in ring if STATIC.get((0, *c)) in (None, nname))
        if own == 0 or exits == 0:
            print("BLOCKED", p.GetParentFootprint().GetReference(), p.GetNumber(), nname, own, exits)
    raise SystemExit(0)


def route_all(order, seed):
    rnd = random.Random(seed)
    occ = dict(STATIC)
    paths = {}
    failed = []
    for nname in order:
        npads = [p for p in pads if p.GetNetname() == nname]
        if len(npads) < 2:
            continue
        wide = nname in POWER_NETS
        tree = set()
        for c in PAD_CORE[id(npads[0])]:
            tree.add((0, *c))
            tree.add((1, *c))
        remaining = npads[1:]
        segs = []
        while remaining:
            # next pad: the one nearest to the tree
            tx = [(c[1], c[2]) for c in tree]
            def dist(p):
                x, y = pcbnew.ToMM(p.GetPosition().x) / GRID, pcbnew.ToMM(p.GetPosition().y) / GRID
                return min(abs(x - a) + abs(y - b) for a, b in tx)
            remaining.sort(key=dist)
            target_pad = remaining.pop(0)
            goal = set()
            for c in PAD_CORE[id(target_pad)]:
                goal.add((0, *c))
                goal.add((1, *c))
            path = astar(tree, goal, nname, occ, wide, rnd)
            if path is None:
                failed.append(nname)
                break
            segs.append(path)
            for node in path:
                tree.add(node)
            mark(path, nname, occ, wide)
            for g in goal:
                tree.add(g)
        paths[nname] = segs
    return paths, failed


def free(occ, l, i, j, nname):
    o = occ.get((l, i, j))
    return o is None or o == nname


def via_ok(occ, i, j, nname):
    for l in (0, 1):
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if not free(occ, l, i + di, j + dj, nname):
                    return False
    return True


MOVES = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
         (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
VIA_COST = 12.0


def astar(sources, goals, nname, occ, wide, rnd):
    gi = [(g[1], g[2]) for g in goals]

    def h(i, j):
        return min(max(abs(i - a), abs(j - b)) for a, b in gi)

    openq = []
    best = {}
    parent = {}
    for s in sources:
        best[s] = 0.0
        heapq.heappush(openq, (h(s[1], s[2]), 0.0, s))
    prefer = (0, 1) if rnd.random() < 0.5 else (1, 0)
    while openq:
        f, g, node = heapq.heappop(openq)
        if g > best.get(node, 1e18):
            continue
        if node in goals:
            path = [node]
            while path[-1] in parent:
                path.append(parent[path[-1]])
            return path[::-1]
        l, i, j = node
        cand = []
        for di, dj, c in MOVES:
            ni, nj = i + di, j + dj
            if not (0 <= ni < NX and 0 <= nj < NY) or not free(occ, l, ni, nj, nname):
                continue
            if di and dj and not (free(occ, l, i + di, j, nname) and free(occ, l, i, j + dj, nname)):
                continue
            if wide and not all(free(occ, l, ni + a, nj + b, nname) for a in (-1, 0, 1) for b in (-1, 0, 1)):
                continue
            # mild layer preference: horizontal runs on one layer, vertical on the other
            pen = 0.0 if (dj == 0 and l == prefer[0]) or (di == 0 and l == prefer[1]) else 0.25
            cand.append(((l, ni, nj), c + pen))
        if via_ok(occ, i, j, nname):
            cand.append(((1 - l, i, j), VIA_COST))
        for nxt, c in cand:
            ng = g + c
            if ng < best.get(nxt, 1e18):
                best[nxt] = ng
                parent[nxt] = node
                heapq.heappush(openq, (ng + h(nxt[1], nxt[2]), ng, nxt))
    return None


def mark(path, nname, occ, wide):
    r = 2 if wide else 1
    for idx, (l, i, j) in enumerate(path):
        via_here = idx + 1 < len(path) and path[idx + 1][0] != l
        for di in range(-r, r + 1):
            for dj in range(-r, r + 1):
                for ll in ((0, 1) if via_here else (l,)):
                    k = (ll, i + di, j + dj)
                    if occ.get(k) is None:
                        occ[k] = nname


SIGNALS = sorted({p.GetNetname() for p in pads if p.GetNetname()} - POWER_NETS)
best_result = None
for attempt in range(40):
    rnd = random.Random(attempt)
    order = SIGNALS[:]
    rnd.shuffle(order)
    if best_result and best_result[1]:
        order = [n for n in best_result[1] if n in order] + [n for n in order if n not in best_result[1]]
    order += ["+3V3", "+5V", "GND"]
    paths, failed = route_all(order, attempt)
    print(f"attempt {attempt}: {len(failed)} failed {failed}")
    if best_result is None or len(failed) < len(best_result[1]):
        best_result = (paths, failed)
    if not failed:
        break
paths, failed = best_result

print('stage: tracks', flush=True)
# ---------------------------------------------------------------- paths -> tracks and vias
def add_track(a, b, layer, width, n):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pt(*a))
    t.SetEnd(pt(*b))
    t.SetLayer(layer)
    t.SetWidth(MM(width))
    t.SetNet(n)
    board.Add(t)


for nname, segs in paths.items():
    n = net(nname)
    width = POWER_TRACK if nname in POWER_NETS else TRACK
    for path in segs:
        layer_runs, cur = [], [path[0]]
        for node in path[1:]:
            if node[0] != cur[-1][0]:
                layer_runs.append(cur)
                cur = [node]
            else:
                cur.append(node)
        layer_runs.append(cur)
        for run in layer_runs:
            pts = [run[0]]
            for node in run[1:]:
                pts.append(node)
                if len(pts) >= 3:
                    (_, i0, j0), (_, i1, j1), (_, i2, j2) = pts[-3:]
                    if (i1 - i0, j1 - j0) == (i2 - i1, j2 - j1) or \
                       (i1 - i0) * (j2 - j1) == (j1 - j0) * (i2 - i1) and (i1 - i0) * (i2 - i1) >= 0 and (j1 - j0) * (j2 - j1) >= 0:
                        pts.pop(-2)
            for a, b in zip(pts, pts[1:]):
                add_track(cell_xy(a[1], a[2]), cell_xy(b[1], b[2]), LAYERS[a[0]], width, n)

print('stage: vias', flush=True)
# one via at every layer change
for nname, segs in paths.items():
    for path in segs:
        for a, b in zip(path, path[1:]):
            if a[0] != b[0]:
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(pt(*cell_xy(a[1], a[2])))
                v.SetWidth(MM(VIA_D))
                v.SetDrill(MM(VIA_DRILL))
                v.SetNet(net(nname))
                board.Add(v)

print('stage: rules', flush=True)
# ---------------------------------------------------------------- design rules and GND pour on both layers
ds = board.GetDesignSettings()
try:
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(CLEAR))
    nc.SetTrackWidth(MM(TRACK))
    nc.SetViaDiameter(MM(VIA_D))
    nc.SetViaDrill(MM(VIA_DRILL))
except Exception as e:                       # older/newer API: rules stay at KiCad defaults
    print("netclass setup skipped:", e)
for layer in LAYERS:
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net("GND"))
    z.SetLocalClearance(MM(0.3))
    z.SetMinThickness(MM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5)):
        ol.Append(MM(x), MM(y))
    board.Add(z)
board.Save(OUT)
# The zone filler needs a board that was loaded from a file (it sets up the project and connectivity).
print('stage: fill', flush=True)
board = pcbnew.LoadBoard(OUT)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(OUT)
print("wrote", OUT)
print("unrouted nets:", failed or "none")
