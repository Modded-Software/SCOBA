"""Build checks of the source-clip jump (jumpanim.donor, REQ-JUMP R-JUMP-23).

Reads the built hero model and the map script: clip set and lengths, lower
bones only, the body rise removed, the cut at the ground, the End seam, and
the walk cycle constant of the script."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from pathlib import Path

from animation_tokens import normalized_animation_name
from character_anim_m3 import SEQUENCE_ONCE, Fail
from heroanim.rig import HEROES, HeroRig
from jumpanim.bake import END, JUMP_BASES, JUMP_PHASES, STAND_BASE, JumpBase, JumpClip, baked_name, base_time, clip_plan
from jumpanim.donor import DONOR_HEROES, DonorJump, body_height, cut_ms, lowest_foot
from jumpanim.kin import bone_world, clip_pose, group_clip
from vendor.m3addon import m3
from walkanim.strafe import subtree

# Body height in a jump clip vs the range of the stand and walk it is built
# on (model units; the source clip itself rises 0.85).
BODY_TOLERANCE = 0.01
# Lowest foot at the cut vs its first frame height.
CUT_TOLERANCE = 0.005
# Feet at the end of End vs the base clip it hands back to.
SEAM_TOLERANCE = 0.01
# The script's walk cycle vs the model's (s): one key at 30 fps rounds.
CYCLE_TOLERANCE = 0.0015
STEP_MS = 33  # the body is read every this many ms
CYCLE_RE = re.compile(r"const fixed c_JUMP_GAIT_CYCLE_(\w+) = ([0-9.]+);")


class DonorModel:
    """A built hero model with source-clip jump legs, and how its failures
    are reported."""

    def __init__(self, models: Mapping[Path, m3.MODL], key: str, fail: Fail) -> None:
        self.rig: HeroRig = HEROES[key]
        self.donor: DonorJump = DONOR_HEROES[key]
        self.model = models[self.rig.target]
        self.label = self.rig.target.name
        self.fail = fail
        model = self.model
        self.groups = {
            normalized_animation_name(group.name or ""): group for group in model.sequenceTransformationGroups
        }
        self.sequences = {sequence.name: sequence for sequence in model.sequences}
        self.forbidden = set(subtree(model, self.rig.upper_roots))
        self.owner: dict[int, str] = {}
        for bone in model.bones:
            for anim_id in (bone.location.header.animId, bone.rotation.header.animId, bone.scale.header.animId):
                self.owner[anim_id] = str(bone.name)

    def body_range(self, group: str) -> tuple[float, float]:
        _, start, end, _ = group_clip(self.model, group)
        heights = [
            body_height(self.model, self.donor, clip_pose(self.model, group, ms))
            for ms in range(0, end - start + 1, STEP_MS)
        ]
        return min(heights), max(heights)

    def base_range(self) -> tuple[float, float]:
        """The body height range of the stand and walk the clips are built on."""
        low, high = math.inf, -math.inf
        for base in JUMP_BASES:
            a, b = self.body_range(base.group)
            low, high = min(low, a), max(high, b)
        return low, high

    def check_clip(self, phase: JumpClip, base: JumpBase, stride: int | None, base_range: tuple[float, float]) -> float:
        """One jump clip: there, as long as its phase, loops as the phase
        does, lower bones only, body in the base range. Returns the body's
        largest step out of the range."""
        label, name = self.label, baked_name(phase, base, stride)
        group = self.groups.get(normalized_animation_name(name))
        if group is None:
            self.fail(f"{label} missing jump group {name!r}")
            return 0.0
        sequence = self.sequences[group.name]
        length = sequence.animEndInMS - sequence.animStartInMS
        if length != phase.length_ms:
            self.fail(f"{label} {name} is {length} ms, want {phase.length_ms}")
        if bool(sequence.flags & SEQUENCE_ONCE) == phase.looping:
            self.fail(f"{label} {name} looping flag differs from the phase")
        stc = self.model.sequenceTransformationCollections[group.stcIndices[0]]
        bad = sorted({self.owner.get(anim_id, "?") for anim_id in stc.animIds} & self.forbidden)
        if bad:
            self.fail(f"{label} {name} animates upper-body bones: {bad}")
        low, high = base_range
        worst = 0.0
        for ms in range(0, phase.length_ms + 1, STEP_MS):
            height = body_height(self.model, self.donor, clip_pose(self.model, name, ms))
            gap = max(0.0, low - height, height - high)
            worst = max(worst, gap)
            if gap > BODY_TOLERANCE:
                self.fail(
                    f"{label} {name} at {ms} ms: body at {height:.3f}, outside the base range {low:.3f}..{high:.3f}"
                )
        return worst

    def seam_gap(self, base: JumpBase, stride: int | None) -> float:
        """How far the feet end from the base clip the End hands back to."""
        model, feet = self.model, self.donor.feet
        name = baked_name(END, base, stride)
        _, start, end, _ = group_clip(model, base.group)
        want = bone_world(
            model, clip_pose(model, base.group, base_time(END, base, stride, END.length_ms, end - start)), feet
        )
        got = bone_world(model, clip_pose(model, name, END.length_ms), feet)
        gap = max(math.dist(want[foot][0], got[foot][0]) for foot in feet)
        if gap > SEAM_TOLERANCE:
            self.fail(f"{self.label} {name}: feet end {gap:.4f} from {base.group}")
        return gap

    def check_seams(self) -> float:
        seam = 0.0
        for base in JUMP_BASES:
            strides: tuple[int | None, ...] = (0, 1) if base.walk else (None,)
            for stride in strides:
                seam = max(seam, self.seam_gap(base, stride))
        return seam

    def check_cycle(self, galaxy: str, key: str) -> int:
        """The script's walk cycle is the model's. Returns the model's (ms)."""
        cycles = {name.lower(): float(value) for name, value in CYCLE_RE.findall(galaxy)}
        _, start, end, _ = group_clip(self.model, JUMP_BASES[1].group)
        if abs(cycles.get(key, -1.0) - (end - start) / 1000.0) > CYCLE_TOLERANCE:
            self.fail(f"c_JUMP_GAIT_CYCLE_{key.upper()} {cycles.get(key)} differs from the walk cycle {end - start} ms")
        return end - start


