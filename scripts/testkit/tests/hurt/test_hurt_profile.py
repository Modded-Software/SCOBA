"""Host tests for the `hurt` profile (REQ-DAMAGE-FX): its numbers are the
map's, its formulas are the map's, its checks pass on what the map should
bank and fail on each thing that must not happen. The game is the profile's
to run; how the screen looks is the operator's (O-HURT-1 to 4)."""

from __future__ import annotations

import contextlib
import io
import os
import re
import unittest
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from unittest import mock

from mapgen import hurt_textures
from project_root import project_root
from testkit import galaxy_source
from testkit.bank import BankData, BankValue
from testkit.checks import Checks
from testkit.profiles import hurt
from testkit.profiles.profile_modules import profile_module
from testkit.profiles.registry import PROFILE_BANKS, case_timeout, profile_output
from testkit.tests.xmlread import attr, child

ROOT = project_root()
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
HARNESS = ROOT / "scripts" / "testkit" / "galaxy" / "hurt.galaxy"
EFFECTS = ROOT / "src" / "SCOBA.SC2Map" / "Base.SC2Data" / "GameData" / "EffectData.xml"
CAMERA_YAW = 90.0
# Every tag the checks read, by section: the harness must bank each one.
TAGS = {
    hurt.SHAKE: ("idle", "small", "mid", "big", "other", "dirE", "dirN", "dirW", "dirS", "dirNone"),
    hurt.BLUR: ("full", "part", "low", "floor", "aimLow", "aimFull", "back"),
    hurt.SPLAT: ("full", "part", "low", "cine", "cineOff", "healed", "mechPart", "mech", "bio"),
    hurt.ARC: ("east", "north", "west", "south", "none", "self", "keep", "cinePre", "cine"),
    hurt.SCENE: ("pre", "in", "out"),
}


def state() -> str:
    return galaxy_source.read(APP / "systems" / "hurt.galaxy")


def overlay() -> str:
    return galaxy_source.read(APP / "ui" / "hurt_overlay.galaxy")


def harness() -> str:
    return galaxy_source.read(HARNESS)


def fixed(text: str, name: str) -> float:
    return float(galaxy_source.constant(text, "fixed", name))


def whole(text: str, name: str) -> int:
    return int(galaxy_source.constant(text, "int", name))


def _shake(share: float, hits: int, life10: int) -> dict[str, int]:
    life = hurt.time_of(share)
    return {
        "Life10": life10,
        "Hits": hits,
        "Skips": 1,
        "LastShare10000": round(share * 10000),
        "PeakH10000": round(hurt.jolt_of(share) * 10000),
        "PeakR100": 0,
        "ShakeTicks": round(life / hurt.TICK),
        "ShakeMs": round(life * 1000),
        "Flips": 4,
        "Left10000": 0,
    }


def _quiet(hits: int, skips: int, life10: int) -> dict[str, int]:
    return {"Life10": life10, "Hits": hits, "Skips": skips, "PeakH10000": 0, "PeakR100": 0, "ShakeTicks": 0}


def _dir(hits: int, life10: int, **over: int) -> dict[str, int]:
    return {**_shake(0.10, hits, life10), "CamYaw100": 0, **over}


def _dof(h: float, aim: bool = False) -> dict[str, int | bool]:
    near, far = 30.0, 20.0
    return {
        "DofShare1000": round(h * 1000),
        "DofNear100": 100 if aim else round(near + (hurt.DOF_HURT_NEAR * 100 - near) * h),
        "DofFar100": round((0.0 if aim else far) + (hurt.DOF_HURT_FAR * 100 - (0.0 if aim else far)) * h),
        "Aim": aim,
    }


