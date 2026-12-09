from __future__ import annotations

import itertools
import re
import unittest
import xml.etree.ElementTree as ET

from footfall.build import (
    STOCK,
    event_anim,
    filters_xml,
    fx_actors_xml,
    fx_models_xml,
    merge_block,
    model_events_xml,
    site_ops_xml,
    sound_xml,
    unit_on_xml,
)
from footfall.fx import (
    FOOTFALL_UNITS,
    HARDPOINT_LAST,
    KINDS,
    LARGE,
    MEDIUM,
    NO_ADDON,
    SIZES,
    SMALL,
    FootfallUnit,
    FootSize,
    HasPoint,
    TooManyFeet,
    add_points,
    event_name,
    filter_id,
    foot_count,
    foot_point,
    site_op,
)
from mapgen.water_splashes import NON_SPLASH_ACTORS
from project_root import project_root
from testkit.tests import m3make
from validate_assets import double_status_terms
from vendor.m3addon import m3

TEMPLATE_X = 1.0
TEMPLATE_INDEX = 4
TEMPLATE_BONES = 5
QUEEN_FEET = 6
QUEEN_EVENTS = 7
EFFECTS_PER_FOOT = 4  # splash, dust, sound, ripple: one sound layer
LARGE_LAYERS = 2
EIGHT_LEGS = 8
ENGINE_HARDPOINTS = 19  # the engine names Ref_Hardpoint 01 to 19 and no more
COLOSSUS_HARDPOINTS = 4  # the stock model with the most: Ref_Hardpoint 01..04
LEGAL_POINT = re.compile(r"Ref_Hardpoint (0[1-9]|1[0-9])")
STOMP = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "systems" / "stomp.galaxy"


def bone(name: str, parent: int, ids: itertools.count[int]) -> m3.BONE:
    made = m3make.new("BONE")
    made.name = name
    made.parent = parent
    for value in (made.location.initValue, made.location.nullValue):
        value.x, value.y, value.z = TEMPLATE_X, 2.0, 3.0
    for quat in (made.rotation.initValue, made.rotation.nullValue):
        quat.x = quat.y = quat.z = quat.w = 0.5
    for track in (made.location, made.rotation, made.scale, made.ar1):
        track.header.animId = next(ids)
    return made


FEET = ("Bone Foot L", "Bone Foot R", "Bone Leg")


def fake_model() -> m3.MODL:
    ids = itertools.count(1)
    model = m3make.new("MODL")
    model.bones = [
        bone("Bone Root", -1, ids),
        bone("Bone Foot L", 0, ids),
        bone("Bone Foot R", 0, ids),
        bone("Bone Leg", 0, ids),
        bone("Ref_Center", 0, ids),
    ]
    model.absoluteInverseBoneRestPositions = [m3make.new("IREF") for _ in range(TEMPLATE_BONES)]
    point = m3make.new("ATT_")
    point.name = "Ref_Center"
    point.boneIndex = TEMPLATE_INDEX
    model.attachmentPoints = [point]
    model.attachmentPointAddons = [NO_ADDON]
    return model


def unit(name: str) -> FootfallUnit:
    for spec in FOOTFALL_UNITS:
        if spec.unit == name:
            return spec
    raise AssertionError(name)


def parse(entries: str) -> ET.Element:
    return ET.fromstring("<Catalog>" + entries + "</Catalog>")


def found(node: ET.Element, path: str) -> ET.Element:
    hit = node.find(path)
    if hit is None:
        raise AssertionError(path)
    return hit


def attr(node: ET.Element, name: str) -> str:
    value = node.get(name)
    if value is None:
        raise AssertionError(name)
    return value


def unit_ons(spec: FootfallUnit, actor: str) -> list[ET.Element]:
    root = parse(f'<CActorUnit id="{actor}">' + unit_on_xml(spec, actor) + "</CActorUnit>")
    return found(root, "CActorUnit").findall("On")


def created(ons: list[ET.Element]) -> set[str]:
    return {attr(o, "Send").split(" ", 1)[1] for o in ons if attr(o, "Send").startswith("Create ")}


