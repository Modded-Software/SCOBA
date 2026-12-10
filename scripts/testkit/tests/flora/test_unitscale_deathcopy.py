"""The unit scale tool's death copies: declared slowdown, sound event times, one size layer (deathcopy.py)."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from pydantic import JsonValue

from mapgen.unitscale import config, deathcopy
from mapgen.unitscale.links import Data
from skillsheet.stack import Stack

ACTORS = """<Catalog>
  <CActorUnit id="Walker" unitName="Walker">
    <Model value="Walker"/>
    <DeathActorModel value="WalkerDeath"/>
  </CActorUnit>
  <CActorUnit id="Other" unitName="Other">
    <DeathActorModel value="SharedDeath"/>
  </CActorUnit>
  <CActorUnit id="Third" unitName="Third">
    <DeathActorModel value="SharedDeath"/>
  </CActorUnit>
  <CActorModel id="WalkerDeath"><Inherits index="BaseModelScale" value="0"/></CActorModel>
  <CActorModel id="SharedDeath"><Inherits index="BaseModelScale" value="0"/></CActorModel>
  <CActorUnit id="Plain" unitName="Plain"><DeathActorModel value="PlainDeath"/></CActorUnit>
  <CActorModel id="PlainDeath"/>
</Catalog>"""
MODELS = """<Catalog>
  <CModel id="Walker"><ScaleMax value="0.65,0.65,0.65"/></CModel>
  <CModel id="Base"><Events><Anim value="Death"/><Time value="0.5"/></Events></CModel>
  <CModel id="WalkerDeath" parent="Base">
    <Events><Anim value="Death,01"/><Time value="2"/></Events>
    <Events><Anim value="Death,02"/></Events>
    <Events><Anim value="Death,03"/><Time value="0.87"/></Events>
  </CModel>
  <CModel id="Indexed"><Events index="0"><Time value="1"/></Events></CModel>
</Catalog>"""


def data() -> Data:
    stacks = {
        "actor": Stack([ET.fromstring(ACTORS)], "CActor"),
        "model": Stack([ET.fromstring(MODELS)], "CModel"),
    }
    for key, prefix in (
        ("unit", "CUnit"),
        ("weapon", "CWeapon"),
        ("effect", "CEffect"),
        ("footprint", "CFootprint"),
        ("abil", "CAbil"),
    ):
        stacks[key] = Stack([], prefix)
    return Data(stacks)


def rule(f: float, own: dict[str, JsonValue] | None = None) -> config.Rule:
    return config.unit_rule("p", "X", config.UnitFactor(value=f, air=False), own or {})


class DeathKeyTest(unittest.TestCase):
    def test_declared_death_wins_over_the_factor(self) -> None:
        self.assertEqual(rule(2.15, {"death": 2}).death, 2)

    def test_default_is_the_factor_rounded_up(self) -> None:
        self.assertEqual(rule(2.15).death, 3)

    def test_fraction_and_zero_fail(self) -> None:
        with self.assertRaises(config.WholeDeath):
            rule(2.15, {"death": 1.5})
        for bad in (0, True, "2"):
            with self.assertRaises(config.BadShape):
                rule(2.15, {"death": bad})


class EventTest(unittest.TestCase):
    def test_times_are_stretched_with_indexes_root_first(self) -> None:
        fields = deathcopy.event_fields(data().model, "WalkerDeath", 2)
        self.assertEqual(
            [f.attrs for f in fields],
            [
                (("index", "0"), ("Time", "1")),
                (("index", "1"), ("Time", "4")),
                # index 2 has no time: no line, its index still counts.
                (("index", "3"), ("Time", "1.74")),
            ],
        )

    def test_indexed_events_fail(self) -> None:
        with self.assertRaises(deathcopy.IndexedEvents):
            deathcopy.event_fields(data().model, "Indexed", 2)


class SizeTest(unittest.TestCase):
    def test_own_size_death_actor_is_found(self) -> None:
        self.assertEqual(deathcopy.own_size_actor(data(), "Walker"), "WalkerDeath")

    def test_a_death_actor_with_the_live_scale_is_not(self) -> None:
        # Negative: PlainDeath takes the live model scale; no size pin.
        self.assertIsNone(deathcopy.own_size_actor(data(), "Plain"))

    def test_live_size_is_stock_model_scale_times_visual(self) -> None:
        size = deathcopy.live_size(data(), "Walker", rule(2.15))
        self.assertIsNotNone(size)
        for axis in size or ():
            self.assertAlmostEqual(axis, 1.3975)

    def test_shared_death_actor_users(self) -> None:
        users = deathcopy.death_actor_users(data())
        self.assertEqual(users["SharedDeath"], {"Other", "Third"})
        self.assertEqual(users["WalkerDeath"], {"Walker"})

    def test_size_lines(self) -> None:
        lines = deathcopy.size_fields((1.4, 1.4, 1.4), None)
        self.assertEqual([f.tag for f in lines], ["ScaleMin", "ScaleMax"])
        self.assertEqual(deathcopy.no_actor_scale().attrs, (("index", "Scale"), ("value", "0")))


if __name__ == "__main__":
    unittest.main()
