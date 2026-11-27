"""
03_materials_and_export.py
Applies authentic 2020 Pre-Refresh Tesla Model 3 SR PBR materials:
  - Pearl White Multi-Coat default paint (MAT_CarPaint, MAT_CarPaint_Sill, MAT_CarPaint_Jamb)
  - 2020 Chrome Trim (MAT_Chrome)
  - Dark anthracite vegan leather seats (MAT_Seat_Leather)
  - OEM curved wood dash strip (Interieur_OEM_Holz_Dekorleiste -> MAT_Wood_Trim)
  - OEM center console satin/piano black + brushed silver side trim (MAT_Console_Piano + MAT_Alu_Brushed)
  - Dark gloss polycarbonate Charge Port flap flush in left taillight (MAT_ChargePort_Flap)
  - Procedural 1024x640 Tesla 15" display UI texture (MAT_Screen_UI)
Packs all used images, verifies 0 broken textures, saves final .blend, and exports Draco GLB.
"""

import os
import math
import bpy


STEP2_BLEND = r"c:\Projekte\Tesla Model 3\blender\tesla_step2_internals.blend"
FINAL_BLEND = r"c:\Projekte\Tesla Model 3\blender\tesla_model_3_2020.blend"
EXPORT_GLB = r"c:\Projekte\Tesla Model 3\public\models\tesla_model_3_2020.glb"
TEX_DIR = r"c:\Projekte\Tesla Model 3\blender\textures"


def set_principled(mat, base_color=None, metallic=None, roughness=None, coat=None, coat_rough=None, alpha=None, emission=None, emission_strength=None):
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

    if base_color is not None:
        bsdf.inputs["Base Color"].default_value = base_color
    if metallic is not None:
        bsdf.inputs["Metallic"].default_value = metallic
    if roughness is not None:
        bsdf.inputs["Roughness"].default_value = roughness
    if coat is not None and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if coat_rough is not None and "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = coat_rough
    if alpha is not None:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
    if emission_strength is not None and "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return bsdf


