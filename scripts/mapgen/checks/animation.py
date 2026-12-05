"""Build check: the animation clip names of the hero models.

Every clip the map script asks for has a valid name and is in each made
hero model. Each model has the native groups, the upper-body groups and one
head look clip per step, and its aim clips leave the pitch bone alone.
"""

from __future__ import annotations

import re
from pathlib import Path

from animation_tokens import normalized_animation_name, validate_animation_name
from heroanim.rig import HEROES
from vendor.m3addon import m3

from .report import fail

GENERATED_MODELS = [rig.target for rig in HEROES.values()]

NATIVE_GROUPS = (
    "Attack",
    "Spell",
    "Stand Work",
    "Stand",
    "Walk",
    "Stand Left",
    "Stand Right",
)

UPPER_GROUPS = (
    "Attack Arm Alternate",
    "Spell Arm Alternate",
    "Attack Arm Alternate 01",
    "Spell Arm Alternate 01",
)

# The upper body never turns by a clip of its own.
BANNED_GROUPS = ("Turn Left", "Turn Right")

# The aim clips: the pitch bone must not be keyed in them.
AIM_GROUPS = ("Attack Arm Alternate 01", "Spell Arm Alternate 01")
AIM_ATTACK_PITCH = {rig.target: rig.pitch_bones[0] for rig in HEROES.values()}

# The engine has two digits for a clip number.
HEAD_CLIP_LIMIT = 99

ANIM_CONFIG_RE = re.compile(r'gf_AnimConfig(?:Upper|Lower)\([^,]+,[^,]+,\s*"([^"]+)"')
HERO_CONFIG_RE = re.compile(r'gf_AnimConfig(?:Upper|Lower)\((c_ANIM_HERO_TOSH|c_ANIM_HERO_KERRIGAN),[^,]+,\s*"([^"]+)"')


def normalized(name: str | None, where: str = "") -> str:
    if name is None:
        fail(f"{where}a clip without a name")
    try:
        return normalized_animation_name(name)
    except ValueError as exc:
        fail(f"{where}{exc}")


def check_config_name(clip: str) -> None:
    try:
        validate_animation_name(clip)
    except ValueError as exc:
        fail(str(exc))


def check_config_names(text: str) -> None:
    for clip in ANIM_CONFIG_RE.findall(text):
        check_config_name(clip)


def script_int(text: str, constant: str) -> int:
    match = re.search(rf"{constant} = (\d+);", text)
    if match is None:
        fail(f"scripts missing the constant {constant}")
    return int(match.group(1))


def head_steps(text: str) -> int:
    """Head look clips (R-TPS-13, 16): one per pitch x yaw step the script can ask for."""
    return script_int(text, "c_ANIM_HEAD_STEPS") * script_int(text, "c_ANIM_HEAD_YAW_STEPS")


def model_groups(relative: Path, model: m3.MODL) -> set[str]:
    return {normalized(group.name, f"{relative}: ") for group in model.sequenceTransformationGroups}


def check_group_sets(relative: Path, groups: set[str]) -> None:
    for name in NATIVE_GROUPS:
        if normalized_animation_name(name) not in groups:
            fail(f"{relative} missing native animation group {name!r}")
    for name in UPPER_GROUPS:
        if normalized_animation_name(name) not in groups:
            fail(f"{relative} missing upper animation group {name!r}")
    for name in BANNED_GROUPS:
        if normalized_animation_name(name) in groups:
            fail(f"{relative} has upper turn group {name!r}")


def check_head_groups(relative: Path, groups: set[str], steps: int) -> None:
    for step in range(1, steps + 1):
        if normalized_animation_name(f"Ready Cover {step:02d}") not in groups:
            fail(f"{relative} missing head tilt group Ready Cover {step:02d}")
    if steps < HEAD_CLIP_LIMIT and normalized_animation_name(f"Ready Cover {steps + 1:02d}") in groups:
        fail(f"{relative} has more head tilt groups than c_ANIM_HEAD_STEPS")


def check_pitch_root(relative: Path, model: m3.MODL) -> None:
    """The aim clips do not key the pitch bone: the script pitches it."""
    pitch_bone = AIM_ATTACK_PITCH.get(relative)
    if pitch_bone is None:
        return
    pitch_ids: set[int] = set()
    for bone in model.bones:
        if bone.name == pitch_bone:
            pitch_ids.update((bone.location.header.animId, bone.rotation.header.animId, bone.scale.header.animId))
    for aim_group in AIM_GROUPS:
        group = next(
            candidate
            for candidate in model.sequenceTransformationGroups
            if normalized(candidate.name, f"{relative}: ") == normalized_animation_name(aim_group)
        )
        stc = model.sequenceTransformationCollections[group.stcIndices[0]]
        if pitch_ids & set(stc.animIds):
            fail(f"{relative} {aim_group} contains pitch root {pitch_bone}")


def check_hero_clips(text: str, groups_of: list[set[str]]) -> None:
    for profile, clip in HERO_CONFIG_RE.findall(text):
        name = normalized(clip)
        for relative, groups in zip(GENERATED_MODELS, groups_of, strict=True):
            if name not in groups:
                fail(f"{profile} clip {clip!r} missing from {relative}")


def check_animation_names(map_dir: Path, text: str) -> None:
    """`text`: the whole map script (report.galaxy_text)."""
    check_config_names(text)
    groups_of: list[set[str]] = []
    for relative in GENERATED_MODELS:
        path = map_dir / relative
        if not path.is_file():
            fail(f"missing generated model: {relative}")
        model = m3.loadModel(str(path))
        groups = model_groups(relative, model)
        check_group_sets(relative, groups)
        check_head_groups(relative, groups, head_steps(text))
        check_pitch_root(relative, model)
        groups_of.append(groups)
    check_hero_clips(text, groups_of)
