#!/usr/bin/env python3
"""Add missing water terrain squibs to map unit actors.

The full build runs this step; SC2_NO_WATER_SPLASHES=1 make map-build
builds the map without it.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import workpaths


def default_map() -> Path:
    return workpaths.path("SC2_BUILT_MAP")


ACTOR_DATA = Path("Base.SC2Data") / "GameData" / "ActorData.xml"
PRELOAD_DB = Path("PreloadAssetDB.txt")
MACRO = '<Macros value="TerrainSquibAnimations"/>'
SQUIBS = (
    "        <TerrainSquibs>\n"
    '            <MovementDistance value="0.150000,0.150000"/>\n'
    '            <IdlePeriod value="0.100000,0.250000"/>\n'
    '            <RangeUp value="0.600000"/>\n'
    '            <RangeDown value="0.600000"/>\n'
    '            <AttachQuery Methods="AMFilterCenter"/>\n'
    '            <Visuals TerrainPhysicsMaterial="Water" ActorModel="TerrainSquibHarnessContinuous"'
    ' ModelLink="WaterRippleSmall"/>\n'
    "        </TerrainSquibs>"
)

# Ground units without a map actor override still need a water-squib block.
EXTRA_GROUND_UNITS = {
    "HybridUltraliskShackled",
    "InfestedSiegeBreaker",
    "InfestorBurrowed",
}

# Buildings, air units, drop pods, and weapons do not need walking ripples.
NON_SPLASH_ACTORS = {
    "Armory",
    "AutoTurret",
    "Banshee",
    "Barracks",
    "BarracksTechLab",
    "Battlecruiser",
    "Bunker",
    "CommandCenter",
    "DukesRevenge",
    "EngineeringBay",
    "Factory",
    "FactoryTechLab",
    "GreaterNydusWorm",
    "Hive",
    "SCOBAOvermind",
    "InfestedColonistShip",
    "KorhalPalaceTurret",
    "Kraith",
    "LaserDrillTripod",
    "Leviathan",
    "MengskBC",
    "MercCompound",
    "Mothership",
    "NydusCanal",
    "Overlord",
    "Overseer",
    "PerditionTurret",
    "PerditionTurretUnderground",
    "SensorTower",
    "SporeCannon",
    "SupplyDepot",
    "TerranDropPod",
    "VikingFighter",
    "WarpPrismPhasing",
    "ZergDropPod",
    # Footfall units (scripts/footfall/fx.py): their ripples come from the
    # script, which checks water above the ground (operator 2026-11-16:
    # engine squibs rippled on dry ground).
    "Goliath",
    "Queen",
    "SCOBAVikingHeroAssault",
}

ACTOR_RE = re.compile(
    r'(<CActorUnit\b[^>]*\bid="([^"]+)"[^>]*>)(.*?)(</CActorUnit>)',
    re.DOTALL,
)


def load_preload_actors(path: Path) -> dict[str, list[str]]:
    """The actors each unit of the preload database lists (none: no Actor= line)."""
    units: dict[str, list[str]] = {}
    text = path.read_text(encoding="utf-8")
    for block in re.split(r"(?=^id=)", text, flags=re.MULTILINE):
        if not block.startswith("id=") or "\npath=" not in block:
            continue
        unit_id = block.splitlines()[0][3:].strip()
        actors: list[str] = []
        for line in block.splitlines():
            if line.startswith("Actor="):
                actors = line[6:].split(",")
        units[unit_id] = actors
    return units


def actor_status(map_dir: Path) -> dict[str, bool]:
    units = load_preload_actors(Path(map_dir) / PRELOAD_DB)
    status: dict[str, bool] = {}
    for unit_id, actors in units.items():
        has_squib = "TerrainSquibHarnessContinuous" in actors
        status[unit_id] = status.get(unit_id, False) or has_squib
        for listed in actors:
            actor = unit_id if listed == "##id##" else listed
            status[actor] = status.get(actor, False) or has_squib
    return status


def audit_actors(map_dir: Path) -> tuple[list[str], list[str], list[str]]:
    text = (Path(map_dir) / ACTOR_DATA).read_text(encoding="utf-8")
    inherited = actor_status(map_dir)
    ok: list[str] = []
    missing: list[str] = []
    skipped: list[str] = []
    seen: set[str] = set()
    for match in ACTOR_RE.finditer(text):
        actor_id = match.group(2)
        seen.add(actor_id)
        body = match.group(3)
        if "<TerrainSquibs>" in body or inherited.get(actor_id, False):
            ok.append(actor_id)
        elif actor_id in NON_SPLASH_ACTORS:
            skipped.append(actor_id)
        else:
            missing.append(actor_id)
    for actor_id in sorted(EXTRA_GROUND_UNITS - seen):
        if inherited.get(actor_id, False):
            ok.append(actor_id)
        else:
            missing.append(actor_id)
    return sorted(ok), sorted(missing), sorted(skipped)


def apply(map_dir: Path) -> int:
    path = Path(map_dir) / ACTOR_DATA
    text = path.read_text(encoding="utf-8")
    inherited = actor_status(map_dir)
    changed = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal changed
        actor_id = match.group(2)
        body = match.group(3)
        if actor_id in NON_SPLASH_ACTORS or "<TerrainSquibs>" in body or inherited.get(actor_id, False):
            return match.group(0)
        body = body.rstrip()
        if "TerrainSquibAnimations" not in body:
            body += "\n        " + MACRO
        body += "\n" + SQUIBS
        changed += 1
        return match.group(1) + body + "\n    " + match.group(4)

    text = ACTOR_RE.sub(repl, text)
    seen = {match.group(2) for match in ACTOR_RE.finditer(text)}
    for actor_id in sorted(EXTRA_GROUND_UNITS - seen):
        if inherited.get(actor_id, False):
            continue
        block = f'\n    <CActorUnit id="{actor_id}">\n        {MACRO}\n{SQUIBS}\n    </CActorUnit>'
        text = text.replace("</Catalog>", block + "\n</Catalog>", 1)
        changed += 1
    if changed:
        path.write_text(text, encoding="utf-8")
    return changed


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", type=Path, default=default_map())
    args = parser.parse_args(argv[1:])
    changed = apply(args.map)
    print(f"patched {changed} unit actors for water splashes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
