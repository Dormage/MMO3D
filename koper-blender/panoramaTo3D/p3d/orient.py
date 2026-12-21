"""Face orientation checks: faces whose front (counter-clockwise winding, the glTF normal) points into their solid.

Blender and three.js draw both sides of a face, so a face wound the wrong way never shows there; Unreal culls
back faces and draws it inside-out. Two tests, both on the builders' own triangles (what the GLB stores):

- open shells on the ground (kerbs): a point just in front of the face (4 mm along its normal, taken in the upper
  part of the face) must be in the open air, i.e. no ground or kerb triangle lies above it. Behind a correctly
  wound kerb face is the kerb body or the ground under it. A face covered on both sides (buried in a neighbouring
  kerb, folded under the ground at an island nose) cannot be seen either way: counted as "buried", not inward.
- solids (furniture, bushes, building parts, trunks): per connected piece (vertices welded by position), a ray from
  just in front of the face along its normal must cross the piece an even number of times (it leaves into the
  open). A face whose front looks into its own piece is counted. Open pieces (a tube without caps) work the same
  way; a lone flat sheet cannot be judged and passes.

    inward_ground(G, prefixes=("kerb",))   -> {"checked", "inward", "by_material"}
    inward_solid(V, F)                     -> boolean array (True = faces inward)
"""
from __future__ import annotations

import numpy as np
import shapely


