"""The ghost-map extent must follow the map, not a cluster of off-map samples (synthetic points only)."""
import os, sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pipeline"))
from mapbg import extent_of  # noqa: E402


def test_extent_ignores_far_off_map_cluster():
    rng = np.random.default_rng(0)
    on_map = pd.DataFrame({"x": rng.uniform(-5000, 5000, 9800), "y": rng.uniform(-4000, 6000, 9800)})
    off_map = pd.DataFrame({"x": np.full(200, -50000.0), "y": np.full(200, -40000.0)})  # 2% of the points
    x0, x1, y0, y1 = extent_of(pd.concat([on_map, off_map]))
    assert -6000 < x0 < -5000 and 5000 < x1 < 7000
    assert -5500 < y0 < -4000 and 6000 < y1 < 7500
    assert abs((x1 - x0) - (y1 - y0)) < 1e-6  # still square


def test_extent_keeps_a_normal_map_whole():
    pts = pd.DataFrame({"x": np.linspace(-6000, 6000, 1000), "y": np.linspace(-3000, 3000, 1000)})
    x0, x1, y0, y1 = extent_of(pts, pad=0)
    assert x0 <= -5980 and x1 >= 5980
