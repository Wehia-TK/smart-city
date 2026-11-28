"""Home node (unit-101): four relays (three room lights + the AC fan), the ACS712 energy meter, the
SG90 door lock and the window reed switch, on one ESP32. Run: python generate_schematic.py home-node.kicad_sch"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from schlib import (Sheet, add_common, place_esp, fan_out, power_flags, pin, pin_end, R_PINS, LED_PINS,  # noqa: E402
                    SERVO_PINS, J_PINS, C_PINS)

sh = Sheet("home-node", "home", pwr_base=200)
add_common(sh, rails=("+3V3", "+5V", "+5V_LOAD"))

RELAY = ([pin("1", "VCC", -3, 11, 270, 2, "power_in"), pin("2", "JD-VCC", 1, 11, 270, 2, "power_in"),
          pin("3", "GND", -3, -11, 90, 2, "power_in")] +
         [pin(str(4 + i), f"IN{i + 1}", -10, 3 - 2 * i, 0, 4, "input") for i in range(4)] +
         [pin(str(8 + i), f"NO{i + 1}", 10, 7 - 2 * i, 180, 4) for i in range(4)] +
         [pin(str(12 + i), f"COM{i + 1}", 10, -1 - 2 * i, 180, 4) for i in range(4)])
sh.lib_symbol("Relay_Module_4ch", "K", (-6, 9, 6, -9), RELAY)
ACS = [pin("1", "IP+", -8, 2, 0, 4), pin("2", "IP-", -8, -2, 0, 4), pin("3", "VCC", 0, 7, 270, 2, "power_in"),
       pin("4", "GND", 0, -7, 90, 2, "power_in"), pin("5", "OUT", 8, 0, 180, 4)]
sh.lib_symbol("ACS712_5A_Module", "U", (-4, 5, 4, -5), ACS)
REED = [pin("1", "VCC", 0, 7, 270, 2), pin("2", "GND", 0, -7, 90, 2), pin("3", "DO", 8, 0, 180, 4)]
sh.lib_symbol("Reed_Switch_Module", "U", (-4, 5, 4, -5), REED)
FAN = [pin("1", "+", -4, 0, 0, 2), pin("2", "-", 4, 0, 180, 2)]
sh.lib_symbol("Fan", "M", (0, 0, 0, 0), FAN,
              '(circle (center 0 0) (radius 2.54) (stroke (width 0.254) (type default)) (fill (type none))) '
              '(polyline (pts (xy -1.5 1.2) (xy 1.5 -1.2)) (stroke (width 0) (type default)) (fill (type none))) '
              '(polyline (pts (xy -1.5 -1.2) (xy 1.5 1.2)) (stroke (width 0) (type default)) (fill (type none)))',
              bare=True)
sh.lib_symbol("Servo", "M", (-4, 4, 4, -4), SERVO_PINS)
sh.lib_symbol("Supply_5V", "J", (-4, 3, 4, -3), J_PINS)
sh.lib_symbol("C_Polarized", "C", (0, 0, 0, 0), C_PINS,
              '(polyline (pts (xy -1.524 0.508) (xy 1.524 0.508)) (stroke (width 0.3) (type default)) (fill (type none))) '
              '(polyline (pts (xy -1.524 -0.508) (xy 1.524 -0.508)) (stroke (width 0.3) (type default)) (fill (type none))) '
              '(text "+" (at -1.27 1.27 0) (effects (font (size 1 1))))', bare=True)

EX, EY = 156, 118
used = {"D23", "D22", "D21", "D19", "D18", "D34", "D26"}
esp = place_esp(sh, "U3", "ESP32 DevKit V1 (unit-101)", EX, EY, used)

# ------------------------------------------------------------------ right: relay module and its loads, door lock
RX, RY = 200, 104
sh.place("Relay_Module_4ch", "K1", "4-channel 5 V relay module", RX, RY, RELAY, ref_at=(19, 9), val_at=(19, 11), just="left")
sh.power("+3V3", *pin_end(RX, RY, RELAY[0]))
sh.power("+5V", *pin_end(RX, RY, RELAY[1]))
sh.power("GND", *pin_end(RX, RY, RELAY[2]))
links = [(esp(p), pin_end(RX, RY, RELAY[3 + i])) for i, p in enumerate(("D23", "D22", "D21", "D19"))]

# COM1-4 all take the metered load supply
bx = RX + 12
com_ends = [pin_end(RX, RY, RELAY[11 + i]) for i in range(4)]
for x, y in com_ends:
    sh.wire((x, y), (bx, y))
sh.wire((bx, com_ends[0][1]), (bx, com_ends[-1][1] + 2))
for x, y in com_ends[1:-1]:
    sh.junction(bx, y)
sh.junction(bx, com_ends[-1][1])
sh.power("+5V_LOAD", bx, com_ends[-1][1] + 2, 180)

# NO1-3 switch the room lights, NO4 the fan; each fans out to its own row
LX = RX + 22
loads = [("R31", "D31", "living room light"), ("R32", "D32", "study light"), ("R33", "D33", "bedroom light")]
rows = [RY - 27, RY - 19, RY - 11, RY - 1]
for i in range(4):
    nx, ny = pin_end(RX, RY, RELAY[7 + i])
    tx = RX + 12 + 2 * i
    ry = rows[i]
    if i < 3:
        rref, dref, label = loads[i]
        sh.wire((nx, ny), (tx, ny), (tx, ry), (LX, ry))
        sh.place("R", rref, "100", LX + 4, ry, R_PINS, ref_at=(0, -2), val_at=(0, 2))
        sh.place("LED", dref, f"white LED, {label}", LX + 12, ry, LED_PINS, ref_at=(0, -2), val_at=(7, 0), just="left")
        sh.power("GND", *pin_end(LX + 12, ry, LED_PINS[1]))
    else:
        sh.wire((nx, ny), (LX + 4, ry))
        sh.place("Fan", "M4", "40 mm 5 V fan (the AC)", LX + 8, ry, FAN, ref_at=(0, -4), val_at=(5, 0), just="left")
        sh.power("GND", *pin_end(LX + 8, ry, FAN[1]))

# door lock servo on D18, straight from the 5 V supply (not metered)
SX, SY = 196, 124
sh.place("Servo", "M3", "SG90 door lock", SX, SY, SERVO_PINS, ref_at=(6, -1), val_at=(6, 1), just="left")
vx, vy = pin_end(SX, SY, SERVO_PINS[1])
sh.wire((vx, vy), (vx, vy + 2))
sh.power("+5V", vx, vy + 2, 180)
sh.power("GND", *pin_end(SX, SY, SERVO_PINS[2]))
links.append((esp("D18"), pin_end(SX, SY, SERVO_PINS[0])))
fan_out(sh, esp, links, "right")

# ------------------------------------------------------------------ left: energy meter and window sensor
links = []
AX, AY = 112, 90
sh.place("ACS712_5A_Module", "U5", "ACS712 5 A, in the load supply", AX, AY, ACS, ref_at=(-5, 9), val_at=(-5, 11),
         just="right")
ipx, ipy = pin_end(AX, AY, ACS[0])
sh.wire((ipx, ipy), (ipx - 4, ipy))
sh.power("+5V", ipx - 4, ipy)
imx, imy = pin_end(AX, AY, ACS[1])
sh.wire((imx, imy), (imx - 4, imy))
sh.power("+5V_LOAD", imx - 4, imy, 180)
sh.power("+5V", *pin_end(AX, AY, ACS[2]))
sh.power("GND", *pin_end(AX, AY, ACS[3]))
# its 0-5 V output is divided by 2/3 so the ADC never sees more than 3.3 V
sh.place("R", "R34", "10k", AX + 12, AY, R_PINS, ref_at=(0, -2), val_at=(0, 2))
NX, NY = AX + 16, AY
sh.place("R", "R35", "20k", NX, NY + 4, R_PINS, rot=90, ref_at=(2, -1), val_at=(2, 1), just="left")
sh.power("GND", NX, NY + 8)
sh.junction(NX, NY)
links.append((esp("D34"), (NX, NY)))

WX, WY = 120, 128
sh.place("Reed_Switch_Module", "U6", "Reed switch module, window", WX, WY, REED, ref_at=(-5, -1), val_at=(-5, 1),
         just="right")
sh.power("+3V3", *pin_end(WX, WY, REED[0]))
sh.power("GND", *pin_end(WX, WY, REED[1]))
links.append((esp("D26"), pin_end(WX, WY, REED[2])))
fan_out(sh, esp, links, "left")

# ------------------------------------------------------------------ the node's 5 V supply
JX, JY = 156, 158
sh.place("Supply_5V", "J2", "5 V supply, 2 A or more", JX, JY, J_PINS, ref_at=(0, -5), val_at=(0, -7))
jv, jg = pin_end(JX, JY, J_PINS[0]), pin_end(JX, JY, J_PINS[1])
sh.wire(jv, (jv[0], jv[1] + 2))
sh.power("+5V", jv[0], jv[1] + 2, 180)
sh.power("GND", *jg)
CX, CY = 176, 160
sh.place("C_Polarized", "C2", "1000 uF 16 V, near the servo and relays", CX, CY, C_PINS, ref_at=(3, -1), val_at=(3, 1),
         just="left")
sh.power("+5V", *pin_end(CX, CY, C_PINS[0]))
sh.power("GND", *pin_end(CX, CY, C_PINS[1]))
power_flags(sh, 120, 176, ["+5V_LOAD"])   # +3V3 / +5V / GND are flagged once, on the access-node sheet

sh.text("Home node (unit-101): one apartment, one ESP32\n"
        "- The ESP32 runs from its own USB cable. J2 (5 V, 2 A) feeds the relay coils, the door-lock servo and,\n"
        "  through the ACS712, every switched load. C2 sits across J2, close to the servo and relays.\n"
        "- Relay module: remove the JD-VCC jumper. VCC (the input side) goes to 3V3 so the 3.3 V pins can\n"
        "  switch it; JD-VCC (the coils) goes to 5 V. Inputs are active LOW: a LOW pin turns a relay on.\n"
        "- The relays switch the three room lights (white LED + 100 ohm) and the 40 mm 5 V fan standing in\n"
        "  for the AC. All four COM terminals take +5V_LOAD, the supply after the ACS712.\n"
        "- ACS712 5 A: about 185 mV per amp, centred on 2.5 V. R34/R35 scale its output by 2/3 for D34 (ADC1).\n"
        "- Reed switch module on D26: magnet near = window closed.", 18, 12)
sh.write(sys.argv[1], "Smart Compound - home node (unit 101)", "1",
         "ESP32 DevKit V1 30-pin (CH340C), node unit-101")
