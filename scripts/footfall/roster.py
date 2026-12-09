"""Which units get footfall effects, by data (operator 2026-12-08).

"Ground units > 2 supply or scale > 2x stock." Two clauses:

- Supply: the stock ladder value (the unit scale tool multiplies the map's
  Food; the rule reads the supply a player knows). The size follows the
  supply: 3 to 5 medium, 6 and up large.
- Scale: the unit's actor scale in the map over the stock one. A unit that
  is in by its scale alone gets the small footsteps (Queen x2.5).
- Patches (scripts/data/unit_patches.toml) set a unit's size in place of
  the rule's (Viking Assault: medium, operator 2026-12-09).

- Patched walkers: a scale patch with a factor adds a unit no profile takes
  (the map's hand-scaled walkers: Goliath, Predator, Mitosaurus, ...); it
  joins the roster with its morph forms, by the same two clauses.

scripts/data/footfall_roster.json holds what the data says: every ground
unit of the map's races that one clause takes, with its supply and scale.
The scale is read from the unit scale plan (scripts/data/unit_scale_plan.json),
so `make unit-scale` comes first. `make footfall-roster` rewrites the
roster; ARGS=--check fails on a stale file. The table in footfall/fx.py
(FOOTFALL_UNITS) must answer every unit in it: a row, or an entry in
EXCLUDED with the reason (problems()).

usage: make footfall-roster [ARGS=--check]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import workpaths
from footfall import stomp
from footfall.fx import FOOTFALL_UNITS, LARGE, MEDIUM, SMALL, FootfallUnit, FootSize, patched
from mapgen import unitpatch
from mapgen.unitscale import config
from mapgen.unitscale.entries import Plan
from mapgen.unitscale.links import Data
from mapgen.unitscale.select import Select, candidates, is_air, ladder_units, supply_cost
from mapgen.unitscale.values import vec
from project_root import project_root
from records import Frozen
from skillsheet.stack import Stack, load

ROSTER = project_root() / "scripts" / "data" / "footfall_roster.json"
SUPPLY_OVER = 2.0  # "> 2 supply"
SCALE_OVER = 2.0  # "scale > 2x stock"
LARGE_FROM = config.LARGE_FROM  # one threshold: the large size also walks twice stock (config.speed_factor)
SCALE_PLACES = 4  # a scale is compared after rounding: 1.7 / 0.85 is 2, not above it
# The ladder data of the map's two races, every attribute (the unit scale
# profile takes only mechanical Terran units; a footfall asks for legs).
SELECT = Select(ladder="mods/voidmulti.sc2mod", races=(("Terr", ""), ("Zerg", "")), air=1.0)

# Units outside the rule that had footfalls before it, and keep them. None
# since 2026-12-09: the Goliath is in the rule by its scale patch (3 supply).
KEPT: dict[str, FootSize] = {}

NO_FEET = "tracks or wheels, no feet: a track effect is its own requirement, not written yet"
NO_WALK = "does not walk in this form"
NOT_MADE = "trained only by HERCCompoundTrain (a campaign building); no map script names the unit or the building"
EXCLUDED: dict[str, str] = {
    "HybridUltraliskShackled": "a chained set piece: no move ability, no speed, a doodad model",
    # In by its 3 supply alone; drawn 0.8 (operator 2026-12-09: "neither large nor take much supply").
    "Predator": "small and light: drawn 0.8x, no stomp (operator 2026-12-09)",
    "InfestedSiegeBreaker": NO_FEET,
    "InfestedSiegeBreakerSieged": NO_WALK,
    "HERC": NOT_MADE,
    "Cyclone": NO_FEET,
    "SiegeTank": NO_FEET,
    "SiegeTankSieged": NO_WALK,
    "LurkerMPBurrowed": NO_WALK,
    "LurkerMPEgg": NO_WALK,
    "QueenBurrowed": NO_WALK,
    "RavagerBurrowed": NO_WALK,
    "RavagerCocoon": NO_WALK,
    "SwarmHostBurrowedMP": NO_WALK,
    "UltraliskBurrowed": NO_WALK,
}


class Walker(Frozen):
    """What the rule reads of one ground unit."""

    supply: float  # stock ladder supply
    scale: float  # actor scale in the map over the stock actor scale

    @property
    def in_rule(self) -> bool:
        return self.supply > SUPPLY_OVER or self.scale > SCALE_OVER


def size_for(supply: float) -> FootSize | None:
    """The footstep size of a unit that costs `supply`; None at or below the supply clause."""
    if supply <= SUPPLY_OVER:
        return None
    return LARGE if supply >= LARGE_FROM else MEDIUM


def size_of(walker: Walker) -> FootSize | None:
    """The supply clause gives the size; a unit in by its scale alone is small. None: outside the rule."""
    by_supply = size_for(walker.supply)
    if by_supply is not None:
        return by_supply
    return SMALL if walker.scale > SCALE_OVER else None


def plan_scales(plan: Plan) -> dict[str, float]:
    """Actor -> the scale the unit scale plan writes for it."""
    return {
        entry.id: vec(field.attr("value"))[0]
        for entry in plan.entries
        if entry.catalog == "actor"
        for field in entry.fields
        if field.tag == "Scale"
    }


def scale_of(actor: str | None, stock: Stack, source: Stack, planned: dict[str, float]) -> float:
    """A unit actor's scale in the map over the stock one.

    The map's scale is the plan's; for an actor the plan leaves alone, the
    map source's (`source`: the stock stack with the map's catalog on top).
    A unit without an actor has no scale to read: 1.
    """
    if actor is None:
        return 1.0
    was = vec(stock.first(actor, "Scale"))[0]
    now = planned.get(actor, vec(source.first(actor, "Scale"))[0])
    return round(now / was, SCALE_PLACES)


def patched_units(data: Data, patches: dict[str, unitpatch.Patch]) -> list[str]:
    """The units a scale patch adds (a factor), with their morph forms, as the unit scale plan takes them."""
    todo = sorted(u for u, p in patches.items() if "factor" in p.scale)
    out: set[str] = set()
    while todo:
        unit = todo.pop()
        if unit in out:
            continue
        out.add(unit)
        todo.extend(data.morph_targets(unit))
    return sorted(out)


def measure() -> dict[str, Walker]:
    """Unit -> supply and scale, for every ground unit of the map's races the
    rule takes, and every walker a scale patch adds (operator 2026-12-09)."""
    stock = workpaths.path("SC2RES") / "extract"
    data = Data.read(stock, project_root() / "src" / "SCOBA.SC2Map")
    planned = plan_scales(Plan.model_validate_json(config.PLAN.read_text(encoding="utf-8")))
    actors = load(stock, None, "actor")
    found = candidates(data.unit, SELECT, ladder_units(stock, SELECT))
    taken = {unit for unit, _, _ in found}
    found += [
        (unit, supply_cost(data.unit, unit), is_air(data.unit, unit))
        for unit in patched_units(data, unitpatch.read())
        if unit not in taken
    ]
    out: dict[str, Walker] = {}
    for unit, supply, air in sorted(found):
        walker = Walker(supply=supply, scale=scale_of(data.unit_actor(unit), actors, data.actor, planned))
        if not air and walker.in_rule:
            out[unit] = walker
    return out


def text(units: dict[str, Walker]) -> str:
    body = {unit: walker.model_dump() for unit, walker in units.items()}
    return json.dumps({"units": body}, indent=1, sort_keys=True) + "\n"


def read(path: Path | None = None) -> dict[str, Walker]:
    """The committed roster: unit -> supply and scale."""
    body = json.loads((ROSTER if path is None else path).read_text(encoding="utf-8"))
    return {str(unit): Walker.model_validate(walker) for unit, walker in body["units"].items()}


def wanted(units: dict[str, Walker]) -> dict[str, FootSize]:
    """Unit -> size, for every unit that must have a footfall row: the rule's size, or its patch's."""
    out = dict(KEPT)
    for unit, walker in units.items():
        size = size_of(walker)
        if unit not in EXCLUDED and size is not None:
            out[unit] = patched(unit, size)
    return out


def played(rows: tuple[FootfallUnit, ...]) -> dict[str, FootSize]:
    """Unit type -> size, for every unit type the rows give effects (a row's actors are unit types too)."""
    return {unit: spec.size for spec in rows for unit in spec.unit_types}


def problems(units: dict[str, Walker], rows: tuple[FootfallUnit, ...] = FOOTFALL_UNITS) -> list[str]:
    """Why the table does not answer the roster; empty when it does."""
    out = []
    want, have = wanted(units), played(rows)
    for unit, size in sorted(want.items()):
        if unit not in have:
            out.append(f"{unit}: no footfall row and no exclusion (wants {size.name})")
        elif have[unit] is not size:
            out.append(f"{unit}: row size {have[unit].name}, the rule says {size.name}")
    out += [f"{unit}: a footfall row, but the rule gives it none" for unit in sorted(have) if unit not in want]
    out += [f"{unit}: excluded and has a row" for unit in sorted(EXCLUDED) if unit in have]
    # Negative: a footfall patch for a unit the rule does not take reaches nothing.
    sized = [u for u, p in unitpatch.read().items() if p.footfall.size is not None and u not in want]
    out += [f"{unit}: a footfall patch, but the rule gives it no row" for unit in sorted(sized)]
    stale = [unit for unit in sorted(EXCLUDED) if unit not in units]
    out += [f"{unit}: excluded, but not in the roster" for unit in stale]
    return out


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Rewrite the footfall roster from the stock data and the scale plan.")
    parser.add_argument("--check", action="store_true", help="fail when the committed roster is stale")
    args = parser.parse_args(argv)
    fresh = text(measure())
    if args.check:
        old = ROSTER.read_text(encoding="utf-8") if ROSTER.is_file() else ""
        stale = [str(path) for path, ok in ((ROSTER, old == fresh), (stomp.ROWS, stomp.fresh())) if not ok]
        for path in stale:
            print(f"{path} is stale: run make footfall-roster", file=sys.stderr)
        open_units = problems(read()) if not stale else []
        for line in open_units:
            print(f"open: {line}", file=sys.stderr)
        if stale or open_units:
            return 1
        print(f"{ROSTER} and {stomp.ROWS} are fresh; every unit has a row or an exclusion")
        return 0
    ROSTER.write_text(fresh, encoding="utf-8")
    stomp.ROWS.write_text(stomp.text(), encoding="utf-8")
    units = read()
    print(f"{ROSTER}: {len(units)} units")
    print(f"{stomp.ROWS}: {len(stomp.rows())} rows")
    for line in problems(units):
        print(f"open: {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
