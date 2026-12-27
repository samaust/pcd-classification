"""Find where a bike trail really runs in the lidar, starting from its GPS line.

Everything here works in local metres (x to the east, y to the south) on rasters of CELL metres.
See docs/trail-classification.md for the method.
"""
import json
from pathlib import Path

import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import QhullError, cKDTree
from shapely import distance, points, prepare, union_all
from shapely.geometry import LineString

CELL = .5                                   # raster cell (m)
CORRIDOR = 24                               # rasters are only filled this close to a line (m)
STEP = .25                                  # spacing of the offsets tried across the trail (m)
WIDE = np.arange(-20, 20 + STEP / 2, STEP)  # offsets sampled, to the right of the direction of travel
KEEP = slice(32, len(WIDE) - 32)            # offsets with a full set of side samples: -12 to 12 m
OFFSETS = WIDE[KEEP]
CENTRE = len(OFFSETS) // 2
REACH = 7.0                                 # the trail is searched up to this far from the GPS line (m)
FEATURES = ("trench", "trench_wide", "bench", "gap", "gap_wide", "clear", "bright")

LIDAR, OPEN, HIDDEN = 2, 1, 3               # the three cases; OPEN is "no trail visible on bare ground"
BIKE_HALF_WIDTH = .6                        # tread half width where the lidar does not show one (m)
MAX_HALF_WIDTH = 2.0
BLUR = .4                                   # half width that a very narrow trench seems to have in the terrain (m)


# ---------------------------------------------------------------- rasters

def corridor(lines, shape):
    """Cells within CORRIDOR metres of a line."""
    mask = np.ones(shape, bool)
    for line in lines:
        p = resample(line, CELL)
        ix, iy = (p / CELL).astype(int).T
        ok = (ix >= 0) & (iy >= 0) & (ix < shape[1]) & (iy < shape[0])
        mask[iy[ok], ix[ok]] = False
    return nd.distance_transform_edt(mask) * CELL <= CORRIDOR


def terrain_block(x, y, z, x0, y0, wanted):
    """Ground height at the wanted cells of one block, by linear interpolation of the ground points."""
    out = np.full(wanted.shape, np.nan, "f4")
    if wanted.any() and len(x) > 3:
        iy, ix = np.nonzero(wanted)
        try:
            surface = LinearNDInterpolator(np.c_[x - x0, y - y0], z)
        except QhullError:
            return out
        out[iy, ix] = surface((ix + .5) * CELL, (iy + .5) * CELL)
    return out


def fill(grid):
    """Give empty cells the value of the nearest filled one, so that smoothing has no holes."""
    empty = np.isnan(grid)
    if empty.all():
        raise ValueError("no ground points near the lines")
    return grid[tuple(nd.distance_transform_edt(empty, return_distances=False, return_indices=True))]


def ratio(top, bottom, sigma, least):
    return nd.gaussian_filter(top, sigma) / np.maximum(nd.gaussian_filter(bottom, sigma), least)


def layers(terrain, counts):
    """Smoothed rasters that the profiles are read from. `counts` comes from classify_trails.count_points."""
    ground = nd.gaussian_filter(terrain, .8)
    relief = ground - nd.gaussian_filter(ground, 6)
    near, far = ratio(counts["brightness"], counts["ground"], 1.2, .02), ratio(counts["brightness"], counts["ground"], 8, .02)
    return dict(ground=ground,
                rough=np.sqrt(nd.gaussian_filter(relief ** 2, 8)) + .04,
                canopy=nd.gaussian_filter(np.minimum(counts["top"], 15), 1),
                shrubs=ratio(counts["low"], counts["first"], 1, .05),
                bright=np.where(nd.gaussian_filter(counts["ground"], 1.2) > .03, near, far),
                density=nd.gaussian_filter(counts["ground"], 4),
                cover=ratio(counts["covered"], counts["first"], 1, .05))


# ---------------------------------------------------------------- profiles across a line

def resample(line, step=1.0):
    line = LineString(line)
    n = max(int(round(line.length / step)), 3)
    return np.array([line.interpolate(d).coords[0] for d in np.linspace(0, line.length, n + 1)])


def normals(p):
    q = nd.gaussian_filter1d(p, 2, axis=0, mode="nearest")
    t = np.gradient(q, axis=0)
    t /= np.hypot(*t.T)[:, None] + 1e-9
    return np.c_[-t[:, 1], t[:, 0]]


def read(raster, x, y):
    return nd.map_coordinates(raster, [y / CELL - .5, x / CELL - .5], order=1, mode="nearest")


def side(a, metres):
    """Value `metres` further to the right on the same profile."""
    return np.roll(a, -int(round(metres / STEP)), 1)


