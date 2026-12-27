"""Rule-based reclassification of a point cloud (LAS 1.4, point format 6).

Usage: python classify_rules.py pilot.laz features.las TRAILS_REPO out.laz [roofs.json]

features.las comes from `pdal pipeline features.json` and has the points in the same order as pilot.laz.
TRAILS_REPO is a clone of samaust/mtb-map-sentiers-du-club-norcycle, for the road and trail lines.
Thresholds were tuned by eye on the six Norcycle tiles and need checking elsewhere.
"""
import json
import sys

import laspy
import numpy as np
from pyproj import Transformer
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from shapely import contains_xy, prepare, union_all
from shapely.geometry import LineString

UNASSIGNED, GROUND, LOW, MEDIUM, HIGH, BUILDING, WATER = 1, 2, 3, 4, 5, 6, 9
ROAD, HIGH_NOISE, TRAIL = 11, 18, 64
ROAD_HALF_WIDTH = {"unclassified": 4.0, "service": 2.5, "track": 2.0}
TRAIL_HALF_WIDTH = 1.0
MIN_EDGE_DROP = .45
# Origin of the local coordinates in docs/donnees/sentiers.json (EPSG:2948)
WEST, TOP = 381000, 5576000


def find_roofs(x, y, z, h, planarity, normal_z, returns, unassigned):
    """Group smooth, single-return points above 1.8 m into roofs. Returns (roof id per point, inside core, list)."""
    x0, y0 = np.floor(x.min()), np.floor(y.min())
    ix, iy = (x - x0).astype(int), (y - y0).astype(int)
    shape = (iy.max() + 1, ix.max() + 1)

    def count(mask):
        grid = np.zeros(shape)
        np.add.at(grid, (iy[mask], ix[mask]), 1)
        return nd.uniform_filter(grid, 3)

    raised = unassigned & (h > 1.8)
    smooth = raised & (planarity > .6) & (abs(normal_z) > .7) & (returns == 1)
    n_smooth, n_raised = count(smooth), count(raised)
    core = nd.binary_opening((n_smooth / np.maximum(n_raised, .2) > .5) & (n_smooth > 1.5), np.ones((3, 3)))
    label, n = nd.label(core, np.ones((3, 3)))
    height, roofs = np.zeros(n + 1), []
    at_point = label[iy, ix]
    for k in range(1, n + 1):
        cells = int((label == k).sum())
        mine = smooth & (at_point == k)
        # 9 m2 and 2.5 m keep out moored seaplanes, banks and shrubs in this area
        if cells < 9 or mine.sum() < 20 or np.median(h[mine]) < 2.5:
            label[label == k] = 0
            continue
        height[k] = np.median(h[mine])
        roofs.append(dict(id=k, E=round(float(x[mine].mean()), 1), N=round(float(y[mine].mean()), 1),
                          area_m2=cells, height_m=round(float(height[k]), 1)))
    core_id, near_id = label[iy, ix], nd.grey_dilation(label, footprint=np.ones((3, 3)))[iy, ix]
    roof = (near_id > 0) & raised & (abs(h - height[near_id]) < 2.5) & ((planarity > .35) | (core_id > 0))
    under = unassigned & (core_id > 0) & (h > .3) & (h < height[core_id] + .6)

    # A roof ends in a sharp drop; dense shrubs and earth banks do not
    kept = []
    for r in roofs:
        r["edge_drop"] = edge_drop(x, y, z, np.flatnonzero(roof & (near_id == r["id"])))
        if r["edge_drop"] >= MIN_EDGE_DROP:
            kept.append(r)
    sharp = np.isin(near_id, [r["id"] for r in kept])
    return (roof | under) & sharp, kept


