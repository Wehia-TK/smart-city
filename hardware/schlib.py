"""Small helper library for the generated KiCad schematics (KiCad 8 file format; KiCad 10 opens it).

Coordinates are integers in grid units of 1.27 mm, so every wire end lands exactly on a pin end.
Each node sheet is also a child sheet of the top-level project `smart-compound.kicad_sch`, so every
symbol carries two instance paths: one for opening the sheet on its own, one for the full project.
"""
import uuid

G = 1.27
F = '(effects (font (size 1.27 1.27)))'
FH = '(effects (font (size 1.27 1.27)) (hide yes))'

TOP_PROJECT = "smart-compound"
TOP_UUID = "7d3c2b1a-5e6f-4a8b-9c0d-1e2f3a4b5c6d"
SHEETS = {  # key: (sheet symbol uuid, file relative to hardware/, page)
    "access": ("a1c0e5e5-0001-4c3a-8b2d-4e5f6a7b8c01", "access-node/access-node.kicad_sch", "2"),
    "street": ("a1c0e5e5-0002-4c3a-8b2d-4e5f6a7b8c02", "street-node/street-node.kicad_sch", "3"),
    "home": ("a1c0e5e5-0003-4c3a-8b2d-4e5f6a7b8c03", "home-node/home-node.kicad_sch", "4"),
}


def U():
    return str(uuid.uuid4())


def mm(v):
    return f"{round(v * G, 4):g}"


def pin(num, name, x, y, ang, length, kind="passive"):
    return (num, name, x, y, ang, length, kind, False)


def pin_end(sym_x, sym_y, p, rot=0):
    """Sheet position of a pin end for a symbol placed at (sym_x, sym_y), rotated rot degrees."""
    px, py = p[2], p[3]
    if rot == 0:
        dx, dy = px, -py
    elif rot == 90:
        dx, dy = -py, -px
    elif rot == 180:
        dx, dy = -px, py
    else:
        dx, dy = py, px
    return sym_x + dx, sym_y + dy


