# Operator checks: the visual acceptance checklist


**Purpose:** the human half of acceptance for the HD-texture and PhotoCraft
work. The programmatic tests prove the engine did the right thing (files,
hashes, orders, state). These prove the look is right in the game, which no
test can decide. Together they are the full acceptance: tests pass AND it
looks right.

The items are the agent's wording rather than the operator's.

**Status:** accepted as the checklist. A verdict on each still needs the
operator to look at the game. None is marked verified here. Only a person
judges them (R-VIEW-93, R-PC-61). The tooling does not claim them.

## HD textures (from REQ-HD-TEXTURES)

| ID | Check | Verdict |
| --- | --- | --- |
| O-HD-1 | The ground in the game looks sharper than before and keeps its look. | pending operator look |
| O-HD-2 | No seams, grain, or invented patterns show on the ground. | pending operator look |
| O-HD-3 | Lighting on the ground looks as with the original textures: bumps the right way up, the same shine. | pending operator look |
| O-HD-4 | The game runs as smoothly as with the original textures. | pending operator look |
| O-HD-5 | Models with baked skins look sharper and keep their look: edges of leaves, team colour, glow, and shine. | pending operator look |
| O-HD-6 | The classic units look and animate right in the game: stand, walk, attack, death, portrait; the Hive at its scale of the map. | pending operator look |
| O-HD-7 | The psi destroyer shows no see-through holes from any side or from below. A hole shows the texture of the surface, with no flicker, and its lighting fits the model. | pending operator look |
| O-HD-8 | Whether a variant is good enough to bake. The measurable limits are the gate (R-HD-90: a problem refuses a bake unless accepted). The operator's eyeball is a separate check. | limits gate; eyeball pending |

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

The agent's wording rather than the operator's. The tests prove
the values and the texts sent. They cannot
see what is drawn.

| ID | Check | Verdict |
| --- | --- | --- |
| O-PROG-1 | The stats panel reads well: six rows with icon, name, value and "+" button; nothing overlaps or is cut. | pending operator look |
| O-PROG-2 | The bounty floater at a killed unit shows the mineral and gas icons with the amounts and no raw `<img>` text. | pending operator look |
| O-PROG-3 | The icon of the Random row fits. | pending operator look |
| O-PROG-4 | The hire cost stands right of the "Hire" button with both icons, and the button and cost sit well under the target bar. | pending operator look |
| O-PROG-5 | The wallet line, the hire cost and the floater look like one kind of text. | pending operator look |
| O-PROG-6 | A damage number starts at the middle of the hit unit's body, on a small unit, a tall unit and a flying unit. It flies a believable arc: a bit up and to the left or the right of the screen, then down to the ground, fading on the way. Height, side drift, speed and fade feel right, also with many numbers at once and with the camera turned. | pending operator look |
| O-PROG-7 | In a game that starts with a save (R-PROG-52): the stats panel, the skills panel, the key column and the XP bar look as they did when the last game was left. | pending operator look |
| O-PROG-8 | A kill line (R-PROG-70): the hero's own voice, at a fitting volume, played to its end, and seldom. Tosh's lines fit him (O-PROG-24). | pending operator look |
| O-PROG-9 | With two people in a game: each one's skills panel shows only their own picks (R-PROG-61). | pending operator look |
| O-PROG-32 | The skills panel (R-PROG-64 to 66): the offensive tree reads Frenzy, Irradiate, Mind Blast, Psionic Storm, Implosion top to bottom; the new icons of Guardian Shield, Stunning Blast and Berserk on the panel and the command card; closed skills look gray; Berserk is named so in its tooltip, and its buff icon shows on the unit. The Reset buttons: see O-PROG-35. | pending operator look |
| O-PROG-31 | Tosh and Kerrigan, skills 10 and 18 (R-PROG-64): `MindBlast` and `Implosion` cast with their WoL animation, effects and sound; the Implosion target lifts; the icons in the skills panel and on the command card; hotkeys R and V (R-PROG-67). | pending operator look |
| O-PROG-34 | The offensive column on the command card (R-PROG-67): Frenzy in slot 1 (Q), Irradiate in slot 2 (E), Mind Blast slot 3 (R), Psionic Storm slot 4 (F), Implosion slot 5 (V); a key press casts it. Irradiate shows the same icon on the panel and the card. | pending operator look |
| O-PROG-35 | The Reset buttons (R-PROG-68): at the bottom centre of the stats and abilities panels, in a much smaller font, orange, clear of the other items; the hover shows the price; a plain click shows "Ctrl + click Reset to refund." and resets nothing; Ctrl + click does the reset. | pending operator look |
| O-PROG-36 | The skill values (R-PROG-82, 83): each area model fits its radius (Psionic Storm, Blinding Cloud, Guardian Shield, Time Warp, Vortex, Stunning Blast, Mind Blast, Psionic Shockwave, the Nuke blast); the skills feel right in a fight; sight 32 against range 35 is fine. | pending operator look |

