import re
import unittest

from testkit.profiles.itemprobe import host
from testkit.profiles.itemprobe.spec import GALAXY, GALAXY_FILES, GROUPS


class FakeDriver:
    """Records the host calls with the fake clock at each."""

    def __init__(self) -> None:
        self.now = 0.0
        self.calls: list[tuple[float, str]] = []

    def sleep(self, seconds: float) -> None:
        self.now += max(0.0, seconds)

    def clock(self) -> float:
        return self.now

    def focus(self) -> None:
        self.calls.append((self.now, "focus"))

    def center_point(self) -> tuple[int, int]:
        return 100, 100

    def move(self, x: int, y: int) -> None:
        self.calls.append((self.now, f"move {x} {y}"))

    def button(self, number: int, down: bool) -> None:
        self.calls.append((self.now, f"button {number} {down}"))

    def key_down(self, key: str) -> None:
        # The real driver waits 80 ms after each edge.
        self.calls.append((self.now, f"down {key}"))
        self.now += 0.08

    def key_up(self, key: str) -> None:
        self.calls.append((self.now, f"up {key}"))
        self.now += 0.08


class ItemProbeHostTest(unittest.TestCase):
    def test_phases_match_the_harness(self) -> None:
        text = (GALAXY / "probe" / "itemprobe.galaxy").read_text(encoding="utf-8")
        phase = re.search(r"c_IP_PHASE = ([\d.]+);", text)
        key_phase = re.search(r"c_IP_KEYPHASE = ([\d.]+);", text)
        assert phase is not None
        assert key_phase is not None
        self.assertEqual(float(phase.group(1)), host.MODEL_PHASE_S)
        self.assertEqual(float(key_phase.group(1)), host.KEY_PHASE_S)

    def test_each_model_drag_falls_in_its_phase_and_releases(self) -> None:
        driver = FakeDriver()
        host.model(driver, driver.sleep, driver.clock)
        downs = [t for t, call in driver.calls if call == "button 1 True"]
        ups = [t for t, call in driver.calls if call == "button 1 False"]
        self.assertEqual(len(downs), 2)
        self.assertEqual(len(ups), 2)
        for index, (down, up) in enumerate(zip(downs, ups, strict=True)):
            start = index * host.MODEL_PHASE_S
            self.assertGreater(down, start + 1.0)
            self.assertLess(up, start + host.MODEL_PHASE_S - 3.0)

    def test_one_key_per_phase_with_shift_only_in_the_third(self) -> None:
        driver = FakeDriver()
        host.keys(driver, driver.sleep, driver.clock)
        presses = [t for t, call in driver.calls if call == "down 1"]
        shifts = [t for t, call in driver.calls if call == "down Shift_L"]
        self.assertEqual(len(presses), 4)
        for index, at in enumerate(presses):
            start = index * host.KEY_PHASE_S
            self.assertGreater(at, start + 1.0)
            self.assertLess(at, start + host.KEY_PHASE_S - 1.5)
        self.assertEqual(len(shifts), 1)
        self.assertGreater(shifts[0], 2 * host.KEY_PHASE_S)
        self.assertLess(shifts[0], 3 * host.KEY_PHASE_S)
        ups = [call for _, call in driver.calls if call.startswith("up ")]
        self.assertEqual(len(ups), 5)

    def test_groups_and_sources(self) -> None:
        self.assertEqual(GROUPS, ("catalog", "target", "model", "keys"))
        for name in GALAXY_FILES:
            self.assertTrue((GALAXY / f"{name}.galaxy").is_file(), name)


if __name__ == "__main__":
    unittest.main()
