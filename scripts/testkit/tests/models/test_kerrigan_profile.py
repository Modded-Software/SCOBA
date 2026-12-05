"""Host tests for the combat profile's Kerrigan checks: psi probe, weapons, talons and breath (combat_kerrigan)."""

from __future__ import annotations

import unittest

from pydantic import BaseModel, ConfigDict

from testkit.bank import BankData, BankSection
from testkit.checks import Checks
from testkit.profiles.combat_parts import combat_kerrigan

PSI = "QueenOfBladesPsiBlast"


def weapon_rows(
    talons: tuple[int, int] = (4, 4),
    psi: tuple[int, int] = (0, 3),
    third: str = "RazorTalonsAuto",
    count: int = 3,
    nova: bool = False,
) -> BankData:
    rows: BankSection = {}
    for tag, shots, cuts in zip(("w0", "w1"), psi, talons, strict=True):
        rows.update(
            {
                tag + "Type": "KerriganSCOBA",
                tag + "Weapons": count,
                tag + "Weapon1": PSI,
                tag + "Weapon2": PSI + "Auto",
                tag + "Weapon3": third,
                tag + "MinRange1000": 0,
                tag + "Nova": nova,
                tag + "PsiFx": shots,
                tag + "TalonsFx": cuts,
            }
        )
    return {"s": rows}


def swing_rows(**change: BankSection) -> BankData:
    """Every swing section healthy; `change` maps section to changed keys."""
    data: BankData = {}
    for section, (hit, missed, swings, kerrigan) in combat_kerrigan.SWING_CASES.items():
        tps, aim = combat_kerrigan.SWING_MODES.get(section, (True, False))
        row: BankSection = {
            "tps": tps,
            "aim": aim,
            "heroType": "KerriganSCOBA" if kerrigan else "ToshSCOBA",
            "swings": swings,
            "damages": 2 * len(hit),
            "cd0Ms": 0,
            "cd1Ms": 1000,
            "animState": 5,
            "attackState": 5,
            "weapons": 3,
            "clipLenMs": 2000,
            "pitchStep": 0,
            "rate100": 266,
            "holdMs": 750,
            "clipRemMs": 1700,
            "clipRem2Ms": 700,
            "clipAtMs": 1000,
            "clipAt2Ms": 1500,
        }
        for i in hit:
            row.update({f"life0_{i}": 500, f"life1_{i}": 450, f"angle_{i}": 22 - 45 * (i % 2)})
        for i in missed:
            row.update(
                {
                    f"life0_{i}": 500,
                    f"life1_{i}": 500,
                    f"angle_{i}": 0 if section in combat_kerrigan.SWING_REACH_CASES else 180,
                }
            )
        row.update(change.get(section, {}))
        data[section] = row
    return data


def breath_rows(shift: int = 0, tosh_syncs: int = 0, still_sync: int = 0) -> BankData:
    """`shift`: ms the engine's clip is off the game clock."""
    rows: BankSection = {"type": "KerriganSCOBA", "t0AimUpper": True}
    plan = {
        "tpre": (0, 0, 0, 0),
        "t0": (1, 1, 40, 500),
        "t1": (9, 9, 20, 1800),
        "t2": (20, 20, 60, 3100),
        "t3": (20 + still_sync, 20, 60, 100),
    }
    for tag, (syncs, sends, step, clock) in plan.items():
        rows.update(
            {
                tag + "Syncs": syncs,
                tag + "Sends": sends,
                tag + "Step": step,
                tag + "PhaseMs": clock,
                tag + "ClockMs": clock,
                tag + "LenMs": 4000,
                tag + "RemMs": (4000 - clock - shift) % 4000,
            }
        )
    tosh: BankSection = {"type": "ToshSCOBA", "tpreSends": 0, "t2Sends": 12, "tpreSyncs": 0, "t3Syncs": tosh_syncs}
    return {"breath_kerrigan": rows, "breath_tosh": tosh}


class PsiProbe(BaseModel):
    """The psi probe sections' values; the defaults are a healthy run. A
    changed field breaks every section."""

    model_config = ConfigDict(frozen=True)

    far: int | None = None
    damages: int = 1
    loss: int = 25
    missile_loops: int = 5
    hits: str = "25.0:PsiBlastDamage:KerriganSCOBA "
    nova: bool = False
    location: str = "TargetUnit"
    direct_launches: int = 0
    missile_actor: bool = True


PSI_SECTIONS = (
    ("psi_fx_02", 200),
    ("psi_fx_03", 300),
    ("psi_fx_035", 350),
    ("psi_fx_04", 400),
    ("psi_fx_08", 800),
    ("psi_order_04", 400),
    ("psi_order_08", 800),
    ("psi_fx_proxy", 600),
    ("psi_aim", 900),
)


