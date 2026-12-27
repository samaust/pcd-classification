"""Learn the weights and thresholds of trail_fit.py, and measure how far they can be trusted.

Usage: python calibrate.py ORIGINAL_DIR TRAILS_REPO [--rasters CACHE.npz]

Writes model.json and prints the checks reported in docs/trail-classification.md. Decoys are copies of the real
trail lines, turned and moved to places at least 15 m from any mapped line: whatever is "found" there is a false alarm.
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import classify_trails as ct     # first: it limits the maths threads before numpy loads
import numpy as np
from scipy import ndimage as nd
from scipy.optimize import minimize
from shapely import points, union_all
from shapely.geometry import LineString

import trail_fit as tf

BESIDE = [int(d / tf.STEP) for d in (-7, -5, -4, 4, 5, 7)]


def make_decoys(trails, every, inside, count, seed):
    """`inside(points)` tells which points are on mapped land."""
    rng, mapped, result = np.random.default_rng(seed), union_all(every), []
    span = np.concatenate([q for _, q in trails])
    low, high = span.min(0) - 100, span.max(0) + 100
    lines = [np.array(q) for _, q in trails if LineString(q).length > 60]
    while len(result) < count:
        q = lines[rng.integers(len(lines))]
        a = rng.uniform(0, 2 * np.pi)
        q = (q - q.mean(0)) @ [[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]] + rng.uniform(low, high)
        if LineString(q).distance(mapped) >= 15 and inside(tf.resample(q)).all():
            result.append(q)
    return result


def count_ground(path):
    """Ground points per 20 m square."""
    t = ct.read_tile(path)
    g = t["old"] == ct.GROUND
    return np.histogram2d(t["y"][g], t["x"][g], bins=(np.arange(102) * 20, np.arange(152) * 20))[0]


def train(sets, paths):
    """Logistic regression: positions on the path against positions 4 to 7 m beside it."""
    on, off = [], []
    for (_, f, excluded), path in zip(sets, paths):
        rows = np.arange(len(path))
        on.append(f[rows, path])
        for d in BESIDE:
            j = np.clip(path + d, 0, len(tf.OFFSETS) - 1)
            off.append(f[rows, j][~excluded[rows, j]])
    on, off = np.concatenate(on), np.concatenate(off)
    a = np.c_[np.r_[on, off], np.ones(len(on) + len(off))]
    sign = np.r_[np.ones(len(on)), -np.ones(len(off))]
    w = np.r_[np.full(len(on), .5 / len(on)), np.full(len(off), .5 / len(off))]

    def loss(b):
        m = sign * (a @ b)
        return (w * np.logaddexp(0, -m)).sum() + 1e-3 * (b[:-1] ** 2).sum(), \
            -a.T @ (w * sign / (1 + np.exp(m))) + np.r_[2e-3 * b[:-1], 0]

    # No feature may count against a trail
    return minimize(loss, np.zeros(a.shape[1]), jac=True, bounds=[(0, None)] * (a.shape[1] - 1) + [(None, None)]).x


def evidence(b, sets):
    return [f @ b[:-1] + b[-1] for _, f, _ in sets]


def follow(b, sets):
    paths = [tf.best_path(e, s[2]) for e, s in zip(evidence(b, sets), sets)]
    return paths, [tf.contrast(e, q, s[2]) for e, q, s in zip(evidence(b, sets), paths, sets)]


def learn(sets, rounds=4):
    """Alternate between learning from the current paths and following the trails again, from the GPS lines."""
    paths = [np.full(len(f), tf.CENTRE) for _, f, _ in sets]
    for _ in range(rounds):
        b = train(sets, paths)
        paths, _ = follow(b, sets)
    return b


def found(scores, strong, weak):
    seen = np.concatenate([tf.visible(s, strong, weak) for s in scores])
    return seen.mean()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("original", type=Path)
    a.add_argument("trails_repo", type=Path)
    a.add_argument("--rasters", type=Path)
    a = a.parse_args()
    everything, every = ct.map_lines(a.trails_repo)
    # The lidar cannot show a trail that was not built yet: those are a test, not something to learn from
    trails = [t for t in everything if t[0] not in ct.newer_trails()]
    newer = [t for t in everything if t[0] in ct.newer_trails()]
    paths = sorted(a.original.glob("*.laz"))

    # Coarse map of the land, only used to keep decoys out of the lakes
    land = np.zeros((101, 151), bool)
    with ProcessPoolExecutor(4) as pool:
        for n in pool.map(count_ground, paths):
            land |= n > 80

        def inside(p):
            i, j = (p[:, 1] // 20).astype(int), (p[:, 0] // 20).astype(int)
            ok = (i >= 0) & (j >= 0) & (i < 100) & (j < 150)
            ok[ok] = land[i[ok], j[ok]]
            return ok

        decoys = make_decoys(trails, every, inside, 100, seed=1)
        if a.rasters and a.rasters.exists():
            rasters = dict(np.load(a.rasters))
        else:
            _, rasters = ct.build_rasters(paths, [q for _, q in everything] + decoys, pool)
            if a.rasters:
                np.savez(a.rasters, **rasters)

    def prepare(line, others):
        p = tf.resample(line)
        x, y, f = tf.profiles(p, rasters)
        return p, f, tf.not_ours(p, x, y, others)

    real = [prepare(q, every) for _, q in trails]
    fake = [prepare(q, []) for q in decoys]
    b = learn(real)
    ref, test = fake[::2], fake[1::2]

    def thresholds(b):
        s = np.concatenate(follow(b, ref)[1])
        return float(np.percentile(s, 99)), float(np.percentile(s, 96))

    strong, weak = thresholds(b)
    paths, scores = follow(b, real)
    print("weights", dict(zip(tf.FEATURES, b[:-1].round(2))), "constant", b[-1].round(2))
    print(f"strong {strong:.2f}, weak {weak:.2f}")
    print(f"visible: trails {found(scores, strong, weak):.0%} of {sum(map(len, scores))} m, "
          f"decoys not used for the thresholds {found(follow(b, test)[1], strong, weak):.1%} of {sum(len(s[0]) for s in test)} m")

    # A newer trail may start on an older one, so only what is more than 8 m from the older lines counts
    older, seen, total = union_all([LineString(q) for _, q in trails]), {}, {}
    late = [prepare(q, every) for _, q in newer]
    for (name, _), (p, _, _), s in zip(newer, late, follow(b, late)[1]):
        alone = older.distance(points(p)) > 8
        seen[name] = seen.get(name, 0) + int((tf.visible(s, strong, weak) & alone).sum())
        total[name] = total.get(name, 0) + int(alone.sum())
    print(f"trails newer than the lidar: {sum(seen.values()) / sum(total.values()):.1%} visible of {sum(total.values())} m",
          {n: f"{seen[n]}/{total[n]}" for n in total})

    # Same, with weights learned on other trails. Grouped by name, so shared stretches can still leak a little
    names = sorted({n for n, _ in trails})
    seen = total = false = 0
    for k in range(3):
        held = [i for i, (n, _) in enumerate(trails) if names.index(n) % 3 == k]
        c = learn([real[i] for i in range(len(real)) if i not in held])
        limits = thresholds(c)
        s = follow(c, [real[i] for i in held])[1]
        seen += found(s, *limits) * sum(map(len, s))
        total += sum(map(len, s))
        false += found(follow(c, test)[1], *limits) / 3
    print(f"trails held out of the training: {seen / total:.0%} visible, decoys {false:.1%}")

    masks = [tf.visible(s, strong, weak) for s in scores]
    at = np.concatenate([tf.OFFSETS[q][m] for q, m in zip(paths, masks)])
    print(f"shift from the GPS line where visible: median {np.median(abs(at)):.1f} m, 90 % under {np.percentile(abs(at), 90):.1f} m, "
          f"mean to the right {at.mean():.2f} m")

    # Ground only against trees only: two independent looks at the same trail
    ground = np.isin(tf.FEATURES, ("trench", "trench_wide", "bench", "bright"))
    split = []
    for use in (ground, ~ground):
        c = b * np.r_[use, True]
        split.append(follow(c, real)[0])
    diff = np.concatenate([(tf.OFFSETS[u] - tf.OFFSETS[v])[m] for u, v, m in zip(*split, masks)])
    apart = np.concatenate([tf.OFFSETS[u][m] for u, m in zip(split[0], masks)])
    print(f"ground only against trees only: median difference {np.median(abs(diff)):.1f} m, within 1 m on {(abs(diff) <= 1).mean():.0%}, "
          f"correlation of the shifts {np.corrcoef(apart, apart - diff)[0, 1]:.2f}")

    # Start from a GPS line made worse on purpose
    rng, error, before = np.random.default_rng(5), [], []
    for (p, _, _), q, m, (_, line) in zip(real, paths, masks, trails):
        if len(p) < 60:
            continue
        noise = nd.gaussian_filter1d(rng.normal(size=len(p)), 25, mode="nearest")
        noise = noise / (noise.std() + 1e-9) * 2
        n = tf.normals(p)
        p2, f2, ex2 = prepare(p + noise[:, None] * n, every)
        good = p + tf.OFFSETS[q][:, None] * n
        again = p2 + tf.OFFSETS[tf.best_path(f2 @ b[:-1] + b[-1], ex2)][:, None] * tf.normals(p2)
        d = LineString(again)
        error.append(d.distance(points(good))[m])
        before.append(LineString(p2).distance(points(good))[m])
    error, before = np.concatenate(error), np.concatenate(before)
    print(f"GPS line moved by 2 m (standard deviation): found again within 0.5 m on {(error <= .5).mean():.0%} and 1 m on "
          f"{(error <= 1).mean():.0%}; the moved GPS line itself is within 1 m on {(before <= 1).mean():.0%}")

    out = dict(weights={k: round(float(v), 3) for k, v in zip(tf.FEATURES, b)}, constant=round(float(b[-1]), 3),
               strong=round(strong, 2), weak=round(weak, 2), cover=.5)
    Path(__file__).with_name("model.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
