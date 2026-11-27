"""
02_build_ev_internals.py
Builds detailed, scale-accurate EV internals, 18" Aero wheels, ventilated brakes,
double-wishbone / multi-link suspension, 4-module 2170 HV battery + Penthouse + 400V HV cables,
RWD IPM-SynRM motor + SiC inverter + gearbox/axles, Frunk tub + 2020 Superbottle/PTC/12V,
Body-in-White structure, and 100% sealed 2020 center console + wood trim + stalks.
"""

import math
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler


STEP1_BLEND = r"c:\Projekte\Tesla Model 3\blender\tesla_step1_split.blend"
STEP2_BLEND = r"c:\Projekte\Tesla Model 3\blender\tesla_step2_internals.blend"

# Wheel / Axle coordinates in normalized Blender space
# Front = -Y, Rear = +Y, Driver(Left) = +X, Passenger(Right) = -X, Up = +Z
WHEEL_X = 0.8311
FRONT_Y = -1.5646
REAR_Y = 1.2954
WHEEL_Z = 0.3340
WHEEL_RADIUS = 0.3340
WHEEL_WIDTH = 0.2350


def ensure_mat(name, base_color=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.5, emission=None):
    mat = bpy.data.materials.get(name)
    if not mat:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = None
    for n in mat.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            bsdf = n
            break
    if not bsdf:
        mat.node_tree.nodes.clear()
        bsdf = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        out = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
        mat.node_tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = 0.18
    return mat