## Lane medics (from REQ-LANE-GATES)

The agent's wording rather than the operator's.

| ID | Check | Verdict |
| --- | --- | --- |
| O-LANE-1 | Medics leave the lane to heal hurt allies, stay on the safe side away from enemies, move between waypoints around their anchor when nobody is hurt, and show the heal beam and animation. | pending operator look |

## Cinematic mode (from REQ-CINEMATIC)

The agent's wording rather than the operator's.

| ID | Check | Verdict |
| --- | --- | --- |
| O-CINE-1 | The pixel crosshair (R-CINE-12): five round dots at the screen centre, all five there; the green one in the middle, the four around it with a clear space between; the four change colour as the regular crosshair does (dark green out of range, yellow on a friendly unit only). The dots are 2 units wide. On a screen whose height differs from 1200 a dot is not a whole number of pixels: the dots may differ by a pixel in width. | pending operator look |
| O-CINE-2 | The near blur in cinematic mode without aiming (R-CINE-13) looks as strong as the blur while aiming. | pending operator look |
| O-CINE-3 | No target bar and no other UI on screen in cinematic mode, also after a shot at a new target (R-CINE-11). | pending operator look |

## Damage indicators (from REQ-DAMAGE-FX)

The agent's wording rather than the operator's. The
shake numbers, the splat places and the far blur strength are the agent's
first values.

| ID | Check | Verdict |
| --- | --- | --- |
| O-HURT-1 | A hit on the hero shakes the camera slightly (R-HURT-1, 2): a small hit is felt, a big hit is stronger, neither spoils the aim; rapid hits do not add up to a rattle. The shake leans with the direction of the hit: a hit from the side tilts the view, one from ahead or behind jolts it up and down. | pending operator look |
| O-HURT-2 | The blur at low health (R-DOF-8): none at 60 % life, growing to 15 %; at the lowest only a band around the hero is sharp; the game is still playable. Also while aiming. | pending operator look |
| O-HURT-3 | The overlays (R-HURT-5, 6): blood for Tosh, cracked glass for the Viking; three full-screen stages from 60 % to 15 % life, blood handing one to the next and the cracks adding up; the blood is as dark as the game's own ground blood and the middle of the screen stays readable; none in cinematic mode. | closed |
| O-HURT-4 | The hit arc (R-HURT-8): a red arc around the screen centre on the side the attacker is on as the camera sees it (ahead: top; behind: bottom; left and right the right way round); it fades with the shake. | pending operator look |
| O-BLOOD-1 | Ground blood (R-BLOOD-2): flat splats on the ground around a hit biological unit. The stock weapon hit blood stays. | pending operator look |
| O-PROG-37 | The HUD bar tints (R-PROG-91): life green at full and red when nearly dead, energy blue at full and black when spent; the steps read as a smooth change, and the numbers stay readable. | closed |
| O-PSI-1 | The Psi Barrier bubble (R-PROG-92) scales 0.1 in x and y and 0.2 in z around the hero and still covers it. | open |

