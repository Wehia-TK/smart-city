"""
Smart Compound — 1:64 Table-Top Graduation Project 3D Model (Blender 4.x / bpy)
=============================================================================
Real-world millimeter dimensions (scale_length = 0.001, 1 Blender Unit = 1 mm).
Every dimension is buildable from 5 mm / 3 mm foam board, wood strips, dowel
rods, popsicle sticks, and off-the-shelf ESP32 + sensor modules.

How to run:
  1. Open Blender 4.x on a fresh/empty scene (default cube is deleted automatically).
  2. Switch to the Scripting workspace, open or paste this file, and click Run Script.
  3. Outputs (.blend, .glb, and 1920x1080 Eevee PNG renders) are written to OUTPUT_DIR.
  4. Check Window -> Toggle System Console (or terminal) for the full Cut List & BOM.
"""

import math
import os
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector


# =============================================================================
# TOP-LEVEL PARAMETERS (ALL DIMENSIONS IN MILLIMETERS) — TWEAK & RE-RUN
# =============================================================================

# Output folder (defaults to ~/SmartCompound_Output if .blend is unsaved)
try:
    OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "renders")
except NameError:   # pasted into Blender's text editor
    OUTPUT_DIR = os.path.join(os.path.expanduser("~"), "SmartCompound_Output")
if not os.path.isdir(os.path.dirname(OUTPUT_DIR)):
    OUTPUT_DIR = os.path.join(os.path.expanduser("~"), "SmartCompound_Output")
PROJECT_BASENAME = "smart_compound"

# Toggle whether to render PNGs / export GLB / save .blend at end of script
DO_RENDER_PNGS = True
DO_EXPORT_GLB = True
DO_SAVE_BLEND = True
LEAVE_BASE_TRANSPARENT_IN_VIEWPORT = False

# Render settings
RENDER_RES_X = 1920
RENDER_RES_Y = 1080
EEVEE_SAMPLES = 64

# --- Scale & Base Foam Board ---
SCALE_RATIO = 64  # 1:64 (real 1 m = 15.625 mm)
BASE_W = 700.0    # X dimension (left to right)
BASE_D = 500.0    # Y dimension (front to back)
BASE_T = 5.0      # Foam board thickness
LEG_H = 40.0      # Raised clearance underneath for ESP32s & breadboards
LEG_W = 25.0      # Square wooden leg cross-section
LEG_INSET = 25.0  # Leg center distance from board corners
WIRE_HOLE_DIA = 6.0

Z_BASE_BOTTOM = LEG_H              # 40.0 mm
Z_BASE_TOP = LEG_H + BASE_T        # 45.0 mm

# --- Roads, Kerbs & Pavements ---
LANE_W = 55.0
ROAD_W = LANE_W * 2.0              # 110.0 mm two-way road
ROAD_T = 5.0                       # 5 mm foam strip on top of base
KERB_H = 3.0                       # 3 mm kerb rise above road
KERB_W = 4.0
PAVEMENT_W = 20.0
PAVEMENT_T = ROAD_T + KERB_H       # 8.0 mm total above base (5 mm + 3 mm riser)

Z_ROAD_TOP = Z_BASE_TOP + ROAD_T         # 50.0 mm
Z_PAVEMENT_TOP = Z_BASE_TOP + PAVEMENT_T # 53.0 mm

# Main road runs horizontally left -> right
ROAD_MAIN_Y0 = 120.0
ROAD_MAIN_Y1 = ROAD_MAIN_Y0 + ROAD_W     # 230.0 mm
ROAD_MAIN_YC = ROAD_MAIN_Y0 + LANE_W     # 175.0 mm (centre line)
ROAD_MAIN_X0 = 0.0
ROAD_MAIN_X1 = 675.0                     # Ends cleanly near Smart Home

# Right-hand traffic lane centres along main road
MAIN_ENTRY_LANE_Y = ROAD_MAIN_Y0 + LANE_W * 0.5  # 147.5 mm (heading +X)
MAIN_EXIT_LANE_Y = ROAD_MAIN_YC + LANE_W * 0.5   # 202.5 mm (heading -X)

# T-junction vertical side road (middle of the board)
TJUNC_XC = 350.0                         # Exact centre of 700 mm board
SIDE_ROAD_X0 = TJUNC_XC - LANE_W         # 295.0 mm
SIDE_ROAD_X1 = TJUNC_XC + LANE_W         # 405.0 mm
SIDE_ROAD_Y0 = ROAD_MAIN_Y1              # 230.0 mm
SIDE_ROAD_Y1 = 445.0                     # Meets horizontal P1 entrance
SIDE_OUT_LANE_X = SIDE_ROAD_X0 + LANE_W * 0.5    # 322.5 mm (heading -Y out of P1)
SIDE_IN_LANE_X = TJUNC_XC + LANE_W * 0.5         # 377.5 mm (heading +Y into P1)

# --- Module 1: Main Gate & QR Scan Point ---
GATE_ARM_X = 95.0
GUARD_BOOTH_SIZE = (40.0, 40.0, 45.0)    # W, D, H
GUARD_BOOTH_X0 = 12.0
GUARD_BOOTH_Y0 = 56.0
QR_AREA_SIZE = (120.0, 80.0)             # Free scan point zone near gate
QR_AREA_X0 = 72.0
QR_AREA_Y0 = 10.0

# Barrier & SG90 Servo parameters (shared by Main Gate & Parking P1)
BARRIER_ARM_L = 114.0                    # Wooden ice-cream stick length
BARRIER_ARM_H = 10.0                     # Stick width (vertical when closed)
BARRIER_ARM_T = 2.0                      # Stick thickness
BARRIER_ARM_TAIL = 12.0                  # Rear overhang behind pivot
SERVO_POST_SIZE = (30.0, 20.0, 30.0)     # X, Y, Z
SG90_BODY_L = 23.0                       # Body length along tab axis
SG90_BODY_W = 12.5                       # Body width
SG90_BODY_H = 22.5                       # Body depth along shaft axis
SG90_TAB_L = 32.5                        # Total length across mounting tabs
SG90_TAB_T = 2.5
SG90_TAB_OFFSET = 16.0                   # From bottom of body to tab underside
SG90_SHAFT_FROM_END = 6.0                # Output shaft distance from one end of 23 mm body

# TCRT5000 IR Sensor Module parameters
TCRT_PCB_L = 32.0
TCRT_PCB_W = 14.0
TCRT_PCB_T = 1.6
TCRT_HEAD_L = 10.0
TCRT_HEAD_W = 6.0
TCRT_HEAD_H = 7.0
GATE_INTERLOCK_OFFSET_X = 20.0           # Just past arm, clear of lowered stick
GATE_EXIT_OFFSET_X = 60.0                # Inside, 60 mm before arm on exit lane

# --- Module 2: Parking P1 (upper-left, within ~210 mm of Main Gate) ---
P1_SPOT_W = 45.0
P1_SPOT_L = 85.0
P1_SPOT_COUNT = 4
P1_LINE_W = 1.5
P1_AISLE_W = 80.0                        # Driving aisle in front of spots
P1_LOT_X0 = 35.0                         # Spot head edge
P1_LOT_Y0 = 295.0                        # South edge of P1-01
P1_LOT_Y1 = P1_LOT_Y0 + P1_SPOT_W * P1_SPOT_COUNT  # 475.0 mm
P1_AISLE_X0 = P1_LOT_X0 + P1_SPOT_L      # 120.0 mm
P1_AISLE_X1 = P1_AISLE_X0 + P1_AISLE_W   # 200.0 mm

# Horizontal two-way P1 entrance neck joining vertical side road to P1 aisle
P1_ENT_Y0 = 335.0
P1_ENT_Y1 = P1_ENT_Y0 + ROAD_W           # 445.0 mm
P1_ENT_YC = P1_ENT_Y0 + LANE_W           # 390.0 mm
P1_BARRIER_X = 275.0                     # Arm plane across P1 entrance
P1_LED_POST_H = 15.0
P1_LED_X = P1_LOT_X0 - 12.0              # 23.0 mm (at head of each spot)
P1_OCCUPIED_SPOT_INDEX = 1               # 0-based -> P1-02 has parked car + red LED

# --- 5 mm Diffused LED Dimensions ---
LED_DIA = 5.0
LED_H = 8.6

# --- Module 3: Traffic Lights (T-junction) ---
TL_POLE_H = 80.0
TL_POLE_DIA = 4.0
TL_HEAD_SIZE = (12.0, 10.0, 36.0)        # Width, Depth, Height
TL_SIDE_STOP_Y = ROAD_MAIN_Y1 + PAVEMENT_W + 2.0    # 252.0 mm
TL_SIDE_IR_OFFSET = 40.0                             # 40 mm before stop line
TL_MAIN_STOP_WEST_X = 260.0
TL_MAIN_STOP_EAST_X = SIDE_ROAD_X1 + 10.0            # 415.0 mm
ZEBRA_X0 = 268.0
ZEBRA_X1 = 290.0

# --- Module 4: Street Lights ---
SL_COUNT = 6
SL_SPACING = 70.0
SL_FIRST_X = 310.0                       # 310, 380, 450, 520, 590, 660 mm
SL_Y = ROAD_MAIN_Y0 - PAVEMENT_W * 0.6   # 108.0 mm (on south pavement)
SL_POLE_H = 100.0
SL_POLE_DIA = 3.0
SL_ARM_REACH = 22.0
LDR_DIA = 5.0
LDR_POST_H = 8.0
PIR_POST_H = 30.0
PIR_BOARD_SIZE = (32.0, 24.0, 1.6)       # W, H, T
PIR_DOME_DIA = 23.0
PIR_X = 415.0
PIR_Y = 82.0                             # Facing +Y onto main road pavement

# --- Module 5: Smart Home ("unit 101") ---
HOME_W = 140.0                           # X
HOME_D = 110.0                           # Y
HOME_H = 80.0                            # Z (total wall height from base top)
HOME_WALL_T = 5.0
HOME_FLOOR_T = 5.0
HOME_X0 = 520.0                          # X: 520..660
HOME_Y0 = 345.0                          # Y: 345..455
HOME_ROOF_OVERHANG = 4.0
HOME_ROOF_T = 5.0
HOME_ROOF_EXPLODE_Z = 40.0               # Raised 40 mm in exploded copy
HOME_DRIVEWAY_X0 = 535.0
HOME_DRIVEWAY_W = 50.0
HOME_DOOR_W = 26.0
HOME_DOOR_H = 45.0
HOME_WIN_W = 32.0
HOME_WIN_H = 26.0
REED_MOD_SIZE = (25.0, 10.0, 3.0)
AC_FAN_SIZE = (80.0, 80.0, 25.0)         # H, W, Thickness (mounted on west wall)

# --- Hidden Electronics (under base, Z <= 40 mm) ---
ESP32_SIZE = (55.0, 28.0, 12.0)          # L, W, H (with headers)
BREADBOARD_SIZE = (165.0, 55.0, 10.0)
CAP_DIA = 10.0
CAP_H = 12.5
DC_JACK_SIZE = (14.0, 11.0, 11.0)

# --- Toy Cars (1:64 Hot Wheels) ---
CAR_L = 75.0
CAR_W = 30.0
CAR_H = 25.0


# =============================================================================
# GLOBAL TRACKERS FOR CUT LIST, COMPONENT BOM & WIRE HOLES
# =============================================================================

CUT_LIST = []         # List of dicts: {material, part, w, d, h, qty, notes}
COMPONENT_BOM = {}    # Dict of component_key -> count
WIRE_HOLES = []       # List of (x, y, label)


def log_cut(material, part, w, d, h, qty=1, notes=""):
    CUT_LIST.append({
        "material": material,
        "part": part,
        "w": round(float(w), 1),
        "d": round(float(d), 1),
        "h": round(float(h), 1),
        "qty": int(qty),
        "notes": notes,
    })


def log_component(key, qty=1):
    COMPONENT_BOM[key] = COMPONENT_BOM.get(key, 0) + int(qty)


def register_wire_hole(x, y, label):
    WIRE_HOLES.append((float(x), float(y), label))


# =============================================================================
# SCENE RESET, UNITS & COLLECTIONS
# =============================================================================

def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    for block_coll in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.lights,
        bpy.data.cameras,
        bpy.data.curves,
    ):
        for block in list(block_coll):
            if block.users == 0:
                block_coll.remove(block)

    scene_coll = bpy.context.scene.collection
    for coll in list(scene_coll.children):
        scene_coll.children.unlink(coll)
    for coll in list(bpy.data.collections):
        if coll.users == 0:
            bpy.data.collections.remove(coll)


def setup_units_and_viewport():
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 0.001
    scene.unit_settings.length_unit = 'MILLIMETERS'

    # Adjust any open 3D Viewports so 700 mm board isn't clipped at default 100 BU
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.clip_start = 1.0
                        space.clip_end = 5000.0


def create_collections():
    names = [
        "Base_Roads",
        "Main_Gate",
        "Parking_P1",
        "Traffic_Lights",
        "Street_Lights",
        "Smart_Home",
        "Electronics",
        "Cars",
        "Studio",
    ]
    colls = {}
    root = bpy.context.scene.collection
    for name in names:
        c = bpy.data.collections.new(name)
        root.children.link(c)
        colls[name] = c
    return colls


# =============================================================================
# MATERIALS (BLENDER 4.x SAFE)
# =============================================================================

def set_bsdf_input(bsdf, names, value):
    for name in names:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return