def psi_section(section: str, dist: int, probe: PsiProbe) -> BankSection:
    proxy = section in combat_kerrigan.PSI_PROXY
    row: BankSection = {
        "missileActorValid": probe.missile_actor,
        "attackActorValid": True,
        "missileModelValid": True,
        "impactModelValid": True,
        "heroType": "KerriganSCOBA",
        "lmImpactLocation": probe.location,
        "novaExists": probe.nova,
        "hits": probe.hits,
        "targetDist100": dist,
        "targetZ100": 200 if proxy else 0,
        "launches": 1,
        "missileLoops": probe.missile_loops,
        "missileFar100": dist - 40 if probe.far is None else probe.far,
        "missilesMade": 1,
        "missileLastLoop": 6,
        "damages": probe.damages,
        "damageOnTarget": probe.damages > 0,
        "damageDelayMs": 400,
        "damageFromHero100": dist - 20,
        "talons0": 0,
        "talons1": 0,
        "life0": 1000 if proxy else 500,
        "life1": 1000 if proxy else 500 - probe.loss,
        "loop00": "1 d30 z80 a1 fx1 dmg0",
    }
    # With no damage the probe writes no distance from the target.
    if probe.damages:
        row["damageFromTarget100"] = 20
    return row


def psi_rows(probe: PsiProbe) -> BankData:
    """Every probe section from `probe`: healthy for PsiProbe(), else broken in each section."""
    data: BankData = {section: psi_section(section, dist, probe) for section, dist in PSI_SECTIONS}
    data["psi_direct_04"] = {
        "damages": probe.damages,
        "damageOnTarget": probe.damages > 0,
        "launches": probe.direct_launches,
        "missileLoops": 0,
        "life0": 500,
        "life1": 500 - probe.loss,
    }
    return data


