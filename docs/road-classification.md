# Roads and ski trails: placing them with the lidar

Run on 2026-12-27 on the output of [`trails/`](trail-classification.md). It replaces the first road rule (a fixed width around the OpenStreetMap line) for class 11, and adds the user-defined class **65, ski trail**. Bike trail points (64) are not touched.

![Roads, ski trails, bike trails and unidentified paths](road-classification.jpg)

**Result: roads now follow what the lidar shows, with a measured width.** Nothing was surveyed on the ground, so the checks below measure consistency, not true accuracy.

| Kind | Length in the tiles | Seen in the lidar | Median width | Median shift | Class |
|---|---|---|---|---|---|
| Public road | 2,380 m | 2,276 m | 11.5 m | 2.2 m | 11 |
| Service road | 2,234 m | 1,678 m | 9.9 m | 2.1 m | 11 |
| Track | 6,279 m | 6,172 m | 5.8 m | 1.8 m | 11 |
| Road added by hand | 683 m | drawn on it | 12 m, by eye | | 11 |
| Ski trail, away from bike trails | 4,320 m | 4,193 m | 4.3 m | 3.3 m | 65 |
| Snowshoe trail | 473 m | 473 m | 3.7 m | 1.6 m | none |
| Unidentified path in OpenStreetMap | 489 m | 489 m | 9.1 m | 2.4 m | none |

For ski trails, snowshoe trails and paths, the length only covers the stretches kept: those the lidar shows, plus gaps of up to 60 m on ski trails.

## Which line is what

OpenStreetMap has several long paths without a name. The Rapido club's ski map (February 2019) and snowshoe map (March 2019) say what they are. Both are PDF files with vector lines, so the lines were read directly and fitted to OpenStreetMap; the fitted scale is within 0.5 % of the scale bar.

- Five unnamed ways follow **ski trails** over their whole length, 3 to 5 m away in the median. They are 86 to 324 m from the nearest snowshoe trail (median per way). They get class 65.
- Two ways mapped as `track` follow **snowshoe trails** (within 15 m over 86 % and 73 % of their length). They were in class 11 before; they no longer are.
- Ski trails that are also mapped as `track` or are bike trails (such as Promenade and Rencontre) keep classes 11 and 64.

The list is in `roads/identified.json`. The maps themselves are not in this repository.

## Method

1. **Strips.** For 20 directions and three widths, a filter compares a 20 m long strip with both of its sides: a stronger ground echo, and a gap in the trees. Wide roads are found by the tree gap alone, because asphalt is darker than its gravel shoulders.
2. **Path.** As for the trails, dynamic programming moves the mapped line onto the strongest strip, up to 7 m away.
3. **Edges.** The surface ends where the echo has dropped half way to the level of the forest floor, or where the trees start.
4. **Pavement.** Public roads are then moved to the even, dark strip inside the clearing, if there is one. Without this step they drifted onto parking lots and shoulders.
5. **Points.** Ground points inside the shape get the class. Points that leave the old roads go back to the supplier's class. Where a road crosses a ski trail, the road wins.

## Paths on no map

`roads/find_new_roads.py` looks for strips that are not near a mapped line. It gave 20 lines, 1.6 km. After review by eye, 11 were plausible and 9 were not (gravel pit, gaps in ski trails). The plausible ones are shown in green on the image, with the unidentified OpenStreetMap paths. They are not classified until someone knows what they are.

## Effect on the points

| Tile | Road before | Road after | In both | Ski trail |
|---|---|---|---|---|
| 24_3815574F06_DC | 0 | 32,985 | 0 | 0 |
| 24_3815575F06_DC | 0 | 0 | 0 | 0 |
| 24_3825574F06_DC | 132,917 | 199,866 | 113,110 | 0 |
| 24_3825575F06_DC | 20,157 | 21,901 | 13,245 | 15,191 |
| 24_3835574F06_DC | 96,242 | 173,864 | 85,313 | 36,007 |
| 24_3835575F06_DC | 150 | 109 | 72 | 34,009 |

Every other field is identical, point for point. The only changes are between classes 1 or 2 and 11, and from 1 or 2 to 65.

## Limits

- Width includes gravel shoulders where they cannot be told from the road, and is uncertain beside parking lots and in the gravel pit.
- Where the lidar does not show a ski trail for more than 60 m, it is not classified.
- The maps date from 2019 and the lidar from July 2024.
- The road added by hand is in `roads/added_roads.geojson`.

## Running it

Needs `laspy[lazrs]`, `numpy`, `scipy`, `shapely`, `pyproj` and `scikit-image`.

```
python roads/classify_roads.py ORIGINAL_DIR TRAILS_OUTPUT_DIR TRAILS_REPO OUT_DIR
python roads/find_new_roads.py --help
python -m pytest roads
```