## UI panels (from REQ-UI-PANELS)

The agent's wording rather than the operator's.

| ID | Check | Verdict |
| --- | --- | --- |
| O-UI-1 | Hovering a skill in the abilities panel shows its name, its cost and its description, with the numbers of the description filled in and no raw tags. | pending operator look |
| O-UI-2 | With the stats, abilities and upgrades panels open at once, none covers another (R-UI-7). The skill buttons are the size of the game's command buttons; the abilities panel is centred at the top below the bars, its key column to its left; the upgrades panel is on the right edge below the reinforcements line. The category button texts fit their narrower buttons. The key column and the abilities panel sit centred as one. The tree names and level keys look like labels, in a smaller font, and a click does nothing. A closed, learned, tree name or level key button still shows its hover text. | pending operator look |
| O-UI-3 | Each of the stats, abilities and upgrades panels shows an X button at its top right, clear of the panel's title and items (R-UI-8). Its hover reads "Close". The upgrades tab titles "Hero Upgrades" and "Army Upgrades" are in a smaller font and fit their tabs. | pending operator look |
| O-UI-4 | Every hover of the map (R-UI-10) looks like a stock game tooltip: white title, gold key in brackets, cost and cooldown icons on a sub line, blue body text. Check the skills panel and its key column, the tree names, the HUD buttons, the stats rows, the upgrades panel and its tabs, the hire and order buttons, the X and Reset buttons. The Upgrades HUD button shows the level-up icon. | pending operator look |
| O-UI-5 | With a panel open, Space closes it and the hero does not jump or climb; the next Space press jumps (R-UI-8). | pending operator look |
| O-UI-6 | Chat lines stand on the left edge just below the energy bar, about 2/3 of the stock size, readable, the first line at the top (R-UI-11). The red error lines stand centred near the bottom edge, clear of the minimap, and cover no panel in use (R-UI-12). | pending operator look |
| O-UI-7 | The + of each stats row sits in the middle of its button, across and down. | pending operator look |
| O-UI-8 | The minimap reads 50 % transparent to the actual scene (R-UI-14): the world shows through the terrain, no black fade, no metal backing. The terrain is 90 % of the panel, centred, fitting inside the border. A minimal SC2 panel border stands 6 px outside the map: only the metal outline draws, the middle is empty so the scene shows through, and it sits behind the map. The stock camera view projection is gone. The controlled unit shows a 29 px direction arrow at its minimap spot, pointing the way the unit faces, gone when the unit dies. | pending operator look |

## Upgrades (from REQ-UPGRADES)

The agent's wording rather than the operator's. What the tests
read is in SPEC-UPGRADES 12 and 13. These are what only a person can
judge.