def check_hero(models: Mapping[Path, m3.MODL], galaxy: str, key: str, fail: Fail) -> list[str]:
    hero = DonorModel(models, key, fail)
    model, donor, label = hero.model, hero.donor, hero.label
    for phase in JUMP_PHASES:
        if normalized_animation_name(phase.name + " Leg") in hero.groups:
            fail(f"{label} has the unmixed jump clip {phase.name} Leg")
    low, high = hero.base_range()
    worst = max(hero.check_clip(phase, base, stride, (low, high)) for phase, base, stride in clip_plan())
    # Negative: the source clip itself leaves that range (the check can fail).
    _, src_high = hero.body_range(donor.source)
    if src_high - high <= BODY_TOLERANCE:
        fail(f"{label} {donor.source} does not rise above the base range: the body check proves nothing")
    cut = cut_ms(model, donor)
    ground = lowest_foot(model, donor.source, 0, donor.feet)
    at_cut = lowest_foot(model, donor.source, cut, donor.feet)
    if abs(at_cut - ground) > CUT_TOLERANCE:
        fail(f"{label} {donor.source} cut at {cut} ms: lowest foot {at_cut:.4f}, ground {ground:.4f}")
    seam = hero.check_seams()
    cycle = hero.check_cycle(galaxy, key)
    return [
        f"{label}: {len(clip_plan())} clips from {donor.source} 0-{cut} ms "
        f"(lowest foot {at_cut:.4f}, ground {ground:.4f})",
        f"{label}: body off the base range max {worst:.4f}/{BODY_TOLERANCE}; "
        f"source rises to {src_high:.3f} (base {low:.3f}..{high:.3f})",
        f"{label}: End seams max {seam:.4f}/{SEAM_TOLERANCE}, walk cycle {cycle} ms, stand base {STAND_BASE.group}",
    ]


def check_donors(models: Mapping[Path, m3.MODL], galaxy: str, fail: Fail) -> list[str]:
    out: list[str] = []
    for key in DONOR_HEROES:
        out.extend(check_hero(models, galaxy, key, fail))
    return out
