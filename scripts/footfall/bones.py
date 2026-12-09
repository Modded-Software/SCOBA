"""Bone survey of a walk clip: which bones step, where they land, and when.

A footfall row (footfall/fx.py FOOTFALL_UNITS) names one foot bone per leg.
This tool measures what the row needs: every bone's place through the walk
clip (model space: x across, y along, z up), how far it swings up and down,
and the times and places it lands. The feet are the bones that land and
swing, lowest in their leg.

usage: make measure-foot-bones ARGS="--unit Queen" (a table row)
       make measure-foot-bones ARGS="--find thorex1.m3" (a stored model, by path ending)
       make measure-foot-bones ARGS="--model <file>" (an m3 file)
       options: --clip Walk, --all (every bone, not only the ones that step),
                --clips (list the model's clips instead),
                --contacts (with --unit: each foot's landings by three measures),
                --trace (with --unit: each foot's height and speed, every sample),
                --soles (with --unit: each foot's landings by its skinned mesh, footfall/soles.py)
"""

from __future__ import annotations

import argparse
import statistics
import tempfile
from collections.abc import Sequence
from pathlib import Path

import workpaths
from footfall import m3_footfalls, soles
from footfall.fx import FOOTFALL_UNITS
from footfall.m3_footfalls import Key, Track
from hdtex.sc2.casc import Casc
from records import Frozen
from vendor.m3addon import m3

STEP_MS = 10
SWING_SHARE = 0.25  # a stepping bone swings at least this share of the widest swing
REF_PREFIX = "ref_"  # attach point bones: never feet


class BoneWalk(Frozen):
    """One bone through the walk clip."""

    name: str
    parent: str  # "" for a root
    x: float  # mean place across the model
    y: float  # mean place along the model
    low: float  # lowest height
    swing: float  # highest minus lowest height
    lands: tuple[tuple[int, float, float], ...]  # (ms into the clip, x, y) of each landing

    @property
    def steps(self) -> bool:
        return bool(self.lands)


class NotOneModel(SystemExit):
    def __init__(self, ending: str, found: Sequence[str]) -> None:
        super().__init__(f"measure-foot-bones: --find {ending}: {len(found)} stored paths: {list(found)}")


class NoRow(SystemExit):
    def __init__(self, unit: str, rows: Sequence[str]) -> None:
        super().__init__(f"measure-foot-bones: --unit {unit}: no row; rows: {list(rows)}")


def pose(model: m3.MODL, keyed: dict[int, Track], t: float) -> list[Key]:
    """Where every bone is at `t`: each bone's transform is worked out once."""
    done: dict[int, tuple[Key, Key]] = {}

    def at(i: int) -> tuple[Key, Key]:
        if i in done:
            return done[i]
        bone = model.bones[i]
        pos, rot = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)) if bone.parent == -1 else at(bone.parent)
        loc = m3_footfalls.location_at(bone.location, keyed, t)
        here = (
            tuple(p + d for p, d in zip(pos, m3_footfalls.qrot(rot, loc), strict=True)),
            m3_footfalls.qmul(rot, m3_footfalls.rotation_at(bone.rotation, keyed, t)),
        )
        done[i] = here
        return here

    return [at(i)[0] for i in range(len(model.bones))]


def survey(path: Path, clip: str = "Walk") -> list[BoneWalk]:
    """Every bone of the model through `clip`, in bone order."""
    model = m3.loadModel(str(path))
    keyed = m3_footfalls.tracks(model, clip)
    start, end = m3_footfalls.clip_span(model, clip)
    times = list(range(start, end, STEP_MS))
    poses = [pose(model, keyed, t) for t in times]
    names = [str(b.name) for b in model.bones]
    out = []
    for i, bone in enumerate(model.bones):
        spots = [p[i] for p in poses]
        heights = [(t, spot[2]) for t, spot in zip(times, spots, strict=True)]
        low = min(h for _, h in heights)
        swing = max(h for _, h in heights) - low
        lands = [(times[k] - start, spots[k][0], spots[k][1]) for k in m3_footfalls.falls(heights)] if swing > 0 else []
        out.append(
            BoneWalk(
                name=names[i],
                parent="" if bone.parent == -1 else names[bone.parent],
                x=sum(s[0] for s in spots) / len(spots),
                y=sum(s[1] for s in spots) / len(spots),
                low=low,
                swing=swing,
                lands=tuple(lands),
            )
        )
    return out


GROUND_SHARE = 0.02  # at the ground: within this share of the swing above the lowest point
STANCE_SLACK = 0.25  # planted: moving back within this share of the stance speed