def _screen(h: float, hero_set: int, shown: bool = True) -> dict[str, int | bool | str]:
    alphas = [hurt.stage_alpha(h, i, hero_set) if shown else 0 for i in range(hurt.STAGES)]
    count = sum(1 for alpha in alphas if alpha > 0)
    return {
        "Stages": count,
        "StagesVisible": count,
        "Alpha0": alphas[0],
        "Alpha1": alphas[1],
        "Alpha2": alphas[2],
        "Set": hero_set,
        "Bio": hero_set == hurt.SET_BLOOD,
        "Mech": hero_set == hurt.SET_CRACK,
        "HeroType": hurt.BIO_HERO if hero_set == hurt.SET_BLOOD else hurt.MECH_HERO,
        "Cine": False,
        "Hooked": True,
    }


def _arc(hits: int, shows: int, shown: bool, bearing: float = 0.0) -> dict[str, int | bool]:
    return {
        "Hits": hits,
        "ArcShows": shows,
        "ArcVisible": shown,
        "ArcAlpha": 128 if shown else 0,
        "ArcOn": shown,
        "Left10000": 300,
        "Cine": False,
        "Bearing100": round(((bearing + 180.0) % 360.0 - 180.0) * 100),
        "CamYaw100": round(CAMERA_YAW * 100),
        "ArcAngle": round(hurt.arc_turn(bearing, CAMERA_YAW)),
    }


def _put(data: BankData, section: str, tag: str, values: Mapping[str, BankValue]) -> None:
    for key, value in values.items():
        data.setdefault(section, {})[tag + key] = value


def good_data() -> BankData:
    """What a run of the map as specified banks."""
    data: BankData = {"meta": {"done": 1, "group": "all", "RealClicks": 0}}
    full = hurt.LIFE_MAX * 10
    _put(data, hurt.SHAKE, "idle", {**_quiet(0, 0, full), "LifeMax": hurt.LIFE_MAX})
    _put(data, hurt.SHAKE, "small", {**_quiet(0, 1, full - 250), "LastShare10000": 50})
    _put(data, hurt.SHAKE, "mid", _shake(0.10, 1, full - 5250))
    _put(data, hurt.SHAKE, "big", _shake(0.30, 2, full - 20250))
    _put(data, hurt.SHAKE, "other", {**_quiet(2, 1, full - 20250), "Life10A": 350, "Life10B": 100})
    # Direction cases: camera east, a 10 % hit from each cardinal point.
    _put(data, hurt.SHAKE, "dirE", _dir(3, full - 25250, DirH10000=500, DirR100=0))
    _put(data, hurt.SHAKE, "dirN", _dir(4, full - 30250, PeakH10000=0, PeakR100=46, DirH10000=0, DirR100=40))
    _put(data, hurt.SHAKE, "dirW", _dir(5, full - 35250, DirH10000=-500, DirR100=0))
    _put(data, hurt.SHAKE, "dirS", _dir(6, full - 40250, PeakH10000=0, PeakR100=46, DirH10000=0, DirR100=-40))
    _put(data, hurt.SHAKE, "dirNone", _dir(7, full - 45250, PeakR100=46, DirH10000=500, DirR100=40))
    part = hurt.share_of(hurt.PART_LIFE)
    for tag, h in (("full", 0.0), ("part", part), ("low", 1.0), ("floor", 1.0), ("back", 0.0)):
        _put(data, hurt.BLUR, tag, _dof(h))
    _put(data, hurt.BLUR, "aimLow", _dof(1.0, aim=True))
    _put(data, hurt.BLUR, "aimFull", _dof(0.0, aim=True))
    for tag, h in (("full", 0.0), ("part", part), ("low", 1.0), ("cineOff", 1.0), ("healed", 0.0), ("bio", 1.0)):
        _put(data, hurt.SPLAT, tag, _screen(h, hurt.SET_BLOOD))
    _put(data, hurt.SPLAT, "cine", {**_screen(1.0, hurt.SET_BLOOD, shown=False), **_dof(1.0), "Cine": True})
    _put(data, hurt.SPLAT, "mechPart", _screen(part, hurt.SET_CRACK))
    _put(data, hurt.SPLAT, "mech", _screen(1.0, hurt.SET_CRACK))
    for i, (tag, angle) in enumerate(hurt.DIRECTIONS):
        _put(data, hurt.ARC, f"{tag}Pre", _arc(i, i, False))
        _put(data, hurt.ARC, tag, _arc(i + 1, i + 1, True, angle))
        _put(data, hurt.ARC, f"{tag}End", {**_arc(i + 1, i + 1, False), "Left10000": 0})
    _put(data, hurt.ARC, "none", _arc(5, 4, False))
    _put(data, hurt.ARC, "self", _arc(6, 4, False))
    _put(data, hurt.ARC, "keep", _arc(8, 5, True, 90.0))
    _put(data, hurt.ARC, "cinePre", _arc(8, 5, False))
    _put(data, hurt.ARC, "cine", {**_arc(9, 5, False), "Cine": True})
    low = _screen(1.0, hurt.SET_BLOOD)
    _put(data, hurt.SCENE, "pre", {**low, "Scene": False, "Hits": 0, "Skips": 0, "Life10": 7500})
    hidden = _screen(1.0, hurt.SET_BLOOD, shown=False)
    _put(data, hurt.SCENE, "in", {**hidden, "Scene": True, "Hits": 0, "Skips": 0, "Life10": 7250, "ArcVisible": False})
    _put(data, hurt.SCENE, "out", {**low, "Scene": False})
    return data


