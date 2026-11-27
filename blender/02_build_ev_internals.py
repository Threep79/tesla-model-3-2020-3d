"""
02_build_ev_internals.py
Builds authentic, zero-clipping 2020 Tesla Model 3 SR components:
  - 18" Aero Wheels with bright satin-silver Tesla 'T' center emblem & seamless wheel liners
  - Ventilated brake discs & standard grey calipers
  - Double-wishbone front & multi-link rear suspension
  - Underfloor HV Battery (anodized aluminum case & lid, 4x 2170 modules, Penthouse, 400V cables)
  - RWD IPM-SynRM Motor + SiC Inverter + Gearbox + Half-shafts
  - 100% sealed Frunk shroud & deep storage tub (no side/front see-through!) + 2020 Thermal Management
  - 100% sealed carpeted Trunk tub (no wall, no gaps!) + recessed European CCS2/Type-2 Charge Socket
  - Flush dark-charcoal vertically ribbed steering scroll wheels (NO floating T, NO silver bubbles, NO extra pedals, NO windshield block!)
"""

import math
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler


STEP1_BLEND = r"c:\Projekte\Tesla Model 3\blender\tesla_step1_split.blend"
STEP2_BLEND = r"c:\Projekte\Tesla Model 3\blender\tesla_step2_internals.blend"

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
        bsdf.inputs["Emission Strength"].default_value = 0.16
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
    v0 = Vector(p0); v1 = Vector(p1)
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
# 1. AUTHENTIC 2020 18" AERO WHEELS WITH BRIGHT SATIN-SILVER TESLA 'T'
# ==============================================================================
def build_18_aero_wheels(grp_raeder, col, mat_tire, mat_rim, mat_rim_dark, mat_cap_black, mat_logo_silver):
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
        bpy.context.view_layer.update()

        # Tire (235/45 R18)
        bm_tire = bmesh.new()
        r_bead, r_mid, r_out = 0.233, 0.288, WHEEL_RADIUS
        hw = WHEEL_WIDTH * 0.5
        profile = [
            (-hw * 0.88, r_bead), (-hw * 1.00, r_mid), (-hw * 0.94, r_out - 0.011),
            (-hw * 0.78, r_out), (-hw * 0.42, r_out), (-hw * 0.38, r_out - 0.005),
            (-hw * 0.34, r_out), (-hw * 0.04, r_out), (0.0, r_out - 0.005),
            (hw * 0.04, r_out), (hw * 0.34, r_out), (hw * 0.38, r_out - 0.005),
            (hw * 0.42, r_out), (hw * 0.78, r_out), (hw * 0.94, r_out - 0.011),
            (hw * 1.00, r_mid), (hw * 0.88, r_bead),
        ]
        segs = 48
        rings = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            ca, sa = math.cos(ang), math.sin(ang)
            rings.append([bm_tire.verts.new((px, pr * ca, pr * sa)) for px, pr in profile])
        for s in range(segs):
            r0 = rings[s]; r1 = rings[(s + 1) % segs]
            for i in range(len(profile)):
                bm_tire.faces.new((r0[i], r0[(i + 1) % len(profile)], r1[(i + 1) % len(profile)], r1[i]))
        make_mesh_obj(wname + "_Reifen", bm_tire, w_emp, col, mat=mat_tire)

        # Inner 18" Alloy Barrel + Dark Backing Plate
        bm_barrel = bmesh.new()
        r_barrel_in, r_barrel_out = 0.214, 0.237
        b_hw = hw * 0.86
        b_prof = [(-b_hw, r_barrel_in), (-b_hw, r_barrel_out), (b_hw, r_barrel_out), (b_hw, r_barrel_in)]
        b_rings = []
        for s in range(40):
            ang = 2.0 * math.pi * s / 40
            ca, sa = math.cos(ang), math.sin(ang)
            b_rings.append([bm_barrel.verts.new((px, pr * ca, pr * sa)) for px, pr in b_prof])
        for s in range(40):
            r0 = b_rings[s]; r1 = b_rings[(s + 1) % 40]
            for i in range(4):
                bm_barrel.faces.new((r0[i], r0[(i + 1) % 4], r1[(i + 1) % 4], r1[i]))
        add_cylinder_between(bm_barrel, (0.042 * side_sign, 0, 0), (0.068 * side_sign, 0, 0), 0.218, segs=36)
        make_mesh_obj(wname + "_Felgenbett", bm_barrel, w_emp, col, mat=mat_rim_dark)

        # 2020 18" Aero Wheel Cover (5 Wide Wedge Blades + 5 Narrow Recessed Vents)
        bm_aero = bmesh.new()
        ox = side_sign * (hw * 0.88)

        ring_segs = 60
        ring_prof = [
            (ox - side_sign * 0.015, 0.216), (ox + side_sign * 0.002, 0.236),
            (ox + side_sign * 0.009, 0.232), (ox + side_sign * 0.006, 0.216),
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

        hub_prof = [
            (ox + side_sign * 0.012, 0.032), (ox + side_sign * 0.016, 0.035),
            (ox + side_sign * 0.018, 0.056), (ox + side_sign * 0.014, 0.078),
            (ox + side_sign * 0.008, 0.092), (ox - side_sign * 0.014, 0.092),
            (ox - side_sign * 0.014, 0.032),
        ]
        h_rings = []
        for s in range(40):
            ang = 2.0 * math.pi * s / 40
            ca, sa = math.cos(ang), math.sin(ang)
            h_rings.append([bm_aero.verts.new((px, pr * ca, pr * sa)) for px, pr in hub_prof])
        for s in range(40):
            r0 = h_rings[s]; r1 = h_rings[(s + 1) % 40]
            for i in range(len(hub_prof)):
                bm_aero.faces.new((r0[i], r0[(i + 1) % len(hub_prof)], r1[(i + 1) % len(hub_prof)], r1[i]))

        r_steps = [0.080, 0.125, 0.175, 0.219]
        for b in range(5):
            base_ang = 2.0 * math.pi * b / 5.0
            blade_rings = []
            blade_back_rings = []
            for ri, r in enumerate(r_steps):
                t = ri / (len(r_steps) - 1)
                sweep = 0.08 * t * side_sign
                hw_ang = 0.34 + 0.14 * t
                u_vals = [-1.0, -0.55, 0.0, 0.55, 1.0]
                row_front, row_back = [], []
                for u in u_vals:
                    ang = base_ang + sweep + u * hw_ang
                    dome = (1.0 - u * u) * 0.008 + (0.005 * (1.0 - t))
                    edge_drop = -0.004 if abs(u) > 0.9 else 0.0
                    px_f = ox + side_sign * (0.005 + dome + edge_drop)
                    px_b = ox - side_sign * 0.016
                    row_front.append(bm_aero.verts.new((px_f, r * math.cos(ang), r * math.sin(ang))))
                    row_back.append(bm_aero.verts.new((px_b, r * math.cos(ang), r * math.sin(ang))))
                blade_rings.append(row_front)
                blade_back_rings.append(row_back)

            for ri in range(len(r_steps) - 1):
                for ui in range(4):
                    bm_aero.faces.new((blade_rings[ri][ui], blade_rings[ri][ui + 1], blade_rings[ri + 1][ui + 1], blade_rings[ri + 1][ui]))
                    bm_aero.faces.new((blade_back_rings[ri][ui + 1], blade_back_rings[ri][ui], blade_back_rings[ri + 1][ui], blade_back_rings[ri + 1][ui + 1]))
            for ri in range(len(r_steps) - 1):
                bm_aero.faces.new((blade_rings[ri][0], blade_rings[ri + 1][0], blade_back_rings[ri + 1][0], blade_back_rings[ri][0]))
                bm_aero.faces.new((blade_rings[ri + 1][4], blade_rings[ri][4], blade_back_rings[ri][4], blade_back_rings[ri + 1][4]))

        make_mesh_obj(wname + "_AeroCover", bm_aero, w_emp, col, mat=mat_rim, smooth=True)

        # Flat Satin-Black Center Cap Disc + Crisp Proud Bright-Silver Tesla 'T'
        bm_cap = bmesh.new()
        add_cylinder_between(bm_cap, (ox + side_sign * 0.008, 0, 0), (ox + side_sign * 0.0155, 0, 0), 0.032, segs=28)
        make_mesh_obj(wname + "_Nabenkappe", bm_cap, w_emp, col, mat=mat_cap_black)

        bm_badge = bmesh.new()
        bx = ox + side_sign * 0.0178  # cleanly proud of cap outer face (0.0155)
        # Sculpted arched Tesla 'T' top crossbar + inner notch + tapered vertical stem
        add_box(bm_badge, (bx, 0.0, 0.0135), (0.0030, 0.022, 0.0028))
        add_box(bm_badge, (bx, -0.0115, 0.0118), (0.0030, 0.006, 0.0026), rot_euler=(-0.38, 0, 0))
        add_box(bm_badge, (bx, +0.0115, 0.0118), (0.0030, 0.006, 0.0026), rot_euler=(+0.38, 0, 0))
        add_box(bm_badge, (bx, 0.0, 0.0086), (0.0030, 0.022, 0.0024))
        add_box(bm_badge, (bx, 0.0, -0.0038), (0.0030, 0.0052, 0.022))
        make_mesh_obj(wname + "_Logo", bm_badge, w_emp, col, mat=mat_logo_silver, smooth=False)


def build_brakes(grp_bremsen, col, mat_disc, mat_caliper):
    for obj in list(grp_bremsen.children_recursive):
        if obj.type == 'MESH':
            obj.data.materials.clear()
            obj.data.materials.append(mat_caliper)

    disc_specs = [
        ("Bremsscheibe_VL", (0.765, FRONT_Y, WHEEL_Z), 0.165, +1.0),
        ("Bremsscheibe_VR", (-0.765, FRONT_Y, WHEEL_Z), 0.165, -1.0),
        ("Bremsscheibe_HL", (0.765, REAR_Y, WHEEL_Z), 0.158, +1.0),
        ("Bremsscheibe_HR", (-0.765, REAR_Y, WHEEL_Z), 0.158, -1.0),
    ]
    for dname, pos, r_disc, sign in disc_specs:
        bm = bmesh.new()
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
        add_cylinder_between(bm, (-0.015 * sign, 0, 0), (0.028 * sign, 0, 0), r_in + 0.008, segs=24)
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
# 2. SUSPENSION
# ==============================================================================
def build_suspension(grp_fahrwerk, col, mat_alu, mat_spring):
    bm_arms = bmesh.new()
    bm_springs = bmesh.new()

    for sign in (+1.0, -1.0):
        add_cylinder_between(bm_arms, (sign * 0.34, FRONT_Y - 0.14, 0.24), (sign * 0.70, FRONT_Y - 0.01, 0.25), 0.017, 10)
        add_cylinder_between(bm_arms, (sign * 0.36, FRONT_Y + 0.16, 0.24), (sign * 0.70, FRONT_Y + 0.01, 0.25), 0.017, 10)
        add_cylinder_between(bm_arms, (sign * 0.43, FRONT_Y - 0.10, 0.46), (sign * 0.68, FRONT_Y - 0.01, 0.46), 0.013, 10)
        add_cylinder_between(bm_arms, (sign * 0.43, FRONT_Y + 0.11, 0.46), (sign * 0.68, FRONT_Y + 0.01, 0.46), 0.013, 10)
        add_cylinder_between(bm_arms, (sign * 0.70, FRONT_Y, 0.23), (sign * 0.68, FRONT_Y, 0.48), 0.025, 10)
        add_cylinder_between(bm_arms, (sign * 0.69, FRONT_Y, WHEEL_Z), (sign * 0.76, FRONT_Y, WHEEL_Z), 0.035, 12)
        s0 = Vector((sign * 0.63, FRONT_Y + 0.02, 0.28))
        s1 = Vector((sign * 0.56, FRONT_Y + 0.03, 0.59))
        add_cylinder_between(bm_arms, s0, s1, 0.022, 12)
        for k in range(6):
            t = 0.22 + k * 0.095
            p = s0.lerp(s1, t)
            q = (s1 - s0).normalized().to_track_quat('Z', 'Y')
            mat_ring = Matrix.Translation(p) @ q.to_matrix().to_4x4()
            bmesh.ops.create_cone(bm_springs, cap_ends=False, segments=14, radius1=0.045, radius2=0.045, depth=0.013, matrix=mat_ring)
        add_cylinder_between(bm_arms, (sign * 0.30, FRONT_Y + 0.13, 0.27), (sign * 0.68, FRONT_Y + 0.10, 0.28), 0.011, 8)

        add_cylinder_between(bm_arms, (sign * 0.30, REAR_Y - 0.08, 0.24), (sign * 0.71, REAR_Y - 0.02, 0.24), 0.019, 10)
        add_cylinder_between(bm_arms, (sign * 0.30, REAR_Y + 0.15, 0.25), (sign * 0.71, REAR_Y + 0.03, 0.26), 0.017, 10)
        add_cylinder_between(bm_arms, (sign * 0.36, REAR_Y - 0.04, 0.45), (sign * 0.69, REAR_Y - 0.01, 0.46), 0.014, 10)
        add_cylinder_between(bm_arms, (sign * 0.38, REAR_Y + 0.12, 0.42), (sign * 0.69, REAR_Y + 0.04, 0.43), 0.013, 10)
        add_cylinder_between(bm_arms, (sign * 0.71, REAR_Y, 0.22), (sign * 0.69, REAR_Y, 0.48), 0.025, 10)
        rs0 = Vector((sign * 0.57, REAR_Y - 0.10, 0.25))
        rs1 = Vector((sign * 0.52, REAR_Y - 0.09, 0.54))
        add_cylinder_between(bm_arms, rs0, rs1, 0.021, 12)
        for k in range(5):
            t = 0.20 + k * 0.11
            p = rs0.lerp(rs1, t)
            q = (rs1 - rs0).normalized().to_track_quat('Z', 'Y')
            mat_ring = Matrix.Translation(p) @ q.to_matrix().to_4x4()
            bmesh.ops.create_cone(bm_springs, cap_ends=False, segments=14, radius1=0.046, radius2=0.046, depth=0.013, matrix=mat_ring)

    add_cylinder_between(bm_arms, (-0.34, FRONT_Y + 0.13, 0.27), (0.34, FRONT_Y + 0.13, 0.27), 0.023, 12)
    add_cylinder_between(bm_arms, (-0.52, FRONT_Y - 0.18, 0.24), (0.52, FRONT_Y - 0.18, 0.24), 0.013, 10)
    add_cylinder_between(bm_arms, (-0.50, REAR_Y - 0.18, 0.26), (0.50, REAR_Y - 0.18, 0.26), 0.012, 10)

    make_mesh_obj("Fahrwerk_Alu_Lenker", bm_arms, grp_fahrwerk, col, mat=mat_alu)
    make_mesh_obj("Fahrwerk_Schraubenfedern", bm_springs, grp_fahrwerk, col, mat=mat_spring)


# ==============================================================================
# 3. HIGH-VOLTAGE BATTERY PACK
# ==============================================================================
def build_hv_battery(grp_bat, col, mats):
    bat_raw_root = bpy.data.objects.get("Sketchfab_model.001")
    shell_meshes, bolt_meshes, penthouse_meshes, hv_pin_meshes = [], [], [], []

    if bat_raw_root:
        rot = Matrix.Rotation(-math.pi / 2.0, 4, 'Z')

        def walk(o):
            if o.type == 'MESH':
                mw = o.matrix_world.copy()
                if o.data.users > 1:
                    o.data = o.data.copy()
                o.parent = None
                o.matrix_parent_inverse.identity()
                o.data.transform(mw)
                o.matrix_world = Matrix.Identity(4)

                c_shift = Matrix.Translation((-0.032, 0.217, 0.0))
                scale_m = Matrix.Diagonal((0.90, 1.07, 0.88, 1.0))
                place_m = Matrix.Translation((0.0, 0.02, 0.138))
                o.data.transform(place_m @ rot @ scale_m @ c_shift)
                o.data.update()

                if o.name.startswith("Tesla Model S battery pack.001_") or o.name.startswith("Tesla Model S battery pack.002_"):
                    hv_pin_meshes.append(o)
                elif o.name.startswith(("Tesla Model S battery pack.031_", "Tesla Model S battery pack.033_", "Tesla Model S battery pack.034_", "Tesla Model S battery pack.035_")):
                    penthouse_meshes.append(o)
                elif o.name.startswith("Tesla Model S battery pack.032_"):
                    shell_meshes.append(o)
                else:
                    bolt_meshes.append(o)
            for c in list(o.children):
                walk(c)
        walk(bat_raw_root)

        def rm_emp(o):
            for c in list(o.children): rm_emp(c)
            if o.type == 'EMPTY': bpy.data.objects.remove(o, do_unlink=True)
        rm_emp(bat_raw_root)

    deckel_emp = bpy.data.objects.new("Batterie_Deckel", None)
    deckel_emp.empty_display_type = 'PLAIN_AXES'
    deckel_emp.empty_display_size = 0.12
    link_to_group(deckel_emp, grp_bat, col)
    deckel_emp.location = Vector((0.0, 0.0, 0.0))
    bpy.context.view_layer.update()

    bm_lid = bmesh.new()
    add_box(bm_lid, (0.0, -0.14, 0.244), (1.28, 1.64, 0.007))
    for ry in range(-7, 6):
        add_box(bm_lid, (0.0, ry * 0.12, 0.250), (1.14, 0.030, 0.005))
    make_mesh_obj("Batterie_Deckel_Blech", bm_lid, deckel_emp, col, mat=mats["alu_stamped"], smooth=False)

    for o in penthouse_meshes:
        o.data.materials.clear()
        o.data.materials.append(mats["alu_stamped"])
        mw = o.matrix_world.copy()
        link_to_group(o, deckel_emp, col)
        o.matrix_world = mw

    for o in hv_pin_meshes:
        o.data.materials.clear()
        o.data.materials.append(mats["hv_orange"])
        mw = o.matrix_world.copy()
        link_to_group(o, deckel_emp, col)
        o.matrix_world = mw

    for o in shell_meshes:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        del_faces = [
            f for f in bm.faces
            if f.calc_center_median().z > 0.205
            and -0.62 <= f.calc_center_median().x <= 0.62
            and -0.92 <= f.calc_center_median().y <= 0.64
        ]
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context='FACES')
        bm.to_mesh(o.data)
        bm.free()
        o.data.materials.clear()
        o.data.materials.append(mats["battery_case"])
        link_to_group(o, grp_bat, col)

    if bolt_meshes:
        bm_bolts = bmesh.new()
        for bo in bolt_meshes:
            bm_bolts.from_mesh(bo.data)
            bpy.data.objects.remove(bo, do_unlink=True)
        make_mesh_obj("Batterie_Schraubenkranz", bm_bolts, grp_bat, col, mat=mats["steel_dark"], smooth=False)

    bm_skid = bmesh.new()
    add_box(bm_skid, (0.0, 0.0, 0.138), (1.30, 1.96, 0.006))
    for rx in (-0.48, -0.16, 0.16, 0.48):
        add_box(bm_skid, (rx, 0.0, 0.134), (0.04, 1.86, 0.004))
    make_mesh_obj("Batterie_Unterfahrschutz", bm_skid, grp_bat, col, mat=mats["alu_cast"], smooth=False)

    module_specs = [
        ("Batterie_Modul_1_L_Aussen", +0.47, -0.82, +0.52, 5, 28),
        ("Batterie_Modul_2_L_Innen",  +0.16, -0.90, +0.52, 6, 30),
        ("Batterie_Modul_3_R_Innen",  -0.16, -0.90, +0.52, 6, 30),
        ("Batterie_Modul_4_R_Aussen", -0.47, -0.82, +0.52, 5, 28),
    ]
    z_bot, z_top = 0.148, 0.218
    for mname, xc, y0, y1, nx, ny in module_specs:
        bm_frame = bmesh.new()
        bm_cells = bmesh.new()
        bm_bus = bmesh.new()
        mod_w = nx * 0.025 + 0.036
        mod_l = y1 - y0
        yc = (y0 + y1) * 0.5
        add_box(bm_frame, (xc, y0 - 0.008, (z_bot + z_top) * 0.5), (mod_w, 0.014, z_top - z_bot))
        add_box(bm_frame, (xc, y1 + 0.008, (z_bot + z_top) * 0.5), (mod_w, 0.014, z_top - z_bot))
        add_box(bm_frame, (xc - mod_w * 0.5 + 0.006, yc, (z_bot + z_top) * 0.5), (0.010, mod_l, z_top - z_bot))
        add_box(bm_frame, (xc + mod_w * 0.5 - 0.006, yc, (z_bot + z_top) * 0.5), (0.010, mod_l, z_top - z_bot))
        for ix in range(nx):
            cx_pos = xc - (nx - 1) * 0.0125 + ix * 0.025
            add_box(bm_bus, (cx_pos, yc, z_top + 0.002), (0.008, mod_l - 0.02, 0.003))
            if ix < nx - 1:
                add_box(bm_frame, (cx_pos + 0.0125, yc, (z_bot + z_top) * 0.5), (0.003, mod_l - 0.01, z_top - z_bot - 0.008))
            for iy in range(ny):
                cy_pos = y0 + 0.025 + iy * ((mod_l - 0.05) / max(1, ny - 1))
                mat_c = Matrix.Translation((cx_pos, cy_pos, (z_bot + z_top) * 0.5))
                bmesh.ops.create_cone(
                    bm_cells, cap_ends=True, cap_tris=False, segments=8,
                    radius1=0.0102, radius2=0.0102, depth=0.068, matrix=mat_c
                )
        make_mesh_obj(mname + "_Rahmen", bm_frame, grp_bat, col, mat=mats["alu_brushed"], smooth=False)
        make_mesh_obj(mname + "_2170Zellen", bm_cells, grp_bat, col, mat=mats["cell_2170"], smooth=True)
        make_mesh_obj(mname + "_Busbar", bm_bus, grp_bat, col, mat=mats["copper"], smooth=False)

    bm_cool = bmesh.new()
    add_cylinder_between(bm_cool, (-0.58, -0.95, 0.185), (0.58, -0.95, 0.185), 0.013, 10)
    add_cylinder_between(bm_cool, (-0.58, -0.98, 0.165), (0.58, -0.98, 0.165), 0.013, 10)
    for px in (-0.47, -0.16, 0.16, 0.47):
        add_cylinder_between(bm_cool, (px, -0.95, 0.185), (px, -0.86, 0.185), 0.008, 8)
    make_mesh_obj("Batterie_Kuehlleitungen", bm_cool, grp_bat, col, mat=mats["alu_bright"])

    bm_pcb = bmesh.new()
    add_box(bm_pcb, (-0.22, 0.78, 0.245), (0.32, 0.22, 0.008))
    make_mesh_obj("HV_Penthouse_BMS_Platine", bm_pcb, grp_bat, col, mat=mats["pcb_green"], smooth=False)

    bm_pent = bmesh.new()
    add_box(bm_pent, (0.24, 0.78, 0.255), (0.28, 0.22, 0.048))
    for f in range(6):
        add_box(bm_pent, (0.13 + f * 0.044, 0.78, 0.282), (0.012, 0.20, 0.010))
    add_box(bm_pent, (0.0, 0.68, 0.245), (0.13, 0.11, 0.038))
    add_cylinder_between(bm_pent, (-0.06, 0.85, 0.225), (-0.06, 0.85, 0.280), 0.030, 12)
    add_cylinder_between(bm_pent, (0.03, 0.85, 0.225), (0.03, 0.85, 0.280), 0.030, 12)
    make_mesh_obj("HV_Penthouse_Elektronik", bm_pent, grp_bat, col, mat=mats["alu_cast"], smooth=False)

    build_curve_tube(
        "HV_Kabel_400V_Heck_Plus",
        [(0.14, 0.94, 0.245), (0.14, 1.08, 0.255), (0.10, 1.18, 0.335), (0.06, 1.24, 0.425)],
        0.013, mats["hv_orange"], grp_bat, col
    )
    build_curve_tube(
        "HV_Kabel_400V_Heck_Minus",
        [(0.19, 0.94, 0.245), (0.19, 1.08, 0.255), (0.14, 1.18, 0.335), (0.10, 1.24, 0.425)],
        0.013, mats["hv_orange"], grp_bat, col
    )
    build_curve_tube(
        "HV_Kabel_400V_Front_PTC",
        [(0.02, 0.62, 0.235), (0.0, 0.25, 0.235), (0.0, -0.45, 0.235), (-0.04, -1.14, 0.235), (-0.18, -1.26, 0.295), (-0.22, -1.38, 0.335)],
        0.011, mats["hv_orange"], grp_bat, col
    )


