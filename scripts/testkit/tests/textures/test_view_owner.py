"""The owner state's package facts (SPEC-VIEWER 17.6.1, R-VIEW-131, R-HD-160).

`packaged` says the package holds the bake the owner shows (its own, or one
below); `held` says it holds that bake as it is, comparing the packaged
file's hash with the variant file's hash now. The In game tile's amber line
tells the two apart: a bake modified outside the editor since the last
build, against one never built. `baker` names whose bake the owner shows
(O-VSPEC-7, operator 2026-11-29; B19 the hash check).
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from hdtex.core import view
from hdtex.core.bakes import Bake, Bakes
from hdtex.core.skins import Skin

OWNER = "model:m.m3"
BELOW = "model:below.m3"
ASSET = "assets\\textures\\m_diffuse.dds"
BAKE = Bake("hd", {ASSET: "fast@2048"})
SHA = "a" * 64


def owner_state(record: dict | None, baked: Bakes | None = None, current_sha=None) -> dict:
    owner = SimpleNamespace(id=OWNER, title="m.m3", layer="model", textures=[ASSET], below=[])
    found = {"hd": Skin("hd", {ASSET: "fast@2048"})}
    return view.owner_state(owner, found, baked if baked is not None else Bakes({OWNER: BAKE}, {}), record, current_sha)


def record_of(owner: str, textures: dict, sha: str | None = None) -> dict:
    rec: dict = {"owners": {owner: {"skin": "hd", "textures": textures}}}
    if sha is not None:
        rec["files"] = [{"asset": ASSET, "variant": "fast@2048", "sha256": sha, "path": "p"}]
    return rec


class PackagedTest(unittest.TestCase):
    def test_no_record_means_no_package_of_the_owner(self) -> None:
        state = owner_state(None)
        self.assertFalse(state["packaged"])
        self.assertFalse(state["held"])
        self.assertEqual(state["shows"][ASSET], "fast@2048")
        self.assertEqual(state["baker"], {"owner": OWNER, "skin": "hd"})

    def test_a_record_of_another_bake_is_packaged_but_not_held(self) -> None:
        state = owner_state(record_of(OWNER, {ASSET: "fast@1024"}))
        self.assertTrue(state["packaged"])
        self.assertFalse(state["held"])

    def test_a_record_of_this_bake_is_held(self) -> None:
        state = owner_state(record_of(OWNER, dict(BAKE.textures)))
        self.assertTrue(state["packaged"])
        self.assertTrue(state["held"])

    def test_negative_no_bake_is_never_held(self) -> None:
        state = owner_state(record_of(OWNER, {ASSET: "fast@2048"}), Bakes({}, {}))
        self.assertFalse(state["held"])
        self.assertIsNone(state["bake"])
        self.assertIsNone(state["baker"])
        self.assertEqual(state["shows"][ASSET], "original")


class BakeBelowTest(unittest.TestCase):
    """O-VSPEC-7: a unit showing its model's bake reads held when the package holds that bake."""

    def unit(self, record: dict | None, current_sha=None) -> dict:
        owner = SimpleNamespace(id="unit:Medic", title="Medic", layer="unit", textures=[ASSET], below=[BELOW])
        baked = Bakes({BELOW: BAKE}, {})
        return view.owner_state(owner, {}, baked, record, current_sha)

    def test_a_bake_below_shows_through_with_no_package(self) -> None:
        state = self.unit(None)
        self.assertEqual(state["shows"][ASSET], "fast@2048")
        self.assertFalse(state["packaged"])
        self.assertFalse(state["held"])
        self.assertEqual(state["baker"], {"owner": BELOW, "skin": "hd"})

    def test_the_package_holds_the_bake_below_so_held_and_packaged(self) -> None:
        state = self.unit(record_of(BELOW, dict(BAKE.textures)))
        self.assertTrue(state["packaged"])
        self.assertTrue(state["held"])
        self.assertEqual(state["baker"], {"owner": BELOW, "skin": "hd"})

    def test_negative_the_own_record_does_not_stand_in_for_the_bake_below(self) -> None:
        # The unit has no own bake; a record of the unit itself is not the bake it shows.
        state = self.unit(record_of("unit:Medic", dict(BAKE.textures)))
        self.assertFalse(state["packaged"])
        self.assertFalse(state["held"])


class HashTest(unittest.TestCase):
    """B19: held compares the packaged file's hash with the variant file's hash now."""

    def test_the_same_hash_is_held(self) -> None:
        state = owner_state(record_of(OWNER, dict(BAKE.textures), SHA), current_sha=lambda a, v: SHA)
        self.assertTrue(state["held"])

    def test_negative_a_changed_file_is_not_held_though_the_map_matches(self) -> None:
        state = owner_state(record_of(OWNER, dict(BAKE.textures), SHA), current_sha=lambda a, v: "b" * 64)
        self.assertTrue(state["packaged"])
        self.assertFalse(state["held"])

    def test_negative_a_missing_variant_file_is_not_held(self) -> None:
        state = owner_state(record_of(OWNER, dict(BAKE.textures), SHA), current_sha=lambda a, v: None)
        self.assertFalse(state["held"])