def _normals(T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    ln = np.linalg.norm(n, axis=1)
    ok = ln > 1e-12
    n[ok] /= ln[ok, None]
    return n, ok


def inward_ground(G, prefixes=("kerb",), skip=("paint", "veg"), eps=0.004, tol=0.002, masks=None, edge=None):
    """Kerb faces (materials starting with `prefixes`) of a ground builder whose front points into the kerb or the
    ground: their front point lies under a ground / kerb triangle. Builder coordinates: x east, y north, z up."""
    occ, mats = [], []
    for mat, faces in G.f.items():
        if not faces or mat.startswith(tuple(skip)):
            continue
        V = np.asarray(G.v[mat], float)
        occ.append(V[np.asarray(faces)])
        mats.append(mat)
    T = np.concatenate(occ)
    area2 = np.abs((T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 2, 0] - T[:, 0, 0]) * (T[:, 1, 1] - T[:, 0, 1]))
    flat = area2 > 1e-9  # triangles with an extent in plan (vertical faces cover nothing)
    Tp = T[flat]
    tree = shapely.STRtree(shapely.polygons(np.concatenate([Tp[:, :, :2], Tp[:, :1, :2]], 1)))
    out = {"checked": 0, "inward": 0, "by_material": {}}
    for mat in mats:
        if not mat.startswith(tuple(prefixes)):
            continue
        V = np.asarray(G.v[mat], float)
        K = V[np.asarray(G.f[mat])]
        n, ok = _normals(K)
        c = K.mean(1)
        top = K[np.arange(len(K)), np.argmax(K[:, :, 2], 1)]
        # slivers smaller than the test's reach (under 1 cm2 and under 1 cm tall) cannot be judged
        area = 0.5 * np.linalg.norm(np.cross(K[:, 1] - K[:, 0], K[:, 2] - K[:, 0]), axis=1)
        ok &= ~((area < 1e-4) & (np.ptp(K[:, :, 2], axis=1) < 0.01) & (np.abs(n[:, 2]) < 0.7))
        # nor faces thinner than the probe distance (a 13 cm x 3 mm sliver where a kerb run is clipped): probing eps
        # off such a face lands beside it, not in front of it
        longest = np.max(np.linalg.norm(K - np.roll(K, 1, axis=1), axis=2), axis=1)
        ok &= ~(2 * area / np.maximum(longest, 1e-9) < max(1.5 * eps, 0.015))  # (< 1.5 cm: not visible either way)
        if edge is not None:  # caps where the model's edge cuts a kerb: the probe lands outside the model
            ok &= np.asarray(shapely.distance(shapely.points(c[:, :2]), edge.exterior)) > 0.05
        base = (c + 0.6 * (top - c))[ok]

        def covered(q):
            """True where a ground / kerb triangle lies above the point q."""
            pi, ti = tree.query(shapely.points(q[:, :2]), predicate="intersects")
            hit = np.zeros(len(q), bool)
            if len(pi):
                t = Tp[ti]
                p = q[pi]
                (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = t[:, 0].T, t[:, 1].T, t[:, 2].T
                det = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
                l1 = ((y2 - y3) * (p[:, 0] - x3) + (x3 - x2) * (p[:, 1] - y3)) / det
                l2 = ((y3 - y1) * (p[:, 0] - x3) + (x1 - x3) * (p[:, 1] - y3)) / det
                z = l1 * z1 + l2 * z2 + (1 - l1 - l2) * z3
                hit[pi[z > p[:, 2] + tol]] = True
            return hit

        front, back = covered(base + eps * n[ok]), covered(base - eps * n[ok])
        # inward: the front is covered and the back is open (turning the face would fix it); covered on both sides:
        # buried in another kerb or under the ground (cannot be seen either way), counted apart
        bad = front & ~back
        buried = front & back
        if masks is not None:  # per material: boolean over its faces (True = inward)
            full = np.zeros(len(K), bool)
            full[np.nonzero(ok)[0]] = bad
            masks[mat] = full
        nb = int(bad.sum())
        out["checked"] += int(ok.sum())
        out["inward"] += nb
        out["buried"] = out.get("buried", 0) + int(buried.sum())
        out["by_material"][mat] = {"checked": int(ok.sum()), "inward": nb, "buried": int(buried.sum())}
    return out


def _weld(V, F, tol=1e-5):
    key = np.round(np.asarray(V, float) / tol).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    return inv.ravel()[np.asarray(F)]


def _components(Fw):
    """Connected pieces (faces sharing a welded vertex): component index per face."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    n = int(Fw.max()) + 1
    e = np.r_[Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]
    g = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n))
    _, lab = connected_components(g, directed=False)
    return lab[Fw[:, 0]]


def _orientation_groups(Fw):
    """Faces joined across edges shared by exactly two faces, with their winding relative to each other:
    (group per face, sign per face). Two faces wound alike run their shared edge in opposite directions; a face
    whose sign differs from its group's majority orientation is wound against its neighbours."""
    nf = len(Fw)
    de = np.r_[Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]
    fid = np.r_[np.arange(nf), np.arange(nf), np.arange(nf)]
    fwd = de[:, 0] < de[:, 1]
    ue = np.sort(de, axis=1)
    order = np.lexsort((ue[:, 1], ue[:, 0]))
    ue, fid, fwd = ue[order], fid[order], fwd[order]
    same = np.r_[False, (ue[1:] == ue[:-1]).all(1)]
    starts = np.nonzero(~same)[0]
    counts = np.diff(np.r_[starts, len(ue)])
    two = starts[counts == 2]
    fa, fb = fid[two], fid[two + 1]
    flip = fwd[two] == fwd[two + 1]  # same direction on the shared edge: wound against each other
    parent = np.arange(nf)
    par = np.zeros(nf, np.int8)  # parity to parent

    def find(x):
        p_ = 0
        path = []
        while parent[x] != x:
            path.append(x)
            p_ ^= par[x]
            x = parent[x]
        q = p_  # path compression: every node on the path points at the root with its own parity
        for y in path:
            old = par[y]
            parent[y], par[y] = x, q
            q ^= old
        return x, p_

    for a_, b_, f_ in zip(fa.tolist(), fb.tolist(), flip.tolist()):
        ra, pa = find(a_)
        rb, pb = find(b_)
        if ra != rb:
            parent[rb] = ra
            par[rb] = pa ^ pb ^ int(f_)
    roots, signs = np.zeros(nf, np.int64), np.zeros(nf, np.int8)
    for i in range(nf):
        roots[i], signs[i] = find(i)
    return roots, signs


def _ray_hits(O, D, T, self_idx, chunk=2_000_000):
    """Number of triangles of T each ray (origin O, direction D) crosses ahead of its origin (Moller-Trumbore),
    not counting triangle self_idx[i] for ray i; hits at the same distance (a shared edge) count once."""
    n, m = len(O), len(T)
    hits = np.zeros(n, int)
    e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    step = max(1, chunk // max(m, 1))
    for a in range(0, n, step):
        o, d = O[a:a + step, None, :], D[a:a + step, None, :]
        p = np.cross(d, e2[None])
        det = (e1[None] * p).sum(-1)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        s = o - T[None, :, 0]
        u = (s * p).sum(-1) * inv
        q = np.cross(s, e1[None])
        v = (d * q).sum(-1) * inv
        t = (e2[None] * q).sum(-1) * inv
        hit = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-7)
        hit[np.arange(hit.shape[0]), self_idx[a:a + step]] = False
        tt = np.where(hit, np.round(t, 6), np.inf)
        tt.sort(1)
        cnt = (np.isfinite(tt[:, :1]) & True).sum(1)
        if tt.shape[1] > 1:
            cnt = cnt + (np.isfinite(tt[:, 1:]) & (tt[:, 1:] != tt[:, :-1])).sum(1)
        hits[a:a + step] = cnt
    return hits


def inward_solid(V, F, eps=1e-4, seed=0, stats=None):
    """Boolean per face: True where the face's front looks into its own piece.

    Per piece (welded vertices), a ray from just in front of each face along its normal votes "inward" when it
    crosses the piece an odd number of times. Faces joined across shared edges are wound consistently or not
    (_orientation_groups): each such group takes the orientation most of its votes give, and a face counts as
    inward when it is wound against that (or the whole group is inward). Single votes can be wrong on open
    shells (a ray from a window reveal across the opening hits the other reveal); the group majority is not."""
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    if not len(F):
        return np.zeros(0, bool)
    T = V[F]
    n, ok = _normals(T)
    Fw = _weld(V, F)
    lab = _components(Fw)
    vote = np.zeros(len(F), bool)
    rng = np.random.default_rng(seed)
    scale = max(float(np.ptp(V, axis=0).max()), 1e-3)
    for c in np.unique(lab):
        idx = np.nonzero((lab == c) & ok)[0]
        if len(idx) < 2:
            continue
        sel = np.nonzero(lab == c)[0]
        local = np.searchsorted(sel, idx)
        d = n[idx] + rng.normal(0, 1e-3, (len(idx), 3))  # off the exact edges and vertices of the piece
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        O = T[idx].mean(1) + n[idx] * eps * scale
        vote[idx] = _ray_hits(O, d, T[sel], local) % 2 == 1
    roots, signs = _orientation_groups(Fw)
    # per group: does the seed orientation (sign 0) look inwards? majority of area-weighted votes
    area = np.where(ok, 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1), 0.0)
    e = vote ^ (signs == 1)  # this face says "the seed orientation is inward"
    w_in = np.bincount(roots, weights=area * e, minlength=len(F))
    w_all = np.bincount(roots, weights=area, minlength=len(F))
    seed_in = w_in > 0.5 * w_all
    bad = (signs == 0) == seed_in[roots]
    bad &= ok
    if stats is not None:
        stats["pieces"] = int(len(np.unique(lab)))
        stats["groups"] = int(len(np.unique(roots)))
        stats["raw_votes"] = int(vote.sum())
    return bad