def make_material(
    name,
    color,
    roughness=0.6,
    metallic=0.0,
    emission_color=None,
    emission_strength=0.0,
    alpha=1.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        rgba = (color[0], color[1], color[2], 1.0)
        set_bsdf_input(bsdf, ("Base Color",), rgba)
        set_bsdf_input(bsdf, ("Roughness",), roughness)
        set_bsdf_input(bsdf, ("Metallic",), metallic)
        if emission_color is not None and emission_strength > 0.0:
            em_rgba = (emission_color[0], emission_color[1], emission_color[2], 1.0)
            set_bsdf_input(bsdf, ("Emission Color", "Emission"), em_rgba)
            set_bsdf_input(bsdf, ("Emission Strength",), emission_strength)
        if alpha < 1.0:
            set_bsdf_input(bsdf, ("Alpha",), alpha)
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = 'BLENDED'
            elif hasattr(mat, "blend_method"):
                mat.blend_method = 'BLEND'
            if hasattr(mat, "shadow_method"):
                mat.shadow_method = 'NONE'
    return mat


def set_material_transparency(mat, alpha):
    """Toggle material opacity cleanly across Blender 4.0-4.5+."""
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.use_nodes else None
    if bsdf:
        set_bsdf_input(bsdf, ("Alpha",), alpha)
    if alpha < 0.999:
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'BLENDED'
        elif hasattr(mat, "blend_method"):
            mat.blend_method = 'BLEND'
        if hasattr(mat, "shadow_method"):
            mat.shadow_method = 'NONE'
    else:
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'DITHERED'
        elif hasattr(mat, "blend_method"):
            mat.blend_method = 'OPAQUE'
        if hasattr(mat, "shadow_method"):
            mat.shadow_method = 'OPAQUE'


def create_materials():
    return {
        "asphalt": make_material("Mat_Asphalt", (0.09, 0.095, 0.105), roughness=0.88),
        "grass": make_material("Mat_Grass", (0.14, 0.38, 0.12), roughness=0.92),
        "pavement": make_material("Mat_Pavement", (0.58, 0.59, 0.60), roughness=0.82),
        "kerb": make_material("Mat_Kerb", (0.68, 0.68, 0.66), roughness=0.80),
        "foam": make_material("Mat_Foam_White", (0.91, 0.90, 0.87), roughness=0.75),
        "foam_roof": make_material("Mat_Foam_Roof", (0.76, 0.34, 0.24), roughness=0.72),
        "wood": make_material("Mat_Wood", (0.62, 0.44, 0.25), roughness=0.68),
        "wood_dark": make_material("Mat_Wood_Dark", (0.36, 0.22, 0.11), roughness=0.62),
        "red": make_material("Mat_Paint_Red", (0.80, 0.06, 0.06), roughness=0.45),
        "white": make_material("Mat_Paint_White", (0.95, 0.95, 0.95), roughness=0.48),
        "ghost_open": make_material("Mat_Ghost_Open", (0.95, 0.35, 0.30), roughness=0.40, alpha=0.28),
        "led_green": make_material(
            "Mat_LED_Green", (0.05, 0.95, 0.15), roughness=0.22,
            emission_color=(0.05, 1.0, 0.18), emission_strength=8.0
        ),
        "led_red": make_material(
            "Mat_LED_Red", (0.98, 0.05, 0.04), roughness=0.22,
            emission_color=(1.0, 0.06, 0.04), emission_strength=8.0
        ),
        "led_yellow": make_material(
            "Mat_LED_Yellow", (1.0, 0.78, 0.02), roughness=0.22,
            emission_color=(1.0, 0.80, 0.04), emission_strength=8.0
        ),
        "led_white": make_material(
            "Mat_LED_White", (1.0, 0.97, 0.88), roughness=0.22,
            emission_color=(1.0, 0.96, 0.85), emission_strength=9.0
        ),
        "led_red_off": make_material("Mat_LED_Red_Off", (0.28, 0.03, 0.03), roughness=0.30),
        "led_yellow_off": make_material("Mat_LED_Yellow_Off", (0.30, 0.22, 0.02), roughness=0.30),
        "led_green_off": make_material("Mat_LED_Green_Off", (0.03, 0.24, 0.05), roughness=0.30),
        "pcb": make_material("Mat_PCB_Green", (0.04, 0.34, 0.12), roughness=0.38),
        "pcb_dark": make_material("Mat_PCB_ESP32", (0.03, 0.12, 0.20), roughness=0.38),
        "servo_blue": make_material("Mat_Servo_Blue", (0.05, 0.28, 0.78), roughness=0.30),
        "black_plastic": make_material("Mat_Black_Plastic", (0.05, 0.05, 0.055), roughness=0.45),
        "metal": make_material("Mat_Metal_Silver", (0.76, 0.78, 0.80), roughness=0.28, metallic=0.90),
        "pir_dome": make_material("Mat_PIR_Dome", (0.96, 0.96, 0.94), roughness=0.35),
        "ldr": make_material("Mat_LDR_Orange", (0.78, 0.30, 0.08), roughness=0.42),
        "sign_blue": make_material("Mat_Sign_Blue", (0.06, 0.24, 0.62), roughness=0.42),
        "glass": make_material("Mat_Glass", (0.62, 0.82, 0.95), roughness=0.10, alpha=0.35),
        "cap_blue": make_material("Mat_Cap_Blue", (0.06, 0.10, 0.26), roughness=0.35),
        "qr_pad": make_material("Mat_QR_Pad", (0.85, 0.87, 0.84), roughness=0.78),
        "car_red": make_material("Mat_Car_Red", (0.78, 0.07, 0.07), roughness=0.22, metallic=0.25),
        "car_blue": make_material("Mat_Car_Blue", (0.07, 0.24, 0.76), roughness=0.22, metallic=0.25),
        "car_yellow": make_material("Mat_Car_Yellow", (0.90, 0.68, 0.04), roughness=0.22, metallic=0.20),
        "car_glass": make_material("Mat_Car_Glass", (0.07, 0.09, 0.12), roughness=0.12),
    }


# =============================================================================
# LOW-LEVEL BMESH GEOMETRY HELPERS
# =============================================================================

def finish_mesh_object(name, bm, coll, mat=None, location=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0)):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(rotation, 'XYZ')
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                obj.data.materials.append(m)
        else:
            obj.data.materials.append(mat)
    return obj


def bm_add_box(bm, x0, y0, z0, x1, y1, z1, mat_idx=0):
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    cz = 0.5 * (z0 + z1)
    sx = abs(x1 - x0)
    sy = abs(y1 - y0)
    sz = abs(z1 - z0)
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.transform(bm, matrix=mat, verts=verts)
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx
    return verts


def bm_add_cylinder(bm, center, radius, height, segments=24, axis='Z', mat_idx=0):
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=height,
    )
    verts = res["verts"]
    rot = Matrix.Identity(4)
    if axis == 'X':
        rot = Matrix.Rotation(math.radians(90.0), 4, 'Y')
    elif axis == 'Y':
        rot = Matrix.Rotation(math.radians(90.0), 4, 'X')
    mat = Matrix.Translation(center) @ rot
    bmesh.ops.transform(bm, matrix=mat, verts=verts)
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx
    return verts


def create_box(name, x0, y0, z0, x1, y1, z1, coll, mat):
    bm = bmesh.new()
    bm_add_box(bm, x0, y0, z0, x1, y1, z1)
    return finish_mesh_object(name, bm, coll, mat)


def create_cylinder(name, center, radius, height, coll, mat, segments=24, axis='Z'):
    bm = bmesh.new()
    bm_add_cylinder(bm, center, radius, height, segments=segments, axis=axis)
    return finish_mesh_object(name, bm, coll, mat)


def create_text_mesh(name, text, location, size, coll, mat, rotation=(0.0, 0.0, 0.0), extrude=0.35):
    """Create crisp 3D text converted to mesh for reliable Eevee & GLB output."""
    font_data = bpy.data.curves.new(name=f"{name}_curve", type='FONT')
    font_data.body = text
    font_data.size = size
    font_data.align_x = 'CENTER'
    font_data.align_y = 'CENTER'
    font_data.extrude = extrude
    font_obj = bpy.data.objects.new(f"{name}_tmp", font_data)
    coll.objects.link(font_obj)
    font_obj.location = Vector(location)
    font_obj.rotation_euler = Euler(rotation, 'XYZ')

    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = font_obj.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(eval_obj)
    mesh.name = name

    bpy.data.objects.remove(font_obj, do_unlink=True)
    bpy.data.curves.remove(font_data, do_unlink=True)

    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(rotation, 'XYZ')
    obj.data.materials.append(mat)
    return obj


def apply_wire_holes_boolean(target_obj, holes_xy, z_min, z_max, hole_dia=WIRE_HOLE_DIA):
    """Cut all relevant 6 mm vertical wire holes into a mesh with one clean Boolean."""
    if not holes_xy:
        return
    # Compute target XY bounding box
    xs = [v.co.x for v in target_obj.data.vertices]
    ys = [v.co.y for v in target_obj.data.vertices]
    x_lo, x_hi = min(xs) - hole_dia, max(xs) + hole_dia
    y_lo, y_hi = min(ys) - hole_dia, max(ys) + hole_dia

    active_holes = [(hx, hy) for (hx, hy) in holes_xy if x_lo <= hx <= x_hi and y_lo <= hy <= y_hi]
    if not active_holes:
        return

    bm = bmesh.new()
    radius = hole_dia * 0.5
    cz = 0.5 * (z_min + z_max)
    ch = abs(z_max - z_min)
    for hx, hy in active_holes:
        bm_add_cylinder(bm, (hx, hy, cz), radius, ch, segments=20, axis='Z')

    cutter_mesh = bpy.data.meshes.new("_WireHoleCutter")
    bm.to_mesh(cutter_mesh)
    bm.free()
    cutter_obj = bpy.data.objects.new("_WireHoleCutter", cutter_mesh)
    bpy.context.scene.collection.objects.link(cutter_obj)

    mod = target_obj.modifiers.new(name="WireHoles", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    mod.object = cutter_obj

    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = target_obj.evaluated_get(depsgraph)
    new_mesh = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=True, depsgraph=depsgraph)
    old_mesh = target_obj.data
    target_obj.modifiers.remove(mod)
    target_obj.data = new_mesh
    new_mesh.name = old_mesh.name
    bpy.data.meshes.remove(old_mesh)

    bpy.data.objects.remove(cutter_obj, do_unlink=True)
    bpy.data.meshes.remove(cutter_mesh, do_unlink=True)


# =============================================================================
# REUSABLE REAL-WORLD ELECTRONIC COMPONENT BUILDERS
# =============================================================================

def create_led_5mm(name, location, coll, mat_lens, mats, rotation=(0.0, 0.0, 0.0)):
    """
    Build a real 5 mm T-1 3/4 LED: 5.0 mm dia, 8.6 mm tall (flange + cylinder + dome),
    origin at bottom of LED flange, pointing along +Z locally.
    """
    bm = bmesh.new()
    # Bottom lip/flange (5.8 mm dia x 1.0 mm)
    bm_add_cylinder(bm, (0.0, 0.0, 0.5), 2.9, 1.0, segments=20, axis='Z', mat_idx=0)
    # Main cylindrical lens (5.0 mm dia x 5.1 mm)
    bm_add_cylinder(bm, (0.0, 0.0, 1.0 + 2.55), LED_DIA * 0.5, 5.1, segments=20, axis='Z', mat_idx=0)
    # Hemispherical dome (2.5 mm radius -> total height = 1.0 + 5.1 + 2.5 = 8.6 mm)
    sph = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=LED_DIA * 0.5)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0.0, 0.0, 6.1)), verts=sph["verts"])
    # Two short metal leads underneath (-Z)
    bm_add_cylinder(bm, (-1.27, 0.0, -2.0), 0.25, 4.0, segments=8, axis='Z', mat_idx=1)
    bm_add_cylinder(bm, (1.27, 0.0, -2.0), 0.25, 4.0, segments=8, axis='Z', mat_idx=1)
    for f in bm.faces:
        if any(v.co.z < -0.01 for v in f.verts):
            f.material_index = 1
        else:
            f.material_index = 0
    return finish_mesh_object(name, bm, coll, [mat_lens, mats["metal"]], location=location, rotation=rotation)


def create_sg90_servo(name, shaft_world_pos, coll, mats, rotation=(0.0, 0.0, 0.0), include_horn=True):
    """
    Build an accurate SG90 micro servo whose local origin is the OUTPUT SHAFT TIP
    (so rotating/aligning the barrier arm is exact).
    Local coordinates:
      - Shaft axis = +Z (shaft tip at Z=0, horn sits at Z=0..+2).
      - Body 23.0 mm along X (shaft at X=0 -> body X spans [-6.0, +17.0]).
      - Body 12.5 mm along Y (centered: Y spans [-6.25, +6.25]).
      - Body 22.5 mm along Z below boss (boss Z=-7..-3, body Z=-29.5..-7.0).
      - Mounting tabs 32.5 mm total along X (X spans [-10.75, +21.75]), 6.5 mm below body top.
    """
    bm = bmesh.new()
    z_top = -7.0
    z_bot = z_top - SG90_BODY_H          # -29.5
    x_min = -SG90_SHAFT_FROM_END         # -6.0
    x_max = x_min + SG90_BODY_L          # +17.0
    y_half = SG90_BODY_W * 0.5           # 6.25

    # Main blue housing (mat 0)
    bm_add_box(bm, x_min, -y_half, z_bot, x_max, y_half, z_top, mat_idx=0)
    # Mounting tabs (32.5 mm total length, mat 0)
    tab_over = 0.5 * (SG90_TAB_L - SG90_BODY_L)  # 4.75 mm each side
    z_tab0 = z_bot + SG90_TAB_OFFSET             # -13.5
    z_tab1 = z_tab0 + SG90_TAB_T                 # -11.0
    bm_add_box(bm, x_min - tab_over, -y_half, z_tab0, x_max + tab_over, y_half, z_tab1, mat_idx=0)
    # Gear turret boss around shaft (12 mm dia x 4 mm)
    bm_add_cylinder(bm, (0.0, 0.0, z_top + 2.0), 6.0, 4.0, segments=20, axis='Z', mat_idx=0)
    # Secondary gear bump
    bm_add_cylinder(bm, (5.5, 0.0, z_top + 1.5), 3.0, 3.0, segments=14, axis='Z', mat_idx=0)
    # White spline output shaft (4.8 mm dia x 3.0 mm) (mat 1)
    bm_add_cylinder(bm, (0.0, 0.0, -1.5), 2.4, 3.0, segments=16, axis='Z', mat_idx=1)
    # White servo horn arm (mat 1)
    if include_horn:
        bm_add_cylinder(bm, (0.0, 0.0, 0.75), 3.6, 1.5, segments=16, axis='Z', mat_idx=1)
        bm_add_box(bm, -3.0, -2.2, 0.0, 14.0, 2.2, 1.5, mat_idx=1)

    return finish_mesh_object(
        name, bm, coll, [mats["servo_blue"], mats["white"]],
        location=shaft_world_pos, rotation=rotation
    )


def create_tcrt5000_sensor(
    name_prefix, x, y, z_surface, coll_top, coll_elec, mats,
    pcb_angle_deg=0.0, hole_offset=(0.0, -10.0)
):
    """
    Create a TCRT5000 IR optical sensor:
      - 10 x 6 mm dual-diode sensor head flush with z_surface (looking up).
      - 32 x 14 mm module PCB mounted under the base (Z_BASE_BOTTOM downwards).
      - Registers a 6 mm wire hole next to the sensor head.
    """
    # 1. Flush sensor head (10 x 6 x 7 mm) looking up at z_surface
    bm_h = bmesh.new()
    # Black plastic dual housing (top flush at z_surface)
    bm_add_box(
        bm_h,
        -TCRT_HEAD_L * 0.5, -TCRT_HEAD_W * 0.5, -TCRT_HEAD_H,
        TCRT_HEAD_L * 0.5, TCRT_HEAD_W * 0.5, 0.0,
        mat_idx=0,
    )
    # Blue IR emitter dome & black phototransistor dome recessed flush at top
    bm_add_cylinder(bm_h, (-2.3, 0.0, -0.3), 1.4, 0.8, segments=14, axis='Z', mat_idx=1)
    bm_add_cylinder(bm_h, (2.3, 0.0, -0.3), 1.4, 0.8, segments=14, axis='Z', mat_idx=2)
    head_obj = finish_mesh_object(
        f"{name_prefix}_IR_Sensor", bm_h, coll_top,
        [mats["black_plastic"], mats["servo_blue"], mats["car_glass"]],
        location=(x, y, z_surface),
        rotation=(0.0, 0.0, math.radians(pcb_angle_deg)),
    )

    # 2. Module PCB (32 x 14 x 1.6 mm) mounted directly underneath the base
    bm_p = bmesh.new()
    # PCB board flush against Z_BASE_BOTTOM going downward
    bm_add_box(
        bm_p,
        -TCRT_PCB_L * 0.5, -TCRT_PCB_W * 0.5, -TCRT_PCB_T,
        TCRT_PCB_L * 0.5, TCRT_PCB_W * 0.5, 0.0,
        mat_idx=0,
    )
    # Blue trimmer potentiometer (7 x 7 x 5 mm)
    bm_add_box(bm_p, -4.0, -3.5, -TCRT_PCB_T - 5.0, 3.0, 3.5, -TCRT_PCB_T, mat_idx=1)
    # LM393 comparator IC (5 x 4 x 1.5 mm)
    bm_add_box(bm_p, 5.0, -2.0, -TCRT_PCB_T - 1.6, 10.0, 2.0, -TCRT_PCB_T, mat_idx=2)
    # 3-pin header (VCC, GND, DO)
    bm_add_box(bm_p, -15.5, -3.8, -TCRT_PCB_T - 6.0, -13.0, 3.8, -TCRT_PCB_T, mat_idx=3)

    pcb_obj = finish_mesh_object(
        f"{name_prefix}_IR_PCB", bm_p, coll_elec,
        [mats["pcb"], mats["servo_blue"], mats["black_plastic"], mats["metal"]],
        location=(x, y, Z_BASE_BOTTOM),
        rotation=(0.0, 0.0, math.radians(pcb_angle_deg)),
    )

    register_wire_hole(x + hole_offset[0], y + hole_offset[1], f"{name_prefix}_IR")
    log_component("IR Sensor (TCRT5000 module)", 1)
    return head_obj, pcb_obj