# ==============================================================================
# 4. REAR-WHEEL-DRIVE POWERTRAIN
# ==============================================================================
def build_rwd_drive_unit(grp_rwd, col, mats):
    bm_sub = bmesh.new()
    add_box(bm_sub, (0.0, REAR_Y - 0.24, 0.28), (0.86, 0.07, 0.06))
    add_box(bm_sub, (0.0, REAR_Y + 0.24, 0.28), (0.86, 0.07, 0.06))
    add_box(bm_sub, (-0.42, REAR_Y, 0.28), (0.07, 0.52, 0.07))
    add_box(bm_sub, (+0.42, REAR_Y, 0.28), (0.07, 0.52, 0.07))
    make_mesh_obj("Antrieb_Hilfsrahmen_Hinten", bm_sub, grp_rwd, col, mat=mats["alu_cast"], smooth=False)

    bm_mot = bmesh.new()
    mx0, mx1 = -0.26, +0.08
    my = REAR_Y + 0.03
    mz = WHEEL_Z + 0.01
    add_cylinder_between(bm_mot, (mx0, my, mz), (mx1, my, mz), 0.128, segs=24)
    add_cylinder_between(bm_mot, (mx0 - 0.035, my, mz), (mx0, my, mz), 0.112, segs=24)
    for i in range(14):
        fx = mx0 + 0.02 + i * 0.022
        add_cylinder_between(bm_mot, (fx, my, mz), (fx + 0.008, my, mz), 0.140, segs=24)
    add_cylinder_between(bm_mot, (+0.08, my, mz), (+0.24, my, mz), 0.138, segs=22)
    add_cylinder_between(bm_mot, (+0.12, REAR_Y, WHEEL_Z), (+0.29, REAR_Y, WHEEL_Z), 0.118, segs=20)
    make_mesh_obj("Antrieb_IPM_Motor_Getriebe", bm_mot, grp_rwd, col, mat=mats["alu_bright"])

    bm_inv = bmesh.new()
    add_box(bm_inv, (-0.04, REAR_Y - 0.02, mz + 0.135), (0.34, 0.22, 0.095))
    for rx in range(-5, 6):
        add_box(bm_inv, (-0.04 + rx * 0.028, REAR_Y - 0.02, mz + 0.186), (0.010, 0.19, 0.010))
    make_mesh_obj("Antrieb_SiC_Inverter", bm_inv, grp_rwd, col, mat=mats["alu_cast"], smooth=False)

    bm_plug = bmesh.new()
    add_cylinder_between(bm_plug, (+0.06, REAR_Y - 0.13, mz + 0.12), (+0.06, REAR_Y - 0.06, mz + 0.12), 0.018, 10)
    add_cylinder_between(bm_plug, (+0.10, REAR_Y - 0.13, mz + 0.12), (+0.10, REAR_Y - 0.06, mz + 0.12), 0.018, 10)
    make_mesh_obj("Antrieb_HV_Anschluss", bm_plug, grp_rwd, col, mat=mats["hv_orange"])

    bm_shafts = bmesh.new()
    bm_boots = bmesh.new()
    add_cylinder_between(bm_shafts, (+0.28, REAR_Y, WHEEL_Z), (+0.74, REAR_Y, WHEEL_Z), 0.018, 12)
    add_cylinder_between(bm_boots, (+0.28, REAR_Y, WHEEL_Z), (+0.36, REAR_Y, WHEEL_Z), 0.042, 14)
    add_cylinder_between(bm_boots, (+0.65, REAR_Y, WHEEL_Z), (+0.73, REAR_Y, WHEEL_Z), 0.042, 14)
    add_cylinder_between(bm_shafts, (-0.24, REAR_Y, WHEEL_Z), (-0.74, REAR_Y, WHEEL_Z), 0.018, 12)
    add_cylinder_between(bm_boots, (-0.24, REAR_Y, WHEEL_Z), (-0.32, REAR_Y, WHEEL_Z), 0.042, 14)
    add_cylinder_between(bm_boots, (-0.65, REAR_Y, WHEEL_Z), (-0.73, REAR_Y, WHEEL_Z), 0.042, 14)
    make_mesh_obj("Antrieb_Antriebswellen", bm_shafts, grp_rwd, col, mat=mats["steel_dark"])
    make_mesh_obj("Antrieb_Achsmanschetten", bm_boots, grp_rwd, col, mat=mats["rubber_dark"])


