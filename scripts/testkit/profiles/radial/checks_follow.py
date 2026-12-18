"""radial group `follow`: Follow Me (REQ-SQUAD R-SQUAD-28, operator
2026-12-17). Harness: testkit/galaxy/bullet/radial_follow.galaxy. The
followers' engine orders, targets and distances to the hero are checked;
how they move is an operator check."""

from __future__ import annotations

from testkit.checks import Checked, Checks
from testkit.profiles.bank_checks import _report

SQO_RETREAT = 3
NEAR, RETREAT, ATTACK, DEFEND = 1, 2, 3, 4  # systems/squad/squad_follow c_SQF_*
NEAR_MAX100 = 700  # leash 4 + the spot 2 + a weapon period of slack
LEFT_MIN100 = 1000  # a member that does not follow stays this far behind
SEAT_RAW = ("follow", "kind", "order", "tgt", "alive", "dead", "dist100_")
RAW = ("sends", "starts", "ends", "retreatTicks", "lastOrder", "hitByFoe", "heroOrder", "foeValid", "foeLife")
SECTIONS = (
    "f_attack_start",
    "f_attack",
    "f_attack_late",
    "f_retreat",
    "f_retreat_end",
    "f_defend_start",
    "f_defend",
    "f_walk_start",
    "f_walk_mid",
    "f_walk",
    "f_ends_start",
    "f_ends",
    "f_ends_attack",
    "f_revive_start",
    "f_revive_dead",
    "f_revive",
    "f_unsel_start",
    "f_unsel",
)


def _both(checks: Checks, s: str, key: str, want: Checked) -> None:
    for i in (0, 1):
        checks.eq(s, "", f"{key}{i}", want)


def _near(checks: Checks, s: str, seat: int) -> None:
    checks.between(s, "", f"dist100_{seat}", 0, NEAR_MAX100)


def check_follow(checks: Checks) -> None:
    for s in SECTIONS:
        checks.raw(s, "", (*RAW, *(f"{k}{i}" for k in SEAT_RAW for i in (0, 1))))
    for s in ("f_attack_start", "f_defend_start", "f_walk_start", "f_ends_start", "f_revive_start"):
        checks.eq(s, "", "starts", 1)
        _both(checks, s, "follow", True)
    _attack(checks)
    _defend(checks)
    _walk(checks)
    _ends(checks)
    _revive(checks)
    _unselected(checks)


def _attack(checks: Checks) -> None:
    s = "f_attack"
    checks.eq(s, "", "heroOrder", "attack")
    _both(checks, s, "kind", ATTACK)
    _both(checks, s, "tgt", True)
    s = "f_attack_late"
    _both(checks, s, "tgt", True)
    checks.lt(s, "", "foeLife", 2000)
    # The hero walks away from the fight: the followers stop and come along.
    s = "f_retreat"
    checks.at_least(s, "", "retreatTicks", 1)
    _both(checks, s, "kind", RETREAT)
    _both(checks, s, "order", "move")
    # Negative: none still attacks the enemy.
    _both(checks, s, "tgt", False)
    s = "f_retreat_end"
    _near(checks, s, 0)
    _near(checks, s, 1)
    _both(checks, s, "tgt", False)


def _defend(checks: Checks) -> None:
    s = "f_defend"
    checks.true(s, "", "hitByFoe")
    _both(checks, s, "tgt", True)
    for i in (0, 1):
        kind = checks.whole(s, "", f"kind{i}")
        # Defend; Attack when the hero took the same enemy as its own target.
        _report(checks, f"{s} kind{i} defend", kind in (DEFEND, ATTACK), f"kind={kind}")


def _walk(checks: Checks) -> None:
    s = "f_walk_mid"
    _both(checks, s, "kind", NEAR)
    _both(checks, s, "order", "move")
    s = "f_walk"
    _near(checks, s, 0)
    _near(checks, s, 1)
    checks.at_least(s, "", "sends", 2)
    # Negative: no fight, no attack order.
    for i in (0, 1):
        text = checks.text(s, "", f"order{i}") or ""
        _report(checks, f"{s} order{i} no attack", text != "attack", f"order={text!r}")


def _ends(checks: Checks) -> None:
    s = "f_ends"
    _both(checks, s, "follow", False)
    checks.eq(s, "", "ends", 2)
    checks.eq(s, "", "lastOrder", SQO_RETREAT)
    _both(checks, s, "order", "move")
    # Negative: after another order the hero's attack pulls no one in.
    s = "f_ends_attack"
    checks.eq(s, "", "heroOrder", "attack")
    _both(checks, s, "follow", False)
    _both(checks, s, "tgt", False)


def _revive(checks: Checks) -> None:
    s = "f_revive_dead"
    checks.true(s, "", "dead0")
    # Death keeps the seat's Follow Me.
    checks.true(s, "", "follow0")
    s = "f_revive"
    checks.raw(s, "", ("revived",))
    checks.true(s, "", "revived")
    checks.true(s, "", "alive0")
    checks.true(s, "", "follow0")
    _near(checks, s, 0)
    _near(checks, s, 1)


def _unselected(checks: Checks) -> None:
    s = "f_unsel_start"
    checks.eq(s, "", "starts", 0)
    _both(checks, s, "follow", False)
    s = "f_unsel"
    checks.eq(s, "", "starts", 1)
    checks.true(s, "", "follow0")
    _near(checks, s, 0)
    # Negative: the unselected member neither follows nor moves along.
    checks.false(s, "", "follow1")
    checks.at_least(s, "", "dist100_1", LEFT_MIN100)
