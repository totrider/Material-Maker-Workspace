"""Shows a cubemap strip in two ways, so it can be judged like the game's shaders use it. Run by Blender in the background
(the materialmaker server's `mm_cubemap_preview` does this):
    blender -b --factory-startup --python cubemap_preview.py -- <strip.png> <out_prefix> [size=512]

Strip = six square faces side by side: +X -X +Y -Y +Z -Z (what Unity imports as a cube texture).
  <out_prefix>_cube.png  a cube where every face shows its own part of the strip (unlit), so continuity across the cube edges can be seen
  <out_prefix>_ball.png  a mirror ball that reflects the cubemap, as the retro shaders sample it (reflection vector)
Also writes <out_prefix>_testcube.obj: the same cube as a mesh (UVs = the strip layout) to load as a custom mesh in other tools.
Face directions: +X (1,-t,-s) -X (-1,-t,s) +Y (s,1,t) -Y (s,-1,-t) +Z (s,-t,1) -Z (-s,-t,-1), s = left to right, t = top to bottom.
"""
import math
import os
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
strip_path, prefix = args[0], args[1]
size = int(args[2]) if len(args) > 2 else 512
os.makedirs(os.path.dirname(prefix) or '.', exist_ok=True)

img = bpy.data.images.load(strip_path)
img.colorspace_settings.name = 'sRGB'
img.pack()
W, H = img.size
F = H
raw = bpy.data.images.load(strip_path)
raw.colorspace_settings.name = 'Non-Color'
a = np.array(raw.pixels[:], dtype=np.float64).reshape(H, W, 4)[::-1][:, :, :3]      # top row first, encoded values

# face (s,t) of a vertex position, the inverse of the direction table
INV = [lambda p: (-p.z, -p.y), lambda p: (p.z, -p.y), lambda p: (p.x, p.z), lambda p: (p.x, -p.z), lambda p: (p.x, -p.y), lambda p: (-p.x, -p.y)]
NORMALS = [Vector(v) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]


