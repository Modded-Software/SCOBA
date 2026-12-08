# SPEC-ZONES: zone control and hunter killer packs

Implements REQ-ZONES.

## 1. Facts

| ID | Fact | Source |
| --- | --- | --- |
| F1 | At map start the corner players own structures in three zones: `SensorTower` of player 7 in both Terran jungles, `SunkenColony` of player 8 at X Top. Counted, Terran would hold 2 zones and Zerg 1 from second 0. | `zones` run `20261202-214633`, bank `zt_map` |
| F2 | `UnitCreate` with `c_unitCreateConstruct` gives a structure with `c_unitStateUnderConstruction` true. | `zones` run `20261202-215339`, `constrU` |
| F3 | `HunterKillerBurrowed` (liberty) is `Cloaked` and `Buried`, ability `BurrowHunterKillerUp` morphs it into `HunterKiller` in about 0.5 s. | liberty `unitdata.xml`, `abildata.xml`; `zones` run `20261202-215339` `t20` |
| F4 | Enemy structures of player 8 include the corner player 7's (e.g. `AutoTurret`). | `zones` run `20261202-215339`, `t40TargetRaw` |
| F5 | The script's attack order on a structure can come back as a point order at the structure's position (target type 1, no target unit). Seen with the structure 12 away; at 9 and at 109 away it stayed a unit order, so sight range is not the cause. Cause unknown. The test accepts both. | `zones` runs `20261203-065818`, `20261203-132037` (point), `20261203-132323` (unit, 109 away), `t40OrderRaw` |

## 2. Design

### 2.1 Zone table (build)

- `scripts/mapgen/resources/zones.py`, called by `resources.build.apply`
  from the source `Objects` and `Regions`, before units are fitted.
- Order: Terran Jungle Left (region 12 centre), Right (region 13 centre),
  Zerg Jungle 1 and 2 (`sites.lurker_anchors`), Brakk, Infested Tank (the
  camp unit). Radius `ZONE_RADIUS` 16.
- Writes `scripts/app/data/zones.galaxy` and `zone ...` rows in
  `base_sites_report.txt` beside the map (SPEC-BUILD 7). `src/` holds the
  empty table.
- `resources.build.check` (validator): 6 zones, the names in order, the
  table equal to the report.

### 2.2 Scan (`systems/zones/zones.galaxy`)

- Zones 0-2: regions 8 (X Center), 9 (X Top), 7 (X Bottom). 3-8:
  `RegionCircle` of the table.
- Every 1.0 game s (`gt_ZoneTick`): per zone, live structures by team
  (`gf_ZoneTeamOf`: roster lane of the owner, else none). Under
  construction counts apart.
- `gf_ZoneRule(terran, zerg, building)`: building > 0 or both > 0:
  contested; else the team with structures; else none.
- On a change `gf_ZoneSet` posts to `c_messageAreaChat` for all players:
  lost for the old holder, gained for the new one.

### 2.3 Income

- `gf_ZoneRate(n) = n x (1 + 0.25 x (n - 1))`. Minerals `rate x 1`,
  gas `rate x 0.5` per tick.
- Paid to `gf_RosterOwner` of each team lane and to its seat when
  `gf_RosterPlayed`. Per-player carry `gv_zoneCarryM/G`.

### 2.4 Minimap markers (`ui/zones_minimap.galaxy`)

History (operator 2026-12-02): a text panel, world text tag icons, then
`PingDiamond` minimap pings; all removed. The pings kept pinging: every
stock ping model is animated. Now: static flag images over the minimap.

- Texture: `assets/ui/zone-flag.png` (operator's blank flag, white cloth,
  dark pole). `scripts/mapgen/zone_flag.py` scales it to 64 x 64 (box
  filter weighted by alpha), encodes DXT5, writes `Ico\ScobaZoneFlag.dds`
  into the built map; `mapbuild/validate.py` checks it.
- Parent: `UIContainer/ConsoleUIContainer/MinimapPanel`. The flags are
  its children, so they move and hide with the minimap (scene).
- Two images per zone, one per viewing team, 28 x 28 px (operator
  2026-12-03: 20 too small), top left anchor. Layout frames
  `ScobaZoneFlag<z><T|Z>` (template `ZoneFlagTemplate`), direct children of
  `MinimapPanel`, hooked up by script: images the script created inside the
  panel did not draw (operator 2026-12-02).
  Position: zone centre in the playable bounds, the long side over the
  300 px frame, the short side centred, y flipped; minus half the flag.
- Visible to the team's lane seats not in the scene, hidden for all other
  players, each zone tick (up to 1 s late after a scene starts or ends).
