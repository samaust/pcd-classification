"""Cut the pilot area: one tile plus the first 300 m of the tile to the north.

Usage: python make_area.py TILE_SOUTH.laz TILE_NORTH.laz NORTH_LIMIT pilot.laz
"""
import sys

import laspy
import numpy as np

south, north = laspy.read(sys.argv[1]), laspy.read(sys.argv[2])
assert (south.header.offsets == north.header.offsets).all() and (south.header.scales == north.header.scales).all()
strip = north.points.array[np.asarray(north.y) < float(sys.argv[3])]

header = laspy.LasHeader(version="1.4", point_format=6)
header.scales, header.offsets = south.header.scales, south.header.offsets
header.vlrs, header.global_encoding = south.header.vlrs, south.header.global_encoding
points = np.concatenate([south.points.array, strip])
out = laspy.LasData(header, laspy.ScaleAwarePointRecord(points, south.header.point_format, header.scales, header.offsets))
out.write(sys.argv[4])
print(len(points), "points")