def failed(data: BankData) -> list[str]:
    """The checks of every group that fail on `data`."""
    checks = Checks(data)
    with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "all"}), contextlib.redirect_stdout(io.StringIO()):
        hurt.check(mock.Mock(errors=[]), data, checks)
    return [f"{r.section} {r.tag} {r.key}" for r in checks.results if r.status == "FAIL"]


class ConstantsTest(unittest.TestCase):
    def test_the_profile_holds_the_maps_numbers(self) -> None:
        text = state()
        for name, got in (
            ("c_HURT_LIFE_START", hurt.LIFE_START),
            ("c_HURT_LIFE_FULL", hurt.LIFE_FULL),
            ("c_HURT_HIT_MIN", hurt.HIT_MIN),
            ("c_HURT_HIT_FULL", hurt.HIT_FULL),
            ("c_HURT_SHAKE_LO", hurt.SHAKE_LO),
            ("c_HURT_SHAKE_HI", hurt.SHAKE_HI),
            ("c_HURT_TIME_LO", hurt.TIME_LO),
            ("c_HURT_TIME_HI", hurt.TIME_HI),
            ("c_HURT_TICK", hurt.TICK),
            ("c_HURT_ROLL_PER_HEIGHT", hurt.ROLL_PER_HEIGHT),
        ):
            self.assertEqual(fixed(text, name), got, name)
        text = overlay()
        self.assertEqual(whole(text, "c_HURT_STAGES"), hurt.STAGES)
        self.assertEqual(whole(text, "c_HURT_STAGE_ALPHA"), hurt.STAGE_ALPHA)
        self.assertEqual(whole(text, "c_HURT_SET_BLOOD"), hurt.SET_BLOOD)
        self.assertEqual(whole(text, "c_HURT_SET_CRACK"), hurt.SET_CRACK)
        self.assertEqual(fixed(text, "c_HURT_ARC_TURN"), hurt.ARC_TURN)
        text = galaxy_source.read(APP / "core" / "constants.galaxy")
        self.assertEqual(fixed(text, "c_CAM_DOF_HURT_NEAR"), hurt.DOF_HURT_NEAR)
        self.assertEqual(fixed(text, "c_CAM_DOF_HURT_FAR"), hurt.DOF_HURT_FAR)

    def test_the_stage_count_is_the_texture_count(self) -> None:
        self.assertEqual(hurt.STAGES, hurt_textures.STAGES)

    def test_the_ticks_are_the_quake_tick(self) -> None:
        quake = galaxy_source.read(APP / "systems" / "quake.galaxy")
        self.assertEqual(fixed(quake, "c_QUAKE_PERIOD"), hurt.TICK)
        self.assertEqual(fixed(overlay(), "c_HURT_OVERLAY_TICK"), hurt.TICK)
        self.assertEqual(whole(quake, "c_QUAKE_PLAYERS"), whole(state(), "c_HURT_PLAYERS"))

    def test_the_shake_is_slight(self) -> None:
        # A pod landing may reach c_QUAKE_IMP_HEIGHT_MAX; a hit stays well under it.
        quake = galaxy_source.read(APP / "systems" / "quake.galaxy")
        self.assertLessEqual(hurt.SHAKE_HI, fixed(quake, "c_QUAKE_IMP_HEIGHT_MAX") / 2.0)
        self.assertLess(hurt.SHAKE_LO, hurt.SHAKE_HI)
        self.assertLess(hurt.TIME_HI, 1.0)

    def test_the_harness_hits_are_the_shares_the_checks_expect(self) -> None:
        text = harness()
        life = fixed(text, "c_HT_LIFE_MAX")
        base = fixed(text, "c_HT_BASE")
        self.assertEqual(life, hurt.LIFE_MAX)
        # The base is the map's own effect amount.
        effect = galaxy_source.constant(text, "string", "c_HT_EFFECT")
        found = child(ET.parse(EFFECTS).getroot(), f"CEffectDamage[@id='{effect}']/Amount")
        self.assertEqual(float(attr(found, "value")), base)
        # Negative: alone it is under the least hit.
        self.assertLess(base / life, hurt.HIT_MIN)
        self.assertAlmostEqual((base + fixed(text, "c_HT_MID")) / life, 0.10)
        self.assertAlmostEqual((base + fixed(text, "c_HT_BIG")) / life, 0.30)
        self.assertGreater((base + fixed(text, "c_HT_BIG")) / life, hurt.HIT_FULL)
        self.assertAlmostEqual(fixed(text, "c_HT_DIRECT") / life, 0.10)

    def test_the_harness_lives_are_the_ones_the_checks_expect(self) -> None:
        lives = {float(v) for v in re.findall(r"gf_HtLife\(([0-9.]+)\);", harness())}
        self.assertEqual(lives, {hurt.PART_LIFE, hurt.LIFE_FULL, 5.0, 100.0})
        # Part way: blood hands the first stage to the second; cracks keep both.
        part = hurt.share_of(hurt.PART_LIFE)
        blood = [hurt.stage_alpha(part, i, hurt.SET_BLOOD) for i in range(hurt.STAGES)]
        self.assertTrue(0 < blood[0] < hurt.STAGE_ALPHA)
        self.assertTrue(0 < blood[1] < hurt.STAGE_ALPHA)
        self.assertEqual(blood[2], 0)
        crack = [hurt.stage_alpha(part, i, hurt.SET_CRACK) for i in range(hurt.STAGES)]
        self.assertEqual(crack[0], hurt.STAGE_ALPHA)
        self.assertTrue(0 < crack[1] < hurt.STAGE_ALPHA)
        self.assertEqual(crack[2], 0)

    def test_the_harness_scene_is_no_scene_of_the_map(self) -> None:
        scene = galaxy_source.read(APP / "core" / "scene.galaxy")
        owner = whole(harness(), "c_HT_SCENE_OWNER")
        for name in ("c_SCENE_INTRO", "c_SCENE_DROP"):
            self.assertEqual(owner & whole(scene, name), 0, name)

    def test_the_mechanical_body_is_the_alt4_viking(self) -> None:
        switch = galaxy_source.read(APP / "systems" / "hero_switch.galaxy")
        self.assertEqual(galaxy_source.constant(switch, "string", "c_TEST_VIKING_TYPE"), hurt.MECH_HERO)
        self.assertIn("gf_TestUnitTake(4);", harness())


