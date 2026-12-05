# REQ-ZONES: zone control and hunter killer packs

Operator requirements, 2026-12-02.

## A. Zone control

| ID | Requirement |
| --- | --- |
| R-ZONE-1 | Nine zones MUST carry a control mechanic: the 3 Xs (X Center, X Top, X Bottom), the 4 jungle sites (Terran Jungle Left and Right, Zerg Jungle 1 and 2) and the 2 neutral camps (Brakk, Infested Tank). |
| R-ZONE-2 | An X zone MUST be its map region. A jungle or camp zone MUST be a circle of radius 16 around its anchor, made by the build: a Terran jungle region centre, a Lurker group centre, the camp unit. No coordinate is written by hand. |
| R-ZONE-3 | The controlling party MUST be a team (Terran or Zerg). Only structures of lane seats (1-6) and base owners (9-14) count. The corner players 7 and 8 neither hold nor contest (operator 2026-12-02). |
| R-ZONE-4 | A team MUST hold a zone while at least one of its finished structures stands in it and no enemy structure stands in it. |
| R-ZONE-5 | A zone MUST be contested (held by nobody) while both teams have a structure in it, placed or under construction, or while any structure in it is under construction (operator 2026-12-02). |
| R-ZONE-6 | A team that holds n zones MUST earn, once per game second, n x (1 mineral + 0.5 gas) x (1 + 0.25 x (n - 1)) (operator 2026-12-02). |
| R-ZONE-7 | The income MUST go to every base owner of the team and to every played seat of the team, each the full amount. Unplayed seats and the corner players get none. |
| R-ZONE-8 | Fractions MUST carry over per player to the next second. |
| R-ZONE-9 | A change of holder MUST be announced in chat to every player: "<Team> gained control of <Zone>." and "<Team> lost control of <Zone>.". No message while the state stays the same. |
| R-ZONE-10 | Each zone MUST show a static flag on the minimap, nothing in the world (operator 2026-12-02: the world icons were wrong; pings keep pinging). The flag is the operator's blank flag image, tinted. Colours per the viewer's team: unclaimed faint desaturated, contested orange, own green, enemy red. Lane seats only; hidden in the scene. |
| R-ZONE-11 | No panel and no numbers on screen. The marker's hover tooltip MUST show the zone name, its holder and the income this zone gives the viewer's team per second (operator 2026-12-02). |

## B. Hunter killer packs

| ID | Requirement |
| --- | --- |
| R-HK-1 | A pack MUST spawn every 30 game seconds. |
| R-HK-2 | The pack size MUST be one hunter killer per 3 levels of the played Terran heroes: the level sum / 3, rounded, at most 20 (operator 2026-12-03: the sum itself was too strong). No played Terran seat, or a size of 0: no pack. |
| R-HK-3 | The pack MUST spawn at a random point of the playable map: ground pathing, passable, no structure within 6. |
| R-HK-4 | The units MUST be owned by player 8, the Zerg corner (operator 2026-12-02). |
| R-HK-5 | They MUST spawn burrowed. Burrowed they stay detectable and vulnerable (operator 2026-12-02). |
| R-HK-6 | After 1 s they MUST unburrow and get an attack order on the enemy structure nearest to each, again whenever idle. |

## Verification

- In game: profile `zones` (groups `rule`, `income`, `chat`, `hk`).
- Host: `testkit.tests.zones.test_zones` (zone table, includes, scene dialog).
- Operator checks: OC-ZONE-1 (chat lines, minimap markers and tooltip look), OC-ZONE-2
  (hunter killer burrow and unburrow look). See `OPERATOR-CHECKS.md`.