class KerriganProfileTest(unittest.TestCase):
    def test_psi_probe_healthy_passes(self) -> None:
        checks = Checks(psi_rows(PsiProbe()))
        combat_kerrigan.check_psi_probe(checks)
        self.assertEqual(checks.failures, 0)

    def test_psi_probe_missile_that_stays_at_the_hero_fails(self) -> None:
        checks = Checks(psi_rows(PsiProbe(far=20)))
        combat_kerrigan.check_psi_probe(checks)
        self.assertGreater(checks.failures, 0)

    def test_psi_probe_no_missile_fails(self) -> None:
        checks = Checks(psi_rows(PsiProbe(missile_loops=0)))
        combat_kerrigan.check_psi_probe(checks)
        self.assertGreater(checks.failures, 0)

    def test_psi_probe_nova_damage_fails(self) -> None:
        checks = Checks(psi_rows(PsiProbe(hits="20.0:PoisonNovaDirectDamage:KerriganSCOBA ")))
        combat_kerrigan.check_psi_probe(checks)
        self.assertEqual(checks.failures, len(combat_kerrigan.PSI_ENEMY + combat_kerrigan.PSI_PROXY))

    def test_psi_probe_a_nova_ability_fails(self) -> None:
        checks = Checks(psi_rows(PsiProbe(nova=True)))
        combat_kerrigan.check_psi_probe(checks)
        self.assertEqual(checks.failures, len(combat_kerrigan.PSI_ENEMY + combat_kerrigan.PSI_PROXY))

    def test_psi_probe_a_point_impact_fails(self) -> None:
        checks = Checks(psi_rows(PsiProbe(location="TargetUnitOrPoint")))
        combat_kerrigan.check_psi_probe(checks)
        self.assertEqual(checks.failures, len(combat_kerrigan.PSI_ENEMY + combat_kerrigan.PSI_PROXY))

    def test_psi_probe_a_missing_missile_actor_fails(self) -> None:
        checks = Checks(psi_rows(PsiProbe(missile_actor=False)))
        combat_kerrigan.check_psi_probe(checks)
        self.assertEqual(checks.failures, 1)

    def test_psi_probe_direct_damage_that_launches_fails(self) -> None:
        checks = Checks(psi_rows(PsiProbe(direct_launches=1)))
        combat_kerrigan.check_psi_probe(checks)
        self.assertEqual(checks.failures, 1)

    def test_psi_probe_no_damage_fails(self) -> None:
        checks = Checks(psi_rows(PsiProbe(damages=0, loss=0)))
        combat_kerrigan.check_psi_probe(checks)
        self.assertGreater(checks.failures, 0)

    def test_single_weapons_pass(self) -> None:
        checks = Checks(weapon_rows())
        combat_kerrigan.check_weapons(checks, "s", 3)
        self.assertEqual(checks.failures, 0)

    def test_auto_with_talons_passes(self) -> None:
        checks = Checks(weapon_rows(talons=(4, 6), psi=(0, 0)))
        combat_kerrigan.check_weapons(checks, "s", 0, auto=True)
        self.assertEqual(checks.failures, 0)

    def test_auto_without_talons_fails(self) -> None:
        checks = Checks(weapon_rows(psi=(0, 2)))
        combat_kerrigan.check_weapons(checks, "s", 0, auto=True)
        self.assertEqual(checks.failures, 1)

    def test_the_stock_talons_weapon_fails(self) -> None:
        checks = Checks(weapon_rows(third="RazorTalons", count=4))
        combat_kerrigan.check_weapons(checks, "s", 3)
        self.assertEqual(checks.failures, 4)

    def test_swings_healthy_pass(self) -> None:
        checks = Checks(swing_rows())
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 0)

    def test_a_hit_behind_her_fails(self) -> None:
        checks = Checks(swing_rows(talons_back={"damages": 2, "life1_0": 450}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 2)

    def test_a_hit_beside_her_fails(self) -> None:
        checks = Checks(swing_rows(talons_side={"damages": 2, "life1_1": 450}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 2)

    def test_no_swing_without_a_target_fails(self) -> None:
        checks = Checks(swing_rows(talons_empty={"swings": 0, "cd1Ms": 0}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 2)

    def test_a_swing_inside_the_cooldown_fails(self) -> None:
        checks = Checks(swing_rows(talons_cd={"swings": 2, "damages": 4, "life1_0": 400}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 3)

    def test_the_old_swing_speed_fails(self) -> None:
        checks = Checks(swing_rows(talons_front={"rate100": 133, "holdMs": 1500, "clipRem2Ms": 1200}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 3)

    def test_the_old_cooldown_fails(self) -> None:
        checks = Checks(swing_rows(talons_front={"cd1Ms": 1500}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 1)

    def test_a_swing_while_aiming_fails(self) -> None:
        checks = Checks(swing_rows(talons_click_aim={"swings": 1}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 1)

    def test_a_swing_in_pnc_fails(self) -> None:
        checks = Checks(swing_rows(talons_click_pnc={"swings": 1, "damages": 2, "life1_0": 450}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 3)

    def test_a_swing_on_tosh_fails(self) -> None:
        checks = Checks(swing_rows(talons_tosh={"swings": 1}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 1)

    def test_the_default_attack_clip_fails(self) -> None:
        checks = Checks(swing_rows(talons_front={"clipLenMs": 1000}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 1)

    def test_the_cast_pose_over_the_swing_fails(self) -> None:
        checks = Checks(swing_rows(talons_front={"pitchStep": 40}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 1)

    def test_an_enemy_moved_into_the_arc_fails(self) -> None:
        checks = Checks(swing_rows(talons_side={"angle_0": 30}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 1)

    def test_one_hit_instead_of_two_fails(self) -> None:
        checks = Checks(swing_rows(talons_front={"damages": 1, "life1_0": 475}))
        combat_kerrigan.check_talons(checks)
        self.assertEqual(checks.failures, 2)

    def test_a_nova_ability_on_the_unit_fails(self) -> None:
        checks = Checks(weapon_rows(nova=True))
        combat_kerrigan.check_weapons(checks, "s", 3)
        self.assertEqual(checks.failures, 2)

    def test_a_talons_effect_in_single_fails(self) -> None:
        checks = Checks(weapon_rows(talons=(4, 5)))
        combat_kerrigan.check_weapons(checks, "s", 3)
        self.assertEqual(checks.failures, 1)

    def test_too_few_psi_blast_effects_fail(self) -> None:
        checks = Checks(weapon_rows(psi=(0, 2)))
        combat_kerrigan.check_weapons(checks, "s", 3)
        self.assertGreater(checks.failures, 0)

    def test_breath_in_step_passes(self) -> None:
        checks = Checks(breath_rows())
        combat_kerrigan.check_breath(checks)
        self.assertEqual(checks.failures, 0)

    def test_breath_restarted_by_a_pitch_step_fails(self) -> None:
        checks = Checks(breath_rows(shift=1500))
        combat_kerrigan.check_breath(checks)
        self.assertGreater(checks.failures, 0)

    def test_a_sync_on_tosh_fails(self) -> None:
        checks = Checks(breath_rows(tosh_syncs=3))
        combat_kerrigan.check_breath(checks)
        self.assertGreater(checks.failures, 0)

    def test_a_sync_under_a_still_camera_fails(self) -> None:
        checks = Checks(breath_rows(still_sync=1))
        combat_kerrigan.check_breath(checks)
        self.assertGreater(checks.failures, 0)


if __name__ == "__main__":
    unittest.main()