def link_to_group(obj, parent, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    obj.parent = parent


def make_mesh_obj(name, bm, parent, col, mat=None, location=(0, 0, 0), rotation=(0, 0, 0), smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    if mat:
        obj.data.materials.append(mat)
    link_to_group(obj, parent, col)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(rotation, 'XYZ')
    return obj


def add_cylinder_between(bm, p0, p1, radius, segs=12):
    v0 = Vector(p0)
    v1 = Vector(p1)
    vec = v1 - v0
    length = vec.length
    if length < 1e-5:
        return
    mid = (v0 + v1) * 0.5
    quat = vec.normalized().to_track_quat('Z', 'Y')
    mat = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius, radius2=radius, depth=length, matrix=mat
    )


def add_box(bm, center, size, rot_euler=(0, 0, 0)):
    mat = Matrix.Translation(center) @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    mat = mat @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def build_curve_tube(name, points, radius, mat, parent, col, bevel_res=3, res_u=10):
    curve = bpy.data.curves.new(name + "_Curve", type='CURVE')
    curve.dimensions = '3D'
    curve.resolution_u = res_u
    curve.bevel_depth = radius
    curve.bevel_resolution = bevel_res
    curve.use_fill_caps = True
    spline = curve.splines.new('NURBS')
    spline.points.add(len(points) - 1)
    for i, pt in enumerate(points):
        spline.points[i].co = (pt[0], pt[1], pt[2], 1.0)
    spline.use_endpoint_u = True
    spline.order_u = min(4, len(points))

    # Convert to clean mesh so glTF exports deterministic geometry
    tmp_obj = bpy.data.objects.new(name + "_tmp", curve)
    col.objects.link(tmp_obj)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = tmp_obj.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(eval_obj)
    mesh.name = name + "_Mesh"
    bpy.data.objects.remove(tmp_obj, do_unlink=True)
    bpy.data.curves.remove(curve)

    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    link_to_group(obj, parent, col)
    return obj


# ==============================================================================
# 1. 18" AERO WHEELS & VENTILATED BRAKES
# ==============================================================================
def build_18_aero_wheels(grp_raeder, col, mat_tire, mat_rim, mat_rim_dark, mat_chrome):
    wheel_specs = [
        ("Rad_VL", (WHEEL_X, FRONT_Y, WHEEL_Z), +1.0),
        ("Rad_VR", (-WHEEL_X, FRONT_Y, WHEEL_Z), -1.0),
        ("Rad_HL", (WHEEL_X, REAR_Y, WHEEL_Z), +1.0),
        ("Rad_HR", (-WHEEL_X, REAR_Y, WHEEL_Z), -1.0),
    ]

    for wname, center, side_sign in wheel_specs:
        w_emp = bpy.data.objects.new(wname, None)
        w_emp.empty_display_type = 'PLAIN_AXES'
        w_emp.empty_display_size = 0.12
        link_to_group(w_emp, grp_raeder, col)
        w_emp.location = Vector(center)

        # --- Tire (235/45 R18) revolved profile around X axis ---
        bm_tire = bmesh.new()
        r_bead = 0.226
        r_mid = 0.285
        r_out = WHEEL_RADIUS  # 0.3340
        hw = WHEEL_WIDTH * 0.5  # 0.1175
        profile = [
            (-hw * 0.85, r_bead),
            (-hw * 1.00, r_mid),
            (-hw * 0.94, r_out - 0.012),
            (-hw * 0.78, r_out),
            (-hw * 0.42, r_out),
            (-hw * 0.38, r_out - 0.005),
            (-hw * 0.34, r_out),
            (-hw * 0.04, r_out),
            (0.0, r_out - 0.005),
            (hw * 0.04, r_out),
            (hw * 0.34, r_out),
            (hw * 0.38, r_out - 0.005),
            (hw * 0.42, r_out),
            (hw * 0.78, r_out),
            (hw * 0.94, r_out - 0.012),
            (hw * 1.00, r_mid),
            (hw * 0.85, r_bead),
        ]
        segs = 44
        rings = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            ca, sa = math.cos(ang), math.sin(ang)
            ring = []
            for px, pr in profile:
                ring.append(bm_tire.verts.new((px, pr * ca, pr * sa)))
            rings.append(ring)
        for s in range(segs):
            r0 = rings[s]
            r1 = rings[(s + 1) % segs]
            for i in range(len(profile)):
                i_next = (i + 1) % len(profile)
                bm_tire.faces.new((r0[i], r0[i_next], r1[i_next], r1[i]))
        make_mesh_obj(wname + "_Reifen", bm_tire, w_emp, col, mat=mat_tire)

        # --- Inner 18" Alloy Barrel + 10-Spoke Rim ---
        bm_barrel = bmesh.new()
        r_barrel_in = 0.205
        r_barrel_out = 0.230
        b_hw = hw * 0.82
        b_prof = [
            (-b_hw, r_barrel_in),
            (-b_hw, r_barrel_out),
            (b_hw, r_barrel_out),
            (b_hw, r_barrel_in),
        ]
        b_rings = []
        for s in range(36):
            ang = 2.0 * math.pi * s / 36
            ca, sa = math.cos(ang), math.sin(ang)
            b_rings.append([bm_barrel.verts.new((px, pr * ca, pr * sa)) for px, pr in b_prof])
        for s in range(36):
            r0 = b_rings[s]; r1 = b_rings[(s + 1) % 36]
            for i in range(4):
                bm_barrel.faces.new((r0[i], r0[(i + 1) % 4], r1[(i + 1) % 4], r1[i]))
        # Inner dark aero backing disc + 10 spokes behind cover
        add_cylinder_between(bm_barrel, (-0.015 * side_sign, 0, 0), (0.045 * side_sign, 0, 0), 0.082, segs=20)
        for sp in range(10):
            ang = 2.0 * math.pi * sp / 10
            p0 = (0.04 * side_sign, 0.065 * math.cos(ang), 0.065 * math.sin(ang))
            p1 = (0.078 * side_sign, 0.212 * math.cos(ang), 0.212 * math.sin(ang))
            add_cylinder_between(bm_barrel, p0, p1, 0.012, segs=8)
        make_mesh_obj(wname + "_Felgenbett", bm_barrel, w_emp, col, mat=mat_rim_dark)

        # --- 2020 18" Aero Wheel Cover (Sculpted 10-blade turbine Aero Cap, MAT_Rim) ---
        bm_aero = bmesh.new()
        ox = side_sign * (hw * 0.86)  # outer plane ~ 0.101m from wheel center

        # Outer aero rim ring
        ring_segs = 40
        ring_prof = [
            (ox - side_sign * 0.014, 0.212),
            (ox + side_sign * 0.008, 0.228),
            (ox + side_sign * 0.013, 0.222),
            (ox + side_sign * 0.005, 0.202),
        ]
        a_rings = []
        for s in range(ring_segs):
            ang = 2.0 * math.pi * s / ring_segs
            ca, sa = math.cos(ang), math.sin(ang)
            a_rings.append([bm_aero.verts.new((px, pr * ca, pr * sa)) for px, pr in ring_prof])
        for s in range(ring_segs):
            r0 = a_rings[s]; r1 = a_rings[(s + 1) % ring_segs]
            for i in range(4):
                bm_aero.faces.new((r0[i], r0[(i + 1) % 4], r1[(i + 1) % 4], r1[i]))

        # Central sculpted pentagon/round aero hub cap
        add_cylinder_between(bm_aero, (ox - side_sign * 0.010, 0, 0), (ox + side_sign * 0.016, 0, 0), 0.072, segs=20)
        add_cylinder_between(bm_aero, (ox + side_sign * 0.014, 0, 0), (ox + side_sign * 0.022, 0, 0), 0.036, segs=16)

        # 5 wide main turbine aero blades + 5 beveled secondary aero fins
        for b in range(5):
            base_ang = 2.0 * math.pi * b / 5.0
            # Wide tapered aero blade (swept slightly)
            a1 = base_ang - 0.22
            a2 = base_ang + 0.22
            a3 = base_ang + 0.11
            a4 = base_ang - 0.14
            r_in = 0.068
            r_out_b = 0.208
            x_in = ox + side_sign * 0.012
            x_out = ox + side_sign * 0.007
            x_back = ox - side_sign * 0.008
            pts_top = [
                (x_in, r_in * math.cos(a4), r_in * math.sin(a4)),
                (x_in, r_in * math.cos(a3), r_in * math.sin(a3)),
                (x_out, r_out_b * math.cos(a2), r_out_b * math.sin(a2)),
                (x_out, r_out_b * math.cos(a1), r_out_b * math.sin(a1)),
            ]
            pts_bot = [(p[0] - side_sign * 0.014, p[1], p[2]) for p in pts_top]
            vt = [bm_aero.verts.new(p) for p in pts_top]
            vb = [bm_aero.verts.new(p) for p in pts_bot]
            bm_aero.faces.new(vt)
            bm_aero.faces.new(list(reversed(vb)))
            for k in range(4):
                kn = (k + 1) % 4
                bm_aero.faces.new((vt[k], vt[kn], vb[kn], vb[k]))

            # Narrow sculpted fin between wide blades
            fin_ang = base_ang + math.pi / 5.0
            fa1, fa2 = fin_ang - 0.065, fin_ang + 0.065
            pts_fin = [
                (x_in - side_sign * 0.003, 0.070 * math.cos(fa1), 0.070 * math.sin(fa1)),
                (x_in - side_sign * 0.003, 0.070 * math.cos(fa2), 0.070 * math.sin(fa2)),
                (x_out - side_sign * 0.002, 0.208 * math.cos(fa2 + 0.04), 0.208 * math.sin(fa2 + 0.04)),
                (x_out - side_sign * 0.002, 0.208 * math.cos(fa1 + 0.04), 0.208 * math.sin(fa1 + 0.04)),
            ]
            pts_fin_b = [(p[0] - side_sign * 0.012, p[1], p[2]) for p in pts_fin]
            vft = [bm_aero.verts.new(p) for p in pts_fin]
            vfb = [bm_aero.verts.new(p) for p in pts_fin_b]
            bm_aero.faces.new(vft)
            bm_aero.faces.new(list(reversed(vfb)))
            for k in range(4):
                kn = (k + 1) % 4
                bm_aero.faces.new((vft[k], vft[kn], vfb[kn], vfb[k]))

        make_mesh_obj(wname + "_AeroCover", bm_aero, w_emp, col, mat=mat_rim, smooth=False)

        # --- Center Tesla 'T' Hub Badge ---
        bm_badge = bmesh.new()
        bx = ox + side_sign * 0.023
        # Top bar of T + vertical stem
        add_box(bm_badge, (bx, 0.0, 0.011), (0.003, 0.024, 0.005))
        add_box(bm_badge, (bx, 0.0, -0.003), (0.003, 0.006, 0.022))
        make_mesh_obj(wname + "_Logo", bm_badge, w_emp, col, mat=mat_chrome, smooth=False)


def build_brakes(grp_bremsen, col, mat_disc, mat_hat, mat_caliper):
    # Recolor existing 4 calipers (hub_*) to Standard Grey/Silver (NO red Performance calipers!)
    for obj in list(grp_bremsen.children_recursive):
        if obj.type == 'MESH':
            obj.data.materials.clear()
            obj.data.materials.append(mat_caliper)
            # Nudge caliper slightly closer to standard 320mm disc if needed (already aligned with hub)

    disc_specs = [
        ("Bremsscheibe_VL", (0.765, FRONT_Y, WHEEL_Z), 0.165, +1.0),
        ("Bremsscheibe_VR", (-0.765, FRONT_Y, WHEEL_Z), 0.165, -1.0),
        ("Bremsscheibe_HL", (0.765, REAR_Y, WHEEL_Z), 0.158, +1.0),
        ("Bremsscheibe_HR", (-0.765, REAR_Y, WHEEL_Z), 0.158, -1.0),
    ]
    for dname, pos, r_disc, sign in disc_specs:
        bm = bmesh.new()
        # Friction rotor ring
        segs = 36
        r_in = r_disc * 0.56
        half_t = 0.013
        prof = [(-half_t, r_in), (-half_t, r_disc), (half_t, r_disc), (half_t, r_in)]
        rings = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            ca, sa = math.cos(ang), math.sin(ang)
            rings.append([bm.verts.new((px, pr * ca, pr * sa)) for px, pr in prof])
        for s in range(segs):
            r0 = rings[s]; r1 = rings[(s + 1) % segs]
            for i in range(4):
                bm.faces.new((r0[i], r0[(i + 1) % 4], r1[(i + 1) % 4], r1[i]))
        # Center brake hat
        add_cylinder_between(bm, (-0.015 * sign, 0, 0), (0.028 * sign, 0, 0), r_in + 0.008, segs=24)
        # 5 wheel studs
        for l in range(5):
            a = 2.0 * math.pi * l / 5.0
            add_cylinder_between(
                bm,
                (0.025 * sign, 0.057 * math.cos(a), 0.057 * math.sin(a)),
                (0.044 * sign, 0.057 * math.cos(a), 0.057 * math.sin(a)),
                0.007, segs=8
            )
        make_mesh_obj(dname, bm, grp_bremsen, col, mat=mat_disc, location=pos)


# ==============================================================================
# 2. SUSPENSION (Front Double Wishbone + Rear Multi-Link)
# ==============================================================================
def build_suspension(grp_fahrwerk, col, mat_alu, mat_spring, mat_dark):
    bm_arms = bmesh.new()
    bm_springs = bmesh.new()

    for sign in (+1.0, -1.0):
        # --- Front Double Wishbone + Coilover ---
        # Lower A-arm (two links from subframe to lower balljoint)
        hub_f = (sign * 0.72, FRONT_Y, WHEEL_Z)
        add_cylinder_between(bm_arms, (sign * 0.32, FRONT_Y - 0.14, 0.24), (sign * 0.70, FRONT_Y - 0.01, 0.25), 0.018, 10)
        add_cylinder_between(bm_arms, (sign * 0.34, FRONT_Y + 0.16, 0.24), (sign * 0.70, FRONT_Y + 0.01, 0.25), 0.018, 10)
        # Upper wishbone A-arm
        add_cylinder_between(bm_arms, (sign * 0.40, FRONT_Y - 0.10, 0.50), (sign * 0.67, FRONT_Y - 0.01, 0.49), 0.014, 10)
        add_cylinder_between(bm_arms, (sign * 0.40, FRONT_Y + 0.11, 0.50), (sign * 0.67, FRONT_Y + 0.01, 0.49), 0.014, 10)
        # Upright / steering knuckle
        add_cylinder_between(bm_arms, (sign * 0.70, FRONT_Y, 0.23), (sign * 0.67, FRONT_Y, 0.51), 0.026, 10)
        add_cylinder_between(bm_arms, (sign * 0.69, FRONT_Y, WHEEL_Z), (sign * 0.76, FRONT_Y, WHEEL_Z), 0.036, 12)
        # Front coilover damper + helical spring rings
        s0 = Vector((sign * 0.62, FRONT_Y + 0.02, 0.28))
        s1 = Vector((sign * 0.50, FRONT_Y + 0.04, 0.69))
        add_cylinder_between(bm_arms, s0, s1, 0.024, 12)
        for k in range(7):
            t = 0.22 + k * 0.085
            p = s0.lerp(s1, t)
            q = (s1 - s0).normalized().to_track_quat('Z', 'Y')
            mat_ring = Matrix.Translation(p) @ q.to_matrix().to_4x4()
            bmesh.ops.create_cone(bm_springs, cap_ends=False, segments=14, radius1=0.048, radius2=0.048, depth=0.014, matrix=mat_ring)
        # Tie rod to steering rack
        add_cylinder_between(bm_arms, (sign * 0.30, FRONT_Y + 0.13, 0.28), (sign * 0.68, FRONT_Y + 0.10, 0.29), 0.011, 8)

        # --- Rear Multi-Link + Coil Springs ---
        add_cylinder_between(bm_arms, (sign * 0.30, REAR_Y - 0.08, 0.24), (sign * 0.71, REAR_Y - 0.02, 0.24), 0.020, 10)
        add_cylinder_between(bm_arms, (sign * 0.30, REAR_Y + 0.15, 0.25), (sign * 0.71, REAR_Y + 0.03, 0.26), 0.018, 10)
        add_cylinder_between(bm_arms, (sign * 0.36, REAR_Y - 0.04, 0.45), (sign * 0.69, REAR_Y - 0.01, 0.46), 0.015, 10)
        add_cylinder_between(bm_arms, (sign * 0.38, REAR_Y + 0.12, 0.42), (sign * 0.69, REAR_Y + 0.04, 0.43), 0.014, 10)
        # Rear upright
        add_cylinder_between(bm_arms, (sign * 0.71, REAR_Y, 0.22), (sign * 0.69, REAR_Y, 0.48), 0.026, 10)
        # Rear damper + coil spring
        rs0 = Vector((sign * 0.57, REAR_Y - 0.10, 0.25))
        rs1 = Vector((sign * 0.51, REAR_Y - 0.09, 0.64))
        add_cylinder_between(bm_arms, rs0, rs1, 0.022, 12)
        for k in range(6):
            t = 0.18 + k * 0.09
            p = rs0.lerp(rs1, t)
            q = (rs1 - rs0).normalized().to_track_quat('Z', 'Y')
            mat_ring = Matrix.Translation(p) @ q.to_matrix().to_4x4()
            bmesh.ops.create_cone(bm_springs, cap_ends=False, segments=14, radius1=0.050, radius2=0.050, depth=0.015, matrix=mat_ring)

    # Steering rack housing & front/rear sway bars
    add_cylinder_between(bm_arms, (-0.34, FRONT_Y + 0.13, 0.28), (0.34, FRONT_Y + 0.13, 0.28), 0.024, 12)
    add_cylinder_between(bm_arms, (-0.52, FRONT_Y - 0.18, 0.24), (0.52, FRONT_Y - 0.18, 0.24), 0.014, 10)
    add_cylinder_between(bm_arms, (-0.50, REAR_Y - 0.18, 0.26), (0.50, REAR_Y - 0.18, 0.26), 0.013, 10)

    make_mesh_obj("Fahrwerk_Alu_Lenker", bm_arms, grp_fahrwerk, col, mat=mat_alu)
    make_mesh_obj("Fahrwerk_Schraubenfedern", bm_springs, grp_fahrwerk, col, mat=mat_spring)


# ==============================================================================
# 3. HIGH-VOLTAGE BATTERY PACK (4x 2170 Modules + Penthouse + 400V HV Cables)
# ==============================================================================
def build_hv_battery(grp_bat, col, mats):
    # First adapt imported Tesla Batterie Pack V2 from STAGING_Battery_Raw
    bat_raw_root = bpy.data.objects.get("Sketchfab_model.001")
    shell_meshes = []
    bolt_meshes = []
    penthouse_meshes = []

    if bat_raw_root:
        # Raw battery pack spans X[-1.09, 1.16] (2.25m), Y[-0.85, 0.42] (1.27m), Z[0, 0.18]
        # Rotate -90 deg around Z so -X (penthouse side!) maps to +Y (rear seat!)
        # Scale to fit Model 3 underfloor cavity: length ~2.08m (Y[-1.04, 1.04]), width ~1.36m (X[-0.68, 0.68])
        rot = Matrix.Rotation(-math.pi / 2.0, 4, 'Z')
        # Raw X width = 2.25 -> scale to 2.06m (0.915); Raw Y = 1.27 -> scale to 1.38m (1.087)
        # After rot(-90), raw X becomes -Y, raw Y becomes +X
        def walk(o):
            if o.type == 'MESH':
                mw = o.matrix_world.copy()
                if o.data.users > 1:
                    o.data = o.data.copy()
                o.parent = None
                o.matrix_parent_inverse.identity()
                o.data.transform(mw)
                o.matrix_world = Matrix.Identity(4)
                # Center raw pack: raw X center = +0.032, raw Y center = -0.217, raw Z min = 0
                c_shift = Matrix.Translation((-0.032, 0.217, 0.0))
                scale_m = Matrix.Diagonal((0.915, 1.085, 1.0, 1.0))
                # Target Z bottom = 0.145m, Y center = +0.02m
                place_m = Matrix.Translation((0.0, 0.02, 0.145))
                o.data.transform(place_m @ rot @ scale_m @ c_shift)
                o.data.update()
                if ".031_" in o.name or ".033_" in o.name or ".001_" in o.name or ".002_" in o.name:
                    penthouse_meshes.append(o)
                elif ".032_" in o.name:
                    shell_meshes.append(o)
                else:
                    bolt_meshes.append(o)
            for c in list(o.children):
                walk(c)
        walk(bat_raw_root)

        # Clean up raw battery empties
        def rm_emp(o):
            for c in list(o.children): rm_emp(c)
            if o.type == 'EMPTY': bpy.data.objects.remove(o, do_unlink=True)
        rm_emp(bat_raw_root)

    # Create Batterie_Deckel child empty for separable lid + penthouse cover
    deckel_emp = bpy.data.objects.new("Batterie_Deckel", None)
    deckel_emp.empty_display_type = 'PLAIN_AXES'
    deckel_emp.empty_display_size = 0.12
    link_to_group(deckel_emp, grp_bat, col)
    deckel_emp.location = Vector((0.0, 0.0, 0.255))

    # Build clean stamped upper cover (Batterie_Deckel_Blech) under Batterie_Deckel
    bm_lid = bmesh.new()
    # Main flat stamped aluminum lid covering the 4 module bays
    add_box(bm_lid, (0.0, -0.14, 0.004), (1.30, 1.66, 0.008))
    # Stiffening ribs stamped into lid
    for ry in range(-7, 6):
        add_box(bm_lid, (0.0, ry * 0.12, 0.010), (1.16, 0.032, 0.006))
    make_mesh_obj("Batterie_Deckel_Blech", bm_lid, deckel_emp, col, mat=mats["alu_stamped"], smooth=False)

    # Put imported Penthouse cover (.031/.033) under Batterie_Deckel so lifting Deckel exposes BMS/contactors!
    for o in penthouse_meshes:
        o.data.materials.clear()
        if ".001_" in o.name or ".002_" in o.name:
            o.data.materials.append(mats["hv_orange"])
        else:
            o.data.materials.append(mats["alu_stamped"])
        mw = o.matrix_world.copy()
        link_to_group(o, deckel_emp, col)
        o.matrix_world = mw

    # Split main battery shell (.032): keep side frame + bottom tray in GRP_HV_Batterie, delete top flat lid faces
    for o in shell_meshes:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        del_faces = []
        for f in bm.faces:
            c = f.calc_center_median()
            # Cut open the top central window so the 4 2170 cell modules inside are fully exposed when Deckel lifts!
            if c.z > 0.222 and -0.63 <= c.x <= 0.63 and -0.94 <= c.y <= 0.66:
                del_faces.append(f)
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context='FACES')
        bm.to_mesh(o.data)
        bm.free()
        o.data.materials.clear()
        o.data.materials.append(mats["battery_case"])
        link_to_group(o, grp_bat, col)

    # Merge all 100+ tiny bolts into ONE clean perimeter bolt mesh to keep scene graph ultra-clean
    if bolt_meshes:
        bm_bolts = bmesh.new()
        for bo in bolt_meshes:
            bm_bolts.from_mesh(bo.data)
            bpy.data.objects.remove(bo, do_unlink=True)
        make_mesh_obj("Batterie_Schraubenkranz", bm_bolts, grp_bat, col, mat=mats["steel_dark"], smooth=False)

    # --- Aluminum Lower Skid Plate / Underbody Armor ---
    bm_skid = bmesh.new()
    add_box(bm_skid, (0.0, 0.0, 0.143), (1.32, 1.98, 0.007))
    for rx in (-0.48, -0.16, 0.16, 0.48):
        add_box(bm_skid, (rx, 0.0, 0.139), (0.04, 1.88, 0.005))
    make_mesh_obj("Batterie_Unterfahrschutz", bm_skid, grp_bat, col, mat=mats["alu_cast"], smooth=False)

    # --- 4 Longitudinal 2170 Cylindrical Cell Modules ---
    module_specs = [
        # (name, x_center, y_start, y_end, cols_x, rows_y)
        ("Batterie_Modul_1_L_Aussen", +0.47, -0.84, +0.54, 5, 28),
        ("Batterie_Modul_2_L_Innen",  +0.16, -0.92, +0.54, 6, 30),
        ("Batterie_Modul_3_R_Innen",  -0.16, -0.92, +0.54, 6, 30),
        ("Batterie_Modul_4_R_Aussen", -0.47, -0.84, +0.54, 5, 28),
    ]
    z_bot = 0.156
    z_top = 0.226
    for mname, xc, y0, y1, nx, ny in module_specs:
        bm_frame = bmesh.new()
        bm_cells = bmesh.new()
        bm_bus = bmesh.new()
        mod_w = nx * 0.025 + 0.036
        mod_l = y1 - y0
        yc = (y0 + y1) * 0.5
        # Aluminum module end-plates & side rails + top plastic carrier strips
        add_box(bm_frame, (xc, y0 - 0.008, (z_bot + z_top) * 0.5), (mod_w, 0.014, z_top - z_bot))
        add_box(bm_frame, (xc, y1 + 0.008, (z_bot + z_top) * 0.5), (mod_w, 0.014, z_top - z_bot))
        add_box(bm_frame, (xc - mod_w * 0.5 + 0.006, yc, (z_bot + z_top) * 0.5), (0.010, mod_l, z_top - z_bot))
        add_box(bm_frame, (xc + mod_w * 0.5 - 0.006, yc, (z_bot + z_top) * 0.5), (0.010, mod_l, z_top - z_bot))
        # Cooling ribbon channels & copper busbars
        for ix in range(nx):
            cx_pos = xc - (nx - 1) * 0.0125 + ix * 0.025
            add_box(bm_bus, (cx_pos, yc, z_top + 0.002), (0.008, mod_l - 0.02, 0.003))
            if ix < nx - 1:
                # Cooling tube ribbon between cell columns
                add_box(bm_frame, (cx_pos + 0.0125, yc, (z_bot + z_top) * 0.5), (0.003, mod_l - 0.01, z_top - z_bot - 0.008))
            for iy in range(ny):
                cy_pos = y0 + 0.025 + iy * ((mod_l - 0.05) / max(1, ny - 1))
                # Low-poly 8-sided 2170 cell (21mm diameter -> r=0.0105m, 70mm tall)
                mat_c = Matrix.Translation((cx_pos, cy_pos, (z_bot + z_top) * 0.5))
                bmesh.ops.create_cone(
                    bm_cells, cap_ends=True, cap_tris=False, segments=8,
                    radius1=0.0102, radius2=0.0102, depth=0.068, matrix=mat_c
                )
        make_mesh_obj(mname + "_Rahmen", bm_frame, grp_bat, col, mat=mats["alu_brushed"], smooth=False)
        make_mesh_obj(mname + "_2170Zellen", bm_cells, grp_bat, col, mat=mats["cell_2170"], smooth=True)
        make_mesh_obj(mname + "_Busbar", bm_bus, grp_bat, col, mat=mats["copper"], smooth=False)

    # --- Front Cooling Manifold & Pipes ---
    bm_cool = bmesh.new()
    add_cylinder_between(bm_cool, (-0.58, -0.97, 0.195), (0.58, -0.97, 0.195), 0.014, 10)
    add_cylinder_between(bm_cool, (-0.58, -1.00, 0.175), (0.58, -1.00, 0.175), 0.014, 10)
    for px in (-0.47, -0.16, 0.16, 0.47):
        add_cylinder_between(bm_cool, (px, -0.97, 0.195), (px, -0.88, 0.195), 0.008, 8)
    make_mesh_obj("Batterie_Kuehlleitungen", bm_cool, grp_bat, col, mat=mats["alu_bright"])

    # --- HV Penthouse Internals (under rear seat hump, Y[+0.62, +0.98], Z[0.23, 0.31]) ---
    bm_pcb = bmesh.new()
    add_box(bm_pcb, (-0.22, 0.78, 0.255), (0.34, 0.24, 0.008))  # BMS Control PCB
    make_mesh_obj("HV_Penthouse_BMS_Platine", bm_pcb, grp_bat, col, mat=mats["pcb_green"], smooth=False)

    bm_pent = bmesh.new()
    # Onboard Charger (OBC) finned aluminum block
    add_box(bm_pent, (0.24, 0.78, 0.265), (0.30, 0.24, 0.055))
    for f in range(6):
        add_box(bm_pent, (0.12 + f * 0.048, 0.78, 0.296), (0.012, 0.22, 0.012))
    # DC-DC Converter
    add_box(bm_pent, (0.0, 0.68, 0.255), (0.14, 0.12, 0.042))
    # Two Main HV Contactors + Pyrofuse
    add_cylinder_between(bm_pent, (-0.06, 0.85, 0.235), (-0.06, 0.85, 0.295), 0.032, 12)
    add_cylinder_between(bm_pent, (0.03, 0.85, 0.235), (0.03, 0.85, 0.295), 0.032, 12)
    add_box(bm_pent, (-0.18, 0.84, 0.270), (0.08, 0.04, 0.025))
    make_mesh_obj("HV_Penthouse_Elektronik", bm_pent, grp_bat, col, mat=mats["alu_cast"], smooth=False)

    # --- 400V Safety-Orange HV Cables ---
    # 1. Rear HV feed from Penthouse to RWD Inverter
    build_curve_tube(
        "HV_Kabel_400V_Heck_Plus",
        [(0.14, 0.94, 0.265), (0.14, 1.08, 0.270), (0.10, 1.18, 0.340), (0.06, 1.24, 0.425)],
        0.013, mats["hv_orange"], grp_bat, col
    )
    build_curve_tube(
        "HV_Kabel_400V_Heck_Minus",
        [(0.19, 0.94, 0.265), (0.19, 1.08, 0.270), (0.14, 1.18, 0.340), (0.10, 1.24, 0.425)],
        0.013, mats["hv_orange"], grp_bat, col
    )
    # 2. Front HV feed from Battery forward along center spine to PTC Heater & A/C Compressor
    build_curve_tube(
        "HV_Kabel_400V_Front_PTC",
        [(0.02, 0.64, 0.252), (0.0, 0.25, 0.250), (0.0, -0.45, 0.250), (-0.04, -0.96, 0.255), (-0.16, -1.24, 0.320), (-0.22, -1.38, 0.350)],
        0.011, mats["hv_orange"], grp_bat, col
    )