class FormulaTest(unittest.TestCase):
    def test_health_share(self) -> None:
        self.assertEqual(hurt.share_of(100.0), 0.0)
        self.assertEqual(hurt.share_of(hurt.LIFE_START), 0.0)
        self.assertAlmostEqual(hurt.share_of(37.5), 0.5)
        self.assertEqual(hurt.share_of(hurt.LIFE_FULL), 1.0)
        self.assertEqual(hurt.share_of(0.0), 1.0)
        self.assertIn(
            "(c_HURT_LIFE_START - lp_lifePercent) / (c_HURT_LIFE_START - c_HURT_LIFE_FULL)",
            galaxy_source.body(state(), "fixed gf_HurtShareOf (fixed lp_lifePercent) {"),
        )

    def test_hit_strength(self) -> None:
        self.assertEqual(hurt.jolt_of(hurt.HIT_MIN), hurt.SHAKE_LO)
        self.assertEqual(hurt.jolt_of(hurt.HIT_FULL), hurt.SHAKE_HI)
        self.assertEqual(hurt.jolt_of(1.0), hurt.SHAKE_HI)
        self.assertEqual(hurt.time_of(hurt.HIT_MIN), hurt.TIME_LO)
        self.assertEqual(hurt.time_of(1.0), hurt.TIME_HI)
        self.assertLess(hurt.jolt_of(0.10), hurt.jolt_of(0.20))
        self.assertIn(
            "(lp_share - c_HURT_HIT_MIN) / (c_HURT_HIT_FULL - c_HURT_HIT_MIN)",
            galaxy_source.body(state(), "fixed gf_HurtHitLevel (fixed lp_share) {"),
        )
        hit = galaxy_source.body(state(), "void gf_HurtHit (int lp_player, fixed lp_damage, unit lp_source) {")
        self.assertIn("c_HURT_SHAKE_LO + lv_level * (c_HURT_SHAKE_HI - c_HURT_SHAKE_LO)", hit)
        self.assertIn("c_HURT_TIME_LO + lv_level * (c_HURT_TIME_HI - c_HURT_TIME_LO)", hit)

    def test_shake_follows_the_hit_direction(self) -> None:
        text = state()
        height = galaxy_source.body(text, "fixed gf_HurtShakeHeight (int lp_player, fixed lp_t) {")
        roll = galaxy_source.body(text, "fixed gf_HurtShakeRoll (int lp_player, fixed lp_t) {")
        self.assertIn("gf_HurtDirV(lp_player)", height)
        self.assertIn("gf_HurtDirH(lp_player)", roll)
        for name in ("fixed gf_HurtDirV (int lp_player) {", "fixed gf_HurtDirH (int lp_player) {"):
            body = galaxy_source.body(text, name)
            self.assertIn("CameraGetYaw(lp_player)", body)
            self.assertIn("gv_hurtBearing[lp_player]", body)
        # Negative: a hit with no direction keeps the old up-down shake.
        self.assertIn("return 1.0;", galaxy_source.body(text, "fixed gf_HurtDirV (int lp_player) {"))
        self.assertIn("return gv_hurtSide[lp_player];", galaxy_source.body(text, "fixed gf_HurtDirH (int lp_player) {"))

    def test_blood_hands_over_and_cracks_add_up(self) -> None:
        for hero_set in (hurt.SET_BLOOD, hurt.SET_CRACK):
            self.assertEqual([hurt.stage_alpha(0.0, i, hero_set) for i in range(hurt.STAGES)], [0] * hurt.STAGES)
        blood_full = [hurt.stage_alpha(1.0, i, hurt.SET_BLOOD) for i in range(hurt.STAGES)]
        crack_full = [hurt.stage_alpha(1.0, i, hurt.SET_CRACK) for i in range(hurt.STAGES)]
        self.assertEqual(blood_full, [0, 0, hurt.STAGE_ALPHA])
        self.assertEqual(crack_full, [hurt.STAGE_ALPHA] * hurt.STAGES)
        for step in range(1, 20):
            h = step / 20.0
            crack = [hurt.stage_alpha(h, i, hurt.SET_CRACK) for i in range(hurt.STAGES)]
            self.assertEqual(crack, sorted(crack, reverse=True), step)
            before = [hurt.stage_alpha((step - 1) / 20.0, i, hurt.SET_CRACK) for i in range(hurt.STAGES)]
            self.assertTrue(all(cur >= was for cur, was in zip(crack, before, strict=True)), step)
        self.assertIn(
            "gf_HurtStageIn(lp_h, lp_i) * lv_out * IntToFixed(c_HURT_STAGE_ALPHA)",
            galaxy_source.body(overlay(), "int gf_HurtStageAlphaAt (fixed lp_h, int lp_i, int lp_set) {"),
        )

    def test_arc_turn(self) -> None:
        self.assertEqual(hurt.arc_turn(90.0, 90.0), 0.0)
        self.assertEqual(hurt.arc_turn(180.0, 90.0), hurt.ARC_TURN * 90.0)
        self.assertEqual(hurt.arc_turn(-170.0, 170.0), hurt.ARC_TURN * 20.0)
        self.assertEqual(hurt.turn_gap(350.0, 10.0), 20.0)
        self.assertEqual(hurt.turn_gap(-90.0, 270.0), 0.0)
        self.assertIn(
            "c_HURT_ARC_TURN * gf_AnimYawDelta(lp_cameraYaw, lp_bearing)",
            galaxy_source.body(overlay(), "int gf_HurtArcTurn (fixed lp_bearing, fixed lp_cameraYaw) {"),
        )


