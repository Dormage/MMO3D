"""Package init. One BLAS / OpenMP thread per process, before numpy loads: the tools fork worker pools
(P3D_JOBS), and forking after a threaded BLAS call deadlocked several runs (workers idle at 0 % CPU for hours)."""
import os as _os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    _os.environ.setdefault(_v, "1")