# ==============================================================================
# 5. 100% SEALED FRUNK SHROUD & TUB + 2020 THERMAL MANAGEMENT (Reference Image 2)
# ==============================================================================
def build_frunk_and_thermal(grp_frunk, col, mats):
    # Full seamless under-hood matte-black apron (extends 14cm wider than hood cutout under fenders & to front nose!)
    # Kept strictly 2.5-4cm below bonnet_ok_primary_0 underside!
    bm_tub = bmesh.new()

    # Lofted full shroud deck from front nose (-2.22) to cowl (-1.18)
    # Rings: outer tucked under fenders, inner oval-rectangular rim around Frunk opening
    # Front/rear slices: (y, x_out, x_in, z_shroud)
    shroud_y = [-2.22, -2.06, -1.85, -1.56, -1.32, -1.18]
    shroud_xo = [0.54, 0.66, 0.75, 0.82, 0.85, 0.86]
    shroud_zo = [0.565, 0.605, 0.680, 0.765, 0.815, 0.835]

    # Build top cowl/front surround ring + seamless recessed tub
    # First: rear cowl plenum deck (Y in [-1.34, -1.18]) & front nose deck (Y in [-2.22, -2.00])
    # Outer skirt grid (left + right fender skirts + front apron + rear cowl apron around tub opening)
    # Tub opening: X[-0.46, +0.46] (front -1.96) -> X[-0.50, +0.50] (rear -1.36)
    ring_outer = [
        (-0.54, -2.22, 0.565), (+0.54, -2.22, 0.565),
        (+0.68, -2.02, 0.610), (+0.78, -1.72, 0.725),
        (+0.84, -1.36, 0.810), (+0.85, -1.18, 0.835),
        (-0.85, -1.18, 0.835), (-0.84, -1.36, 0.810),
        (-0.78, -1.72, 0.725), (-0.68, -2.02, 0.610),
    ]
    ring_rim = [
        (-0.39, -1.97, 0.605), (+0.39, -1.97, 0.605),
        (+0.46, -1.86, 0.640), (+0.48, -1.66, 0.720),
        (+0.48, -1.38, 0.785), (+0.44, -1.34, 0.795),
        (-0.44, -1.34, 0.795), (-0.48, -1.38, 0.785),
        (-0.48, -1.66, 0.720), (-0.46, -1.86, 0.640),
    ]
    ring_bot = [
        (-0.33, -1.90, 0.445), (+0.33, -1.90, 0.445),
        (+0.39, -1.81, 0.445), (+0.41, -1.65, 0.445),
        (+0.41, -1.42, 0.450), (+0.37, -1.39, 0.450),
        (-0.37, -1.39, 0.450), (-0.41, -1.42, 0.450),
        (-0.41, -1.65, 0.445), (-0.39, -1.81, 0.445),
    ]
    vo = [bm_tub.verts.new(p) for p in ring_outer]
    vr = [bm_tub.verts.new(p) for p in ring_rim]
    vb = [bm_tub.verts.new(p) for p in ring_bot]

    # Side drop-skirts from ring_outer downward by 18cm so even at extreme side angles zero gaps show!
    ring_skirt = [(p[0], p[1], p[2] - 0.16) for p in ring_outer]
    vs = [bm_tub.verts.new(p) for p in ring_skirt]

    bm_tub.faces.new(vb)
    n_pts = len(ring_outer)
    for i in range(n_pts):
        j = (i + 1) % n_pts
        bm_tub.faces.new((vo[i], vo[j], vr[j], vr[i]))
        bm_tub.faces.new((vr[i], vr[j], vb[j], vb[i]))
        bm_tub.faces.new((vs[i], vs[j], vo[j], vo[i]))
    bmesh.ops.solidify(bm_tub, geom=bm_tub.faces[:], thickness=0.008)

    # Molded Frunk floor mat ribs (matching Reference Image 2)
    for rx in range(-5, 6):
        add_box(bm_tub, (rx * 0.062, -1.64, 0.456), (0.016, 0.40, 0.005))
    # Rear cowl grille vent bar & dark flush washer cap
    add_box(bm_tub, (0.0, -1.26, 0.818), (0.86, 0.06, 0.006), rot_euler=(0.14, 0, 0))
    add_cylinder_between(bm_tub, (+0.52, -1.27, 0.815), (+0.52, -1.27, 0.828), 0.024, 14)

    make_mesh_obj("Frunk_Wanne", bm_tub, grp_frunk, col, mat=mats["plastic_dark"], smooth=True)

    # Angled Radiator & Condenser Stack + Dual Fans
    bm_rad = bmesh.new()
    rad_tilt = (0.48, 0.0, 0.0)
    add_box(bm_rad, (0.0, -2.02, 0.34), (0.86, 0.055, 0.30), rot_euler=rad_tilt)
    add_box(bm_rad, (-0.44, -2.02, 0.34), (0.04, 0.07, 0.31), rot_euler=rad_tilt)
    add_box(bm_rad, (+0.44, -2.02, 0.34), (0.04, 0.07, 0.31), rot_euler=rad_tilt)
    make_mesh_obj("Thermo_Kuehlerpaket", bm_rad, grp_frunk, col, mat=mats["alu_bright"], smooth=False)

    bm_fans = bmesh.new()
    for fx in (-0.21, +0.21):
        fc = Vector((fx, -1.96, 0.35))
        add_cylinder_between(bm_fans, fc - Vector((0, 0.02, 0.01)), fc + Vector((0, 0.02, -0.01)), 0.135, 18)
        for bl in range(6):
            ang = 2.0 * math.pi * bl / 6.0
            add_box(bm_fans, fc + Vector((0.065 * math.cos(ang), 0.01, 0.065 * math.sin(ang))), (0.024, 0.014, 0.100), rot_euler=(0.3, ang, 0))
    make_mesh_obj("Thermo_Doppelluefter", bm_fans, grp_frunk, col, mat=mats["plastic_dark"])

    # 2020 Tesla Superbottle
    bm_sb = bmesh.new()
    sb_x, sb_y = +0.28, -1.62
    add_cylinder_between(bm_sb, (sb_x, sb_y, 0.24), (sb_x, sb_y, 0.41), 0.072, 18)
    add_cylinder_between(bm_sb, (sb_x, sb_y, 0.41), (sb_x, sb_y, 0.43), 0.040, 14)
    add_cylinder_between(bm_sb, (sb_x - 0.068, sb_y - 0.04, 0.25), (sb_x - 0.068, sb_y - 0.04, 0.34), 0.034, 12)
    add_cylinder_between(bm_sb, (sb_x + 0.06, sb_y - 0.05, 0.25), (sb_x + 0.06, sb_y - 0.05, 0.34), 0.034, 12)
    make_mesh_obj("Thermo_Superbottle_2020", bm_sb, grp_frunk, col, mat=mats["plastic_translucent"])

    build_curve_tube(
        "Thermo_Kuehlschlauch_1",
        [(sb_x, sb_y - 0.06, 0.33), (sb_x, -1.82, 0.34), (+0.38, -1.96, 0.39)],
        0.013, mats["rubber_dark"], grp_frunk, col
    )
    build_curve_tube(
        "Thermo_Kuehlschlauch_2",
        [(sb_x - 0.05, sb_y + 0.05, 0.29), (+0.12, -1.35, 0.27), (+0.18, -1.06, 0.22)],
        0.013, mats["rubber_dark"], grp_frunk, col
    )

    # 2020 PTC High-Voltage Heater
    bm_ptc = bmesh.new()
    add_box(bm_ptc, (-0.22, -1.42, 0.33), (0.19, 0.13, 0.085))
    for i in range(6):
        add_box(bm_ptc, (-0.29 + i * 0.028, -1.42, 0.378), (0.008, 0.11, 0.014))
    make_mesh_obj("Thermo_PTC_Heizer_2020", bm_ptc, grp_frunk, col, mat=mats["alu_cast"], smooth=False)

    # Electric A/C Compressor
    bm_ac = bmesh.new()
    add_cylinder_between(bm_ac, (-0.34, -1.78, 0.28), (-0.34, -1.60, 0.28), 0.060, 16)
    make_mesh_obj("Thermo_Klimakompressor", bm_ac, grp_frunk, col, mat=mats["alu_bright"])

    # 12V Lead-Acid Auxiliary Battery
    bm_12v = bmesh.new()
    add_box(bm_12v, (+0.01, -1.34, 0.33), (0.20, 0.14, 0.16))
    add_box(bm_12v, (+0.01, -1.34, 0.415), (0.21, 0.024, 0.010))
    make_mesh_obj("Thermo_12V_Batterie", bm_12v, grp_frunk, col, mat=mats["plastic_dark"], smooth=False)
    bm_pol = bmesh.new()
    add_cylinder_between(bm_pol, (+0.08, -1.31, 0.410), (+0.08, -1.31, 0.432), 0.011, 10)
    make_mesh_obj("Thermo_12V_Pluspol", bm_pol, grp_frunk, col, mat=mats["red_terminal"])