def create_barrier_arm_mesh(name, pivot_world_pos, coll, mats, open_ghost=False, arm_dir_y=1.0):
    """
    Build an exact 114 x 10 x 2 mm wooden ice-cream stick barrier arm with red/white stripes
    and rounded 5 mm radius ends.
    Origin is at pivot_world_pos. Closed = horizontal along Y; Open = rotated 90 deg vertical.
    """
    bm = bmesh.new()
    # Exact overall span = 114 mm: y_lo..y_hi, with rounded tips (r = 5 mm) inset inside total length
    n_stripes = 9
    y_start = -BARRIER_ARM_TAIL * arm_dir_y
    y_end = (BARRIER_ARM_L - BARRIER_ARM_TAIL) * arm_dir_y
    y_lo, y_hi = min(y_start, y_end), max(y_start, y_end)
    hx = BARRIER_ARM_T * 0.5
    hz = BARRIER_ARM_H * 0.5
    tip_r = hz  # 5.0 mm rounded end radius

    rect_lo = y_lo + tip_r
    rect_hi = y_hi - tip_r
    seg_len = (rect_hi - rect_lo) / n_stripes

    for i in range(n_stripes):
        sy0 = rect_lo + i * seg_len
        sy1 = sy0 + seg_len
        mat_idx = 0 if open_ghost else (0 if i % 2 == 0 else 1)
        bm_add_box(bm, -hx, sy0, -hz, hx, sy1, hz, mat_idx=mat_idx)

    # Rounded ice-cream stick ends centered at rect_lo and rect_hi -> total length = exactly 114.0 mm
    bm_add_cylinder(bm, (0.0, rect_lo, 0.0), tip_r, BARRIER_ARM_T, segments=16, axis='X', mat_idx=0)
    bm_add_cylinder(
        bm, (0.0, rect_hi, 0.0), tip_r, BARRIER_ARM_T, segments=16, axis='X',
        mat_idx=0 if open_ghost else (0 if (n_stripes - 1) % 2 == 0 else 1),
    )

    rot_x = math.radians(90.0 * arm_dir_y) if open_ghost else 0.0
    mat_list = [mats["ghost_open"]] if open_ghost else [mats["red"], mats["white"]]
    return finish_mesh_object(
        name, bm, coll, mat_list, location=pivot_world_pos, rotation=(rot_x, 0.0, 0.0)
    )


def build_barrier_assembly(
    prefix, arm_x, road_y0, coll_mod, coll_elec, mats,
    entry_lane_y, exit_lane_y, interlock_dx, exit_dx,
    post_on_south=True, log_label=""
):
    """
    Reusable barrier gate assembly (identical for Main Gate and Parking P1):
      - 30 x 20 x 30 mm post on road edge
      - SG90 servo recessed into +X face of post, shaft pointing +X
      - 114 x 10 x 2 mm red/white striped wooden stick (CLOSED) + ghost copy (OPEN 90 deg)
      - Interlock TCRT5000 IR sensor just past arm on entry lane
      - Exit TCRT5000 IR sensor 60 mm inside before arm on exit lane
    """
    # Post sits flush on the base (Z = 45..75 mm -> top 25 mm above road)
    post_x1 = arm_x - 10.5                 # Shaft protrudes ~10.5 mm past post +X face
    post_x0 = post_x1 - SERVO_POST_SIZE[0] # 30 mm along X
    if post_on_south:
        post_y1 = road_y0                  # Flush against south road kerb
        post_y0 = post_y1 - SERVO_POST_SIZE[1]
        shaft_y = road_y0 - 7.0            # 7 mm south of road edge
        arm_dir_y = 1.0
        hole_y = post_y0 - 6.0
    else:
        post_y0 = road_y0 + ROAD_W
        post_y1 = post_y0 + SERVO_POST_SIZE[1]
        shaft_y = post_y0 + 7.0
        arm_dir_y = -1.0
        hole_y = post_y1 + 6.0

    post_z0 = Z_BASE_TOP
    post_z1 = Z_BASE_TOP + SERVO_POST_SIZE[2]  # 75.0 mm
    shaft_z = Z_ROAD_TOP + 18.0                # 68.0 mm (18 mm above road; blocks 25 mm car)

    create_box(
        f"{prefix}_Servo_Post",
        post_x0, post_y0, post_z0, post_x1, post_y1, post_z1,
        coll_mod, mats["wood"],
    )
    log_cut("Wood Block", f"{log_label} Barrier Servo Post", *SERVO_POST_SIZE, qty=1)

    # SG90 servo: local +Z shaft -> world +X; local +X (23 mm body) -> world -Z (vertical)
    servo_rot = (0.0, math.radians(90.0), 0.0)
    create_sg90_servo(
        f"{prefix}_Servo_SG90",
        (arm_x - 1.5, shaft_y, shaft_z),
        coll_mod, mats, rotation=servo_rot, include_horn=True,
    )
    register_wire_hole(0.5 * (post_x0 + post_x1), hole_y, f"{prefix}_Servo")
    log_component("Servo (SG90)", 1)

    # Closed barrier arm + translucent Open (90 deg) ghost copy
    arm_pivot = (arm_x, shaft_y, shaft_z)
    create_barrier_arm_mesh(f"{prefix}_Arm", arm_pivot, coll_mod, mats, open_ghost=False, arm_dir_y=arm_dir_y)
    create_barrier_arm_mesh(f"{prefix}_Arm_Open_Ghost", arm_pivot, coll_mod, mats, open_ghost=True, arm_dir_y=arm_dir_y)
    log_cut("Wood (Ice-Cream Stick)", f"{log_label} Barrier Arm", BARRIER_ARM_L, BARRIER_ARM_H, BARRIER_ARM_T, qty=1)

    # Interlock IR sensor: just past the arm on the entry lane (never sees lowered arm)
    interlock_x = arm_x + interlock_dx
    interlock_hole_dy = -10.0 if entry_lane_y < exit_lane_y else 10.0
    create_tcrt5000_sensor(
        f"{prefix}_Interlock",
        interlock_x, entry_lane_y, Z_ROAD_TOP,
        coll_mod, coll_elec, mats,
        pcb_angle_deg=0.0, hole_offset=(0.0, interlock_hole_dy),
    )

    # Exit IR sensor: 60 mm before arm on the INSIDE, on the exit lane
    exit_x = arm_x + exit_dx
    exit_hole_dy = 10.0 if exit_lane_y > entry_lane_y else -10.0
    create_tcrt5000_sensor(
        f"{prefix}_Exit",
        exit_x, exit_lane_y, Z_ROAD_TOP,
        coll_mod, coll_elec, mats,
        pcb_angle_deg=0.0, hole_offset=(0.0, exit_hole_dy),
    )


# =============================================================================
# MODULE BUILDERS
# =============================================================================

def build_base_and_roads(colls, mats):
    coll = colls["Base_Roads"]

    # 1. Base foam board (700 x 500 x 5 mm) — holes cut after all modules register holes
    base_obj = create_box(
        "Base_FoamBoard",
        0.0, 0.0, Z_BASE_BOTTOM, BASE_W, BASE_D, Z_BASE_TOP,
        coll, [mats["foam"], mats["grass"]],
    )
    log_cut("5 mm Foam Board", "Main Base Board", BASE_W, BASE_D, BASE_T, qty=1, notes="Drill 6 mm wire holes")

    # 2. Four 40 mm raised wooden legs
    leg_coords = [
        ("FL", LEG_INSET, LEG_INSET),
        ("FR", BASE_W - LEG_INSET, LEG_INSET),
        ("BL", LEG_INSET, BASE_D - LEG_INSET),
        ("BR", BASE_W - LEG_INSET, BASE_D - LEG_INSET),
    ]
    hl = LEG_W * 0.5
    for tag, lx, ly in leg_coords:
        create_box(
            f"Base_Leg_{tag}",
            lx - hl, ly - hl, 0.0, lx + hl, ly + hl, LEG_H,
            coll, mats["wood"],
        )
    log_cut("Wood Block", "Base Support Legs", LEG_W, LEG_W, LEG_H, qty=4)

    # 3. Asphalt road strips (5 mm thick on top of base, flush non-overlapping joints)
    road_objs = []
    roads_spec = [
        ("Road_Main", ROAD_MAIN_X0, ROAD_MAIN_Y0, ROAD_MAIN_X1, ROAD_MAIN_Y1, "Main two-way road"),
        ("Road_Side_Vertical", SIDE_ROAD_X0, SIDE_ROAD_Y0, SIDE_ROAD_X1, SIDE_ROAD_Y1, "T-junction side road"),
        ("Road_P1_Entrance", P1_AISLE_X1, P1_ENT_Y0, SIDE_ROAD_X0, P1_ENT_Y1, "Parking P1 entrance neck"),
        ("Road_P1_Lot", P1_LOT_X0, P1_LOT_Y0, P1_AISLE_X1, P1_LOT_Y1, "Parking P1 spots + aisle"),
        (
            "Road_SmartHome_Driveway",
            HOME_DRIVEWAY_X0, ROAD_MAIN_Y1,
            HOME_DRIVEWAY_X0 + HOME_DRIVEWAY_W, HOME_Y0,
            "Smart Home driveway",
        ),
    ]
    for rname, x0, y0, x1, y1, desc in roads_spec:
        robj = create_box(rname, x0, y0, Z_BASE_TOP, x1, y1, Z_ROAD_TOP, coll, mats["asphalt"])
        road_objs.append(robj)
        log_cut("5 mm Foam Board (Dark Grey)", desc, x1 - x0, y1 - y0, ROAD_T, qty=1)

    # 4. Light grey pavements (20 mm wide, 8 mm above base = 3 mm kerb step above road)
    # Main south pavement pauses cleanly around Main Gate 30x20x30 mm servo post (X=54.5..84.5)
    gate_post_x1 = GATE_ARM_X - 10.5
    gate_post_x0 = gate_post_x1 - SERVO_POST_SIZE[0]
    p1_post_x1 = P1_BARRIER_X - 10.5
    p1_post_x0 = p1_post_x1 - SERVO_POST_SIZE[0]

    pavements_spec = [
        ("Pavement_Main_South_West", ROAD_MAIN_X0, ROAD_MAIN_Y0 - PAVEMENT_W, gate_post_x0, ROAD_MAIN_Y0),
        ("Pavement_Main_South_East", gate_post_x1, ROAD_MAIN_Y0 - PAVEMENT_W, ROAD_MAIN_X1, ROAD_MAIN_Y0),
        ("Pavement_Main_North_West", ROAD_MAIN_X0, ROAD_MAIN_Y1, SIDE_ROAD_X0 - PAVEMENT_W, ROAD_MAIN_Y1 + PAVEMENT_W),
        ("Pavement_Main_North_Mid", SIDE_ROAD_X1 + PAVEMENT_W, ROAD_MAIN_Y1, HOME_DRIVEWAY_X0, ROAD_MAIN_Y1 + PAVEMENT_W),
        ("Pavement_Main_North_East", HOME_DRIVEWAY_X0 + HOME_DRIVEWAY_W, ROAD_MAIN_Y1, ROAD_MAIN_X1, ROAD_MAIN_Y1 + PAVEMENT_W),
        ("Pavement_Side_West", SIDE_ROAD_X0 - PAVEMENT_W, ROAD_MAIN_Y1, SIDE_ROAD_X0, P1_ENT_Y0),
        ("Pavement_Side_East", SIDE_ROAD_X1, ROAD_MAIN_Y1, SIDE_ROAD_X1 + PAVEMENT_W, SIDE_ROAD_Y1 + PAVEMENT_W),
    ]
    for pname, x0, y0, x1, y1 in pavements_spec:
        create_box(pname, x0, y0, Z_BASE_TOP, x1, y1, Z_PAVEMENT_TOP, coll, mats["pavement"])
        log_cut("5 mm + 3 mm Foam (Light Grey)", pname.replace("_", " "), x1 - x0, y1 - y0, PAVEMENT_T, qty=1)

    # 5. Crisp 3 mm high kerbs bordering all road/lot edges without pavements
    bm_k = bmesh.new()
    kz0, kz1 = Z_BASE_TOP, Z_PAVEMENT_TOP
    # Main road east cul-de-sac end kerb
    bm_add_box(bm_k, ROAD_MAIN_X1, ROAD_MAIN_Y0 - PAVEMENT_W, kz0, ROAD_MAIN_X1 + KERB_W, ROAD_MAIN_Y1 + PAVEMENT_W, kz1)
    # P1 entrance north & south kerbs (south kerb pauses cleanly around P1 servo post)
    bm_add_box(bm_k, P1_AISLE_X1, P1_ENT_Y1, kz0, SIDE_ROAD_X1, P1_ENT_Y1 + KERB_W, kz1)
    bm_add_box(bm_k, P1_AISLE_X1, P1_ENT_Y0 - KERB_W, kz0, p1_post_x0, P1_ENT_Y0, kz1)
    bm_add_box(bm_k, p1_post_x1, P1_ENT_Y0 - KERB_W, kz0, SIDE_ROAD_X0 - PAVEMENT_W, P1_ENT_Y0, kz1)
    # P1 lot perimeter kerbs (west head kerb, north kerb, south kerb, east stub kerbs)
    bm_add_box(bm_k, P1_LOT_X0 - KERB_W, P1_LOT_Y0 - KERB_W, kz0, P1_LOT_X0, P1_LOT_Y1 + KERB_W, kz1)
    bm_add_box(bm_k, P1_LOT_X0, P1_LOT_Y1, kz0, P1_AISLE_X1 + KERB_W, P1_LOT_Y1 + KERB_W, kz1)
    bm_add_box(bm_k, P1_LOT_X0, P1_LOT_Y0 - KERB_W, kz0, P1_AISLE_X1 + KERB_W, P1_LOT_Y0, kz1)
    bm_add_box(bm_k, P1_AISLE_X1, P1_ENT_Y1, kz0, P1_AISLE_X1 + KERB_W, P1_LOT_Y1, kz1)
    bm_add_box(bm_k, P1_AISLE_X1, P1_LOT_Y0, kz0, P1_AISLE_X1 + KERB_W, P1_ENT_Y0, kz1)
    # Driveway side kerbs
    bm_add_box(bm_k, HOME_DRIVEWAY_X0 - KERB_W, ROAD_MAIN_Y1 + PAVEMENT_W, kz0, HOME_DRIVEWAY_X0, HOME_Y0, kz1)
    bm_add_box(
        bm_k,
        HOME_DRIVEWAY_X0 + HOME_DRIVEWAY_W, ROAD_MAIN_Y1 + PAVEMENT_W, kz0,
        HOME_DRIVEWAY_X0 + HOME_DRIVEWAY_W + KERB_W, HOME_Y0, kz1,
    )
    finish_mesh_object("Road_Kerbs", bm_k, coll, mats["kerb"])
    log_cut("3 mm Foam/Card Strip", "Perimeter Road Kerbs (total linear run)", 1250.0, KERB_W, KERB_H, qty=1)

    # 6. White dashed centre lines on main road & side road
    bm_d = bmesh.new()
    dz0, dz1 = Z_ROAD_TOP, Z_ROAD_TOP + 0.4
    dash_l, gap_l, dash_w = 22.0, 18.0, 2.5

    # Main road dashes (west of zebra & east of T-junction)
    for seg_x0, seg_x1 in ((8.0, TL_MAIN_STOP_WEST_X - 8.0), (TL_MAIN_STOP_EAST_X + 8.0, ROAD_MAIN_X1 - 12.0)):
        x = seg_x0
        while x + dash_l <= seg_x1:
            bm_add_box(bm_d, x, ROAD_MAIN_YC - dash_w * 0.5, dz0, x + dash_l, ROAD_MAIN_YC + dash_w * 0.5, dz1)
            x += dash_l + gap_l

    # Vertical side road dashes
    y = TL_SIDE_STOP_Y + 6.0
    while y + dash_l <= P1_ENT_YC - 8.0:
        bm_add_box(bm_d, TJUNC_XC - dash_w * 0.5, y, dz0, TJUNC_XC + dash_w * 0.5, y + dash_l, dz1)
        y += dash_l + gap_l

    # Horizontal P1 entrance dashes
    x = P1_AISLE_X1 + 8.0
    while x + dash_l <= TJUNC_XC - 8.0:
        bm_add_box(bm_d, x, P1_ENT_YC - dash_w * 0.5, dz0, x + dash_l, P1_ENT_YC + dash_w * 0.5, dz1)
        x += dash_l + gap_l

    finish_mesh_object("Road_CenterLines_Dashed", bm_d, coll, mats["white"])

    return base_obj, road_objs