class Sheet:
    def __init__(self, project, sheet_key, pwr_base):
        self.project = project
        self.sheet_uuid = SHEETS[sheet_key][0] if sheet_key else None
        self.page = SHEETS[sheet_key][2] if sheet_key else "1"
        self.root = U()
        self.libs, self.items = {}, []
        self.pwr = pwr_base

    # ---------------------------------------------------------------- library
    def lib_symbol(self, name, ref, rect, pins, graphics="", power=False, bare=False):
        if name in self.libs:
            return
        x1, y1, x2, y2 = rect
        names = ('(pin_numbers hide) (pin_names (offset 0) hide) ' if bare
                 else f'(pin_names (offset {"0" if power else "1.016"})) ')
        s = f'(symbol "SC:{name}" {"(power) " if power else ""}{names}(exclude_from_sim no) (in_bom yes) (on_board yes)\n'
        if power:
            s += f'(property "Reference" "#PWR" (at 0 0 0) {FH})\n(property "Value" "{name}" (at 0 0 0) {F})\n'
        else:
            s += (f'(property "Reference" "{ref}" (at 0 {mm(y1 + 2)} 0) {F})\n'
                  f'(property "Value" "{name}" (at 0 {mm(y2 - 2)} 0) {F})\n')
        s += f'(property "Footprint" "" (at 0 0 0) {FH})\n(property "Datasheet" "" (at 0 0 0) {FH})\n'
        s += f'(property "Description" "" (at 0 0 0) {FH})\n'
        body = ""
        if rect != (0, 0, 0, 0):
            body = (f'(rectangle (start {mm(x1)} {mm(y1)}) (end {mm(x2)} {mm(y2)}) '
                    f'(stroke (width 0.254) (type default)) (fill (type background)))')
        s += f'(symbol "{name}_0_1" {body} {graphics})\n(symbol "{name}_1_1"\n'
        for num, pname, px, py, ang, length, kind, hidden in pins:
            s += (f'(pin {kind} line (at {mm(px)} {mm(py)} {ang}) (length {mm(length)}){" hide" if hidden else ""} '
                  f'(name "{pname}" {F}) (number "{num}" {F}))\n')
        self.libs[name] = s + '))\n'

    # ---------------------------------------------------------------- placing
    def _instances(self, ref, unit=1):
        s = f'(instances (project "{self.project}" (path "/{self.root}" (reference "{ref}") (unit {unit})))'
        if self.sheet_uuid:
            s += (f' (project "{TOP_PROJECT}" (path "/{TOP_UUID}/{self.sheet_uuid}" '
                  f'(reference "{ref}") (unit {unit})))')
        return s + ')\n'

    def place(self, name, ref, value, x, y, pins, rot=0, ref_at=(0, -6), val_at=(0, 6), just="",
              hide_ref=False, hide_val=False):
        j = f' (justify {just})' if just else ""
        fa = 0 if rot in (0, 180) or name in ("GND", "+3V3", "+5V", "PWR_FLAG") or name.startswith("+") else 90
        if fa == 90 and just in ("left", "right"):     # KiCad mirrors the justification of a rotated part's fields
            j = f' (justify {"right" if just == "left" else "left"})'
        s = (f'(symbol (lib_id "SC:{name}") (at {mm(x)} {mm(y)} {rot}) (unit 1) (exclude_from_sim no) '
             f'(in_bom yes) (on_board yes) (dnp no) (uuid "{U()}")\n')
        s += (f'(property "Reference" "{ref}" (at {mm(x + ref_at[0])} {mm(y + ref_at[1])} {fa}) '
              f'(effects (font (size 1.27 1.27)){j}{" (hide yes)" if hide_ref else ""}))\n')
        s += (f'(property "Value" "{value}" (at {mm(x + val_at[0])} {mm(y + val_at[1])} {fa}) '
              f'(effects (font (size 1.27 1.27)){j}{" (hide yes)" if hide_val else ""}))\n')
        s += f'(property "Footprint" "" (at {mm(x)} {mm(y)} 0) {FH})\n(property "Datasheet" "" (at {mm(x)} {mm(y)} 0) {FH})\n'
        for p in pins:
            s += f'(pin "{p[0]}" (uuid "{U()}"))\n'
        s += self._instances(ref) + ')\n'
        self.items.append(s)

    def wire(self, *pts):
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if (x1, y1) != (x2, y2):
                self.items.append(f'(wire (pts (xy {mm(x1)} {mm(y1)}) (xy {mm(x2)} {mm(y2)})) '
                                  f'(stroke (width 0) (type default)) (uuid "{U()}"))\n')

    def junction(self, x, y):
        self.items.append(f'(junction (at {mm(x)} {mm(y)}) (diameter 0) (color 0 0 0 0) (uuid "{U()}"))\n')

    def no_connect(self, x, y):
        self.items.append(f'(no_connect (at {mm(x)} {mm(y)}) (uuid "{U()}"))\n')

    def power(self, net, x, y, rot=0):
        self.pwr += 1
        flag = net == "PWR_FLAG"
        ref = f"#FLG{self.pwr:03d}" if flag else f"#PWR{self.pwr:03d}"
        if net == "GND":
            val_at = {0: (0, 4), 180: (0, -4), 90: (-4, 0), 270: (4, 0)}[rot]
        elif flag:
            val_at = {0: (0, -4), 180: (0, 4), 90: (-4, 0), 270: (4, 0)}[rot]
        else:
            val_at = {0: (0, -3), 180: (0, 3), 90: (-5, 0), 270: (5, 0)}[rot]
        self.place(net, ref, net, x, y, [("1", net, 0, 0, 0, 0, "", True)], rot, ref_at=(0, 0),
                   val_at=val_at, hide_ref=True)

    def text(self, s, x, y, size=1.27):
        s = s.replace('"', "'").replace("\n", "\\n")
        self.items.append(f'(text "{s}" (exclude_from_sim no) (at {mm(x)} {mm(y)} 0) '
                          f'(effects (font (size {size} {size})) (justify left top)) (uuid "{U()}"))\n')

    def write(self, out, title, rev, comment, paper="A3", extra=""):
        sch = (f'(kicad_sch (version 20231120) (generator "eeschema") (generator_version "8.0") '
               f'(uuid "{self.root}") (paper "{paper}")\n'
               f'(title_block (title "{title}") (date "2026-11-28") (rev "{rev}") '
               f'(company "AASTMT Computer Engineering") (comment 1 "{comment}"))\n'
               '(lib_symbols\n' + "".join(self.libs.values()) + ')\n' + "".join(self.items) + extra +
               '(sheet_instances (path "/" (page "1")))\n)\n')
        open(out, "w", encoding="utf8").write(sch)
        print("wrote", out, len(sch), "bytes")


