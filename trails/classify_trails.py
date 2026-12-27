"""Reclassify the trail points (user-defined class 64) of classified LAS 1.4 tiles.

Usage: python classify_trails.py ORIGINAL_DIR CLASSIFIED_DIR TRAILS_REPO OUT_DIR [--built-after-survey NAME ...]

ORIGINAL_DIR has the supplier's tiles, CLASSIFIED_DIR the same tiles after pilot/classify_rules.py, with the points
in the same order. TRAILS_REPO is a clone of samaust/mtb-map-sentiers-du-club-norcycle. Only the classification
changes, and only for points that enter or leave class 64. Nothing is written over the input.
"""
import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

# One maths thread per process: with more, the four processes slow each other down up to 100 times
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import laspy
import numpy as np
from shapely import contains_xy, prepare, union_all
from shapely.geometry import LineString

import trail_fit as tf

UNASSIGNED, GROUND, LOW_NOISE, WATER, ROAD, HIGH_NOISE, TRAIL = 1, 2, 7, 9, 11, 18, 64
# Origin of the local coordinates in docs/donnees/sentiers.json (EPSG:2948)
WEST, TOP = 381000, 5576000
BLOCK = 100     # side of a terrain block (m)
MARGIN = 10     # ground points taken around a block (m)
CASES = {tf.OPEN: "1 GPS, no trail visible on open ground", tf.LIDAR: "2 lidar", tf.HIDDEN: "3 GPS, under cover"}


def map_lines(repo):
    """Trails to classify, as (name, line), and every mapped line, to keep neighbouring trails apart."""
    entries = json.loads((Path(repo) / "docs/donnees/sentiers.json").read_text())
    trails, every = [], []
    for e in entries:
        for line in e["lignes"]:
            line = [q[:2] for q in line]
            if len(line) < 2 or LineString(line).length < 2:
                continue
            every.append(LineString(line))
            # Winter-only trails are left out: they run on snow
            if e["genre"] == "sentier" and e.get("ete") != "non":
                trails.append((e["nom"], line))
    return trails, every


def read_tile(path):
    las = laspy.read(path)
    return dict(x=np.asarray(las.x) - WEST, y=TOP - np.asarray(las.y), z=np.asarray(las.z),
                intensity=np.asarray(las.intensity), first=np.asarray(las.return_number) == 1,
                old=np.asarray(las.classification))


def near_lines(path, mask):
    t = read_tile(path)
    ix, iy = (t["x"] / tf.CELL).astype(int), (t["y"] / tf.CELL).astype(int)
    ok = (ix >= 0) & (iy >= 0) & (ix < mask.shape[1]) & (iy < mask.shape[0])
    ok[ok] = mask[iy[ok], ix[ok]]
    ok &= ~np.isin(t["old"], (LOW_NOISE, HIGH_NOISE))
    return {k: v[ok] for k, v in t.items()}


def _terrain(job):
    return tf.terrain_block(*job)


def build_rasters(paths, lines, pool):
    """Rasters near the lines, from the supplier's ground class."""
    boxes = [laspy.open(p).header for p in paths]
    shape = (int(np.ceil(TOP - min(h.y_min for h in boxes)) / tf.CELL) + 1,
             int(np.ceil(max(h.x_max for h in boxes) - WEST) / tf.CELL) + 1)
    mask = tf.corridor(lines, shape)
    # Whole blocks are read, so that the terrain has no gaps between two neighbouring lines
    n, margin = int(BLOCK / tf.CELL), int(MARGIN / tf.CELL)
    blocks = np.zeros(shape, bool)
    for j in range(0, shape[0], n):
        for i in range(0, shape[1], n):
            if mask[j:j + n, i:i + n].any():
                blocks[max(j - margin, 0):j + n + margin, max(i - margin, 0):i + n + margin] = True
    tiles = list(pool.map(near_lines, paths, [blocks] * len(paths)))
    t = {k: np.concatenate([q[k] for q in tiles]) for k in tiles[0]}

    base = np.isin(t["old"], (GROUND, WATER))
    x, y, z = t["x"][base], t["y"][base], t["z"][base]
    order = np.argsort(y)      # so that each block only looks at its own rows
    x, y, z = x[order], y[order], z[order]
    jobs, places = [], []
    for j in range(0, shape[0], n):
        a, b = np.searchsorted(y, (j * tf.CELL - MARGIN, j * tf.CELL + BLOCK + MARGIN))
        for i in range(0, shape[1], n):
            wanted = mask[j:j + n, i:i + n]
            if wanted.any():
                x0, y0 = i * tf.CELL, j * tf.CELL
                m = a + np.flatnonzero((x[a:b] > x0 - MARGIN) & (x[a:b] < x0 + BLOCK + MARGIN))
                jobs.append((x[m], y[m], z[m], x0, y0, wanted))
                places.append((slice(j, j + wanted.shape[0]), slice(i, i + wanted.shape[1])))
    terrain = np.full(shape, np.nan, "f4")
    for place, block in zip(places, pool.map(_terrain, jobs, chunksize=4)):
        terrain[place] = block
    terrain = tf.fill(terrain)
    return terrain, tf.layers(terrain, count_points(t, terrain))


