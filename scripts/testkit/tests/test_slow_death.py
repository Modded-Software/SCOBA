from __future__ import annotations

import tempfile
import unittest
from collections.abc import Callable, Sequence
from pathlib import Path
from unittest import mock

import validate_slow_deaths
import workpaths
from m3dump.dump_m3_clip_metrics import frame_rows
from mapgen.slow_death_assets import (
    BLOCK_KINDS,
    FAST_CLIPS,
    PARTICLE_ANIMATED,
    PARTICLE_PLAIN,
    RIBBON_ANIMATED,
    RIBBON_PLAIN,
    SDR3_KIND,
    SLOW_DEATHS,
    SLOW_SIMULATIONS,
    keyframe_blocks,
    retime_model,
    scaled,
    speed_up_clips,
)
from testkit.tests import m3make
from testkit.tests.built_map import needs_built
from vendor.m3addon import m3


def map_path() -> Path:
    return workpaths.path("SC2_BUILT_MAP")


GOLIATH_SLOW = Path("Assets") / "UnitScale" / "GoliathDeathSlow2.m3"  # the unit scale tool's copy
RATE_ID = 0x1111
START = 2.0  # every emitter field starts here


def sd3v(frames: Sequence[int], fend: int) -> m3.SD3V:
    made = m3make.new("SD3V")
    made.frames = list(frames)
    made.fend = fend
    made.keys = [m3make.new("VEC3") for _frame in frames]
    return made


def sdr3(frames: Sequence[int], keys: Sequence[float], fend: int) -> m3.SDR3:
    made = m3make.new("SDR3")
    made.frames = list(frames)
    made.keys = list(keys)
    made.fend = fend
    return made


def start(ref: m3.FloatAnimationReference, anim_id: int = 0) -> None:
    ref.initValue = START
    ref.nullValue = START
    ref.header.animId = anim_id


def particle() -> m3.PAR_:
    made = m3make.new("PAR_")
    for ref in (made.emissionSpeed1, made.emissionSpeed2, made.lifespan1, made.lifespan2, made.trailingParticlesRate):
        start(ref)
    start(made.emissionRate, RATE_ID)
    made.zAcceleration = START
    made.drag = START
    made.noiseFrequency = START
    return made


def ribbon() -> m3.RIB_:
    made = m3make.new("RIB_")
    start(made.speed)
    start(made.lifespan)
    made.gravity = START
    made.drag = START
    made.surfaceNoiseFrequency = START
    return made


def sequence(name: str, end: int) -> m3.SEQS:
    made = m3make.new("SEQS")
    made.name = name
    made.animStartInMS = 0
    made.animEndInMS = end
    return made


def clip(name: str) -> m3.STC_:
    made = m3make.new("STC_")
    made.name = name
    return made


def one_block_each() -> m3.STC_:
    """A clip with one block of every kind; block i has key time and end i + 1."""
    made = clip("Death_full")
    made.sdev = [m3make.new("SDEV")]
    made.sd2v = [m3make.new("SD2V")]
    made.sd3v = [m3make.new("SD3V")]
    made.sd4q = [m3make.new("SD4Q")]
    made.sdcc = [m3make.new("SDCC")]
    made.sdr3 = [m3make.new("SDR3")]
    made.sds6 = [m3make.new("SDS6")]
    made.sdu6 = [m3make.new("SDU6")]
    made.sdu3 = [m3make.new("SDU3")]
    made.sdfg = [m3make.new("SDFG")]
    made.sdmb = [m3make.new("SDMB")]
    for index, blocks in enumerate(keyframe_blocks(made)):
        blocks[0].frames = [index + 1]
        blocks[0].fend = index + 1
    return made


def model_of(sequences: Sequence[m3.SEQS], clips: Sequence[m3.STC_]) -> m3.MODL:
    made = m3make.new("MODL")
    made.sequences = list(sequences)
    made.sequenceTransformationCollections = list(clips)
    return made