# -------------------------------------------------------------------- common symbols
ESP_LEFT = ["EN", "VP/36", "VN/39", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13", "GND", "VIN"]
ESP_RIGHT = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "TX2/17", "RX2/16", "D4", "D2", "D15", "GND", "3V3"]
ESP_PINS = [pin(str(k + 1), nm, -12, 14 - 2 * k, 0, 4) for k, nm in enumerate(ESP_LEFT)]
ESP_PINS += [pin(str(k + 16), nm, 12, 14 - 2 * k, 180, 4) for k, nm in enumerate(ESP_RIGHT)]
R_PINS = [pin("1", "~", -4, 0, 0, 2), pin("2", "~", 4, 0, 180, 2)]
LED_PINS = [pin("1", "A", -4, 0, 0, 2), pin("2", "K", 4, 0, 180, 2)]
SERVO_PINS = [pin("1", "SIG", -8, 2, 0, 4), pin("2", "+5V", -2, -8, 90, 4), pin("3", "GND", 2, -8, 90, 4)]
J_PINS = [pin("1", "+5V", -2, -5, 90, 2), pin("2", "GND", 2, -5, 90, 2)]
C_PINS = [pin("1", "+", 0, 3, 270, 2), pin("2", "-", 0, -3, 90, 2)]
MOD3_R = [pin("1", "VCC", 0, 7, 270, 2), pin("2", "GND", 0, -7, 90, 2), pin("3", "OUT", 8, 0, 180, 4)]  # output on the right

_ARROW = ('(polyline (pts (xy -0.762 1.27) (xy 0 2.54)) (stroke (width 0) (type default)) (fill (type none))) '
          '(polyline (pts (xy 0 0) (xy 0 2.54)) (stroke (width 0) (type default)) (fill (type none))) '
          '(polyline (pts (xy 0 2.54) (xy 0.762 1.27)) (stroke (width 0) (type default)) (fill (type none)))')
_DIODE = ('(polyline (pts (xy -1.27 1.27) (xy -1.27 -1.27) (xy 1.27 0) (xy -1.27 1.27)) (stroke (width 0.254) (type default)) (fill (type none))) '
          '(polyline (pts (xy 1.27 1.27) (xy 1.27 -1.27)) (stroke (width 0.254) (type default)) (fill (type none))) '
          '(polyline (pts (xy -2.54 0) (xy 2.54 0)) (stroke (width 0) (type default)) (fill (type none)))')


def add_common(sh, rails=("+3V3", "+5V")):
    sh.lib_symbol("GND", "#PWR", (0, 0, 0, 0), [("1", "GND", 0, 0, 270, 0, "power_in", True)],
                  '(polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) (xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27)) '
                  '(stroke (width 0) (type default)) (fill (type none)))', power=True)
    for v in rails:
        sh.lib_symbol(v, "#PWR", (0, 0, 0, 0), [("1", v, 0, 0, 90, 0, "power_in", True)], _ARROW, power=True)
    sh.lib_symbol("PWR_FLAG", "#FLG", (0, 0, 0, 0), [("1", "pwr", 0, 0, 90, 0, "power_out", False)],
                  '(polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) '
                  '(stroke (width 0) (type default)) (fill (type none)))', power=True)
    sh.lib_symbol("ESP32_DevKit_V1_30pin", "U", (-8, 16, 8, -16), ESP_PINS, f'(text "USB" (at 0 -17.78 0) {F})')
    sh.lib_symbol("R", "R", (-2, 0.7, 2, -0.7), R_PINS, bare=True)
    sh.lib_symbol("LED", "D", (0, 0, 0, 0), LED_PINS, _DIODE, bare=True)


def fan_out(sh, esp, links, side):
    """Crossing-free orthogonal wires from ESP32 pins to targets listed in the same top-to-bottom order."""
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
        sh.wire((px, py), (tx, py), (tx, cy), (cx, cy))


def power_flags(sh, x, y, nets):
    """One PWR_FLAG per rail, in a row starting at (x, y): tells the rule check where power comes from."""
    for i, net in enumerate(nets):
        px = x + 14 * i
        sh.power(net, px, y)
        sh.wire((px, y), (px + 4, y))
        sh.power("PWR_FLAG", px + 4, y)


def place_esp(sh, ref, value, ex, ey, used):
    """Place the ESP32, tie its GND/3V3 pins, flag every unused pin, and return a pin-end lookup."""
    sh.place("ESP32_DevKit_V1_30pin", ref, value, ex, ey, ESP_PINS, ref_at=(0, -18), val_at=(0, 18))
    by = {}
    for p in ESP_PINS:
        by.setdefault(p[1], p)

    def esp(name):
        return pin_end(ex, ey, by[name])

    sh.no_connect(*pin_end(ex, ey, ESP_PINS[13]))          # both GND pins are the same net on the board
    sh.power("GND", *pin_end(ex, ey, ESP_PINS[15 + 13]), 270)
    sh.power("+3V3", *pin_end(ex, ey, ESP_PINS[15 + 14]), 270)
    for p in ESP_PINS:
        if p[1] not in used and p[1] not in ("GND", "3V3"):
            sh.no_connect(*pin_end(ex, ey, p))
    return esp
