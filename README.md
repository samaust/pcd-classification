# pcd-classification
Point cloud classification

## Research

- [Automatic classification of LAS 1.4 point clouds](docs/classification-research.md): existing GitHub projects, comparison, and a recommended approach for the six Norcycle lidar tiles.
- [Pilot results on one tile](docs/pilot-results.md): rules and map overlays compared with TreeAIBox. Scripts are in [`pilot/`](pilot).
- [All six tiles](docs/six-tiles.md): class counts, checks and limits of the rules and maps on the whole area.
- [Pretrained models compared on a sample](docs/model-comparison.md): scores of every compatible model, with and without gray levels in place of colour.
- [Roads and ski trails](docs/road-classification.md): roads placed with the lidar, ski trails in their own class. Scripts are in [`roads/`](roads).
- [Checking the buildings with a pretrained model](docs/building-check.md): second opinion on the 36 roof pieces, and four objects left unassigned.
