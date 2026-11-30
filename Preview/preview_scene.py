"""Renders a test cube with a set of texture maps, so a material can be judged in a real shading context.

Run by Blender in the background (the materialmaker server's `mm_preview` does this):
    blender -b --factory-startup --python preview_scene.py -- <maps> <out.png> [tiling=2] [size=512] [samples=32]

<maps> is a folder, or a path prefix such as ...\\Planks014 (files starting with it are used).
Maps are found by name, case-insensitive: *_Color / *_albedo (sRGB), *_NormalGL / *_normal (OpenGL, Y up, as Unity expects),
*_Roughness, *_Metalness / *_Metallic, *_Opacity (separate opacity map; otherwise the Color alpha is used), *_metal_smoothness (RGB metal, alpha smoothness), *_Emission.
Every cube face shows `tiling` x `tiling` repeats (default 2) of the texture, so seams and repeats show.
"""
import glob
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
maps_arg, out_path = argv[0], argv[1]
tiling = float(argv[2]) if len(argv) > 2 else 2.0
size = int(argv[3]) if len(argv) > 3 else 512
samples = int(argv[4]) if len(argv) > 4 else 32


def find_maps(arg):
    if os.path.isdir(arg):
        files = glob.glob(os.path.join(arg, '*.png'))
    else:
        files = glob.glob(arg + '*.png')
    found = {}
    rules = [('color', ('_color.png', '_albedo.png', '_basecolor.png', '_diffuse.png')),
             ('normal', ('_normalgl.png', '_normal.png')),
             ('rough', ('_roughness.png', '_rough.png')),
             ('metal', ('_metalness.png', '_metallic.png', '_metal.png')),
             ('metal_smooth', ('_metal_smoothness.png',)),
             ('emission', ('_emission.png', '_emissive.png')),
             ('opacity', ('_opacity.png',))]
    for f in sorted(files):
        low = os.path.basename(f).lower()
        for key, sufs in rules:
            if low.endswith(sufs) and key not in found:
                found[key] = f
    return found


maps = find_maps(maps_arg)
print('MAPS', {k: os.path.basename(v) for k, v in maps.items()})
if 'color' not in maps:
    print('ERROR no colour/albedo map found for', maps_arg)
    sys.exit(2)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---- cube with a full 0..1 UV on every face, oriented so "up" in the texture is up in the world
bpy.ops.mesh.primitive_cube_add(size=2)
cube = bpy.context.active_object
bm = bmesh.new()
bm.from_mesh(cube.data)
uv = bm.loops.layers.uv.verify()      # the cube already has a default UV map: reuse it (a second one would be ignored by the material)
for face in bm.faces:
    n = face.normal
    if abs(n.z) > 0.9:
        u_axis, v_axis = Vector((1, 0, 0)), Vector((0, 1, 0))
    else:
        u_axis, v_axis = Vector((0, 0, 1)).cross(n).normalized(), Vector((0, 0, 1))
    for loop in face.loops:
        p = loop.vert.co
        loop[uv].uv = (p.dot(u_axis) / 2 + 0.5, p.dot(v_axis) / 2 + 0.5)
bm.to_mesh(cube.data)
bm.free()
for poly in cube.data.polygons:
    poly.use_smooth = False

# ---- material
mat = bpy.data.materials.new('Preview')
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputMaterial')
bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
texco = nt.nodes.new('ShaderNodeTexCoord')
mapping = nt.nodes.new('ShaderNodeMapping')
mapping.inputs['Scale'].default_value = (tiling, tiling, 1)
nt.links.new(texco.outputs['UV'], mapping.inputs['Vector'])


def image_node(path, colorspace):
    node = nt.nodes.new('ShaderNodeTexImage')
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = colorspace
    node.image = img
    node.interpolation = 'Linear'
    node.extension = 'REPEAT'
    nt.links.new(mapping.outputs['Vector'], node.inputs['Vector'])
    return node


col = image_node(maps['color'], 'sRGB')
nt.links.new(col.outputs['Color'], bsdf.inputs['Base Color'])
# glass mode: the Color map has real transparency (alpha < 1 somewhere) -> alpha drives the surface, a checkered floor shows through
# opacity comes from a separate *_Opacity map when there is one (the standard), otherwise from the Color alpha
op_node = None
if 'opacity' in maps:
    op_node = image_node(maps['opacity'], 'Non-Color')
    px = op_node.image.pixels[0::4]
else:
    px = col.image.pixels[3::4]
