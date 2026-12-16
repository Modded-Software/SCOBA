"""Host tests for scripts/input_gate_check.py (SPEC-ROSTER 3.4)."""

from __future__ import annotations

import unittest

import input_gate_check
from project_root import project_root

APP = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app"


def source() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(APP.rglob("*.galaxy")))


class InputGateTest(unittest.TestCase):
    def test_source_gated(self) -> None:
        self.assertEqual(input_gate_check.gated(source()), [])

    def test_missing_gate_fails(self) -> None:
        text = source().replace("    if (gf_InputHeld(EventPlayer())) {\n        return true;\n    }\n", "", 1)
        self.assertTrue(input_gate_check.gated(text))

    def test_walk_without_scene_gate_fails(self) -> None:
        """Negative: the move tick with no gate at all fails."""
        text = source().replace("if (gf_InputMoveHeld(lv_player)) {\n            continue;\n        }\n", "", 1)
        self.assertIn("input gate: gt_AimMoveTick_Func does not check gf_InputHeld", input_gate_check.gated(text))

    def test_move_gate_only_for_walk_triggers(self) -> None:
        """Negative: a trigger outside the walk may not use the walk's gate."""
        text = source()
        jump = input_gate_check._body(text, "gt_JumpKey")
        self.assertIsNotNone(jump)
        assert jump is not None
        self.assertIn("gf_InputHeld(", jump)
        swapped = text.replace(jump, jump.replace("gf_InputHeld(", "gf_InputMoveHeld("), 1)
        self.assertIn("input gate: gt_JumpKey_Func does not check gf_InputHeld", input_gate_check.gated(swapped))

    def test_disable_fails(self) -> None:
        self.assertTrue(input_gate_check.gated(source() + "\nvoid x () { TriggerEnable(gt_JumpKey, false); }\n"))


if __name__ == "__main__":
    unittest.main()