# ==============================================================================
# 4. REAR-WHEEL-DRIVE POWERTRAIN (IPM-SynRM + SiC Inverter + Gearbox + Half-Shafts)
# ==============================================================================
def build_rwd_drive_unit(grp_rwd, col, mats):
    # Centered around rear axle Y = REAR_Y (1.2954), Z = WHEEL_Z (0.3340)
    # NOTE: Strictly RWD only - NO front motor!
    bm_sub = bmesh.new()
    # Cast Aluminum Rear Subframe Cradle
    add_box(bm_sub, (0.0, REAR_Y - 0.24, 0.28), (0.86, 0.07, 0.06))
    add_box(bm_sub, (0.0, REAR_Y + 0.24, 0.28), (0.86, 0.07, 0.06))
    add_box(bm_sub, (-0.42, REAR_Y, 0.28), (0.07, 0.52, 0.07))
    add_box(bm_sub, (+0.42, REAR_Y, 0.28), (0.07, 0.52, 0.07))
    make_mesh_obj("Antrieb_Hilfsrahmen_Hinten", bm_sub, grp_rwd, col, mat=mats["alu_cast"], smooth=False)

    # IPM-SynRM Electric Motor Housing with Radial Cooling Fins
    bm_mot = bmesh.new()
    mx0, mx1 = -0.26, +0.08
    my = REAR_Y + 0.03
    mz = WHEEL_Z + 0.01
    add_cylinder_between(bm_mot, (mx0, my, mz), (mx1, my, mz), 0.128, segs=24)
    # End bells
    add_cylinder_between(bm_mot, (mx0 - 0.035, my, mz), (mx0, my, mz), 0.112, segs=24)
    # 14 radial cooling fins
    for i in range(14):
        fx = mx0 + 0.02 + i * 0.022
        add_cylinder_between(bm_mot, (fx, my, mz), (fx + 0.008, my, mz), 0.140, segs=24)
    # 1-Speed Reduction Gearbox & Differential Case (offset +X)
    add_cylinder_between(bm_mot, (+0.08, my, mz), (+0.24, my, mz), 0.138, segs=22)
    add_cylinder_between(bm_mot, (+0.12, REAR_Y, WHEEL_Z), (+0.29, REAR_Y, WHEEL_Z), 0.118, segs=20)
    make_mesh_obj("Antrieb_IPM_Motor_Getriebe", bm_mot, grp_rwd, col, mat=mats["alu_bright"])

    # Integrated SiC Inverter atop Motor
    bm_inv = bmesh.new()
    add_box(bm_inv, (-0.04, REAR_Y - 0.02, mz + 0.135), (0.34, 0.22, 0.095))
    # Ribbed top cover
    for rx in range(-5, 6):
        add_box(bm_inv, (-0.04 + rx * 0.028, REAR_Y - 0.02, mz + 0.186), (0.010, 0.19, 0.010))
    make_mesh_obj("Antrieb_SiC_Inverter", bm_inv, grp_rwd, col, mat=mats["alu_cast"], smooth=False)

    # Inverter HV Orange Plug Block
    bm_plug = bmesh.new()
    add_cylinder_between(bm_plug, (+0.06, REAR_Y - 0.13, mz + 0.12), (+0.06, REAR_Y - 0.06, mz + 0.12), 0.018, 10)
    add_cylinder_between(bm_plug, (+0.10, REAR_Y - 0.13, mz + 0.12), (+0.10, REAR_Y - 0.06, mz + 0.12), 0.018, 10)
    make_mesh_obj("Antrieb_HV_Anschluss", bm_plug, grp_rwd, col, mat=mats["hv_orange"])

    # Left & Right Half-Shafts + Rubber CV Boots to Rear Hubs
    bm_shafts = bmesh.new()
    bm_boots = bmesh.new()
    # Left shaft (+X)
    add_cylinder_between(bm_shafts, (+0.28, REAR_Y, WHEEL_Z), (+0.74, REAR_Y, WHEEL_Z), 0.018, 12)
    add_cylinder_between(bm_boots, (+0.28, REAR_Y, WHEEL_Z), (+0.36, REAR_Y, WHEEL_Z), 0.042, 14)
    add_cylinder_between(bm_boots, (+0.65, REAR_Y, WHEEL_Z), (+0.73, REAR_Y, WHEEL_Z), 0.042, 14)
    # Right shaft (-X)
    add_cylinder_between(bm_shafts, (-0.24, REAR_Y, WHEEL_Z), (-0.74, REAR_Y, WHEEL_Z), 0.018, 12)
    add_cylinder_between(bm_boots, (-0.24, REAR_Y, WHEEL_Z), (-0.32, REAR_Y, WHEEL_Z), 0.042, 14)
    add_cylinder_between(bm_boots, (-0.65, REAR_Y, WHEEL_Z), (-0.73, REAR_Y, WHEEL_Z), 0.042, 14)
    make_mesh_obj("Antrieb_Antriebswellen", bm_shafts, grp_rwd, col, mat=mats["steel_dark"])
    make_mesh_obj("Antrieb_Achsmanschetten", bm_boots, grp_rwd, col, mat=mats["rubber_dark"])