glass = min(px) < 0.98
print('GLASS' if glass else 'OPAQUE', 'min opacity %.2f' % min(px), '(separate map)' if op_node else '(Color alpha)')
# back faces are culled, like the game's URP material (_Cull 2). Cycles ignores the material flag, so hide back faces with the alpha too.
mat.use_backface_culling = True
geo = nt.nodes.new('ShaderNodeNewGeometry')
front = nt.nodes.new('ShaderNodeMath')
front.operation = 'SUBTRACT'
front.inputs[0].default_value = 1.0
nt.links.new(geo.outputs['Backfacing'], front.inputs[1])
if glass:
    keep = nt.nodes.new('ShaderNodeMath')
    keep.operation = 'MULTIPLY'
    if op_node:
        bw = nt.nodes.new('ShaderNodeRGBToBW')
        nt.links.new(op_node.outputs['Color'], bw.inputs['Color'])
        nt.links.new(bw.outputs['Val'], keep.inputs[0])
    else:
        nt.links.new(col.outputs['Alpha'], keep.inputs[0])
    nt.links.new(front.outputs['Value'], keep.inputs[1])
    nt.links.new(keep.outputs['Value'], bsdf.inputs['Alpha'])
    mat.blend_method = 'BLEND' if hasattr(mat, 'blend_method') else None
if 'normal' in maps:
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nm.space = 'TANGENT'
    nrm = image_node(maps['normal'], 'Non-Color')
    nt.links.new(nrm.outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
if 'rough' in maps:
    r = image_node(maps['rough'], 'Non-Color')
    nt.links.new(r.outputs['Color'], bsdf.inputs['Roughness'])
elif 'metal_smooth' in maps:
    ms = image_node(maps['metal_smooth'], 'Non-Color')
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(ms.outputs['Alpha'], inv.inputs[1])
    nt.links.new(inv.outputs['Value'], bsdf.inputs['Roughness'])
    nt.links.new(ms.outputs['Color'], bsdf.inputs['Metallic'])
else:
    bsdf.inputs['Roughness'].default_value = 0.6
if 'metal' in maps:
    m = image_node(maps['metal'], 'Non-Color')
    nt.links.new(m.outputs['Color'], bsdf.inputs['Metallic'])
if 'emission' in maps:
    e = image_node(maps['emission'], 'sRGB')
    nt.links.new(e.outputs['Color'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = 1.0
cube.data.materials.append(mat)
if glass:
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, -1.02))
    floor = bpy.context.active_object
    fm = bpy.data.materials.new('Floor')
    fm.use_nodes = True
    ftree = fm.node_tree
    fb = ftree.nodes['Principled BSDF']
    chk = ftree.nodes.new('ShaderNodeTexChecker')
    chk.inputs['Scale'].default_value = 14
    chk.inputs['Color1'].default_value = (0.95, 0.88, 0.72, 1)
    chk.inputs['Color2'].default_value = (0.55, 0.32, 0.18, 1)
    ftree.links.new(chk.outputs['Color'], fb.inputs['Base Color'])
    fb.inputs['Roughness'].default_value = 0.9
    floor.data.materials.append(fm)

# ---- light, camera, world (a 3/4 view like Material Maker's own cube)
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
sun.data.energy = 3.5
sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
scene.collection.objects.link(sun)
fill = bpy.data.objects.new('Fill', bpy.data.lights.new('Fill', 'AREA'))
fill.data.energy = 80
fill.data.size = 4
fill.location = (-4, -3, 2)
fill.rotation_euler = (math.radians(70), 0, math.radians(-50))
scene.collection.objects.link(fill)
world = bpy.data.worlds.new('World')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.35, 0.37, 0.42, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6
scene.world = world
target = bpy.data.objects.new('Target', None)
scene.collection.objects.link(target)
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
cam.location = (4.6, -5.4, 3.6)
cam.data.lens = 65
scene.collection.objects.link(cam)
track = cam.constraints.new('TRACK_TO')
track.target = target
track.track_axis = 'TRACK_NEGATIVE_Z'
track.up_axis = 'UP_Y'
scene.camera = cam

# ---- render
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = samples
scene.cycles.use_denoising = False
scene.render.resolution_x = scene.render.resolution_y = size
scene.render.film_transparent = False
scene.cycles.transparent_max_bounces = 16
scene.view_settings.view_transform = 'Standard'
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = out_path
os.makedirs(os.path.dirname(out_path), exist_ok=True)
bpy.ops.render.render(write_still=True)
print('RENDERED', out_path)