class ProfileTest(unittest.TestCase):
    def test_registered(self) -> None:
        self.assertIs(profile_module("hurt"), hurt)
        self.assertEqual(PROFILE_BANKS["hurt"], ("SCOBAHURT",))
        self.assertIn('BankLoad("SCOBAHURT", 1)', harness())

    def test_map_spec(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "arc"}):
            spec = hurt.map_spec()
        self.assertEqual(spec.output, profile_output("hurt"))
        self.assertIn('gv_dbgGroup = "arc";', spec.init_calls)
        self.assertIn("gt_HurtTest_Init();", spec.init_calls)
        self.assertEqual([path.name for path in spec.galaxy_files], ["common.galaxy", "hurt.galaxy"])

    def test_unknown_group(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "missing"}), self.assertRaises(hurt.UnknownGroup):
            hurt.selected_group()

    def test_groups_match_galaxy_and_the_entrypoint(self) -> None:
        self.assertEqual(re.findall(r'gf_DbgGroup\("(\w+)"\)', harness()), list(hurt.GROUPS))
        self.assertEqual(set(hurt.CHECKS), set(hurt.GROUPS))
        playtest = (ROOT / "scripts" / "playtest.sh").read_text(encoding="utf-8")
        self.assertIn(f"({', '.join(hurt.GROUPS)}) or the full suite", playtest)
        # The entrypoint runs any registered profile; its timeout is the registry's.
        self.assertIs(profile_module("hurt"), hurt)
        self.assertEqual(case_timeout("hurt", "all"), 120.0)

    def test_the_harness_banks_every_tag_the_checks_read(self) -> None:
        text = harness()
        for section, tags in TAGS.items():
            self.assertIn(f'"{section}"', text)
            body = text.split(f'"{section}"', 1)[1].split("\n}\n", 1)[0]
            for tag in tags:
                self.assertIn(f'"{tag}"', body, (section, tag))

    def test_the_tags_are_the_ones_of_the_good_data(self) -> None:
        data = good_data()
        for section, tags in TAGS.items():
            for tag in tags:
                self.assertTrue(any(key.startswith(tag) for key in data[section]), (section, tag))


