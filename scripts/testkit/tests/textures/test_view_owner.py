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

from hdtex.core import view
from hdtex.core.bakes import NO_BAKES, Bake, Bakes
from hdtex.core.interfaces import Owner
from hdtex.core.skins import Skin
from hdtex.core.storerecords import PackageRecord, PackedFile, PackedOwner
from hdtex.core.view import Baker, Context, CurrentSha, OwnerState
from testkit.tests.textures.doubles import StandIn

OWNER = "model:m.m3"
BELOW = "model:below.m3"
ASSET = "assets\\textures\\m_diffuse.dds"
BAKE = Bake(skin="hd", textures={ASSET: "fast@2048"})
OWN_BAKE = Bakes(owners={OWNER: BAKE}, textures={})
SHA = "a" * 64
MODEL = Owner(id=OWNER, title="m.m3", layer="model", textures=(ASSET,), below=())
UNIT = Owner(id="unit:Medic", title="Medic", layer="unit", textures=(ASSET,), below=(BELOW,))


def context(baked: Bakes, record: PackageRecord | None) -> Context:
    """The bakes and package record of a state; no request is open, so the upscaler is never asked."""
    return Context(baked=baked, record=record, runner=StandIn)


def owner_state(
    record: PackageRecord | None, baked: Bakes = OWN_BAKE, current_sha: CurrentSha | None = None
) -> OwnerState:
    found = {"hd": Skin(name="hd", textures={ASSET: "fast@2048"})}
    return view.owner_state(MODEL, found, context(baked, record), current_sha)


def record_of(owner: str, textures: dict[str, str], sha: str | None = None) -> PackageRecord:
    files = [] if sha is None else [PackedFile(asset=ASSET, variant="fast@2048", sha256=sha, path="p")]
    return PackageRecord(
        format=1,
        files=files,
        owners={owner: PackedOwner(skin="hd", textures=textures)},
        textures={},
        unused=[],
    )


class PackagedTest(unittest.TestCase):
    def test_no_record_means_no_package_of_the_owner(self) -> None:
        state = owner_state(None)
        self.assertFalse(state.packaged)
        self.assertFalse(state.held)
        self.assertEqual(state.shows[ASSET], "fast@2048")
        self.assertEqual(state.baker, Baker(owner=OWNER, skin="hd"))

    def test_a_record_of_another_bake_is_packaged_but_not_held(self) -> None:
        state = owner_state(record_of(OWNER, {ASSET: "fast@1024"}))
        self.assertTrue(state.packaged)
        self.assertFalse(state.held)

    def test_a_record_of_this_bake_is_held(self) -> None:
        state = owner_state(record_of(OWNER, dict(BAKE.textures)))
        self.assertTrue(state.packaged)
        self.assertTrue(state.held)

    def test_negative_no_bake_is_never_held(self) -> None:
        state = owner_state(record_of(OWNER, {ASSET: "fast@2048"}), NO_BAKES)
        self.assertFalse(state.held)
        self.assertIsNone(state.bake)
        self.assertIsNone(state.baker)
        self.assertEqual(state.shows[ASSET], "original")


class BakeBelowTest(unittest.TestCase):
    """O-VSPEC-7: a unit showing its model's bake reads held when the package holds that bake."""

    def unit(self, record: PackageRecord | None) -> OwnerState:
        baked = Bakes(owners={BELOW: BAKE}, textures={})
        return view.owner_state(UNIT, {}, context(baked, record))

    def test_a_bake_below_shows_through_with_no_package(self) -> None:
        state = self.unit(None)
        self.assertEqual(state.shows[ASSET], "fast@2048")
        self.assertFalse(state.packaged)
        self.assertFalse(state.held)
        self.assertEqual(state.baker, Baker(owner=BELOW, skin="hd"))

    def test_the_package_holds_the_bake_below_so_held_and_packaged(self) -> None:
        state = self.unit(record_of(BELOW, dict(BAKE.textures)))
        self.assertTrue(state.packaged)
        self.assertTrue(state.held)
        self.assertEqual(state.baker, Baker(owner=BELOW, skin="hd"))

    def test_negative_the_own_record_does_not_stand_in_for_the_bake_below(self) -> None:
        # The unit has no own bake; a record of the unit itself is not the bake it shows.
        state = self.unit(record_of("unit:Medic", dict(BAKE.textures)))
        self.assertFalse(state.packaged)
        self.assertFalse(state.held)


def same(_asset: str, _variant: str) -> str | None:
    return SHA


def changed(_asset: str, _variant: str) -> str | None:
    return "b" * 64


def missing(_asset: str, _variant: str) -> str | None:
    return None


class HashTest(unittest.TestCase):
    """B19: held compares the packaged file's hash with the variant file's hash now."""

    def test_the_same_hash_is_held(self) -> None:
        state = owner_state(record_of(OWNER, dict(BAKE.textures), SHA), current_sha=same)
        self.assertTrue(state.held)

    def test_negative_a_changed_file_is_not_held_though_the_map_matches(self) -> None:
        state = owner_state(record_of(OWNER, dict(BAKE.textures), SHA), current_sha=changed)
        self.assertTrue(state.packaged)
        self.assertFalse(state.held)

    def test_negative_a_missing_variant_file_is_not_held(self) -> None:
        state = owner_state(record_of(OWNER, dict(BAKE.textures), SHA), current_sha=missing)
        self.assertFalse(state.held)