def death_model() -> m3.MODL:
    """One 1000 ms death: a vector track, the emission rate keyed, one particle, one ribbon."""
    stc = clip("Death_full")
    stc.sd3v = [sd3v([0, 100, 200], 200)]
    stc.sdr3 = [sdr3([0, 400], [10.0, 20.0], 400)]
    stc.animIds = [RATE_ID]
    stc.animRefs = [(SDR3_KIND << 16) | 0]
    made = model_of([sequence("Death", 1000)], [stc])
    made.particles = [particle()]
    made.ribbons = [ribbon()]
    return made


class RetimeTest(unittest.TestCase):
    def test_powers(self) -> None:
        self.assertEqual(scaled(2.0, 1, 4), 8.0)
        self.assertEqual(scaled(2.0, -1, 4), 0.5)
        self.assertEqual(scaled(2.0, -2, 4), 0.125)

    def test_every_block_kind_is_stretched(self) -> None:
        # One block per kind: each must be found and stretched exactly once.
        stc = one_block_each()
        model = death_model()
        model.sequenceTransformationCollections = [stc]
        self.assertEqual(len(keyframe_blocks(stc)), len(BLOCK_KINDS))
        counts = retime_model(model, 4)
        self.assertEqual(counts["blocks"], len(BLOCK_KINDS))
        for index, blocks in enumerate(keyframe_blocks(stc)):
            self.assertEqual(blocks[0].frames, [(index + 1) * 4])
            self.assertEqual(blocks[0].fend, (index + 1) * 4)

    def test_every_emitter_field_is_scaled(self) -> None:
        # Every field in the power tables moves by its power, none is skipped.
        model = death_model()
        retime_model(model, 4)
        emitter_fields = model.particles[0]
        ribbon_fields = model.ribbons[0]
        particle_animated = {
            "emissionSpeed1": emitter_fields.emissionSpeed1,
            "emissionSpeed2": emitter_fields.emissionSpeed2,
            "lifespan1": emitter_fields.lifespan1,
            "lifespan2": emitter_fields.lifespan2,
            "emissionRate": emitter_fields.emissionRate,
            "trailingParticlesRate": emitter_fields.trailingParticlesRate,
        }
        particle_plain = {
            "zAcceleration": emitter_fields.zAcceleration,
            "drag": emitter_fields.drag,
            "noiseFrequency": emitter_fields.noiseFrequency,
        }
        ribbon_animated = {"speed": ribbon_fields.speed, "lifespan": ribbon_fields.lifespan}
        ribbon_plain = {
            "gravity": ribbon_fields.gravity,
            "drag": ribbon_fields.drag,
            "surfaceNoiseFrequency": ribbon_fields.surfaceNoiseFrequency,
        }
        # A field added to a power table must be added here too.
        self.assertEqual(set(particle_animated), set(PARTICLE_ANIMATED))
        self.assertEqual(set(particle_plain), set(PARTICLE_PLAIN))
        self.assertEqual(set(ribbon_animated), set(RIBBON_ANIMATED))
        self.assertEqual(set(ribbon_plain), set(RIBBON_PLAIN))
        for name, power in PARTICLE_ANIMATED.items():
            self.assertEqual(particle_animated[name].initValue, scaled(START, power, 4), name)
            self.assertEqual(particle_animated[name].nullValue, scaled(START, power, 4), name)
        for name, power in PARTICLE_PLAIN.items():
            self.assertEqual(particle_plain[name], scaled(START, power, 4), name)
        for name, power in RIBBON_ANIMATED.items():
            self.assertEqual(ribbon_animated[name].initValue, scaled(START, power, 4), name)
        for name, power in RIBBON_PLAIN.items():
            self.assertEqual(ribbon_plain[name], scaled(START, power, 4), name)

    def test_sequence_and_keyframes_stretch(self) -> None:
        model = death_model()
        stc = model.sequenceTransformationCollections[0]
        keys = list(stc.sd3v[0].keys)
        retime_model(model, 4)
        self.assertEqual(model.sequences[0].animEndInMS, 4000)
        self.assertEqual(stc.sd3v[0].frames, [0, 400, 800])
        self.assertEqual(stc.sd3v[0].fend, 800)
        self.assertEqual(stc.sd3v[0].keys, keys)

    def test_emitters_match_the_stretch(self) -> None:
        model = death_model()
        retime_model(model, 4)
        emitter = model.particles[0]
        trail = model.ribbons[0]
        self.assertEqual(emitter.lifespan1.initValue, 8.0)
        self.assertEqual(emitter.emissionSpeed1.initValue, 0.5)
        self.assertEqual(emitter.emissionRate.nullValue, 0.5)
        self.assertEqual(emitter.zAcceleration, 0.125)
        self.assertEqual(trail.lifespan.initValue, 8.0)
        self.assertEqual(trail.speed.initValue, 0.5)
        self.assertEqual(trail.gravity, 0.125)

    def test_keyed_rate_scales_once(self) -> None:
        model = death_model()
        retime_model(model, 4)
        self.assertEqual(model.sequenceTransformationCollections[0].sdr3[0].keys, [2.5, 5.0])

    def test_particle_count_is_kept(self) -> None:
        # rate x lifespan is the live particle count; the stretch must not change it.
        model = death_model()
        before = model.particles[0].emissionRate.initValue * model.particles[0].lifespan1.initValue
        retime_model(model, 4)
        after = model.particles[0].emissionRate.initValue * model.particles[0].lifespan1.initValue
        self.assertEqual(before, after)

    def test_child_stretch_is_separate(self) -> None:
        # Keyframes follow the stretch; the emitter simulation follows the child stretch.
        model = death_model()
        retime_model(model, 4, 2)
        stc = model.sequenceTransformationCollections[0]
        emitter = model.particles[0]
        self.assertEqual(model.sequences[0].animEndInMS, 4000)
        self.assertEqual(stc.sd3v[0].frames, [0, 400, 800])
        self.assertEqual(stc.sdr3[0].frames, [0, 1600])
        self.assertEqual(stc.sdr3[0].keys, [5.0, 10.0])
        self.assertEqual(emitter.lifespan1.initValue, 4.0)
        self.assertEqual(emitter.emissionSpeed1.initValue, 1.0)
        self.assertEqual(emitter.zAcceleration, 0.5)
        self.assertEqual(model.ribbons[0].lifespan.initValue, 4.0)

    def test_fractional_child_stretch(self) -> None:
        # 12.5 is half of 25: the children run 2x faster; the keyframes keep the stretch.
        model = death_model()
        retime_model(model, 100, 12.5)
        stc = model.sequenceTransformationCollections[0]
        emitter = model.particles[0]
        self.assertEqual(model.sequences[0].animEndInMS, 100000)
        self.assertEqual(stc.sd3v[0].frames, [0, 10000, 20000])
        self.assertEqual(stc.sdr3[0].keys, [0.8, 1.6])
        self.assertEqual(emitter.lifespan1.initValue, 25.0)
        self.assertEqual(emitter.emissionSpeed1.initValue, 0.16)
        self.assertEqual(emitter.zAcceleration, 2.0 / 156.25)
        self.assertEqual(model.ribbons[0].lifespan.initValue, 25.0)

    def test_configured_children_are_twice_as_fast(self) -> None:
        # Negative: the hull stretch must stay 100; only the child stretch halves.
        bc = [
            (stretch, child)
            for _, target, stretch, child in SLOW_DEATHS
            if target.name == "BattlecruiserLokiDeathSlow.m3"
        ]
        self.assertEqual(bc, [(100, 12.5)])

    def test_tree_particles_match_the_tree_speed(self) -> None:
        # R-SCN-5: variations 09 and 10 (the ones with particles), 4 = 1 / 0.25,
        # at the stock path; negative: no other variation, no keyframe stretch.
        trees = [(entry, target, sim) for entry, target, sim in SLOW_SIMULATIONS if "zerustree" in entry]
        self.assertEqual(
            [(str(target).replace("\\", "/"), sim) for _, target, sim in trees],
            [
                ("Assets/Doodads/ZerusTree/ZerusTree_09.m3", 4),
                ("Assets/Doodads/ZerusTree/ZerusTree_10.m3", 4),
            ],
        )
        for entry, target, _ in trees:
            self.assertTrue(entry.endswith(target.name.lower()))
        model = death_model()
        retime_model(model, 1, 4)
        self.assertEqual(model.sequences[0].animEndInMS, 1000)
        self.assertEqual(
            model.particles[0].emissionSpeed1.initValue * 4, death_model().particles[0].emissionSpeed1.initValue
        )

    def test_tentacle_simulation_matches_anim_speed(self) -> None:
        # 40 = 1 / AnimSpeed 0.025; negative: no keyframe stretch (stretch 1 in generate).
        self.assertEqual(
            next((target.name, sim) for _, target, sim in SLOW_SIMULATIONS), ("LeviathanTentacleSlow.m3", 40)
        )
        model = death_model()
        retime_model(model, 1, 40)
        self.assertEqual(model.sequences[0].animEndInMS, 1000)
        self.assertEqual(model.ribbons[0].speed.initValue, 2.0 / 40)
        self.assertEqual(model.ribbons[0].gravity, 2.0 / 1600)

    def test_speed_up_named_clip_only(self) -> None:
        # Stand shrinks 3x; negative: the Walk clip and sequence keep their times.
        stand = clip("Stand_full")
        stand.sd3v = [sd3v([0, 33, 3000], 3000)]
        walk = clip("Walk_full")
        walk.sd3v = [sd3v([0, 3000], 3000)]
        model = model_of([sequence("Stand", 3000), sequence("Walk", 3000)], [stand, walk])
        self.assertEqual(speed_up_clips(model, ("Stand",), 3), 1)
        self.assertEqual(model.sequences[0].animEndInMS, 1000)
        self.assertEqual(stand.sd3v[0].frames, [0, 11, 1000])
        self.assertEqual(stand.sd3v[0].fend, 1000)
        self.assertEqual(model.sequences[1].animEndInMS, 3000)
        self.assertEqual(walk.sd3v[0].frames, [0, 3000])

    def test_speed_up_missing_clip_fails(self) -> None:
        with self.assertRaises(ValueError):
            speed_up_clips(model_of([], []), ("Stand",), 3)

    def test_leviathan_stand_is_three_times_faster(self) -> None:
        self.assertEqual([(t.name, n, f) for _, t, n, f in FAST_CLIPS], [("LeviathanSCOBA.m3", ("Stand",), 3)])

    @needs_built()
    def test_built_leviathan_stand_length(self) -> None:
        # Stock leviathan.m3: Stand 3000 ms, Walk 3000 ms, Spell 1833 ms.
        rows = frame_rows(map_path() / FAST_CLIPS[0][1])
        self.assertEqual(rows["Stand"]["dur"], 1000)
        self.assertEqual(rows["Walk"]["dur"], 3000)
        self.assertEqual(rows["Spell"]["dur"], 1833)

    def test_goliath_death_is_not_a_hand_copy(self) -> None:
        # The unit scale tool owns the Goliath death (2026-12-10); negative:
        # no hand copy of GoliathDeath is left.
        hand = [target for entry, target, _, _ in SLOW_DEATHS if "goliathdeath" in entry]
        self.assertEqual(hand, [])

    def test_child_stretch_below_one_fails(self) -> None:
        with self.assertRaises(ValueError):
            retime_model(death_model(), 4, 0)

    def test_missing_field_fails(self) -> None:
        model = death_model()
        del model.ribbons[0].gravity
        with self.assertRaises(ValueError):
            retime_model(model, 4)

    def test_stretch_below_one_fails(self) -> None:
        with self.assertRaises(ValueError):
            retime_model(death_model(), 0)