- Tint (`c_triggerControlPropertyColor`, 0-100 RGB) by look for the viewer:
  none 50/50/50, contested 100/60/12, own 22/88/22, enemy 94/19/19.
  Tint alpha 100 for every look (none was 35). Image alpha
  (`c_triggerControlPropertyAlpha`): none 220, others 255 (operator
  2026-12-05: the unclaimed flag at 90 and tint alpha 35 was barely seen).
- Tooltip (`c_triggerControlPropertyTooltip`): name; holder word
  (Unclaimed, Contested, Your team, Enemy); the zone's income for the
  viewer: team rate / held zones, x 1 minerals, x 0.5 gas, with the wallet
  icons; 0 when not own.

## 3. Hunter killers (`systems/zones/hunter_killers.galaxy`)

- Periodic timer `gv_hkTimer`, 30 game s, `gt_HkPack`.
- Size: `gf_HkSizeOfLevels(sum of gv_lEVEL of played Terran seats)` =
  `(sum + 1) / 3` in whole numbers (sum / 3 rounded: its fraction is 0,
  1/3 or 2/3), at most 20. Size 0: pack skipped.
- Cost (R-PROG-24): `HunterKiller` and `HunterKillerBurrowed` cost 300/150,
  3 x Hydralisk, so a hero's kill pays 30/15.
- Point: up to 64 random points in the playable map, 4 off the edge;
  accepted when `PathingType` is ground, `PointPathingPassable`, and no
  structure within 6. None found: pack skipped.
- Spawn: `HunterKillerBurrowed` of player 8 on a ring of 1.5 around the
  point. After 1.0 game s: `BurrowHunterKillerUp`.
- `gt_HkTick` every 0.25 game s: each `HunterKiller` of the packs with no
  order attacks the nearest structure of an enemy of player 8.

## 4. Tests

Profile `zones`, bank `SCOBAZONES`. Harness
`scripts/testkit/galaxy/zones/`, checks `scripts/testkit/profiles/zones/spec.py`. Host tests
`scripts/testkit/tests/zones/`.

| Group | Proves |
| --- | --- |
| rule | `gf_ZoneRule` table, `gf_ZoneRate` 0-9, map start holds nothing (F1); unit, neutral, corner 7 hold nothing; corner 8 does not contest; held, contested, back, killed; under construction contested, also beside a finished one; Zerg holds; circle zone in and out. |
| income | 0-3 held and contested: exact pay of owners and played seat 1, none to unplayed seats and corners; seat 1 engine minerals and gas; Zerg pay; timed tick 4-6 ticks in 5 s, seat 1 minerals = ticks. |
| chat | gained, no repeat, lost on contest without a gain, gained by the other team; texts; minimap panel hooked up, 9 flags, engine offset = script offset, width 20, inside the frame, no two on one spot; X Center flag per team (engine tint, alpha, image, `DialogControlIsVisible` per player) for none, own/enemy, contested, enemy/own, and 2 held; seat 1 sees the Terran flag only, seat 4 the Zerg one, 3 viewers each; tooltips: name, holder word, income 1.00/0.50 for 1 held, 1.25/0.63 for 2 held, 0 when not own. Host: no ping, text tag or own dialog in the zone code; flag texture build and check (`test_zone_flag`). |
| hk | period 30 s; size table 0-62 levels = round(n / 3), at most 20; size 7+5 = 4, Zerg and unplayed seats ignored (7 alone = 2); 50 points all valid; none at a structure; pack: burrowed, owner 8, vulnerable, no order at 0.5 s; unburrow at 2.0 s; up, attacking a nearest enemy structure at 4.0 s; no pack without a played Terran seat. |

## 5. Runs

| Run | Result |
| --- | --- |
| `zones/20261202-214345` (`rule`) | failures 4: corner structures held zones at start (F1). Fixed by R-ZONE-3. |
| `zones/20261202-215339` (all) | failures 0 (text panel version). |
| `zones/20261202-223004` (all, world icons) | failures 0, 308 checks. Operator: icons drawn in the world, wrong; replaced. |
| `zones/20261202-230427` (`chat`, minimap) | failures 5: the check wanted 0 Zerg viewers; the engine has seats 4-6 (3). Check fixed. |
| `zones/20261202-230646` (all, minimap pings) | failures 0, 393 checks. Operator: pings keep pinging; replaced. |
| `zones/20261202-232645` (`chat`, minimap flags) | failures 0. |
| `zones/20261202-233511` (all, minimap flags) | failures 0, 451 checks. Operator: nothing drawn over the map; flags moved to hooked layout frames. |
| `zones/20261203-065818` (all, layout flags, HK size / 3) | failures 2: HK attack order came back as a point order (F5). Check fixed. |
| `zones/20261203-132550` (all, 28 px flags) | failures 0, 514 checks. Operator 2026-12-03: flags visible. |
