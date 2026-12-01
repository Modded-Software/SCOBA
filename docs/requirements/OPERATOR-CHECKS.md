# Operator checks: the visual acceptance checklist

**Date:** 2026-11-29
**Purpose:** the human half of acceptance for the HD-texture and PhotoCraft
work. The programmatic tests prove the engine did the right thing (files,
hashes, orders, state). These prove the look is right in the game, which no
test can decide. Together they are the full acceptance: tests pass AND it
looks right.

These items were parked in REQ-HD-TEXTURES section 4 and REQ-PHOTOCRAFT
section 4. The operator accepted them as the acceptance checklist on
2026-11-29 and asked for them in one file, out of the specifications. They
are the agent's wording, not the operator's.

**Status:** accepted as the checklist. A verdict on each still needs the
operator to look at the game. None is marked verified here. Only a person
judges them (R-VIEW-93, R-PC-61). The tooling does not claim them.

## HD textures (from REQ-HD-TEXTURES)

| ID | Check | Verdict |
| --- | --- | --- |
| O-HD-1 | The ground in the game looks sharper than before and keeps its look. | pending operator look |
| O-HD-2 | No seams, grain, or invented patterns show on the ground. | pending operator look |
| O-HD-3 | Lighting on the ground looks as before: no flat or inverted bumps, no new shine. | pending operator look |
| O-HD-4 | The game runs as smoothly as before. | pending operator look |
| O-HD-5 | Models with baked skins look sharper and keep their look: edges of leaves, team colour, glow, and shine. | pending operator look |
| O-HD-6 | The classic units look and animate right in the game: stand, walk, attack, death, portrait; the Hive at its scale of the map. | pending operator look |
| O-HD-7 | The psi destroyer shows no see-through holes from any side or from below. What was a hole shows the texture of the surface, with no flicker, and its lighting fits the model. | pending operator look |
| O-HD-8 | Whether a variant is good enough to bake. The measurable limits are the gate (R-HD-90: a problem refuses a bake unless accepted, O-HD-9 closed). The operator's eyeball is a separate check. | limits gate; eyeball pending |

## PhotoCraft (from REQ-PHOTOCRAFT)

| ID | Check | Verdict |
| --- | --- | --- |
| O-PC-1 | PhotoCraft in the editor window looks right and is usable: its panels, tools, menus and shortcuts. | pending operator look |
| O-PC-2 | Painting is quick enough to work with at the sizes of our textures. | pending operator look |
| O-PC-3 | The **Edit Texture** button reads well on a tile and is easy to hit. | pending operator look |
| O-PC-4 | The transfer dialog and the session list read well and say what will happen. | pending operator look |
| O-PC-5 | An edited variant looks right in the texture window, on a model and in the game. | pending operator look |
| O-PC-6 | The scratch reads as a professional layered document: the plane groups, their names and their order make sense to someone who edits textures. | pending operator look |

## Progression (from REQ-PROGRESSION)

Added 2026-11-30. The agent's wording, not the operator's. The tests prove
the values and the texts sent (progress run 20261130-195336). They cannot
see what is drawn.

| ID | Check | Verdict |
| --- | --- | --- |
| O-PROG-1 | The stats panel reads well: six rows with icon, name, value and "+" button; nothing overlaps or is cut. | pending operator look |
| O-PROG-2 | The bounty floater at a killed unit shows the mineral and gas icons with the amounts, not the raw `<img>` text. | pending operator look |
| O-PROG-3 | The icon of the Random row fits. | pending operator look |
| O-PROG-4 | The hire cost stands right of the "Hire" button with both icons, and the button and cost sit well under the target bar. | pending operator look |
| O-PROG-5 | The wallet line, the hire cost and the floater look like one kind of text. | pending operator look |
| O-PROG-6 | A damage number starts at the middle of the hit unit's body, on a small unit, a tall unit and a flying unit. It flies a believable arc: a bit up and to the left or the right of the screen, then down to the ground, fading on the way. Height, side drift, speed and fade feel right, also with many numbers at once and with the camera turned. | pending operator look |
| O-PROG-7 | In a game that starts with a save (R-PROG-52): the stats panel, the skills panel, the key column and the XP bar look as they did when the last game was left. | pending operator look |
| O-PROG-8 | A kill line (R-PROG-70): the hero's own voice, at a fitting volume, not cut off, not too often. Tosh's lines fit him (O-PROG-24). | pending operator look |
| O-PROG-9 | With two people in a game: each one's skills panel shows only their own picks (R-PROG-61). | pending operator look |

## Cinematic mode (from REQ-CINEMATIC)

Added 2026-11-30. The agent's wording, not the operator's.

| ID | Check | Verdict |
| --- | --- | --- |
| O-CINE-1 | The pixel crosshair (R-CINE-12): five round dots at the screen centre, all five there; the green one in the middle, the four around it with a clear space between; the four change colour as the regular crosshair does (dark green out of range, yellow on a friendly unit only). First look, 2026-12-01: failed, only the centre and the lower pixel showed at 1080; the dots are 2 units wide since. On a screen that is not 1200 high a dot is not a whole number of pixels: the dots may differ by a pixel in width. | pending operator look (second) |
| O-CINE-2 | The near blur in cinematic mode without aiming (R-CINE-13) looks as strong as the blur while aiming. | pending operator look |
| O-CINE-3 | No target bar and no other UI on screen in cinematic mode, also after a shot at a new target (R-CINE-11). | pending operator look |

## UI panels (from REQ-UI-PANELS)

Added 2026-11-30. The agent's wording, not the operator's.

| ID | Check | Verdict |
| --- | --- | --- |
| O-UI-1 | Hovering a skill in the abilities panel shows its name, its cost and its description, with the numbers of the description filled in and no raw tags. | pending operator look |

## Viewer look checks

The viewer's own look checks stay in REQ-VIEWER section 4 (they are not
numbered O- items). They are the same kind of human check: whether a variant
looks better, whether the tiles, dialogs, icons and colours read well,
whether a model looks as it does in its game, animation and effects as a
picture.