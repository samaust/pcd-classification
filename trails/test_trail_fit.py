"""Run with: python -m pytest"""
import numpy as np
import pytest
from scipy import ndimage as nd

import classify_trails as ct
import trail_fit as tf

MODEL = tf.load_model()


def scene(width=1.2, trail=True, cover=1.0, seed=0):
    """A 200 x 60 m forest on a slope, with a winding trail 2 m beside its straight GPS line."""
    rng = np.random.default_rng(seed)
    n = 200 * 60 * 3
    x, y = rng.uniform(0, 200, n), rng.uniform(0, 60, n)
    away = abs(y - (32 + np.sin(x / 15))) if trail else np.full(n, 99.)
    trench = .15 / (1 + np.exp((away - width / 2) / .08))
    ground = .1 * y - trench + rng.normal(0, .03, n)
    # Two trees out of three points, none above the trail
    tree = (rng.random(n) < .67 * cover) & (away > width / 2 + .5)
    z = np.where(tree, ground + rng.uniform(1, 8, n), ground)
    t = dict(x=x, y=y, z=z, intensity=np.where(away < width / 2, 30000, 20000), first=np.ones(n, bool),
             old=np.where(tree, 1, 2))
    g = ~tree
    terrain = tf.fill(tf.terrain_block(x[g], y[g], z[g], 0, 0, np.ones((121, 401), bool)))
    return terrain, tf.layers(terrain, ct.count_points(t, terrain))


GPS = np.array([[5, 30], [195, 30]])


def test_visible_trail_is_moved_onto_the_trench():
    r = tf.fit(GPS, [], scene()[1], MODEL)
    assert (r["case"] == tf.LIDAR).mean() > .9
    truth = 32 + np.sin(r["centre"][:, 0] / 15)
    assert np.median(abs(r["centre"][:, 1] - truth)) < .4


@pytest.mark.parametrize("cover, case", [(1.0, tf.HIDDEN), (0.0, tf.OPEN)])
def test_without_a_trail_the_gps_line_is_kept(cover, case):
    r = tf.fit(GPS, [], scene(trail=False, cover=cover)[1], MODEL)
    assert (r["case"] == case).all()
    assert np.allclose(r["centre"], r["gps"]) and np.allclose(r["half_width"], tf.BIKE_HALF_WIDTH)


def test_trail_built_after_the_survey_ignores_the_lidar():
    r = tf.fit(GPS, [], scene()[1], MODEL, built_after_survey=True)
    assert (r["case"] == tf.OPEN).all() and np.allclose(r["centre"], r["gps"])


def test_a_trail_does_not_jump_onto_its_neighbour():
    neighbour = tf.LineString(np.c_[np.arange(0, 200), 32 + np.sin(np.arange(0, 200) / 15)])
    line = GPS + [0, -4]
    r = tf.fit(line, [neighbour], scene()[1], MODEL)
    assert abs(r["centre"][:, 1] - 26).max() < 3.5


@pytest.mark.parametrize("width", [1.5, 2, 3])
def test_trench_width(width):
    p = tf.resample(np.c_[np.arange(5, 195), 32 + np.sin(np.arange(5, 195) / 15)])
    left, right = tf.tread(p, np.full(len(p), tf.CENTRE), scene(width, cover=0)[1])
    assert abs(np.median(left + right) - width) < .4


def test_short_runs_and_gaps():
    s = np.r_[np.zeros(20), np.full(5, 9.), np.zeros(20), np.full(30, 9.), np.zeros(4), np.full(30, 9.), np.zeros(20)]
    seen = tf.visible(s, 5, 3)
    assert not seen[:45].any() and seen[45:109].all() and not seen[109:].any()
