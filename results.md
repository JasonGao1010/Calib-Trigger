# Controlled nuScenes population

[Overview](README.md) · [Run the generator](README.md#reproduce-the-scene-manifest) · [Implementation](https://github.com/JasonGao1010/Calib-Trigger/tree/a6e77cb2bda8bb8ebc4dec93a3f36cee0b7ba23d)

The generator traversed all 850 scenes in nuScenes v1.0-trainval. It verified scene membership, predecessor links, final sample identities and sample counts. The train, development and test partitions below are internal to this experiment.

| Partition | Scenes | Keyframes | Nominal | Mild | Medium | Severe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Train | 527 | 21,173 | 131 | 132 | 132 | 132 |
| Development | 170 | 6,827 | 42 | 42 | 43 | 43 |
| Test | 153 | 6,149 | 38 | 39 | 38 | 38 |
| Total | 850 | 34,149 | 211 | 213 | 213 | 213 |

The last four columns count scenes. [The partition rule](scripts/splits.py) hashes each scene token with seed 42. The [perturbation generator](scripts/perturb.py) shuffles the order of levels within each partition before cycling over its sorted scenes. Realized split sizes therefore vary, while the number of scenes per level differs by at most one in each partition.

Two runs produced byte-identical CSV files. This is a population check. Estimating trigger utility requires the [paired detector runs](docs/experiments.md#paired-replays).
