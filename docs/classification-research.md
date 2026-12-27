# Automatic classification of LAS 1.4 point clouds: options for the Norcycle tiles

Research date: 2026-12-26. Purpose: choose a technique to reclassify six airborne lidar tiles into more classes.

**Status of the evidence.** The tile figures in section 2 were measured on the files. Everything about the tools comes from their repositories, model cards and papers. Statements about how well a tool should work here are judgements made before any test, marked as such.

**Update, 2026-12-27.** Approaches A and B were then tried on one tile: see [pilot results](pilot-results.md). Rules and overlays also found the buildings. TreeAIBox confirmed them but added many false buildings, wires and poles in the forest. Rules and overlays (A) were then used for [all six tiles](six-tiles.md).

**Second update, 2026-12-27.** The pretrained models were run on a sample of these tiles: see [the model comparison](model-comparison.md). Several work much better here than this document expected, even without colour. TreeAIBox is no longer the best choice to confirm roofs.

## 1. Summary

**Recommendation before the pilot: a hybrid pipeline, tested on one tile before processing all six.**

1. **Rules and map overlays with [PDAL](https://github.com/PDAL/PDAL)** for vegetation height classes, roads, trails and noise. These need no training data, and the existing ground class is reused.
2. **A pretrained network for buildings, wires and poles.** Try [NRCan/TreeAIBox](https://github.com/NRCan/TreeAIBox) first: it has a command line, reads LAS/LAZ, needs no colour or raster inputs and can run on a CPU. Its licence is non-commercial (CC BY-NC 4.0).
3. **If step 2 is not good enough**, label a small sample of these tiles and train a random forest with [OpenPointClass](https://github.com/uav4geo/OpenPointClass) or CloudCompare's 3DMASC plugin.
4. **Fine-tune a large network only if step 3 also fails.** It needs a GPU and far more labels.

Three facts drive this choice:

- **No published model found gives all the wanted classes.** Trails in particular are in none of them.
- **The tiles have no colour and only 8.5 points/m².** The best-documented open model (IGN's FRACTAL model) expects RGB, near-infrared and about 40 points/m². The DALES benchmark has about 50 points/m².
- **The area is mostly forest.** Most pretrained models target towns. Here, most of the useful gain is splitting vegetation by height, which is a rule and not a learning problem.

## 2. The data

Measured in the six files `24_38{15,25,35}{574,575}F06_DC.laz` (3 km x 2 km).

| Property | Value | Consequence |
|---|---|---|
| Format | LAS 1.4, point format 6, EPSG:2948 | 8-bit class field, so codes above 31 are allowed |
| Points | 50,948,678 | Small enough for one workstation |
| Attributes | XYZ, intensity, return number, number of returns, scan angle, GPS time, flight line | Usable as features |
| Colour, near-infrared | None | Models trained with colour need changes, or colour from an orthophoto |
| Density | 5.3 pulses/m², 8.5 points/m² on average | Thin objects (wires, poles, fences) get few points |
| Ground density | About 2 points/m² | Limits detection of narrow trails |
| Key-point flag | Set on 3,190,151 points | Must survive any rewrite of the files |

Current classes:

| Code | Class | Points | Share |
|---|---|---|---|
| 1 | Unassigned (trees, buildings and everything else) | 37.4 M | 73 % |
| 2 | Ground | 9.6 M | 19 % |
| 9 | Water | 4.0 M | 8 % |
| 7 | Low noise | 380 | < 0.01 % |

**The work is therefore to split class 1.** Its height above the nearest ground or water point, estimated from a random sample of 200,000 points per tile and weighted by tile:

| Height above ground | Share of class 1 |
|---|---|
| Below 0.3 m | 17 % |
| 0.3 to 2 m | 17 % |
| 2 to 5 m | 21 % |
| Above 5 m | 46 % |

The points below 0.3 m need care. They may be ground that the supplier left out, or low plants such as moss and shrubs. Calling them all "low vegetation" would be wrong on roads and rock.

## 3. Target classes

Standard ASPRS codes are used where they exist. Codes 64 to 255 are free for user-defined classes in point formats 6 to 10 ([LAS 1.4 specification, table 17](https://transportation.ky.gov/Highway-Design/Documents/ASPRS%20LAS%20SPEC%201.4%202013.pdf)).

| Code | Class | Suggested method | Expected difficulty (judgement) |
|---|---|---|---|
| 2 | Ground | Keep the supplier's class | None |
| 3 | Low vegetation | Height above ground, for example 0.3 to 2 m | Easy, except near the ground |
| 4 | Medium vegetation | Height, for example 2 to 5 m | Easy |
| 5 | High vegetation | Height, for example above 5 m | Easy, after buildings and wires are removed |
| 6 | Building | Pretrained model, checked against footprints | Medium; few buildings, some under trees |
| 7, 18 | Low and high noise | Keep 7; outlier filter for 18 | Easy |
| 9 | Water | Keep the supplier's class | None |
| 11 | Road surface | Ground points inside road polygons | Easy; accuracy depends on the map |
| 14, 15 | Wire conductor, transmission tower | Pretrained model, or line detection | Hard at this density |
| 17 | Bridge deck | By hand or map overlay | Few or none expected |
| 64 | Bike trail (user-defined) | Ground points inside buffered GPS tracks | Easy; accuracy depends on the tracks |
| 65 | Quarry or sand pit (user-defined) | Ground points inside a polygon | Easy |

The height limits are project choices. The LAS standard does not define them. Open LiDAR Toolbox, for comparison, uses 0.5 to 2 m for low and above 2 m for high vegetation.

## 4. Existing GitHub projects

Stars and last push were read on 2026-12-26.

### 4.1 Rule-based tools and libraries

| Project | Licence | Stars | Last push | What it offers here |
|---|---|---|---|---|
| [PDAL](https://github.com/PDAL/PDAL) | BSD | 1,463 | 2026-12 | Ground (`smrf`, `pmf`, `csf`), height (`hag_nn`, `hag_delaunay`), noise (`outlier`, `elm`), shape features (`covariancefeatures`), polygon overlay (`overlay`), neighbour voting (`neighborclassifier`), tree segments (`litree`) |
| [lidR](https://github.com/r-lidar/lidR) | GPL-3.0 | 724 | 2026-11 | R package: ground classification, tree segmentation, and `segment_shapes` for planes (roofs) and lines (wires) |
| [lasR](https://github.com/r-lidar/lasR) | GPL-3.0 | 95 | 2026-12 | Fast pipelines from the lidR team; Python interface must be built from source |
| [CSF](https://github.com/jianboqi/CSF) | Apache-2.0 | 658 | 2026-09 | Ground filter only |
| [WhiteboxTools](https://github.com/jblindsay/whitebox-tools) | MIT | 1,247 | 2026-05 | General lidar tools; the README calls it legacy and points to a successor |
| [Open LiDAR Toolbox](https://github.com/stefaneichert/OpenLidarToolbox) | GPL-3.0 | 50 | 2024-10 | QGIS plugin that outputs ground, low and high vegetation, and buildings; depends on LAStools |
| [LAStools](https://github.com/LAStools/LAStools) | Mostly commercial | 1,078 | 2026-12 | `lasclassify` finds roofs and high vegetation from 2 pulses/m²; without a licence, output above about 1.5 M points is distorted |

**Fit:** good for vegetation, roads, trails and noise. Plane and line rules confuse roofs with flat canopy, and wires with branches, so they are weaker for buildings and wires (judgement).

### 4.2 Classical machine learning, trained on your own labels

| Project | Licence | Stars | Last push | Notes |
|---|---|---|---|---|
| [OpenPointClass](https://github.com/uav4geo/OpenPointClass) | AGPL-3.0 | 206 | 2026-06 | Random forest or gradient-boosted trees on the CPU. ASPRS codes, colour not required, LAS/LAZ when built with PDAL. The supplied model is trained on few samples, and its related public dataset, [ODMSemantic3D](https://github.com/OpenDroneMap/ODMSemantic3D), is drone photogrammetry, so plan to train a new one |
| [CloudCompare](https://github.com/CloudCompare/CloudCompare) with q3DMASC | GPL | 4,962 | 2026-12 | Random forest with multi-scale features and feature importance, in a graphical tool. Paper: [3DMASC](https://arxiv.org/abs/2401.09481), tested on airborne lidar |
| [VirtuaLearn3D](https://github.com/3dgeo-heidelberg/virtualearn3d) | MIT | 18 | 2024-07 | JSON pipelines for features, random forests and neural networks; little recent activity |
| [jakteristics](https://github.com/jakarto3d/jakteristics) | Not detected by GitHub | 114 | 2024-07 | Fast shape features (planarity, linearity, verticality) to feed scikit-learn |

**Fit:** good fallback. The model learns this sensor, this density and this forest, runs without a GPU, and can use intensity and return numbers. The cost is hand labelling.

### 4.3 Deep learning with pretrained weights for airborne lidar

| Project | Licence (code / weights) | Classes | Trained on | Main obstacle here |
|---|---|---|---|---|
| [TreeAIBox](https://github.com/NRCan/TreeAIBox), Natural Resources Canada. 80 stars, pushed 2026-12 | CC BY-NC 4.0 unless noted | `urbanfilter`: ground, vegetation, vehicle, wire, fence, pole, building. `treefilter`: tree or other | Not stated in the README | Urban model uses 30 cm voxels, fine for this density. No published score found for it |
| [AerialLidarClassifier](https://github.com/akharroubi/AerialLidarClassifier). 37 stars, pushed 2026-12 | GPL-3.0 / CC BY-NC 4.0 | Ground 2, vegetation 5, building 6, wire 14, pole 15; vehicles and fences in 1 | Not stated in the parts read | QGIS plugin. The better engine needs an NVIDIA GPU; its CPU engine is TreeAIBox's urban model |
| [Myria3D](https://github.com/IGNF/myria3d) with the [FRACTAL model](https://huggingface.co/IGNF/FRACTAL-LidarHD_7cl_randlanet). 302 stars, pushed 2026-12 | BSD-3 / Etalab 2.0 | Other, ground, vegetation, building, water, bridge, permanent structure | 200 km² in southern France, about 40 points/m², RGB and near-infrared | Trained with colour. Works well here with the colour inputs set to zero ([test](model-comparison.md)) |
| [Superpoint Transformer / EZ-SP](https://github.com/drprojects/superpoint_transformer). 1,084 stars, pushed 2026-11 | MIT / CC BY 4.0 | DALES: ground, vegetation, car, truck, power line, fence, pole, building | [DALES](https://arxiv.org/abs/2004.11985), Canada, about 50 points/m² | Made for a CUDA GPU, but the DALES model was run here on a CPU, with good results ([test](model-comparison.md)) |
| [Pointcept](https://github.com/Pointcept/Pointcept) (PTv3) and [Utonia](https://github.com/Pointcept/Utonia). 3,349 and 811 stars, pushed 2026-11 and 2026-10 | MIT and Apache-2.0 / Utonia weights CC BY-NC 4.0 | None in the official weights. Third parties publish versions trained on DALES and FRACTAL | Utonia's pretraining contains no airborne lidar | The third-party versions work well here ([test](model-comparison.md)) |

TreeAIBox and Myria3D add results to a LAS/LAZ file as separate fields (`urbanfilter`, `treefilter`, `PredictedClassification`), and Myria3D also writes an entropy field. That makes it easy to compare them with the original classes before changing anything.

General training frameworks, for reference: [Open3D-ML](https://github.com/isl-org/Open3D-ML) (2,373 stars), [torch-points3d](https://github.com/torch-points3d/torch-points3d) (2,709 stars) and [KPConv-PyTorch](https://github.com/HuguesTHOMAS/KPConv-PyTorch) (898 stars, MIT). They need training from labels.

### 4.4 Forest and trail specialists

| Project | Licence | Use | Fit here |
|---|---|---|---|
| [TrailScan](https://github.com/GISLAB-HAWK/TrailScan-QGIS-Plugin). Pushed 2026-12 | GPL-2.0; models CC BY 4.0 | QGIS plugin that maps logging skid trails from LAS/LAZ | Asks for at least 5 points/m² and recommends 10 to 20, so 8.5 is usable but low. Skid trails are wider than bike trails. Useful as an experiment to find unmapped tracks |
| [SegmentAnyTreeV2](https://github.com/SmartForest-no/SegmentAnyTreeV2). Pushed 2026-12 | MIT | Tree instances, plus ground, wood and leaf, from coordinates only | Needs an NVIDIA GPU with 16 GB. The [first version's paper](https://arxiv.org/abs/2401.15739) reports weaker results at 10 points/m² than above 50 |
| [ForestFormer3D](https://github.com/bxiang233/ForestFormer3D) | CC BY-NC 4.0 | Same task | Needs PLY conversion and a strong GPU |
| [ForAINet](https://github.com/prs-eth/ForAINet) | See repository | Same task, high-density airborne lidar | Density gap |

Separating trunk from leaves is not realistic at this density (judgement). Tree counting is possible with simpler canopy-height methods in lidR or PDAL, but it produces tree numbers and not classes.

## 5. What published scores say

IoU per class, in percent. Higher is better. The benchmark rows come from [one 2026 study](https://arxiv.org/abs/2603.22420) that trained all models the same way.

| Dataset | Model | Mean | Ground | Vegetation | Building | Hardest classes |
|---|---|---|---|---|---|---|
| DALES | KPConv | 83.0 | 97.8 | 95.2 | 97.1 | Truck 48.7, fence 66.3 |
| DALES | RandLA-Net | 79.7 | 97.5 | 94.4 | 97.0 | Truck 44.4, fence 57.9 |
| DALES | PTv3 | 79.7 | 95.9 | 92.2 | 96.3 | Truck 41.7, fence 60.7 |
| FRACTAL | PTv3 | 84.1 | 92.4 | 94.1 | 94.1 | Other 58.9, bridge 76.8 |
| FRACTAL | KPConv | 79.8 | 91.6 | 93.6 | 93.0 | Other 55.2, permanent structure 63.2 |

- **Common classes are nearly solved when training and test data match.** The choice of network matters less than the match with the data.
- **Transfer is the real risk.** IGN's own model falls from 77.5 to 60.8 mean IoU on a second, secret test set, and from 63.5 to 16.6 for permanent structures ([model card](https://huggingface.co/IGNF/FRACTAL-LidarHD_7cl_randlanet)).
- **Low vegetation is hard for networks.** On the study's third dataset it scores 10 to 34. A height rule is a better choice for it.
- **Fine-tuning can save labels, but not all of them.** Utonia with a small adapter reached 80.7 on FRACTAL from 3.6 % of the training area. That is still 7.25 km², more than this whole project ([paper](https://arxiv.org/abs/2612.10974), December 2026, single run).

These scores should not be expected on the Norcycle tiles.

## 6. Comparison for this project

Ratings are judgements based on the sections above.

| Approach | New classes | Labels needed | Hardware | Effort | Main risk |
|---|---|---|---|---|---|
| A. Rules and overlays (PDAL) | 3, 4, 5, 11, 18, 64, 65 | None | CPU | Low | Map errors; no reliable buildings or wires |
| B. Pretrained, no training (TreeAIBox) | 6, 14, 15 | A small set, for checking only | CPU, faster on a GPU | Low | Poor transfer to this forest and density |
| C. Random forest (OpenPointClass, 3DMASC) | 3 to 6, 14 | Some hand-labelled areas | CPU | Medium | Rare classes lack examples |
| D. Fine-tuned network (Myria3D, Superpoint Transformer, Pointcept) | 5, 6, 14, 15 | Many | GPU | High | Large effort for few buildings and wires |
| **A + B, with C as fallback** | **3 to 6, 11, 14, 15, 18, 64, 65** | **A small set** | **CPU** | **Low to medium** | **Conflicts between steps need a fixed order** |

## 7. Proposed test

Use tile `24_3825574F06_DC` or another tile that contains trails, road and buildings.

1. Compute height above ground with PDAL.
2. Run `treeaibox urbanfilter <tile>.laz --cpu` and keep the result as an extra field.
3. Assign classes in this order, changing only class 1 unless stated:
   1. keep 2, 7 and 9;
   2. noise (18);
   3. building (6), if the model and a footprint agree, or after a visual check;
   4. wire and tower (14, 15);
   5. vegetation 3, 4 and 5 by height;
   6. road, quarry and trail (11, 65, 64), changing ground points inside the polygons.
4. Leave uncertain points in class 1. In particular, do not force the points below 0.3 m into vegetation.
5. Hand-label a few small check areas covering forest, road, buildings and any power line. Report precision and recall per class.
6. Move to approach C only for the classes that fail. Set the pass mark before looking at the results.

Overlay sources:

- **Trails and roads:** the `sources/` folder of [mtb-map-sentiers-du-club-norcycle](https://github.com/samaust/mtb-map-sentiers-du-club-norcycle).
- **Buildings:** OpenStreetMap or [Microsoft's Canadian footprints](https://github.com/microsoft/CanadianBuildingFootprints) (ODbL, 2.5 M buildings in Quebec, image dates uncertain). Coverage of this area was not checked.

### LAS 1.4 details to respect

- **Changing ground to 11, 64 or 65 removes those points from class 2.** Any terrain model built later must use classes 2, 11, 64 and 65 together. The alternative is to store road and trail in an extra field and leave class 2 alone.
- **PDAL writes point format 7 by default.** Set `forward: "all"` or `dataformat_id: 6` to keep the original format.
- **After writing, compare with the source:** point count, coordinates, coordinate system, key-point flags, and counts per class.
- **Keep the original files unchanged** and write new ones.

## 8. Licences

- **Lidar data:** CC BY 4.0, © Gouvernement du Québec. Keep the credit on reclassified tiles.
- **CC BY-NC tools and weights (TreeAIBox, AerialLidarClassifier weights, Utonia weights, ForestFormer3D):** non-commercial use only. Do not copy their code into this Apache-2.0 repository. Check that the club's use qualifies before publishing results.
- **GPL and AGPL tools:** can be run as separate programs. Copying their code here would affect this repository's licence.
- **ODbL data (OpenStreetMap, Microsoft footprints):** requires credit, and share-alike can apply to a database derived from it.

This is a reading of the licences and not legal advice.

## 9. Not verified

- Accuracy of any tool on these tiles, beyond the visual checks in the [pilot results](pilot-results.md).
- Training data of the TreeAIBox urban model. Its class list closely matches DALES, which suggests that source, but this was not confirmed.
- Whether a power line crosses the area. The pilot area has at least one service wire.
- Licence of jakteristics.

## 10. Further reading

- [FRACTAL dataset paper](https://arxiv.org/abs/2405.04634) and [data](https://huggingface.co/datasets/IGNF/FRACTAL): 250 km² labelled, Etalab 2.0.
- [ECLAIR](https://github.com/SharperShape/eclair-dataset): 10 km², 11 classes, MIT repository.
- [OpenGF](https://github.com/Nathan-UW/OpenGF): ground filtering, 47 km² from four countries.
- [Université de Sherbrooke thesis](https://savoirs.usherbrooke.ca/handle/11143/18699) (in French) on airborne lidar classification with continuous convolutions.