def shared_ids(size: FootSize, feet: int) -> set[str]:
    return {attr(e, "id") for e in parse(fx_actors_xml(size, feet))}


class AddPointsTest(unittest.TestCase):
    def test_each_point_has_own_bone_under_foot(self) -> None:
        model = fake_model()
        add_points(model, FEET)
        names = [b.name for b in model.bones]
        for i, foot in enumerate(FEET):
            point = next(p for p in model.attachmentPoints if p.name == foot_point(i))
            self.assertEqual(names[point.boneIndex], foot_point(i))
            self.assertEqual(model.bones[point.boneIndex].parent, names.index(foot))

    def test_new_bone_is_zero_offset_identity(self) -> None:
        model = fake_model()
        add_points(model, FEET)
        new = model.bones[-1]
        loc, rot = new.location.initValue, new.rotation.initValue
        self.assertEqual((loc.x, loc.y, loc.z), (0.0, 0.0, 0.0))
        self.assertEqual((rot.x, rot.y, rot.z, rot.w), (0.0, 0.0, 0.0, 1.0))

    def test_template_bone_unchanged(self) -> None:
        model = fake_model()
        add_points(model, FEET)
        self.assertEqual(model.bones[TEMPLATE_INDEX].location.initValue.x, TEMPLATE_X)
        self.assertEqual(model.bones[TEMPLATE_INDEX].name, "Ref_Center")

    def test_new_anim_ids_unique(self) -> None:
        model = fake_model()
        add_points(model, FEET)
        ids = [t.header.animId for b in model.bones for t in (b.location, b.rotation, b.scale, b.ar1)]
        self.assertEqual(len(ids), len(set(ids)))

    def test_counts_stay_parallel(self) -> None:
        model = fake_model()
        add_points(model, FEET)
        self.assertEqual(len(model.absoluteInverseBoneRestPositions), len(model.bones))
        self.assertEqual(len(model.attachmentPointAddons), len(model.attachmentPoints))

    def test_second_run_rejected(self) -> None:
        model = fake_model()
        add_points(model, FEET)
        with self.assertRaises(HasPoint):
            add_points(model, FEET)

    def test_a_model_with_stock_hardpoints_keeps_them(self) -> None:
        # The Colossus has Ref_Hardpoint 01..04: a foot never takes a stock name.
        model = fake_model()
        ids = itertools.count(100)
        for n in range(1, 5):
            model.bones.append(bone(f"Ref_Hardpoint {n:02d}", 0, ids))
            model.absoluteInverseBoneRestPositions.append(m3make.new("IREF"))
        stock = {b.name for b in model.bones}
        added = [name for name, _index in add_points(model, FEET)]
        self.assertEqual(added, [foot_point(i) for i in range(len(FEET))])
        self.assertFalse(stock & set(added))


