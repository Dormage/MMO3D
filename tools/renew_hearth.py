"""One-time rebuild from the pre-renewal town_godot.glb and hearth_blocks.png.

The source is atlas-batched, so move whole connected components, never loose
triangles. Run before town_gardens.py, town_streets.py and build_hearth.py.
"""
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from fix_glb_textures import read_glb, write_glb
from town_gardens import ROOT, SCALE, ORIGIN
from hearth_market import STALLS


def groups(vertices, triangles):
    _, index = np.unique(vertices.round(4), axis=0, return_inverse=True)
    corners = index.ravel()[triangles]
    edges = (corners.ravel(), np.roll(corners, 1, 1).ravel())
    _, components = connected_components(coo_matrix((np.ones(corners.size), edges)), directed=False)
    group = components[index.ravel()]
    low = np.full((group.max()+1, 3), np.inf)
    high = -low
    np.minimum.at(low, group, vertices)
    np.maximum.at(high, group, vertices)
    return group, (low+high)/2


def shorten_vault(v, uv, faces):
    # Keep both timber gables, the doorway and the tiled roof at native
    # scale. Remove two bays per side, cropping the long quads in atlas V.
    origin = np.array([-14.83, 0, -4.7])
    angle = np.deg2rad(1.04)
    axis = np.array([np.cos(angle), 0, np.sin(angle)])
    x = (v - origin) @ axis
    assert np.isclose(np.ptp(x[faces]), 16.44, atol=.02)
    posts = (abs(x) > 3) & (abs(x) < 7)
    assert np.all(posts[faces].any(1) == posts[faces].all(1))
    faces = faces[~posts[faces].any(1)]
    shift = np.where(abs(x) > 7, np.sign(x)*5.30, 0)
    # The long axis is the second UV coordinate. Use the horizontal
    # edge of each triangle to recover its signed tile density.
    spans = faces[np.ptp(x[faces], axis=1) > 5]
    edges = v[np.roll(spans, -1, axis=1)] - v[spans]
    i = np.linalg.norm(np.cross(edges, axis), axis=2).argmin(1)
    j = np.arange(len(spans))
    start, end = spans[j, i], spans[j, (i+1)%3]
    slope = (uv[end, 1]-uv[start, 1])/(x[end]-x[start])
    assert np.all(abs(slope) < .0045)
    uv[spans, 1] -= shift[spans]*slope[:, None]
    ids = np.unique(faces)
    v[ids] -= shift[ids, None]*axis
    return faces


def align_stalls(v, normals, tangents, group, centres):
    # The static atlas includes the roof, posts, display and every piece of
    # produce as separate components. Select in each original booth's frame.
    original = [(29.33, 3.87, 1.6755), (24.97, .69, 2.7227),
                (30.46, -6.87, -1.4661), (25.53, -4.67, np.pi+.6283)]

    def axes(a):
        c, s = np.cos(a), np.sin(a)
        return np.array([[c, s], [-s, c]])

    for (x, z, angle), (u, w, heading) in zip(original, STALLS[2:], strict=True):
        local = (centres[:, [0, 2]]-[x, z]) @ axes(angle).T
        parts = (abs(local[:, 0]) < 1.26) & (abs(local[:, 1]) < .84)
        assert parts.sum() in (38, 50), "Incomplete market stall"
        ids = np.ix_(parts[group], [0, 2])
        rot = axes(heading-angle)
        v[ids] = (v[ids]-[x, z]) @ rot + [u, w]
        normals[ids] = normals[ids] @ rot
        tangents[ids] = tangents[ids] @ rot
    # Free the top shop entrance and keep the sign clear of the new roof.
    sign = (abs(centres[:, 0]-27.78) < .5) & (abs(centres[:, 2]+8.14) < .48)
    v[sign[group]] += [-4.04, 0, .86]


def bake(source=ROOT/'town_godot.glb', mask=ROOT/'hearth_blocks.png'):
    path = ROOT/'town_godot.glb'
    doc, raw = read_glb(source)
    data = bytearray(raw)
    blocks = np.asarray(Image.open(mask))
    assert blocks.max() == 38, "Expected the original First City block map"

    def array(i, dim):
        a = doc['accessors'][i]
        buf = doc['bufferViews'][a['bufferView']]
        fmt = {5126: '<f4', 5125: '<u4', 5123: '<u2'}[a['componentType']]
        return np.ndarray((a['count']//3, 3) if dim == 1 else (a['count'], dim),
                          fmt, data, buf.get('byteOffset', 0)+a.get('byteOffset', 0))

    for mesh in doc['meshes']:
        if mesh['name'] not in ('SM_Town_Buildings', 'SM_Town_Props'):
            continue
        p, = mesh['primitives']
        v = array(p['attributes']['POSITION'], 3)
        t = array(p['indices'], 1)
        group, centres = groups(v, t)
        x, y, z = centres.T
        if mesh['name'] == 'SM_Town_Buildings':
            # Free the diagonal house over spawn, two sheds across the
            # cemetery wall, and the hut in the east refinery lane.
            u, w = ((centres[:, [0, 2]] + ORIGIN)*SCALE).astype(int).T
            remove = np.isin(blocks[w, u], [22, 23, 28, 33])
        else:
            # Remove both fenced sheep pens from the markets, the stall
            # in front of the vault and loose goods blocking the arcades.
            remove = (((x > -16.3) & (x < -11.2) & (z > 7.1) & (z < 11.6)) |
                      ((x > 21.9) & (x < 27.1) & (z > 3.2) & (z < 8.0)) |
                      ((x > -23) & (x < -9.1) & (z > -2.7) & (z < 2.45)) |
                      ((x > -5.7) & (x < 9) & (z > -7.5) & (z < 5.85)))
            # Keep the three posts and fittings belonging to the adjacent stall.
            remove[[1601, 1604, 1605]] = False
            # Move the eastern sheep into the pasture under the north wall.
            sheep = (x > 21.9) & (x < 27.1) & (z > 3.2) & (z < 8)
            remove[sheep] = False
            v[sheep[group]] += [-11.36, 0, -26.]
            align_stalls(v, array(p['attributes']['NORMAL'], 3),
                         array(p['attributes']['TANGENT'], 4), group, centres)
            # Narrow the beds along the farmhouse lane and mill path.
            for left, right, near, far, centre, factor in [
                    (-.95, 8.2, 22.7, 31.1, 3.6, .84), (9., 20.8, 23.8, 34.3, 14.8, .77)]:
                bed = ((x > left) & (x < right) & (z > near) & (z < far))[group]
                v[bed, 0] = centre + factor*(v[bed, 0]-centre)
        keep = t[~remove[group[t[:, 0]]]]
        if mesh['name'] == 'SM_Town_Buildings':
            hall = blocks[w, u][group[keep[:, 0]]] == 20
            uv = array(p['attributes']['TEXCOORD_0'], 2)
            keep = np.vstack((keep[~hall], shorten_vault(v, uv, keep[hall])))
        t[:len(keep)] = keep
        a = doc['accessors'][p['indices']]
        a.update(count=keep.size, min=[int(keep.min())], max=[int(keep.max())])
        doc['accessors'][p['attributes']['POSITION']].update(min=v.min(0).tolist(), max=v.max(0).tolist())
    write_glb(path, doc, bytes(data))


if __name__ == '__main__':
    bake()