# ==============================================================================
# 6. SEALED TRUNK TUB, CCS2 CHARGE PORT, WHEEL ARCHES & AUTHENTIC 2020 INTERIOR
# ==============================================================================
def build_biw_and_interior(grp_struct, grp_int, grp_heck, col, mats):
    # --- Body-in-White Rails & Crash Beams (kept strictly below trunk floor Z<=0.54!) ---
    bm_biw = bmesh.new()
    add_box(bm_biw, (0.0, -2.06, 0.37), (1.06, 0.06, 0.08))
    for sx in (-0.48, +0.48):
        add_box(bm_biw, (sx, -1.88, 0.37), (0.07, 0.32, 0.08))
        add_box(bm_biw, (sx, -1.46, 0.36), (0.08, 0.60, 0.09))
    add_box(bm_biw, (0.0, +2.06, 0.45), (1.04, 0.06, 0.08))
    for sx in (-0.47, +0.47):
        add_box(bm_biw, (sx, +1.72, 0.45), (0.08, 0.64, 0.09))
    for sx in (-0.75, +0.75):
        add_box(bm_biw, (sx, 0.0, 0.24), (0.08, 2.24, 0.10))
    add_box(bm_biw, (0.0, -1.08, 0.54), (1.42, 0.04, 0.50))
    make_mesh_obj("Struktur_Rohkarosserie_BIW", bm_biw, grp_struct, col, mat=mats["steel_biw"], smooth=False)

    # --- 100% Sealed Carpeted Trunk Tub (Reference Image 7: no wall, no gaps!) ---
    bm_trunk = bmesh.new()
    # Contoured trunk floor & side walls matching body_primary_0 inner width (0.78 -> 0.52 over arches -> 0.72 pockets -> 0.55 sill)
    # 5 cross-section floor/sidewall stations along Y:
    # (y, x_half, z_floor, z_top)
    stations = [
        (1.16, 0.74, 0.57, 0.94),  # rear seat bulkhead
        (1.42, 0.54, 0.57, 0.92),  # inward over rear wheel arch
        (1.68, 0.55, 0.57, 0.91),  # behind arch
        (1.88, 0.70, 0.57, 0.87),  # side pocket recess
        (2.12, 0.56, 0.60, 0.73),  # rear trunk sill
    ]
    st_verts = []
    for y, xh, zf, zt in stations:
        # 4 profile points per station: top-left, bot-left, bot-right, top-right (left=+X, right=-X)
        st_verts.append([
            bm_trunk.verts.new((+xh, y, zt)),
            bm_trunk.verts.new((+xh, y, zf)),
            bm_trunk.verts.new((-xh, y, zf)),
            bm_trunk.verts.new((-xh, y, zt)),
        ])
    for i in range(len(stations) - 1):
        a = st_verts[i]; b = st_verts[i + 1]
        # Left wall, Floor, Right wall
        bm_trunk.faces.new((a[0], a[1], b[1], b[0]))
        bm_trunk.faces.new((a[1], a[2], b[2], b[1]))
        bm_trunk.faces.new((a[2], a[3], b[3], b[2]))
    # Close front rear-seat bulkhead wall (station 0) + 60/40 center split seam
    bm_trunk.faces.new((st_verts[0][0], st_verts[0][3], st_verts[0][2], st_verts[0][1]))
    # Close upper parcel shelf underside (station 0 top to station 1..2 top)
    bm_trunk.faces.new((st_verts[0][0], st_verts[1][0], st_verts[1][3], st_verts[0][3]))
    # Close rear sill vertical drop wall down to bumper/underbody
    sill_bot_l = bm_trunk.verts.new((+0.56, 2.12, 0.42))
    sill_bot_r = bm_trunk.verts.new((-0.56, 2.12, 0.42))
    bm_trunk.faces.new((st_verts[-1][1], sill_bot_l, sill_bot_r, st_verts[-1][2]))
    # Side wings closing pocket openings cleanly inside outer quarter panels (never poking outside taillights!)
    for xsign in (+1.0, -1.0):
        add_box(bm_trunk, (xsign * 0.64, 1.56, 0.74), (0.20, 0.24, 0.30))
        add_box(bm_trunk, (xsign * 0.63, 1.92, 0.71), (0.14, 0.16, 0.22))

    bmesh.ops.solidify(bm_trunk, geom=bm_trunk.faces[:], thickness=0.010)
    # Molded trunk floor mat ribs
    for rx in range(-4, 5):
        add_box(bm_trunk, (rx * 0.085, 1.66, 0.580), (0.018, 0.68, 0.005))
    make_mesh_obj("Struktur_Kofferraumwanne", bm_trunk, grp_struct, col, mat=mats["trunk_carpet"], smooth=False)

    # --- Recessed European CCS2 / Type-2 Charge Port Socket + Curved Hinge Arm (Reference Image 3) ---
    # Housing sits cleanly behind Klappe_Ladeport (extracted OEM triangular wing at X~0.78, Y~1.88, Z~0.85)
    bm_cp_bg = bmesh.new()
    # Matte black triangular inner housing recessed slightly inboard (X = 0.750..0.775)
    add_box(bm_cp_bg, (0.762, 1.885, 0.848), (0.026, 0.145, 0.092), rot_euler=(0.0, 0.0, -0.32))
    make_mesh_obj("Ladeport_Buchse_Gehaeuse", bm_cp_bg, grp_struct, col, mat=mats["plastic_dark"], smooth=False)

    bm_ccs = bmesh.new()
    # Upper Type-2 7-pin circular socket + Lower CCS2 2-pin DC socket pointing outward (+X)
    t2_c = Vector((0.775, 1.900, 0.870))
    dc_c = Vector((0.775, 1.900, 0.822))
    add_cylinder_between(bm_ccs, t2_c - Vector((0.012, 0, 0)), t2_c + Vector((0.010, 0, 0)), 0.022, 16)
    add_cylinder_between(bm_ccs, dc_c - Vector((0.012, 0, 0)), dc_c + Vector((0.010, 0, 0)), 0.016, 14)
    make_mesh_obj("Ladeport_CCS2_Buchse", bm_ccs, grp_struct, col, mat=mats["steel_dark"])

    # Curved hinge arm attached to Klappe_Ladeport (pivots upward with flap!)
    klappe_ladeport = bpy.data.objects.get("Klappe_Ladeport")
    if klappe_ladeport:
        bm_arm = bmesh.new()
        add_box(bm_arm, (-0.012, 0.02, -0.04), (0.010, 0.016, 0.065), rot_euler=(0.0, 0.18, 0.0))
        make_mesh_obj("Ladeport_Scharnierarm", bm_arm, klappe_ladeport, col, mat=mats["plastic_dark"], smooth=False)

    # --- Thick Seamless Wheel Arch Liners (no gaps!) ---
    bm_lin = bmesh.new()
    for wx in (-0.76, +0.76):
        for wy in (FRONT_Y, REAR_Y):
            r_in = 0.365
            hw = 0.165
            segs = 22
            for i in range(segs):
                a0 = math.pi * (0.02 + 0.96 * i / segs)
                a1 = math.pi * (0.02 + 0.96 * (i + 1) / segs)
                pts = [
                    (wx - hw, wy - r_in * math.cos(a0), WHEEL_Z + r_in * math.sin(a0)),
                    (wx + hw, wy - r_in * math.cos(a0), WHEEL_Z + r_in * math.sin(a0)),
                    (wx + hw, wy - r_in * math.cos(a1), WHEEL_Z + r_in * math.sin(a1)),
                    (wx - hw, wy - r_in * math.cos(a1), WHEEL_Z + r_in * math.sin(a1)),
                ]
                bm_lin.faces.new([bm_lin.verts.new(p) for p in pts])
    bmesh.ops.solidify(bm_lin, geom=bm_lin.faces[:], thickness=0.014)
    make_mesh_obj("Struktur_Innenradhaeuser", bm_lin, grp_struct, col, mat=mats["plastic_dark"], smooth=True)

    # --- Sealed Cabin Floorpan & Dark Footwell Firewall Backing (NO extra pedals!) ---
    bm_floor = bmesh.new()
    add_box(bm_floor, (0.0, -0.04, 0.305), (1.44, 2.02, 0.020))
    add_box(bm_floor, (0.0, +0.82, 0.370), (1.40, 0.42, 0.020))
    add_box(bm_floor, (0.0, -0.34, 0.40), (0.24, 0.92, 0.17))
    # Dark footwell firewall liner behind OEM pedals (Y = -1.07) so light grey sky never shines through
    add_box(bm_floor, (+0.40, -1.07, 0.56), (0.62, 0.025, 0.48))
    add_box(bm_floor, (-0.40, -1.07, 0.56), (0.62, 0.025, 0.48))
    make_mesh_obj("Interieur_Bodenwanne_Geschlossen", bm_floor, grp_int, col, mat=mats["carpet_dark"], smooth=False)

    # --- Flush Recessed Dark Vertically-Ribbed Steering Scroll Wheels (embedded into spoke surface Y=-0.546!) ---
    # OEM steering spoke front face is at Y = -0.544 (L) and -0.546 (R), Z = 0.822
    # NO floating T (OEM movsteer_1.0.1 is kept!), NO silver bubbles, NO extra stalks!
    bm_scroll = bmesh.new()
    for sx, sy in [(+0.515, -0.546), (+0.323, -0.547)]:
        # Dark satin-black bezel recess + tiny vertical ribbed roller (r=0.007m) sitting half-flush inside spoke
        add_box(bm_scroll, (sx, sy - 0.001, 0.822), (0.018, 0.007, 0.022), rot_euler=(0.38, 0, 0))
        add_cylinder_between(
            bm_scroll,
            (sx - 0.0045, sy + 0.002, 0.822),
            (sx + 0.0045, sy + 0.002, 0.822),
            0.0068, 14
        )
    make_mesh_obj("Interieur_Lenkrad_Scrollraeder", bm_scroll, grp_int, col, mat=mats["interior_dark"])


