"""
01_normalize_and_split.py
Loads raw Sketchfab import, normalizes orientation/scale/grounding,
removes wrapper empties while preserving world transforms,
and builds the 12 standardized GRP_* hierarchy with clean hinge pivots.

Blender Z-up convention after normalization:
  Front = -Y, Rear = +Y, Driver (Left) = +X, Passenger (Right) = -X, Up = +Z
  Tire contact bottom = Z = 0.000, centered on X = 0.0, Y = 0.0
  glTF export (export_yup=True) maps: +X -> +X, +Z -> +Y (up), -Y -> +Z (front).
"""

import math
import bpy
import bmesh
from mathutils import Matrix, Vector


RAW_BLEND = r"c:\Projekte\Tesla Model 3\blender\tesla_raw_import.blend"
OUT_STEP1_BLEND = r"c:\Projekte\Tesla Model 3\blender\tesla_step1_split.blend"

# Wheel geometry constants (235/45 R18 -> radius 0.334m)
WHEEL_RADIUS = 0.3340
RAW_WHEEL_CENTER_Z = -0.3318
RAW_Y_CENTER_OFFSET = 0.0085  # raw Y[-2.3385, +2.3555] -> center +0.0085
Z_SHIFT = -RAW_WHEEL_CENTER_Z + WHEEL_RADIUS  # +0.6658 m


def get_or_create_collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if not col:
        col = bpy.data.collections.new(name)
        if parent is None:
            bpy.context.scene.collection.children.link(col)
        else:
            parent.children.link(col)
    return col


