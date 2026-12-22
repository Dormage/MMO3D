"""Round stonework for the Loggia, in the surveyed arcade frame."""

from itertools import pairwise

import numpy as np

# Studio uses level 2 for the standard building. Keep the shafts round there too.
SHAFT = (96, 72, 64, 32)
BALUSTER = (48, 36, 32, 16)
FINIAL = (24, 16, 12, 10)


def turned(builder, a, b, profile, mat, segments, *, smooth=False):
    """Sweep (height, radius) rings with continuous circumferential shading.

    Adjacent panels share vertices around the axis. Only the smoothly
    turned balusters share vertices across profile levels. The split for the unwrapped stone is on
    the inside of the colonnade. Caps have their own flat normals and UVs.
    """
    if segments < 4 or segments % 2:
        raise ValueError("The symmetric triangle pattern needs an even side count")
    axis = builder.W([a, b, 0])
    fraction = np.linspace(0, 1, segments + 1)
    angle = (fraction + 0.125) * (2 * np.pi)
    xy = np.outer(np.cos(angle), builder.frame.u) - np.outer(
        np.sin(angle), builder.frame.v
    )
    xy[-1] = xy[0]
    rings = [
        np.column_stack((axis[:2] + radius * xy, np.full(len(xy), z)))
        for z, radius in profile
    ]
    vertices, faces = builder.v[mat], builder.f[mat]
    metric, fit = builder.uvw[mat], builder.uv[mat]
    width = np.pi * 2 * max(r for _, r in profile)
    for k, (((_, r), (_, radius)), (lower, upper)) in enumerate(
        zip(pairwise(profile), pairwise(rings), strict=True)
    ):
        offset = len(vertices)
        if smooth and k:
            offset -= segments + 1
        # The same U at all levels keeps the stone continuous on the balusters.
        along = (width if smooth else np.pi * (r + radius)) * fraction + a
        for points, t in [(lower, 0), (upper, 1)]:
            if smooth and k and not t:
                continue
            vertices.extend(points.tolist())
            metric.extend(np.column_stack((along, points[:, 2])).tolist())
            fit.extend(
                np.column_stack(
                    (fraction, np.full(len(xy), (k + t) / (len(rings) - 1)))
                ).tolist()
            )
        for i in range(segments):
            lo = offset + i
            hi = lo + segments + 1
            # Alternating diagonals weight adjacent panels equally in the
            # kit's area-weighted normals, even on a conical section.
            if i % 2:
                faces.extend(((lo, lo + 1, hi), (lo + 1, hi + 1, hi)))
            else:
                faces.extend(((lo, lo + 1, hi + 1), (lo, hi + 1, hi)))

    for ring, reverse in [(rings[0], True), (rings[-1], False)]:
        start = len(vertices)
        vertices.extend(ring[:-1].tolist())
        metric.extend(ring[:-1, :2].tolist())
        fit.extend(((xy[:-1] + 1) * 0.5).tolist())
        for j in range(1, segments - 1):
            face = (start, start + j, start + j + 1)
            faces.append(face[::-1] if reverse else face)


def baluster(builder, a, b, profile, mat, segments):
    """Round the turned railing profile, preserving its original extrema."""
    from scipy.interpolate import PchipInterpolator

    z, r = np.asarray(profile).T
    # Keep the necks and widest ring at their surveyed levels. Shape-preserving
    # interpolation avoids a bulge where the stem meets the foot or rail.
    curve = PchipInterpolator(z, r)
    pieces = (4, 3, 2, 1)[builder.lod]
    levels = np.r_[
        np.linspace(z[:-1], z[1:], pieces, endpoint=False, axis=1).ravel(), z[-1]
    ]
    turned(
        builder,
        a,
        b,
        list(zip(levels, curve(levels), strict=True)),
        mat,
        segments,
        smooth=True,
    )
