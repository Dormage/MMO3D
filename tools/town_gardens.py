"""Bake First City's street mask and building IDs from the existing static GLB."""
from pathlib import Path
import json
import struct
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from hearth_market import TREE_BEDS

ROOT = Path(__file__).resolve().parents[1] / 'assets/worlds/town'
SIDE = 1536
ORIGIN = np.array([55, 50])
SCALE = SIDE / 110


def geometry():
    path = ROOT / 'town_godot.glb'
    with path.open('rb') as src:
        src.seek(12)
        length, kind = struct.unpack('<II', src.read(8))
        doc = json.loads(src.read(length))

    def read(index):
        a = doc['accessors'][index]
        view = doc['bufferViews'][a['bufferView']]
        fmt = {5126: '<f4', 5125: '<u4', 5123: '<u2'}[a['componentType']]
        n = {'VEC3': 3, 'VEC2': 2, 'SCALAR': 1}[a['type']]
        offset = 28 + length + view.get('byteOffset', 0) + a.get('byteOffset', 0)
        return np.memmap(path, mode='r', dtype=fmt, offset=offset, shape=(a['count'], n))

    for mesh in doc['meshes']:
        p, = mesh['primitives']
        yield mesh['name'].removeprefix('SM_Town_'), (
            read(p['attributes']['POSITION']), read(p['indices']).reshape(-1, 3),
            read(p['attributes']['TEXCOORD_0']))


def raster(model, lo, hi):
    v, t, uv = model
    canvas = Image.new("L", (SIDE, SIDE))
    draw = ImageDraw.Draw(canvas)
    xz = ((v[:, [0, 2]] + ORIGIN) * SCALE).astype('int32')
    active = (v[t, 1].max(1) > lo) & (v[t, 1].min(1) < hi)
    for face in xz[t[active]].reshape(-1, 6).tolist():
        draw.polygon(face, 1)
    return np.asarray(canvas)


def street(model):
    v, t, uv = model
    tex = np.asarray(Image.open(ROOT / 'town_godot_T_Ground_albedo.jpg'))
    faces = t[np.abs(v[t, 1]).max(1) < .024]
    xy = ((v[faces][:, :, [0, 2]] + ORIGIN) * SCALE).astype('int32')
    coords = np.floor(uv[faces].mean(1) * tex.shape[0]).astype(int)
    rgb = tex[coords[:, 1], coords[:, 0]].astype('float32')
    return xy, rgb


