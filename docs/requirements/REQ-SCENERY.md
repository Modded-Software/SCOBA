# REQ-SCENERY: permanent scenery

Things that are in every game and take no part in it.

## 1. Requirements

| ID | Requirement |
| --- | --- |
| R-SCN-1 | At map init at least 5 thunder storm doodads MUST be created at random positions within 16 cells of the Overmind. They MUST stay for the whole game. |
| R-SCN-2 | On the first Overmind orbit shot of the intro (S6, first pass) 3 empty Zerg drop pods MUST fall in the near view of the shot, apart from each other in place and in time. Once per game. |
| R-SCN-4 | One more empty Zerg drop pod MUST fall on the exact camera spot of intro shot S7 (the shot that looks up at the Overmind). It MUST hit the ground at the cut from S6 into S7, on the first pass. Once per game. |
| R-SCN-5 | Every tree doodad MUST play its animation at 0.25 of its normal speed, for the whole game. This holds for all `ZerusTree` doodads and their footprint clones, and for the two intro S2 trees (R-INTRO-17). The particles the trees emit (the rising vapour) MUST rise at 0.25 of their normal speed too. |
| R-SCN-6 | Flora doodads whose largest scale axis is under 2.0 MUST sit on the visible ground instead of below it. The height is the one the operator picked in the height probe (`flora/probe.py`, row C: computed ground + 3.0). Trees, hazards, flora of scale 2.0 and more, and the other doodads MUST keep their heights. |

## 2. Acceptance

| ID | Check |
| --- | --- |
| AC-SCN-1 | Lightning and thunder show around the Overmind. |
| AC-SCN-2 | In the first S6 shot three Zerg pods fall in the foreground and hit the ground. |
| AC-SCN-4 | As the view cuts to the look-up Overmind shot, a pod hits the ground at the camera. |
| AC-SCN-6 | Small plants, grass and vines stand on the ground: neither in it nor floating. |

## 3. Open points

| ID | Point |
| --- | --- |
| O-SCN-1 | The storm doodad is the stock `ThunderLightning`. `ZerusLightning` is the other candidate. |
