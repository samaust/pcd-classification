# Pretrained models compared on a sample

Run on 2026-12-27. Every pretrained model found that can read these tiles was run on the same sample and scored against the same reference classes. Models that expect colour were given gray levels made from the lidar intensity.

## Results

**Several pretrained models work well here without colour, and gray levels make every good one worse.**

- **Best model on the points and intensity alone: [MALiBU3D](https://github.com/louisgeist/malibu3d) Volt-S, with its colour input marked as missing.** Mean IoU 94.5, 18 of 19 roofs found, one false patch. Its weights are under Etalab 2.0, an open licence.
- **Highest score: Utonia with height above ground (96.6), but it has an advantage.** Its height input was computed from the supplier's ground points, which are also the reference for ground. Its weights are for non-commercial use only (CC BY-NC 4.0). The version without height scores 93.5.
- **Best for separating ground from vegetation:** the IGN RandLA-Net without colour and the PTv3 geometry model, both trained on FRACTAL. They miss 6 or 7 of the 19 roofs.
- **TreeAIBox, used in the pilot, is no longer the best choice for roofs.** It finds all 19 but adds 71 false patches.

**Recommendation:** keep the rules and maps for the vegetation heights, roads and trails, which no model gives. Use MALiBU3D Volt-S without colour as an independent check of buildings on the six tiles. This was then done: see the [building check](building-check.md).

**One building may be missing from the rules' result.** Most of the eight good models that were checked label a flat object about 4.5 m wide and 2.5 m high near E 382888, N 5575078 as a building. It is now unassigned, because it could not be identified. It may be a shed or a trailer (object B in the [building check](building-check.md)). It is not scored, but it counts as one false patch for the models that found it.

**Leafy trees and conifers are not reliable.** MALiBU3D separates them, but its versions disagree: conifers are 48 % to 78 % of the vegetation depending on the version. There is no reference here to say which is right.

### Models with a building class

| Model | Colour input | Mean IoU | Ground IoU | Vegetation IoU | Building IoU | Building precision | Building recall | Roofs found (of 19) | False building patches |
|---|---|---|---|---|---|---|---|---|---|
| [Utonia, DALES head with height](https://huggingface.co/gcsgeospatial/dales-hag-utonia) ¹ | None needed | **96.6** | 95.7 | 97.3 | 96.7 | 99.2 | 97.5 | 19 | 2 |
| MALiBU3D Volt-S | No colour | **94.5** | 92.4 | 95.7 | 95.4 | 99.4 | 96.0 | 18 | 1 |
| MALiBU3D PTv3 | No colour | **93.6** | 92.7 | 95.6 | 92.5 | 97.9 | 94.4 | 18 | 1 |
| [Utonia, DALES head](https://huggingface.co/gcsgeospatial/dales-utonia) | None needed | **93.5** | 96.7 | 97.7 | 86.2 | 97.7 | 88.0 | 16 | 2 |
| MALiBU3D KPConvX | No colour | **93.2** | 93.1 | 95.7 | 90.8 | 98.0 | 92.6 | 18 | 2 |
| [PTv3 FRACTAL, geometry](https://huggingface.co/hughbertlongshanks/ptv3_fractal_geometry_02m) | None needed | **92.9** | 98.0 | 98.2 | 82.4 | 98.5 | 83.5 | 12 | 0 |
| [IGN FRACTAL RandLA-Net](https://huggingface.co/IGNF/FRACTAL-LidarHD_7cl_randlanet) | No colour | **92.1** | 98.4 | 98.8 | 79.1 | 99.6 | 79.4 | 13 | 1 |
| MALiBU3D SpUNet | No colour | **91.8** | 89.1 | 95.7 | 90.6 | 98.8 | 91.6 | 17 | 0 |
| MALiBU3D Sonata, fine-tuned | No colour | **91.4** | 92.7 | 95.6 | 85.8 | 99.3 | 86.3 | 16 | 0 |
| [Superpoint Transformer, DALES](https://github.com/drprojects/superpoint_transformer) | None needed | **90.6** | 90.3 | 93.7 | 87.8 | 98.0 | 89.4 | 16 | 2 |
| MALiBU3D LitePT-B | No colour | **90.5** | 91.1 | 95.0 | 85.4 | 99.5 | 85.8 | 15 | 1 |
| [PTv3 FRACTAL, pretrain](https://huggingface.co/hughbertlongshanks/ptv3_fractal_pretrain_02m) | None needed (intensity) | **88.0** | 97.8 | 98.0 | 68.2 | 98.3 | 69.0 | 9 | 0 |
| [MALiBU3D](https://github.com/louisgeist/malibu3d) Sonata, fine-tuned | Gray | **85.4** | 86.0 | 90.2 | 79.9 | 88.6 | 89.1 | 17 | 5 |
| Superpoint Transformer nano, DALES | None needed | **83.9** | 87.7 | 92.5 | 71.4 | 91.6 | 76.4 | 11 | 3 |
| IGN FRACTAL RandLA-Net | Gray | **80.2** | 96.3 | 89.1 | 55.1 | 62.0 | 83.2 | 13 | 15 |
| [MALiBU3D](https://github.com/louisgeist/malibu3d) LitePT-B | Gray | **76.6** | 81.9 | 88.7 | 59.1 | 92.2 | 62.2 | 11 | 1 |
| [MALiBU3D](https://github.com/louisgeist/malibu3d) KPConvX | Gray | **74.4** | 68.7 | 72.4 | 82.1 | 84.5 | 96.6 | 18 | 5 |
| [MALiBU3D](https://github.com/louisgeist/malibu3d) Volt-S | Gray | **70.7** | 84.2 | 85.9 | 42.0 | 42.9 | 95.4 | 17 | 41 |
| [TreeAIBox urban filter 30 cm](https://github.com/NRCan/TreeAIBox) | None needed | **70.3** | 92.2 | 90.1 | 28.6 | 29.3 | 92.7 | 19 | 71 |
| [AerialLidarClassifier LitePT, DALES](https://github.com/akharroubi/AerialLidarClassifier) | None needed | **69.2** | 92.6 | 89.9 | 25.2 | 25.6 | 94.0 | 19 | 42 |
| [MALiBU3D](https://github.com/louisgeist/malibu3d) SpUNet | Gray | **68.0** | 88.1 | 88.1 | 27.9 | 28.1 | 97.5 | 19 | 58 |
| [MALiBU3D](https://github.com/louisgeist/malibu3d) PTv3 | Gray | **60.9** | 81.3 | 79.6 | 21.8 | 22.1 | 93.0 | 17 | 53 |
| PTv3 GridNet-HD | No colour | **55.2** | 79.1 | 86.6 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| [PTv3 GridNet-HD](https://huggingface.co/heig-vd-geo/PTv3_GridNet-HD_baseline) | Gray | **48.4** | 67.9 | 77.2 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| [OpenPointClass](https://github.com/uav4geo/OpenPointClass) | No colour | **45.4** | 60.0 | 71.8 | 4.3 | 4.3 | 95.3 | 19 | 90 |
| Open3D-ML KPConv, Paris-Lille-3D | None needed | **42.6** | 59.8 | 68.0 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| [Open3D-ML KPConv, Toronto3D](https://github.com/isl-org/Open3D-ML) | None needed | **39.6** | 44.5 | 74.5 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| Open3D-ML RandLA-Net, Toronto3D | Gray | **33.6** | 72.5 | 28.3 | 0.0 | 3.8 | 0.0 | 0 | 0 |
| Open3D-ML RandLA-Net, Paris-Lille-3D | None needed | **30.9** | 68.4 | 22.6 | 1.5 | 1.5 | 62.8 | 9 | 43 |
| OpenPointClass | Gray | **25.0** | 63.4 | 9.9 | 1.8 | 1.8 | 99.4 | 19 | 44 |
| Open3D-ML RandLA-Net, Toronto3D | No colour | **23.7** | 10.0 | 58.6 | 2.4 | 2.5 | 64.2 | 13 | 56 |
| Open3D-ML RandLA-Net, Semantic3D | Gray | **21.2** | 48.3 | 15.3 | 0.0 | 0.1 | 0.1 | 0 | 20 |
| AerialLidarClassifier LitePT, mobile lidar | None needed | **20.8** | 0.4 | 61.9 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| Open3D-ML RandLA-Net, Semantic3D | No colour | **18.0** | 26.5 | 25.4 | 2.2 | 2.7 | 11.0 | 1 | 72 |
| [Racine-Lidar-F, single model](https://huggingface.co/racineai/Racine-Lidar-F) | Gray | **1.8** | 5.4 | 0.0 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| Racine-Lidar-F, three models | Gray | **0.2** | 0.1 | 0.0 | 0.5 | 100.0 | 0.5 | 0 | 0 |
| Racine-Lidar-F, single model | No colour | **0.1** | 0.3 | 0.0 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| Racine-Lidar-F, three models | No colour | **0.0** | 0.0 | 0.1 | 0.0 | 0.0 | 0.0 | 0 | 0 |

¹ Uses the height above the supplier's ground, so its scores are favoured.

### Tree models, with no building class

| Model | Ground IoU | Vegetation IoU | Vegetation precision | Vegetation recall |
|---|---|---|---|---|
| [TreeAIBox tree filter 50 cm](https://github.com/NRCan/TreeAIBox) | 88.4 | 94.0 | 99.8 | 94.2 |
| TreeAIBox tree filter 80 cm | 84.1 | 90.8 | 99.7 | 91.0 |
| LitePT-S from the ForPT study | 82.3 | 87.3 | 92.6 | 93.8 |
| [ForPT, fine-tuned](https://github.com/prs-eth/ForPT) | 79.8 | 85.6 | 97.8 | 87.3 |
| TreeAIBox tree filter 15 cm | 77.2 | 85.8 | 89.1 | 95.9 |
| [SegmentAnyTreeV2 mini](https://github.com/SmartForest-no/SegmentAnyTreeV2) | 72.8 | 79.5 | 99.7 | 79.7 |

IoU is the overlap between the predicted and the reference points of a class, in percent. Mean IoU covers ground, vegetation and building. A roof counts as found when at least half of its points are labelled building. A false patch is a group of at least 50 building points, more than 2.5 m away from any reference roof.

[TerLiDAR](https://github.com/marionacaros/terlidar) has only pylon and wire classes, so it is not in the tables. It found no pylon. It labelled 54 points as wire with gray levels and 1 without colour.

## Sample

- Eight squares of 100 m in the [pilot area](pilot-results.md): six with roofs, two in forest crossed by trails. Each model also saw a 10 m margin around each square.
- Scored points: 208,436 ground, 349,289 vegetation and 7,197 building.
- **The reference is not hand-labelled.** Ground and water come from the supplier. Vegetation and buildings come from the rules of this repository, with the roofs reviewed by eye. A model that copies those rules' mistakes would look better than it is.
- 70,271 doubtful points are not scored: unassigned points close to the ground, objects under 3.2 m that could be vehicles or sheds, and points within 2.5 m of a roof.
- With only 19 roofs, one large roof moves the building scores by several points.

## Gray levels and colour

- **Gray:** the rank of the intensity, from 0 to 1, copied to red, green and blue (and near-infrared where the model has it).
- **No colour:** zeros in those inputs. MALiBU3D has its own learned value for missing colour, which was used instead.

| Model | Mean IoU with gray | Mean IoU without colour |
|---|---|---|
| MALiBU3D Volt-S | 70.7 | **94.5** |
| MALiBU3D PTv3 | 60.9 | **93.6** |
| MALiBU3D KPConvX | 74.4 | **93.2** |
| IGN FRACTAL RandLA-Net | 80.2 | **92.1** |
| MALiBU3D SpUNet | 68.0 | **91.8** |
| MALiBU3D Sonata, fine-tuned | 85.4 | **91.4** |
| MALiBU3D LitePT-B | 76.6 | **90.5** |
| PTv3 GridNet-HD | 48.4 | **55.2** |
| OpenPointClass | 25.0 | **45.4** |
| Open3D-ML RandLA-Net, Toronto3D | **33.6** | 23.7 |
| Open3D-ML RandLA-Net, Semantic3D | **21.2** | 18.0 |

Gray helps only two models that are unusable either way. The likely reason is that gray looks like a real but wrong colour: vegetation is never gray in the training data.

**Racine-Lidar-F fails for another reason: point density.** On an extract of its own FRACTAL test data, two of its networks reached 91 % and 98 % accuracy with colour, and the first still reached 95 % without it. When that extract was thinned to 8.5 points/m², they fell to 9 % and 26 % with colour. So its scores here come from the wide spacing of the points, not from missing colour. This was checked on one 30 m extract.

## How the models were run

- All runs used the published weights without any training, on a 4-core CPU. The sample has 8.5 points/m², while most of these models were trained on 37 to 50 points/m² or more.
- Some libraries need a CUDA GPU (sparse convolutions, attention, neighbour search). They were replaced by CPU versions written for this test. The six MALiBU3D models gave 99.7 % accuracy on MALiBU3D's own demo tile this way, so the replacements work.
- Classes were merged before scoring. For example, soil, road and grass count as ground, and shrubs, leafy trees and conifers count as vegetation.
- MALiBU3D and Racine-Lidar-F use the intensity on their own scale. The intensity was rescaled to a similar median, which is an approximation.

## What was not run

| Model | Reason |
|---|---|
| Superpoint Transformer EZ-SP, DALES | Needs a CUDA-only library |
| AerialLidarClassifier rail and power-line models | Need a licence key |
| LAStools, ArcGIS pretrained models | Commercial software |
| `jayakumarpujar/Ptv3` | Access must be requested |
| geoai `ptv3_dales` | Weights could not be located |
| MALiBU3D Sonata, pretrained only | No classification layer |
| DITR on GridNet-HD | Needs photos |
| Superpoint Transformer on GridNet-HD | Not tried: made for power-line corridors, and its PTv3 counterpart was tested |
| TrailScan | Works on raster images, not on points |
| Full SegmentAnyTreeV2, other ForPT heads | Only one or two versions of each were tested |
| Indoor, automotive and terrestrial-scan models | Trained on another kind of data |

## Licences

This is a reading of the licences and not legal advice.

| Weights | Licence |
|---|---|
| MALiBU3D, IGN FRACTAL RandLA-Net | Etalab 2.0 |
| PTv3 FRACTAL, ForPT, SegmentAnyTreeV2, GridNet-HD | MIT |
| Superpoint Transformer, TerLiDAR | CC BY 4.0 |
| OpenPointClass | AGPL-3.0 |
| TreeAIBox, AerialLidarClassifier, Utonia | Non-commercial |
| Racine-Lidar-F | Research and evaluation only |

No model weights and no third-party code are stored in this repository.