def link_exclusively(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def make_empty(name, parent, location=(0.0, 0.0, 0.0), col=None):
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_type = 'PLAIN_AXES'
    emp.empty_display_size = 0.15
    if col is not None:
        col.objects.link(emp)
    else:
        bpy.context.scene.collection.objects.link(emp)
    emp.parent = parent
    emp.location = Vector(location)
    return emp


def reparent_keep_world(obj, new_parent, col=None):
    mw = obj.matrix_world.copy()
    obj.parent = new_parent
    obj.matrix_world = mw
    if col is not None:
        link_exclusively(obj, col)


def world_bbox(obj):
    mw = obj.matrix_world
    pts = [mw @ Vector(c) for c in obj.bound_box]
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def create_box_mesh(name, size_xyz, center_xyz, mat_name=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size_xyz
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=center_xyz, verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    if mat_name and mat_name in bpy.data.materials:
        obj.data.materials.append(bpy.data.materials[mat_name])
    return obj


def main():
    bpy.ops.wm.open_mainfile(filepath=RAW_BLEND)

    # Preserve scene MCP flags
    scene = bpy.context.scene
    scene.blendermcp_use_polyhaven = True
    scene.blendermcp_use_sketchfab = True
    scene.blendermcp_use_polypizza = True

    # Remove stray imported light/camera/temp objects
    for name in ["Light", "Camera", "Object_4", "Object_5", "Object_7", "TempSun"]:
        obj = bpy.data.objects.get(name)
        if obj:
            bpy.data.objects.remove(obj, do_unlink=True)

    # Delete old 19" Sport wheels & stray degenerate tiny meshes & old flat frunk tray
    delete_prefixes = ("wheels_", "wheels.001_", "wheel_rf_dummy", "wheels", "wheels.001")
    delete_exact = {
        "door_lf_ok_primary_0", "door_lr_ok_primary_0",
        "door_rf_ok_primary_0", "door_rr_ok_primary.002_0",
        "door_lr_primary.004_0",
        "chassis_chassis.0_0",  # 2-face planar quad
        "hitam.003_dvorright.0_0",  # 22-face flat sliver
        "frunkplastic_dvorright.0_0",  # replaced by full deep Frunk_Wanne
    }
    for obj in list(bpy.data.objects):
        if obj.name in delete_exact or obj.name.startswith(delete_prefixes):
            bpy.data.objects.remove(obj, do_unlink=True)

    # Transform entire car root: rotate 180 deg around Z, center Y, ground wheels at Z=0
    car_root_raw = bpy.data.objects.get("Sketchfab_model")
    if not car_root_raw:
        raise RuntimeError("Sketchfab_model not found in raw blend!")

    # Bake transform onto all car mesh objects cleanly (eliminating parent inverse & scale)
    rot_z_180 = Matrix.Rotation(math.pi, 4, 'Z')
    trans = Matrix.Translation((0.0, RAW_Y_CENTER_OFFSET, Z_SHIFT))
    xform = trans @ rot_z_180

    bpy.context.view_layer.update()

    car_meshes = []
    def collect_meshes(o):
        if o.type == 'MESH':
            car_meshes.append(o)
        for c in o.children:
            collect_meshes(c)
    collect_meshes(car_root_raw)

    # First snapshot every mesh's true world matrix BEFORE touching any parent
    world_mats = {mobj.name: (xform @ mobj.matrix_world.copy()) for mobj in car_meshes}

    for mobj in car_meshes:
        mobj.hide_viewport = False
        mobj.hide_render = False
        mw = world_mats[mobj.name]
        if mobj.data.users > 1:
            mobj.data = mobj.data.copy()
        mobj.parent = None
        mobj.matrix_parent_inverse.identity()
        # Bake mw directly into mesh vertices so object transform is clean identity (loc=0, rot=0, scale=1)
        mobj.data.transform(mw)
        mobj.data.update()
        mobj.matrix_world = Matrix.Identity(4)

    bpy.context.view_layer.update()

    # Remove all raw car empty wrappers
    def remove_tree_empties(o):
        for c in list(o.children):
            remove_tree_empties(c)
        if o.type == 'EMPTY':
            bpy.data.objects.remove(o, do_unlink=True)
    if bpy.data.objects.get("Sketchfab_model"):
        remove_tree_empties(bpy.data.objects["Sketchfab_model"])

    # Move battery staging pack to its own staging collection
    bat_col = get_or_create_collection("STAGING_Battery_Raw")
    bat_raw = bpy.data.objects.get("Sketchfab_model.001")
    if bat_raw:
        def move_bat(o):
            link_exclusively(o, bat_col)
            for c in o.children:
                move_bat(c)
        move_bat(bat_raw)

    # Create main collection and root empty
    main_col = get_or_create_collection("Tesla_Model_3_2020")
    root = make_empty("Tesla_Model_3_2020", None, (0.0, 0.0, 0.0), main_col)

    # 12 standardized groups
    grp_names = [
        "GRP_Karosserie_Front",
        "GRP_Karosserie_Heck",
        "GRP_Karosserie_Tueren",
        "GRP_Glasdach",
        "GRP_Karosserie_Struktur",
        "GRP_HV_Batterie",
        "GRP_Antrieb_RWD",
        "GRP_Frunk_Thermomanagement",
        "GRP_Raeder",
        "GRP_Bremsen",
        "GRP_Fahrwerk",
        "GRP_Interieur",
    ]
    groups = {g: make_empty(g, root, (0.0, 0.0, 0.0), main_col) for g in grp_names}

    # --- Hinged sub-groups with accurate geometric pivots ---
    # Note: in normalized Blender space: Front = -Y, Rear = +Y, Driver(Left) = +X, Passenger(Right) = -X

    # Frunk hood pivot: rear edge near windshield (Z ~ 0.87, Y ~ -1.18)
    klappe_frunk = make_empty("Klappe_Frunk", groups["GRP_Karosserie_Front"], (0.0, -1.185, 0.865), main_col)

    # Trunk lid pivot: upper rear glass/trunk hinge line (Y ~ +1.49, Z ~ 1.19)
    klappe_kofferraum = make_empty("Klappe_Kofferraum", groups["GRP_Karosserie_Heck"], (0.0, 1.495, 1.185), main_col)

    # Charge port flap pivot: left rear taillight corner (driver side +X, X ~ +0.64, Y ~ +2.11, Z ~ 0.86)
    klappe_ladeport = make_empty("Klappe_Ladeport", groups["GRP_Karosserie_Heck"], (0.645, 2.095, 0.855), main_col)

    # Door hinge pivots (front vertical edge of each door)
    tuer_vl = make_empty("Tuer_VL", groups["GRP_Karosserie_Tueren"], (0.855, -1.035, 0.58), main_col)
    tuer_vr = make_empty("Tuer_VR", groups["GRP_Karosserie_Tueren"], (-0.855, -1.035, 0.58), main_col)
    tuer_hl = make_empty("Tuer_HL", groups["GRP_Karosserie_Tueren"], (0.825, 0.095, 0.58), main_col)
    tuer_hr = make_empty("Tuer_HR", groups["GRP_Karosserie_Tueren"], (-0.825, 0.095, 0.58), main_col)

    # Critical: update view layer so all parent empties have current matrix_world!
    bpy.context.view_layer.update()

    # --- Map imported meshes to their target groups ---
    frunk_objs = {
        "bonnet_ok_primary_0", "chrome_bonnet_ok_movsteer_1.0.1_0",
    }
    front_objs = {
        "front_bumper_ok_primary_0", "front_black_front_black.0_0",
        "chrome.002_back_chrome_light.0_0",
        "foglights_l_foglight l_0", "foglights_r_foglight r_0",
        "indicator_lights_l_indicator lf_0", "indicator_lights_r_indicator rf_0",
        "tembus_depan_ok_tembus red.0_0",
        "_satin_black_134_black_lights.0_0", "aluminium_light_aluminium_light.0_0",
        "chrome_movsteer_1.0.1_0",
        "chrome_foglight_l_foglight l_0", "chrome_foglight_r_foglight r_0",
        "chrome_Lights_head_l_left front light_0", "chrome_Lights_head_l_right front light_0",
        "turn_indicat_l_indicator lf_0", "turn_indicat_r_indicator rf_0",
        "hitam_dvorright.0_0",
    }
    boot_objs = {
        "boot_primary_0", "black_boot_black_lights.0_0",
        "chrome.001_movsteer_1.0.1_0", "chrome_light_back_chrome_light.0_0",
        "light_turn_lr_boot_indicator lr_0", "light_turn_rr_boot_indicator rr_0",
        "lightrevese_boot_revlight L_0",
        "rear_lightsl_left rear light_0", "rear_lightsr_right rear light_0",
        "tembus_boot_ok_tembus red.0_0",
        "platnomor_hitam.0_0", "platnomor_JUST_BLACK.0_0",
        "platnomor_platnomor.1_0", "platnomor_platnomor.2_0",
    }
    rear_objs = {
        "rear_bumper_ok_primary_0", "rear_bumper_movsteer_1.0.1_0",
        "light_pantulan_light_pantulan.0_0", "tembus_belakang_tembus red.0_0",
        "hitam.004_dvorright.0_0",
        "back_chrome_light_back_chrome_light.0_0",
        "light_breake_breaklight l_0",
        "pantulans_pantulans.0_0",
        "rear_lights_right rear light_0",
        "black_lights_black_lights.0_0",
    }
    roof_glass_objs = {
        "windscreen_ok_glass.0_0",
        "glass_glass.1_0",
        # CHMSL attached to rear window so nothing floats when roof lifts
        "_plastic_black_124_black_lights.0_0",
        "breake_int_breaklight l_0",
        "tembus red_tembus red.0_0",
    }
    struktur_objs = {
        "body_primary_0", "bodysills_primary.001_0",
        "glass_glass.0_0",
        "cahrome_movsteer_1.0.1_0", "chrome1_movsteer_1.0.1_0", "chrome2_movsteer_1.0.1_0",
        "black.003_black_lights.0_0", "black.004_JUST_BLACK.0_0",
        "JUST_BLACK_JUST_BLACK.0_0", "JUST_BLACK.001_JUST_BLACK.0_0",
        "hitam.001_dvorright.0_0", "hitam.006_black_lights.0_0",
        "interiorlights_light night_0",
        "dvorright_dvorright.0_0", "dvorleft_dvorright.0_0",
        "whiteleather_Putih.0_0",
    }
    susp_objs = {
        "suspensi_suspensi.0_0", "suspensi_suspensi.1_0",
        "suspensi2_suspensi.0_0", "suspensi2_suspensi.1_0",
    }
    brake_objs = {
        "hub_lf_hub_rf.0_0", "hub_lf_hub_rf.1_0",
        "hub_rf_hub_rf.0_0", "hub_rf_hub_rf.1_0",
        "hub_lb_hub_rb.0_0", "hub_rb_hub_rb.0_0",
    }
    interieur_objs = {
        "base_dvorright.0_0", "Plastic_Plastic.0_0",
        "Carpet_Carpet.0_0", "Carpet_Light_Carpet_Light.0_0",
        "Seat Leather white_Seat Leather white.0_0", "Leather_white_Seat Leather white.0_0",
        "texture_Leather_movsteer_1.0.0_0", "texture_Leather.001_movsteer_1.0.0_0",
        "Putih_Putih.0_0", "Putih.001_Putih.0_0", "Putih.002_Putih.0_0",
        "belt_belt.0_0", "chrome__movsteer_1.0.1_0", "chromeBELT_movsteer_1.0.1_0",
        "aluminium_movsteer_1.0.1_0", "aluminium2_aluminium2.0_0",
        "black_black_lights.0_0", "black.001_Plastic.0_0",
        "black.002_Plastic.0_0", "black.005_black_lights.0_0",
        "hitam.002_hitam.0_0", "hitam.005_Plastic.0_0",
        "LCDs_LCDs.0_0", "paint_black_dvorright.0_0",
        "mirror_inside_mirror_inside.0_0", "texture_Buttons_texture_Buttons.0_0",
        "movsteer_1.0_dvorright.0_0", "movsteer_1.0_movsteer_1.0.0_0", "movsteer_1.0_movsteer_1.0.1_0",
        "satin_red_satin_red.0_0",
    }

    unassigned = []
    for obj in list(car_meshes):
        if obj.name not in bpy.data.objects:
            continue
        n = obj.name
        if n in frunk_objs:
            reparent_keep_world(obj, klappe_frunk, main_col)
        elif n in front_objs:
            reparent_keep_world(obj, groups["GRP_Karosserie_Front"], main_col)
        elif n in boot_objs:
            reparent_keep_world(obj, klappe_kofferraum, main_col)
        elif n in rear_objs:
            reparent_keep_world(obj, groups["GRP_Karosserie_Heck"], main_col)
        elif n.startswith("door_lf_"):
            reparent_keep_world(obj, tuer_vl, main_col)
        elif n.startswith("door_rf_"):
            reparent_keep_world(obj, tuer_vr, main_col)
        elif n.startswith("door_lr_"):
            reparent_keep_world(obj, tuer_hl, main_col)
        elif n.startswith("door_rr_"):
            reparent_keep_world(obj, tuer_hr, main_col)
        elif n in roof_glass_objs:
            reparent_keep_world(obj, groups["GRP_Glasdach"], main_col)
        elif n in struktur_objs:
            reparent_keep_world(obj, groups["GRP_Karosserie_Struktur"], main_col)
        elif n in susp_objs:
            reparent_keep_world(obj, groups["GRP_Fahrwerk"], main_col)
        elif n in brake_objs:
            reparent_keep_world(obj, groups["GRP_Bremsen"], main_col)
        elif n in interieur_objs:
            reparent_keep_world(obj, groups["GRP_Interieur"], main_col)
        else:
            unassigned.append(n)
            reparent_keep_world(obj, groups["GRP_Karosserie_Struktur"], main_col)

    print("Unassigned meshes (placed in Struktur):", unassigned)

    # --- Trim central floor undertray in black.004_JUST_BLACK.0_0 so HV Battery is unobstructed ---
    undertray = bpy.data.objects.get("black.004_JUST_BLACK.0_0")
    if undertray and undertray.type == 'MESH':
        mw = undertray.matrix_world
        bm = bmesh.new()
        bm.from_mesh(undertray.data)
        to_del = []
        for f in bm.faces:
            c = mw @ f.calc_center_median()
            # Remove central floor panel between front & rear axles where battery sits
            if -0.74 <= c.x <= 0.74 and -1.12 <= c.y <= 1.08 and c.z < 0.25:
                to_del.append(f)
        if to_del:
            bmesh.ops.delete(bm, geom=to_del, context='FACES')
            bm.to_mesh(undertray.data)
            undertray.data.update()
        bm.free()
        print(f"Trimmed {len(to_del)} central undertray faces blocking HV battery.")

    # --- Build dedicated Charge Port Flap & Socket (Driver side rear +X) ---
    # Flap sits cleanly flush with left rear quarter / taillight outer edge
    bm_flap = bmesh.new()
    bmesh.ops.create_cube(bm_flap, size=1.0)
    bmesh.ops.scale(bm_flap, vec=(0.014, 0.14, 0.085), verts=bm_flap.verts)
    bmesh.ops.translate(bm_flap, vec=(0.045, 0.055, 0.0), verts=bm_flap.verts)
    flap_mesh = bpy.data.meshes.new("Ladeport_Klappe_Mesh")
    bm_flap.to_mesh(flap_mesh)
    bm_flap.free()
    flap_obj = bpy.data.objects.new("Ladeport_Klappe", flap_mesh)
    link_exclusively(flap_obj, main_col)
    flap_obj.parent = klappe_ladeport
    flap_obj.rotation_euler = (0.0, 0.0, -0.38)
    # Apply bevel modifier for sleek realistic flap
    bev = flap_obj.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.004
    bev.segments = 2

    # Build CCS2 / Type 2 Charge Port Socket recessed inside Struktur behind the flap
    bm_sock = bmesh.new()
    # Housing recess
    bmesh.ops.create_cube(bm_sock, size=1.0)
    bmesh.ops.scale(bm_sock, vec=(0.045, 0.115, 0.072), verts=bm_sock.verts)
    sock_mesh = bpy.data.meshes.new("Ladeport_Buchse_Mesh")
    bm_sock.to_mesh(sock_mesh)
    bm_sock.free()
    sock_obj = bpy.data.objects.new("Ladeport_Buchse", sock_mesh)
    link_exclusively(sock_obj, main_col)
    sock_obj.parent = groups["GRP_Karosserie_Struktur"]
    sock_obj.location = (0.655, 2.13, 0.855)
    sock_obj.rotation_euler = (0.0, 0.0, -0.38)

    # Save step 1 blend
    bpy.ops.wm.save_as_mainfile(filepath=OUT_STEP1_BLEND)

    # Print normalized car bounds
    xs, ys, zs = [], [], []
    for g in groups.values():
        for ch in g.children_recursive:
            if ch.type == 'MESH' and len(ch.data.vertices) > 0:
                x0, x1, y0, y1, z0, z1 = world_bbox(ch)
                xs += [x0, x1]; ys += [y0, y1]; zs += [z0, z1]
    print(f"Normalized Car Bounds: X[{min(xs):.3f},{max(xs):.3f}] Y[{min(ys):.3f},{max(ys):.3f}] Z[{min(zs):.3f},{max(zs):.3f}]")
    print(f"Length={max(ys)-min(ys):.3f}m, Width={max(xs)-min(xs):.3f}m, Height={max(zs)-min(zs):.3f}m")


if __name__ == "__main__":
    main()
