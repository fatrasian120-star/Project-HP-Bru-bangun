import bpy
import math
import json
import os
from mathutils import Vector

with open("project_config.json", "r", encoding="utf-8") as f:
    CFG = json.load(f)

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def setup_render(preview_only=False):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.samples = 32 if preview_only else 64
    scene.render.resolution_x = CFG["resolution"]["width"]
    scene.render.resolution_y = CFG["resolution"]["height"]
    scene.render.resolution_percentage = 70 if preview_only else 100
    scene.render.fps = CFG["fps"]
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'

    # Pillar 6: AgX Color Management
    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        scene.view_settings.view_transform = 'Filmic'
    scene.view_settings.exposure = 0.0

    # Pillar 4: Motion Blur
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = CFG["realism_6_pillars"]["4_camera_and_lens_effects"]["motion_blur_shutter"]

    # Pillar 6: Compositor (Fog Glow subtle)
    scene.use_nodes = True
    tree = scene.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    rl = nodes.new("CompositorNodeRLayers")
    glare = nodes.new("CompositorNodeGlare")
    glare.glare_type = 'FOG_GLOW'
    glare.quality = 'MEDIUM'
    glare.threshold = 2.0
    glare.size = 6
    glare.mix = -0.85

    comp = nodes.new("CompositorNodeComposite")
    links.new(rl.outputs["Image"], glare.inputs["Image"])
    links.new(glare.outputs["Image"], comp.inputs["Image"])

def make_imperfect_material(
    name,
    base_rgba,
    rough_min=0.55,
    rough_max=0.90,
    bump_str=0.08,
    noise_scale=18.0,
    sss_weight=0.0,
    sss_scale=0.008,
    emission_rgba=None,
    emission_strength=0.0,
    metallic=0.0
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base_rgba
    bsdf.inputs["Metallic"].default_value = metallic

    if "Subsurface Weight" in bsdf.inputs and sss_weight > 0:
        bsdf.inputs["Subsurface Weight"].default_value = sss_weight
    if "Subsurface Scale" in bsdf.inputs and sss_weight > 0:
        bsdf.inputs["Subsurface Scale"].default_value = sss_scale
    if "Emission Color" in bsdf.inputs and emission_rgba is not None:
        bsdf.inputs["Emission Color"].default_value = emission_rgba
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    tex_coord = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.65

    map_r = nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = 0.2
    map_r.inputs["From Max"].default_value = 0.8
    map_r.inputs["To Min"].default_value = rough_min
    map_r.inputs["To Max"].default_value = rough_max

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_str
    bump.inputs["Distance"].default_value = 0.004

    links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], map_r.inputs["Value"])
    links.new(map_r.outputs["Result"], bsdf.inputs["Roughness"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat

def add_bevel(obj, width=0.004, segments=3):
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = width
    bev.segments = segments
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(30)
    bev.use_clamp_overlap = True

def build_humanized_raka(mat_skin, mat_shirt, mat_hair):
    # Head (slightly elongated oval, humanized proportions)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=0.115, location=(0.25, 0.45, 0.68))
    head = bpy.context.active_object
    head.name = "Raka_Head"
    head.scale = (0.88, 1.04, 1.15)
    bpy.ops.object.transform_apply(scale=True)
    head.data.materials.append(mat_skin)
    bpy.ops.object.shade_smooth()

    # Subtle nose bridge
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.29, 0.35, 0.685))
    nose = bpy.context.active_object
    nose.name = "Raka_Nose"
    nose.scale = (0.024, 0.036, 0.045)
    bpy.ops.object.transform_apply(scale=True)
    nose.data.materials.append(mat_skin)
    add_bevel(nose, 0.008, 3)
    bpy.ops.object.shade_smooth()

    # Hair cap
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=0.122, location=(0.245, 0.47, 0.72))
    hair = bpy.context.active_object
    hair.name = "Raka_Hair"
    hair.scale = (0.92, 1.04, 0.86)
    bpy.ops.object.transform_apply(scale=True)
    hair.data.materials.append(mat_hair)
    bpy.ops.object.shade_smooth()

    # Neck
    bpy.ops.mesh.primitive_cylinder_add(radius=0.048, depth=0.09, location=(0.25, 0.34, 0.60))
    neck = bpy.context.active_object
    neck.name = "Raka_Neck"
    neck.rotation_euler = (math.radians(78), 0.0, 0.0)
    neck.data.materials.append(mat_skin)
    bpy.ops.object.shade_smooth()

    # Torso / shoulders
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.24, 0.14, 0.56))
    torso = bpy.context.active_object
    torso.name = "Raka_Torso"
    torso.scale = (0.42, 0.36, 0.20)
    bpy.ops.object.transform_apply(scale=True)
    torso.data.materials.append(mat_shirt)
    add_bevel(torso, 0.045, 4)
    bpy.ops.object.shade_smooth()

    # Right upper arm + forearm + palm + 5 separated fingers reaching nightstand
    arm_pivot = bpy.data.objects.new("Raka_ArmPivot", None)
    bpy.context.scene.collection.objects.link(arm_pivot)
    arm_pivot.location = (0.42, 0.25, 0.59)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.038, depth=0.28, location=(0.54, 0.32, 0.59))
    upper_arm = bpy.context.active_object
    upper_arm.name = "Raka_UpperArm"
    upper_arm.rotation_euler = (math.radians(90), 0.0, math.radians(-62))
    upper_arm.data.materials.append(mat_shirt)
    bpy.ops.object.shade_smooth()
    upper_arm.parent = arm_pivot

    bpy.ops.mesh.primitive_cylinder_add(radius=0.030, depth=0.26, location=(0.74, 0.41, 0.61))
    forearm = bpy.context.active_object
    forearm.name = "Raka_Forearm"
    forearm.rotation_euler = (math.radians(90), 0.0, math.radians(-78))
    forearm.data.materials.append(mat_skin)
    bpy.ops.object.shade_smooth()
    forearm.parent = arm_pivot

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.88, 0.44, 0.618))
    palm = bpy.context.active_object
    palm.name = "Raka_Palm"
    palm.scale = (0.078, 0.070, 0.024)
    bpy.ops.object.transform_apply(scale=True)
    palm.data.materials.append(mat_skin)
    add_bevel(palm, 0.008, 3)
    palm.parent = arm_pivot

    for i, offset_y in enumerate([-0.026, -0.010, 0.006, 0.021, 0.034]):
        length = 0.050 if i == 2 else (0.044 if i in (1, 3) else 0.034)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.0075, depth=length, location=(0.935, 0.44 + offset_y, 0.618))
        finger = bpy.context.active_object
        finger.name = f"Raka_Finger_{i+1}"
        finger.rotation_euler = (0.0, math.radians(82), math.radians(-6 + i * 3))
        finger.data.materials.append(mat_skin)
        bpy.ops.object.shade_smooth()
        finger.parent = arm_pivot

    return head, torso, arm_pivot

