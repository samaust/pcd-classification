"""Place the roads (class 11) and ski trails (user-defined class 65) of classified LAS 1.4 tiles with the lidar.

Usage: python classify_roads.py ORIGINAL_DIR CLASSIFIED_DIR TRAILS_REPO OUT_DIR [--rasters CACHE.npz]

ORIGINAL_DIR has the supplier's tiles, CLASSIFIED_DIR the output of trails/classify_trails.py, with the points in the
same order. Roads come from OpenStreetMap and from added_roads.geojson. identified.json lists the ways of OpenStreetMap that are ski trails or
snowshoe trails according to the ski club's maps. Snowshoe trails and unidentified paths are only written to
roads.geojson, for review. Only the classification
changes, and only for points that enter or leave classes 11 and 65. Bike trail points (64) stay as they are.
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import road_lines as rl     # first: it limits the maths threads before numpy loads
import classify_trails as ct
import laspy
import numpy as np
import trail_fit as tf
from pyproj import Transformer
from scipy import ndimage as nd
from shapely import contains_xy, points, prepare, union_all
from shapely.geometry import LineString, box

GROUND, UNASSIGNED, ROAD, SKI_TRAIL = ct.GROUND, ct.UNASSIGNED, ct.ROAD, 65
HALF_WIDTH = {"unclassified": 4.0, "service": 2.5, "track": 2.0, "ski trail": 2.0, "snowshoe trail": 1.0,
              "path": 1.5}   # where no width is measured (m)
CLASS = {"unclassified": ROAD, "service": ROAD, "track": ROAD, "added": ROAD, "ski trail": SKI_TRAIL}
WINTER = ("ski trail", "snowshoe trail")
ADDED = Path(__file__).with_name("added_roads.geojson")
IDENTIFIED = Path(__file__).with_name("identified.json")
LONGEST_GAP = 60    # a ski trail is carried on over a stretch this long where the lidar does not show it (m)


def osm_lines(repo):
    """(kind, name, line) of the mapped roads, tracks, ski trails and unnamed paths, in local metres, cut to the tiles.

    Named paths are walking trails and are left out.
    """
    to_mtm = Transformer.from_crs(4326, 2948, always_xy=True)
    club = {int(way): (kind, name) for kind, ways in json.loads(IDENTIFIED.read_text())["ways"].items()
            for way, name in ways.items()}
    result = []
    for e in json.loads((Path(repo) / "sources/chemins-osm.json").read_text())["elements"]:
        kind, name = e["tags"]["highway"], e["tags"].get("name")
        if kind in HALF_WIDTH and not (kind == "path" and name):
            kind, name = club.get(e["id"], (kind, name))
            line = LineString([(u - ct.WEST, ct.TOP - v) for u, v in
                               (to_mtm.transform(p["lon"], p["lat"]) for p in e["geometry"])])
            line = line.intersection(box(0, 0, 3000, 2000))
            for part in getattr(line, "geoms", [line]):
                if part.length > 5:
                    result.append((kind, name, list(part.coords)))
    return result


def added_roads():
    """The roads drawn by hand, in the form of rl.fit(). They were drawn on the lidar, so they are used as they are."""
    result = []
    for f in json.loads(ADDED.read_text())["features"]:
        p = tf.resample(np.array(f["geometry"]["coordinates"]) * [1, -1] + [-ct.WEST, ct.TOP])
        p = nd.gaussian_filter1d(p, 4, axis=0, mode="nearest")
        yes = np.ones(len(p), bool)
        result.append(("added", f["properties"]["id"], dict(centre=p, mapped=p, visible=yes, measured=yes, use=yes,
                       half_width=np.full(len(p), f["properties"]["width_m"] / 2), shift=np.zeros(len(p)))))
    return result


def fit_roads(repo, rasters):
    """Shape of every road. Ski trails and paths only count where the lidar shows a strip, away from the bike trails."""
    track, wide = rl.strength(rasters)
    both = np.maximum(track, wide)
    paved, strip = rl.pavement(rasters)
    trails = union_all([LineString(q) for _, q in ct.map_lines(repo)[0]])
    roads = []
    for kind, name, line in osm_lines(repo):
        narrow = kind in ("track", *WINTER, "path")
        r = rl.fit(line, track if narrow else both, rasters, HALF_WIDTH.get(kind, 4.0))
        if kind == "unclassified":
            r = rl.fit_pavement(r, paved, strip)
        r["use"] = np.ones(len(r["centre"]), bool)
        if kind in (*WINTER, "path"):
            r["use"] = r["visible"] & (np.convolve(r["visible"], np.ones(31), "same") > 20)
            if kind == "ski trail":
                r["use"] = bridge(r["use"], LONGEST_GAP)
            r["use"] &= trails.distance(points(r["centre"])) > 8
        roads.append((kind, name, r))
    return roads + added_roads()


def bridge(on, longest):
    """Fill the gaps of at most `longest` between two stretches."""
    on, at = on.copy(), np.flatnonzero(on)
    for a, b in zip(at[:-1], at[1:]):
        if b - a <= longest:
            on[a:b] = True
    return on


def footprint(r):
    c, h, use = r["centre"], r["half_width"], r["use"]
    return [LineString(c[i:i + 2]).buffer((h[i] + h[i + 1]) / 2) for i in range(len(c) - 1) if use[i] and use[i + 1]]


def write_tile(original, classified, target, terrain, areas):
    """Move ground points in or out of the classes of `areas`. Returns the point counts."""
    t, las = ct.read_tile(original), laspy.read(classified)
    now = np.asarray(las.classification).copy()
    if len(now) != len(t["x"]) or not np.array_equal(np.asarray(las.x) - ct.WEST, t["x"]) \
            or not np.array_equal(np.asarray(las.z), t["z"]):
        raise SystemExit(f"{classified}: points differ from {original}")
    before = now == ROAD
    assert not (now == SKI_TRAIL).any(), "already has ski trails: use the output of classify_trails.py"
    now[before] = t["old"][before]
    ix = np.clip((t["x"] / tf.CELL).astype(int), 0, terrain.shape[1] - 1)
    iy = np.clip((t["y"] / tf.CELL).astype(int), 0, terrain.shape[0] - 1)
    index = np.flatnonzero((now == GROUND) | ((now == UNASSIGNED) & (abs(t["z"] - terrain[iy, ix]) < .15)))
    for code, area in areas.items():
        now[index[contains_xy(area, t["x"][index], t["y"][index])]] = code
    las.classification = now
    las.write(target)
    after = now == ROAD
    return dict(road_before=int(before.sum()), road_after=int(after.sum()), road_in_both=int((before & after).sum()),
                ski_trail=int((now == SKI_TRAIL).sum()))


def to_geojson(roads):
    features = []
    for kind, name, r in roads:
        cuts = np.flatnonzero(np.diff(r["use"].astype(int) * 2 + r["visible"])) + 1
        for a, b in zip(np.r_[0, cuts], np.r_[cuts, len(r["use"])]):
            if not r["use"][a] or b - a < 2:
                continue
            features.append(dict(type="Feature", geometry=dict(type="LineString", coordinates=[
                [round(float(ct.WEST + u), 2), round(float(ct.TOP - v), 2)] for u, v in r["centre"][a:b + 1]]),
                properties=dict(kind=kind, name=name, code=CLASS.get(kind), seen_in_lidar=bool(r["visible"][a]), length_m=int(b - a),
                                width_m=round(2 * float(r["half_width"][a:b].mean()), 1),
                                mean_shift_m=round(float(r["shift"][a:b].mean()), 1))))
    return dict(type="FeatureCollection", crs=ct.CRS, features=features)


def main():
    from find_new_roads import rasters_of
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("original", "classified", "trails_repo", "out"):
        a.add_argument(name, type=Path)
    a.add_argument("--rasters", type=Path)
    a = a.parse_args()
    if a.out.resolve() in (a.original.resolve(), a.classified.resolve()):
        raise SystemExit("OUT_DIR must be a new folder")
    a.out.mkdir(parents=True, exist_ok=True)
    rasters = rasters_of(a.original, a.rasters)
    roads = fit_roads(a.trails_repo, rasters)
    # Roads last, so that they win where a ski trail crosses them
    areas = {c: union_all([s for k, _, r in roads if CLASS.get(k) == c for s in footprint(r)]) for c in (SKI_TRAIL, ROAD)}
    for area in areas.values():
        prepare(area)
    (a.out / "roads.geojson").write_text(json.dumps(to_geojson(roads)))
    with ProcessPoolExecutor(3) as pool:
        jobs = {p.name: pool.submit(write_tile, p, a.classified / p.name, a.out / p.name, rasters["terrain"], areas)
                for p in sorted(a.original.glob("*.laz"))}
        for name, job in jobs.items():
            print(name, job.result())
    for kind in (*HALF_WIDTH, "added"):
        r = [q for k, _, q in roads if k == kind]
        if r:
            use, seen, w, d = (np.concatenate([q[k] for q in r]) for k in ("use", "visible", "half_width", "shift"))
            on = use & seen
            shape = f", width {2 * np.median(w[on]):.1f} m, shift {np.median(d[on]):.1f} m" if on.any() else ""
            print(f"{kind}: {use.sum()} m kept, {on.sum()} m seen in the lidar{shape}")


if __name__ == "__main__":
    main()
