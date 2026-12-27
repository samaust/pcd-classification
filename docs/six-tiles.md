# All six tiles, classified with rules and maps

Run on 2026-12-27 with [`pilot/classify_tile.py`](../pilot/classify_tile.py). The method is the one tested in the [pilot](pilot-results.md), plus one new roof rule. The source files are not changed: the results are new LAZ files, which are not stored in this repository.

![Overview of the six classified tiles](six-tiles-overview.jpg)

| Class | 3815574 | 3815575 | 3825574 | 3825575 | 3835574 | 3835575 |
|---|---|---|---|---|---|---|
| 1 Unassigned | 928,983 | 114,999 | 1,227,739 | 1,015,909 | 1,234,071 | 1,566,297 |
| 2 Ground | 1,607,572 | 218,414 | 1,981,278 | 1,124,594 | 2,506,025 | 1,808,568 |
| 3 Vegetation, 0.3 to 2 m | 917,695 | 204,023 | 768,186 | 1,788,937 | 846,614 | 1,920,538 |
| 4 Vegetation, 2 to 5 m | 1,132,794 | 288,033 | 1,337,519 | 1,818,385 | 1,240,834 | 1,921,904 |
| 5 Vegetation, over 5 m | 2,688,223 | 516,807 | 3,954,435 | 2,948,216 | 3,374,400 | 3,559,245 |
| 6 Building | 719 | 0 | 5,133 | 6,124 | 0 | 344 |
| 7 Low noise (unchanged) | 129 | 6 | 25 | 83 | 43 | 94 |
| 9 Water (unchanged) | 231,141 | 2,785,690 | 85,777 | 868,739 | 877 | 34,464 |
| 11 Road or track | 0 | 0 | 157,851 | 20,157 | 119,738 | 150 |
| 18 High noise | 3 | 0 | 4 | 3 | 2 | 13 |
| 64 Bike trail | 0 | 0 | 48,202 | 2,560 | 19,370 | 0 |
| Roof pieces | 4 | 0 | 18 | 11 | 0 | 2 |

Tile names are shortened: `3815574` is `24_3815574F06_DC`.

## What changed since the pilot

**A roof must now end in a sharp drop.** On the new tiles, the pilot's rules also accepted patches of dense shrubs and a 298 m² gravel bank. The share of a candidate's edge that ends in a sharp drop separates them: 0.36 or less for every false roof, 0.50 or more for every real one. The limit is 0.45 (`MIN_EDGE_DROP`). It removes none of the pilot's 27 roofs.

**Tile edges.** Each tile is classified with 60 m of points from its neighbours, so a roof or a slope at the edge is seen whole.

**Four unknown objects.** Four small raised objects are now unassigned (class 1), because they could not be identified. One of them was a roof piece before, so 35 remain. They are listed in [`pilot/objects.json`](../pilot/objects.json) and described in the [building check](building-check.md).

## Checks

- Every field except the classification is identical to the source, point for point.
- Classes 7 and 9 are unchanged. Ground points only move to road (11) or trail (64).
- All 36 roof pieces first found were reviewed by eye on the lidar. None was checked on the ground or on imagery.

## Limits

- The steep roof near E 383034, N 5575220 is only partly labelled.
- Roads that are missing from OpenStreetMap stay in ground or unassigned. The newer [road step](road-classification.md) adds one of them and corrects the others.
- The limits of the pilot also apply here.
