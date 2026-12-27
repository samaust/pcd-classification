# Pilot results: tile 24_3825574F06_DC

Run on 2026-12-26 and 27. Area: the whole tile plus the first 300 m of tile 24_3825575F06_DC, because one of the three buildings chosen as references is just north of the tile edge. 1.0 x 1.3 km, 11,506,707 points.

**Result: rules and map overlays work well enough here to process all six tiles. TreeAIBox is useful to confirm a roof the rules found, but not on its own, and not for wires or poles.** Quality was judged by eye. No hand-labelled reference exists yet, so there are no precision or recall figures.

![Overview of the classified pilot area](pilot-overview.jpg)

## Class counts after the rules

| Code | Class | Points |
|---|---|---|
| 1 | Unassigned | 1,313,827 |
| 2 | Ground | 2,348,325 |
| 3 | Vegetation, 0.3 to 2 m | 920,035 |
| 4 | Vegetation, 2 to 5 m | 1,576,689 |
| 5 | Vegetation, over 5 m | 4,507,526 |
| 6 | Building | 9,577 |
| 7 | Low noise (unchanged) | 27 |
| 9 | Water (unchanged) | 602,593 |
| 11 | Road or track | 177,341 |
| 18 | High noise | 4 |
| 64 | Bike trail (user-defined code) | 50,763 |

**Roads and trails leave class 2.** 145,163 ground points became road and 41,976 became trail. A terrain model must use classes 2, 11 and 64 together.

File check: the output is LAS 1.4, point format 6. Every field except the classification is identical to the source, including the 812,386 key-point flags.

## Method

The scripts are in [`pilot/`](../pilot). They need PDAL, and Python with laspy, numpy, scipy, shapely and pyproj.

```
python make_area.py 24_3825574F06_DC.laz 24_3825575F06_DC.laz 5575300 pilot.laz
pdal pipeline features.json
python classify_rules.py pilot.laz features.las TRAILS_REPO out.laz roofs.json
```

- **Vegetation:** height above the existing ground class.
- **Buildings:** smooth, planar, single-return surfaces of at least 9 m² with a median height of at least 2.5 m. No map is used, so a map can serve as a check.
- **Roads:** OpenStreetMap lines widened by 4, 2.5 or 2 m on each side, depending on the road type.
- **Trails:** summer trail lines from [mtb-map-sentiers-du-club-norcycle](https://github.com/samaust/mtb-map-sentiers-du-club-norcycle), 1 m on each side. Winter-only trails are left out, because they leave only a weak signal in the ground.

## What the checks showed

**Buildings, rules.** The rules found 27 roof pieces. They include all four buildings that OpenStreetMap has in the area, three of which are the reference buildings. The reference building at 50.3068862, -66.4112806 comes out as three pieces. The other pieces are about 20 small structures by the two lakes that OpenStreetMap does not have. They look real in the lidar, but 23 and 24 are less certain. None was checked on the ground or on imagery.

**Buildings, TreeAIBox.** The `urbanfilter` model was run on 120 blocks of 33.6 m, out of 1,411: all 36 blocks chosen for roofs, 40 random forest blocks, and 44 of 119 road blocks (the run was interrupted, and the rest was not needed).

- It agrees with 26 of the 27 roof pieces, on 50 to 100 % of their points. Number 9 was not covered by the blocks.
- It also reports about 290 extra building objects of 6 m² or more. Of the 20 largest, 19 are forest edges or tree crowns. One, near E 382882, N 5575078, is flat, 2 to 3 m high and about 5 m long. It could be a trailer or shed that the rules missed.

**Wires and poles, TreeAIBox.** It reports 305 wire objects and 244 pole objects, scattered in tree crowns and on the ground. It misses a service wire visible next to the building at 50.3058363, -66.4119264. Classes 14 and 15 are therefore not assigned.

**Roads and trails.** Ground intensity is higher along the summer trails, and the peak is centred on the mapped lines. The lines therefore fit the lidar to within a few metres.

## Limits

- Thresholds were tuned by eye on this area and may need changes on the other tiles.
- The vegetation classes also contain docks, vehicles and other objects higher than 0.3 m.
- Unassigned points are mostly within 0.3 m of the ground, or above water. They were not forced into a class.
- Roads and tracks missing from OpenStreetMap stay in ground or unassigned. Several are visible in the south-west.
- Trail width is an assumption (2 m), not a measurement.

## Roof pieces found

Coordinates are EPSG:2948. Numbers are not continuous because rejected candidates were removed.

| No. | E | N | Area (m²) | Median height (m) |
|---|---|---|---|---|
| 1 | 382116 | 5574073 | 101 | 3.5 |
| 2 | 382091 | 5574074 | 9 | 3.5 |
| 3 | 382172 | 5574091 | 35 | 3.5 |
| 4 | 382186 | 5574100 | 21 | 3.2 |
| 7 | 382280 | 5574411 | 51 | 3.3 |
| 9 | 382266 | 5574426 | 27 | 3.5 |
| 11 | 382298 | 5574427 | 22 | 2.6 |
| 13 | 382226 | 5574495 | 25 | 3.5 |
| 14 | 382220 | 5574503 | 78 | 3.1 |
| 15 | 382151 | 5574596 | 28 | 3.2 |
| 16 | 382134 | 5574616 | 28 | 3.3 |
| 18 | 382132 | 5574640 | 22 | 3.1 |
| 23 | 382114 | 5574699 | 18 | 3.3 |
| 24 | 382113 | 5574713 | 9 | 3.2 |
| 25 | 382306 | 5574874 | 104 | 4.1 |
| 26 | 382326 | 5574983 | 43 | 3.6 |
| 27 | 382338 | 5574987 | 17 | 3.7 |
| 28 | 382351 | 5574993 | 72 | 3.7 |
| 29 | 382907 | 5575060 | 12 | 3.0 |
| 30 | 382916 | 5575068 | 26 | 3.1 |
| 31 | 382911 | 5575083 | 40 | 4.2 |
| 32 | 382871 | 5575115 | 142 | 5.8 |
| 33 | 382852 | 5575139 | 64 | 4.3 |
| 34 | 382443 | 5575153 | 115 | 4.7 |
| 35 | 382484 | 5575165 | 17 | 3.5 |
| 36 | 382825 | 5575179 | 64 | 4.0 |
| 37 | 382458 | 5575197 | 341 | 3.8 |

## Credits and licences

- Lidar: © Gouvernement du Québec, CC BY 4.0. Points reclassified for this pilot.
- Roads, and part of the summer trail lines: © OpenStreetMap contributors, ODbL. The other trail lines come from the mtb-map-sentiers-du-club-norcycle project.
- TreeAIBox: Natural Resources Canada, CC BY-NC 4.0. Used only for the comparison. Neither its code nor its output is in this repository or in the classified file.
