# Trail points: moving the GPS lines onto the lidar

Run on 2026-12-27 on the six tiles. It replaces the first trail rule (every ground point within 1 m of the GPS line) and writes the same class, 64.

**Result: on 70 % of the trail length, the lidar shows the trail and decides where it is. The rest follows the GPS line.** No trail was surveyed on the ground, so the checks below measure consistency, not true accuracy.

![Two areas: tree gaps, ground relief, trail points before and after](trail-classification.jpg)

## The three cases

Each metre of each summer trail gets one case.

| Case | When | Position | Width | Share of 15.5 km |
|---|---|---|---|---|
| 1. Trail newer than the lidar, or no mark | No trail shape, and the ground is in the open | GPS line | 1.2 m | 5 % |
| 2. Trail visible in the lidar | Trench, tree gap or bare ground stands out | Found in the lidar, up to 7 m from the GPS line | Measured, 1.2 to 4 m | 70 % |
| 3. Trail hidden | No trail shape, and more than half of the first returns are above 0.5 m | GPS line | 1.2 m | 26 % |

Shares are rounded. The length counts a stretch twice when a summer trail and a fat bike trail share it.

The lidar cannot tell a trail built after July 2024 from one that leaves no mark on open ground. Cases 1 and 3 give the same points; only the label differs. Trails known to be newer can be forced into case 1 with `--built-after-survey NAME`, which matters if the lidar shows something else nearby.

## Method for case 2

1. **Profiles.** Every metre, a profile across the GPS line reads the terrain, tree height, shrubs and ground echo strength.
2. **Evidence.** Seven features are compared with the ground beside: a trench (narrow and wide), a flat bench on a slope, a gap in the trees (narrow and wide), fewer shrubs, and a stronger ground echo. Their weights are learned from the trails themselves by logistic regression, alternating with step 3.
3. **Best path.** Dynamic programming finds the smooth path with the most evidence. The GPS line is only a weak pull. Positions that belong to another trail, a road or another leg of a switchback are excluded.
4. **Decision.** The path counts as visible if it stands out more than paths found along decoys. Otherwise the GPS line is kept, and joined over about 10 m.
5. **Width.** The edges are where the ground has risen half way up the side of the trench, corrected for smoothing. In a simulation, trenches of 2 to 4 m are measured within about 0.15 m, and anything narrower than about 1.5 m comes out as 1.3 to 1.6 m.

Ground points inside the resulting shape become class 64. Vegetation above the trail keeps its class.

## Checks

Decoys are copies of the real lines, turned and placed at least 15 m from any mapped trail or road. Whatever is "visible" there is a false alarm, or an unmapped path.

| Check | Result |
|---|---|
| Visible on the real trails | 69 % of 15.5 km (70 % after joining) |
| Visible on decoys not used to set the thresholds | 3.5 % of 12.3 km |
| Visible on trails left out of the training | 69 % (decoys 3.8 %) |
| Shift from the GPS line where visible | median 1.0 m, 90 % under 2.5 m |
| Path from the ground alone against path from the trees alone | median difference 0.5 m, within 1 m on 71 % |
| GPS lines moved by 2 m (standard deviation) on purpose | same place found within 1 m on 86 %; the moved lines themselves are within 1 m on 35 % |

The left-out test groups trails by name, so a stretch shared by two trails can still be in both groups.

## Effect on the points

| Tile | Trail points before | After | In both |
|---|---|---|---|
| 24_3825574F06_DC | 48,202 | 98,364 | 34,165 |
| 24_3825575F06_DC | 2,560 | 3,482 | 1,689 |
| 24_3835574F06_DC | 19,370 | 50,562 | 12,862 |

The three other tiles have no summer trail and do not change. In every tile, all fields except the classification are identical to the input.

**49,208 of the new trail points were class 11 (road).** The widest trails, such as La Promenade, La Rencontre and Le Retour, are also mapped as tracks in OpenStreetMap, and the first rule gave them to the road. The trail now wins. Points of the track beyond 4 m stay in class 11.

## Limits

- On wide clearings and at large junctions, the path can sit to one side of the tread.
- Winter-only trails are still left out.
- The weights and thresholds in `model.json` were learned on these tiles. Run `calibrate.py` again for other data.

## Running it

Needs Python with laspy (and lazrs), numpy, scipy and shapely. Takes about a minute on four cores.

```
cd trails
python classify_trails.py ORIGINAL_DIR CLASSIFIED_DIR TRAILS_REPO OUT_DIR
python calibrate.py ORIGINAL_DIR TRAILS_REPO     # only to learn model.json again
python -m pytest                                 # also needs pytest
```

`CLASSIFIED_DIR` holds the output of `pilot/classify_rules.py` ([PR 1](https://github.com/samaust/pcd-classification/pull/1)). `OUT_DIR` also receives `trails.geojson`, with the case, width and shift of each stretch.

## Credits and licences

- Lidar: © Gouvernement du Québec, CC BY 4.0. Points reclassified.
- Trail lines: GPS tracks by Samuel Austin, and © OpenStreetMap contributors, ODbL, through the mtb-map-sentiers-du-club-norcycle project.