class TableTest(unittest.TestCase):
    def test_goliath_two_feet_queen_six(self) -> None:
        feet = {spec.unit: len(spec.feet) for spec in FOOTFALL_UNITS}
        # The custom Alt+4 Viking left (operator 2026-12-07): no entry for it.
        # The units above 2 supply (operator 2026-12-08): feet measured from their walk clips.
        want = {"Goliath": 2, "Queen": 6, "Thor": 2, "Ultralisk": 4, "Ravager": 6, "LurkerMP": 4, "SwarmHostMP": 4}
        # The ladder Viking on the ground, in by its scale (operator 2026-12-08).
        want["VikingAssault"] = 2
        # The map's hand-scaled walkers, by their scale patches (operator 2026-12-09).
        want |= {"Brakk": 4, "Mitosaurus": 4, "MitosaurusB": 4, "MitosaurusC": 4}
        self.assertEqual(feet, want)
        for spec in FOOTFALL_UNITS:
            self.assertEqual(len(set(spec.feet)), len(spec.feet), spec.unit)  # negative: no bone twice

    def test_the_build_extracts_every_rows_stock_model(self) -> None:
        self.assertEqual(set(STOCK), {e for spec in FOOTFALL_UNITS for e in (spec.entry, spec.anims) if e})
        self.assertEqual(len(set(STOCK)), len(STOCK))  # negative: no model twice (Mitosaurus A/B/C share one)
        # Brakk's clips are in its RequiredAnims file; no other row names one.
        self.assertEqual([s.unit for s in FOOTFALL_UNITS if s.anims], ["Brakk"])

    def test_queen_small_goliath_medium_large_exists(self) -> None:
        # Operator 2026-12-08: small (Queen), medium (Goliath), large (new).
        self.assertIs(unit("Queen").size, SMALL)
        self.assertIs(unit("Goliath").size, MEDIUM)
        self.assertEqual([size.name for size in SIZES], ["Small", "Medium", "Large"])
        self.assertEqual({spec.unit for spec in FOOTFALL_UNITS if spec.size is LARGE}, {"Thor", "Ultralisk"})

    def test_the_thor_row_covers_both_modes(self) -> None:
        # Thor and ThorAP share one actor and one model (hit_volumes.json).
        thor = unit("Thor")
        self.assertEqual(thor.unit_types, ("Thor", "ThorAP"))
        self.assertEqual((thor.model_id, thor.actor_ids), ("Thor", ("Thor",)))
        self.assertEqual(unit("Queen").unit_types, ("Queen",))  # default: the unit alone

    def test_sizes_grow_and_get_louder(self) -> None:
        for smaller, larger in itertools.pairwise(SIZES):
            self.assertLess(smaller.dust[1], larger.dust[0])
            self.assertLess(smaller.splash[1], larger.splash[0])
            self.assertLess(smaller.ripple[1], larger.ripple[0])
            self.assertLess(smaller.sounds[0].volume[1], larger.sounds[0].volume[0])
        self.assertNotEqual(SMALL.sounds[0].files, MEDIUM.sounds[0].files)

    def test_large_layers_two_sounds_louder_than_medium(self) -> None:
        # Operator 2026-12-08: "layer two with higher volume".
        self.assertEqual(len(LARGE.sounds), LARGE_LAYERS)
        self.assertNotEqual(LARGE.sounds[0].files, LARGE.sounds[1].files)
        for layer in LARGE.sounds:
            self.assertGreaterEqual(layer.volume[0], MEDIUM.sounds[0].volume[1])
        # Negative: the other sizes have one layer.
        self.assertEqual([len(size.sounds) for size in (SMALL, MEDIUM)], [1, 1])

    def test_ids_differ_between_sizes(self) -> None:
        ids = [size.model_id(kind) for size in SIZES for kind in KINDS]
        ids += [size.sound_id(layer) for size in SIZES for layer in range(len(size.sounds))]
        ids += [i for size in SIZES for i in shared_ids(size, QUEEN_FEET)]
        self.assertEqual(len(ids), len(set(ids)))

    def test_foot_points_are_engine_names_clear_of_stock_hardpoints(self) -> None:
        # crushtest/20261208-160153: Ref_Hardpoint 21 and up is no engine name;
        # every dust played at the unit origin.
        self.assertEqual(HARDPOINT_LAST, ENGINE_HARDPOINTS)
        self.assertEqual([foot_point(i) for i in range(2)], ["Ref_Hardpoint 19", "Ref_Hardpoint 18"])
        points = [foot_point(i) for i in range(ENGINE_HARDPOINTS)]
        self.assertEqual(len(points), len(set(points)))
        for point in points:
            self.assertRegex(point, LEGAL_POINT)
        # An eight-legged unit stays above the Colossus's stock points.
        stock = {f"Ref_Hardpoint {n:02d}" for n in range(1, COLOSSUS_HARDPOINTS + 1)}
        self.assertFalse(stock & {foot_point(i) for i in range(EIGHT_LEGS)})

    def test_a_foot_beyond_the_engine_names_is_refused(self) -> None:
        with self.assertRaises(TooManyFeet):
            foot_point(ENGINE_HARDPOINTS)
        with self.assertRaises(TooManyFeet):
            filters_xml(ENGINE_HARDPOINTS + 1)
        with self.assertRaises(TooManyFeet):
            foot_point(-1)

    def test_shared_actors_cover_the_unit_with_the_most_legs(self) -> None:
        self.assertEqual(foot_count(), QUEEN_FEET)
        spider = unit("Queen").model_copy(update={"unit": "Spider", "feet": tuple(f"Leg{i}" for i in range(8))})
        self.assertEqual(foot_count((*FOOTFALL_UNITS, spider)), EIGHT_LEGS)
        self.assertEqual(foot_count(()), 0)

    def test_own_model_and_actor_ids_of_a_spec(self) -> None:
        goliath = unit("Goliath")
        spec = goliath.model_copy(update={"unit": "Stomper", "model": "StomperModel", "actors": ("StomperActor",)})
        self.assertEqual((spec.model_id, spec.actor_ids), ("StomperModel", ("StomperActor",)))
        # Defaults: the unit names its model and actor.
        self.assertEqual((goliath.model_id, goliath.actor_ids), ("Goliath", ("Goliath",)))

    def test_every_footfall_actor_keeps_engine_ripples_off(self) -> None:
        for spec in FOOTFALL_UNITS:
            for actor in spec.actor_ids:
                self.assertIn(actor, NON_SPLASH_ACTORS)
        self.assertNotIn("Marine", NON_SPLASH_ACTORS)  # negative: a unit without a row

    def test_no_hand_written_stomp_row(self) -> None:
        # The rows are generated from the table (test_footfall_roster.py);
        # negative: a hand row in systems/stomp.galaxy could name a unit without one.
        calls = re.findall(r'gf_StompConfig\("(\w+)"', STOMP.read_text(encoding="utf-8"))
        self.assertEqual(calls, [])