def cube_mesh(name):
    """Cube in cubemap space (x right, y up, z forward) with the strip layout as UVs."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    for k, n in enumerate(NORMALS):
        up = Vector((0, 1, 0)) if abs(n.y) < 0.5 else Vector((0, 0, 1))
        right = up.cross(n)
        corners = [n - right - up, n + right - up, n + right + up, n - right + up]     # counter-clockwise seen from outside
        verts = [bm.verts.new(c) for c in corners]
        face = bm.faces.new(verts)
        if face.normal.dot(n) < 0:
            face.normal_flip()
        for loop in face.loops:
            s, t = INV[k](loop.vert.co)
            loop[uv].uv = ((k + (s + 1) / 2) / 6, 1 - (t + 1) / 2)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def write_obj(path):
    lines = ['# test cube: UVs follow the cubemap strip layout (+X -X +Y -Y +Z -Z); v up']
    vi = 1
    mesh = cube_mesh('tmp')
    uvl = mesh.uv_layers.active.data
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            lines.append('v %.4f %.4f %.4f' % (v.x, v.y, v.z))
        for li in poly.loop_indices:
            u = uvl[li].uv
            lines.append('vt %.5f %.5f' % (u.x, u.y))
        n = poly.normal
        lines.append('vn %.1f %.1f %.1f' % (n.x, n.y, n.z))
        idx = [vi + i for i in range(4)]
        lines.append('f ' + ' '.join('%d/%d/%d' % (i, i, (vi - 1) // 4 + 1) for i in idx))
        vi += 4
    open(path, 'w').write('\n'.join(lines) + '\n')


write_obj(prefix + '_testcube.obj')


def setup_render(scene, out):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.view_settings.view_transform = 'Standard'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = out


def camera(scene, loc, lens=60):
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    cam.location = loc
    cam.data.lens = lens
    scene.collection.objects.link(cam)
    target = bpy.data.objects.new('Target', None)
    scene.collection.objects.link(target)
    t = cam.constraints.new('TRACK_TO')
    t.target = target
    t.track_axis = 'TRACK_NEGATIVE_Z'
    t.up_axis = 'UP_Y'
    scene.camera = cam


# ---- 1. cube, unlit, every face its own cell of the strip
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
ob = bpy.data.objects.new('Cube', cube_mesh('Cube'))
scene.collection.objects.link(ob)
mat = bpy.data.materials.new('m')
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputMaterial')
em = nt.nodes.new('ShaderNodeEmission')
tex = nt.nodes.new('ShaderNodeTexImage')
img2 = bpy.data.images.load(strip_path)
img2.colorspace_settings.name = 'sRGB'
tex.image = img2
tex.interpolation = 'Closest'
tex.extension = 'EXTEND'
nt.links.new(tex.outputs['Color'], em.inputs['Color'])
nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
ob.data.materials.append(mat)
world = bpy.data.worlds.new('w')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.08, 0.08, 0.1, 1)
scene.world = world
camera(scene, (3.6, 4.2, 3.0))                  # y is up in cubemap space: a 3/4 view from above
setup_render(scene, prefix + '_cube.png')
bpy.ops.render.render(write_still=True)
print('RESULT cube', prefix + '_cube.png')

# ---- 2. mirror ball in the cubemap, via an equirectangular copy of the strip
EW, EH = 1024, 512
u = (np.arange(EW) + 0.5) / EW
v = (np.arange(EH) + 0.5) / EH
U, V = np.meshgrid(u, v)
lon = (U - 0.5) * 2 * math.pi
lat = (V - 0.5) * math.pi                       # row 0 of the array = bottom of the environment image (Blender), flipped below
bx = np.cos(lat) * np.cos(lon)
by_ = np.cos(lat) * np.sin(lon)
bz = np.sin(lat)
# Blender world -> cubemap space: up (Blender z) -> y, Blender y -> z, Blender x -> x (a rotation: no mirroring)
gx, gy, gz = bx, bz, by_
d = np.stack([gx, gy, gz], axis=-1)
ad = np.abs(d)
face = np.argmax(ad, axis=-1)
sgn = np.sign(np.take_along_axis(d, face[..., None], axis=-1))[..., 0]
k = np.where(face == 0, np.where(sgn > 0, 0, 1), np.where(face == 1, np.where(sgn > 0, 2, 3), np.where(sgn > 0, 4, 5)))
ma = np.take_along_axis(ad, face[..., None], axis=-1)[..., 0]
x, y, z = gx, gy, gz
s = np.select([k == 0, k == 1, k == 2, k == 3, k == 4, k == 5], [-z, z, x, x, x, -x]) / ma
t = np.select([k == 0, k == 1, k == 2, k == 3, k == 4, k == 5], [-y, -y, z, -z, -y, -y]) / ma
col = k * F + np.clip((s + 1) / 2 * F - 0.5, 0, F - 1)
row = np.clip((t + 1) / 2 * F - 0.5, 0, F - 1)
c0 = np.floor(col).astype(int)
r0 = np.floor(row).astype(int)
fc, fr = col - c0, row - r0
c1 = np.minimum(c0 + 1, (k + 1) * F - 1)
r1 = np.minimum(r0 + 1, F - 1)
samp = lambda r, c: a[r, c]
env = (samp(r0, c0) * ((1 - fc) * (1 - fr))[..., None] + samp(r0, c1) * (fc * (1 - fr))[..., None]
       + samp(r1, c0) * ((1 - fc) * fr)[..., None] + samp(r1, c1) * (fc * fr)[..., None])
rgba = np.concatenate([env, np.ones((EH, EW, 1))], axis=-1)
bpy.ops.wm.read_factory_settings(use_empty=True)           # (a reset removes images, so the environment image is made after it)
scene = bpy.context.scene
envimg = bpy.data.images.new('env', EW, EH, alpha=True)
envimg.colorspace_settings.name = 'sRGB'
envimg.pixels = rgba.astype(np.float32).ravel().tolist()
world = bpy.data.worlds.new('w')
world.use_nodes = True
wt = world.node_tree
wt.nodes.clear()
bgn = wt.nodes.new('ShaderNodeBackground')
wout = wt.nodes.new('ShaderNodeOutputWorld')
envn = wt.nodes.new('ShaderNodeTexEnvironment')
envn.image = envimg
envn.interpolation = 'Linear'
wt.links.new(envn.outputs['Color'], bgn.inputs['Color'])
wt.links.new(bgn.outputs['Background'], wout.inputs['Surface'])
scene.world = world
bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=96, ring_count=48)
ball = bpy.context.active_object
bpy.ops.object.shade_smooth()
bm_ = bpy.data.materials.new('mirror')
bm_.use_nodes = True
bn = bm_.node_tree
bn.nodes.clear()
o2 = bn.nodes.new('ShaderNodeOutputMaterial')
gl = bn.nodes.new('ShaderNodeBsdfGlossy')
gl.inputs['Roughness'].default_value = 0.0
bn.links.new(gl.outputs['BSDF'], o2.inputs['Surface'])
ball.data.materials.append(bm_)
camera(scene, (0, -5.5, 0.0), lens=70)
setup_render(scene, prefix + '_ball.png')
bpy.ops.render.render(write_still=True)
print('RESULT ball', prefix + '_ball.png')
print('RESULT obj', prefix + '_testcube.obj')