# ==============================================================================
# 5. FRUNK TUB & 2020 THERMAL MANAGEMENT (Superbottle, PTC Heater, 12V, Radiator)
# ==============================================================================
def build_frunk_and_thermal(grp_frunk, col, mats):
    # --- Frunk_Wanne (Closed deep cargo tub) ---
    bm_tub = bmesh.new()
    # Outer tapered walls + floor (open top)
    pts_top = [
        (-0.54, -1.94, 0.72), (+0.54, -1.94, 0.72),
        (+0.58, -1.30, 0.80), (-0.58, -1.30, 0.80),
    ]
    pts_bot = [
        (-0.42, -1.86, 0.50), (+0.42, -1.86, 0.50),
        (+0.46, -1.36, 0.51), (-0.46, -1.36, 0.51),
    ]
    vt = [bm_tub.verts.new(p) for p in pts_top]
    vb = [bm_tub.verts.new(p) for p in pts_bot]
    bm_tub.faces.new(vb)  # floor
    for i in range(4):
        j = (i + 1) % 4
        bm_tub.faces.new((vt[i], vt[j], vb[j], vb[i]))
    # Solidify rim & floor ribs
    bmesh.ops.solidify(bm_tub, geom=bm_tub.faces[:], thickness=0.012)
    for rx in (-0.28, -0.14, 0.0, 0.14, 0.28):
        add_box(bm_tub, (rx, -1.61, 0.512), (0.022, 0.42, 0.008))
    # Top lip flange
    add_box(bm_tub, (0.0, -1.95, 0.725), (1.12, 0.04, 0.018))
    add_box(bm_tub, (0.0, -1.29, 0.805), (1.20, 0.04, 0.018))
    add_box(bm_tub, (-0.56, -1.62, 0.760), (0.04, 0.66, 0.018), rot_euler=(0.12, 0, 0))
    add_box(bm_tub, (+0.56, -1.62, 0.760), (0.04, 0.66, 0.018), rot_euler=(0.12, 0, 0))
    make_mesh_obj("Frunk_Wanne", bm_tub, grp_frunk, col, mat=mats["plastic_dark"], smooth=False)

    # --- Angled Radiator & Condenser Stack + Dual Fans ---
    bm_rad = bmesh.new()
    rad_tilt = (0.48, 0.0, 0.0)
    add_box(bm_rad, (0.0, -2.02, 0.36), (0.88, 0.055, 0.34), rot_euler=rad_tilt)
    add_box(bm_rad, (-0.45, -2.02, 0.36), (0.04, 0.07, 0.35), rot_euler=rad_tilt)
    add_box(bm_rad, (+0.45, -2.02, 0.36), (0.04, 0.07, 0.35), rot_euler=rad_tilt)
    make_mesh_obj("Thermo_Kuehlerpaket", bm_rad, grp_frunk, col, mat=mats["alu_bright"], smooth=False)

    bm_fans = bmesh.new()
    for fx in (-0.21, +0.21):
        fc = Vector((fx, -1.96, 0.38))
        add_cylinder_between(bm_fans, fc - Vector((0, 0.02, 0.01)), fc + Vector((0, 0.02, -0.01)), 0.145, 18)
        for bl in range(6):
            ang = 2.0 * math.pi * bl / 6.0
            add_box(bm_fans, fc + Vector((0.07 * math.cos(ang), 0.01, 0.07 * math.sin(ang))), (0.025, 0.015, 0.11), rot_euler=(0.3, ang, 0))
    make_mesh_obj("Thermo_Doppelluefter", bm_fans, grp_frunk, col, mat=mats["plastic_dark"])

    # --- 2020 Tesla Superbottle (Cylindrical Coolant Reservoir + Pump Pods + Valve) ---
    bm_sb = bmesh.new()
    sb_x, sb_y = +0.28, -1.62
    add_cylinder_between(bm_sb, (sb_x, sb_y, 0.25), (sb_x, sb_y, 0.45), 0.075, 18)
    add_cylinder_between(bm_sb, (sb_x, sb_y, 0.45), (sb_x, sb_y, 0.48), 0.042, 14)  # Valve actuator cap
    # Integrated pump canisters
    add_cylinder_between(bm_sb, (sb_x - 0.07, sb_y - 0.04, 0.26), (sb_x - 0.07, sb_y - 0.04, 0.36), 0.036, 12)
    add_cylinder_between(bm_sb, (sb_x + 0.06, sb_y - 0.05, 0.26), (sb_x + 0.06, sb_y - 0.05, 0.36), 0.036, 12)
    make_mesh_obj("Thermo_Superbottle_2020", bm_sb, grp_frunk, col, mat=mats["plastic_translucent"])

    # Coolant hoses from Superbottle to Radiator & Firewall
    build_curve_tube(
        "Thermo_Kuehlschlauch_1",
        [(sb_x, sb_y - 0.06, 0.34), (sb_x, -1.82, 0.36), (+0.38, -1.96, 0.42)],
        0.013, mats["rubber_dark"], grp_frunk, col
    )
    build_curve_tube(
        "Thermo_Kuehlschlauch_2",
        [(sb_x - 0.05, sb_y + 0.05, 0.30), (+0.12, -1.35, 0.28), (+0.18, -1.06, 0.22)],
        0.013, mats["rubber_dark"], grp_frunk, col
    )

    # --- 2020 PTC High-Voltage Cabin Heater (Pre-Heat-Pump!) ---
    bm_ptc = bmesh.new()
    add_box(bm_ptc, (-0.22, -1.42, 0.34), (0.19, 0.13, 0.09))
    for i in range(6):
        add_box(bm_ptc, (-0.29 + i * 0.028, -1.42, 0.39), (0.008, 0.11, 0.015))
    make_mesh_obj("Thermo_PTC_Heizer_2020", bm_ptc, grp_frunk, col, mat=mats["alu_cast"], smooth=False)

    # --- Electric A/C Compressor ---
    bm_ac = bmesh.new()
    add_cylinder_between(bm_ac, (-0.34, -1.78, 0.28), (-0.34, -1.60, 0.28), 0.062, 16)
    make_mesh_obj("Thermo_Klimakompressor", bm_ac, grp_frunk, col, mat=mats["alu_bright"])

    # --- 12V Lead-Acid Auxiliary Battery ---
    bm_12v = bmesh.new()
    add_box(bm_12v, (+0.01, -1.34, 0.35), (0.21, 0.14, 0.17))
    add_box(bm_12v, (+0.01, -1.34, 0.44), (0.22, 0.025, 0.012))  # hold-down strap
    make_mesh_obj("Thermo_12V_Batterie", bm_12v, grp_frunk, col, mat=mats["plastic_dark"], smooth=False)
    bm_pol = bmesh.new()
    add_cylinder_between(bm_pol, (+0.08, -1.31, 0.435), (+0.08, -1.31, 0.458), 0.012, 10)  # + pole
    make_mesh_obj("Thermo_12V_Pluspol", bm_pol, grp_frunk, col, mat=mats["red_terminal"])


