"""Pod Birth profile (SPEC-HERO-DROP 3).

Proves from engine reads that the pod model plays Birth and that the map's
camera runs on the clip time the engine reports. The clip is read as the
split-body probe does: AnimLengthQueryByName on the pod's main actor, slot
"Default"; length, remaining, clip time = length - remaining. How the pod
looks is an operator check.
"""

from __future__ import annotations

import itertools
import math
from pathlib import Path

from pydantic import BaseModel, ConfigDict

import workpaths
from hitvolumes import pod_birth
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .bank_checks import _report
from .herodrop_parts.herodrop_zoom import ARM_MAX_MS, ZOOM_LENGTH
from .herodrop_parts.herodrop_zoom import CAM_DISTANCE as CAM_ARM
from .podbirth_dof import check_dof
from .registry import PROFILE_BANKS, profile_output

type Point = tuple[float, float, float]

ROOT = project_root()
LOOP_MS = 62
BIRTH_MS = pod_birth.LENGTH_MS
LEN_TOL_MS = 50  # the map's c_DROP_CLIP_LEN_TOL
# Clip time against script time: one loop of read order either way.
SYNC_TOL_MS = 2 * LOOP_MS
ROOT_TOL_100 = 100  # camera on the root, XY and height, world x100
# Each engine clip read (AnimLengthQueryWait) waits into a later loop, so a
# harness row is 2 to 3 loops apart (podbirth/20261117-105617: 187 ms with
# two reads per row, 125 ms with one). Coverage is checked, not row counts.
MAX_GAP_MS = 4 * LOOP_MS
MIN_ROWS = 10  # a traced clip or fall
NONE_ROWS = 4  # the pod with no play call
MIN_READS = 20  # map Birth reads over one drop
RAY_TOL = 1.5  # cells from the look ray to the Birth root
ARM_JUMP = 0.5  # cells: the arm grows by more than this = a jump back out
BACK_TOL = 0.2  # cells: the target steps back along the yaw by more than this
LEG_SPLIT_MS = 1600  # the Birth clip's mid key: two linear legs
SPEED_SPREAD = 1.35  # fastest step against slowest on one leg
MIN_STEPS = 2  # steps on a leg to compare speeds
ARM_TOL = 6.0  # cells: the first fall arm against the root ray
FACING_TOL = 1.0  # degrees
YAW_APART = 10.0  # degrees: the yaw before the drop stands off the drop yaw
CAM_ANGLE_TOL = 2.0  # degrees: engine yaw and pitch along the pod's line
MISS_GAP = 10.0  # cells: a plain arm-20 camera misses the pod start
UNIT_GROUND_TOL_100 = 5  # the pod unit's height off the ground, x100


class DropRow(BaseModel):
    """One loop of the pb_drop trace: clip, map reads, camera and pod unit."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    ms: int
    length: int
    rem: int
    map_t: int
    reads: int
    misses: int
    cam_h: int
    cx: int
    cy: int
    pod_h: int
    yaw: float
    pitch: float
    dist: float

    @property
    def clip(self) -> int:
        """Engine clip time: length - remaining."""
        return self.length - self.rem

    @classmethod
    def parse(cls, item: str) -> DropRow:
        ms, raw, map_t, counts, cam_h, cam_xy, pod_h, yp = item.split(":")
        length, rem = _lenrem(raw)
        reads, misses = (int(v) for v in counts.split("/"))
        cx, cy = (int(v) for v in cam_xy.split(","))
        yaw, pitch, dist = (int(v) / 100.0 for v in yp.split(","))
        return cls(
            ms=int(ms),
            length=length,
            rem=rem,
            map_t=int(map_t),
            reads=reads,
            misses=misses,
            cam_h=int(cam_h),
            cx=cx,
            cy=cy,
            pod_h=int(pod_h),
            yaw=yaw,
            pitch=pitch,
            dist=dist,
        )


class Pod(BaseModel):
    """The drop pod's engine position (x100) and facing (degrees)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    x100: int
    y100: int
    facing: float

    def root(self, ms: float) -> Point:
        """The Birth root at clip time `ms`: world x100 xy, x100 height."""
        x, y, z = pod_birth.world(ms, self.facing)
        return self.x100 + x * 100.0, self.y100 + y * 100.0, max(z, 0.0) * 100.0


