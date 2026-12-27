"""Run with: python -m pytest"""
import json

import numpy as np
import pytest
from scipy import ndimage as nd

import road_lines as rl     # first: it limits the maths threads before numpy loads
import classify_roads as cr


def scene(width=5.0, asphalt=False, road=True):
    """A 300 x 100 m forest with a winding road about 3 m beside its straight mapped line."""
    y, x = np.mgrid[0:200, 0:600] * .5 + .25
    away = abs(y - (53 + 2 * np.sin(x / 40))) if road else np.full(x.shape, 99.)
    rng = np.random.default_rng(0)
    noise = nd.gaussian_filter(rng.normal(size=x.shape), 2) * 7
    on = away < width / 2
    bright = np.where(on, 10.5, 10.1) + .05 * noise
    if asphalt:
        bright[away < width / 2 - 1.5] = 10.0
    canopy = np.where(away < width / 2 + .5, 0, np.clip(7 + 2 * noise, 0, 15))
    raster = dict(bright=nd.gaussian_filter(bright, 1), canopy=nd.gaussian_filter(canopy, 1), density=np.ones(x.shape))
    return {k: v.astype("f4") for k, v in raster.items()}


LINE = np.array([[10, 50], [290, 50]])


@pytest.mark.parametrize("width, asphalt", [(4, False), (8, False), (9, True)])
def test_road_is_moved_and_measured(width, asphalt):
    r = scene(width, asphalt)
    fit = rl.fit(LINE, np.maximum(*rl.strength(r)), r, 2.0)
    assert fit["visible"].mean() > .9
    x, y = fit["centre"][15:-15].T
    assert np.median(abs(y - 53 - 2 * np.sin(x / 40))) < .5
    assert abs(2 * np.median(fit["half_width"]) - width) < 1.2


def test_pavement_is_found_beside_a_clearing():
    r = scene(9, asphalt=True)      # 6 m of asphalt
    y = np.mgrid[0:200, 0:600][0] * .5 + .25
    lot = (y > 57) & (y < 69) & (np.arange(600) > 200) & (np.arange(600) < 400)
    r["bright"][lot], r["canopy"][lot] = 10.5, 0
    road = rl.fit(LINE, np.maximum(*rl.strength(r)), r, 4.0)
    road = rl.fit_pavement(road, *rl.pavement(r))
    x, y = road["centre"][15:-15].T
    assert road["paved"].mean() > .9
    assert np.percentile(abs(y - 53 - 2 * np.sin(x / 40)), 95) < 1
    assert 5 < 2 * np.median(road["half_width"]) < 9.5       # the 1.5 m gravel shoulders are too narrow to stand out


def test_the_club_maps_name_known_ways():
    kinds = json.loads(cr.IDENTIFIED.read_text())["ways"]
    assert set(kinds) == set(cr.WINTER)
    assert cr.CLASS["ski trail"] == 65 and "snowshoe trail" not in cr.CLASS


def test_without_a_road_the_mapped_line_is_kept():
    r = scene(road=False)
    fit = rl.fit(LINE, np.maximum(*rl.strength(r)), r, 2.0)
    assert not fit["visible"].any() and np.allclose(fit["half_width"], 2)
    assert abs(fit["centre"][:, 1] - 50).max() < .01


def test_beaches_are_not_roads():
    r = scene()
    r["density"][:96] = 0       # water up to 5 m from the strip
    assert np.maximum(*rl.strength(r))[50:53].max() == 0


def test_trace_splits_at_a_junction_and_drops_spurs():
    mask = np.zeros((100, 200), bool)
    mask[50, 10:190] = True
    mask[51:90, 100] = True
    mask[40:50, 60] = True      # 10 m side branch
    assert sorted(len(q) for q in rl.trace(mask))[-3:] == pytest.approx([40, 90, 91], abs=3)


def test_bridge():
    on = np.zeros(300, bool)
    on[10:50] = on[90:120] = on[250:] = True
    assert cr.bridge(on, 60)[10:120].all() and not cr.bridge(on, 60)[120:250].any()