def assert_clearances():
    bpy.context.view_layer.update()
    grp_bat = bpy.data.objects["GRP_HV_Batterie"]
    for obj in grp_bat.children_recursive:
        if obj.type != 'MESH':
            continue
        mw = obj.matrix_world
        for v in obj.data.vertices:
            p = mw @ v.co
            if -1.08 <= p.y <= 1.05:
                limit = 0.275 if p.y < 0.55 else 0.355
                if p.z > limit:
                    raise AssertionError(f"Battery intrusion in {obj.name}: p={p[:]} > {limit}")

    bonnet = bpy.data.objects.get("bonnet_ok_primary_0")
    if bonnet:
        mw_b = bonnet.matrix_world
        b_pts = [mw_b @ v.co for v in bonnet.data.vertices]

        def hood_min_z(y_val):
            near = [p.z for p in b_pts if abs(p.y - y_val) < 0.08 and abs(p.x) < 0.55]
            return min(near) if near else 0.65

        for check_name in ["Frunk_Wanne", "Fahrwerk_Alu_Lenker", "Fahrwerk_Schraubenfedern"]:
            obj = bpy.data.objects.get(check_name)
            if not obj:
                continue
            mw = obj.matrix_world
            for v in obj.data.vertices:
                p = mw @ v.co
                if p.y < -1.20 and abs(p.x) < 0.60:
                    hz = hood_min_z(p.y)
                    if p.z > hz - 0.008:
                        raise AssertionError(f"Hood clash in {check_name}: p={p[:]} vs hood minZ={hz:.3f}")

    print("CLEARANCE ASSERTIONS PASSED: 0 battery cabin intrusions, 0 hood clashes!")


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
        "rim": ensure_mat("MAT_Rim", (0.16, 0.18, 0.21, 1.0), metallic=0.72, roughness=0.34),
        "rim_dark": ensure_mat("MAT_Rim_Dark", (0.06, 0.065, 0.075, 1.0), metallic=0.55, roughness=0.45),
        "cap_black": ensure_mat("MAT_CenterCap_Black", (0.022, 0.024, 0.028, 1.0), metallic=0.08, roughness=0.22),
        "logo_silver": ensure_mat("MAT_Logo_Silver", (0.95, 0.96, 0.98, 1.0), metallic=0.75, roughness=0.16),
        "chrome": ensure_mat("MAT_Chrome", (0.92, 0.93, 0.95, 1.0), metallic=1.0, roughness=0.06),
        "disc": ensure_mat("MAT_Brake_Disc", (0.58, 0.60, 0.63, 1.0), metallic=0.92, roughness=0.28),
        "caliper": ensure_mat("MAT_Caliper_Std", (0.55, 0.58, 0.61, 1.0), metallic=0.82, roughness=0.34),
        "alu_cast": ensure_mat("MAT_Alu_Cast", (0.48, 0.50, 0.53, 1.0), metallic=0.85, roughness=0.42),
        "alu_bright": ensure_mat("MAT_Alu_Bright", (0.72, 0.75, 0.78, 1.0), metallic=0.90, roughness=0.26),
        "alu_brushed": ensure_mat("MAT_Alu_Brushed", (0.64, 0.67, 0.70, 1.0), metallic=0.88, roughness=0.28),
        "alu_stamped": ensure_mat("MAT_Alu_Stamped", (0.44, 0.47, 0.51, 1.0), metallic=0.82, roughness=0.38),
        "battery_case": ensure_mat("MAT_Battery_Case", (0.16, 0.18, 0.21, 1.0), metallic=0.68, roughness=0.44),
        "cell_2170": ensure_mat("MAT_Cell_2170", (0.04, 0.34, 0.50, 1.0), metallic=0.35, roughness=0.28),
        "copper": ensure_mat("MAT_Copper_Busbar", (0.85, 0.45, 0.22, 1.0), metallic=0.95, roughness=0.22),
        "pcb_green": ensure_mat("MAT_PCB_Green", (0.04, 0.26, 0.12, 1.0), metallic=0.10, roughness=0.45),
        "hv_orange": ensure_mat("MAT_HV_Orange", (1.0, 0.28, 0.0, 1.0), metallic=0.05, roughness=0.36, emission=(1.0, 0.26, 0.0, 1.0)),
        "steel_dark": ensure_mat("MAT_Steel_Dark", (0.14, 0.15, 0.17, 1.0), metallic=0.80, roughness=0.42),
        "steel_biw": ensure_mat("MAT_Steel_BIW", (0.28, 0.31, 0.35, 1.0), metallic=0.75, roughness=0.44),
        "spring": ensure_mat("MAT_Spring_Coil", (0.08, 0.09, 0.10, 1.0), metallic=0.40, roughness=0.38),
        "rubber_dark": ensure_mat("MAT_Rubber_Dark", (0.05, 0.05, 0.055, 1.0), metallic=0.0, roughness=0.82),
        "plastic_dark": ensure_mat("MAT_Plastic_Dark", (0.050, 0.054, 0.060, 1.0), metallic=0.0, roughness=0.68),
        "plastic_translucent": ensure_mat("MAT_Superbottle", (0.76, 0.78, 0.80, 1.0), metallic=0.0, roughness=0.38),
        "red_terminal": ensure_mat("MAT_Terminal_Red", (0.78, 0.05, 0.04, 1.0), metallic=0.0, roughness=0.40),
        "carpet_dark": ensure_mat("MAT_Carpet_Dark", (0.042, 0.045, 0.050, 1.0), metallic=0.0, roughness=0.92),
        "trunk_carpet": ensure_mat("MAT_Trunk_Carpet", (0.085, 0.090, 0.098, 1.0), metallic=0.0, roughness=0.88),
        "interior_dark": ensure_mat("MAT_Interior_Dark", (0.065, 0.070, 0.078, 1.0), metallic=0.0, roughness=0.54),
    }

    build_18_aero_wheels(bpy.data.objects["GRP_Raeder"], col, mats["tire"], mats["rim"], mats["rim_dark"], mats["cap_black"], mats["logo_silver"])
    build_brakes(bpy.data.objects["GRP_Bremsen"], col, mats["disc"], mats["caliper"])
    build_suspension(bpy.data.objects["GRP_Fahrwerk"], col, mats["alu_cast"], mats["spring"])
    build_hv_battery(bpy.data.objects["GRP_HV_Batterie"], col, mats)
    build_rwd_drive_unit(bpy.data.objects["GRP_Antrieb_RWD"], col, mats)
    build_frunk_and_thermal(bpy.data.objects["GRP_Frunk_Thermomanagement"], col, mats)
    build_biw_and_interior(bpy.data.objects["GRP_Karosserie_Struktur"], bpy.data.objects["GRP_Interieur"], bpy.data.objects["GRP_Karosserie_Heck"], col, mats)

    stag = bpy.data.collections.get("STAGING_Battery_Raw")
    if stag and len(stag.objects) == 0:
        bpy.data.collections.remove(stag)

    assert_clearances()

    bpy.ops.wm.save_as_mainfile(filepath=STEP2_BLEND)
    print("Step 2 completed and saved to", STEP2_BLEND)


if __name__ == "__main__":
    main()