def _covers(ms: list[int], start: int, end: int) -> tuple[bool, str]:
    if not ms:
        return False, "no rows"
    gaps = [b - a for a, b in itertools.pairwise(ms)]
    worst = max(gaps, default=0)
    ok = ms[0] <= start and ms[-1] >= end and worst <= MAX_GAP_MS
    return ok, f"first={ms[0]} last={ms[-1]} want {start}..{end} maxGap={worst}"


def _eye(tx: float, ty: float, yaw: float, pitch: float, dist: float) -> Point:
    c = dist * math.cos(math.radians(pitch))
    return (
        tx - c * math.cos(math.radians(yaw)),
        ty - c * math.sin(math.radians(yaw)),
        dist * math.sin(math.radians(pitch)),
    )


def _ray_gap(eye: Point, yaw: float, pitch: float, root100: Point) -> float:
    """Distance (world) from a root point (x100 xy, x100 z) to the look ray; infinite behind the eye."""
    p = (root100[0] / 100.0, root100[1] / 100.0, root100[2] / 100.0)
    cp = math.cos(math.radians(pitch))
    d = (cp * math.cos(math.radians(yaw)), cp * math.sin(math.radians(yaw)), -math.sin(math.radians(pitch)))
    v = tuple(p[i] - eye[i] for i in range(3))
    k = sum(v[i] * d[i] for i in range(3))
    if k <= 0.0:
        return math.inf
    return math.sqrt(max(sum(x * x for x in v) - k * k, 0.0))


