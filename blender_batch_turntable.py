"""Blender 4.2-4.5+ Headless CAD STL/OBJ Studio Turntable & Hero Renderer (MIT).

Usage:
    blender -b --python blender_batch_turntable.py -- --input model.stl --out ./renders --views 4 --samples 48

Features:
- Auto-normalizes millimeter CAD imports (mm -> m), centers XY, and grounds cleanly on Z=0
- Enables Cycles OptiX GPU acceleration automatically when available (falls back gracefully to CUDA/CPU)
- Sets AgX Medium High Contrast color management + dark Keynote 3-point studio softbox lighting
- Applies a clean zero-texture procedural matte FDM/industrial satin shader
- Renders multi-angle hero PNGs (default 4 orthographic-safe 3/4 angles or full 360-degree turntable frames)
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    ap = argparse.ArgumentParser(description="Headless Blender 4.2-4.5+ CAD STL/OBJ studio renderer.")
    ap.add_argument("--input", required=True, help="Path to .stl or .obj file")
    ap.add_argument("--out", default="./turntable_out", help="Output folder for PNG frames")
    ap.add_argument("--views", type=int, default=4, help="Number of evenly spaced 360-degree angles (e.g., 4 or 36)")
    ap.add_argument("--res", type=int, default=1200, help="Square resolution width/height (px)")
    ap.add_argument("--samples", type=int, default=48, help="Cycles samples per frame")
    ap.add_argument("--color", default="0.16,0.19,0.24", help="Base RGB color (0-1 comma-separated)")
    return ap.parse_args(argv)


def configure_cycles_gpu(scene, samples: int, res: int):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.25

    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        for dev_type in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                cp.compute_device_type = dev_type
                cp.get_devices()
                gpu_found = False
                for d in cp.devices:
                    if d.type != "CPU":
                        d.use = True
                        gpu_found = True
                    else:
                        d.use = False
                if gpu_found:
                    scene.cycles.device = "GPU"
                    return dev_type
            except Exception:
                continue
    scene.cycles.device = "CPU"
    return "CPU"


def import_and_normalize(path: Path):
    ext = path.suffix.lower()
    if ext == ".stl":
        bpy.ops.wm.stl_import(filepath=str(path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        raise ValueError(f"Unsupported format: {ext} (use .stl or .obj)")

    objs = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    if not objs:
        raise RuntimeError("No mesh objects imported")

    # Join if multiple meshes
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active

    # Auto-detect millimeter CAD scale (> 1.5m max dimension -> scale 0.001)
    max_dim = max(obj.dimensions)
    if max_dim > 1.5:
        obj.scale = (0.001, 0.001, 0.001)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Center XY and ground Z=0
    bpy.context.view_layer.update()
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    cx = 0.5 * (min(v.x for v in corners) + max(v.x for v in corners))
    cy = 0.5 * (min(v.y for v in corners) + max(v.y for v in corners))
    min_z = min(v.z for v in corners)
    obj.location.x -= cx
    obj.location.y -= cy
    obj.location.z -= min_z
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    # Smooth normals with sharp angle preservation
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(32.0))
    except Exception:
        bpy.ops.object.shade_flat()
    return obj


def make_studio_material(rgb):
    mat = bpy.data.materials.new("ProceduralSatinPLA")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    bsdf.inputs["Roughness"].default_value = 0.38
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.55

    # Subtle 0.2mm Z-axis procedural FDM micro-bands
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 420.0
    wave.inputs["Distortion"].default_value = 0.2
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.0002

    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_studio(obj):
    radius = max(0.03, max(obj.dimensions))
    center_z = obj.dimensions.z * 0.48

    # Studio backdrop floor
    bpy.ops.mesh.primitive_plane_add(size=radius * 24.0, location=(0, 0, 0))
    floor = bpy.context.active_object
    fmat = bpy.data.materials.new("StudioFloor")
    fmat.use_nodes = True
    bsdf = fmat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.045, 0.06, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.55
    floor.data.materials.append(fmat)

    # Dark world ambient
    world = bpy.context.scene.world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.025, 0.03, 0.045, 1.0)
        bg.inputs["Strength"].default_value = 0.45

    def add_area(name, loc, target, energy, size, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = Vector(target) - lo.location
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    # Scale light power smoothly with scene radius squared
    e_scale = (radius / 0.1) ** 2
    tgt = (0, 0, center_z)
    add_area("KeyLight", (radius * 2.2, -radius * 2.4, radius * 2.4), tgt, 14.0 * e_scale, radius * 2.2, (1.0, 0.97, 0.93))
    add_area("RimLight", (-radius * 2.0, radius * 2.5, radius * 2.0), tgt, 10.0 * e_scale, radius * 1.8, (0.82, 0.90, 1.0))
    add_area("FillLight", (-radius * 2.6, -radius * 1.2, radius * 1.1), tgt, 4.0 * e_scale, radius * 2.8, (0.94, 0.97, 1.0))

    # Camera + Track-To pivot
    pivot = bpy.data.objects.new("CameraPivot", None)
    bpy.context.collection.objects.link(pivot)
    pivot.location = (0, 0, center_z)

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 65.0
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.parent = pivot
    cam_obj.location = (0, -radius * 2.6, radius * 1.35)
    c = cam_obj.constraints.new(type="TRACK_TO")
    c.target = pivot
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    bpy.context.scene.camera = cam_obj
    return pivot


def main():
    args = parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world

    dev = configure_cycles_gpu(bpy.context.scene, args.samples, args.res)
    obj = import_and_normalize(Path(args.input).resolve())
    rgb = [float(x.strip()) for x in args.color.split(",")]
    mat = make_studio_material(rgb)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    pivot = build_studio(obj)

    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    n_views = max(1, args.views)
    for i in range(n_views):
        angle = math.radians(35.0 + (360.0 * i / n_views))
        pivot.rotation_euler = (0.0, 0.0, angle)
        out_path = out_dir / f"view_{i + 1:02d}.png"
        bpy.context.scene.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED [{dev}] {out_path.name} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
