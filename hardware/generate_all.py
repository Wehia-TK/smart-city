"""Regenerate every node sheet and the top-level project sheet, then (if KiCad is installed) export the
full schematic as one PDF.

    python hardware/generate_all.py

Output: hardware/smart-compound.kicad_sch (open this one in KiCad: page 1 is the overview, pages 2-4
are the three boards) and hardware/smart-compound.pdf.
"""
import json
import os
import shutil
import subprocess
import sys

from schlib import TOP_UUID, SHEETS, mm, U

HERE = os.path.dirname(os.path.abspath(__file__))
for key, (_, rel, _) in SHEETS.items():
    folder, name = os.path.split(rel)
    subprocess.run([sys.executable, "generate_schematic.py", name], cwd=os.path.join(HERE, folder), check=True)

BOXES = {  # sheet key: (title, x, y, w, h, what it holds)
    "access": ("Access node (gate-node-01)", 30, 60, 60, 36,
               ["Main gate barrier: SG90 servo, IR under the arm, exit IR",
                "P1 barrier: SG90 servo, IR under the arm, exit IR",
                "P1 spots 01-04: TCRT5000 IR + 4-pin RGB LED each",
                "Separate 5 V servo supply J1 + 1000 uF C1"]),
    "street": ("Street node (street-node-01)", 130, 60, 60, 36,
               ["Two traffic-light heads (red / yellow / green)",
                "Side-road car-waiting IR (demand-actuated green)",
                "Six white street lamps, PWM-dimmed through Q1",
                "LDR (dusk) + HC-SR501 PIR (motion)"]),
    "home": ("Home node (unit-101)", 230, 60, 60, 36,
             ["4-channel relay: three room lights + 40 mm fan (AC)",
              "ACS712 5 A energy meter on the switched loads",
              "SG90 door lock, reed switch on the window",
              "Separate 5 V supply J2 + 1000 uF C2"]),
}
items = []
for key, (title, x, y, w, h, lines) in BOXES.items():
    suuid, rel, page = SHEETS[key]
    items.append(
        f'(sheet (at {mm(x)} {mm(y)}) (size {mm(w)} {mm(h)}) (fields_autoplaced yes) '
        f'(stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000)) (uuid "{suuid}")\n'
        f'(property "Sheetname" "{title}" (at {mm(x)} {round(y * 1.27 - 0.7, 4)} 0) '
        f'(effects (font (size 1.5 1.5) bold) (justify left bottom)))\n'
        f'(property "Sheetfile" "{rel}" (at {mm(x)} {round((y + h) * 1.27 + 0.6, 4)} 0) '
        f'(effects (font (size 1.27 1.27)) (justify left top)))\n'
        f'(instances (project "smart-compound" (path "/{TOP_UUID}" (page "{page}"))))\n)\n')
    body = "\\n".join(f"- {l}" for l in lines)
    items.append(f'(text "{body}" (exclude_from_sim no) (at {mm(x + 2)} {mm(y + 4)} 0) '
                 f'(effects (font (size 1.27 1.27)) (justify left top)) (uuid "{U()}"))\n')

overview = ("Smart Compound - table-top demo hardware (three ESP32 boards)\\n\\n"
            "Each box is one board on its own sheet: double-click it in KiCad, or see pages 2-4 of the PDF.\\n"
            "Every board is an ESP32 DevKit V1 (30-pin, CH340C) powered by its own USB cable. It joins the WiFi\\n"
            "and polls the hosted app over HTTPS (GET /api/device/<id>/poll), reporting its sensors and\\n"
            "picking up commands such as 'open barrier-P1'. Safety logic (barrier interlocks, traffic-light\\n"
            "interlock) runs on the board itself and keeps working without WiFi.\\n\\n"
            "Power names repeat across sheets (+5V, +3V3, GND) but every board has its own supplies;\\n"
            "only the grounds inside one board are joined. Firmware: firmware/compound-node (access node).\\n"
            "Street and home node pin choices: analog inputs on ADC1 only (GPIO 32-39), no boot-strap pins.")
items.append(f'(text "{overview}" (exclude_from_sim no) (at {mm(30)} {mm(22)} 0) '
             f'(effects (font (size 1.6 1.6)) (justify left top)) (uuid "{U()}"))\n')

sch = (f'(kicad_sch (version 20231120) (generator "eeschema") (generator_version "8.0") (uuid "{TOP_UUID}") '
       '(paper "A3")\n(title_block (title "Smart Compound - full hardware (all nodes)") (date "2026-11-28") '
       '(rev "1") (company "AASTMT Computer Engineering") '
       '(comment 1 "Access node, street node, home node: ESP32 DevKit V1 each"))\n(lib_symbols)\n'
       + "".join(items) + '(sheet_instances (path "/" (page "1")))\n)\n')
top = os.path.join(HERE, "smart-compound.kicad_sch")
open(top, "w", encoding="utf8").write(sch)
with open(os.path.join(HERE, "smart-compound.kicad_pro"), "w", encoding="utf8") as f:
    json.dump({"meta": {"filename": "smart-compound.kicad_pro", "version": 1}}, f)
print("wrote", top)

cli = shutil.which("kicad-cli") or r"D:\KICAD\bin\kicad-cli.exe"
if os.path.exists(cli):
    subprocess.run([cli, "sch", "export", "pdf", "-o", os.path.join(HERE, "smart-compound.pdf"), top], check=True)
    for key, (_, rel, _) in SHEETS.items():
        path = os.path.join(HERE, rel)
        subprocess.run([cli, "sch", "export", "pdf", "-o", path[:-len(".kicad_sch")] + ".pdf", path], check=True)