# ==============================================================================
# 6. BODY-IN-WHITE STRUCTURE & SEALED 2020 INTERIOR
# ==============================================================================
def build_biw_and_interior(grp_struct, grp_int, col, mats):
    # --- Body-in-White Structural Rails, Crash Beams, Firewall, Trunk Tub & Wheel Arches ---
    bm_biw = bmesh.new()
    # Front crash beam + crush cans + front rails (tucked cleanly inside front bumper skin)
    add_box(bm_biw, (0.0, -2.06, 0.42), (1.06, 0.06, 0.09))
    for sx in (-0.46, +0.46):
        add_box(bm_biw, (sx, -1.88, 0.42), (0.07, 0.32, 0.08))
        add_box(bm_biw, (sx, -1.46, 0.39), (0.08, 0.64, 0.10))
    # Rear crash beam + rear rails (tucked cleanly inside rear bumper skin)
    add_box(bm_biw, (0.0, +2.04, 0.45), (1.04, 0.06, 0.08))
    for sx in (-0.47, +0.47):
        add_box(bm_biw, (sx, +1.72, 0.45), (0.08, 0.64, 0.09))
    # Side rocker structural beams (left + right)
    for sx in (-0.75, +0.75):
        add_box(bm_biw, (sx, 0.0, 0.24), (0.09, 2.28, 0.12))
    # Front firewall bulkhead
    add_box(bm_biw, (0.0, -1.08, 0.56), (1.46, 0.04, 0.56))
    # Sealed rear trunk floor tub + walls (so opening trunk shows clean lined space)
    add_box(bm_biw, (0.0, +1.72, 0.48), (1.06, 0.74, 0.02))
    add_box(bm_biw, (-0.54, +1.72, 0.62), (0.02, 0.74, 0.28))
    add_box(bm_biw, (+0.54, +1.72, 0.62), (0.02, 0.74, 0.28))
    add_box(bm_biw, (0.0, +2.08, 0.60), (1.08, 0.02, 0.24))
    make_mesh_obj("Struktur_Rohkarosserie_BIW", bm_biw, grp_struct, col, mat=mats["steel_biw"], smooth=False)

    # Wheel well liners (4 arches) so no gaps appear around tires
    bm_lin = bmesh.new()
    for wx in (-0.76, +0.76):
        for wy in (FRONT_Y, REAR_Y):
            for s in range(10):
                a = math.pi * (0.08 + 0.84 * s / 9.0)
                cy = wy - 0.375 * math.cos(a)
                cz = WHEEL_Z + 0.375 * math.sin(a)
                add_box(bm_lin, (wx, cy, cz), (0.22, 0.11, 0.02), rot_euler=(a - math.pi * 0.5, 0, 0))
    make_mesh_obj("Struktur_Innenradhaeuser", bm_lin, grp_struct, col, mat=mats["plastic_dark"], smooth=False)

    # --- 100% Sealed 2020 Cabin Floorpan & Carpet (Eliminates all see-through floor gaps) ---
    bm_floor = bmesh.new()
    add_box(bm_floor, (0.0, -0.04, 0.315), (1.46, 2.04, 0.025))
    # Rear under-seat bulkhead step over HV Penthouse
    add_box(bm_floor, (0.0, +0.82, 0.39), (1.42, 0.44, 0.14))
    make_mesh_obj("Interieur_Bodenwanne_Geschlossen", bm_floor, grp_int, col, mat=mats["carpet_dark"], smooth=False)

    # --- 100% Sealed 2020 Center Console (No holes!) ---
    bm_con = bmesh.new()
    # Main solid lower body down to floor (Z=0.31 -> 0.72)
    add_box(bm_con, (0.0, -0.18, 0.51), (0.31, 1.06, 0.39))
    # Angled upper front console lid + dual 2020 piano-black doors
    add_box(bm_con, (0.0, -0.52, 0.67), (0.29, 0.36, 0.05), rot_euler=(0.35, 0, 0))
    # Dual cupholders recess block + padded rear armrest
    add_box(bm_con, (0.0, +0.20, 0.73), (0.27, 0.34, 0.07))
    make_mesh_obj("Interieur_Mittelkonsole_2020", bm_con, grp_int, col, mat=mats["interior_dark"], smooth=False)

    bm_piano = bmesh.new()
    # 2020 Signature glossy console sliding/hinged lids
    add_box(bm_piano, (0.0, -0.58, 0.695), (0.24, 0.18, 0.016), rot_euler=(0.42, 0, 0))
    add_box(bm_piano, (0.0, -0.35, 0.715), (0.24, 0.24, 0.016), rot_euler=(0.06, 0, 0))
    # Cupholder chrome rings
    add_cylinder_between(bm_piano, (0.058, -0.06, 0.710), (0.058, -0.06, 0.722), 0.042, 16)
    add_cylinder_between(bm_piano, (-0.058, -0.06, 0.710), (-0.058, -0.06, 0.722), 0.042, 16)
    make_mesh_obj("Interieur_Mittelkonsole_Deckel", bm_piano, grp_int, col, mat=mats["piano_black"], smooth=False)

    # --- Continuous Open-Pore Wood Dash Trim (2020 Standard Feature) ---
    bm_wood = bmesh.new()
    # Spans across dash in front of driver & passenger (no instrument cluster!)
    add_box(bm_wood, (0.0, -0.71, 0.845), (1.34, 0.065, 0.048), rot_euler=(-0.10, 0, 0))
    # UV unwrap box cleanly along X so wood grain runs horizontally
    uv_layer = bm_wood.loops.layers.uv.verify()
    for f in bm_wood.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = ((co.x + 0.68) / 1.36, (co.z - 0.80) * 8.0 + (co.y + 0.75) * 4.0)
    make_mesh_obj("Interieur_Holz_Dekorleiste", bm_wood, grp_int, col, mat=mats["wood_trim"], smooth=False)

    # --- Dual Steering Column Stalks (Driver side +X, Y ~ -0.56, Z ~ 0.82) ---
    bm_stalks = bmesh.new()
    # Left turn signal stalk (+X side of column)
    add_cylinder_between(bm_stalks, (+0.45, -0.56, 0.82), (+0.56, -0.56, 0.835), 0.008, 10)
    # Right drive selector stalk (-X side of column -> PRND)
    add_cylinder_between(bm_stalks, (+0.39, -0.56, 0.82), (+0.28, -0.56, 0.835), 0.008, 10)
    make_mesh_obj("Interieur_Lenkstockhebel", bm_stalks, grp_int, col, mat=mats["interior_dark"])

    # --- Pedals (Brake + Accelerator + Dead Pedal, Driver side +X) ---
    bm_ped = bmesh.new()
    add_box(bm_ped, (+0.42, -0.84, 0.44), (0.095, 0.015, 0.065), rot_euler=(-0.45, 0, 0))  # Brake
    add_box(bm_ped, (+0.29, -0.86, 0.43), (0.048, 0.015, 0.130), rot_euler=(-0.55, 0, 0))  # Accelerator
    add_box(bm_ped, (+0.57, -0.87, 0.42), (0.065, 0.018, 0.160), rot_euler=(-0.60, 0, 0))  # Dead pedal
    make_mesh_obj("Interieur_Pedalerie", bm_ped, grp_int, col, mat=mats["alu_brushed"], smooth=False)

    # Remove stray red strip satin_red_satin_red.0_0 if it sits awkwardly on console/carpet
    sr = bpy.data.objects.get("satin_red_satin_red.0_0")
    if sr:
        bpy.data.objects.remove(sr, do_unlink=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=STEP1_BLEND)
    scene = bpy.context.scene
    scene.blendermcp_use_polyhaven = True
    scene.blendermcp_use_sketchfab = True
    scene.blendermcp_use_polypizza = True

    col = bpy.data.collections.get("Tesla_Model_3_2020")
    if not col:
        raise RuntimeError("Collection Tesla_Model_3_2020 missing!")

    mats = {
        "tire": ensure_mat("MAT_Tire", (0.045, 0.047, 0.050, 1.0), metallic=0.0, roughness=0.78),
        "rim": ensure_mat("MAT_Rim", (0.18, 0.20, 0.23, 1.0), metallic=0.80, roughness=0.28),
        "rim_dark": ensure_mat("MAT_Rim_Dark", (0.09, 0.10, 0.11, 1.0), metallic=0.65, roughness=0.40),
        "chrome": ensure_mat("MAT_Chrome", (0.92, 0.93, 0.95, 1.0), metallic=1.0, roughness=0.06),
        "disc": ensure_mat("MAT_Brake_Disc", (0.58, 0.60, 0.63, 1.0), metallic=0.92, roughness=0.28),
        "caliper": ensure_mat("MAT_Caliper_Std", (0.55, 0.58, 0.61, 1.0), metallic=0.82, roughness=0.34),
        "alu_cast": ensure_mat("MAT_Alu_Cast", (0.48, 0.50, 0.53, 1.0), metallic=0.85, roughness=0.42),
        "alu_bright": ensure_mat("MAT_Alu_Bright", (0.72, 0.75, 0.78, 1.0), metallic=0.90, roughness=0.26),
        "alu_brushed": ensure_mat("MAT_Alu_Brushed", (0.64, 0.67, 0.70, 1.0), metallic=0.88, roughness=0.32),
        "alu_stamped": ensure_mat("MAT_Alu_Stamped", (0.54, 0.57, 0.60, 1.0), metallic=0.84, roughness=0.36),
        "battery_case": ensure_mat("MAT_Battery_Case", (0.16, 0.18, 0.20, 1.0), metallic=0.65, roughness=0.45),
        "cell_2170": ensure_mat("MAT_Cell_2170", (0.04, 0.34, 0.50, 1.0), metallic=0.35, roughness=0.28),
        "copper": ensure_mat("MAT_Copper_Busbar", (0.85, 0.45, 0.22, 1.0), metallic=0.95, roughness=0.22),
        "pcb_green": ensure_mat("MAT_PCB_Green", (0.04, 0.26, 0.12, 1.0), metallic=0.10, roughness=0.45),
        "hv_orange": ensure_mat("MAT_HV_Orange", (1.0, 0.28, 0.0, 1.0), metallic=0.05, roughness=0.36, emission=(1.0, 0.26, 0.0, 1.0)),
        "steel_dark": ensure_mat("MAT_Steel_Dark", (0.14, 0.15, 0.17, 1.0), metallic=0.80, roughness=0.42),
        "steel_biw": ensure_mat("MAT_Steel_BIW", (0.28, 0.31, 0.35, 1.0), metallic=0.75, roughness=0.44),
        "spring": ensure_mat("MAT_Spring_Coil", (0.08, 0.09, 0.10, 1.0), metallic=0.40, roughness=0.38),
        "rubber_dark": ensure_mat("MAT_Rubber_Dark", (0.05, 0.05, 0.055, 1.0), metallic=0.0, roughness=0.82),
        "plastic_dark": ensure_mat("MAT_Plastic_Dark", (0.06, 0.065, 0.07, 1.0), metallic=0.0, roughness=0.62),
        "plastic_translucent": ensure_mat("MAT_Superbottle", (0.76, 0.78, 0.80, 1.0), metallic=0.0, roughness=0.38),
        "red_terminal": ensure_mat("MAT_Terminal_Red", (0.78, 0.05, 0.04, 1.0), metallic=0.0, roughness=0.40),
        "carpet_dark": ensure_mat("MAT_Carpet_Dark", (0.045, 0.048, 0.052, 1.0), metallic=0.0, roughness=0.92),
        "interior_dark": ensure_mat("MAT_Interior_Dark", (0.08, 0.085, 0.095, 1.0), metallic=0.0, roughness=0.55),
        "piano_black": ensure_mat("MAT_Console_Piano", (0.025, 0.027, 0.030, 1.0), metallic=0.05, roughness=0.14),
        "wood_trim": ensure_mat("MAT_Wood_Trim", (0.26, 0.15, 0.08, 1.0), metallic=0.0, roughness=0.62),
    }

    grp_raeder = bpy.data.objects["GRP_Raeder"]
    grp_bremsen = bpy.data.objects["GRP_Bremsen"]
    grp_fahrwerk = bpy.data.objects["GRP_Fahrwerk"]
    grp_bat = bpy.data.objects["GRP_HV_Batterie"]
    grp_rwd = bpy.data.objects["GRP_Antrieb_RWD"]
    grp_frunk = bpy.data.objects["GRP_Frunk_Thermomanagement"]
    grp_struct = bpy.data.objects["GRP_Karosserie_Struktur"]
    grp_int = bpy.data.objects["GRP_Interieur"]

    build_18_aero_wheels(grp_raeder, col, mats["tire"], mats["rim"], mats["rim_dark"], mats["chrome"])
    build_brakes(grp_bremsen, col, mats["disc"], mats["alu_cast"], mats["caliper"])
    build_suspension(grp_fahrwerk, col, mats["alu_cast"], mats["spring"], mats["rubber_dark"])
    build_hv_battery(grp_bat, col, mats)
    build_rwd_drive_unit(grp_rwd, col, mats)
    build_frunk_and_thermal(grp_frunk, col, mats)
    build_biw_and_interior(grp_struct, grp_int, col, mats)

    # Remove STAGING_Battery_Raw collection if empty
    stag = bpy.data.collections.get("STAGING_Battery_Raw")
    if stag and len(stag.objects) == 0:
        bpy.data.collections.remove(stag)

    bpy.ops.wm.save_as_mainfile(filepath=STEP2_BLEND)
    print("Step 2 completed and saved to", STEP2_BLEND)
    print("Total meshes:", sum(1 for o in bpy.data.objects if o.type == 'MESH'),
          "Total polys:", sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH'))


if __name__ == "__main__":
    main()
