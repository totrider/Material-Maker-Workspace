"""Cubemap helper, run by Blender in the background (the materialmaker server's `mm_cubemap` does this):
    blender -b --factory-startup --python cubemap_tools.py -- <src.png> <out_strip.png> [face=64] [layout=cross|grid]

Takes the square export of a cubemap graph (six square face cells arranged as an unfolded cross in a 4 x 4 grid: +Y above +Z, -X +Z +X -Z in a row, -Y below +Z),
resamples it to a horizontal strip of six face x face tiles (the layout Unity imports as a cubemap), saves it, then checks that the
cube is seamless (every edge pixel against the nearest pixel of the neighbouring face) and writes a cross-layout picture to look at.
Prints lines starting with RESULT.
"""
import os
import sys

import bpy
import numpy as np

src, out = sys.argv[sys.argv.index('--') + 1:][:2]
rest = sys.argv[sys.argv.index('--') + 3:]
F = int(rest[0]) if rest else 64
LAYOUT = rest[1] if len(rest) > 1 else 'cross'      # 'cross': unfolded cross with a gutter (current graphs); 'grid': reading order, no gutter (first version)


def load(path):
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = 'Non-Color'            # raw encoded values: no colour conversion on the way through
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float64).reshape(h, w, 4)[::-1]
    return a


def save(arr, path):
    h, w, _ = arr.shape
    img = bpy.data.images.new('out', w, h, alpha=True)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels = arr[::-1].astype(np.float32).ravel().tolist()
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()


def weights(target, source):
    scale = source / target
    W = np.zeros((target, source))
    for i in range(target):
        lo, hi = i * scale, (i + 1) * scale
        for j in range(int(lo), min(source, int(np.ceil(hi)))):
            W[i, j] = max(0.0, min(hi, j + 1) - max(lo, j))
        W[i] /= W[i].sum()
    return W


a = load(src)
H, Wd, _ = a.shape
cell = Wd // 4                                  # the graph lays the faces out as an unfolded cross in a 4 x 4 grid of square cells
assert cell * 4 == Wd and H == Wd, 'expected a square image whose side is divisible by 4'
margin = (cell // 16 if LAYOUT == 'cross' else 0)   # each cell has a gutter of cell/16 around the face (real neighbouring content, for filtering in 2D tools)
inner = cell - 2 * margin
w1 = weights(F, inner)
faces = []
CELL = {2: (0, 1), 1: (1, 0), 4: (1, 1), 0: (1, 2), 5: (1, 3), 3: (2, 1)} if LAYOUT == 'cross' else {k: divmod(k, 4) for k in range(6)}       # face -> (row, column) of the unfolded cross in the grid
for k in range(6):
    r, c = CELL[k]
    blk = a[r * cell + margin:(r + 1) * cell - margin, c * cell + margin:(c + 1) * cell - margin]
    faces.append(np.stack([w1 @ blk[:, :, ch] @ w1.T for ch in range(4)], axis=2))
strip = np.concatenate(faces, axis=1)
strip[:, :, 3] = 1.0
save(strip, out)
print('RESULT strip', out, strip.shape[1], 'x', strip.shape[0], '(each face %d px -> %d px, gutter %d px dropped)' % (inner, F, margin))

# ---- seam check: directions of every face pixel, the same mapping as the generator
def face_dirs(f, n):
    s = (np.arange(n) + 0.5) / n * 2 - 1
    t = (np.arange(n) + 0.5) / n * 2 - 1
    S, T = np.meshgrid(s, t)            # rows = t, columns = s
    one = np.ones_like(S)
    d = [(one, -T, -S), (-one, -T, S), (S, one, T), (S, -one, -T), (S, -T, one), (-S, -T, -one)][f]
    d = np.stack(d, axis=-1)
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


dirs = np.stack([face_dirs(f, F) for f in range(6)])            # 6, F, F, 3
vals = np.stack([strip[:, f * F:(f + 1) * F, :3].mean(axis=2) for f in range(6)])   # 6, F, F
edge = np.zeros((F, F), bool)
edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
diffs = []
for f in range(6):
    others = [g for g in range(6) if g != f]
    od = dirs[others].reshape(-1, 3)
    ov = vals[others].reshape(-1)
    ed = dirs[f][edge]
    ev = vals[f][edge]
    nearest = np.argmax(ed @ od.T, axis=1)
    diffs.append(np.abs(ev - ov[nearest]))
edge_diff = np.concatenate(diffs).mean()
inner = (np.abs(np.diff(vals, axis=2)).mean() + np.abs(np.diff(vals, axis=1)).mean()) / 2
print('RESULT seam_check edge_mismatch=%.4f neighbour_pixel_difference=%.4f ratio=%.2f (about 1 = seamless, much more = visible seams)' % (edge_diff, inner, edge_diff / max(inner, 1e-9)))

# ---- cross layout (4 x 3), upscaled to look at
cross = np.zeros((3 * F, 4 * F, 4))
cross[:, :, 3] = 1
place = {2: (0, 1), 1: (1, 0), 4: (1, 1), 0: (1, 2), 5: (1, 3), 3: (2, 1)}     # face -> (row, col)
for f, (r, c) in place.items():
    cross[r * F:(r + 1) * F, c * F:(c + 1) * F] = strip[:, f * F:(f + 1) * F]
big = np.kron(cross, np.ones((4, 4, 1)))
save(big, os.path.splitext(out)[0] + '_cross.png')
print('RESULT cross', os.path.splitext(out)[0] + '_cross.png')