class Contact(Frozen):
    """One landing of a foot by three measures, ms into the clip (--contacts)."""

    bone: str
    clip: int  # the clip's length: it loops
    band: int  # m3_footfalls.falls: the foot enters the lowest band of its swing (the event time now)
    share: float  # its height above the lowest point then, as a share of the swing
    bottom: int  # the first time from then on it is at the ground (GROUND_SHARE)
    planted: int | None  # the first time of that descent it moves back at its stance speed, low; None: never

    def after(self, t: int) -> int:
        """How long after `band` the clip reaches `t`, through its loop."""
        return (t - self.band) % self.clip


def contact_times(spots: Sequence[Key], step_ms: int = STEP_MS) -> list[tuple[int, float, int, int | None]]:
    """Per landing of one bone: (band, share, bottom, planted) of Contact, from its places through the looping clip."""
    n = len(spots)
    z = [spot[2] for spot in spots]
    low = min(z)
    swing = max(z) - low
    if swing <= 0:
        return []
    bands = (GROUND_SHARE, m3_footfalls.CONTACT_BAND, m3_footfalls.RISE_BAND)
    ground, band, rise = (low + share * swing for share in bands)
    # Speed along the model, per sample; on the ground the foot moves back at the walk's pace.
    along = [(spots[(k + 1) % n][1] - spots[k - 1][1]) / 2 for k in range(n)]
    stance = statistics.median(along[k] for k in range(n) if z[k] <= ground)
    out = []
    for k in m3_footfalls.falls([(i * step_ms, h) for i, h in enumerate(z)]):
        bottom = next(j for j in range(k, k + n) if z[j % n] <= ground)
        first = k
        while first > k - n and z[(first - 1) % n] <= rise:
            first -= 1  # back to where this descent came through the rise line
        slack = STANCE_SLACK * abs(stance)
        steady = (j for j in range(first, first + n) if z[j % n] <= band and abs(along[j % n] - stance) <= slack)
        planted = next(steady, None)
        share = (z[k] - low) / swing
        out.append((k * step_ms, share, (bottom % n) * step_ms, None if planted is None else (planted % n) * step_ms))
    return out


def contacts(path: Path, clip: str, feet: Sequence[str]) -> list[Contact]:
    """Every landing of every foot bone, by the three measures."""
    model = m3.loadModel(str(path))
    keyed = m3_footfalls.tracks(model, clip)
    start, end = m3_footfalls.clip_span(model, clip)
    poses = [pose(model, keyed, t) for t in range(start, end, STEP_MS)]
    names = [str(b.name) for b in model.bones]
    out = []
    for foot in feet:
        index = names.index(foot)
        for band, share, bottom, planted in contact_times([p[index] for p in poses]):
            out.append(Contact(bone=foot, clip=end - start, band=band, share=share, bottom=bottom, planted=planted))
    return out


def contact_line(c: Contact) -> str:
    planted = "never" if c.planted is None else f"{c.planted}ms (+{c.after(c.planted)})"
    at = f"band={c.band}ms at {c.share:.0%} of the swing"
    return f"  {c.bone:<28} {at}  ground={c.bottom}ms (+{c.after(c.bottom)})  planted={planted}"


def trace(path: Path, clip: str, feet: Sequence[str]) -> list[str]:
    """Per foot and sample: height as a share of its swing, and its speed along the model (--trace)."""
    model = m3.loadModel(str(path))
    keyed = m3_footfalls.tracks(model, clip)
    start, end = m3_footfalls.clip_span(model, clip)
    poses = [pose(model, keyed, t) for t in range(start, end, STEP_MS)]
    names = [str(b.name) for b in model.bones]
    n = len(poses)
    out = []
    for foot in feet:
        spots = [p[names.index(foot)] for p in poses]
        low = min(s[2] for s in spots)
        swing = max(s[2] for s in spots) - low
        out.append(f"{foot}: low={low:.4f} swing={swing:.4f}")
        for k, spot in enumerate(spots):
            along = (spots[(k + 1) % n][1] - spots[k - 1][1]) / 2
            share = (spot[2] - low) / swing if swing > 0 else 0.0
            out.append(f"  {k * STEP_MS:5}ms share={share:6.1%} y={spot[1]:+.4f} along={along:+.5f}")
    return out


def stepping(bones: list[BoneWalk]) -> list[BoneWalk]:
    """The bones that land and swing: foot candidates, lowest first.

    A leg's foot is the lowest of them in its chain; the tool lists them all
    and the row's author picks one per leg.
    """
    widest = max((b.swing for b in bones), default=0.0)
    found = [
        b for b in bones if b.steps and b.swing >= SWING_SHARE * widest and not b.name.lower().startswith(REF_PREFIX)
    ]
    return sorted(found, key=lambda b: (b.low, b.name))