def build_main_gate(colls, mats):
    coll = colls["Main_Gate"]
    coll_elec = colls["Electronics"]

    # 1. Barrier + SG90 + Interlock IR + Exit IR
    build_barrier_assembly(
        prefix="Gate",
        arm_x=GATE_ARM_X,
        road_y0=ROAD_MAIN_Y0,
        coll_mod=coll,
        coll_elec=coll_elec,
        mats=mats,
        entry_lane_y=MAIN_ENTRY_LANE_Y,
        exit_lane_y=MAIN_EXIT_LANE_Y,
        interlock_dx=GATE_INTERLOCK_OFFSET_X,
        exit_dx=GATE_EXIT_OFFSET_X,
        post_on_south=True,
        log_label="Main Gate",
    )

    # 2. Guard Booth (40 x 40 x 45 mm with window cut-outs facing road & gate)
    gb_w, gb_d, gb_h = GUARD_BOOTH_SIZE
    x0, y0 = GUARD_BOOTH_X0, GUARD_BOOTH_Y0
    x1, y1 = x0 + gb_w, y0 + gb_d
    z0, z1 = Z_BASE_TOP, Z_BASE_TOP + gb_h - 3.0  # 42 mm walls + 3 mm roof = 45 mm total
    wt = 3.0
    win_z0, win_z1 = z0 + 18.0, z0 + 34.0

    bm_gb = bmesh.new()
    # Solid west wall & south wall
    bm_add_box(bm_gb, x0, y0, z0, x0 + wt, y1, z1, mat_idx=0)
    bm_add_box(bm_gb, x0 + wt, y0, z0, x1, y0 + wt, z1, mat_idx=0)
    # North wall (facing road) with 22 x 16 mm window cut-out
    wx0, wx1 = x0 + 9.0, x1 - 9.0
    bm_add_box(bm_gb, x0 + wt, y1 - wt, z0, x1 - wt, y1, win_z0, mat_idx=0)
    bm_add_box(bm_gb, x0 + wt, y1 - wt, win_z1, x1 - wt, y1, z1, mat_idx=0)
    bm_add_box(bm_gb, x0 + wt, y1 - wt, win_z0, wx0, y1, win_z1, mat_idx=0)
    bm_add_box(bm_gb, wx1, y1 - wt, win_z0, x1 - wt, y1, win_z1, mat_idx=0)
    # East wall (facing barrier) with 20 x 16 mm window cut-out
    wy0, wy1 = y0 + 10.0, y1 - 10.0
    bm_add_box(bm_gb, x1 - wt, y0 + wt, z0, x1, y1, win_z0, mat_idx=0)
    bm_add_box(bm_gb, x1 - wt, y0 + wt, win_z1, x1, y1, z1, mat_idx=0)
    bm_add_box(bm_gb, x1 - wt, y0 + wt, win_z0, x1, wy0, win_z1, mat_idx=0)
    bm_add_box(bm_gb, x1 - wt, wy1, win_z0, x1, y1, win_z1, mat_idx=0)
    # Overhanging roof (44 x 44 x 3 mm)
    bm_add_box(bm_gb, x0 - 2.0, y0 - 2.0, z1, x1 + 2.0, y1 + 2.0, z1 + 3.0, mat_idx=1)
    # Window sill ledges
    bm_add_box(bm_gb, wx0, y1, win_z0 - 1.5, wx1, y1 + 2.0, win_z0, mat_idx=2)
    bm_add_box(bm_gb, x1, wy0, win_z0 - 1.5, x1 + 2.0, wy1, win_z0, mat_idx=2)

    finish_mesh_object(
        "Gate_Guard_Booth", bm_gb, coll,
        [mats["foam"], mats["sign_blue"], mats["wood_dark"]],
    )
    log_cut("3 mm Foam Board", "Guard Booth Walls (4 sides, 2 w/ window cutouts)", 40.0, 42.0, 3.0, qty=4)
    log_cut("3 mm Foam Board", "Guard Booth Roof", 44.0, 44.0, 3.0, qty=1)

    # 3. Reserved 120 x 80 mm QR "Scan Point" free area near the gate
    qx0, qy0 = QR_AREA_X0, QR_AREA_Y0
    qx1, qy1 = qx0 + QR_AREA_SIZE[0], qy0 + QR_AREA_SIZE[1]
    create_box("Gate_QR_Scan_Area", qx0, qy0, Z_BASE_TOP, qx1, qy1, Z_BASE_TOP + 0.6, coll, mats["qr_pad"])

    # Border frame around the 120 x 80 mm scan zone
    bm_qb = bmesh.new()
    bw = 2.0
    qz0, qz1 = Z_BASE_TOP + 0.6, Z_BASE_TOP + 1.1
    bm_add_box(bm_qb, qx0, qy0, qz0, qx1, qy0 + bw, qz1)
    bm_add_box(bm_qb, qx0, qy1 - bw, qz0, qx1, qy1, qz1)
    bm_add_box(bm_qb, qx0, qy0 + bw, qz0, qx0 + bw, qy1 - bw, qz1)
    bm_add_box(bm_qb, qx1 - bw, qy0 + bw, qz0, qx1, qy1 - bw, qz1)
    finish_mesh_object("Gate_QR_Scan_Border", bm_qb, coll, mats["sign_blue"])

    create_text_mesh(
        "Gate_QR_Scan_Label",
        "QR SCAN POINT\n120 x 80 mm",
        (0.5 * (qx0 + qx1), 0.5 * (qy0 + qy1), Z_BASE_TOP + 0.7),
        size=10.5, coll=coll, mat=mats["sign_blue"],
    )


def build_parking_p1(colls, mats):
    coll = colls["Parking_P1"]
    coll_elec = colls["Electronics"]

    # 1. Entrance barrier identical to Main Gate across P1 horizontal entrance
    # Right-hand traffic heading -X into P1: Entry lane = UPPER (Y=390..445), Exit lane = LOWER (Y=335..390)
    p1_entry_y = P1_ENT_YC + LANE_W * 0.5   # 417.5 mm
    p1_exit_y = P1_ENT_Y0 + LANE_W * 0.5    # 362.5 mm

    build_barrier_assembly(
        prefix="P1",
        arm_x=P1_BARRIER_X,
        road_y0=P1_ENT_Y0,
        coll_mod=coll,
        coll_elec=coll_elec,
        mats=mats,
        entry_lane_y=p1_entry_y,
        exit_lane_y=p1_exit_y,
        interlock_dx=-GATE_INTERLOCK_OFFSET_X,  # Past arm heading -X into P1 (X=255)
        exit_dx=-GATE_EXIT_OFFSET_X,            # 60 mm inside before arm on exit lane (X=215)
        post_on_south=True,
        log_label="Parking P1",
    )

    # 2. White 1.5 mm parking spot lines (4 spots in ONE row, each 45 x 85 mm)
    bm_l = bmesh.new()
    lz0, lz1 = Z_ROAD_TOP, Z_ROAD_TOP + 0.4
    hlw = P1_LINE_W * 0.5
    # Head border line along X = P1_LOT_X0
    bm_add_box(bm_l, P1_LOT_X0, P1_LOT_Y0, lz0, P1_LOT_X0 + P1_LINE_W, P1_LOT_Y1, lz1)
    # 5 horizontal stall dividers forming 4 spots of 45 mm width
    for i in range(P1_SPOT_COUNT + 1):
        ly = P1_LOT_Y0 + i * P1_SPOT_W
        bm_add_box(bm_l, P1_LOT_X0, ly - hlw, lz0, P1_LOT_X0 + P1_SPOT_L, ly + hlw, lz1)
    finish_mesh_object("P1_Spot_Lines", bm_l, coll, mats["white"])

    # 3. Four spots: labels P1-01..P1-04, centre TCRT5000 IR sensors, head RGB LEDs on 15 mm posts
    spot_cx = P1_LOT_X0 + P1_SPOT_L * 0.5   # 77.5 mm
    for idx in range(P1_SPOT_COUNT):
        spot_id = f"P1-0{idx + 1}"
        spot_cy = P1_LOT_Y0 + (idx + 0.5) * P1_SPOT_W

        # Spot label painted horizontally near aisle edge of spot (reads upright in plan & 3/4 views)
        create_text_mesh(
            f"{spot_id}_Label",
            spot_id,
            (P1_LOT_X0 + P1_SPOT_L - 17.0, spot_cy, Z_ROAD_TOP + 0.25),
            size=7.5, coll=coll, mat=mats["white"],
            rotation=(0.0, 0.0, 0.0),
            extrude=0.25,
        )

        # Flush TCRT5000 sensor head in exact centre of spot + PCB underneath base
        create_tcrt5000_sensor(
            spot_id,
            spot_cx, spot_cy, Z_ROAD_TOP,
            coll, coll_elec, mats,
            pcb_angle_deg=0.0,
            hole_offset=(-11.0, 0.0),
        )

        # 15 mm LED post at head of spot + 5 mm diffused RGB LED (red for P1-02, green for free)
        post_z0 = Z_BASE_TOP
        post_z1 = Z_BASE_TOP + P1_LED_POST_H
        create_cylinder(
            f"{spot_id}_LED_Post",
            (P1_LED_X, spot_cy, 0.5 * (post_z0 + post_z1)),
            radius=2.5, height=P1_LED_POST_H, coll=coll, mat=mats["wood"], segments=16,
        )
        is_occupied = (idx == P1_OCCUPIED_SPOT_INDEX)
        led_mat = mats["led_red"] if is_occupied else mats["led_green"]
        create_led_5mm(f"{spot_id}_RGB_LED", (P1_LED_X, spot_cy, post_z1), coll, led_mat, mats)
        register_wire_hole(P1_LED_X - 9.0, spot_cy, f"{spot_id}_LED")
        log_component("LED 5 mm RGB (Parking Spot)", 1)
    log_cut("Wood Dowel (5 mm dia)", "Parking P1 LED Posts", 5.0, 5.0, P1_LED_POST_H, qty=P1_SPOT_COUNT)

    # 4. Small "P1" sign at the parking entrance
    sign_x, sign_y = P1_BARRIER_X - 5.0, P1_ENT_Y1 + 16.0
    sign_post_h = 34.0
    create_cylinder(
        "P1_Sign_Post",
        (sign_x, sign_y, Z_BASE_TOP + sign_post_h * 0.5),
        radius=1.8, height=sign_post_h, coll=coll, mat=mats["metal"], segments=14,
    )
    create_box(
        "P1_Sign_Board",
        sign_x - 2.0, sign_y - 12.0, Z_BASE_TOP + sign_post_h - 6.0,
        sign_x + 2.0, sign_y + 12.0, Z_BASE_TOP + sign_post_h + 16.0,
        coll, mats["sign_blue"],
    )
    create_text_mesh(
        "P1_Sign_Text",
        "P1",
        (sign_x + 2.4, sign_y, Z_BASE_TOP + sign_post_h + 5.0),
        size=13.0, coll=coll, mat=mats["white"],
        rotation=(math.radians(90.0), 0.0, math.radians(90.0)),
        extrude=0.6,
    )
    log_cut("3 mm Foam/Card", "Parking P1 Entrance Sign Plaque", 24.0, 22.0, 4.0, qty=1)


