"""Street node (street-node-01): two traffic-light heads, the side-road car sensor, six street lights,
the LDR and the PIR, on one ESP32. Run: python generate_schematic.py street-node.kicad_sch"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from schlib import (Sheet, add_common, place_esp, fan_out, power_flags, pin, pin_end, R_PINS, LED_PINS,  # noqa: E402
                    MOD3_R)

sh = Sheet("street-node", "street", pwr_base=100)
add_common(sh)
IR_PINS = [pin("1", "VCC", 0, 7, 270, 2), pin("2", "GND", 0, -7, 90, 2), pin("3", "DO", 8, 0, 180, 4)]
sh.lib_symbol("TCRT5000_DO_right", "IR", (-4, 5, 4, -5), IR_PINS)
sh.lib_symbol("HC-SR501_PIR", "U", (-4, 5, 4, -5), MOD3_R)
sh.lib_symbol("LDR", "R", (-2, 0.9, 2, -0.9), R_PINS,
              '(polyline (pts (xy -1.27 2.54) (xy 0 1.27)) (stroke (width 0) (type default)) (fill (type none))) '
              '(polyline (pts (xy 0 2.54) (xy 1.27 1.27)) (stroke (width 0) (type default)) (fill (type none)))', bare=True)
NPN = [pin("1", "B", 5, 0, 180, 3), pin("2", "C", -2, 5, 270, 3), pin("3", "E", -2, -5, 90, 3)]
sh.lib_symbol("NPN", "Q", (0, 0, 0, 0), NPN,
              '(polyline (pts (xy 1.27 1.905) (xy 1.27 -1.905)) (stroke (width 0.3) (type default)) (fill (type none))) '
              '(polyline (pts (xy 2.54 0) (xy 1.27 0)) (stroke (width 0) (type default)) (fill (type none))) '
              '(polyline (pts (xy 1.27 0.762) (xy -2.54 2.54)) (stroke (width 0) (type default)) (fill (type none))) '
              '(polyline (pts (xy 1.27 -0.762) (xy -2.54 -2.54)) (stroke (width 0) (type default)) (fill (type none))) '
              '(polyline (pts (xy -1.4 -2.4) (xy -2.54 -2.54) (xy -2.2 -1.5)) (stroke (width 0) (type default)) (fill (type none))) '
              '(circle (center 0 0) (radius 3.2) (stroke (width 0.254) (type default)) (fill (type none)))', bare=True)

EX, EY = 156, 118
used = {"D23", "D22", "D21", "D19", "D18", "TX2/17", "D34", "D32", "D25", "D27", "VIN"}
esp = place_esp(sh, "U2", "ESP32 DevKit V1 (street-node-01)", EX, EY, used)
vx, vy = esp("VIN")
sh.power("+5V", vx, vy, 180)          # VIN carries the USB 5 V out to the PIR and the street lights

# ------------------------------------------------------------------ right: the two traffic-light heads
heads = [("D23", "R11", "D11", "main road red", "220"), ("D22", "R12", "D12", "main road yellow", "220"),
         ("D21", "R13", "D13", "main road green", "120"), ("D19", "R14", "D14", "side road red", "220"),
         ("D18", "R15", "D15", "side road yellow", "220"), ("TX2/17", "R16", "D16", "side road green", "120")]
start = (esp("D23")[1] + esp("TX2/17")[1]) // 2 - 8 * len(heads) // 2 - 4   # keep clear of the GND/3V3 pins
x0 = esp("D23")[0] + 2 * 2 + 2 * 6 + 4
links = []
for pname, rref, dref, label, rval in heads:
    yc = start + 3
    sh.place("R", rref, rval, x0 + 4, yc, R_PINS, ref_at=(0, -2), val_at=(0, 2))
    sh.place("LED", dref, f"LED {label}", x0 + 12, yc, LED_PINS, ref_at=(0, -2), val_at=(7, 0), just="left")
    sh.power("GND", *pin_end(x0 + 12, yc, LED_PINS[1]))
    links.append((esp(pname), (x0, yc)))
    start += 8
fan_out(sh, esp, links, "right")

# ------------------------------------------------------------------ left: LDR, side-road IR, street lights, PIR
links = []
# 1. LDR divider: +3V3 - LDR - node - 10k - GND, node to D34 (ADC1). Brighter light = higher voltage.
NX, NY = 124, 70
sh.place("LDR", "R17", "LDR (GL5528)", NX, NY - 4, R_PINS, rot=90, ref_at=(2, -1), val_at=(2, 1), just="left")
sh.place("R", "R18", "10k", NX, NY + 4, R_PINS, rot=90, ref_at=(2, -1), val_at=(2, 1), just="left")
sh.power("+3V3", NX, NY - 8)
sh.power("GND", NX, NY + 8)
sh.junction(NX, NY)
links.append((esp("D34"), (NX, NY)))

# 2. side-road "car waiting" sensor
IX, IY = 120, 96
sh.place("TCRT5000_DO_right", "IR9", "TCRT5000 - side road, car waiting", IX, IY, IR_PINS,
         ref_at=(-5, -1), val_at=(-5, 1), just="right")
sh.power("+3V3", *pin_end(IX, IY, IR_PINS[0]))
sh.power("GND", *pin_end(IX, IY, IR_PINS[1]))
links.append((esp("D32"), pin_end(IX, IY, IR_PINS[2])))

# 3. street lights: D25 (PWM) - 1k - NPN; six white LEDs, each with its own 100 ohm from +5V, into the collector
QX, QY = 115, 140
sh.place("NPN", "Q1", "2N2222 (or BC337)", QX, QY, NPN, ref_at=(-6, 4), val_at=(-6, 6), just="right")
sh.place("R", "R19", "1k", QX + 9, QY, R_PINS, ref_at=(0, -2), val_at=(0, 2))
links.append((esp("D25"), pin_end(QX + 9, QY, R_PINS[1])))
sh.power("GND", *pin_end(QX, QY, NPN[2]))
cx, cy = pin_end(QX, QY, NPN[1])
bus_xs = [cx - 8 * (i + 1) for i in range(6)]
sh.wire((cx, cy), (bus_xs[-1], cy))
for i, bx in enumerate(bus_xs):
    sh.place("R", f"R{20 + i}", "100", bx, cy - 16, R_PINS, rot=90, ref_at=(2, -1), val_at=(2, 1), just="left")
    sh.place("LED", f"D{17 + i}", f"white, lamp {i + 1}", bx, cy - 8, LED_PINS, rot=270,
             ref_at=(2, 0), val_at=(2, 1), just="left", hide_val=True)
    sh.power("+5V", bx, cy - 20)
    sh.wire((bx, cy - 4), (bx, cy))
    if i < 5:
        sh.junction(bx, cy)
sh.text("D17-D22: white 5 mm LEDs, the six street lamps", bus_xs[-1] - 2, cy - 30)

# 4. PIR motion sensor (needs 5 V; its output is 3.3 V, safe for the ESP32)
PX, PY = 120, 170
sh.place("HC-SR501_PIR", "U4", "HC-SR501 PIR, pavement", PX, PY, MOD3_R, ref_at=(-5, -1), val_at=(-5, 1), just="right")
sh.power("+5V", *pin_end(PX, PY, MOD3_R[0]))
sh.power("GND", *pin_end(PX, PY, MOD3_R[1]))
links.append((esp("D27"), pin_end(PX, PY, MOD3_R[2])))
fan_out(sh, esp, links, "left")
# +3V3 / +5V / GND are flagged once for the whole project, on the access-node sheet. Check this sheet
# through the top-level project (smart-compound.kicad_sch), not on its own.

sh.text("Street node (street-node-01): traffic lights + street lights, one ESP32\n"
        "- Powered by its own USB cable. VIN carries that USB 5 V to the PIR and the street-light LEDs\n"
        "  (about 120 mA for all six); everything else runs from the ESP32's 3V3.\n"
        "- Traffic lights: one LED per colour, 220 ohm on red/yellow, 120 ohm on green (100-150 is fine).\n"
        "  The side road only gets green when IR9 sees a waiting car (demand-actuated, like the 3D map).\n"
        "- Street lights: D25 PWM dims all six lamps together through Q1. Any small NPN works; do not use\n"
        "  an IRF520 module here, it barely switches on from a 3.3 V pin.\n"
        "- LDR divider on D34 (ADC1, works with WiFi on): lamps on at dusk; the PIR on D27 brightens them.\n"
        "- Inputs: IR9 output LOW = car (internal pull-up), PIR output HIGH = motion.", 18, 12)
sh.write(sys.argv[1], "Smart Compound - street node (traffic lights + street lights)", "1",
         "ESP32 DevKit V1 30-pin (CH340C), node street-node-01")