def line(bone: BoneWalk, mark: str = "") -> str:
    lands = " ".join(f"{ms}ms({x:+.2f},{y:+.2f})" for ms, x, y in bone.lands)
    place = f"x={bone.x:+.2f} y={bone.y:+.2f} low={bone.low:.2f} swing={bone.swing:.2f}"
    return f"{mark:1} {bone.name:<28} {place} under={bone.parent or '-'} lands: {lands or '-'}"


def report(bones: list[BoneWalk], feet: tuple[str, ...], every: bool) -> list[str]:
    """The table; `feet` (a row's foot bones) are marked and always shown."""
    shown = bones if every else stepping(bones)
    names = {b.name for b in shown}
    rows = [line(b, "*" if b.name in feet else "") for b in shown]
    rows += [line(b, "*") for b in bones if b.name in feet and b.name not in names]
    missing = [foot for foot in feet if foot not in {b.name for b in bones}]
    rows += [f"! {foot}: no such bone" for foot in missing]
    return rows


def clips(path: Path) -> list[str]:
    """Every clip of the model, in file order: name, span, pace, how often it is picked."""
    model = m3.loadModel(str(path))
    return [
        f"clip {i:3} {s.name!s:<28} {s.animStartInMS}..{s.animEndInMS}ms"
        f" movementSpeed={s.movementSpeed:.4f} frequency={s.frequency} flags={s.flags:#x}"
        for i, s in enumerate(model.sequences)
    ]


def stored(ending: str, out_dir: Path) -> Path:
    """The one stored model whose path ends in `ending`, extracted."""
    casc = Casc()
    found = casc.find([ending])
    if len(found) != 1:
        raise NotOneModel(ending, found)
    return casc.extract(found, out_dir)[found[0]]


def main() -> int:
    parser = argparse.ArgumentParser(description="Survey the bones of a walk clip for feet.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--unit", help="a FOOTFALL_UNITS row: its stock model, its feet marked *")
    source.add_argument("--find", help="a stored model, by the end of its path")
    source.add_argument("--model", type=Path, help="an m3 file")
    parser.add_argument("--clip", default="Walk")
    parser.add_argument("--all", action="store_true", help="every bone")
    parser.add_argument("--clips", action="store_true", help="list the model's clips instead of its bones")
    parser.add_argument("--contacts", action="store_true", help="with --unit: each foot's landings by three measures")
    parser.add_argument("--trace", action="store_true", help="with --unit: each foot's height and speed, every sample")
    parser.add_argument("--soles", action="store_true", help="with --unit: each foot's landings by its skinned mesh")
    args = parser.parse_args()
    root = workpaths.path("SC2_TMP")
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="foot-bones-", dir=root) as tmp:
        feet: tuple[str, ...] = ()
        anims: Path | None = None
        if args.unit:
            spec = next((s for s in FOOTFALL_UNITS if s.unit == args.unit), None)
            if spec is None:
                raise NoRow(args.unit, [s.unit for s in FOOTFALL_UNITS])
            wanted = [e for e in (spec.entry, spec.anims) if e is not None]
            got = Casc().extract(wanted, Path(tmp))
            path, feet = got[spec.entry], spec.feet
            anims = None if spec.anims is None else got[spec.anims]
        elif args.find:
            path = stored(args.find, Path(tmp))
        else:
            path = args.model
        if args.clips:
            print(f"model: {path}")
            rows = clips(path)
        elif args.contacts:
            start, end = m3_footfalls.clip_span(m3.loadModel(str(path)), args.clip)
            print(f"model: {path}  clip: {args.clip} {end - start}ms  (+n: ms after the band time, through the loop)")
            rows = [contact_line(c) for c in contacts(path, args.clip, feet)]
        elif args.soles and args.trace:
            rows = soles.sole_trace(path, args.clip, feet)
        elif args.trace:
            rows = trace(path, args.clip, feet)
        elif args.soles:
            print(f"model: {path}  clip: {args.clip}  (land..lift ms; h: sole height then; stance: speed back)")
            rows = [soles.sole_line(s) for s in soles.soles(path, args.clip, feet, anims)]
        else:
            print(f"model: {path}  clip: {args.clip}  (x across, y along, z up; * = the row's feet)")
            rows = report(survey(path, args.clip), feet, args.all)
        for row in rows:
            print(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