def build_traffic_lights(colls, mats):
    coll = colls["Traffic_Lights"]
    coll_elec = colls["Electronics"]

    def make_traffic_pole(prefix, px, py, face_yaw_deg, active_color, hole_dx, hole_dy):
        z0 = Z_PAVEMENT_TOP
        z1 = z0 + TL_POLE_H
        # Pole + base collar
        bm_p = bmesh.new()
        bm_add_cylinder(bm_p, (0.0, 0.0, 1.5), 4.5, 3.0, segments=16, axis='Z', mat_idx=0)
        bm_add_cylinder(bm_p, (0.0, 0.0, TL_POLE_H * 0.5), TL_POLE_DIA * 0.5, TL_POLE_H, segments=16, axis='Z', mat_idx=0)
        finish_mesh_object(f"{prefix}_Pole", bm_p, coll, mats["black_plastic"], location=(px, py, z0))

        # Head housing (12 x 10 x 36 mm) mounted near top of pole facing local +Y
        hw, hd, hh = TL_HEAD_SIZE
        head_cz = z1 - hh * 0.5 - 2.0
        yaw = math.radians(face_yaw_deg)

        bm_hd = bmesh.new()
        # Housing centered on X, protruding forward along +Y from the pole
        bm_add_box(bm_hd, -hw * 0.5, -hd * 0.5, -hh * 0.5, hw * 0.5, hd * 0.5, hh * 0.5)
        # Small visor hoods above each of the 3 LEDs
        for lz in (10.5, 0.0, -10.5):
            bm_add_box(bm_hd, -4.0, hd * 0.5, lz + 2.8, 4.0, hd * 0.5 + 3.5, lz + 3.8)
        finish_mesh_object(
            f"{prefix}_Head", bm_hd, coll, mats["black_plastic"],
            location=(px, py, head_cz), rotation=(0.0, 0.0, yaw),
        )

        # Three 5 mm LEDs (Red top, Yellow middle, Green bottom) pointing outward along local +Y
        led_specs = [
            ("Red", 10.5, mats["led_red"] if active_color == "red" else mats["led_red_off"]),
            ("Yellow", 0.0, mats["led_yellow"] if active_color == "yellow" else mats["led_yellow_off"]),
            ("Green", -10.5, mats["led_green"] if active_color == "green" else mats["led_green_off"]),
        ]
        rot_mat = Matrix.Rotation(yaw, 4, 'Z')
        for cname, lz, lmat in led_specs:
            # Place LED base slightly inside head front face so dome protrudes crisply
            local_off = Vector((0.0, hd * 0.5 - 4.5, lz))
            world_pos = Vector((px, py, head_cz)) + (rot_mat @ local_off)
            # Local LED points +Z; rotate -90 deg about X -> points +Y, then yaw about Z
            led_rot = (math.radians(-90.0), 0.0, yaw)
            create_led_5mm(f"{prefix}_LED_{cname}", world_pos, coll, lmat, mats, rotation=led_rot)
            log_component(f"LED 5 mm ({cname})", 1)

        register_wire_hole(px + hole_dx, py + hole_dy, f"{prefix}_TrafficLight")

    # Pole 1: Main road eastbound approach (south pavement at stop line, facing -X -> yaw = +90 deg)
    make_traffic_pole(
        "Traffic_Main",
        px=TL_MAIN_STOP_WEST_X + 2.0,
        py=ROAD_MAIN_Y0 - PAVEMENT_W * 0.5,
        face_yaw_deg=90.0,
        active_color="green",
        hole_dx=0.0, hole_dy=-15.0,
    )

    # Pole 2: Side road outbound approach (NW corner of T-junction, facing +Y -> yaw = 0 deg)
    make_traffic_pole(
        "Traffic_Side",
        px=SIDE_ROAD_X0 - PAVEMENT_W * 0.5,
        py=TL_SIDE_STOP_Y + 2.0,
        face_yaw_deg=0.0,
        active_color="red",
        hole_dx=-15.0, hole_dy=0.0,
    )
    log_cut("Wood/Plastic Rod (4 mm dia)", "Traffic Light Poles", 4.0, 4.0, TL_POLE_H, qty=2)
    log_cut("3 mm Foam/Plastic Box", "Traffic Light Heads", *TL_HEAD_SIZE, qty=2)

    # Side-road "car waiting" TCRT5000 IR sensor (40 mm before stop line on outbound lane)
    create_tcrt5000_sensor(
        "Traffic_Side_Waiting",
        SIDE_OUT_LANE_X,
        TL_SIDE_STOP_Y + TL_SIDE_IR_OFFSET,
        Z_ROAD_TOP,
        coll, coll_elec, mats,
        pcb_angle_deg=0.0,
        hole_offset=(0.0, 10.0),
    )

    # White stop lines (main road eastbound, main road westbound, side road outbound)
    bm_s = bmesh.new()
    sz0, sz1 = Z_ROAD_TOP, Z_ROAD_TOP + 0.45
    stop_t = 5.0
    # Main eastbound stop line
    bm_add_box(bm_s, TL_MAIN_STOP_WEST_X - stop_t, ROAD_MAIN_Y0 + 2.0, sz0, TL_MAIN_STOP_WEST_X, ROAD_MAIN_YC - 1.5, sz1)
    # Main westbound stop line
    bm_add_box(bm_s, TL_MAIN_STOP_EAST_X, ROAD_MAIN_YC + 1.5, sz0, TL_MAIN_STOP_EAST_X + stop_t, ROAD_MAIN_Y1 - 2.0, sz1)
    # Side road outbound stop line
    bm_add_box(bm_s, SIDE_ROAD_X0 + 2.0, TL_SIDE_STOP_Y, sz0, TJUNC_XC - 1.5, TL_SIDE_STOP_Y + stop_t, sz1)
    finish_mesh_object("Traffic_StopLines", bm_s, coll, mats["white"])

    # Zebra crossing on the main road (west side of T-junction)
    bm_z = bmesh.new()
    stripe_w = 7.5
    stripe_gap = 7.0
    y = ROAD_MAIN_Y0 + 6.0
    while y + stripe_w <= ROAD_MAIN_Y1 - 4.0:
        bm_add_box(bm_z, ZEBRA_X0, y, sz0, ZEBRA_X1, y + stripe_w, sz1)
        y += stripe_w + stripe_gap
    finish_mesh_object("Traffic_Zebra_Crossing", bm_z, coll, mats["white"])


def build_street_lights(colls, mats):
    coll = colls["Street_Lights"]
    r_pole = SL_POLE_DIA * 0.5
    z0 = Z_PAVEMENT_TOP

    for i in range(SL_COUNT):
        px = SL_FIRST_X + i * SL_SPACING
        py = SL_Y
        idx_str = f"{i + 1:02d}"

        # Build 100 mm tall 3 mm dia pole + smooth curved gooseneck arm arching +Y over road
        bm = bmesh.new()
        # Base flange
        bm_add_cylinder(bm, (0.0, 0.0, 1.5), 3.5, 3.0, segments=16, axis='Z', mat_idx=0)

        # Spine points from z=0 to vertical z=88, curving cleanly over +Y to (0, SL_ARM_REACH, SL_POLE_H - 4)
        bend_z = SL_POLE_H - 12.0   # 88.0 mm
        arc_r = SL_ARM_REACH * 0.5  # 11.0 mm radius arch -> total reach = 22.0 mm, peak Z = 99.0 mm
        spine = [(0.0, 0.0, 0.0), (0.0, 0.0, bend_z)]
        n_arc = 10
        for s in range(1, n_arc + 1):
            ang = math.pi * (s / n_arc)  # 0 to 180 deg
            ay = arc_r * (1.0 - math.cos(ang))
            az = bend_z + arc_r * math.sin(ang)
            spine.append((0.0, ay, az))
        # Short vertical drop into lamp head
        tip_y = SL_ARM_REACH
        tip_z = bend_z - 3.0
        spine.append((0.0, tip_y, tip_z))

        # Sweep circular cross-section along spine
        n_ring = 12
        rings = []
        for k, pt in enumerate(spine):
            p = Vector(pt)
            if k == 0:
                tangent = (Vector(spine[1]) - p).normalized()
            elif k == len(spine) - 1:
                tangent = (p - Vector(spine[k - 1])).normalized()
            else:
                tangent = (Vector(spine[k + 1]) - Vector(spine[k - 1])).normalized()
            side_x = Vector((1.0, 0.0, 0.0))
            norm_b = tangent.cross(side_x).normalized()
            ring_verts = []
            for j in range(n_ring):
                th = 2.0 * math.pi * j / n_ring
                vpos = p + (side_x * math.cos(th) + norm_b * math.sin(th)) * r_pole
                ring_verts.append(bm.verts.new(vpos))
            rings.append(ring_verts)

        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            for j in range(n_ring):
                jn = (j + 1) % n_ring
                f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
                f.material_index = 0
        bm.faces.new(rings[0][::-1]).material_index = 0
        bm.faces.new(rings[-1]).material_index = 0

        # Small lamp shroud hood at tip pointing down
        bm_add_cylinder(bm, (0.0, tip_y, tip_z - 1.5), 4.5, 3.0, segments=16, axis='Z', mat_idx=1)

        finish_mesh_object(
            f"StreetLight_{idx_str}_Post", bm, coll,
            [mats["metal"], mats["black_plastic"]],
            location=(px, py, z0),
        )

        # Downward-pointing 5 mm white LED at tip of curved arm
        create_led_5mm(
            f"StreetLight_{idx_str}_LED",
            (px, py + tip_y, z0 + tip_z - 2.0),
            coll, mats["led_white"], mats,
            rotation=(math.radians(180.0), 0.0, 0.0),
        )
        register_wire_hole(px, py - 13.0, f"StreetLight_{idx_str}")
        log_component("LED 5 mm (White)", 1)

    log_cut("Metal/Brass Tube or Wire (3 mm dia)", "Street Light Posts (100 mm + curved arm)", 3.0, 3.0, 130.0, qty=SL_COUNT)

    # LDR (5 mm disc on a short post) on top of the FIRST street light post
    ldr_x = SL_FIRST_X
    ldr_y = SL_Y
    ldr_base_z = z0 + SL_POLE_H - 1.0  # Right atop the peak of Post 1
    bm_ldr = bmesh.new()
    # Short vertical mount post (2 mm dia x 8 mm)
    bm_add_cylinder(bm_ldr, (0.0, 0.0, LDR_POST_H * 0.5), 1.0, LDR_POST_H, segments=12, axis='Z', mat_idx=0)
    # 5 mm ceramic/CdS LDR disc facing sky (+Z)
    bm_add_cylinder(bm_ldr, (0.0, 0.0, LDR_POST_H + 1.0), LDR_DIA * 0.5, 2.0, segments=18, axis='Z', mat_idx=1)
    finish_mesh_object(
        "StreetLight_LDR_Sensor", bm_ldr, coll,
        [mats["black_plastic"], mats["ldr"]],
        location=(ldr_x, ldr_y, ldr_base_z),
    )
    register_wire_hole(ldr_x - 9.0, ldr_y - 13.0, "StreetLight_LDR")
    log_component("LDR Photoresistor (5 mm)", 1)

    # PIR Sensor (HC-SR501: 32 x 24 mm PCB + 23 mm dia dome) on a 30 mm post facing pavement (+Y)
    pir_z0 = Z_BASE_TOP
    pir_z1 = Z_BASE_TOP + PIR_POST_H
    create_cylinder(
        "StreetLight_PIR_Post",
        (PIR_X, PIR_Y, 0.5 * (pir_z0 + pir_z1)),
        radius=3.5, height=PIR_POST_H, coll=coll, mat=mats["wood"], segments=16,
    )
    log_cut("Wood Dowel (7 mm dia)", "PIR Sensor Support Post", 7.0, 7.0, PIR_POST_H, qty=1)

    pw, ph, pt = PIR_BOARD_SIZE
    bm_pir = bmesh.new()
    # Green 32 x 24 x 1.6 mm board standing vertically, facing +Y
    bm_add_box(bm_pir, -pw * 0.5, -pt * 0.5, -ph * 0.5, pw * 0.5, pt * 0.5, ph * 0.5, mat_idx=0)
    # Two tiny orange potentiometers on back side (-Y)
    bm_add_box(bm_pir, -9.0, -pt * 0.5 - 4.0, -9.0, -3.0, -pt * 0.5, -3.0, mat_idx=2)
    bm_add_box(bm_pir, 3.0, -pt * 0.5 - 4.0, -9.0, 9.0, -pt * 0.5, -3.0, mat_idx=2)
    # White Fresnel lens dome (23 mm dia) protruding toward +Y (pavement)
    dome_r = PIR_DOME_DIA * 0.5
    bm_add_cylinder(bm_pir, (0.0, pt * 0.5 + 1.5, 0.0), dome_r, 3.0, segments=24, axis='Y', mat_idx=1)
    sph = bmesh.ops.create_uvsphere(bm_pir, u_segments=24, v_segments=12, radius=dome_r)
    bmesh.ops.transform(bm_pir, matrix=Matrix.Translation((0.0, pt * 0.5 + 2.0, 0.0)), verts=sph["verts"])
    # Clip back hemisphere behind the PCB front face cleanly
    for v in sph["verts"]:
        if v.co.y < pt * 0.5:
            v.co.y = pt * 0.5
    for f in bm_pir.faces:
        if all(v in sph["verts"] for v in f.verts):
            f.material_index = 1

    finish_mesh_object(
        "StreetLight_PIR_HC_SR501", bm_pir, coll,
        [mats["pcb"], mats["pir_dome"], mats["ldr"]],
        location=(PIR_X, PIR_Y + 3.0, pir_z1 + ph * 0.35),
    )
    register_wire_hole(PIR_X, PIR_Y - 10.0, "StreetLight_PIR")
    log_component("PIR Sensor (HC-SR501)", 1)


