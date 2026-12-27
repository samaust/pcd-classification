"""List strips in the lidar that look like roads or tracks and are on no map.

Usage: python find_new_roads.py ORIGINAL_DIR TRAILS_REPO candidates.geojson [--rasters CACHE.npz]

The result is a list to review by eye, not a classification. Accepted lines go to added_roads.geojson.
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import road_lines as rl     # first: it limits the maths threads before numpy loads
import classify_trails as ct
import numpy as np
import trail_fit as tf
from classify_roads import osm_lines
from scipy import ndimage as nd
from shapely import points, union_all
from shapely.geometry import LineString
from skimage.filters import apply_hysteresis_threshold
from skimage.morphology import skeletonize


def rasters_of(original, cache=None):
    if cache and cache.exists():
        return dict(np.load(cache))
    with ProcessPoolExecutor(4) as pool:
        terrain, rasters = ct.build_rasters(sorted(original.glob("*.laz")), None, pool)
    rasters["terrain"] = terrain
    if cache:
        np.savez(cache, **rasters)
    return rasters


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("original", type=Path)
    a.add_argument("trails_repo", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("--rasters", type=Path)
    a = a.parse_args()
    rasters = rasters_of(a.original, a.rasters)
    power = np.maximum(*rl.strength(rasters))
    skeleton = skeletonize(apply_hysteresis_threshold(power, rl.GROW, rl.SEED))
    label, _ = nd.label(skeleton, np.ones((3, 3)))
    skeleton &= np.bincount(label.ravel())[label] > rl.SHORTEST

    known = union_all([LineString(q) for *_, q in osm_lines(a.trails_repo)]
                      + [LineString(q) for _, q in ct.map_lines(a.trails_repo)[0]])
    near = np.zeros(skeleton.shape, bool)
    cells = np.argwhere(skeleton)
    near[tuple(cells.T)] = known.distance(points(cells[:, ::-1] + .5)) < rl.KNOWN
    kept = []
    for line in rl.trace(skeleton & ~near):
        line = nd.gaussian_filter1d(line.astype(float), 3, axis=0, mode="nearest")
        length = LineString(line).length
        if length < 25:
            continue
        x, y = line.T
        kept.append((length, line, float(np.median(rl.read(power, x, y)))))
    kept.sort(key=lambda k: -k[0])
    features = [dict(type="Feature", properties=dict(id=i + 1, length_m=round(n), strength=round(s, 1)),
                     geometry=dict(type="LineString", coordinates=[
                         [round(float(ct.WEST + u), 1), round(float(ct.TOP - v), 1)] for u, v in q[::4]]))
                for i, (n, q, s) in enumerate(kept)]
    a.out.write_text(json.dumps(dict(type="FeatureCollection", crs=ct.CRS, features=features)))
    print(len(features), "lines,", round(sum(k[0] for k in kept)), "m")


if __name__ == "__main__":
    main()