class BuiltModelTest(unittest.TestCase):
    @needs_built()
    def test_built_death_is_stretched(self) -> None:
        for _, relative, stretch, _ in SLOW_DEATHS:
            rows = frame_rows(map_path() / relative)
            self.assertTrue(rows)
            for name, row in rows.items():
                self.assertTrue(name.startswith("Death"), name)
                self.assertEqual(row["dur"] % stretch, 0, name)
                self.assertGreaterEqual(row["dur"], 1000 * stretch, name)

    @needs_built()
    def test_built_goliath_death_is_two_times_stock(self) -> None:
        # Stock GoliathDeath.m3: Death 6667 ms, Death 01 5000 ms, Death 02 5000 ms.
        rows = frame_rows(map_path() / GOLIATH_SLOW)
        self.assertEqual(
            {name: row["dur"] for name, row in rows.items()}, {"Death": 13334, "Death 01": 10000, "Death 02": 10000}
        )


class HdCopyTest(unittest.TestCase):
    """The HD texture step points a CModel at a copy of the generated model."""

    def test_a_generated_model_and_its_hd_copy_are_accepted(self) -> None:
        value = str(SLOW_DEATHS[0][1]).replace("/", "\\")
        name = value.rsplit("\\", 1)[-1]
        self.assertEqual(validate_slow_deaths.generated_value(value), value)
        self.assertEqual(validate_slow_deaths.generated_value(validate_slow_deaths.HD_COPIES + name), value)
        self.assertEqual(validate_slow_deaths.stretch_of(validate_slow_deaths.HD_COPIES + name), SLOW_DEATHS[0][2])

    def test_another_model_is_not_accepted(self) -> None:
        self.assertIsNone(validate_slow_deaths.generated_value("Assets\\Units\\Terran\\Stock\\StockDeath.m3"))
        self.assertIsNone(validate_slow_deaths.generated_value(validate_slow_deaths.HD_COPIES + "StockDeath.m3"))
        self.assertIsNone(validate_slow_deaths.generated_value(None))


