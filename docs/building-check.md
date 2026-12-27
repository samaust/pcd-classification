# Checking the buildings of the six tiles with a pretrained model

Run on 2026-12-27 with MALiBU3D Volt-S without colour, the model chosen in the [model comparison](model-comparison.md). It checks the 36 roof pieces found by the rules in [all six tiles](six-tiles.md). Four objects were then moved to unassigned in the classified files.

**Result: 35 of the 36 roof pieces are kept. Four small objects, one of them a former roof piece, could not be identified and are now unassigned (class 1).**

## Roofs found by the rules

| Answer of the model | Roof pieces |
|---|---|
| Building in most of the runs | 31 |
| Building in 1 run out of 5 | 1 |
| Never building | 4 |

The five weak cases were looked at in cross-section:

- Four have a clear two-sided roof, 3 to 4.5 m high, so the model is probably wrong: E 381899 N 5574101, E 382091 N 5574075, E 381268 N 5574204 and E 382114 N 5574699.
- One is flat, 2.5 m high and about 5.5 x 4.5 m: object D below. It could be a shed, a container or a trailer.

## Four unidentified objects

![Four unidentified objects, seen from above and in section](building-check.jpg)

| Object | E, N (EPSG:2948) | Latitude, longitude | Shape | Runs that say building | Class before |
|---|---|---|---|---|---|
| A | 382118, 5574649 | 50.303843, -66.414606 | Flat, 2.5 m high, 4 x 5.5 m | 5 of 5 | Vegetation |
| B | 382888, 5575078 | 50.307598, -66.403710 | Flat, 2.6 m high, about 4.5 m long | 1 of 9 | Vegetation |
| C | 382903, 5575087 | 50.307677, -66.403498 | Two-sided roof, 2 to 2.7 m high, about 3 x 4.5 m | 2 of 11 | Vegetation |
| D | 382880, 5575372 | 50.310242, -66.403761 | Flat, 2.5 m high, 5.5 x 4.5 m | 0 of 7 | Building |

A, B and D look alike, so the lidar alone cannot tell a flat shed from a container or a trailer. C looks like a small shed. They could not be identified any other way. Unassigned is therefore the honest class: they are not vegetation, and they are not confirmed buildings.

The objects are listed in [`pilot/objects.json`](../pilot/objects.json), which `classify_tile.py` applies. To change one later, remove it from that file and run the tile again. In total, 366 points moved: 242 from vegetation and 124 from building. Every other field is identical.

The model also labelled these as building, and they are not:

- Boats or covered platforms at three docks: near E 382078 N 5574122, E 382203 N 5574381, and E 382187 N 5574426.
- One or more large trucks on a road, near E 381044 N 5574378.

## Method

- The tiles were cut into 1,362 squares of 60 m, leaving out those with almost nothing but ground and water. Each square was read with a 5 m margin.
- The model ran on 707 squares. They include all 588 squares with at least seven flat raised patches, where a roof is possible.
- Each roof and each doubtful object was then run again in squares centred near it. This matters: the answer for a small roof can change from 0 % to 97 % of its points when the square moves.

## Limits

- The other 655 squares were not run. They have fewer than seven flat patches, so missing a house is unlikely, but a very small shed could be.
- The model missed at least three real two-sided roofs. It is a second opinion on the rules, not a replacement.
- Nothing was checked on the ground or on imagery.
