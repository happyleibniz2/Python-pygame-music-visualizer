from __future__ import annotations

import numpy as np
import pytest

from avee.gfx.paths import normalized_to_px, sample_path


@pytest.mark.parametrize("shape", ["circle", "line", "polygon", "vortex"])
def test_path_shapes_have_finite_geometry(shape):
    path = sample_path({"shape": shape}, 96, 800, 600, time=1.25, energy=0.4)
    assert path.positions.shape == (96, 2)
    assert path.normals.shape == (96, 2)
    assert path.tangents.shape == (96, 2)
    for array in (path.positions, path.normals, path.tangents):
        assert np.all(np.isfinite(array))
    assert np.allclose(np.linalg.norm(path.normals, axis=1), 1, atol=1e-5)
    assert np.allclose(np.linalg.norm(path.tangents, axis=1), 1, atol=1e-5)


def test_circle_radius_center_and_arc():
    path = sample_path({"shape": "circle", "position": [0.5, 0.5], "radius": 0.2}, 72, 800, 600)
    center = np.array([400, 300])
    assert np.allclose(np.linalg.norm(path.positions - center, axis=1), 120, atol=1e-4)
    radial = path.positions - center
    assert np.allclose(np.sum(radial * path.normals, axis=1), 120, atol=1e-4)


def test_line_span_and_normalization():
    path = sample_path({"shape": "line", "span": 0.8, "wave": 0}, 50, 1000, 500)
    assert path.positions[:, 0].min() == pytest.approx(100)
    assert path.positions[:, 0].max() == pytest.approx(900)
    assert np.all(path.positions[:, 1] == pytest.approx(250))
    assert np.allclose(normalized_to_px([0.1, 0.2], 1000, 500), [100, 400])


def test_polygon_stays_on_six_sided_perimeter():
    path = sample_path({"shape": "polygon", "sides": 6, "radius": 0.25}, 120, 800, 600)
    radii = np.linalg.norm(path.positions - np.array([400, 300]), axis=1)
    apothem = 150 * np.cos(np.pi / 6)
    assert np.all(radii <= 150.001)
    assert np.all(radii >= apothem - 0.001)


def test_vortex_radii_are_bounded():
    path = sample_path({"shape": "vortex", "radius": 0.3, "inner_radius": 0.25, "turns": 1.6}, 100, 800, 600)
    radii = np.linalg.norm(path.positions - np.array([400, 300]), axis=1)
    assert radii.min() == pytest.approx(45, abs=1e-4)
    assert radii.max() <= 180.001
