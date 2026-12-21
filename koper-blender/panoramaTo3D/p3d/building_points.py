"""Select building returns in the original EPSG:3794 survey frame."""

import numpy as np


def building_mask(xyz, classes):
    """Include the connected class 8 roof cluster west of Titov trg.

    GKOT_400_46 has a gap in class 6 here. In the 2025 survey, about 124,000
    class 8 points continue the roofs and facades across that gap. Limit
    the exception to the cluster's bounds. Other class 8 points in the
    same tile include a low, flat surface near E 400500.
    """
    classes = np.asarray(classes)
    keep = classes == 6
    extra = np.flatnonzero(classes == 8)
    if extra.size:
        e, n = xyz[extra, :2].T
        keep[extra] = (e >= 400683) & (e < 400765) & (n >= 46063) & (n < 46171)
    return keep