# A check of the map, the CModel it reads, the model value that CModel must hold.
type Case = tuple[Callable[[Path], None], str, str]


class HdCopyOfARequiredModelTest(unittest.TestCase):
    """A CModel that must use a generated model may name the HD copy of it. The copy is then checked itself."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.map_dir = Path(self.temp.name)
        self.checked: list[str] = []
        for name in ("check_simulation", "check_clips"):
            patch = mock.patch.object(validate_slow_deaths, name, self.record)
            patch.start()
            self.addCleanup(patch.stop)

    def record(self, _map_dir: Path, value: str, *_names: tuple[str, ...]) -> None:
        self.checked.append(value)

    def catalog(self, model_id: str, value: str) -> None:
        folder = self.map_dir / validate_slow_deaths.GAMEDATA
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "ModelData.xml").write_text(
            f'<Catalog><CModel id="{model_id}"><Model value="{value}"/></CModel></Catalog>', encoding="utf-8"
        )

    def cases(self) -> tuple[Case, ...]:
        return (
            (validate_slow_deaths.check_slow_simulations, *validate_slow_deaths.SLOW_SIMULATION_MODELS[0]),
            (validate_slow_deaths.check_fast_clips, *validate_slow_deaths.FAST_CLIP_MODELS[0]),
        )

    def test_the_generated_model_is_accepted(self) -> None:
        for check, model_id, value in self.cases():
            self.catalog(model_id, value)
            check(self.map_dir)
            self.assertIn(value, self.checked)

    def test_its_hd_copy_is_accepted_and_checked_itself(self) -> None:
        for check, model_id, value in self.cases():
            copy = validate_slow_deaths.HD_COPIES + value.rsplit("\\", 1)[-1]
            self.catalog(model_id, copy)
            check(self.map_dir)
            self.assertIn(copy, self.checked, "the game shows the copy")

    def test_another_model_and_the_copy_of_another_model_are_refused(self) -> None:
        for check, model_id, _value in self.cases():
            for other in ("Assets\\Units\\Terran\\Stock\\Stock.m3", validate_slow_deaths.HD_COPIES + "Stock.m3", ""):
                self.catalog(model_id, other)
                with self.assertRaises(SystemExit, msg=f"{model_id}: {other}"):
                    check(self.map_dir)


if __name__ == "__main__":
    unittest.main()
