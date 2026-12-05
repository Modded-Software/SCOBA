import contextlib
import io
import re
import unittest

from project_root import project_root
from testkit.bank import BankSection
from testkit.checks import Checks
from testkit.profiles.pncprobe.check import GROUP_REPORTS
from testkit.profiles.pncprobe.ray import MEDIC_FAR, check_point
from testkit.profiles.pncprobe.shots import _delta
from testkit.profiles.pncprobe.spec import GALAXY, GALAXY_FILES, GROUPS

ROOT = project_root()


def point_failures(medic_dist: float | str | bool) -> int:
    """Failures of the point check on a run with no sweep rows and this Medic distance."""
    raw: BankSection = {"centred": True, "leftCount": 0, "medicSeen": True, "medicDist": medic_dist}
    checks = Checks({"hover": raw})
    with contextlib.redirect_stdout(io.StringIO()):
        check_point(raw, checks)
    return checks.failures


class PncProbeReportTest(unittest.TestCase):
    def test_delta_is_the_change_of_a_number(self) -> None:
        self.assertEqual(_delta({"t0000Shots": 2, "tendShots": 5}, "t0000", "tend", "Shots"), 3)

    def test_delta_without_a_value_is_none(self) -> None:
        self.assertIsNone(_delta({"tendShots": 5}, "t0000", "tend", "Shots"))

    def test_delta_of_text_is_none(self) -> None:
        # Negative case: a text value is not subtracted.
        self.assertIsNone(_delta({"t0000Shots": "2", "tendShots": 5}, "t0000", "tend", "Shots"))

    def test_medic_far_away_passes_its_check(self) -> None:
        self.assertEqual(point_failures(MEDIC_FAR + 10) + 1, point_failures(MEDIC_FAR - 1))

    def test_medic_distance_as_text_fails(self) -> None:
        # Negative case: only a number counts as the distance.
        self.assertEqual(point_failures(str(MEDIC_FAR + 10)), point_failures(MEDIC_FAR - 1))

    def test_medic_distance_as_flag_fails(self) -> None:
        self.assertEqual(point_failures(True), point_failures(MEDIC_FAR - 1))


class PncProbeGroupsTest(unittest.TestCase):
    def test_every_checked_group_has_a_report(self) -> None:
        # picklog runs for manual play and is never checked.
        self.assertEqual(set(GROUP_REPORTS), (set(GROUPS) - {"picklog"}) | {"all"})

    def test_galaxy_dispatch_names_the_same_groups(self) -> None:
        text = (GALAXY / "pncprobe.galaxy").read_text(encoding="utf-8")
        dispatched = set(re.findall(r'gv_dbgGroup == "(\w+)"', text))
        self.assertEqual(dispatched, set(GROUPS))

    def test_galaxy_sources_exist_and_dispatch_is_last(self) -> None:
        for name in GALAXY_FILES:
            self.assertTrue((GALAXY / f"{name}.galaxy").is_file(), name)
        self.assertEqual(GALAXY_FILES[-1], "pncprobe")

    def test_removed_probes_stay_removed(self) -> None:
        # Negative case: the unused probes deleted in the refactor are not back.
        text = "".join((GALAXY / f"{name}.galaxy").read_text(encoding="utf-8") for name in GALAXY_FILES)
        for name in (
            "gf_ProbeEnd",
            "gf_ProbeMoveFire",
            "gf_ProbeToSingle",
            "gf_ProbeLateEnd",
            "gf_ProbeButton",
            "gf_ProbeTail",
            "gf_ProbeFirstShot",
        ):
            self.assertNotIn(name, text)


if __name__ == "__main__":
    unittest.main()