def edge_drop(x, y, z, roof):
    """Share of the points 1 to 2.2 m outside the roof that are over 1.2 m below it. Overhanging trees are ignored."""
    around = np.flatnonzero((x > x[roof].min() - 3) & (x < x[roof].max() + 3)
                            & (y > y[roof].min() - 3) & (y < y[roof].max() + 3))
    distance, nearest = cKDTree(np.c_[x, y][roof]).query(np.c_[x, y][around])
    below = z[roof][nearest] - z[around]
    ring = (distance > 1) & (distance < 2.2) & (below > -.7)
    return round(float((below[ring] > 1.2).mean()), 2) if ring.any() else 0.0


def inside(x, y, lines, candidates):
    """Candidate points inside the union of buffered lines."""
    area = union_all(lines)
    prepare(area)
    result = np.zeros(len(x), bool)
    index = np.flatnonzero(candidates)
    result[index] = contains_xy(area, x[index], y[index])
    return result


def map_lines(repo):
    to_mtm = Transformer.from_crs(4326, 2948, always_xy=True)
    roads = [LineString([to_mtm.transform(p["lon"], p["lat"]) for p in e["geometry"]])
             .buffer(ROAD_HALF_WIDTH[e["tags"]["highway"]])
             for e in json.load(open(f"{repo}/sources/chemins-osm.json"))["elements"]
             if e["tags"]["highway"] in ROAD_HALF_WIDTH]
    # Winter-only trails are left out: they run on snow and their lines can be 15 m off
    trails = [LineString([(WEST + p[0], TOP - p[1]) for p in line]).buffer(TRAIL_HALF_WIDTH)
              for e in json.load(open(f"{repo}/docs/donnees/sentiers.json"))
              if e["genre"] == "sentier" and e.get("ete") != "non" for line in e["lignes"] if len(line) > 1]
    return roads, trails


def classify(las, f, repo):
    """New class of every point, and the roofs. las and f hold the same points in the same order."""
    assert (las.X == f.X).all() and (las.Y == f.Y).all() and (las.Z == f.Z).all(), "point order differs"
    x, y, z = np.asarray(las.x), np.asarray(las.y), np.asarray(las.z)
    h, old = np.asarray(f.HeightAboveGround), np.asarray(las.classification).copy()
    new, free = old.copy(), old == UNASSIGNED

    new[free & (h >= .3) & (h < 2)] = LOW
    new[free & (h >= 2) & (h < 5)] = MEDIUM
    new[free & (h >= 5)] = HIGH

    # Objects over water are docks, boats or aircraft, not plants
    base = np.isin(old, (GROUND, WATER))
    index = np.flatnonzero(free & (h > .3))
    _, near = cKDTree(np.c_[x[base], y[base]]).query(np.c_[x[index], y[index]], k=5, workers=-1)
    new[index[(old[base][near] == WATER).mean(1) > .5]] = UNASSIGNED

    building, roofs = find_roofs(x, y, z, h, np.asarray(f.Planarity), np.asarray(f.NormalZ),
                                 np.asarray(las.number_of_returns), free)
    new[building] = BUILDING

    # High noise: no other unassigned point within 4 m
    index = np.flatnonzero(free & (h > 3))
    nearest = cKDTree(np.c_[x, y, z][free]).query(np.c_[x, y, z][index], k=2, workers=-1)[0][:, 1]
    new[index[nearest > 4]] = HIGH_NOISE

    # The supplier left some road surface in class 1, so points within 15 cm of the ground count too
    surface = (old == GROUND) | (free & (abs(h) < .15))
    roads, trails = map_lines(repo)
    new[inside(x, y, trails, surface)] = TRAIL
    new[inside(x, y, roads, surface)] = ROAD

    return new, roofs


def main(source, features, repo, target, roofs_file=None):
    las = laspy.read(source)
    new, roofs = classify(las, laspy.read(features), repo)
    las.classification = new
    las.write(target)
    if roofs_file:
        json.dump(roofs, open(roofs_file, "w"), indent=1)
    print(len(roofs), "roofs;", {int(k): int(n) for k, n in zip(*np.unique(new, return_counts=True))})


if __name__ == "__main__":
    main(*sys.argv[1:])