def count_points(t, terrain):
    """Per cell: ground points and their log intensity, first returns, shrubs, points above 0.5 m, highest point."""
    shape = terrain.shape
    ix, iy = (t["x"] / tf.CELL).astype(int), (t["y"] / tf.CELL).astype(int)
    cell, h = iy * shape[1] + ix, t["z"] - terrain[iy, ix]

    def total(mask, weight=None):
        w = None if weight is None else weight[mask]
        return np.bincount(cell[mask], w, shape[0] * shape[1]).astype("f4").reshape(shape)

    ground = (t["old"] == GROUND) | ((t["old"] == UNASSIGNED) & (abs(h) < .15))
    top = np.zeros(shape[0] * shape[1], "f4")
    tree = h < 40
    np.maximum.at(top, cell[tree], h[tree])
    return dict(ground=total(ground), brightness=total(ground, np.log(np.maximum(t["intensity"], 1))),
                first=total(t["first"]), low=total((h > .3) & (h < 2.5)),
                covered=total(t["first"] & (h > .5)), top=top.reshape(shape))


def write_tile(original, classified, target, terrain, area):
    """Move ground points in or out of the trail class. Returns the point counts."""
    t, las = read_tile(original), laspy.read(classified)
    now = np.asarray(las.classification).copy()
    if len(now) != len(t["x"]) or not np.array_equal(np.asarray(las.x) - WEST, t["x"]) \
            or not np.array_equal(np.asarray(las.z), t["z"]):
        raise SystemExit(f"{classified}: points differ from {original}")
    before = now == TRAIL
    now[before] = t["old"][before]
    ix = np.clip((t["x"] / tf.CELL).astype(int), 0, terrain.shape[1] - 1)
    iy = np.clip((t["y"] / tf.CELL).astype(int), 0, terrain.shape[0] - 1)
    # Points of a road are taken too: OpenStreetMap maps the widest trails as tracks
    surface = np.isin(now, (GROUND, ROAD)) | ((now == UNASSIGNED) & (abs(t["z"] - terrain[iy, ix]) < .15))
    index = np.flatnonzero(surface)
    index = index[contains_xy(area, t["x"][index], t["y"][index])]
    now[index] = TRAIL
    las.classification = now
    las.write(target)
    after = now == TRAIL
    return dict(before=int(before.sum()), after=int(after.sum()), kept=int((before & after).sum()))


def to_geojson(results):
    """One feature per stretch, in EPSG:2948."""
    features = []
    for name, r in results:
        cuts = np.flatnonzero(np.diff(r["case"])) + 1
        for a, b in zip(np.r_[0, cuts], np.r_[cuts, len(r["case"])]):
            c = r["centre"][a:b + 1]
            if len(c) < 2:
                continue
            features.append(dict(type="Feature", geometry=dict(type="LineString", coordinates=[
                [round(float(WEST + u), 2), round(float(TOP - v), 2)] for u, v in c]), properties=dict(
                name=name, case=int(r["case"][a]), length_m=int(b - a),
                width_m=round(2 * float(r["half_width"][a:b].mean()), 1),
                mean_shift_m=round(float(abs(r["offset"][a:b]).mean()), 1),
                evidence=round(float(r["score"][a:b].mean()), 1))))
    return dict(type="FeatureCollection", crs=dict(type="name", properties=dict(name="urn:ogc:def:crs:EPSG::2948")),
                features=features)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("original", "classified", "trails_repo", "out"):
        a.add_argument(name, type=Path)
    a.add_argument("--built-after-survey", nargs="*", default=[], metavar="NAME",
                   help="trails known to be newer than the lidar: always case 1")
    a = a.parse_args()
    if a.out.resolve() in (a.original.resolve(), a.classified.resolve()):
        raise SystemExit("OUT_DIR must be a new folder")
    a.out.mkdir(parents=True, exist_ok=True)
    paths = sorted(a.original.glob("*.laz"))
    trails, every = map_lines(a.trails_repo)
    unknown = set(a.built_after_survey) - {n for n, _ in trails}
    if unknown:
        raise SystemExit(f"unknown trails: {sorted(unknown)}")
    model = tf.load_model()
    with ProcessPoolExecutor(4) as pool:
        terrain, rasters = build_rasters(paths, [q for _, q in trails], pool)
        results = [(n, tf.fit(q, every, rasters, model, n in a.built_after_survey)) for n, q in trails]
        shapes = [s for _, r in results for k in CASES if (s := tf.footprint(r, k)) is not None]
        area = union_all(shapes + tf.joints([r for _, r in results]))
        prepare(area)
        jobs = {p.name: pool.submit(write_tile, p, a.classified / p.name, a.out / p.name, terrain, area) for p in paths}
        for name, job in jobs.items():
            print(name, job.result())
    (a.out / "trails.geojson").write_text(json.dumps(to_geojson(results)))
    total = sum(len(r["case"]) for _, r in results)
    for k, text in CASES.items():
        print(f"case {text}: {sum((r['case'] == k).sum() for _, r in results) / total:.0%} of {total} m")


if __name__ == "__main__":
    main()