def build_smart_home(colls, mats):
    coll = colls["Smart_Home"]

    x0, y0 = HOME_X0, HOME_Y0
    x1, y1 = x0 + HOME_W, y0 + HOME_D   # X: 520..660, Y: 345..455
    wt = HOME_WALL_T                    # 5.0 mm
    z_base = Z_BASE_TOP                 # 45.0 mm
    z_flr = z_base + HOME_FLOOR_T       # 50.0 mm
    z_top = z_base + HOME_H             # 125.0 mm

    ix0, ix1 = x0 + wt, x1 - wt         # Interior X: 525..655 (130 mm)
    iy0, iy1 = y0 + wt, y1 - wt         # Interior Y: 350..450 (100 mm)

    # 1. Floor slab (140 x 110 x 5 mm)
    create_box("SmartHome_Floor", x0, y0, z_base, x1, y1, z_flr, coll, mats["wood"])
    log_cut("5 mm Foam Board", "Smart Home Floor Slab", HOME_W, HOME_D, HOME_FLOOR_T, qty=1)

    # 2. Exterior walls + 2 interior room partition walls (forming 3 rooms!)
    # Front wall openings (Y = y0..y0+wt):
    #   - Window (into Room 2 Study): X = 540..572 (32 mm wide), Z = 72..98 (26 mm tall)
    #   - Front Door (into Room 1 Living): X = 600..626 (26 mm wide), Z = 50..95 (45 mm tall)
    win_x0 = x0 + 20.0                  # 540.0
    win_x1 = win_x0 + HOME_WIN_W        # 572.0
    win_z0 = z_flr + 22.0               # 72.0
    win_z1 = win_z0 + HOME_WIN_H        # 98.0

    door_x0 = x0 + 80.0                 # 600.0
    door_x1 = door_x0 + HOME_DOOR_W     # 626.0
    door_z0 = z_flr                     # 50.0
    door_z1 = door_z0 + HOME_DOOR_H     # 95.0

    bm_w = bmesh.new()
    # Back wall (north, solid)
    bm_add_box(bm_w, x0, iy1, z_flr, x1, y1, z_top)
    # West wall (solid, holds 80 x 80 x 25 mm 12V AC fan)
    bm_add_box(bm_w, x0, iy0, z_flr, ix0, iy1, z_top)
    # East wall (solid)
    bm_add_box(bm_w, ix1, iy0, z_flr, x1, iy1, z_top)
    # Front wall built around window & door cutouts (clean quad panels)
    bm_add_box(bm_w, x0, y0, z_flr, win_x0, iy0, z_top)          # Left of window
    bm_add_box(bm_w, win_x0, y0, z_flr, win_x1, iy0, win_z0)     # Below window
    bm_add_box(bm_w, win_x0, y0, win_z1, win_x1, iy0, z_top)     # Above window
    bm_add_box(bm_w, win_x1, y0, z_flr, door_x0, iy0, z_top)     # Pier between window & door
    bm_add_box(bm_w, door_x0, y0, door_z1, door_x1, iy0, z_top)  # Lintel above door
    bm_add_box(bm_w, door_x1, y0, z_flr, x1, iy0, z_top)         # Right of door

    # Interior Partition 1 (vertical at X = 587.5..592.5, separates Living Room from Study & Bedroom)
    part_x0, part_x1 = x0 + 67.5, x0 + 72.5  # 587.5..592.5
    part_y0, part_y1 = y0 + 52.5, y0 + 57.5  # 397.5..402.5
    # Two interior doorway cutouts along Partition 1 (into Room 2 and Room 3)
    bm_add_box(bm_w, part_x0, iy0, z_flr, part_x1, iy0 + 12.0, z_top)
    bm_add_box(bm_w, part_x0, iy0 + 12.0, z_flr + 42.0, part_x1, iy0 + 34.0, z_top)  # Lintel Room 2
    bm_add_box(bm_w, part_x0, iy0 + 34.0, z_flr, part_x1, iy0 + 66.0, z_top)         # Center pillar
    bm_add_box(bm_w, part_x0, iy0 + 66.0, z_flr + 42.0, part_x1, iy0 + 88.0, z_top)  # Lintel Room 3
    bm_add_box(bm_w, part_x0, iy0 + 88.0, z_flr, part_x1, iy1, z_top)

    # Interior Partition 2 (horizontal at Y = 397.5..402.5, separates Room 2 Study & Room 3 Bedroom)
    bm_add_box(bm_w, ix0, part_y0, z_flr, part_x0, part_y1, z_top)

    finish_mesh_object("SmartHome_Walls", bm_w, coll, mats["foam"])

    wall_h_net = HOME_H - HOME_FLOOR_T  # 75.0 mm
    log_cut("5 mm Foam Board", "Smart Home Front Wall (w/ door & window cutouts)", HOME_W, wall_h_net, wt, qty=1)
    log_cut("5 mm Foam Board", "Smart Home Back Wall", HOME_W, wall_h_net, wt, qty=1)
    log_cut("5 mm Foam Board", "Smart Home Side Walls (West & East)", HOME_D - 2 * wt, wall_h_net, wt, qty=2)
    log_cut("5 mm Foam Board", "Smart Home Interior Partition 1 (Main Spine)", HOME_D - 2 * wt, wall_h_net, wt, qty=1)
    log_cut("5 mm Foam Board", "Smart Home Interior Partition 2 (Room Divider)", part_x0 - ix0, wall_h_net, wt, qty=1)

    # 3. Removable Roof (seated copy + exploded copy raised +40 mm so interior 3 rooms show clearly)
    def create_roof_obj(rname, z_bottom):
        bm_r = bmesh.new()
        oh = HOME_ROOF_OVERHANG
        # Outer overhanging roof slab
        bm_add_box(
            bm_r,
            x0 - oh, y0 - oh, z_bottom,
            x1 + oh, y1 + oh, z_bottom + HOME_ROOF_T,
            mat_idx=0,
        )
        # Inner alignment lip (4 mm drop, seats snugly inside walls so roof doesn't slide)
        bm_add_box(
            bm_r,
            ix0 + 1.5, iy0 + 1.5, z_bottom - 4.0,
            ix1 - 1.5, iy1 - 1.5, z_bottom,
            mat_idx=1,
        )
        return finish_mesh_object(rname, bm_r, coll, [mats["foam_roof"], mats["foam"]])

    roof_seated = create_roof_obj("SmartHome_Roof", z_top)
    # Hide seated roof by default so presentation/top-down/GLB views reveal all 3 interior rooms
    roof_seated.hide_viewport = True
    roof_seated.hide_render = True

    create_roof_obj("SmartHome_Roof_Exploded", z_top + HOME_ROOF_EXPLODE_Z)
    log_cut(
        "5 mm Foam Board", "Smart Home Removable Roof Slab",
        HOME_W + 2 * HOME_ROOF_OVERHANG, HOME_D + 2 * HOME_ROOF_OVERHANG, HOME_ROOF_T, qty=1,
    )
    log_cut(
        "3 mm Foam Board", "Smart Home Roof Alignment Lip",
        (ix1 - ix0) - 3.0, (iy1 - iy0) - 3.0, 4.0, qty=1,
    )

    # 4. Three Rooms — each with one 5 mm White LED ceiling light mounted on a slim ceiling cross-bar
    rooms = [
        ("Room1_Living", 0.5 * (part_x1 + ix1), 0.5 * (iy0 + iy1), part_x1, ix1, (ix1 - 7.0, iy1 - 6.0)),
        ("Room2_Study", 0.5 * (ix0 + part_x0), 0.5 * (iy0 + part_y0), ix0, part_x0, (ix0 + 7.0, iy0 + 5.0)),
        ("Room3_Bedroom", 0.5 * (ix0 + part_x0), 0.5 * (part_y1 + iy1), ix0, part_x0, (ix0 + 7.0, iy1 - 6.0)),
    ]
    bar_z0, bar_z1 = z_top - 4.0, z_top - 1.0
    for rtag, rcx, rcy, bx0, bx1, (hx, hy) in rooms:
        create_box(
            f"SmartHome_{rtag}_LightBar",
            bx0, rcy - 3.0, bar_z0, bx1, rcy + 3.0, bar_z1,
            coll, mats["wood"],
        )
        create_led_5mm(
            f"SmartHome_{rtag}_LED",
            (rcx, rcy, bar_z0),
            coll, mats["led_white"], mats,
            rotation=(math.radians(180.0), 0.0, 0.0),
        )
        register_wire_hole(hx, hy, f"SmartHome_{rtag}_LED")
        log_component("LED 5 mm (White)", 1)
    log_cut("Wood Strip (6 x 3 mm)", "Smart Home Ceiling LED Bars", 62.0, 6.0, 3.0, qty=3)

    # 5. Front Door + SG90 Door Lock Servo (mounted inside, right next to the door)
    bm_dr = bmesh.new()
    bm_add_box(bm_dr, door_x0 + 1.0, y0 + 1.0, door_z0, door_x1 - 1.0, y0 + 4.0, door_z1 - 1.0, mat_idx=0)
    # Small metallic doorknob
    bm_add_cylinder(bm_dr, (door_x1 - 4.5, y0 - 0.5, door_z0 + 21.0), 1.4, 2.5, segments=12, axis='Y', mat_idx=1)
    finish_mesh_object("SmartHome_Door", bm_dr, coll, [mats["wood_dark"], mats["metal"]])
    log_cut("3 mm Wood/Foam", "Smart Home Front Door Panel", HOME_DOOR_W - 2.0, HOME_DOOR_H - 1.0, 3.0, qty=1)

    # Front walkway step from driveway/main road to front door
    create_box("SmartHome_Walkway", door_x0 - 2.0, ROAD_MAIN_Y1 + PAVEMENT_W, Z_BASE_TOP, door_x1 + 2.0, y0, Z_ROAD_TOP, coll, mats["pavement"])

    # SG90 Door Lock Servo inside living room next to door (strictly inside interior walls!)
    # Oriented upright (+Z shaft), rotated 90 deg around Z so 32.5 mm tabs run along Y (350.5..383.0)
    # and 12.5 mm width fits cleanly between door edge (626) and east inner wall (655)
    lock_shaft_pos = (door_x1 + 14.0, iy0 + 11.5, door_z0 + 30.0)  # (640, 361.5, 80)
    lock_rot = (0.0, 0.0, math.radians(90.0))
    create_sg90_servo(
        "SmartHome_DoorLock_SG90",
        lock_shaft_pos, coll, mats, rotation=lock_rot, include_horn=True,
    )
    # Horizontal sliding/swinging deadbolt bar driven by servo horn across the back of the door
    create_box(
        "SmartHome_DoorLock_Bolt",
        door_x1 - 8.0, iy0 + 1.5, door_z0 + 29.0,
        door_x1 + 16.0, iy0 + 4.5, door_z0 + 33.0,
        coll, mats["metal"],
    )
    register_wire_hole(ix1 - 7.0, iy0 + 5.0, "SmartHome_DoorLock_SG90")
    log_component("Servo (SG90)", 1)

    # 6. Front Window + Reed Switch Module (25 x 10 mm) & Magnet on frame
    bm_wf = bmesh.new()
    ft = 2.0
    bm_add_box(bm_wf, win_x0, y0 + 0.5, win_z0, win_x1, iy0 - 0.5, win_z0 + ft, mat_idx=0)
    bm_add_box(bm_wf, win_x0, y0 + 0.5, win_z1 - ft, win_x1, iy0 - 0.5, win_z1, mat_idx=0)
    bm_add_box(bm_wf, win_x0, y0 + 0.5, win_z0 + ft, win_x0 + ft, iy0 - 0.5, win_z1 - ft, mat_idx=0)
    bm_add_box(bm_wf, win_x1 - ft, y0 + 0.5, win_z0 + ft, win_x1, iy0 - 0.5, win_z1 - ft, mat_idx=0)
    bm_add_box(bm_wf, win_x0 + ft, y0 + 2.0, win_z0 + ft, win_x1 - ft, y0 + 3.0, win_z1 - ft, mat_idx=1)
    finish_mesh_object("SmartHome_Window_Frame", bm_wf, coll, [mats["wood_dark"], mats["glass"]])

    # Reed switch module (25 x 10 x 3 mm) mounted on top frame exterior/interior edge
    rw, rh, rt = REED_MOD_SIZE
    win_cx = 0.5 * (win_x0 + win_x1)
    bm_rs = bmesh.new()
    bm_add_box(bm_rs, -rw * 0.5, -rt * 0.5, -rh * 0.5, rw * 0.5, rt * 0.5, rh * 0.5, mat_idx=0)
    # Tiny glass reed capsule on PCB
    bm_add_cylinder(bm_rs, (0.0, -rt * 0.5 - 1.2, 0.0), 1.1, 14.0, segments=12, axis='X', mat_idx=1)
    finish_mesh_object(
        "SmartHome_Window_ReedSwitch", bm_rs, coll,
        [mats["pcb"], mats["metal"]],
        location=(win_cx, y0 - rt * 0.5, win_z1 + rh * 0.5 + 1.0),
    )
    # Matching magnet on the top rail of the movable window sash
    create_box(
        "SmartHome_Window_Magnet",
        win_cx - 5.0, y0 - 2.5, win_z1 - 4.0,
        win_cx + 5.0, y0 + 0.5, win_z1,
        coll, mats["metal"],
    )
    register_wire_hole(win_cx - 6.0, iy0 + 5.0, "SmartHome_ReedSwitch")
    log_component("Reed Switch Module + Magnet", 1)

    # 7. 80 x 80 x 25 mm 12 V Cooling Fan (AC Unit) on the WEST side wall (X = 495..520)
    fan_h, fan_w, fan_t = AC_FAN_SIZE
    fan_cy = 0.5 * (y0 + y1)          # 400.0 mm
    fan_cz = z_base + fan_h * 0.5     # 85.0 mm (Z = 45..125 mm, flush with wall height)
    fan_cx = x0 - fan_t * 0.5         # 507.5 mm (X = 495..520 mm)

    bm_fan = bmesh.new()
    # Outer square housing built from 4 frame walls + corner gussets around 72 mm circular bore
    outer_r = fan_w * 0.5             # 40.0 mm
    bore_r = 36.0
    hx = fan_t * 0.5                  # 12.5 mm
    # Four frame slabs forming square frame with open center
    bm_add_box(bm_fan, -hx, -outer_r, bore_r, hx, outer_r, outer_r, mat_idx=0)
    bm_add_box(bm_fan, -hx, -outer_r, -outer_r, hx, outer_r, -bore_r, mat_idx=0)
    bm_add_box(bm_fan, -hx, -outer_r, -bore_r, hx, -bore_r, bore_r, mat_idx=0)
    bm_add_box(bm_fan, -hx, bore_r, -bore_r, hx, outer_r, bore_r, mat_idx=0)
    # Central motor hub (26 mm dia x 18 mm)
    bm_add_cylinder(bm_fan, (0.0, 0.0, 0.0), 13.0, 18.0, segments=20, axis='X', mat_idx=0)
    # 7 angled fan blades around X axis
    n_blades = 7
    for b in range(n_blades):
        ang = 2.0 * math.pi * b / n_blades
        b_verts = bm_add_box(bm_fan, -5.0, 12.0, -4.5, 5.0, 34.5, 4.5, mat_idx=1)
        rot_pitch = Matrix.Rotation(math.radians(32.0), 4, 'Y')
        rot_hub = Matrix.Rotation(ang, 4, 'X')
        bmesh.ops.transform(bm_fan, matrix=rot_hub @ rot_pitch, verts=b_verts)
    # Metallic protective finger guard ring on exterior (-X) face
    bm_add_cylinder(bm_fan, (-hx - 0.8, 0.0, 0.0), 34.0, 1.0, segments=24, axis='X', mat_idx=2)
    bm_add_cylinder(bm_fan, (-hx - 0.8, 0.0, 0.0), 20.0, 1.0, segments=20, axis='X', mat_idx=2)
    finish_mesh_object(
        "SmartHome_AC_Fan_80mm", bm_fan, coll,
        [mats["black_plastic"], mats["asphalt"], mats["metal"]],
        location=(fan_cx, fan_cy, fan_cz),
    )
    register_wire_hole(x0 - fan_t - 5.0, fan_cy + 34.0, "SmartHome_AC_Fan")
    log_component("12 V Cooling Fan (80 x 80 x 25 mm)", 1)

    # 8. "UNIT 101" Plaque on front facade above door
    plaque_cx = 0.5 * (door_x0 + door_x1)
    create_box(
        "SmartHome_Unit101_Plaque",
        plaque_cx - 16.0, y0 - 1.5, door_z1 + 5.0,
        plaque_cx + 16.0, y0, door_z1 + 17.0,
        coll, mats["sign_blue"],
    )
    create_text_mesh(
        "SmartHome_Unit101_Sign",
        "UNIT 101",
        (plaque_cx, y0 - 1.9, door_z1 + 11.0),
        size=6.2, coll=coll, mat=mats["white"],
        rotation=(math.radians(90.0), 0.0, 0.0),
        extrude=0.4,
    )


