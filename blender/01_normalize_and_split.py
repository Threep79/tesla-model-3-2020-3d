"""
01_normalize_and_split.py
Loads raw Sketchfab import, normalizes orientation/scale/grounding,
removes wrapper empties while preserving world transforms,
preserves OEM windshield camera shroud up to Y >= -0.58 (removing only stretched tail),
cleans front Frunk & rear Trunk conflicting JUST_BLACK faces,
splits OEM triangular taillight Charge Port Flap (opening upward from top edge!),
splits OEM curved wood dash strip & OEM center console lid,
and builds the 12 standardized GRP_* hierarchy with clean hinge pivots.

Blender Z-up convention after normalization:
  Front = -Y, Rear = +Y, Driver (Left) = +X, Passenger (Right) = -X, Up = +Z
  Tire contact bottom = Z = 0.000, centered on X = 0.0, Y = 0.0
  glTF export (export_yup=True) maps: +X -> +X, +Z -> +Y (up), -Y -> +Z (front).
"""

import math
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler


RAW_BLEND = r"c:\Projekte\Tesla Model 3\blender\tesla_raw_import.blend"
OUT_STEP1_BLEND = r"c:\Projekte\Tesla Model 3\blender\tesla_step1_split.blend"

WHEEL_RADIUS = 0.3340
RAW_WHEEL_CENTER_Z = -0.3318
RAW_Y_CENTER_OFFSET = 0.0085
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
    xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def delete_faces_by_predicate(obj, pred, check_any_vert=False):
    if not obj or obj.type != 'MESH':
        return 0
    mw = obj.matrix_world
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    if check_any_vert:
        to_del = [f for f in bm.faces if any(pred(mw @ v.co) for v in f.verts)]
    else:
        to_del = [f for f in bm.faces if pred(mw @ f.calc_center_median())]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()
    return len(to_del)


def extract_faces_to_new_object(src_obj, new_name, pred, parent, col, make_x_uvs=False, copy_mats=False):
    """Splits matching faces out of src_obj into a new mesh object with identical world coords."""
    if not src_obj or src_obj.type != 'MESH':
        return None
    mw = src_obj.matrix_world
    bm_src = bmesh.new()
    bm_src.from_mesh(src_obj.data)
    bm_dst = bmesh.new()

    uv_src = bm_src.loops.layers.uv.active
    uv_dst = bm_dst.loops.layers.uv.verify()
    vert_map = {}
    faces_to_del = []

    for f in bm_src.faces:
        c = mw @ f.calc_center_median()
        if not pred(c):
            continue
        faces_to_del.append(f)
        new_verts = []
        for v in f.verts:
            if v.index not in vert_map:
                vert_map[v.index] = bm_dst.verts.new(mw @ v.co)
            new_verts.append(vert_map[v.index])
        try:
            nf = bm_dst.faces.new(new_verts)
            nf.smooth = f.smooth
            nf.material_index = f.material_index if copy_mats else 0
            if make_x_uvs:
                for loop in nf.loops:
                    co = loop.vert.co
                    loop[uv_dst].uv = ((co.x + 0.76) / 1.52, (co.z - 0.79) * 14.0 + (co.y + 0.85) * 4.0)
            elif uv_src is not None:
                for l_src, l_dst in zip(f.loops, nf.loops):
                    l_dst[uv_dst].uv = l_src[uv_src].uv.copy()
        except ValueError:
            pass

    if faces_to_del:
        bmesh.ops.delete(bm_src, geom=faces_to_del, context='FACES')
        bm_src.to_mesh(src_obj.data)
        src_obj.data.update()
    bm_src.free()

    bmesh.ops.recalc_face_normals(bm_dst, faces=bm_dst.faces)
    mesh = bpy.data.meshes.new(new_name + "_Mesh")
    bm_dst.to_mesh(mesh)
    bm_dst.free()

    new_obj = bpy.data.objects.new(new_name, mesh)
    if copy_mats:
        for m in src_obj.data.materials:
            new_obj.data.materials.append(m)
    link_exclusively(new_obj, col)
    new_obj.parent = parent
    return new_obj