class ChecksTest(unittest.TestCase):
    def test_good_data_passes(self) -> None:
        self.assertEqual(failed(good_data()), [])

    def test_one_group_reads_only_its_section(self) -> None:
        data = good_data()
        del data[hurt.ARC]
        checks = Checks(data)
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "blur"}), contextlib.redirect_stdout(io.StringIO()):
            hurt.check(mock.Mock(errors=[]), data, checks)
        self.assertEqual(checks.failures, 0)

    def test_each_thing_that_must_not_happen_fails(self) -> None:
        # Negative: one wrong value at a time.
        for section, key, value in (
            ("meta", "done", 0),
            (hurt.SHAKE, "idlePeakH10000", 40),
            (hurt.SHAKE, "smallShakeTicks", 3),
            (hurt.SHAKE, "smallHits", 1),
            (hurt.SHAKE, "smallLife10", hurt.LIFE_MAX * 10),
            (hurt.SHAKE, "midPeakH10000", 1200),
            (hurt.SHAKE, "midLeft10000", 100),
            (hurt.SHAKE, "midShakeTicks", 16),
            (hurt.SHAKE, "bigPeakH10000", 575),
            (hurt.SHAKE, "bigPeakH10000", 3000),
            (hurt.SHAKE, "otherHits", 3),
            (hurt.SHAKE, "otherLife10B", 350),
            (hurt.SHAKE, "dirEPeakR100", 46),
            (hurt.SHAKE, "dirNPeakH10000", 500),
            (hurt.SHAKE, "dirNDirR100", 0),
            (hurt.SHAKE, "dirSDirR100", 40),
            (hurt.SHAKE, "dirWDirH10000", 500),
            (hurt.SHAKE, "dirNonePeakR100", 0),
            (hurt.BLUR, "fullDofShare1000", 200),
            (hurt.BLUR, "partDofFar100", 20),
            (hurt.BLUR, "lowDofNear100", 30),
            (hurt.BLUR, "floorDofFar100", 189),
            (hurt.BLUR, "aimLowDofFar100", 0),
            (hurt.BLUR, "aimLowAim", False),
            (hurt.BLUR, "aimFullDofFar100", 400),
            (hurt.BLUR, "backDofNear100", 140),
            (hurt.SPLAT, "fullStagesVisible", 1),
            (hurt.SPLAT, "partStages", 3),
            (hurt.SPLAT, "partAlpha2", 40),
            (hurt.SPLAT, "lowStagesVisible", 3),
            (hurt.SPLAT, "lowStagesVisible", 0),
            (hurt.SPLAT, "lowAlpha0", hurt.STAGE_ALPHA),
            (hurt.SPLAT, "mechAlpha2", 100),
            (hurt.SPLAT, "bioStages", 3),
            (hurt.SPLAT, "cineStagesVisible", 1),
            (hurt.SPLAT, "cineDofFar100", 20),
            (hurt.SPLAT, "healedStages", 1),
            (hurt.SPLAT, "mechSet", hurt.SET_BLOOD),
            (hurt.SPLAT, "mechPartAlpha0", 150),
            (hurt.SPLAT, "mechStages", 1),
            (hurt.SPLAT, "bioSet", hurt.SET_CRACK),
            (hurt.ARC, "eastPreArcVisible", True),
            (hurt.ARC, "eastArcVisible", False),
            (hurt.ARC, "northArcAngle", 45),
            (hurt.ARC, "westBearing100", 0),
            (hurt.ARC, "southEndArcVisible", True),
            (hurt.ARC, "noneArcVisible", True),
            (hurt.ARC, "selfArcShows", 5),
            (hurt.ARC, "keepArcVisible", False),
            (hurt.ARC, "cineArcVisible", True),
            (hurt.SCENE, "inHits", 1),
            (hurt.SCENE, "inSkips", 1),
            (hurt.SCENE, "inStagesVisible", 1),
            (hurt.SCENE, "inLife10", 7500),
            (hurt.SCENE, "outStages", 0),
        ):
            data = good_data()
            self.assertNotEqual(data[section][key], value, (section, key))
            data[section][key] = value
            self.assertNotEqual(failed(data), [], (section, key, value))

    def test_a_value_the_map_did_not_bank_fails(self) -> None:
        # Negative: frames that were never hooked up bank no engine answer.
        for section, key in (
            (hurt.SPLAT, "lowStagesVisible"),
            (hurt.ARC, "eastArcVisible"),
            (hurt.ARC, "northArcAngle"),
            (hurt.SHAKE, "midLastShare10000"),
            (hurt.BLUR, "fullDofNear100"),
        ):
            data = good_data()
            del data[section][key]
            self.assertNotEqual(failed(data), [], (section, key))


if __name__ == "__main__":
    unittest.main()