def build_hidden_electronics(colls, mats):
    """
    Build all under-base electronics mounted to the underside of the 5 mm foam board
    (Z = 40 mm downwards into the 40 mm leg clearance cavity):
      - 3 x ESP32 DevKit V1 30-pin (55 x 28 x 12 mm)
      - 3 x Full-size Breadboards (165 x 55 x 10 mm)
      - 1 x 5 V Power Adapter DC Jack + 1 x 1000 uF Capacitor near the servos
    """
    coll = colls["Electronics"]

    def create_esp32(name, cx, cy):
        el, ew, eh = ESP32_SIZE  # 55 x 28 x 12 mm
        pcb_t = 1.6
        bm = bmesh.new()
        # Dark PCB sitting near underside of base (offset 2 mm for spacers)
        z_pcb_top = -1.0
        z_pcb_bot = z_pcb_top - pcb_t
        bm_add_box(bm, -el * 0.5, -ew * 0.5, z_pcb_bot, el * 0.5, ew * 0.5, z_pcb_top, mat_idx=0)
        # Silver ESP-WROOM-32 RF metal shield (18 x 16 x 3.2 mm)
        bm_add_box(bm, 6.0, -8.0, z_pcb_bot - 3.2, 24.0, 8.0, z_pcb_bot, mat_idx=1)
        # Micro-USB port at opposite end
        bm_add_box(bm, -el * 0.5 - 1.0, -4.0, z_pcb_bot - 3.0, -el * 0.5 + 5.5, 4.0, z_pcb_bot, mat_idx=1)
        # Two rows of 15-pin black headers extending to total height 12 mm
        hdr_h = eh - pcb_t
        bm_add_box(bm, -19.0, -ew * 0.5 + 1.0, z_pcb_bot - hdr_h, 19.0, -ew * 0.5 + 3.5, z_pcb_bot, mat_idx=2)
        bm_add_box(bm, -19.0, ew * 0.5 - 3.5, z_pcb_bot - hdr_h, 19.0, ew * 0.5 - 1.0, z_pcb_bot, mat_idx=2)

        finish_mesh_object(
            name, bm, coll,
            [mats["pcb_dark"], mats["metal"], mats["black_plastic"]],
            location=(cx, cy, Z_BASE_BOTTOM),
        )
        log_component("ESP32 DevKit V1 (30-pin)", 1)

    def create_breadboard(name, cx, cy):
        bl, bw, bh = BREADBOARD_SIZE  # 165 x 55 x 10 mm
        bm = bmesh.new()
        # White body mounted flush against underside of base (Z = 40..30 mm)
        bm_add_box(bm, -bl * 0.5, -bw * 0.5, -bh, bl * 0.5, bw * 0.5, 0.0, mat_idx=0)
        # Center IC valley groove marker
        bm_add_box(bm, -bl * 0.5 + 2.0, -1.5, -bh - 0.3, bl * 0.5 - 2.0, 1.5, -bh, mat_idx=3)
        # Red (+5V) and Blue (GND) power rail stripes along both long edges
        for sy_red, sy_blue in ((bw * 0.5 - 2.5, bw * 0.5 - 6.5), (-bw * 0.5 + 6.5, -bw * 0.5 + 2.5)):
            bm_add_box(bm, -bl * 0.5 + 4.0, sy_red - 0.7, -bh - 0.2, bl * 0.5 - 4.0, sy_red + 0.7, -bh, mat_idx=1)
            bm_add_box(bm, -bl * 0.5 + 4.0, sy_blue - 0.7, -bh - 0.2, bl * 0.5 - 4.0, sy_blue + 0.7, -bh, mat_idx=2)

        finish_mesh_object(
            name, bm, coll,
            [mats["white"], mats["red"], mats["servo_blue"], mats["pavement"]],
            location=(cx, cy, Z_BASE_BOTTOM),
        )
        log_component("Breadboard (165 x 55 mm)", 1)

    # (a) Access Node: under Main Gate / Parking P1 area
    create_breadboard("Breadboard_01_Access", 150.0, 265.0)
    create_esp32("ESP32_01_Access", 142.5, 316.0)

    # (b) Junction Node: under T-Junction + Street Lights
    create_breadboard("Breadboard_02_Junction", 370.0, 175.0)
    create_esp32("ESP32_02_Junction", 385.0, 232.0)

    # (c) Smart Home Node: under Smart Home ("unit 101")
    create_breadboard("Breadboard_03_SmartHome", 565.0, 395.0)
    create_esp32("ESP32_03_SmartHome", 590.0, 335.0)

    # 5 V Power Adapter DC Barrel Jack near the servos (Access Node power rail)
    jl, jw, jh = DC_JACK_SIZE
    bm_j = bmesh.new()
    bm_add_box(bm_j, -jl * 0.5, -jw * 0.5, -jh, jl * 0.5, jw * 0.5, 0.0, mat_idx=0)
    bm_add_cylinder(bm_j, (jl * 0.5 + 0.5, 0.0, -jh * 0.5), 3.6, 2.0, segments=16, axis='X', mat_idx=1)
    finish_mesh_object(
        "Power_5V_DC_Jack", bm_j, coll,
        [mats["black_plastic"], mats["metal"]],
        location=(205.0, 316.0, Z_BASE_BOTTOM),
    )
    log_component("5 V DC Power Adapter Jack", 1)

    # 1000 uF Electrolytic Capacitor (10 mm dia, 12.5 mm tall) right beside 5 V jack & servos
    bm_c = bmesh.new()
    bm_add_cylinder(bm_c, (0.0, 0.0, -CAP_H * 0.5), CAP_DIA * 0.5, CAP_H, segments=22, axis='Z', mat_idx=0)
    # Silver pressure-relief top disc on bottom-facing end
    bm_add_cylinder(bm_c, (0.0, 0.0, -CAP_H - 0.15), CAP_DIA * 0.44, 0.3, segments=20, axis='Z', mat_idx=1)
    # Polarity stripe on side
    bm_add_box(bm_c, CAP_DIA * 0.44, -1.2, -CAP_H + 0.5, CAP_DIA * 0.51, 1.2, -0.5, mat_idx=1)
    finish_mesh_object(
        "Power_Cap_1000uF", bm_c, coll,
        [mats["cap_blue"], mats["metal"]],
        location=(185.0, 316.0, Z_BASE_BOTTOM),
    )
    log_component("1000 uF Electrolytic Capacitor (10 x 12.5 mm)", 1)


def build_cars(colls, mats):
    """Build 1:64 Hot Wheels scale toy cars (75 x 30 x 25 mm) as clean rounded boxes."""
    coll = colls["Cars"]

    def create_toy_car(name, cx, cy, yaw_deg, body_mat):
        bm = bmesh.new()
        hl = CAR_L * 0.5       # 37.5 mm
        hw = CAR_W * 0.5       # 15.0 mm
        wheel_r = 5.5          # 11 mm dia wheels -> bottom at Z = 0
        wheel_w = 4.2

        # Lower chassis body (Z = 3.5..14.0 mm, beveled smoothly)
        body_verts = bm_add_box(bm, -hl, -hw, 3.5, hl, hw, 14.0, mat_idx=0)
        body_edges = [e for e in bm.edges if e.verts[0] in body_verts and e.verts[1] in body_verts]
        bmesh.ops.bevel(bm, geom=body_edges, offset=2.5, segments=2, affect='EDGES', clamp_overlap=True)

        # Cabin / greenhouse (Z = 13.5..25.0 mm, total car height = 25.0 mm)
        cab_verts = bm_add_box(bm, -19.0, -hw + 2.0, 13.5, 16.0, hw - 2.0, CAR_H, mat_idx=0)
        cab_edges = [e for e in bm.edges if e.verts[0] in cab_verts and e.verts[1] in cab_verts]
        bmesh.ops.bevel(bm, geom=cab_edges, offset=2.2, segments=2, affect='EDGES', clamp_overlap=True)

        # Dark tinted windshield & side windows band
        bm_add_box(bm, -17.5, -hw + 1.6, 15.0, 14.5, hw - 1.6, 22.8, mat_idx=1)

        # 4 Wheels sitting cleanly on Z = 0, tucked flush inside 30 mm car width
        for wx in (-22.0, 22.0):
            for wy in (-hw + 2.3, hw - 2.3):
                bm_add_cylinder(bm, (wx, wy, wheel_r), wheel_r, wheel_w, segments=18, axis='Y', mat_idx=2)
                bm_add_cylinder(bm, (wx, wy, wheel_r), 2.8, wheel_w + 0.3, segments=14, axis='Y', mat_idx=3)

        # Headlights (+X front) & taillights (-X rear), flush with 75 mm car length
        for hy in (-9.5, 9.5):
            bm_add_box(bm, hl - 1.0, hy - 2.5, 7.5, hl, hy + 2.5, 10.8, mat_idx=4)
            bm_add_box(bm, -hl, hy - 2.5, 7.5, -hl + 1.0, hy + 2.5, 10.8, mat_idx=5)

        return finish_mesh_object(
            name, bm, coll,
            [body_mat, mats["car_glass"], mats["black_plastic"], mats["metal"], mats["led_white"], mats["led_red"]],
            location=(cx, cy, Z_ROAD_TOP),
            rotation=(0.0, 0.0, math.radians(yaw_deg)),
        )

    # 1. Toy car parked in spot P1-02 (LED is RED)
    p1_02_cy = P1_LOT_Y0 + (P1_OCCUPIED_SPOT_INDEX + 0.5) * P1_SPOT_W
    create_toy_car("Car_P1-02_Parked", P1_LOT_X0 + P1_SPOT_L * 0.5, p1_02_cy, 180.0, mats["car_blue"])

    # 2. Toy car approaching the closed Main Gate on the entry lane
    create_toy_car("Car_MainGate_Entry", GATE_ARM_X - CAR_L * 0.5 - 9.5, MAIN_ENTRY_LANE_Y, 0.0, mats["car_red"])

    # 3. Toy car waiting at the red side-road traffic light (directly over the side-road IR sensor!)
    create_toy_car(
        "Car_SideRoad_Waiting",
        SIDE_OUT_LANE_X, TL_SIDE_STOP_Y + CAR_L * 0.5 + 5.5, -90.0, mats["car_yellow"]
    )


# =============================================================================
# WIRE HOLE CUTTING & MULTI-MATERIAL GRASS ASSIGNMENT
# =============================================================================

def cut_all_wire_holes(base_obj, road_objs, mats):
    holes_xy = [(x, y) for (x, y, _lbl) in WIRE_HOLES]

    # Cut all 6 mm holes cleanly through the 5 mm foam base board
    apply_wire_holes_boolean(base_obj, holes_xy, Z_BASE_BOTTOM - 2.0, Z_BASE_TOP + 2.0)

    # Ensure both Foam (slot 0) and Grass (slot 1) exist after Boolean, then paint top faces Grass
    base_obj.data.materials.clear()
    base_obj.data.materials.append(mats["foam"])
    base_obj.data.materials.append(mats["grass"])
    for poly in base_obj.data.polygons:
        poly.material_index = 1 if poly.normal.z > 0.9 else 0

    # Cut 6 mm holes through road slabs wherever a road-flush sensor wire hole passes through them
    for robj in road_objs:
        apply_wire_holes_boolean(robj, holes_xy, Z_BASE_TOP - 2.0, Z_ROAD_TOP + 2.0)


# =============================================================================
# 1:43 UPSCALE PASS (layout x1.5, real components keep their true size)
# =============================================================================
# Everything above is laid out at 1:64. The demo is built at 1:43 on a 1050 x 750 mm board,
# so after the build every scenery object (board, roads, buildings, poles, cars, signs) is
# scaled by LAYOUT_SCALE about the origin, while real parts (servos, IR sensors, LEDs, ESP32s,
# breadboards, PIR, LDR, reed switch, fan, capacitor, jack) only move to their new positions.

LAYOUT_SCALE = 1.5                       # 1:64 -> 1:43 (cars ~11 cm, two-way road 165 mm)
FAN_SIZE_MM = 40.0                       # 40 x 40 x 10 mm 5 V fan stands in for the AC

COMPONENT_KEYS = (
    "_SG90", "_IR_Sensor", "_IR_PCB", "ESP32_", "Breadboard_", "Power_",
    "_PIR_HC", "_LDR_Sensor", "_ReedSwitch", "_Window_Magnet", "_AC_Fan", "_LED",
)


def is_component(name):
    if "_Post" in name or "LightBar" in name:
        return False
    return any(k in name for k in COMPONENT_KEYS)


def apply_layout_scale(s):
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        obj.location = obj.location * s
        if not is_component(obj.name):
            obj.scale = obj.scale * s
    for item in CUT_LIST:
        for k in ("w", "d", "h"):
            item[k] = round(item[k] * s, 1)


def resize_fan(s):
    """Swap the 80 mm fan for a 40 mm one, flat against the house's west wall at mid height."""
    fan = bpy.data.objects.get("SmartHome_AC_Fan_80mm")
    if fan is None:
        return
    k = FAN_SIZE_MM / AC_FAN_SIZE[1]
    fan.scale = (0.4, k, k)                                   # 25 mm deep -> 10 mm
    fan.name = "SmartHome_AC_Fan_40mm"
    fan.location.x = s * HOME_X0 - 5.0
    fan.location.z = s * (Z_BASE_TOP + HOME_H * 0.62)
    COMPONENT_BOM.pop("12 V Cooling Fan (80 x 80 x 25 mm)", None)
    log_component("5 V Cooling Fan (40 x 40 x 10 mm)", 1)


def add_box_uvs(obj):
    """Box-project UVs in real millimetres so brick/tile textures keep their size on every face."""
    me = obj.data
    if len(me.polygons) == 0:
        return
    sx, sy, sz = obj.scale
    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            c = loop.vert.co
            x, y, z = c.x * sx, c.y * sy, c.z * sz
            if az >= ax and az >= ay:
                loop[uv].uv = (x, y)
            elif ax >= ay:
                loop[uv].uv = (y, z)
            else:
                loop[uv].uv = (x, z)
    bm.to_mesh(me)
    bm.free()


# ---- procedural materials -------------------------------------------------------------------

