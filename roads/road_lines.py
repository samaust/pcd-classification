"""Find roads and tracks in the lidar: long narrow strips with a stronger ground echo and a gap in the trees.

Works in the same local metres and rasters as trails/trail_fit.py. See docs/road-classification.md.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trails"))

import classify_trails as ct  # noqa: E402  (first: it limits the maths threads before numpy loads)
import numpy as np  # noqa: E402
import trail_fit as tf  # noqa: E402
from scipy import ndimage as nd  # noqa: E402
from scipy.signal import fftconvolve  # noqa: E402
from skimage.morphology import skeletonize  # noqa: E402

WIDTHS = (3, 6, 10)             # strip widths looked for (m)
WIDE_ROAD = (9, 14, 20)            # the same for a wide road, seen by its tree gap alone because asphalt is dark (m)
ECHO, GAP = .2, .8              # typical contrast of a clear track: log intensity, log tree height
SEED, GROW = 3.2, 1.7           # strip strength that starts a new line, and that continues it
SHORTEST = 70                   # shortest new line kept (m)
KNOWN = 12                      # a line closer than this to a mapped one is not new (m)
SHORE = 8                       # strips closer than this to water are beaches (m)
MAX_HALF_WIDTH = 9.0
PAVED_ECHO = (9.7, 10.38)       # log intensity of asphalt and compacted dark gravel
PAVED_ROUGH = .12               # and its largest variation over about 2 m: the forest floor is as dark but uneven


def halve(a):
    """Rasters of CELL = 0.5 m to 1 m."""
    a = a[:a.shape[0] // 2 * 2, :a.shape[1] // 2 * 2]
    return a.reshape(a.shape[0] // 2, 2, -1, 2).mean((1, 3)).astype("f4")


def ridge(image, widths=WIDTHS):
    """How much a strip about 20 m long stands out above the brighter of its two sides, for the best direction."""
    r = np.arange(-24, 25)
    x, y = np.meshgrid(r, r)

    def strip(job):
        angle, width = job
        u, v = x * np.cos(angle) + y * np.sin(angle), y * np.cos(angle) - x * np.sin(angle)
        parts = []
        for at, spread in ((0, width / 3), (width / 2 + 2.5, 1), (-width / 2 - 2.5, 1)):
            k = np.exp(-(u / 9) ** 2 - ((v - at) / spread) ** 2 / 2)
            parts.append(fftconvolve(image, (k / k.sum()).astype("f4"), mode="same"))
        return parts[0] - np.maximum(parts[1], parts[2])

    result = np.full(image.shape, -9, "f4")
    with ThreadPoolExecutor(4) as pool:
        for part in pool.map(strip, [(a, w) for a in np.arange(0, np.pi, np.pi / 20) for w in widths]):
            np.maximum(result, part, out=result)
    return result


def strength(rasters):
    """Strip strength per 1 m cell: 1 for a typical echo contrast plus 1 for a typical tree gap.

    The second raster is for wide roads: the tree gap alone, which has to be about twice as clear.
    """
    trees = halve(-np.log1p(np.minimum(rasters["canopy"], 12)))
    echo, gap = ridge(halve(np.clip(rasters["bright"], 9.5, 10.7))), ridge(trees)
    wet = nd.binary_opening(halve(rasters["density"]) < .1, iterations=4)
    dry = nd.distance_transform_edt(~wet) >= SHORE
    track = np.where((echo > .05) & (gap > .2) & dry, echo / ECHO + gap / GAP, 0)
    # The middle has to be bare: otherwise a line of low trees would do
    bare = nd.uniform_filter(halve(rasters["canopy"]), 5) < .5
    wide = np.where(dry & bare, np.maximum(ridge(trees, WIDE_ROAD), 0) / GAP * 1.6, 0)
    return track, wide


def read(raster, x, y):
    """A 1 m raster at local positions."""
    return nd.map_coordinates(raster, [y - .5, x - .5], order=1, mode="nearest")


def follow(line, power):
    """Move a line onto the strongest strip within tf.REACH. Returns the line, the new centre and the strength."""
    p = tf.resample(line)
    n = tf.normals(p)
    x, y = (p[:, k, None] + tf.OFFSETS * n[:, k, None] for k in (0, 1))
    along = nd.gaussian_filter1d(read(power, x, y), 3, axis=0, mode="nearest")
    path = tf.best_path(along, np.zeros(along.shape, bool))
    offset = nd.gaussian_filter1d(tf.OFFSETS[path], 3, mode="nearest")
    return p, p + offset[:, None] * n, nd.gaussian_filter1d(along[np.arange(len(p)), path], 8, mode="nearest")


def surface(centre, bright, canopy):
    """Offsets of the left and right edge of the road surface, and where they were seen.

    The edge is where the ground echo has dropped half way to the level of the forest floor. Asphalt is darker than
    its gravel shoulders, so a dark middle is accepted as long as both shoulders are found.
    """
    n = tf.normals(centre)
    x, y = (centre[:, k, None] + tf.WIDE * n[:, k, None] for k in (0, 1))
    b = nd.gaussian_filter1d(tf.read(bright, x, y), 6, axis=0, mode="nearest")
    trees = nd.gaussian_filter1d(tf.read(canopy, x, y), 6, axis=0, mode="nearest")
    middle = abs(tf.WIDE) <= 4
    top = b[:, middle].max(1)
    edges, seen = [], []
    for sign in (-1, 1):
        out = np.flatnonzero(sign * tf.WIDE >= 0)[::sign]
        floor = np.median(b[:, out[int(9 / tf.STEP):int(15 / tf.STEP)]], 1)
        part = b[:, out] > ((top + floor) / 2)[:, None]
        peak = np.where(part[:, :int(4 / tf.STEP)].any(1), part[:, :int(4 / tf.STEP)].argmax(1), 0)
        after = ~part & (np.arange(len(out)) > peak[:, None])
        echo_edge = np.where(after.any(1), after.argmax(1), len(out)) * tf.STEP
        high = trees[:, out] > 2.5
        tree_edge = np.where(high.any(1), high.argmax(1), len(out)) * tf.STEP
        edges.append(np.minimum(echo_edge, tree_edge))
        seen.append((top - floor > .1) & (edges[-1] <= MAX_HALF_WIDTH + 2))
    return edges[0], edges[1], seen[0] & seen[1]


def fit(line, power, rasters, half_width, trust=False):
    """Centre and half width per metre. Where the lidar shows no strip, the mapped line and `half_width` are kept."""
    p, centre, s = follow(line, power)
    on = np.ones(len(p), bool) if trust else tf.visible(s, 1.5, .8, 20)
    left, right, seen = surface(centre, rasters["bright"], rasters["canopy"])
    seen &= on
    n = tf.normals(centre)
    width = np.full(len(p), half_width)
    if seen.any():
        # Between two places where both edges are seen, the width is interpolated
        at = np.arange(len(p))
        width = np.interp(at, at[seen], np.clip((left + right)[seen] / 2, 1, MAX_HALF_WIDTH))
        shift = np.interp(at, at[seen], np.clip((right - left)[seen] / 2, -3, 3))
        centre = centre + nd.gaussian_filter1d(shift, 5, mode="nearest")[:, None] * n
    # Join the mapped line over about 15 m where the road is not visible
    if not on.all():
        away, last = nd.distance_transform_edt(~on, return_indices=True) if on.any() else (np.full(len(p), 99), None)
        keep = np.clip(1 - away / 15, 0, 1)
        moved = (centre - p)[last[0]] if on.any() else centre - p
        centre = p + moved * keep[:, None]
        width = np.where(on, width, half_width)
    return dict(centre=nd.gaussian_filter1d(centre, 3, axis=0, mode="nearest"), mapped=p,
                half_width=nd.gaussian_filter1d(width, 5, mode="nearest"), visible=on, measured=seen,
                shift=np.hypot(*(centre - p).T), strength=s)


def pavement(rasters):
    """1 where the ground is bare, dark and even, as on asphalt: per raster cell, and as strip strength per 1 m cell."""
    b = rasters["bright"].astype("f4")
    mean = nd.gaussian_filter(b, 2)
    rough = np.sqrt(np.maximum(nd.gaussian_filter((b - mean) ** 2, 2), 0))
    on = (rough < PAVED_ROUGH) & (mean > PAVED_ECHO[0]) & (mean < PAVED_ECHO[1]) & (rasters["canopy"] < .5)
    on = on.astype("f4")
    return on, np.maximum(ridge(halve(on), (6, 9)), 0) * 4


def fit_pavement(road, on, strip):
    """Move a fitted road from the middle of its clearing to its pavement, on the stretches where that is visible."""
    p, centre, s = follow(road["centre"], strip)
    n = tf.normals(centre)
    x, y = (centre[:, k, None] + tf.WIDE * n[:, k, None] for k in (0, 1))
    part = nd.gaussian_filter1d(tf.read(on, x, y), 6, axis=0, mode="nearest") > .5
    edges = []
    for sign in (-1, 1):
        off = ~part[:, np.flatnonzero(sign * tf.WIDE >= 0)[::sign]]
        edges.append(np.where(off.any(1), off.argmax(1), 99) * tf.STEP)
    left, right = edges
    seen = tf.visible(s, 1.5, .8, 20) & (left + right > 4) & (left + right < 2 * MAX_HALF_WIDTH)
    if seen.sum() < 20:
        return dict(road, paved=np.zeros(len(p), bool))
    at = np.arange(len(p))
    shift, width = (np.interp(at, at[seen], v[seen] / 2) for v in (right - left, left + right))
    centre = centre + nd.gaussian_filter1d(shift, 5, mode="nearest")[:, None] * n
    # The followed line has one point per metre, like the road, but not quite the same number
    old = np.linspace(0, len(p) - 1, len(road["half_width"]))
    keep = {k: np.interp(at, old, road[k].astype(float)) for k in ("half_width", "visible", "measured", "strength")}
    near = np.clip(1 - nd.distance_transform_edt(~seen) / 15, 0, 1)
    centre = p + (centre - p) * near[:, None]
    q = np.column_stack([np.interp(at, old, road["mapped"][:, k]) for k in (0, 1)])
    return dict(centre=nd.gaussian_filter1d(centre, 3, axis=0, mode="nearest"), mapped=q, paved=near > .5,
                half_width=nd.gaussian_filter1d(width * near + keep["half_width"] * (1 - near), 5, mode="nearest"),
                visible=(keep["visible"] > .5) | seen, measured=(keep["measured"] > .5) | seen,
                shift=np.hypot(*(centre - q).T), strength=np.maximum(keep["strength"], s))


def trace(mask):
    """Split a skeleton into lines between ends and junctions, without the side branches under 25 m."""
    around = np.array([(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)])

    def walk(cells):
        near = {c: [q for d in around if (q := (c[0] + d[0], c[1] + d[1])) in cells] for c in cells}
        nodes = [c for c in cells if len(near[c]) != 2]
        done, lines = set(), []
        for start in nodes + sorted(cells):
            for step in near[start]:
                if (start, step) in done or (start not in nodes and any(start in q for q in lines)):
                    continue
                line = [start, step]
                done |= {(start, step), (step, start)}
                while len(near[line[-1]]) == 2 and line[-1] != start:
                    nxt = [q for q in near[line[-1]] if q != line[-2]][0]
                    done |= {(line[-1], nxt), (nxt, line[-1])}
                    line.append(nxt)
                lines.append(line)
        return near, lines

    cells = set(map(tuple, np.argwhere(mask).tolist()))
    for _ in range(3):
        near, lines = walk(cells)
        spurs = [q for q in lines if len(q) < 25 and (len(near[q[0]]) == 1) != (len(near[q[-1]]) == 1)]
        if not spurs:
            break
        for q in spurs:
            cells -= {c for c in q if len(near[c]) <= 2}
        rest = np.zeros(mask.shape, bool)
        rest[tuple(np.array(sorted(cells)).T)] = True
        cells = set(map(tuple, np.argwhere(skeletonize(rest)).tolist()))    # clears what is left at the junction
    return [np.array(q)[:, ::-1] + .5 for q in walk(cells)[1] if len(q) > 3]