def inward_builder(B, mats=None, skip=(), *, face_indices=None):
    """inward_solid over a builder's materials taken together (one piece may span several materials).
    Returns {"checked", "inward", "by_material": {mat: {"checked", "inward"}}}."""
    Vs, Fs, owner = [], [], []
    off = 0
    for mat, faces in B.f.items():
        if not faces or (mats is not None and not mat.startswith(tuple(mats))) or (skip and mat.startswith(tuple(skip))):
            continue
        V = np.asarray(B.v[mat], float)
        F = np.asarray(faces, np.int64)
        Vs.append(V)
        Fs.append(F + off)
        owner += [mat] * len(F)
        off += len(V)
    if not Fs:
        return {"checked": 0, "inward": 0, "by_material": {}}
    bad = inward_solid(np.concatenate(Vs), np.concatenate(Fs))
    owner = np.array(owner)
    by = {}
    for m in np.unique(owner):
        k = owner == m
        if face_indices is not None:
            face_indices[str(m)] = np.flatnonzero(bad[k])
        by[str(m)] = {"checked": int(k.sum()), "inward": int(bad[k].sum())}
    return {"checked": int(len(bad)), "inward": int(bad.sum()), "by_material": by}


def inward_buf(buf):
    """inward_builder for a p3d.furniture.Buf (lists of (V, F) blocks per material)."""
    from types import SimpleNamespace

    v, f = {}, {}
    for mat in buf.v:
        V, F, _ = buf.arrays(mat)
        v[mat], f[mat] = V, F.tolist()
    return inward_builder(SimpleNamespace(v=v, f=f))


def merge_counts(*reports):
    """Sum several {"checked", "inward", "by_material"} reports."""
    out = {"checked": 0, "inward": 0, "by_material": {}}
    for r in reports:
        out["checked"] += r["checked"]
        out["inward"] += r["inward"]
        for m, c in r["by_material"].items():
            b = out["by_material"].setdefault(m, {"checked": 0, "inward": 0})
            b["checked"] += c["checked"]
            b["inward"] += c["inward"]
    return out


def inward_shell(V, F, rays=9, eps=2e-3, seed=0):
    """For shells that are not closed solids (a building: facades with window reveals, open at the bottom where the
    walls go into the ground): per face, `rays` rays from just in front of it into its front half-space, tilted
    upwards (the shell is open below); the face looks inwards when most of them cross the whole mesh an odd
    number of times (they start inside the building). Returns a boolean per face."""
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    T = V[F]
    n, ok = _normals(T)
    rng = np.random.default_rng(seed)
    idx = np.nonzero(ok)[0]
    votes = np.zeros(len(F), int)
    C = T.mean(1)
    for _ in range(rays):
        r = rng.normal(size=(len(idx), 3))
        r /= np.linalg.norm(r, axis=1, keepdims=True)
        d = n[idx] + 0.9 * r
        d[(d * n[idx]).sum(1) < 0.2] = n[idx][(d * n[idx]).sum(1) < 0.2]
        down = n[idx, 2] < -0.5
        d[~down, 2] = np.abs(d[~down, 2]) + 0.05  # upwards unless the face looks down (soffits)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        O = C[idx] + n[idx] * eps
        votes[idx] += _ray_hits(O, d, T, idx) % 2
    return votes > rays // 2