def _reset_nodes(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return nt, bsdf


def _ramp(nt, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    els = r.color_ramp.elements
    els[0].position, els[0].color = stops[0][0], (*stops[0][1], 1.0)
    els[1].position, els[1].color = stops[-1][0], (*stops[-1][1], 1.0)
    for pos, col in stops[1:-1]:
        e = els.new(pos)
        e.color = (*col, 1.0)
    return r


def _bump(nt, bsdf, height_socket, strength, distance=0.4):
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    nt.links.new(height_socket, b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])


def _coords(nt, kind):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    return tc.outputs[kind]


def mat_noise_surface(mat, scale, stops, roughness, bump, detail=8.0):
    """Asphalt, grass, concrete: object-space noise into a colour ramp plus a little bump."""
    nt, bsdf = _reset_nodes(mat)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    nt.links.new(_coords(nt, "Object"), noise.inputs["Vector"])
    ramp = _ramp(nt, stops)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    _bump(nt, bsdf, noise.outputs["Fac"], bump)


def mat_bricks(mat, c1, c2, mortar, width, height, mortar_size, offset=0.5, roughness=0.85, grain=True):
    """Brick walls, roof tiles and paving stones, sized in mm through the box UVs."""
    nt, bsdf = _reset_nodes(mat)
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = offset
    brick.inputs["Color1"].default_value = (*c1, 1.0)
    brick.inputs["Color2"].default_value = (*c2, 1.0)
    brick.inputs["Mortar"].default_value = (*mortar, 1.0)
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = mortar_size
    brick.inputs["Brick Width"].default_value = width
    brick.inputs["Row Height"].default_value = height
    brick.inputs["Bias"].default_value = 0.0
    nt.links.new(_coords(nt, "UV"), brick.inputs["Vector"])
    col = brick.outputs["Color"]
    if grain:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 0.6
        noise.inputs["Detail"].default_value = 6.0
        nt.links.new(_coords(nt, "Object"), noise.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.inputs["Factor"].default_value = 0.35
        nt.links.new(col, mix.inputs["A"])
        nt.links.new(noise.outputs["Color"], mix.inputs["B"])
        col = mix.outputs["Result"]
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(brick.outputs["Fac"], inv.inputs[1])
    _bump(nt, bsdf, inv.outputs["Value"], 0.6, 0.5)


def mat_wood(mat, light, dark):
    nt, bsdf = _reset_nodes(mat)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 0.35
    wave.inputs["Distortion"].default_value = 1.2
    wave.inputs["Detail"].default_value = 2.0
    nt.links.new(_coords(nt, "Object"), wave.inputs["Vector"])
    ramp = _ramp(nt, [(0.0, dark), (1.0, light)])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.6


def apply_realistic_materials(mats):
    mat_noise_surface(mats["asphalt"], 0.35,
                      [(0.0, (0.035, 0.036, 0.04)), (0.5, (0.075, 0.077, 0.083)), (1.0, (0.13, 0.13, 0.135))],
                      roughness=0.9, bump=0.25, detail=12.0)
    mat_noise_surface(mats["grass"], 0.09,
                      [(0.0, (0.05, 0.16, 0.03)), (0.45, (0.12, 0.30, 0.06)), (1.0, (0.24, 0.40, 0.10))],
                      roughness=0.95, bump=0.5, detail=14.0)
    mat_noise_surface(mats["kerb"], 0.5,
                      [(0.0, (0.42, 0.41, 0.39)), (1.0, (0.66, 0.65, 0.62))],
                      roughness=0.85, bump=0.2)
    mat_bricks(mats["pavement"], (0.55, 0.54, 0.52), (0.47, 0.46, 0.45), (0.28, 0.28, 0.27),
               width=12.0, height=12.0, mortar_size=0.6, offset=0.0, roughness=0.8)
    mat_bricks(mats["foam_roof"], (0.55, 0.20, 0.10), (0.45, 0.15, 0.08), (0.20, 0.08, 0.05),
               width=9.0, height=6.0, mortar_size=0.5, offset=0.5, roughness=0.7)
    mat_wood(mats["wood"], (0.66, 0.47, 0.28), (0.45, 0.29, 0.15))
    mat_wood(mats["wood_dark"], (0.36, 0.22, 0.11), (0.20, 0.11, 0.05))

    brick = bpy.data.materials.new("Mat_Brick_Wall")
    mat_bricks(brick, (0.62, 0.30, 0.18), (0.52, 0.23, 0.14), (0.78, 0.75, 0.70),
               width=8.0, height=3.2, mortar_size=0.45, offset=0.5, roughness=0.9)
    plaster = bpy.data.materials.new("Mat_Plaster")
    mat_noise_surface(plaster, 0.8, [(0.0, (0.80, 0.74, 0.62)), (1.0, (0.90, 0.85, 0.74))],
                      roughness=0.9, bump=0.15)
    mats["brick"] = brick
    mats["plaster"] = plaster

    def set_slot(name, slot, mat):
        obj = bpy.data.objects.get(name)
        if obj is not None and slot < len(obj.data.materials):
            obj.data.materials[slot] = mat

    set_slot("SmartHome_Walls", 0, brick)
    set_slot("Gate_Guard_Booth", 0, plaster)
    for r in ("SmartHome_Roof", "SmartHome_Roof_Exploded"):
        set_slot(r, 1, plaster)

    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            add_box_uvs(obj)


def show_roof(seated):
    """The model shows ONE roof: seated for outside views, none for the look-inside view."""
    for name, vis in (("SmartHome_Roof", seated), ("SmartHome_Roof_Exploded", False)):
        obj = bpy.data.objects.get(name)
        if obj is not None:
            obj.hide_render = not vis
            obj.hide_viewport = not vis


# =============================================================================
# LIGHTING, CAMERAS & EEVEE RENDERING
# =============================================================================

def point_object_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def setup_lighting_and_cameras(colls):
    coll = colls["Studio"]
    scene = bpy.context.scene

    s = LAYOUT_SCALE
    bw, bd = BASE_W * s, BASE_D * s

    # World: soft daylight sky for ambient light, plus a light warm-grey studio backdrop colour
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.62, 0.68, 0.76, 1.0)
        bg.inputs["Strength"].default_value = 0.9

    # Three-point soft studio lighting using SUN lights (scale_length=0.001 invariant!)
    def add_sun(name, loc, target, energy, color, angle_deg, cast_shadow=True):
        ldata = bpy.data.lights.new(name=name, type='SUN')
        ldata.energy = energy
        ldata.color = color
        ldata.angle = math.radians(angle_deg)
        ldata.use_shadow = cast_shadow
        lobj = bpy.data.objects.new(name, ldata)
        coll.objects.link(lobj)
        lobj.location = Vector(loc)
        point_object_at(lobj, target)
        return lobj

    board_center = (bw * 0.5, bd * 0.5, Z_ROAD_TOP * s)
    add_sun("Light_Key", (-300.0, -700.0, 1100.0), board_center, energy=3.2, color=(1.0, 0.95, 0.86), angle_deg=6.0, cast_shadow=True)
    add_sun("Light_Fill", (1500.0, -300.0, 600.0), board_center, energy=0.8, color=(0.85, 0.91, 1.0), angle_deg=40.0, cast_shadow=False)
    add_sun("Light_Rim", (600.0, 1500.0, 700.0), board_center, energy=1.0, color=(1.0, 0.98, 0.94), angle_deg=18.0, cast_shadow=False)

    def add_cam(name, loc, target, lens=35.0):
        data = bpy.data.cameras.new(name)
        data.lens = lens
        data.clip_start = 1.0
        data.clip_end = 8000.0
        cam = bpy.data.objects.new(name, data)
        coll.objects.link(cam)
        cam.location = Vector(loc)
        point_object_at(cam, target)
        return cam

    # Camera 1: 3/4 overhead presentation view, board filling the frame
    cam1 = add_cam("Cam_Presentation", (bw * 0.5 - 180.0, bd * 0.5 - 1030.0, 930.0),
                   (bw * 0.5 + 10.0, bd * 0.5 - 10.0, 60.0), lens=33.0)

    # Camera 2: top-down orthographic plan view
    cam2_data = bpy.data.cameras.new("Cam_TopDown")
    cam2_data.type = 'ORTHO'
    cam2_data.ortho_scale = max(bw * 1.06, (bd * 1.06) * (RENDER_RES_X / RENDER_RES_Y))
    cam2_data.clip_start = 1.0
    cam2_data.clip_end = 8000.0
    cam2 = bpy.data.objects.new("Cam_TopDown", cam2_data)
    coll.objects.link(cam2)
    cam2.location = Vector((bw * 0.5, bd * 0.5, 1500.0))
    cam2.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')

    # Close-ups for the slides: (file suffix, camera, seated roof shown?)
    hx0, hy0 = HOME_X0 * s, HOME_Y0 * s
    hcx, hcy = hx0 + HOME_W * s * 0.5, hy0 + HOME_D * s * 0.5
    closeups = [
        ("closeup_main_gate", add_cam("Cam_Gate", (440.0, 20.0, 300.0), (150.0, 260.0, 90.0), lens=35.0), True),
        ("closeup_parking_p1", add_cam("Cam_P1", (520.0, 330.0, 420.0), (190.0, 590.0, 75.0), lens=35.0), True),
        ("closeup_junction_lights", add_cam("Cam_Junction", (700.0, -120.0, 320.0), (560.0, 280.0, 110.0), lens=35.0), True),
        ("closeup_smart_home", add_cam("Cam_Home", (hx0 - 200.0, hy0 - 280.0, 330.0), (hcx, hcy, 120.0), lens=38.0), True),
        ("closeup_smart_home_inside", add_cam("Cam_HomeInside", (hcx, hy0 - 160.0, 560.0), (hcx, hcy, 80.0), lens=38.0), False),
    ]

    scene.camera = cam1
    return cam1, cam2, closeups


def configure_eevee():
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue

    scene.render.resolution_x = RENDER_RES_X
    scene.render.resolution_y = RENDER_RES_Y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'

    if hasattr(scene, "eevee"):
        ee = scene.eevee
        if hasattr(ee, "taa_render_samples"):
            ee.taa_render_samples = EEVEE_SAMPLES
        if hasattr(ee, "use_bloom"):
            ee.use_bloom = True
        if hasattr(ee, "use_raytracing"):       # EEVEE Next (4.2+): reflections + ambient occlusion
            ee.use_raytracing = True
        if hasattr(ee, "use_shadows"):
            ee.use_shadows = True
        if hasattr(ee, "fast_gi_distance"):
            ee.fast_gi_distance = 60.0
    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass


def render_and_export(cam_pres, cam_top, mats, closeups=()):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    scene = bpy.context.scene
    saved_paths = {}

    if DO_RENDER_PNGS:
        for suffix, cam, roof in closeups:
            show_roof(roof)
            scene.camera = cam
            p = os.path.join(OUTPUT_DIR, f"{PROJECT_BASENAME}_{suffix}.png")
            scene.render.filepath = p
            bpy.ops.render.render(write_still=True)
            saved_paths[suffix] = p
        show_roof(True)

        # 1. Presentation 3/4 overhead render (opaque base)
        scene.camera = cam_pres
        p_pres = os.path.join(OUTPUT_DIR, f"{PROJECT_BASENAME}_presentation.png")
        scene.render.filepath = p_pres
        bpy.ops.render.render(write_still=True)
        saved_paths["presentation_png"] = p_pres

        # 2. Top-down plan view (opaque base)
        scene.camera = cam_top
        p_top = os.path.join(OUTPUT_DIR, f"{PROJECT_BASENAME}_topdown.png")
        scene.render.filepath = p_top
        bpy.ops.render.render(write_still=True)
        saved_paths["topdown_png"] = p_top

        # 3. Semi-transparent base X-ray view showing hidden electronics alignment underneath
        xray_mats = (mats["foam"], mats["grass"], mats["asphalt"], mats["pavement"], mats["kerb"], mats["qr_pad"])
        for m in xray_mats:
            set_material_transparency(m, 0.28)

        scene.camera = cam_top
        p_xray = os.path.join(OUTPUT_DIR, f"{PROJECT_BASENAME}_topdown_electronics_xray.png")
        scene.render.filepath = p_xray
        bpy.ops.render.render(write_still=True)
        saved_paths["xray_png"] = p_xray

        if not LEAVE_BASE_TRANSPARENT_IN_VIEWPORT:
            for m in xray_mats:
                set_material_transparency(m, 1.0)

        scene.camera = cam_pres

    if DO_SAVE_BLEND:
        p_blend = os.path.join(OUTPUT_DIR, f"{PROJECT_BASENAME}.blend")
        bpy.ops.wm.save_as_mainfile(filepath=p_blend)
        saved_paths["blend"] = p_blend

    if DO_EXPORT_GLB:
        p_glb = os.path.join(OUTPUT_DIR, f"{PROJECT_BASENAME}.glb")
        bpy.ops.export_scene.gltf(filepath=p_glb, export_format='GLB', use_visible=True)
        saved_paths["glb"] = p_glb

    return saved_paths


# =============================================================================
# CONSOLE CUT LIST & COMPONENT BOM REPORT
# =============================================================================

def print_cut_list_and_bom(saved_paths):
    gate_center = Vector((GATE_ARM_X, ROAD_MAIN_YC))
    p1_center = Vector((P1_LOT_X0 + P1_SPOT_L * 0.5, 0.5 * (P1_LOT_Y0 + P1_LOT_Y1)))
    gate_to_p1_mm = (p1_center - gate_center).length

    sep = "=" * 108
    print("\n" + sep)
    print("  SMART COMPOUND (1:64) — PHYSICAL BUILD CUT LIST & ELECTRONICS BILL OF MATERIALS")
    print(sep)
    print(f"  Board Footprint : {BASE_W:.0f} x {BASE_D:.0f} x {BASE_T:.0f} mm (raised {LEG_H:.0f} mm on 4 legs)")
    print(f"  Main Gate <-> P1: {gate_to_p1_mm:.1f} mm (shared Access ESP32 under base)")
    print(f"  6 mm Wire Holes : {len(WIRE_HOLES)} drilled through base")
    print("-" * 108)
    print(f"  {'MATERIAL':<34} {'PART':<46} {'SIZE (mm)':<18} {'QTY':>4}")
    print("-" * 108)

    for item in CUT_LIST:
        size_str = f"{item['w']:g} x {item['d']:g} x {item['h']:g}"
        print(f"  {item['material']:<34} {item['part']:<46} {size_str:<18} {item['qty']:>4}")

    print("-" * 108)
    print("  ELECTRONICS & HARDWARE COMPONENT COUNT")
    print("-" * 108)
    total_leds = 0
    for key in sorted(COMPONENT_BOM.keys()):
        cnt = COMPONENT_BOM[key]
        if key.startswith("LED "):
            total_leds += cnt
        print(f"  {key:<54} : {cnt:>4}")
    print("-" * 108)
    print(f"  {'TOTAL 5 mm LEDs (All Colours + RGB)':<54} : {total_leds:>4}")
    print(f"  {'TOTAL 6 mm Wire Holes':<54} : {len(WIRE_HOLES):>4}")
    print(sep)

    if saved_paths:
        print("  OUTPUT FILES:")
        for k, v in saved_paths.items():
            print(f"    {k:<18}: {v}")
        print(sep + "\n")


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def main():
    CUT_LIST.clear()
    COMPONENT_BOM.clear()
    WIRE_HOLES.clear()

    clear_scene()
    setup_units_and_viewport()
    colls = create_collections()
    mats = create_materials()

    # Build all modules
    base_obj, road_objs = build_base_and_roads(colls, mats)
    build_main_gate(colls, mats)
    build_parking_p1(colls, mats)
    build_traffic_lights(colls, mats)
    build_street_lights(colls, mats)
    build_smart_home(colls, mats)
    build_hidden_electronics(colls, mats)
    build_cars(colls, mats)

    # Cut every registered 6 mm wire hole through base & intersecting roads
    cut_all_wire_holes(base_obj, road_objs, mats)

    # 1:43 upscale, 40 mm fan, realistic textures, one roof
    apply_layout_scale(LAYOUT_SCALE)
    resize_fan(LAYOUT_SCALE)
    apply_realistic_materials(mats)
    show_roof(True)
    for obj in bpy.data.objects:            # translucent "open" arms read as glitches in stills
        if obj.name.endswith("_Arm_Open_Ghost"):
            obj.hide_render = True

    # Lighting, cameras, Eevee render & exports
    cam_pres, cam_top, closeups = setup_lighting_and_cameras(colls)
    configure_eevee()
    saved_paths = render_and_export(cam_pres, cam_top, mats, closeups)

    print_cut_list_and_bom(saved_paths)


if __name__ == "__main__":
    main()