def main():
    bpy.ops.wm.open_mainfile(filepath=RAW_BLEND)

    scene = bpy.context.scene
    scene.blendermcp_use_polyhaven = True
    scene.blendermcp_use_sketchfab = True
    scene.blendermcp_use_polypizza = True

    for name in ["Light", "Camera", "Object_4", "Object_5", "Object_7", "TempSun"]:
        obj = bpy.data.objects.get(name)
        if obj:
            bpy.data.objects.remove(obj, do_unlink=True)

    delete_prefixes = ("wheels_", "wheels.001_", "wheel_rf_dummy", "wheels", "wheels.001")
    delete_exact = {
        "door_lf_ok_primary_0", "door_lr_ok_primary_0",
        "door_rf_ok_primary_0", "door_rr_ok_primary.002_0",
        "door_lr_primary.004_0",
        "chassis_chassis.0_0",
        "hitam.003_dvorright.0_0",
        "frunkplastic_dvorright.0_0",
        "satin_red_satin_red.0_0",
        # Remove rear license plate completely
        "platnomor_hitam.0_0", "platnomor_JUST_BLACK.0_0",
        "platnomor_platnomor.1_0", "platnomor_platnomor.2_0",
        # Remove inaccurate door switch pods (with mirror joystick) to rebuild authentic Tesla pods
        "door_lf_texture_Buttons.0_0", "door_lf_dvorright.0_0",
        "door_rf_texture_Buttons.0_0", "door_rf_dvorright.0_0",
        "door_lr_texture_Buttons.0_0", "door_lr_dvorright.0_0",
        "door_rr_texture_Buttons.0_0", "door_rr_dvorright.0_0",
        # Remove inaccurate steering wheel shell/spokes & flat chrome OEM stalks (keep OEM Tesla 'T' movsteer_1.0_movsteer_1.0.1_0!)
        "movsteer_1.0_movsteer_1.0.0_0", "movsteer_1.0_dvorright.0_0",
        "aluminium_movsteer_1.0.1_0",
    }
    for obj in list(bpy.data.objects):
        if obj.name in delete_exact or obj.name.startswith(delete_prefixes):
            bpy.data.objects.remove(obj, do_unlink=True)

    car_root_raw = bpy.data.objects.get("Sketchfab_model")
    if not car_root_raw:
        raise RuntimeError("Sketchfab_model not found in raw blend!")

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

    world_mats = {mobj.name: (xform @ mobj.matrix_world.copy()) for mobj in car_meshes}

    for mobj in car_meshes:
        mobj.hide_viewport = False
        mobj.hide_render = False
        mw = world_mats[mobj.name]
        if mobj.data.users > 1:
            mobj.data = mobj.data.copy()
        mobj.parent = None
        mobj.matrix_parent_inverse.identity()
        mobj.data.transform(mw)
        mobj.data.update()
        mobj.matrix_world = Matrix.Identity(4)

    bpy.context.view_layer.update()

    def remove_tree_empties(o):
        for c in list(o.children):
            remove_tree_empties(c)
        if o.type == 'EMPTY':
            bpy.data.objects.remove(o, do_unlink=True)
    if bpy.data.objects.get("Sketchfab_model"):
        remove_tree_empties(bpy.data.objects["Sketchfab_model"])

    bat_col = get_or_create_collection("STAGING_Battery_Raw")
    bat_raw = bpy.data.objects.get("Sketchfab_model.001")
    if bat_raw:
        def move_bat(o):
            link_exclusively(o, bat_col)
            for c in o.children:
                move_bat(c)
        move_bat(bat_raw)

    main_col = get_or_create_collection("Tesla_Model_3_2020")
    root = make_empty("Tesla_Model_3_2020", None, (0.0, 0.0, 0.0), main_col)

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

    # --- Hinged sub-groups ---
    klappe_frunk = make_empty("Klappe_Frunk", groups["GRP_Karosserie_Front"], (0.0, -1.185, 0.865), main_col)
    klappe_kofferraum = make_empty("Klappe_Kofferraum", groups["GRP_Karosserie_Heck"], (0.0, 1.495, 1.185), main_col)
    # Charge Port Flap hinge pivot at the exact slanted top edge midpoint of the left rear triangular taillight wing!
    # Edge front=(0.814, 1.745, 0.934) -> rear=(0.759, 1.972, 0.931) => yaw +0.238 rad around +Z
    klappe_ladeport = make_empty("Klappe_Ladeport", groups["GRP_Karosserie_Heck"], (0.787, 1.858, 0.933), main_col)
    klappe_ladeport.rotation_euler = Euler((0.0, 0.0, 0.238), 'XYZ')

    tuer_vl = make_empty("Tuer_VL", groups["GRP_Karosserie_Tueren"], (0.855, -1.035, 0.58), main_col)
    tuer_vr = make_empty("Tuer_VR", groups["GRP_Karosserie_Tueren"], (-0.855, -1.035, 0.58), main_col)
    tuer_hl = make_empty("Tuer_HL", groups["GRP_Karosserie_Tueren"], (0.825, 0.095, 0.58), main_col)
    tuer_hr = make_empty("Tuer_HR", groups["GRP_Karosserie_Tueren"], (-0.825, 0.095, 0.58), main_col)

    bpy.context.view_layer.update()

    frunk_objs = {"bonnet_ok_primary_0", "chrome_bonnet_ok_movsteer_1.0.1_0"}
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
        "aluminium2_aluminium2.0_0",
        "black_black_lights.0_0", "black.001_Plastic.0_0",
        "black.002_Plastic.0_0", "black.005_black_lights.0_0",
        "hitam.002_hitam.0_0", "hitam.005_Plastic.0_0",
        "LCDs_LCDs.0_0", "paint_black_dvorright.0_0",
        "mirror_inside_mirror_inside.0_0", "texture_Buttons_texture_Buttons.0_0",
        "movsteer_1.0_movsteer_1.0.1_0",
    }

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
            reparent_keep_world(obj, groups["GRP_Karosserie_Struktur"], main_col)

    # 1. Trim central floor undertray in black.004_JUST_BLACK.0_0
    trimmed_undertray = delete_faces_by_predicate(
        bpy.data.objects.get("black.004_JUST_BLACK.0_0"),
        lambda c: -0.74 <= c.x <= 0.74 and -1.12 <= c.y <= 1.08 and c.z < 0.25
    )

    # 2. Remove stretched downward windshield camera stripe faces while keeping interior rearview mirror housing!
    trimmed_cam_a = delete_faces_by_predicate(
        bpy.data.objects.get("Plastic_Plastic.0_0"),
        lambda c: abs(c.x) < 0.090 and ((-0.88 < c.y < -0.455 and c.z > 1.15) or (-0.455 <= c.y < -0.375 and c.z > 1.242)),
        check_any_vert=True
    )
    trimmed_cam_b = delete_faces_by_predicate(
        bpy.data.objects.get("black.003_black_lights.0_0"),
        lambda c: abs(c.x) < 0.090 and -0.88 < c.y < -0.375 and c.z > 1.15,
        check_any_vert=True
    )

    # 3. Remove conflicting JUST_BLACK faces inside front Frunk bay AND JUST_BLACK.001 / black.004 inside rear Trunk bay!
    trimmed_frunk_jb = delete_faces_by_predicate(
        bpy.data.objects.get("JUST_BLACK_JUST_BLACK.0_0"),
        lambda c: abs(c.x) < 0.74 and -2.28 < c.y < -1.16 and c.z > 0.35,
        check_any_vert=True
    )
    trimmed_trunk_jb = delete_faces_by_predicate(
        bpy.data.objects.get("JUST_BLACK.001_JUST_BLACK.0_0"),
        lambda c: abs(c.x) < 0.88 and c.y > 1.10 and c.z > 0.42,
        check_any_vert=True
    )
    trimmed_trunk_b4 = delete_faces_by_predicate(
        bpy.data.objects.get("black.004_JUST_BLACK.0_0"),
        lambda c: abs(c.x) < 0.72 and c.y > 1.14 and c.z > 0.50,
        check_any_vert=True
    )
    print(f"Cleaned faces: undertray={trimmed_undertray}, cam=({trimmed_cam_a}+{trimmed_cam_b}), frunk_jb={trimmed_frunk_jb}, trunk=({trimmed_trunk_jb}+{trimmed_trunk_b4})")

    # 4. Split OEM curved wood dash strip & OEM center console lid from Leather_white_Seat Leather white.0_0
    lw_obj = bpy.data.objects.get("Leather_white_Seat Leather white.0_0")
    if lw_obj:
        extract_faces_to_new_object(
            lw_obj, "Interieur_OEM_Holz_Dekorleiste",
            lambda c: c.y < -0.68 and 0.74 <= c.z <= 0.89,
            groups["GRP_Interieur"], main_col, make_x_uvs=True
        )
        extract_faces_to_new_object(
            lw_obj, "Interieur_OEM_Mittelkonsole_Deckel",
            lambda c: abs(c.x) < 0.24 and -0.86 < c.y < 0.25 and 0.45 <= c.z <= 0.82,
            groups["GRP_Interieur"], main_col, make_x_uvs=False
        )

    # 5. Split OEM Triangular Left Taillight Wing cleanly (bisect crossing rear edges for zero sawtooth!)
    wing_pred = lambda c: c.x > 0.72 and 1.74 <= c.y <= 1.960 and c.z > 0.75
    for src_name, dst_name in [
        ("tembus_belakang_tembus red.0_0", "Ladeport_Klappe_Glas"),
        ("black_lights_black_lights.0_0", "Ladeport_Klappe_Gehaeuse"),
        ("pantulans_pantulans.0_0", "Ladeport_Klappe_Reflektor"),
    ]:
        src = bpy.data.objects.get(src_name)
        if src:
            # Slice only edges crossing Y=1.960 in left-rear upper wing region so cut edge is razor straight
            bm_cut = bmesh.new()
            bm_cut.from_mesh(src.data)
            mw_cut = src.matrix_world
            slice_geom = []
            for f in bm_cut.faces:
                fc = mw_cut @ f.calc_center_median()
                if fc.x > 0.72 and 1.91 <= fc.y <= 2.01 and fc.z > 0.75:
                    slice_geom.append(f)
                    slice_geom.extend(f.edges)
                    slice_geom.extend(f.verts)
            if slice_geom:
                bmesh.ops.bisect_plane(
                    bm_cut, geom=list(set(slice_geom)),
                    plane_co=(0.80, 1.960, 0.85), plane_no=(0.0, 1.0, 0.0),
                    clear_inner=False, clear_outer=False
                )
                bm_cut.to_mesh(src.data)
                src.data.update()
            bm_cut.free()

            obj_ext = extract_faces_to_new_object(
                src, dst_name, wing_pred, groups["GRP_Karosserie_Heck"], main_col, copy_mats=True
            )
            if obj_ext:
                reparent_keep_world(obj_ext, klappe_ladeport, main_col)

    # 6. Split each of the 4 door cards (door_*_Putih.0_0) into Recessed Alcantara Suede Panel vs Leather Armrest/Handle
    door_alc_specs = [
        ("door_lf_Putih.0_0", "door_lf_Alcantara", tuer_vl, lambda c: abs(c.x) > 0.782 and c.z > 0.598),
        ("door_rf_Putih.0_0", "door_rf_Alcantara", tuer_vr, lambda c: abs(c.x) > 0.782 and c.z > 0.598),
        ("door_lr_Putih.0_0", "door_lr_Alcantara", tuer_hl, lambda c: abs(c.x) > (0.742 - 0.10 * max(0.0, c.z - 0.68)) and c.z > 0.658),
        ("door_rr_Putih.0_0", "door_rr_Alcantara", tuer_hr, lambda c: abs(c.x) > (0.742 - 0.10 * max(0.0, c.z - 0.68)) and c.z > 0.658),
    ]
    for src_name, alc_name, door_emp, alc_pred in door_alc_specs:
        src = bpy.data.objects.get(src_name)
        if not src:
            continue
        alc_obj = extract_faces_to_new_object(
            src, alc_name, alc_pred, groups["GRP_Karosserie_Tueren"], main_col, make_x_uvs=False, copy_mats=False
        )
        if alc_obj and len(alc_obj.data.vertices) > 0:
            bm_uv = bmesh.new()
            bm_uv.from_mesh(alc_obj.data)
            uv_l = bm_uv.loops.layers.uv.verify()
            for f in bm_uv.faces:
                for loop in f.loops:
                    co = loop.vert.co
                    loop[uv_l].uv = (co.y * 1.8, co.z * 1.8)
            bm_uv.to_mesh(alc_obj.data)
            bm_uv.free()
            alc_obj.data.update()
            reparent_keep_world(alc_obj, door_emp, main_col)

    # Give front door lower speaker grilles crisp planar Y-Z UVs for acoustic dot-mesh texture
    for spk_name in ("door_lf_door_lf.0_0", "door_rf_door_lf.0_0"):
        spk_obj = bpy.data.objects.get(spk_name)
        if spk_obj and len(spk_obj.data.vertices) > 0:
            bm_s = bmesh.new()
            bm_s.from_mesh(spk_obj.data)
            uv_l = bm_s.loops.layers.uv.verify()
            mw_s = spk_obj.matrix_world
            for f in bm_s.faces:
                for loop in f.loops:
                    co = mw_s @ loop.vert.co
                    loop[uv_l].uv = (co.y * 5.0, co.z * 5.0)
            bm_s.to_mesh(spk_obj.data)
            bm_s.free()
            spk_obj.data.update()

    bpy.ops.wm.save_as_mainfile(filepath=OUT_STEP1_BLEND)

    xs, ys, zs = [], [], []
    for g in groups.values():
        for ch in g.children_recursive:
            if ch.type == 'MESH' and len(ch.data.vertices) > 0:
                x0, x1, y0, y1, z0, z1 = world_bbox(ch)
                xs += [x0, x1]; ys += [y0, y1]; zs += [z0, z1]
    print(f"Normalized Car Bounds: X[{min(xs):.3f},{max(xs):.3f}] Y[{min(ys):.3f},{max(ys):.3f}] Z[{min(zs):.3f},{max(zs):.3f}]")


if __name__ == "__main__":
    main()