def bake():
    models = dict(geometry())
    # Each RGB channel holds one coverage field, sampled in world XZ.
    xy, rgb = street(models['Ground'])
    cobble = Image.new("L", (SIDE, SIDE))
    draw = ImageDraw.Draw(cobble)
    for face in xy[(rgb[:, 2] > 45) & (rgb[:, 0] - rgb[:, 2] < 21)].reshape(-1, 6).tolist():
        draw.polygon(face, 255)
    road = nd.gaussian_filter(np.asarray(cobble).astype('float32') / 255, 6)
    road = np.clip((road - .16) * 2.8, 0, 1)
    # Paving around both public wells. Extend it to the trading counters,
    # leaving a planted verge and dirt footpaths between the rows of shops.
    plaza = Image.new('L', (SIDE, SIDE))
    draw = ImageDraw.Draw(plaza)

    def xy_at(x, z):
        return tuple((np.array([x, z]) + ORIGIN) * SCALE)

    def lane(points, width, value=255):
        draw.line([xy_at(*p) for p in points], value, int(width*SCALE), joint='curve')

    for x, z, r in [(-8, 2, 11.6), (30, -1.5, 11.4), (-1.6, 7.25, 7.4), (11.8, 1, 3.8)]:
        draw.ellipse([xy_at(x-r, z-r), xy_at(x+r, z+r)], 255)
    lane([(-17.2, 0), (-17.2, 13.2), (-2, 13.2)], 3.6)
    lane([(1, 7.3), (3.4, 10.1), (6.6, 13.5), (15.8, 13.5), (17.3, 10), (17.3, 0)], 3.35)
    lane([(1, 7.3), (7.5, 4), (14, 1.5), (27, .7)], 3.6)
    lane([(14, 4), (14, 11)], 2.1)
    lane([(2, -8), (2, 6)], 5.4)
    lane([(-7, 0), (11, 0)], 5.6)
    # Forge lane, the bank arcade and the east auction court.
    lane([(-29, -1), (-25, -1), (-20.7, 1.5), (-20.7, 11), (-17, 13)], 2.35)
    lane([(-24.6, 0), (-24.6, -8.7), (-17.9, -9.3), (-11, -9.3), (-4, -8.3), (-4, 0)], 2.2)
    lane([(28, 6), (35.7, 6), (40.7, 2.3), (46, .2)], 2.5)
    lane([(11.9, 0), (13.7, -5.7), (14.4, -8.6), (14.4, -16.7)], 1.65)
    # The stone apron narrows between the houses and gives way to soil.
    for x in [-10.35, 0, 10.1]:
        lane([(x, 11.6), (x, 16.9), (x, 20.8)], 1.7)
    # Join the west arcade, central lanes and auction court into one
    # continuous apron. Its edge follows the frontages, not the old tracks
    # through the former pens. Leave the farm trails beyond the south row.
    border = [(-21,-2), (-18,-4), (-11,-4), (-8,-9), (9,-10),
              (15,-10), (34,-10), (35,5), (31,10), (21,12), (16,15),
              (-16,15), (-20,12)]
    draw.polygon([xy_at(*p) for p in border], 255)
    paved = (road > .5) | (np.asarray(plaza) > 0)
    # Close hairline gaps, then keep only verges wide enough to read as
    # grass. A round kernel avoids the spikes left by rectangular dilation.
    radius = SCALE*1.25
    expanded = nd.distance_transform_edt(~paved) <= radius
    paved = nd.distance_transform_edt(expanded) > radius
    labels, _ = nd.label(~paved)
    paved |= np.bincount(labels.ravel())[labels] < 12*SCALE**2
    # Inset beds around the flowering trees keep their roots off the stone.
    beds = Image.new('L', (SIDE, SIDE))
    draw = ImageDraw.Draw(beds)
    for x, z, r in TREE_BEDS:
        draw.ellipse([xy_at(x-r, z-r), xy_at(x+r, z+r)], 1)
    paved &= np.asarray(beds) == 0
    paving = nd.gaussian_filter(paved.astype('float32'), 4)

    # Worn paths to the farms and houses. Keep straw under the animals.
    trail = Image.new('L', (SIDE, SIDE))
    draw = ImageDraw.Draw(trail)
    for path in [
        [(-10.35, 20), (-10.35, 23.6), (-9.3, 29), (-9, 33), (-3, 33), (9, 32), (12, 39)],
        [(0, 20), (-.45, 25), (-.45, 31.7), (-2.4, 35.6)],
        [(10.1, 20), (10.1, 23), (8.5, 25), (8.5, 32)],
        [(-10, 24), (-15, 25), (-20, 24), (-27, 24), (-32, 31)],
        [(9, 23), (20, 23), (25, 22), (33, 24), (37, 22)],
        [(-20.7, 9), (-21.6, 15), (-21.9, 24)],
        [(-21, 6), (-23, -8), (-17, -10), (-11, -16), (-10, -26), (-17, -31)],
        [(-4, -8), (2, -8.2), (3.4, -14), (10, -16.7), (19, -16.7), (25, -16), (26, -21)],
        [(-18, -18), (-10, -17.5), (1, -16), (3.4, -14)],
        [(-46, 0), (-40, 3.1), (-34.8, 3.1), (-32.4, -.35), (-26, 0)],
        [(-43, 2), (-42, 6), (-37, 8), (-33, 11.8)],
        [(-18, -9), (-18, -18), (-21, -25), (-21, -30), (-16, -32)],
        [(16.4, -16), (16.6, -22), (14.7, -23.2)],
        [(10, -16.7), (11.4, -22), (9.1, -26), (9.1, -30), (5, -30)],
        [(36, 6), (37, 10), (42, 14), (40, 22), (35, 23)],
    ]:
        lane(path, 1.6, 227)
    for box in [(11.1, -22.3, 14.9, -18.5), (-.4, -24.4, 5.7, -16.3)]:
        draw.rectangle([xy_at(*box[:2]), xy_at(*box[2:])], 255)
    wear = nd.gaussian_filter(np.asarray(trail, 'f')/255, 7)
    foot = raster(models['Buildings'], .08, .68)
    props = raster(models['Props'], .04, .69)
    shade = np.maximum(foot, props).astype('float32')
    for key in ('Vegetation', 'Rampart'):
        shade = np.maximum(shade, raster(models[key], .25, 1.5))
    # Contact shade beneath the separately placed workbenches.
    mask = Image.new('L', (SIDE, SIDE))
    draw = ImageDraw.Draw(mask)
    for x, z in [(-3.75, 6.45), (-22.75, 4.25), (-14.85, -.6), (24.25, -1.5), (-22.75, 8.75)]:
        draw.ellipse([xy_at(x-.68, z-.48), xy_at(x+.68, z+.48)], 1)
    for i in range(3):
        for x, z in [([-3.55,-7.4,-13.1][i],14.06), (-18.6,4+3.8*i), (18.6,4+3.8*i)]:
            draw.ellipse([xy_at(x-1.08,z-.84),xy_at(x+1.08,z+.84)], 1)
    shade = np.maximum(shade, np.asarray(mask))
    ao = .45*nd.gaussian_filter(shade, 2.5) + .39*nd.gaussian_filter(shade, 8) + .32*nd.gaussian_filter(shade, 23)
    data = np.dstack((paving, wear, ao))
    Image.fromarray((np.clip(data, 0, 1)*255).astype('uint8')).save(ROOT/'hearth_paths.png')

    # Connected silhouettes include eaves and stray supports. Assign the
    # gaps to the closest silhouette for stable edge picks after import.
    mask = raster(models['Buildings'], .02, 16)
    labels, count = nd.label(nd.maximum_filter(mask, 2))
    assert 0 < count < 256
    nearest = nd.distance_transform_edt(labels == 0, return_indices=True, return_distances=False)
    labels = labels[tuple(nearest)]
    Image.fromarray(labels.astype('uint8')).save(ROOT/'hearth_blocks.png')
    print(count, 'blocks')


if __name__ == '__main__':
    bake()