def profiles(p, rasters):
    """Positions and features for each metre of the line (rows) and each offset (columns)."""
    n = normals(p)
    x, y = (p[:, k, None] + WIDE * n[:, k, None] for k in (0, 1))
    g, c, s, b, rough = (read(rasters[k], x, y) for k in ("ground", "canopy", "shrubs", "bright", "rough"))

    def rim(a, *metres):
        return sum(side(a, m) + side(a, -m) for m in metres) / (2 * len(metres))

    f = np.stack([
        np.clip((rim(g, 2) - g) / rough, -2, 2),                       # lower than the ground 2 m away
        np.clip((rim(g, 3.5) - g) / rough, -2, 2),                     # the same for a wide track
        np.clip(abs(side(g, 4) - side(g, -4)) / 4 - abs(side(g, .75) - side(g, -.75)) / .75, -1, 1),  # flat on a slope
        np.clip(np.log1p(rim(c, 3, 4.5)) - np.log1p(c), -1.5, 1.5),    # lower trees than beside
        np.clip(np.log1p(rim(c, 6, 8)) - np.log1p(c), -1.5, 1.5),      # the same for a wide track
        np.clip(rim(s, 3) - s, -1, 1),                                 # fewer shrubs than beside
        np.clip((b - rim(b, 3.5)) / .3, -2, 2)], -1)                   # stronger ground echo: packed or bare soil
    f = nd.gaussian_filter1d(f, 2, axis=0, mode="nearest")
    return x[:, KEEP], y[:, KEEP], f[:, KEEP]


def not_ours(p, x, y, others):
    """Positions that belong to another line, or to another leg of the same switchback."""
    own = LineString(p)
    near, leg = cKDTree(p).query(np.stack([x, y], -1))
    result = (abs(leg - np.arange(len(p))[:, None]) > 12) & (near < abs(OFFSETS) - .5)
    # Where two lines share the same trail they are less than 3 m apart, and nothing is excluded
    rest = [o for o in (o.difference(own.buffer(3)) for o in others if o.distance(own) < 15) if not o.is_empty]
    if rest:
        rest = union_all(rest)
        prepare(rest)
        result |= distance(points(x, y), rest) < abs(OFFSETS) - 1
    return result


# ---------------------------------------------------------------- best path and evidence

def best_path(evidence, excluded, stiffness=8.0, gps_sigma=8.0):
    """Offset index per metre with the most evidence in total (Viterbi).

    The GPS line is only a weak pull towards 0, so that the lidar decides where it shows something.
    """
    columns = np.flatnonzero(abs(OFFSETS) <= REACH)
    cost = -evidence[:, columns] + OFFSETS[columns] ** 2 / (2 * gps_sigma ** 2) + 50 * excluded[:, columns]
    moves = np.arange(-3, 4)
    price = stiffness * (moves * STEP) ** 2
    n, m = cost.shape
    total, back = cost[0].copy(), np.zeros((n, m), int)
    for i in range(1, n):
        options = np.full((len(moves), m), np.inf)
        for a, move in enumerate(moves):
            lo, hi = max(0, move), min(m, m + move)
            options[a, lo:hi] = total[lo - move:hi - move] + price[a]
        back[i] = options.argmin(0)
        total = options.min(0) + cost[i]
    path = np.empty(n, int)
    j = total.argmin()
    for i in range(n - 1, -1, -1):
        path[i] = columns[j]
        j -= moves[back[i, j]] if i else 0
    return path


def contrast(evidence, path, excluded):
    """Evidence on the path minus evidence 4 to 8 m beside it, averaged over about 25 m of trail."""
    rows = np.arange(len(path))
    beside, weight = np.zeros(len(path)), np.full(len(path), 1e-9)
    for d in (-8, -6, -5, -4, 4, 5, 6, 8):
        j = path + int(d / STEP)
        ok = (j >= 0) & (j < len(OFFSETS))
        ok[ok] = ~excluded[rows[ok], j[ok]]
        beside[ok] += evidence[rows[ok], j[ok]]
        weight[ok] += 1
    # Beside a junction there may be nothing to compare with: borrow it from further along
    beside, weight = (nd.gaussian_filter1d(a, 6, mode="nearest") for a in (beside, weight))
    return nd.gaussian_filter1d(evidence[rows, path] - beside / weight, 8, mode="nearest")


def visible(score, strong, weak, shortest=10):
    """Runs above `weak` that reach `strong` somewhere and last at least `shortest` metres."""
    label, n = nd.label(score > weak)
    result = np.zeros(len(score), bool)
    for k in range(1, n + 1):
        run = label == k
        if score[run].max() > strong and run.sum() >= min(shortest, len(score)):
            result |= run
    gaps, n = nd.label(~result)
    for k in range(1, n + 1):
        gap = np.flatnonzero(gaps == k)
        if len(gap) < shortest and gap[0] > 0 and gap[-1] < len(score) - 1:
            result[gap] = True
    return result


