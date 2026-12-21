"""Audit the exported Graveyard graph against the same paving mask as the shader."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[1]


def audit(path):
    with open(path, "rb") as stream:
        def number():
            return int.from_bytes(stream.read(4), "big")

        assert stream.read(4) == b"NAV1"
        assert stream.read(number()) == b"graveyard"
        assert number() == 500
        stream.read(12)  # spawn
        stream.read(number() * 16)  # services
        count = number()
        nodes = np.fromfile(stream, ">i4", count * 7).reshape(count, 7)
    x, z, height = nodes[:, :3].T
    src, slot = np.where(nodes[:, 3:] >= 0)
    dst = nodes[src, slot + 3]
    assert np.all(abs(height[src] - height[dst]) <= 500)
    graph = csr_matrix((np.ones(len(src)), (src, dst)), shape=(count, count))
    assert connected_components(graph, connection="strong")[0] == 1

    # 256 m field, sampled at the centre of each half-metre server cell.
    field = np.asarray(Image.open(ROOT / "assets/worlds/graveyard/moor.png"))
    road = field[2::4, 2::4, 0] > 250
    cell = z + 256, x + 256
    floor = np.zeros_like(road)
    floor[cell] = True
    # Some paving extends under doorways and railings. Check continuity
    # along each painted stretch allowing one cell of shoulder for steering.
    lanes = ndimage.binary_dilation(road)[cell]
    _, groups = connected_components(graph[lanes][:, lanes], connection="strong")
    segment, total = ndimage.label(road, np.ones((3, 3)))
    ids = segment[cell][lanes]
    print(count, "connected nodes,", road.sum(), "paving samples,", (road & ~floor).sum(), "obstructed")
    # Paving painted under the tomb, hill house, arch pier and bridge abutment.
    row, col = np.indices(road.shape) * .5 - 127.75
    masonry = ((abs(col) < 1) & (row < -107)
               | (abs(col - 86) < 4) & (abs(row + 88) < 4)
               | (abs(col - 44) < 1) & (abs(row + 6) < 1)
               | (abs(col - 99) < 2) & (abs(row + 5.5) < 1))
    for index in range(1, total + 1):
        sizes = np.bincount(groups[ids == index])
        assert sizes.size, f"Road {index} completely blocked"
        print(f"Road {index}: {sizes.max()} connected paving cells")
        main = np.zeros_like(road)
        main[z[lanes][groups == sizes.argmax()] + 256, x[lanes][groups == sizes.argmax()] + 256] = True
        missing = (segment == index) & ~masonry & (ndimage.distance_transform_edt(~main) > 2)
        if missing.any():
            points = np.argwhere(missing) * .5 - 127.75
            raise AssertionError(f"Road {index} unreachable at X,Y {points[0, ::-1]}")


if __name__ == "__main__":
    audit(sys.argv[1] if len(sys.argv) > 1 else ROOT / "server/maps/graveyard.nav")
