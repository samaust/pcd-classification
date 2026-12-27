"""Classify one tile with a margin taken from its neighbours, so nothing changes at the tile edges.

Usage: python classify_tile.py TILE.laz LIDAR_DIR TRAILS_REPO OUT_DIR

Writes OUT_DIR/TILE.laz (only the tile's own points, in their original order) and OUT_DIR/TILE-roofs.json.
Every field except the classification is kept. `pdal` must be on the PATH. The original tile is only read.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import laspy
import numpy as np

from classify_rules import classify

MARGIN = 60  # metres


def with_margin(tile, lidar_dir):
    """The tile's points followed by the neighbours' points within the margin."""
    las = laspy.read(tile)
    (west, south), (east, north) = las.header.mins[:2] - MARGIN, las.header.maxs[:2] + MARGIN
    parts = [las.points.array]
    for path in sorted(Path(lidar_dir).glob("*.laz")):
        if path.name == tile.name:
            continue
        with laspy.open(path) as reader:
            head = reader.header
            if head.mins[0] > east or head.maxs[0] < west or head.mins[1] > north or head.maxs[1] < south:
                continue
            other = reader.read()
        assert (head.offsets == las.header.offsets).all() and (head.scales == las.header.scales).all()
        x, y = np.asarray(other.x), np.asarray(other.y)
        parts.append(other.points.array[(x >= west) & (x <= east) & (y >= south) & (y <= north)])
    header = laspy.LasHeader(version="1.4", point_format=6)
    header.scales, header.offsets = las.header.scales, las.header.offsets
    header.vlrs, header.global_encoding = las.header.vlrs, las.header.global_encoding
    points = laspy.ScaleAwarePointRecord(np.concatenate(parts), las.point_format, header.scales, header.offsets)
    return las, laspy.LasData(header, points)


def unassign_objects(las, classes):
    """Move the points of the objects listed in objects.json to class 1 (unassigned)."""
    x, y, z = np.asarray(las.x), np.asarray(las.y), np.asarray(las.z)
    classes, moved = classes.copy(), {}
    for obj in json.loads((Path(__file__).resolve().parent / "objects.json").read_text())["objects"]:
        dist = np.hypot(x - obj["E"], y - obj["N"])
        ground = (dist < 8) & (classes == 2)
        if not ground.any():
            continue
        raised = np.isin(classes, (3, 4, 5)) & (z > np.median(z[ground]) + 1.2)
        found = (dist < obj["radius_m"]) & (raised | (classes == 6))
        classes[found] = 1
        moved[obj["id"]] = int(found.sum())
    return classes, moved


def main(tile, lidar_dir, repo, out_dir):
    tile, out_dir = Path(tile), Path(out_dir)
    las, area = with_margin(tile, lidar_dir)
    with tempfile.TemporaryDirectory() as tmp:
        area.write(f"{tmp}/pilot.laz")
        pipeline = Path(__file__).resolve().parent / "features.json"
        subprocess.run(["pdal", "pipeline", str(pipeline)], cwd=tmp, check=True)
        new, roofs = classify(area, laspy.read(f"{tmp}/features.las"), repo)

    las.classification, moved = unassign_objects(las, np.asarray(new[:len(las.points)]))
    out_dir.mkdir(parents=True, exist_ok=True)
    las.write(out_dir / tile.name)
    (west, south), (east, north) = las.header.mins[:2], las.header.maxs[:2]
    roofs = [r for r in roofs if west <= r["E"] < east and south <= r["N"] < north]
    objects = json.loads((Path(__file__).resolve().parent / "objects.json").read_text())["objects"]
    roofs = [r for r in roofs if all(np.hypot(r["E"] - o["E"], r["N"] - o["N"]) > 2 for o in objects)]
    (out_dir / f"{tile.stem}-roofs.json").write_text(json.dumps(roofs, indent=1))
    counts = zip(*np.unique(np.asarray(las.classification), return_counts=True))
    print(tile.stem, len(roofs), "roofs;", "unassigned objects", moved, {int(k): int(n) for k, n in counts})


if __name__ == "__main__":
    main(*sys.argv[1:])
