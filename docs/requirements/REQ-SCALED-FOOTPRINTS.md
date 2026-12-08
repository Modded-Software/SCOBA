# REQ-SCALED-FOOTPRINTS: Pathing Blockers of Scaled Props

**Date:** 2026-11-15
**Status:** Requirements stated by the operator on 2026-11-15, revised the
same day (v2: trunk outline instead of round radius). Built. The
specification lists the state of each requirement and the run that backs it.

## 1. Scope

The map build scales placed props: Zerus trees go to 2x-8x
(`scripts/mapgen/props_expand.py`). A placed Scale only scales the mesh. The pathing
footprint stays at its stock size, so units walk into large trees.

In scope: Zerus trees (`ZerusTree`) and the caged ultralisk
(`HybridUltraliskShackled`, operator 2026-11-19).

Spores left the scope on 2026-12-01 (operator). The placed Spore Crawlers
became stock-scale Spore Cannons with their stock footprint, and nothing is
drawn 3x any more (`SPORE_UNITS` is empty in `scripts/mapgen/spore_scale.py`
and `scripts/mapgen/footprints/config.py`). The defenses themselves:
[REQ-DEFENSES](REQ-DEFENSES.md).

Out of scope: the psi destroyer. Its stock blocker is already large enough
(operator, 2026-11-15).

The v1 round blockers were rejected: asymmetric trees got offset blockers and
the largest trees blocked too much.

Implementation: [SPEC-SCALED-FOOTPRINTS](../specifications/SPEC-SCALED-FOOTPRINTS.md).

## 2. Requirements

| ID | Requirement |
|---|---|
| R-FP-01 | Every placed Zerus tree MUST block ground pathing inside the outline of its scaled trunk at feet height (world z 0.05-0.35), at its placed position and rotation. Small clipping is allowed. |
| R-FP-02 | Withdrawn 2026-12-01 (operator): no spore is drawn scaled; the Spore Cannon keeps its stock footprint. Was: every placed spore cannon and spore crawler MUST block a round area of its solid core. |
| R-FP-03 | A blocker MUST follow the outline, including off-centre (leaning) trunks. |
| R-FP-04 | A blocker MUST NOT block ground pathing about one unit past its outline, where nothing else blocks it. |
| R-FP-05 | A hero walking across a blocked prop MUST NOT enter the outline (beyond its own radius) and MUST still reach the far side. |
| R-FP-06 | Blocker shapes MUST come from the measured model, placed scale, and rotation instead of a hand table. |
| R-FP-08 | The caged ultralisk MUST block a 12x12 cell square centred on it (operator 2026-11-20; 8x8 before). |
| R-FP-09 | The caged ultralisk MUST flatten the terrain under its footprint, like a building. So MUST every vespene geyser, under its 6x6 footprint (operator 2026-11-20). |
| R-FP-10 | The Command Center, the Orbital Command and the Planetary Fortress MUST be drawn at the same scale and MUST each block ground pathing (operator 2026-11-20: "all should be drawn at te same scale and all should have proper path blocking calculations", after two Orbital Commands blocked nothing) where their model, at the actor scale of the map, meets the ground at feet height (the legs), as the outline of that slice on the 0.5 grid, like trees (R-FP-01), centred on the hall; nothing else under them (operator 2026-11-19: "large areas that are empty but blocked and feet still don't match quite") (operator 2026-11-19: "slice the scaled model low to the ground to get the actual footprint, then color that blocked"). |
| R-FP-11 | Debug paint (operator 2026-11-19: "add debug painting ... where you are putting the blockers", key Alt+0 in the real map). Alt+0 for player 1 MUST toggle, around every ground town hall (Command Center, Orbital Command, Planetary Fortress), a ground mark on every 0.5 sub-cell the engine blocks for ground pathing within 9 cells, and a mark at each of the four model foot points at the drawn scale and at the hall origin. Off MUST remove every mark. |
| R-FP-07 | The build MUST fail when a placed tree has no generated blocker, or a tree blocker that covers too little of its trunk or blocks far more than it. (Spores: none since 2026-12-01, R-FP-02.) |