class SharedXmlTest(unittest.TestCase):
    def test_one_filter_and_site_op_per_foot_index(self) -> None:
        filters = parse(filters_xml(QUEEN_FEET)).findall("CAttachMethodFilter")
        self.assertEqual([attr(f, "id") for f in filters], [filter_id(i) for i in range(QUEEN_FEET)])
        keys = filters[2].findall("Keys")
        self.assertEqual([(k.get("Keyword"), k.get("Index")) for k in keys], [("Hardpoint", str(HARDPOINT_LAST - 2))])
        ops = parse(site_ops_xml(QUEEN_FEET)).findall("CActorSiteOpAttach")
        self.assertEqual([attr(o, "id") for o in ops], [site_op(i) for i in range(QUEEN_FEET)])
        for i, op in enumerate(ops):
            self.assertEqual(attr(found(op, "AttachQuery"), "Methods"), filter_id(i))
            self.assertEqual(attr(found(op, "HoldPosition"), "value"), "1")
        self.assertEqual(filters_xml(0), "")  # negative: no feet, no entries

    def test_actors_per_size_kind_and_foot(self) -> None:
        for size in SIZES:
            root = parse(fx_actors_xml(size, QUEEN_FEET))
            self.assertEqual(len(root), QUEEN_FEET * (len(KINDS) + len(size.sounds)), size.name)
            for i in range(QUEEN_FEET):
                for kind in KINDS:
                    actor = found(root, f"CActorModel[@id='{size.actor_id(kind, i)}']")
                    self.assertEqual(attr(found(actor, "Model"), "value"), size.model_id(kind))
                    self.assertTrue(attr(found(actor, "HostSiteOps"), "Ops").startswith(site_op(i) + " "))
                for layer in range(len(size.sounds)):
                    sound = found(root, f"CActorSound[@id='{size.sound_actor_id(layer, i)}']")
                    self.assertEqual(attr(found(sound, "Sound"), "value"), size.sound_id(layer))

    def test_effect_models_and_sounds(self) -> None:
        for size in SIZES:
            models = parse(fx_models_xml(size))
            dust = found(models, f"CModel[@id='{size.model_id('Dust')}']")
            self.assertEqual(attr(found(dust, "ScaleMin"), "value").split(",")[0], f"{size.dust[0]:.6f}")
            self.assertEqual(attr(found(dust, "ScaleMax"), "value").split(",")[0], f"{size.dust[1]:.6f}")
            sounds = parse(sound_xml(size)).findall("CSound")
            self.assertEqual([attr(s, "id") for s in sounds], [size.sound_id(k) for k in range(len(size.sounds))])
            for sound, layer in zip(sounds, size.sounds, strict=True):
                self.assertEqual(len(sound.findall("AssetArray")), len(layer.files))


