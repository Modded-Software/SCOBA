#!/usr/bin/env python3
"""Dump model animation groups, clips, and sequence timing."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import workpaths
from records import Frozen
from vendor.m3addon import m3

DEFAULT_MODELS = (
    Path("Assets") / "Units" / "Terran" / "Tosh" / "ToshSCOBA.m3",
    Path("Assets") / "Units" / "Zerg" / "Kerrigan" / "KerriganSCOBA.m3",
)

type Keyed = m3.SDEV | m3.SD2V | m3.SD3V | m3.SD4Q | m3.SDCC | m3.SDR3 | m3.SDS6 | m3.SDU6 | m3.SDU3 | m3.SDFG | m3.SDMB


class Block(Frozen):
    kind: str
    frames: int
    min: int
    max: int
    fend: int
    keys: int


class Sequence(Frozen):
    start_ms: int
    end_ms: int
    duration_ms: int
    speed: float
    frequency: int
    flags: int


class Clip(Frozen):
    index: int
    name: str
    priority: int
    anim_ids: int
    sts_index: int
    sts_ids: int
    # None: the clip has no sequence of its name.
    start_ms: int | None
    end_ms: int | None
    duration_ms: int | None
    speed: float | None
    frequency: int | None
    flags: int | None
    blocks: list[Block]


class Group(Frozen):
    name: str | None
    clips: list[Clip]


class ModelDump(Frozen):
    model: str
    groups: list[Group]
    sequences: dict[str, Sequence]
    duplicates: dict[str, int]


class Nameless(ValueError):
    def __init__(self, what: str, index: int) -> None:
        super().__init__(f"{what} {index} has no name")


def block_sets(stc: m3.STC_) -> list[tuple[str, list[Keyed]]]:
    return [
        ("sdev", list(stc.sdev)),
        ("sd2v", list(stc.sd2v)),
        ("sd3v", list(stc.sd3v)),
        ("sd4q", list(stc.sd4q)),
        ("sdcc", list(stc.sdcc)),
        ("sdr3", list(stc.sdr3)),
        ("sds6", list(stc.sds6)),
        ("sdu6", list(stc.sdu6)),
        ("sdu3", list(stc.sdu3)),
        ("sdfg", list(stc.sdfg)),
        ("sdmb", list(stc.sdmb)),
    ]


def animation_blocks(stc: m3.STC_) -> list[Block]:
    rows: list[Block] = []
    for name, blocks in block_sets(stc):
        for block in blocks:
            frames = [int(value) for value in block.frames]
            if not frames:
                continue
            rows.append(
                Block(
                    kind=name,
                    frames=len(frames),
                    min=min(frames),
                    max=max(frames),
                    fend=int(block.fend),
                    keys=len(block.keys),
                )
            )
    return rows


def sequence_rows(model: m3.MODL) -> dict[str, Sequence]:
    rows: dict[str, Sequence] = {}
    for index, sequence in enumerate(model.sequences):
        if sequence.name is None:
            raise Nameless("sequence", index)
        rows[sequence.name] = Sequence(
            start_ms=int(sequence.animStartInMS),
            end_ms=int(sequence.animEndInMS),
            duration_ms=int(sequence.animEndInMS) - int(sequence.animStartInMS),
            speed=float(sequence.movementSpeed),
            frequency=int(sequence.frequency),
            flags=int(sequence.flags),
        )
    return rows


def clip_row(model: m3.MODL, index: int, sequences: dict[str, Sequence]) -> Clip:
    stc = model.sequenceTransformationCollections[index]
    if stc.name is None:
        raise Nameless("clip", index)
    sts = model.sts[stc.stsIndex]
    sequence = sequences.get(stc.name)
    return Clip(
        index=index,
        name=stc.name,
        priority=int(stc.priority),
        anim_ids=len(stc.animIds),
        sts_index=int(stc.stsIndex),
        sts_ids=len(sts.animIds),
        start_ms=None if sequence is None else sequence.start_ms,
        end_ms=None if sequence is None else sequence.end_ms,
        duration_ms=None if sequence is None else sequence.duration_ms,
        speed=None if sequence is None else sequence.speed,
        frequency=None if sequence is None else sequence.frequency,
        flags=None if sequence is None else sequence.flags,
        blocks=animation_blocks(stc),
    )


def clip_names(model: m3.MODL) -> list[str]:
    names = []
    for index, stc in enumerate(model.sequenceTransformationCollections):
        if stc.name is None:
            raise Nameless("clip", index)
        names.append(stc.name)
    return names


def model_rows(path: Path) -> ModelDump:
    model = m3.loadModel(str(path))
    sequences = sequence_rows(model)
    name_counts = Counter(clip_names(model))
    groups = [
        Group(name=group.name, clips=[clip_row(model, index, sequences) for index in group.stcIndices])
        for group in model.sequenceTransformationGroups
    ]
    duplicates = {name: count for name, count in name_counts.items() if count > 1}
    return ModelDump(model=str(path), groups=groups, sequences=sequences, duplicates=duplicates)


def print_text(rows: ModelDump) -> None:
    print(f"model: {rows.model}")
    if rows.duplicates:
        print(f"duplicate_clips: {rows.duplicates}")
    for group in rows.groups:
        print(f"group: {group.name}")
        for clip in group.clips:
            blocks = [block.model_dump() for block in clip.blocks]
            print(
                "  clip:"
                f" index={clip.index}"
                f" name={clip.name}"
                f" priority={clip.priority}"
                f" anim_ids={clip.anim_ids}"
                f" sts={clip.sts_index}"
                f" sts_ids={clip.sts_ids}"
                f" start={clip.start_ms}"
                f" end={clip.end_ms}"
                f" duration={clip.duration_ms}"
                f" speed={clip.speed}"
                f" frequency={clip.frequency}"
                f" flags={clip.flags}"
                f" blocks={blocks}"
            )
    print("sequences:")
    for name in sorted(rows.sequences):
        sequence = rows.sequences[name]
        print(
            f"  {name}:"
            f" start={sequence.start_ms}"
            f" end={sequence.end_ms}"
            f" duration={sequence.duration_ms}"
            f" speed={sequence.speed}"
            f" frequency={sequence.frequency}"
            f" flags={sequence.flags}"
        )
    print()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--map", type=Path, default=workpaths.path("SC2_BUILT_MAP"))
    parser.add_argument("--model", type=Path, action="append")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()

    models = tuple(args.model) if args.model else tuple(args.map / path for path in DEFAULT_MODELS)
    rows = [model_rows(path) for path in models]
    for item in rows:
        print_text(item)
    if args.json is not None:
        dumped = [item.model_dump(mode="json") for item in rows]
        args.json.write_text(json.dumps(dumped, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