def _wrap(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0


def _is_birth(length: int) -> bool:
    return abs(length - BIRTH_MS) <= LEN_TOL_MS


def _lenrem(text: str) -> tuple[int, int]:
    a, b = text.split("/")
    return int(a), int(b)


def check_plays(checks: Checks) -> None:
    """Unit: the stock calls make the engine report Birth, running in game time."""
    s = "pb_plays"
    trace = checks.need_text(s, "", "trace")
    if trace is None:
        return
    rows: list[tuple[int, ...]] = []
    for item in trace.split():
        ms, raw, scaled = item.split(":")
        rows.append((int(ms), *_lenrem(raw), *_lenrem(scaled)))
    print(f"{s} raw rows={len(rows)} first={rows[:4]} last={rows[-4:]}")
    _report(checks, f"{s} sampled", len(rows) >= MIN_ROWS, f"rows={len(rows)}")
    if not rows:
        return
    _report(
        checks, f"{s} Birth reported in the create loop", _is_birth(rows[0][1]), f"len={rows[0][1]} want={BIRTH_MS}"
    )
    birth = [r for r in rows if _is_birth(r[1])]
    ok, detail = _covers([r[0] for r in birth], LOOP_MS, BIRTH_MS - MAX_GAP_MS)
    _report(checks, f"{s} Birth reported over the whole clip", ok, detail)
    # Negative: after the clip ends the slot no longer reports Birth.
    after = [r for r in rows if r[0] > BIRTH_MS + MAX_GAP_MS and _is_birth(r[1])]
    _report(checks, f"{s} Birth ends with the clip", not after, f"after={after[:3]}")
    if not birth:
        return
    # The clip starts with the create: clip time at the first read.
    t0 = birth[0][1] - birth[0][2]
    _report(
        checks,
        f"{s} clip starts in the create loop",
        0 <= t0 - birth[0][0] <= SYNC_TOL_MS and t0 <= SYNC_TOL_MS,
        f"ms={birth[0][0]} clip={t0}",
    )
    # The clip runs in game time: clip time - game ms stays constant.
    offs = [(r[1] - r[2]) - r[0] for r in birth if r[2] > 0]
    _report(
        checks,
        f"{s} clip runs in game time",
        bool(offs) and max(offs) - min(offs) <= SYNC_TOL_MS,
        f"offset min={min(offs, default=None)} max={max(offs, default=None)}",
    )
    # Negative: the remaining time never rises while Birth plays.
    rises = [(a[0], b[0]) for a, b in itertools.pairwise(birth) if b[2] > a[2]]
    _report(checks, f"{s} remaining never rises", not rises, f"rises={rises[:3]}")
    print(f"{s} raw scaled len/rem first={rows[0][3:]} unit height100={checks.value(s, '', 'podH100')}")


def check_none(checks: Checks) -> None:
    """Negative: a pod with no play call does not report Birth."""
    s = "pb_none"
    trace = checks.need_text(s, "", "trace")
    if trace is None:
        return
    rows = [_lenrem(t) for t in trace.split()]
    print(f"{s} raw {rows}")
    _report(checks, f"{s} sampled", len(rows) >= NONE_ROWS, f"rows={len(rows)}")
    _report(
        checks,
        f"{s} no Birth without the play call",
        not any(_is_birth(r[0]) for r in rows),
        f"lens={[r[0] for r in rows]}",
    )


def check_drop(checks: Checks) -> None:
    """Integration: the real drop runs its camera on the engine clip time."""
    s = "pb_drop"
    checks.true(s, "", "podSeen")
    trace = checks.need_text(s, "", "trace")
    pod_at = checks.need_text(s, "", "podAt100")
    facing100 = checks.need_num(s, "", "podFacing100")
    if trace is None or pod_at is None or facing100 is None:
        return
    rows = [DropRow.parse(item) for item in trace.split()]
    print(f"{s} raw rows={len(rows)} first={rows[:3]} last={rows[-3:]}")
    _report(checks, f"{s} sampled", len(rows) >= MIN_ROWS, f"rows={len(rows)}")
    if not rows:
        return
    px, py = (int(v) for v in pod_at.split(","))
    pod = Pod(x100=px, y100=py, facing=facing100 / 100.0)
    birth = [r for r in rows if _is_birth(r.length)]
    _drop_reads(checks, s)
    _drop_birth(checks, s, rows, birth)
    _drop_ray(checks, s, rows, pod)
    live = [r for r in rows if r.clip < pod_birth.LAND_MS - LOOP_MS]
    _drop_smooth(checks, s, live)
    _drop_first_arm(checks, s, rows[0])
    _drop_yaw(checks, s, rows, pod)
    _drop_ground(checks, s, rows, birth)


def _drop_reads(checks: Checks, s: str) -> None:
    """The map read Birth every drop loop."""
    reads = checks.need_num(s, "", "reads")
    misses = checks.need_num(s, "", "misses")
    if reads is None or misses is None:
        return
    _report(
        checks,
        f"{s} map read Birth every drop loop",
        reads >= MIN_READS and misses == 0,
        f"reads={reads} misses={misses}",
    )


def _drop_birth(checks: Checks, s: str, rows: list[DropRow], birth: list[DropRow]) -> None:
    """Birth over the whole fall, in sync with the map and the script clock."""
    # The trace starts with the fall camera, after the arm wait and the zoom
    # (operator 2026-11-20: the pod births before the camera changes).
    ok, detail = _covers(
        [r.ms for r in birth], int(ARM_MAX_MS + ZOOM_LENGTH * 1000 + 2 * LOOP_MS), pod_birth.LAND_MS - MAX_GAP_MS
    )
    _report(
        checks,
        f"{s} engine reports Birth over the whole fall",
        ok and len(birth) == len(rows),
        f"{detail} birthRows={len(birth)} of {len(rows)}",
    )
    # The map's clip time and the harness's own read agree (same engine).
    gap = [(r.ms, r.clip - r.map_t) for r in birth if r.map_t >= 0 and abs(r.clip - r.map_t) > SYNC_TOL_MS]
    _report(checks, f"{s} map clip time equals the engine clip time", not gap, f"off={gap[:4]}")
    # Script clock against the animation: the drop starts with Birth.
    offs = [r.clip - r.ms for r in birth]
    print(f"{s} raw clip - script ms: min={min(offs, default=None)} max={max(offs, default=None)}")
    _report(
        checks,
        f"{s} script and Birth in sync",
        bool(offs) and max(abs(o) for o in offs) <= SYNC_TOL_MS,
        f"max|off|={max((abs(o) for o in offs), default=None)}",
    )


def _drop_ray(checks: Checks, s: str, rows: list[DropRow], pod: Pod) -> None:
    """Camera aimed through the pod, engine reads only: the look ray from
    the eye (target, yaw, pitch, distance) passes the Birth root at the
    clip time, c_DROP_POD_ARM in front of the eye."""
    off = []
    for r in rows:
        t = r.clip
        if t >= pod_birth.LAND_MS - LOOP_MS:
            continue
        eye = _eye(r.cx / 100.0, r.cy / 100.0, r.yaw, r.pitch, r.dist)
        best = min(
            _ray_gap(eye, r.yaw, r.pitch, pod.root(m)) for m in range(max(t - LOOP_MS, 0), t + 2 * LOOP_MS + 1, 5)
        )
        if best > RAY_TOL:
            off.append((t, round(best, 2)))
    _report(checks, f"{s} look ray through the pod (engine camera)", bool(rows) and not off, f"off={off[:4]}")


def _drop_smooth(checks: Checks, s: str, live: list[DropRow]) -> None:
    """Smooth: the engine arm only shrinks during the fall (negative: no
    jump back up), and the target moves without reversing along the yaw."""
    pairs = list(itertools.pairwise(live))
    ups = [(a.ms, a.dist, b.dist) for a, b in pairs if b.dist > a.dist + ARM_JUMP]
    _report(checks, f"{s} arm never jumps back out", bool(live) and not ups, f"ups={ups[:4]}")
    back = []
    for a, b in pairs:
        yaw = math.radians(a.yaw)
        step = ((b.cx - a.cx) * math.cos(yaw) + (b.cy - a.cy) * math.sin(yaw)) / 100.0
        if step < -BACK_TOL:
            back.append((a.ms, round(step, 2)))
    _report(checks, f"{s} target never moves back", bool(live) and not back, f"back={back[:4]}")
    # Even speed on each linear Birth leg (engine target and arm per loop):
    # no restart steps. Loops touching a key are skipped. Raw steps printed.
    for lo, hi in ((0, LEG_SPLIT_MS), (LEG_SPLIT_MS, pod_birth.LAND_MS)):
        leg = [r for r in live if lo + LOOP_MS < r.clip < hi - 2 * LOOP_MS]
        steps = []
        for a, b in itertools.pairwise(leg):
            dt = b.ms - a.ms
            if dt <= 0:
                continue
            d = math.hypot(b.cx - a.cx, b.cy - a.cy) / 100.0 + abs(b.dist - a.dist)
            steps.append(round(d / dt * 1000.0, 2))
        print(f"{s} raw speed {lo}-{hi} ms: {steps}")
        # A short leg has nothing to compare.
        ok = len(steps) < MIN_STEPS or (max(steps) <= SPEED_SPREAD * min(steps) and min(steps) > 0.0)
        _report(
            checks,
            f"{s} even camera speed on leg {lo}-{hi}",
            ok,
            f"min={min(steps, default=None)} max={max(steps, default=None)}",
        )


def _drop_first_arm(checks: Checks, s: str, first: DropRow) -> None:
    """Eye behind the pod on its line: arm = 20 + ray from root to ground.
    The fall camera starts after the zoom (operator 2026-11-20): the arm
    at the first traced clip time."""
    pitch_d = pod_birth.travel()[1]
    want0 = CAM_ARM + max(pod_birth.world(first.clip, 0)[2], 0.0) / math.sin(math.radians(pitch_d))
    _report(
        checks,
        f"{s} arm reaches the pod at the first fall loop",
        abs(first.dist - want0) <= ARM_TOL,
        f"t0={first.clip} dist={first.dist} want~{want0:.1f}",
    )


def _drop_yaw(checks: Checks, s: str, rows: list[DropRow], pod: Pod) -> None:
    """Fixed drop yaw (c_DROP_YAW): pod facing = drop yaw - travel offset,
    whatever the camera yaw was (engine facing and engine yaw)."""
    angle, pitch, _, _ = pod_birth.travel()
    before100 = checks.need_num(s, "", "yawBefore100")
    yaw100 = checks.need_num(s, "", "dropYaw100")
    if before100 is None or yaw100 is None:
        return
    before, yaw0 = before100 / 100.0, yaw100 / 100.0
    want = _wrap(yaw0 - angle)
    got = _wrap(pod.facing)
    print(f"{s} raw yawBefore={before} dropYaw={yaw0} facing={pod.facing} want={want}")
    checks.raw(s, "", ("travel100",))
    _report(
        checks,
        f"{s} pod facing = drop yaw - travel offset",
        abs(_wrap(got - want)) <= FACING_TOL,
        f"facing={got:.2f} want={want:.2f}",
    )
    # Negative: the camera yaw before was off the drop yaw, and the facing
    # did not follow it.
    _report(
        checks,
        f"{s} camera yaw before was off the drop yaw",
        abs(_wrap(before - yaw0)) > YAW_APART,
        f"before={before} drop={yaw0}",
    )
    _report(
        checks,
        f"{s} pod facing ignores the camera yaw",
        abs(_wrap(got - _wrap(before - angle))) > YAW_APART,
        f"facing={got:.2f} fromBefore={_wrap(before - angle):.2f}",
    )
    # The camera chases on the pod's line: engine yaw = travel, pitch = descent.
    in_air = [r for r in rows if r.clip < pod_birth.LAND_MS]
    bad_yaw = [(r.ms, r.yaw) for r in in_air if abs(_wrap(r.yaw - yaw0)) > CAM_ANGLE_TOL]
    bad_pitch = [(r.ms, r.pitch) for r in in_air if abs(_wrap(r.pitch - pitch)) > CAM_ANGLE_TOL]
    print(f"{s} raw yaw,pitch per row={[(r.yaw, r.pitch, r.dist) for r in rows[:4]]}")
    _report(checks, f"{s} camera yaw on the travel line", bool(rows) and not bad_yaw, f"off={bad_yaw[:4]}")
    _report(checks, f"{s} camera pitch on the descent angle", bool(rows) and not bad_pitch, f"off={bad_pitch[:4]}")
    # The camera eye is on the pod's line behind it: target on the root
    # (checked above) plus yaw and pitch along the path.
    # Negative: a camera on the landing spot at arm 20 does not see the pod start.
    plain = _eye(pod.x100 / 100.0, pod.y100 / 100.0, yaw0, pitch, CAM_ARM)
    neg = _ray_gap(plain, yaw0, pitch, pod.root(0))
    _report(checks, f"{s} negative: plain arm 20 misses the pod start", neg > MISS_GAP, f"gap={neg:.1f}")


def _drop_ground(checks: Checks, s: str, rows: list[DropRow], birth: list[DropRow]) -> None:
    """The unit stays on the ground; touchdown on the clip's land key."""
    ground = checks.need_num(s, "", "groundH100")
    if ground is not None:
        # Negative: the unit is never lifted; the model does the fall.
        lifted = [(r.ms, r.pod_h) for r in rows if abs(r.pod_h - ground) > UNIT_GROUND_TOL_100]
        _report(checks, f"{s} pod unit stays on the ground", not lifted, f"lifted={lifted[:3]}")
    last_t = birth[-1].clip if birth else None
    print(f"{s} raw landMs={checks.value(s, '', 'landMs')} last clip={last_t}")
    _report(
        checks,
        f"{s} touchdown at the land key",
        last_t is not None and pod_birth.LAND_MS - 2 * LOOP_MS <= last_t <= pod_birth.LAND_MS + LOOP_MS,
        f"last clip={last_t}",
    )
    checks.raw(s, "", ("podsAtCreate", "podsMid", "heroAt10", "podAt100"))
    checks.gt(s, "", "landings", 0)
    checks.true(s, "", "heroAlive")


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="podbirth",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("podbirth"),
        bank_names=PROFILE_BANKS["podbirth"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "podbirth.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/podbirth/common",
            "scripts/test/podbirth/podbirth",
        ),
        init_calls=("gt_PodBirthTest_Init();",),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.eq("pb_end", "", "RealClicks", 0)
    check_plays(checks)
    check_none(checks)
    check_drop(checks)
    check_dof(checks)
    s = "pb_dofprobe"
    print(f"{s} raw arm={checks.value(s, '', 'arm')} " + " ".join(f"{k}={checks.value(s, '', k)}" for k in "ABCDE"))
    _report(checks, f"{s} probe ran (blur per label: operator check)", checks.num(s, "", "done") == 1, "")


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="podbirth",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("podbirth"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["podbirth"],
        ready_section="pb_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