class UnitXmlTest(unittest.TestCase):
    spec = unit("Queen")

    def test_events_one_per_contact(self) -> None:
        times = [[0.1, 0.5], [0.2], [0.3], [0.4], [0.6], [0.7]]
        events = parse(model_events_xml(self.spec, times)).findall("Events")
        self.assertEqual(len(events), QUEEN_EVENTS)
        self.assertEqual([attr(found(e, "Name"), "value") for e in events][:2], [event_name(0)] * 2)
        self.assertTrue(all(attr(found(e, "Type"), "value") == "Custom" for e in events))

    def test_event_clip_names_are_comma_tokens_action_first(self) -> None:
        self.assertEqual(event_anim("Walk"), "Walk")
        self.assertEqual(event_anim("Cover Walk"), "Walk,Cover")  # Brakk (stock: Stand,Cover,02)
        brakk = next(s for s in FOOTFALL_UNITS if s.unit == "Brakk")
        events = parse(model_events_xml(brakk, [[0.1]])).findall("Events")
        self.assertEqual(attr(found(events[0], "Anim"), "value"), "Walk,Cover")
        # Negative: no event names a clip with a space.
        self.assertNotIn("Cover Walk", model_events_xml(brakk, [[0.1]]))

    def test_every_created_actor_is_a_shared_actor_of_its_size(self) -> None:
        for spec in FOOTFALL_UNITS:
            made = created(unit_ons(spec, spec.unit))
            self.assertTrue(made)
            self.assertLessEqual(made, shared_ids(spec.size, foot_count()), spec.unit)
            # Negative: nothing of another size, nothing named after the unit.
            for other in SIZES:
                if other is not spec.size:
                    self.assertFalse(made & shared_ids(other, foot_count()), spec.unit)
            self.assertFalse([name for name in made if name.startswith(spec.unit)])

    def test_two_units_of_one_size_play_the_same_actors(self) -> None:
        goliath = unit("Goliath")
        twin = goliath.model_copy(update={"unit": "Stomper"})
        self.assertEqual(created(unit_ons(goliath, "Goliath")), created(unit_ons(twin, "Stomper")))

    def test_a_large_unit_plays_both_sound_layers_per_foot(self) -> None:
        spec = unit("Goliath").model_copy(update={"unit": "Stomper", "size": LARGE})
        ons = unit_ons(spec, "Stomper")
        for i in range(len(spec.feet)):
            step = [o for o in ons if f"ModelEventName {event_name(i)};" in attr(o, "Terms")]
            sounds = [attr(o, "Send") for o in step if "Sound" in attr(o, "Send")]
            self.assertEqual(sounds, [f"Create {LARGE.sound_actor_id(layer, i)}" for layer in range(LARGE_LAYERS)])
        self.assertLessEqual(created(ons), shared_ids(LARGE, len(spec.feet)))
        self.assertEqual(double_status_terms(parse(f'<CActorUnit id="S">{unit_on_xml(spec, "S")}</CActorUnit>')), [])

    def test_splash_only_in_water_dust_only_dry_sound_always(self) -> None:
        ons = unit_ons(self.spec, "Queen")
        first = [o for o in ons if f"ModelEventName {event_name(0)};" in attr(o, "Terms")]
        by_send = {attr(o, "Send"): attr(o, "Terms") for o in first}
        self.assertIn("IsStatus ScobaFootGround 2", by_send[f"Create {SMALL.actor_id('Splash', 0)}"])
        self.assertIn("IsStatus ScobaFootGround 1", by_send[f"Create {SMALL.actor_id('Dust', 0)}"])
        self.assertNotIn("ScobaFootGround", by_send[f"Create {SMALL.sound_actor_id(0, 0)}"])
        # Negative: no engine water-material gate (it stopped all splashes).
        self.assertFalse([o for o in ons if "TerrainPhysicsMaterial" in attr(o, "Terms")])

    def test_every_effect_needs_the_script_switch(self) -> None:
        ons = unit_ons(self.spec, "Queen")
        effects = [o for o in ons if attr(o, "Send").startswith("Create ScobaFoot")]
        self.assertEqual(len(effects), EFFECTS_PER_FOOT * len(self.spec.feet))
        for o in effects:
            send = attr(o, "Send")
            gate = "IsStatus ScobaFootGround " if ("Dust" in send or "Splash" in send) else "IsStatus ScobaFootFx 1"
            self.assertIn(gate, attr(o, "Terms"))
        # The actor starts with both switches off.
        starts = {o.get("Send") for o in ons if o.get("Terms") == "ActorCreation"}
        self.assertIn("StatusSet ScobaFootFx 0", starts)
        self.assertIn("StatusSet ScobaFootGround 0", starts)

    def test_one_status_term_per_event(self) -> None:
        # The engine drops an event with two IsStatus terms at map load
        # ("Has event without a triggering message", 2026-11-18).
        for spec in FOOTFALL_UNITS:
            root = parse(f'<CActorUnit id="{spec.unit}">' + unit_on_xml(spec, spec.unit) + "</CActorUnit>")
            self.assertEqual(double_status_terms(root), [], spec.unit)

    def test_double_status_check_finds_a_bad_event(self) -> None:
        bad = parse(
            '<CActorUnit id="X"><On Terms="ModelEvent; IsStatus A 1; IsStatus B 0" Send="Create D"/>'
            '<On Terms="ModelEvent; IsStatus A 1" Send="Create E"/></CActorUnit>'
        )
        self.assertEqual(double_status_terms(bad), ["X: ModelEvent; IsStatus A 1; IsStatus B 0 -> Create D"])

    def test_engine_ripples_switched_off(self) -> None:
        ons = unit_ons(self.spec, "Queen")
        off = {o.get("Terms") for o in ons if o.get("Send") == "TerrainSquibDeactivate"}
        self.assertEqual(off, {"ActorCreation", "UnitBirth.Queen"})


