"""Access-node schematic with every signal drawn as a wire (KiCad 8 format; KiCad 10 upgrades it).

All coordinates are integers in grid units of 1.27 mm, so every wire end lands exactly on a pin end.
Signals fan out from the ESP32 in the same top-to-bottom order as the parts they reach, with tracks
assigned so that no two wires cross. Power uses power symbols (+3V3, +5V, GND) plus PWR_FLAGs.
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from schlib import TOP_PROJECT, TOP_UUID, SHEETS  # noqa: E402  (this sheet is also page 2 of the full project)

OUT = sys.argv[1]
PROJECT = "access-node"
ROOT = str(uuid.uuid4())
G = 1.27
F = '(effects (font (size 1.27 1.27)))'
FH = '(effects (font (size 1.27 1.27)) (hide yes))'


def U():
    return str(uuid.uuid4())


def mm(v):
    return f"{round(v * G, 4):g}"


def lmm(v):  # library coordinates are given in grid units too
    return mm(v)


LIBS, ITEMS = {}, []
PWR_COUNT = [0]


def lib_symbol(name, ref, rect, pins, graphics="", power=False, bare=False):
    if name in LIBS:
        return
    x1, y1, x2, y2 = rect
    names = '(pin_numbers hide) (pin_names (offset 0) hide) ' if bare else f'(pin_names (offset {"0" if power else "1.016"})) '
    s = f'(symbol "SC:{name}" {"(power) " if power else ""}{names}'
    s += '(exclude_from_sim no) (in_bom yes) (on_board yes)\n'
    if power:
        s += f'(property "Reference" "#PWR" (at 0 0 0) {FH})\n(property "Value" "{name}" (at 0 0 0) {F})\n'
    else:
        s += f'(property "Reference" "{ref}" (at 0 {lmm(y1 + 2)} 0) {F})\n(property "Value" "{name}" (at 0 {lmm(y2 - 2)} 0) {F})\n'
    s += f'(property "Footprint" "" (at 0 0 0) {FH})\n(property "Datasheet" "" (at 0 0 0) {FH})\n'
    s += f'(property "Description" "" (at 0 0 0) {FH})\n'
    body = ""
    if rect != (0, 0, 0, 0):
        body = (f'(rectangle (start {lmm(x1)} {lmm(y1)}) (end {lmm(x2)} {lmm(y2)}) '
                f'(stroke (width 0.254) (type default)) (fill (type background)))')
    s += f'(symbol "{name}_0_1" {body} {graphics})\n(symbol "{name}_1_1"\n'
    for num, pname, px, py, ang, length, kind, hidden in pins:
        s += (f'(pin {kind} line (at {lmm(px)} {lmm(py)} {ang}) (length {lmm(length)}){" hide" if hidden else ""} '
              f'(name "{pname}" {F}) (number "{num}" {F}))\n')
    LIBS[name] = s + '))\n'


def pin(num, name, x, y, ang, length):
    return (num, name, x, y, ang, length, "passive", False)


def pin_end(sym_x, sym_y, p, rot=0):
    """Sheet position of a pin end for a symbol placed at (sym_x, sym_y) with rotation rot (deg)."""
    px, py = p[2], p[3]
    # library Y is up; sheet Y is down. Rotation is counter-clockwise on screen.
    if rot == 0:
        dx, dy = px, -py
    elif rot == 90:
        dx, dy = -py, -px
    elif rot == 180:
        dx, dy = -px, py
    else:  # 270
        dx, dy = py, px
    return sym_x + dx, sym_y + dy


def place(name, ref, value, x, y, pins, rot=0, ref_at=(0, -6), val_at=(0, 6), just="", hide_ref=False, unit=1):
    j = f' (justify {just})' if just else ""
    s = (f'(symbol (lib_id "SC:{name}") (at {mm(x)} {mm(y)} {rot}) (unit {unit}) (exclude_from_sim no) (in_bom yes) '
         f'(on_board yes) (dnp no) (uuid "{U()}")\n')
    s += (f'(property "Reference" "{ref}" (at {mm(x + ref_at[0])} {mm(y + ref_at[1])} 0) '
          f'(effects (font (size 1.27 1.27)){j}{" (hide yes)" if hide_ref else ""}))\n')
    s += f'(property "Value" "{value}" (at {mm(x + val_at[0])} {mm(y + val_at[1])} 0) (effects (font (size 1.27 1.27)){j}))\n'
    s += f'(property "Footprint" "" (at {mm(x)} {mm(y)} 0) {FH})\n(property "Datasheet" "" (at {mm(x)} {mm(y)} 0) {FH})\n'
    for p in pins:
        s += f'(pin "{p[0]}" (uuid "{U()}"))\n'
    s += (f'(instances (project "{PROJECT}" (path "/{ROOT}" (reference "{ref}") (unit {unit}))) '
          f'(project "{TOP_PROJECT}" (path "/{TOP_UUID}/{SHEETS["access"][0]}" (reference "{ref}") (unit {unit}))))\n)\n')
    ITEMS.append(s)


def wire(*pts):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if (x1, y1) != (x2, y2):
            ITEMS.append(f'(wire (pts (xy {mm(x1)} {mm(y1)}) (xy {mm(x2)} {mm(y2)})) '
                         f'(stroke (width 0) (type default)) (uuid "{U()}"))\n')


def no_connect(x, y):
    ITEMS.append(f'(no_connect (at {mm(x)} {mm(y)}) (uuid "{U()}"))\n')


def power(net, x, y, rot=0):
    PWR_COUNT[0] += 1
    ref = f"#PWR{PWR_COUNT[0]:02d}"
    if net == "GND":
        val_at = {0: (0, 4), 180: (0, -4), 90: (-4, 0), 270: (4, 0)}[rot]
    elif net == "PWR_FLAG":
        val_at = {0: (0, -4), 180: (0, 4), 90: (-4, 0), 270: (4, 0)}[rot]
    else:
        val_at = {0: (0, -3), 180: (0, 3), 90: (-4, 0), 270: (4, 0)}[rot]
    place(net, ref if net != "PWR_FLAG" else f"#FLG{PWR_COUNT[0]:02d}", net, x, y,
          [("1", net, 0, 0, 0, 0, "", True)], rot, ref_at=(0, 0), val_at=val_at, hide_ref=True)


def text(s, x, y):
    s = s.replace('"', "'").replace("\n", "\\n")
    ITEMS.append(f'(text "{s}" (exclude_from_sim no) (at {mm(x)} {mm(y)} 0) '
                 f'(effects (font (size 1.27 1.27)) (justify left top)) (uuid "{U()}"))\n')


# ------------------------------------------------------------------ library symbols
lib_symbol("GND", "#PWR", (0, 0, 0, 0), [("1", "GND", 0, 0, 270, 0, "power_in", True)],
           '(polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) (xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27)) '
           '(stroke (width 0) (type default)) (fill (type none)))', power=True)
for v in ("+3V3", "+5V"):
    lib_symbol(v, "#PWR", (0, 0, 0, 0), [("1", v, 0, 0, 90, 0, "power_in", True)],
               '(polyline (pts (xy -0.762 1.27) (xy 0 2.54)) (stroke (width 0) (type default)) (fill (type none))) '
               '(polyline (pts (xy 0 0) (xy 0 2.54)) (stroke (width 0) (type default)) (fill (type none))) '
               '(polyline (pts (xy 0 2.54) (xy 0.762 1.27)) (stroke (width 0) (type default)) (fill (type none)))',
               power=True)
lib_symbol("PWR_FLAG", "#FLG", (0, 0, 0, 0), [("1", "pwr", 0, 0, 90, 0, "power_out", False)],
           '(polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) '
           '(stroke (width 0) (type default)) (fill (type none)))', power=True)

left = ["EN", "VP/36", "VN/39", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13", "GND", "VIN"]
right = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "TX2/17", "RX2/16", "D4", "D2", "D15", "GND", "3V3"]
ESP_PINS = [pin(str(k + 1), nm, -12, 14 - 2 * k, 0, 4) for k, nm in enumerate(left)]
ESP_PINS += [pin(str(k + 16), nm, 12, 14 - 2 * k, 180, 4) for k, nm in enumerate(right)]
lib_symbol("ESP32_DevKit_V1_30pin", "U", (-8, 16, 8, -16), ESP_PINS, f'(text "USB" (at 0 -17.78 0) {F})')

IR_L = [pin("1", "VCC", 0, 7, 270, 2), pin("2", "GND", 0, -7, 90, 2), pin("3", "DO", 8, 0, 180, 4)]   # DO on the right
IR_R = [pin("1", "VCC", 0, 7, 270, 2), pin("2", "GND", 0, -7, 90, 2), pin("3", "DO", -8, 0, 0, 4)]    # DO on the left
lib_symbol("TCRT5000_DO_right", "IR", (-4, 5, 4, -5), IR_L)
lib_symbol("TCRT5000_DO_left", "IR", (-4, 5, 4, -5), IR_R)
R_PINS = [pin("1", "~", -4, 0, 0, 2), pin("2", "~", 4, 0, 180, 2)]
lib_symbol("R", "R", (-2, 0.7, 2, -0.7), R_PINS, bare=True)
# 5 mm RGB LED, common ANODE, 4 pins: 1 R, 2 A (long leg, to 3V3), 3 G, 4 B. A colour lights when its pin
# is LOW (firmware: LED_COMMON_ANODE 1). Colour legs (cathodes) on the left, the common anode on the right.
RGB_PINS = [pin("1", "R", -8, 2, 0, 4), pin("3", "G", -8, 0, 0, 4), pin("4", "B", -8, -2, 0, 4),
            pin("2", "A", 8, 0, 180, 4)]
lib_symbol("LED_RGB_4pin_CA", "D", (-4, 4, 4, -4), RGB_PINS,
           '(polyline (pts (xy 1.27 1.27) (xy 1.27 -1.27) (xy -1.27 0) (xy 1.27 1.27)) (stroke (width 0.254) (type default)) (fill (type none))) '
           '(polyline (pts (xy -1.27 1.27) (xy -1.27 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))')
SERVO_PINS = [pin("1", "SIG", -8, 2, 0, 4), pin("2", "+5V", -2, -8, 90, 4), pin("3", "GND", 2, -8, 90, 4)]
lib_symbol("Servo", "M", (-4, 4, 4, -4), SERVO_PINS)
J_PINS = [pin("1", "+5V", -2, -5, 90, 2), pin("2", "GND", 2, -5, 90, 2)]
lib_symbol("Supply_5V", "J", (-4, 3, 4, -3), J_PINS)
C_PINS = [pin("1", "+", 0, 3, 270, 2), pin("2", "-", 0, -3, 90, 2)]
lib_symbol("C_Polarized", "C", (0, 0, 0, 0), C_PINS,
           '(polyline (pts (xy -1.524 0.508) (xy 1.524 0.508)) (stroke (width 0.3) (type default)) (fill (type none))) '
           '(polyline (pts (xy -1.524 -0.508) (xy 1.524 -0.508)) (stroke (width 0.3) (type default)) (fill (type none))) '
           '(text "+" (at -1.27 1.27 0) (effects (font (size 1 1))))', bare=True)

# ------------------------------------------------------------------ ESP32
EX, EY = 156, 118
place("ESP32_DevKit_V1_30pin", "U1", "ESP32 DevKit V1 (CH340C)", EX, EY, ESP_PINS, ref_at=(0, -18), val_at=(0, 18))
pins_by_name = {p[1]: p for p in ESP_PINS}


def esp(name):
    return pin_end(EX, EY, pins_by_name[name])


def fan_out(links, side):
    """links: [(esp_pin_end, target_end)], sorted top to bottom on both ends. Draws crossing-free
    orthogonal wires: pins above their target take inner tracks top-first, pins below bottom-first."""
    step = -2 if side == "left" else 2
    inner = (esp("EN")[0] if side == "left" else esp("D23")[0]) + 2 * step
    up = [l for l in links if l[1][1] < l[0][1]]
    down = [l for l in links if l[1][1] >= l[0][1]]
    tracks = {}
    for i, l in enumerate(sorted(up, key=lambda l: l[0][1])):
        tracks[id(l)] = inner + i * step
    for i, l in enumerate(sorted(down, key=lambda l: -l[0][1])):
        tracks[id(l)] = inner + i * step
    for l in links:
        (px, py), (cx, cy) = l
        tx = tracks[id(l)]
        wire((px, py), (tx, py), (tx, cy), (cx, cy))
    return min(tracks.values()) if side == "left" else max(tracks.values())


# ------------------------------------------------------------------ left: 7 IR sensors
left_sensors = [  # (ESP pin, ref, what), in the ESP32's top-to-bottom pin order
    ("D34", "IR4", "spot P1-04"), ("D32", "IR1", "spot P1-01"), ("D33", "IR2", "spot P1-02"),
    ("D25", "IR5", "under the gate arm"), ("D26", "IR6", "under the P1 arm"), ("D27", "IR7", "gate exit (inside)"),
    ("D13", "IR3", "spot P1-03"),
]
SLOT_L = 24
mid = (esp("D34")[1] + esp("D13")[1]) // 2
ys = [mid + SLOT_L * (i - 3) for i in range(len(left_sensors))]
# column position: outside the outermost track (7 signals need at most 4 tracks)
col_do_x = esp("EN")[0] - 2 * 2 - 2 * 4 - 4
sensor_x = col_do_x - 8
links = []
for (pname, ref, what), y in zip(left_sensors, ys):
    place("TCRT5000_DO_right", ref, f"TCRT5000 - {what}", sensor_x, y, IR_L, ref_at=(-5, -1), val_at=(-5, 1), just="right")
    links.append((esp(pname), pin_end(sensor_x, y, IR_L[2])))
    power("+3V3", *pin_end(sensor_x, y, IR_L[0]))
    power("GND", *pin_end(sensor_x, y, IR_L[1]))
fan_out(links, "left")

# ------------------------------------------------------------------ right: LEDs, servos, the P1 exit sensor
right_parts = [  # (ESP pin, kind, ref/label)
    # led: (resistor, RGB LED ref, spot, channel)
    ("D23", "led", ("R1", "D1", "P1-01", "green")), ("D22", "led", ("R2", "D1", "P1-01", "red")),
    ("D21", "servo", ("M1", "Servo, main gate (SG90)")), ("D19", "led", ("R3", "D2", "P1-02", "green")),
    ("D18", "servo", ("M2", "Servo, P1 barrier (SG90)")), ("D5", "led", ("R7", "D4", "P1-04", "green")),
    ("TX2/17", "led", ("R6", "D3", "P1-03", "red")), ("RX2/16", "led", ("R5", "D3", "P1-03", "green")),
    ("D4", "led", ("R4", "D2", "P1-02", "red")),
    ("D15", "ir", ("IR8", "TCRT5000 - P1 exit (inside)")),
]
SLOT = {"led": 8, "servo": 20, "ir": 24}
total = sum(SLOT[k] for _, k, _ in right_parts)
start = (esp("D23")[1] + esp("D15")[1]) // 2 - total // 2
x0 = esp("D23")[0] + 2 * 2 + 2 * 6 + 4          # left end of every right-hand part, outside the tracks
links = []
LED_LINKS = []   # (LED ref, spot, colour, resistor's free end)
for pname, kind, info in right_parts:
    if kind == "led":
        yc = start + 3
        rref, dref, spot, channel = info
        red = channel == "red"
        place("R", rref, "220" if red else "120", x0 + 4, yc, R_PINS, ref_at=(0, -2), val_at=(0, 2))
        text(f"{spot} {channel}", x0 + 9, yc - 1)
        LED_LINKS.append((dref, spot, channel, pin_end(x0 + 4, yc, R_PINS[1])))
        links.append((esp(pname), (x0, yc)))
    elif kind == "servo":
        ys_ = start + 6
        mref, label = info
        sx = x0 + 8
        place("Servo", mref, label, sx, ys_, SERVO_PINS, ref_at=(6, -1), val_at=(6, 1), just="left")
        vx, vy = pin_end(sx, ys_, SERVO_PINS[1])
        wire((vx, vy), (vx, vy + 2))
        power("+5V", vx, vy + 2, 180)
        power("GND", *pin_end(sx, ys_, SERVO_PINS[2]))
        links.append((esp(pname), pin_end(sx, ys_, SERVO_PINS[0])))
    else:
        ys_ = start + 10
        iref, label = info
        sx = x0 + 8
        place("TCRT5000_DO_left", iref, label, sx, ys_, IR_R, ref_at=(5, -1), val_at=(5, 1), just="left")
        power("+3V3", *pin_end(sx, ys_, IR_R[0]))
        power("GND", *pin_end(sx, ys_, IR_R[1]))
        links.append((esp(pname), pin_end(sx, ys_, IR_R[2])))
    start += SLOT[kind]
fan_out(links, "right")

# P1-04's red leg is on D14 (left side): GPIO 2 would sit high through a common-anode LED and block
# uploads. Its wire drops just outside the left pins, runs under everything to R8, then on to D4.
d14x, d14y = esp("D14")
BOT = 188
R8X = x0 + 2 * 2 + 2 * 6 + 4 + 18
wire((d14x, d14y), (d14x - 2, d14y), (d14x - 2, BOT), (R8X - 4, BOT))
place("R", "R8", "220", R8X, BOT, R_PINS, ref_at=(0, -2), val_at=(0, 2))
text("P1-04 red", R8X + 5, BOT - 1)
LED_LINKS.append(("D4", "P1-04", "red", pin_end(R8X, BOT, R_PINS[1])))

# ------------------------------------------------------------------ the four RGB LEDs, one 4-pin part per spot
# They sit in their own column. Each colour leg runs from its resistor along its own vertical track;
# wires may cross (no junction dot = no connection) but never overlap or end on another wire.
row_ys = {ly for *_, (lx, ly) in LED_LINKS}
servo_text_end = x0 + 40                       # servo/IR labels end before here
track_x = [servo_text_end + 2 * i for i in range(len(LED_LINKS))]
LX = track_x[-1] + 12                          # LED symbol centre x
spots = sorted({s for _, s, _, _ in LED_LINKS})
top = min(row_ys) - 2
cy_list = []
for i, s in enumerate(spots):
    cy = top + i * 16
    while {cy - 2, cy, cy + 2} & row_ys:
        cy += 1
    cy_list.append(cy)
pin_of = {"red": RGB_PINS[0], "green": RGB_PINS[1]}
led_at = {}
for s, cy in zip(spots, cy_list):
    dref = next(d for d, sp, _, _ in LED_LINKS if sp == s)
    place("LED_RGB_4pin_CA", dref, f"RGB LED {s} (common anode)", LX, cy, RGB_PINS,
          ref_at=(0, -6), val_at=(0, 6))
    power("+3V3", *pin_end(LX, cy, RGB_PINS[3]))
    no_connect(*pin_end(LX, cy, RGB_PINS[2]))
    led_at[s] = cy
# order tracks so the leg going furthest down takes the leftmost track (fewer crossings)
ordered = sorted(LED_LINKS, key=lambda l: l[3][1])
for (dref, s, colour, (rx, ry)), tx in zip(ordered, track_x):
    px, py = pin_end(LX, led_at[s], pin_of[colour])
    wire((rx, ry), (tx, ry), (tx, py), (px, py))

# ------------------------------------------------------------------ ESP32 power pins and unused pins
gl = esp("GND")  # first GND found is the left one; get both explicitly
left_gnd = pin_end(EX, EY, ESP_PINS[13])
right_gnd = pin_end(EX, EY, ESP_PINS[16 - 1 + 13])
v33 = pin_end(EX, EY, ESP_PINS[16 - 1 + 14])
no_connect(*left_gnd)        # both GND pins are the same net on the board; the right one is used
power("GND", *right_gnd, 270)
power("+3V3", *v33, 270)
used = {p for p, _, _ in left_sensors} | {p for p, _, _ in right_parts} | {"GND", "3V3", "D14"}
for p in ESP_PINS:
    if p[1] not in used:
        no_connect(*pin_end(EX, EY, p))

# ------------------------------------------------------------------ servo supply, bulk capacitor, power flags
JX, JY = 156, 176
place("Supply_5V", "J1", "5 V servo supply, 2 A or more", JX, JY, J_PINS, ref_at=(0, -5), val_at=(0, -7))
jv = pin_end(JX, JY, J_PINS[0])
jg = pin_end(JX, JY, J_PINS[1])
wire(jv, (jv[0], jv[1] + 2))
power("+5V", jv[0], jv[1] + 2, 180)
wire((jv[0], jv[1] + 2), (jv[0] - 4, jv[1] + 2))
power("PWR_FLAG", jv[0] - 4, jv[1] + 2, 180)
power("GND", *jg)
wire(jg, (jg[0] + 4, jg[1]))
power("PWR_FLAG", jg[0] + 4, jg[1])
CX, CY = 176, 178
place("C_Polarized", "C1", "1000 uF 16 V, near the servos", CX, CY, C_PINS, ref_at=(3, -1), val_at=(3, 1), just="left")
power("+5V", *pin_end(CX, CY, C_PINS[0]))
power("GND", *pin_end(CX, CY, C_PINS[1]))
# +3V3 comes from the ESP32's own regulator: flag it once so the rule check knows it is driven
FX, FY = 136, 176
power("+3V3", FX, FY)
wire((FX, FY), (FX + 4, FY))
power("PWR_FLAG", FX + 4, FY)

text("Access node (gate-node-01): main gate + parking P1\n"
     "- The ESP32 is powered by its own USB cable; the servos by the separate 5 V supply J1\n"
     "  (never from the ESP32's 5V/3V3 pins). C1 sits across J1, close to the servos.\n"
     "- Every GND symbol is the same wire: J1, ESP32, sensors and LED cathodes all share ground.\n"
     "- IR modules run from the ESP32's 3V3 so their output is safe for its inputs (LOW = car).\n"
     "  The inputs use internal pull-ups: a missing sensor reads 'no car'.\n"
     "- Interlock sensors (IR5, IR6) sit beside the path of each arm, where they see a car but not the\n"
     "  lowered arm. Exit sensors (IR7, IR8) sit on the inside, before the arm.\n"
     "- D1-D4 are 4-pin 5 mm RGB LEDs, COMMON ANODE, one per spot: the long leg (A) to 3V3, R and G legs\n"
     "  through their resistors to the pins (a colour lights when its pin is LOW), B not connected.\n"
     "  Firmware: LED_COMMON_ANODE 1. Crossing wires without a dot are not connected.\n"
     "- GPIO 2 is left free: through a common-anode LED it would sit high at boot and block uploads, so\n"
     "  P1-04's red leg is on D14 and P1-04's sensor on D34 (input only, the module has its own pull-up).\n"
     "- Red legs through 220 ohm (R2, R4, R6, R8); green legs through 120 ohm, anything 100-150 (R1, R3, R5, R7).",
     18, 12)

sch = (f'(kicad_sch (version 20231120) (generator "eeschema") (generator_version "8.0") (uuid "{ROOT}") (paper "A3")\n'
       '(title_block (title "Smart Compound - access node (main gate + parking P1)") (date "2026-11-23") (rev "3") '
       '(company "AASTMT Computer Engineering") (comment 1 "ESP32 DevKit V1 30-pin (CH340C), node gate-node-01"))\n'
       '(lib_symbols\n' + "".join(LIBS.values()) + ')\n' + "".join(ITEMS) +
       '(sheet_instances (path "/" (page "1")))\n)\n')
open(OUT, "w", encoding="utf8").write(sch)
print("wrote", OUT, len(sch), "bytes")