def build_scene():
    reset_scene()
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0

    # Pillar 1: Lighting & Shadows (Nishita Sky + Window Area Key Light with Spread)
    world = bpy.data.worlds.new("MorningWorld")
    scene.world = world
    world.use_nodes = True
    wnodes = world.node_tree.nodes
    wlinks = world.node_tree.links
    wnodes.clear()
    w_out = wnodes.new("ShaderNodeOutputWorld")
    w_bg = wnodes.new("ShaderNodeBackground")
    w_sky = wnodes.new("ShaderNodeTexSky")
    w_sky.sky_type = 'NISHITA'
    w_sky.sun_disc = False
    w_bg.inputs["Strength"].default_value = 0.25
    wlinks.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
    wlinks.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    # Window key light (warm 4100K, spread 75 deg)
    key_data = bpy.data.lights.new(name="WindowKeyLight", type='AREA')
    key_data.shape = 'RECTANGLE'
    key_data.size = 1.2
    key_data.size_y = 0.8
    key_data.energy = 110.0
    key_data.color = (1.0, 0.85, 0.68)
    if hasattr(key_data, "spread"):
        key_data.spread = math.radians(75)
    key_obj = bpy.data.objects.new(name="WindowKeyLight", object_data=key_data)
    scene.collection.objects.link(key_obj)
    key_obj.location = Vector((-1.15, 0.45, 1.45))
    key_dir = (Vector((0.55, 0.44, 0.60)) - key_obj.location).normalized()
    key_obj.rotation_euler = key_dir.to_track_quat('-Z', 'Y').to_euler()

    # Materials (Pillar 2: Surface Imperfections & SSS)
    mat_wall = make_imperfect_material("WallMat", (0.72, 0.68, 0.62, 1.0), 0.78, 0.95, 0.06, 12.0)
    mat_wood = make_imperfect_material("WoodMat", (0.36, 0.21, 0.11, 1.0), 0.55, 0.82, 0.12, 22.0)
    mat_bed = make_imperfect_material("BedMat", (0.52, 0.58, 0.66, 1.0), 0.78, 0.95, 0.12, 28.0)
    mat_pillow = make_imperfect_material("PillowMat", (0.78, 0.75, 0.70, 1.0), 0.75, 0.92, 0.08, 24.0)
    mat_shirt = make_imperfect_material("ShirtMat", (0.22, 0.29, 0.38, 1.0), 0.80, 0.95, 0.10, 35.0)
    mat_hair = make_imperfect_material("HairMat", (0.06, 0.05, 0.04, 1.0), 0.50, 0.78, 0.08, 40.0)
    mat_skin = make_imperfect_material("SkinMat", (0.76, 0.54, 0.41, 1.0), 0.42, 0.68, 0.04, 30.0, sss_weight=0.25, sss_scale=0.008)
    mat_phone_body = make_imperfect_material("PhoneBodyMat", (0.05, 0.06, 0.08, 1.0), 0.18, 0.34, 0.02, 40.0, metallic=0.6)
    mat_phone_screen = make_imperfect_material(
        "PhoneScreenMat",
        (0.08, 0.12, 0.18, 1.0),
        0.06,
        0.14,
        0.005,
        20.0,
        emission_rgba=(0.45, 0.68, 0.95, 1.0),
        emission_strength=1.2
    )

    # Room backdrop & floor
    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(0.0, 1.55, 1.5))
    wall = bpy.context.active_object
    wall.name = "BackWall"
    wall.rotation_euler = (math.radians(90), 0.0, 0.0)
    wall.data.materials.append(mat_wall)

    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "Floor"
    floor.data.materials.append(mat_wood)

    # Bed & pillow (Pillar 3: Real-world scale + bevel)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.25))
    bed = bpy.context.active_object
    bed.name = "Bed"
    bed.scale = (1.6, 2.0, 0.5)
    bpy.ops.object.transform_apply(scale=True)
    bed.data.materials.append(mat_bed)
    add_bevel(bed, 0.018, 3)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.25, 0.46, 0.54))
    pillow = bpy.context.active_object
    pillow.name = "Pillow"
    pillow.scale = (0.58, 0.38, 0.12)
    bpy.ops.object.transform_apply(scale=True)
    pillow.data.materials.append(mat_pillow)
    add_bevel(pillow, 0.035, 4)

    # Nightstand
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.05, 0.45, 0.30))
    stand = bpy.context.active_object
    stand.name = "Nightstand"
    stand.scale = (0.45, 0.45, 0.60)
    bpy.ops.object.transform_apply(scale=True)
    stand.data.materials.append(mat_wood)
    add_bevel(stand, 0.004, 3)

    # Phone on nightstand
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.98, 0.44, 0.606))
    phone = bpy.context.active_object
    phone.name = "Phone_Body"
    phone.scale = (0.075, 0.15, 0.010)
    bpy.ops.object.transform_apply(scale=True)
    phone.data.materials.append(mat_phone_body)
    add_bevel(phone, 0.002, 2)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.98, 0.44, 0.612))
    screen = bpy.context.active_object
    screen.name = "Phone_Screen"
    screen.scale = (0.068, 0.138, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    screen.data.materials.append(mat_phone_screen)

    # Build humanized character Raka
    head, torso, arm_pivot = build_humanized_raka(mat_skin, mat_shirt, mat_hair)

    # Pillar 4: Camera & Lens Effects (DOF + Bezier + Breathing)
    cam_data = bpy.data.cameras.new("MainCamera")
    cam_data.lens = CFG["realism_6_pillars"]["4_camera_and_lens_effects"]["focal_length_mm"]
    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = head
    cam_data.dof.aperture_fstop = 4.5
    cam_obj = bpy.data.objects.new("MainCamera", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = Vector((0.48, -0.95, 1.18))
    target = Vector((0.58, 0.42, 0.62))
    direction = (target - cam_obj.location).normalized()
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam_obj

    # Pillar 5: Animation Physics (Anticipation + Follow-through + Secondary breathing)
    total_frames = CFG["target_duration_sec"] * CFG["fps"]
    scene.frame_start = 1
    scene.frame_end = total_frames

    arm_pivot.rotation_euler.z = math.radians(-8)
    arm_pivot.keyframe_insert(data_path="rotation_euler", frame=1)
    arm_pivot.rotation_euler.z = math.radians(4)
    arm_pivot.keyframe_insert(data_path="rotation_euler", frame=85)
    arm_pivot.rotation_euler.z = math.radians(-2)
    arm_pivot.keyframe_insert(data_path="rotation_euler", frame=180)

    torso.scale.z = 0.20
    torso.keyframe_insert(data_path="scale", frame=1)
    torso.scale.z = 0.215
    torso.keyframe_insert(data_path="scale", frame=45)
    torso.scale.z = 0.20
    torso.keyframe_insert(data_path="scale", frame=90)

    for obj in (arm_pivot, torso):
        if obj.animation_data and obj.animation_data.action:
            for fc in obj.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'BEZIER'
                    kp.easing = 'AUTO'

def render_still_preview(out_path="renders/preview/still_preview.png"):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    build_scene()                    # <-- 1. Bangun scene dulu (termasuk reset_scene)
    setup_render(preview_only=True)  # <-- 2. Baru terapkan Cycles, resolusi 720x1280, AgX, Compositor
    bpy.context.scene.frame_set(85)
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)

if __name__ == "__main__":
    render_still_preview()