def build_image_material(name, img, roughness=0.5, metallic=0.0, coat=0.0, emission_strength=0.0, tint=None):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if tint is not None:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[6].default_value = tint
        nt.links.new(tex.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emission_strength > 0.0 and "Emission Color" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def generate_screen_ui_image():
    w, h = 1024, 640
    img = bpy.data.images.new("tesla_screen_ui", width=w, height=h, alpha=False)
    buf = [0.0] * (w * h * 4)

    def fill_rect(x0, y0, x1, y1, r, g, b):
        cx0 = max(0, int(x0)); cx1 = min(w, int(x1))
        cy0 = max(0, int(y0)); cy1 = min(h, int(y1))
        for y in range(cy0, cy1):
            row = y * w
            for x in range(cx0, cx1):
                idx = (row + x) * 4
                buf[idx] = r; buf[idx + 1] = g; buf[idx + 2] = b; buf[idx + 3] = 1.0

    fill_rect(0, 0, w, h, 0.055, 0.075, 0.110)
    for gx in range(380, 1020, 72):
        fill_rect(gx, 76, gx + 2, 605, 0.085, 0.115, 0.165)
    for gy in range(110, 595, 64):
        fill_rect(340, gy, 1024, gy + 2, 0.085, 0.115, 0.165)
    for step in range(340):
        px = 580 + int(0.45 * step + 28 * math.sin(step * 0.025))
        py = 130 + step
        if 80 < py < 580 and 350 < px < 1000:
            fill_rect(px - 3, py - 3, px + 4, py + 4, 0.18, 0.56, 0.98)

    fill_rect(365, 515, 640, 575, 0.11, 0.14, 0.20)
    fill_rect(382, 540, 560, 550, 0.65, 0.72, 0.82)
    fill_rect(382, 526, 480, 533, 0.25, 0.62, 0.96)

    fill_rect(0, 76, 344, 605, 0.86, 0.88, 0.91)
    fill_rect(0, 605, w, h, 0.035, 0.042, 0.058)
    fill_rect(22, 560, 42, 588, 0.15, 0.17, 0.20)
    fill_rect(235, 568, 305, 582, 0.12, 0.72, 0.38)
    fill_rect(305, 572, 310, 578, 0.30, 0.33, 0.38)

    fill_rect(126, 175, 218, 410, 0.74, 0.77, 0.81)
    fill_rect(132, 185, 212, 400, 0.96, 0.97, 0.98)
    fill_rect(142, 225, 202, 355, 0.14, 0.17, 0.22)
    fill_rect(72, 130, 76, 480, 0.60, 0.66, 0.74)
    fill_rect(268, 130, 272, 480, 0.60, 0.66, 0.74)

    fill_rect(0, 0, w, 76, 0.025, 0.030, 0.042)
    for ic_x in (46, 190, 315, 450, 580, 730, 880):
        fill_rect(ic_x, 20, ic_x + 42, 56, 0.16, 0.20, 0.28)
    fill_rect(195, 26, 227, 50, 0.22, 0.58, 0.96)
    fill_rect(735, 26, 767, 50, 0.22, 0.58, 0.96)
    fill_rect(455, 26, 560, 50, 0.14, 0.68, 0.42)

    img.pixels.foreach_set(buf)
    os.makedirs(TEX_DIR, exist_ok=True)
    path = os.path.join(TEX_DIR, "tesla_screen_ui.png")
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def generate_wood_trim_image():
    """Generates a lighter warm open-pore oak/walnut wood grain matching OEM 2020 Model 3."""
    w, h = 512, 256
    img = bpy.data.images.new("wood_trim_openpore", width=w, height=h, alpha=False)
    buf = [0.0] * (w * h * 4)
    for y in range(h):
        ny = y / h
        for x in range(w):
            nx = x / w
            wave = math.sin(ny * 36.0 + math.sin(nx * 11.0) * 1.6) * 0.5 + 0.5
            fine = math.sin(ny * 135.0 + nx * 16.0) * 0.5 + 0.5
            pore = 1.0 if ((x * 7 + y * 13) % 41 == 0) else 0.0
            v = 0.70 * wave + 0.30 * fine - 0.14 * pore
            r = max(0.14, min(0.58, 0.28 + 0.22 * v))
            g = max(0.09, min(0.42, 0.18 + 0.15 * v))
            b = max(0.05, min(0.28, 0.11 + 0.09 * v))
            idx = (y * w + x) * 4
            buf[idx] = r; buf[idx + 1] = g; buf[idx + 2] = b; buf[idx + 3] = 1.0
    img.pixels.foreach_set(buf)
    os.makedirs(TEX_DIR, exist_ok=True)
    path = os.path.join(TEX_DIR, "wood_trim_openpore.png")
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def generate_alcantara_image():
    """Generates a 512x512 multi-scale cloudy mottled charcoal Alcantara microsuede texture."""
    w, h = 512, 512
    img = bpy.data.images.new("door_alcantara_suede", width=w, height=h, alpha=False)
    buf = [0.0] * (w * h * 4)
    for y in range(h):
        ny = y / h
        for x in range(w):
            nx = x / w
            # Multi-scale organic suede nap mottling (no harsh grid lines!)
            c1 = math.sin(nx * 13.0 + math.cos(ny * 11.0) * 1.7) * math.cos(ny * 15.0 + math.sin(nx * 9.0) * 1.4)
            c2 = math.sin(nx * 31.0 - ny * 27.0 + 1.1) * math.cos(nx * 23.0 + ny * 37.0)
            hval = ((x * 374761393 + y * 668265263) ^ (x * y * 1274126177)) & 0xFFFF
            micro = (hval / 65535.0) - 0.5
            delta = (0.55 * c1 + 0.45 * c2) * 0.030 + micro * 0.022
            idx = (y * w + x) * 4
            buf[idx] = max(0.05, min(0.32, 0.135 + delta))
            buf[idx + 1] = max(0.05, min(0.32, 0.138 + delta))
            buf[idx + 2] = max(0.05, min(0.32, 0.145 + delta))
            buf[idx + 3] = 1.0
    img.pixels.foreach_set(buf)
    os.makedirs(TEX_DIR, exist_ok=True)
    path = os.path.join(TEX_DIR, "door_alcantara_suede.png")
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def generate_speaker_mesh_image():
    """Generates a 256x256 perforated dark acoustic speaker mesh texture."""
    w, h = 256, 256
    img = bpy.data.images.new("door_speaker_mesh", width=w, height=h, alpha=False)
    buf = [0.0] * (w * h * 4)
    for y in range(h):
        for x in range(w):
            gx = (x % 8) - 3.5
            gy = ((y + (4 if (x // 8) % 2 else 0)) % 8) - 3.5
            is_hole = (gx * gx + gy * gy) < 4.5
            v = 0.022 if is_hole else 0.092
            idx = (y * w + x) * 4
            buf[idx] = v; buf[idx + 1] = v + 0.002; buf[idx + 2] = v + 0.005; buf[idx + 3] = 1.0
    img.pixels.foreach_set(buf)
    os.makedirs(TEX_DIR, exist_ok=True)
    path = os.path.join(TEX_DIR, "door_speaker_mesh.png")
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def generate_felt_grain_image(name, filename, base_rgb, variation, micro_grain):
    """Generates a neutral fine dark charcoal felt carpet texture."""
    w, h = 256, 256
    img = bpy.data.images.new(name, width=w, height=h, alpha=False)
    buf = [0.0] * (w * h * 4)
    r0, g0, b0 = base_rgb
    for y in range(h):
        for x in range(w):
            hval = ((x * 374761393 + y * 668265263) ^ (x * y * 1274126177)) & 0xFFFF
            n = (hval / 65535.0) - 0.5
            weave = math.sin(x * 0.45) * math.cos(y * 0.45) * 0.5
            delta = n * micro_grain + weave * variation
            idx = (y * w + x) * 4
            buf[idx] = max(0.015, min(0.35, r0 + delta))
            buf[idx + 1] = max(0.015, min(0.35, g0 + delta))
            buf[idx + 2] = max(0.015, min(0.35, b0 + delta))
            buf[idx + 3] = 1.0
    img.pixels.foreach_set(buf)
    os.makedirs(TEX_DIR, exist_ok=True)
    path = os.path.join(TEX_DIR, filename)
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def main():
    bpy.ops.wm.open_mainfile(filepath=STEP2_BLEND)
    scene = bpy.context.scene
    scene.blendermcp_use_polyhaven = True
    scene.blendermcp_use_sketchfab = True
    scene.blendermcp_use_polypizza = True

    temp_sun = bpy.data.objects.get("TempSun")
    if temp_sun:
        bpy.data.objects.remove(temp_sun, do_unlink=True)

    pearl_white = (0.88, 0.90, 0.92, 1.0)
    mat_paint = bpy.data.materials.get("MAT_CarPaint") or bpy.data.materials.new("MAT_CarPaint")
    set_principled(mat_paint, base_color=pearl_white, metallic=0.16, roughness=0.15, coat=1.0, coat_rough=0.04)

    img_sill = bpy.data.images.get("primary.001_baseColor.png")
    mat_paint_sill = build_image_material("MAT_CarPaint_Sill", img_sill, roughness=0.18, metallic=0.14, coat=0.9, tint=pearl_white) if img_sill else mat_paint

    img_jamb = bpy.data.images.get("primary.002_baseColor.png")
    mat_paint_jamb = build_image_material("MAT_CarPaint_Jamb", img_jamb, roughness=0.24, metallic=0.12, coat=0.6, tint=pearl_white) if img_jamb else mat_paint

    mat_chrome = bpy.data.materials.get("MAT_Chrome") or bpy.data.materials.new("MAT_Chrome")
    set_principled(mat_chrome, base_color=(0.92, 0.93, 0.95, 1.0), metallic=1.0, roughness=0.06)

    mat_alu_brushed = bpy.data.materials.get("MAT_Alu_Brushed") or bpy.data.materials.new("MAT_Alu_Brushed")
    set_principled(mat_alu_brushed, base_color=(0.64, 0.67, 0.70, 1.0), metallic=0.88, roughness=0.28)

    mat_steering_silver = bpy.data.materials.get("MAT_Steering_Silver") or bpy.data.materials.new("MAT_Steering_Silver")
    set_principled(mat_steering_silver, base_color=(0.76, 0.79, 0.83, 1.0), metallic=0.94, roughness=0.16, coat=0.40, coat_rough=0.10)

    mat_glass = bpy.data.materials.get("MAT_Glass") or bpy.data.materials.new("MAT_Glass")
    set_principled(mat_glass, base_color=(0.05, 0.07, 0.09, 1.0), metallic=0.05, roughness=0.05, alpha=0.36)

    mat_seat = bpy.data.materials.get("MAT_Seat_Leather") or bpy.data.materials.new("MAT_Seat_Leather")
    set_principled(mat_seat, base_color=(0.048, 0.052, 0.058, 1.0), metallic=0.0, roughness=0.52)

    mat_int_dark = bpy.data.materials.get("MAT_Interior_Dark") or bpy.data.materials.new("MAT_Interior_Dark")
    set_principled(mat_int_dark, base_color=(0.045, 0.048, 0.054, 1.0), metallic=0.0, roughness=0.56)

    mat_door_armrest = bpy.data.materials.get("MAT_Door_Armrest_Leather") or bpy.data.materials.new("MAT_Door_Armrest_Leather")
    set_principled(mat_door_armrest, base_color=(0.040, 0.042, 0.046, 1.0), metallic=0.0, roughness=0.38, coat=0.20, coat_rough=0.28)

    mat_door_vinyl = bpy.data.materials.get("MAT_Door_Vinyl") or bpy.data.materials.new("MAT_Door_Vinyl")
    set_principled(mat_door_vinyl, base_color=(0.056, 0.059, 0.064, 1.0), metallic=0.0, roughness=0.48)

    mat_steer_leather = bpy.data.materials.get("MAT_Steering_Leather") or bpy.data.materials.new("MAT_Steering_Leather")
    set_principled(mat_steer_leather, base_color=(0.046, 0.049, 0.055, 1.0), metallic=0.0, roughness=0.50)

    mat_scroll_gloss = bpy.data.materials.get("MAT_Scroll_Gloss") or bpy.data.materials.new("MAT_Scroll_Gloss")
    set_principled(mat_scroll_gloss, base_color=(0.012, 0.013, 0.016, 1.0), metallic=0.05, roughness=0.10, coat=1.0, coat_rough=0.04)

    mat_switch_black = bpy.data.materials.get("MAT_Switch_Black") or bpy.data.materials.new("MAT_Switch_Black")
    set_principled(mat_switch_black, base_color=(0.015, 0.017, 0.020, 1.0), metallic=0.0, roughness=0.26)

    mat_stitching = bpy.data.materials.get("MAT_Stitching") or bpy.data.materials.new("MAT_Stitching")
    set_principled(mat_stitching, base_color=(0.40, 0.42, 0.46, 1.0), metallic=0.0, roughness=0.80)

    mat_console_piano = bpy.data.materials.get("MAT_Console_Piano") or bpy.data.materials.new("MAT_Console_Piano")
    set_principled(mat_console_piano, base_color=(0.025, 0.028, 0.034, 1.0), metallic=0.05, roughness=0.16, coat=0.7, coat_rough=0.10)

    mat_headliner = bpy.data.materials.get("MAT_Headliner") or bpy.data.materials.new("MAT_Headliner")
    set_principled(mat_headliner, base_color=(0.13, 0.135, 0.145, 1.0), metallic=0.0, roughness=0.86)

    mat_plastic = bpy.data.materials.get("MAT_Plastic_Dark") or bpy.data.materials.new("MAT_Plastic_Dark")
    set_principled(mat_plastic, base_color=(0.036, 0.038, 0.042, 1.0), metallic=0.0, roughness=0.66)

    mat_charge_flap = bpy.data.materials.get("MAT_ChargePort_Flap") or bpy.data.materials.new("MAT_ChargePort_Flap")
    set_principled(mat_charge_flap, base_color=(0.035, 0.038, 0.044, 1.0), metallic=0.10, roughness=0.10, coat=1.0, coat_rough=0.05)

    ui_img = generate_screen_ui_image()
    mat_screen = build_image_material("MAT_Screen_UI", ui_img, roughness=0.14, metallic=0.0, coat=0.4, emission_strength=0.85)

    wood_img = generate_wood_trim_image()
    mat_wood = build_image_material("MAT_Wood_Trim", wood_img, roughness=0.62, metallic=0.0)

    alc_img = generate_alcantara_image()
    mat_door_alcantara = build_image_material("MAT_Door_Alcantara", alc_img, roughness=0.95, metallic=0.0)

    spk_img = generate_speaker_mesh_image()
    mat_door_speaker = build_image_material("MAT_Door_Speaker", spk_img, roughness=0.55, metallic=0.15)

    trunk_img = generate_felt_grain_image("trunk_carpet_felt", "trunk_carpet_felt.png", (0.078, 0.080, 0.084), 0.005, 0.026)
    mat_trunk_carpet = build_image_material("MAT_Trunk_Carpet", trunk_img, roughness=0.94, metallic=0.0)

    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        if obj.name.endswith("_Alcantara"):
            obj.data.materials.clear()
            obj.data.materials.append(mat_door_alcantara)
            continue
        for i, m in enumerate(list(obj.data.materials)):
            if not m:
                continue
            mn = m.name
            if mn == "primary":
                obj.data.materials[i] = mat_paint
            elif mn == "primary.001":
                obj.data.materials[i] = mat_paint_sill
            elif mn == "primary.002":
                obj.data.materials[i] = mat_paint_jamb
            elif mn in ("movsteer_1.0.1", "mirror_inside.0"):
                if "rear_bumper_movsteer" in obj.name:
                    obj.data.materials[i] = mat_plastic
                else:
                    obj.data.materials[i] = mat_chrome
            elif mn in ("glass.0", "glass.1"):
                obj.data.materials[i] = mat_glass
            elif mn == "Seat_Leather_white.0":
                obj.data.materials[i] = mat_seat
            elif mn == "aluminium2.0":
                if obj.name.startswith("door_"):
                    obj.data.materials[i] = mat_door_armrest
                elif "aluminium2_" in obj.name:
                    obj.data.materials[i] = mat_alu_brushed
                else:
                    obj.data.materials[i] = mat_int_dark
            elif mn == "Putih.0":
                if "whiteleather" in obj.name:
                    obj.data.materials[i] = mat_headliner
                elif obj.name.startswith("door_"):
                    obj.data.materials[i] = mat_door_armrest
                else:
                    obj.data.materials[i] = mat_int_dark
            elif mn == "LCDs.0":
                obj.data.materials[i] = mat_screen
            elif mn in ("JUST_BLACK.0", "Plastic.0", "dvorright.0", "front_black.0", "black_lights.0", "hitam.0"):
                if "black.002" in obj.name:
                    obj.data.materials[i] = mat_console_piano
                elif obj.name.startswith("door_"):
                    obj.data.materials[i] = mat_door_vinyl
                else:
                    set_principled(m, base_color=(0.042, 0.045, 0.050, 1.0), metallic=0.04, roughness=0.60)
            elif mn.startswith(("door_lf.", "door_rf.", "door_lr.", "door_rr.")):
                if "door_lf.0" in obj.name:
                    obj.data.materials[i] = mat_door_speaker
                else:
                    obj.data.materials[i] = mat_door_vinyl
            elif mn == "movsteer_1.0.0":
                if obj.name.startswith("door_"):
                    obj.data.materials[i] = mat_door_vinyl
                else:
                    set_principled(m, base_color=(0.045, 0.048, 0.054, 1.0), metallic=0.0, roughness=0.54)
            elif mn == "MAT_Trunk_Carpet":
                obj.data.materials[i] = mat_trunk_carpet
            elif mn == "MAT_Steering_Leather":
                obj.data.materials[i] = mat_steer_leather
            elif mn == "MAT_Steering_Silver":
                obj.data.materials[i] = mat_steering_silver
            elif mn == "MAT_Scroll_Gloss":
                obj.data.materials[i] = mat_scroll_gloss
            elif mn == "MAT_Switch_Black":
                obj.data.materials[i] = mat_switch_black
            elif mn == "MAT_Stitching":
                obj.data.materials[i] = mat_stitching

    # Assign our split OEM curved dash wood strip & OEM center console top lid materials
    wood_oem = bpy.data.objects.get("Interieur_OEM_Holz_Dekorleiste")
    if wood_oem and wood_oem.type == 'MESH':
        wood_oem.data.materials.clear()
        wood_oem.data.materials.append(mat_wood)

    cons_oem = bpy.data.objects.get("Interieur_OEM_Mittelkonsole_Deckel")
    if cons_oem and cons_oem.type == 'MESH':
        cons_oem.data.materials.clear()
        cons_oem.data.materials.append(mat_console_piano)

    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)

    used_images = set()
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        for mat in obj.data.materials:
            if mat and mat.use_nodes and mat.node_tree:
                for node in mat.node_tree.nodes:
                    if node.type == 'TEX_IMAGE' and node.image:
                        used_images.add(node.image)

    broken_imgs = []
    for img in list(bpy.data.images):
        if img not in used_images and img.name != "Render Result":
            bpy.data.images.remove(img)
            continue
        if img in used_images:
            if img.size[0] == 0 or img.size[1] == 0:
                broken_imgs.append(img.name)
            elif img.packed_file is None:
                try:
                    img.pack()
                except Exception as e:
                    broken_imgs.append(f"{img.name} ({e})")

    if broken_imgs:
        raise RuntimeError(f"Broken textures detected: {broken_imgs}")

    print(f"Texture check passed: {len(used_images)} used images, 0 broken.")

    for obj in bpy.data.objects:
        obj.hide_viewport = False
        obj.hide_render = False

    bpy.ops.wm.save_as_mainfile(filepath=FINAL_BLEND)

    root = bpy.data.objects.get("Tesla_Model_3_2020")
    if not root:
        raise RuntimeError("Root Tesla_Model_3_2020 not found!")

    win = bpy.context.window_manager.windows[0]
    area = next((a for a in win.screen.areas if a.type == 'VIEW_3D'), win.screen.areas[0])
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])

    with bpy.context.temp_override(window=win, area=area, region=region, active_object=root):
        bpy.ops.object.select_all(action='DESELECT')
        for obj in [root] + list(root.children_recursive):
            obj.select_set(True)
        bpy.context.view_layer.objects.active = root

        os.makedirs(os.path.dirname(EXPORT_GLB), exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=EXPORT_GLB,
            export_format='GLB',
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_texcoords=True,
            export_normals=True,
            export_materials='EXPORT',
            export_image_format='AUTO',
            export_draco_mesh_compression_enable=True,
            export_draco_mesh_compression_level=6,
            export_draco_position_quantization=14,
            export_draco_normal_quantization=10,
            export_draco_texcoord_quantization=12,
        )

    size_mb = os.path.getsize(EXPORT_GLB) / (1024.0 * 1024.0)
    print(f"Exported GLB: {EXPORT_GLB} -> {size_mb:.2f} MB")


if __name__ == "__main__":
    main()