| ID | Check | Verdict |
| --- | --- | --- |
| O-UPG-1 | The Upgrades button and its panel read well: two tabs, the tab in view is clear. The upgrades look like a command card of the game: a grid of icon buttons, each with its own icon and a small rank number in its corner. No text table. Nothing overlaps or is cut. | pending operator look |
| O-UPG-2 | An upgrade that cannot be bought reads as closed: its icon is gray like a command button that is unavailable. Its hover says why, in red. The hover reads like a command button's: name, ranks, cost with the mineral and gas icons, what the next rank does. | pending operator look |
| O-UPG-3 | The Army tab: each group button shows its building's icon and is easy to find in the strip; the chosen one looks pressed; the card shows that building's research icons; the hover names the upgrade and its ranks. | pending operator look |
| O-UPG-4 | The grenade aim pose fits Tosh: the frame of `Spell A` picked for it (300 ms, `scripts/heroanim/throw.py` `POSE_MS`) is the arm drawn back. It holds still while G is held, it shows over the weapon pose and gives way to it again, and the legs walk under it without a pop. The throw reads as a throw and goes back to the pose. In Actions the torso pitches front to back with the camera and never side to side. | pending operator look |
| O-UPG-5 | The grenade flies a believable arc and lands where the aim was. Stun, blast and fire each look and sound like what they do (the game's own grenade, EMP impact and ground fire), and the radius seen fits the radius that hits. | pending operator look |
| O-UPG-6 | It is clear on screen which grenade type is chosen and when it is ready again. | not built: REQ-WEAPONS R-WPN-50, 54 put the chosen type and its cooldown on the button |
| O-UPG-7 | An air jump looks like a second push instead of a snap. Each air jump plays the stand jump's takeoff again, then its air clip (R-UPG-49). The camera rides it without a step. | pending operator look |
| O-UPG-8 | The dash (Shift with W, A, S or D): Tosh flies through the air in the stand jump pose, the way of the keys, fast and without a jerk at its start or end. His legs trail behind the body, turned back from the hips, while the dash runs; the moment it ends they go straight back to standing or walking, with no dangling (R-UPG-51). The trail fits each of the eight ways. The small arc reads as a hop, lower than a jump. Dashes 0.5 s apart look right. | pending operator look |
| O-UPG-9 | Guardian Angel: the Medivac looks like a Medivac, is easy to fly, the camera fits it, its heal beam shows, the drop reads well, and its flight back to the base looks right. | pending operator look |
| O-UPG-10 | Hero upgrades bought in one game are there in the next game, on the panel and on Tosh (two games in a row are not staged by a test, as O-PROG-21). Army upgrades are gone. | pending operator look |
| O-UPG-11 | The swoosh (R-UPG-57, `ScobaSwoosh`, the stock Dehaka whoosh) is heard at each jump, air jump and dash, fits a fast body move, and is not too loud. | pending operator look |
| O-UPG-12 | The dash trail (R-UPG-58): 13 copies of Tosh along the dash (every 0.02 s), each in the pose he had then (legs, arms, weapon pose), with his team color, size, facing and height on the arc. They start at opacity 0.75 (never fully opaque), do not move or animate (upper body too), fade out evenly and are gone after 0.3 s. | pending operator look |
| O-UPG-13 | No hero glow on Tosh (REQ-TPS R-TPS-91): no warm light on him or the ground around him, standing, walking, jumping and dashing, nor on the trail copies. His muzzle flash still lights up when he shoots. | pending operator look |

## Weapon mechanics (from REQ-WEAPONS)

The agent's wording rather than the operator's. What the
tests read is in SPEC-WEAPONS 8. These are what only a person can judge.

| ID | Check | Verdict |
| --- | --- | --- |
| O-WPN-1 | The Weapon Reload icon reads as a magazine clip (built from the operator's reference image); the one grenade button's icon reads as the chosen type and its cooldown seconds read on it. | pending operator look (reload icon built; magazine clip from reload-clip.jpeg, build step "reload icon") |
| O-WPN-2 | The ammo counters read as the reference "16/30": loaded 48, `/` 32 and capacity 27 (15 % smaller), colour 9AFEBD, capacity only bold, baselines aligned above the Attack and Reload buttons, visible even when a button is disabled, the `/` whole (not "..."), both numbers whole at two digits, the remaining rounds padded to two digits ("07") and the capacity padded to three digits ("030"). | pending operator look |
| O-WPN-3 | The reload reads on the Reload button itself: the cooldown clock and the number pulse during the cast. | not built |
| O-WPN-4 | The path dots and the landing marker read as an arc from Tosh to the aim point and move with it; the throw pose reads; the wheel while G held cycles the type without zooming. | not built |
| O-WPN-5 | The recoil feel: the burst widens the crosshair, the pause restores it, the weapon model kicks per shot, and the camera stays steady (no view shake from shooting). | pending operator look (built; dispersion kept, camera pitch and yaw unchanged by a burst) |
| O-WPN-6 | The drawn crosshair: tight standing and slow walking, wide moving and spraying; the colours still read by kind. | not built |
| O-WPN-7 | The cinematic crosshair stays minimal beside the drawn one; no spread arms on it. | not built |
| O-WPN-8 | The reload animation reads as a reload: the right hand and weapon point up in the air while the rest of the upper body holds the stand idle, the legs walk under it without a pop, and every reload animates (the second and later too). The left hand grips near the right hand's handle and the left shoulder reaches naturally rather than shrugging at the collar bone. Dropping the aim mid-cast to a stand or walk keeps it playing. | operator accepted (shoulder joint 20 deg + elbow 60 deg, barrel Z 0.61, left hand near handle reach 0.002) |
| O-WPN-9 | The reload sound reads as a rifle reload: the CS 1.6 generic reload foley plays once at the cast start, never from the aim point (2D for the reloading seat), at a fitting volume (60% of the first level). | pending operator look (built; ScobaReload, generic_reload.wav 1.56 s about the 1.5 s cast, play volume 60) |
| O-WPN-10 | Tosh's rifle shots read as the CS 1.6 M4A1: the unsilenced fire variations play from Tosh (2D for the shooter, 3D on him for others), vary shot to shot, come from him rather than the target hit, at a fitting volume (30% of the first level), and play once per shot (no doubled sound). | pending operator look; on 2026-12-16 the operator heard it at the target with SoundPlayOnUnit and with SoundPlayAtPointForPlayer at the hero; and with a sound actor on him; the cause is the aim camera's target (the listener) at the aim point; now 2D for the shooter (gf_ShotSound, no launch sound on ToshAttack / SCOBAToshAirAttack, m4a1_unsil-1/2.wav random per shot) |

## Zone control and hunter killers (from REQ-ZONES)

| ID | Check | Verdict |
| --- | --- | --- |
| OC-ZONE-1 | The chat lines of control gained and lost read well. Each zone shows a static flag on the minimap (no pinging), nothing in the world, on top of its zone: unclaimed faint grey, contested orange, own green, enemy red; the colour tints the cloth. The hover tooltip shows and reads well. Size (25 px, 90 % with the minimap) is right. | pending operator look |
| OC-ZONE-2 | Hunter killers come up from the ground with their unburrow animation and run at their target. | pending operator look |

## Bullet time (from REQ-BULLET-TIME)

The agent's wording rather than the operator's. The test
proves the speed ramp and that both sounds are triggered; it cannot hear them.

| ID | Check | Verdict |
| --- | --- | --- |
| O-BT-1 | The backquote key toggles bullet time: the swoosh on the way in and the reversed swoosh on the way out read right, and the speed ramp feels gradual. | pending operator look |
| O-BT-2 | The bullet time trail (R-BT-5): Tosh walking under bullet time leaves two dash copies per step, facing his way, each born invisible, rising to solid at half its life and fading out; the whole trail fades in over the toggle's ramp on and out over the ramp off; none when he stands. | pending operator look |
| O-BT-3 | Bullet time weapon sounds (R-BT-6): Tosh's shot and reload sound slowed and lower at Slow and Slower, like a slowed tape, matching the slowed game; stock at Normal. | pending operator look |

## The CRT wrap (from REQ-RESHADE-CRT)

The agent's wording rather than the operator's. The tests
prove ReShade loads and the effect compiles (SPEC-RESHADE-CRT 5). They
cannot see the picture.

| ID | Check | Verdict |
| --- | --- | --- |
| O-CRT-1 | The SCOBA CRT entry shows the game through a CRT: phosphor mask, scanlines, bloom and halation, at a readable brightness. The ReShade overlay hides itself on load. | look accepted; overlay auto-hide pending operator look |

## Viewer look checks

The viewer's own look checks stay in REQ-VIEWER section 4 (they are not
numbered O- items). They are the same kind of human check: whether a variant
looks better, whether the tiles, dialogs, icons and colours read well,
whether a model looks as it does in its game, animation and effects as a
picture.