class MergeTest(unittest.TestCase):
    def test_existing_block_keeps_fields_and_gains_inner(self) -> None:
        text = '<Catalog>\n    <CModel id="Goliath">\n        <ScaleMax value="1"/>\n    </CModel>\n</Catalog>\n'
        out = merge_block(text, "CModel", "Goliath", "        <Events/>\n")
        node = found(ET.fromstring(out), "CModel[@id='Goliath']")
        self.assertIsNotNone(node.find("ScaleMax"))
        self.assertIsNotNone(node.find("Events"))
        self.assertEqual(len(ET.fromstring(out).findall("CModel")), 1)

    def test_missing_block_appended(self) -> None:
        out = merge_block("<Catalog>\n</Catalog>\n", "CModel", "Queen", "        <Events/>\n")
        self.assertIsNotNone(ET.fromstring(out).find("CModel[@id='Queen']/Events"))

    def test_other_ids_untouched(self) -> None:
        text = '<Catalog>\n    <CModel id="GoliathDeath">\n    </CModel>\n</Catalog>\n'
        out = merge_block(text, "CModel", "Goliath", "        <Events/>\n")
        root = ET.fromstring(out)
        self.assertIsNone(root.find("CModel[@id='GoliathDeath']/Events"))
        self.assertIsNotNone(root.find("CModel[@id='Goliath']/Events"))


if __name__ == "__main__":
    unittest.main()