def tread(p, path, rasters):
    """Left and right edge of the trench around the path: where the ground has risen half way to the rim."""
    n = normals(p)
    x, y = (p[:, k, None] + WIDE * n[:, k, None] for k in (0, 1))
    g = read(rasters["ground"], x, y)
    first, half = path + KEEP.start, int(4 / STEP)
    rows = np.arange(len(p))[:, None]
    g = g[rows, first[:, None] + np.arange(-half, half + 1)]
    across = np.linspace(-1, 1, 2 * half + 1)
    g = g - (g[:, :1] + g[:, -1:]) / 2 - across * (g[:, -1:] - g[:, :1]) / 2   # remove the slope of the hillside
    g = nd.gaussian_filter1d(g, 5, axis=0, mode="nearest")
    middle = slice(half - 2, half + 3)
    bottom = g[:, middle].min(1)
    edges = []
    for part in (g[:, half::-1], g[:, half:]):
        rim = part[:, :int(3.5 / STEP)].max(1)
        level = (bottom + (rim - bottom) / 2)[:, None]
        k = np.maximum((part > level).argmax(1), 1)
        inner, outer = part[rows[:, 0], k - 1], part[rows[:, 0], k]
        reach = (k - 1 + np.clip((level[:, 0] - inner) / np.maximum(outer - inner, 1e-6), 0, 1)) * STEP
        # The smoothed terrain makes a trench look wider than it is
        reach = np.sqrt(np.maximum(reach ** 2 - BLUR ** 2, 0))
        # A trench of less than 4 cm is within the noise of the ground points
        edges.append(np.where(rim - bottom > .04, np.clip(reach, BIKE_HALF_WIDTH, MAX_HALF_WIDTH), BIKE_HALF_WIDTH))
    return edges


def fit(line, others, rasters, model, built_after_survey=False):
    """Case, centre and half width of the trail for each metre of a GPS line."""
    p = resample(line)
    x, y, f = profiles(p, rasters)
    excluded = not_ours(p, x, y, others)
    evidence = f @ np.array([model["weights"][k] for k in FEATURES]) + model["constant"]
    path = best_path(evidence, excluded)
    score = contrast(evidence, path, excluded)
    seen = np.zeros(len(p), bool) if built_after_survey else visible(score, model["strong"], model["weak"])

    left, right = tread(p, path, rasters)
    offset = np.where(seen, OFFSETS[path] + (right - left) / 2, 0)
    half = np.where(seen, (left + right) / 2, BIKE_HALF_WIDTH)
    # Next to a visible stretch the trail joins the GPS line over about 10 m instead of jumping to it
    if seen.any() and not seen.all():
        away, last = nd.distance_transform_edt(~seen, return_indices=True)
        offset = offset[last[0]] * np.clip(1 - away / 10, 0, 1)
    offset = nd.gaussian_filter1d(offset, 2, mode="nearest")
    half = nd.gaussian_filter1d(half, 2, mode="nearest")

    near = abs(OFFSETS) <= 1
    cover = nd.gaussian_filter1d(read(rasters["cover"], x[:, near], y[:, near]).mean(1), 8, mode="nearest")
    case = np.where(seen, LIDAR, np.where((cover >= model["cover"]) & (not built_after_survey), HIDDEN, OPEN))
    centre = p + offset[:, None] * normals(p)
    return dict(gps=p, centre=centre, half_width=half, case=case, offset=offset, score=score, cover=cover,
                path=path, features=f, excluded=excluded)


def joints(results, ends=2.0, longest=6.0):
    """Links between the end of a trail and the trail it meets, when only one of the two was moved."""
    links = []
    for i, r in enumerate(results):
        for k in (0, -1):
            here, at_gps = r["centre"][k], r["gps"][k]
            for j, other in enumerate(results):
                if i == j or np.hypot(*(other["gps"] - at_gps).T).min() > ends:
                    continue
                d = np.hypot(*(other["centre"] - here).T)
                if .5 < d.min() < longest:
                    links.append(LineString([here, other["centre"][d.argmin()]]).buffer(BIKE_HALF_WIDTH))
    return links


def footprint(result, case):
    """Ground covered by the stretches of a trail that belong to one case."""
    c, h, k = result["centre"], result["half_width"], result["case"]
    parts = [LineString(c[i:i + 2]).buffer((h[i] + h[i + 1]) / 2) for i in range(len(c) - 1) if k[i] == case]
    return union_all(parts) if parts else None


def load_model(path=Path(__file__).with_name("model.json")):
    return json.loads(Path(path).read_text())
