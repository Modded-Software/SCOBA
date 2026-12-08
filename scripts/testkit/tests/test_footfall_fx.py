from __future__ import annotations

import itertools
import unittest
import xml.etree.ElementTree as ET

from footfall.fx import (
    FOOTFALL_UNITS,
    NO_ADDON,
    Foot,
    FootfallUnit,
    HasPoint,
    add_points,
    event_name,
    filters_xml,
    fx_actors_xml,
    fx_models_xml,
    merge_block,
    model_events_xml,
    sound_xml,
    unit_on_xml,
)
from testkit.tests import m3make
from validate_assets import double_status_terms
from vendor.m3addon import m3

TEMPLATE_X = 1.0
TEMPLATE_INDEX = 4
TEMPLATE_BONES = 5
QUEEN_FEET = 6
QUEEN_EVENTS = 7
EFFECTS_PER_FOOT = 4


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


FEET = (
    Foot(bone="Bone Foot L", tag="Left"),
    Foot(bone="Bone Foot R", tag="Right"),
    Foot(bone="Bone Leg", tag="03"),
)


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


class AddPointsTest(unittest.TestCase):
    def test_each_point_has_own_bone_under_foot(self) -> None:
        model = fake_model()
        add_points(model, FEET)
        names = [b.name for b in model.bones]
        for foot in FEET:
            point = next(p for p in model.attachmentPoints if p.name == foot.point)
            self.assertEqual(names[point.boneIndex], foot.point)
            self.assertEqual(model.bones[point.boneIndex].parent, names.index(foot.bone))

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


class TableTest(unittest.TestCase):
    def test_goliath_two_feet_queen_six(self) -> None:
        feet = {spec.unit: len(spec.feet) for spec in FOOTFALL_UNITS}
        # The custom Alt+4 Viking left (operator 2026-12-07): no entry for it.
        self.assertEqual(feet, {"Goliath": 2, "Queen": 6})

    def test_thumps_and_own_ids_of_a_spec(self) -> None:
        goliath = unit("Goliath")
        spec = goliath.model_copy(
            update={
                "unit": "Stomper",
                "feet": (Foot(bone="Bone_A", tag="01"), Foot(bone="Bone_B", tag="02")),
                "model": "StomperModel",
                "actors": ("StomperActor",),
                "thumps": ("Thor_Land",),
            }
        )
        # One layered thump per foot, each gated by the footfall status.
        thumps = [o for o in unit_ons(spec, "V") if "FootThump" in attr(o, "Send")]
        self.assertEqual(len(thumps), len(spec.feet))
        self.assertTrue(all("IsStatus ScobaFootFx 1" in attr(o, "Terms") for o in thumps))
        defined = {attr(e, "id") for e in parse(fx_actors_xml(spec))}
        self.assertLessEqual({attr(o, "Send").split(" ", 1)[1] for o in thumps}, defined)
        self.assertEqual(spec.model_id, "StomperModel")
        self.assertEqual(spec.actor_ids, ("StomperActor",))
        # Negative: no thump without the field. Defaults: the name key is
        # the model and actor id.
        self.assertFalse([o for o in unit_ons(goliath, "V") if "FootThump" in attr(o, "Send")])
        self.assertEqual((goliath.model_id, goliath.actor_ids), ("Goliath", ("Goliath",)))

    def test_queen_lighter_and_smaller_than_goliath(self) -> None:
        goliath, queen = unit("Goliath"), unit("Queen")
        self.assertLess(queen.dust[1], goliath.dust[0])
        self.assertLess(queen.splash[1], goliath.splash[0])
        self.assertLess(queen.sound.volume[1], goliath.sound.volume[0])
        self.assertNotEqual(queen.sound.files, goliath.sound.files)

    def test_attach_points_unique_per_unit(self) -> None:
        for spec in FOOTFALL_UNITS:
            points = [f.point for f in spec.feet]
            self.assertEqual(len(points), len(set(points)), spec.unit)

    def test_left_right_use_stock_filters_index_gets_own(self) -> None:
        self.assertEqual(Foot(bone="b", tag="Left").filter_id("Goliath"), "AMFilterHardpointLeft")
        self.assertEqual(Foot(bone="b", tag="04").filter_id("Queen"), "ScobaAMFilterQueenFoot04")


class XmlTest(unittest.TestCase):
    spec = unit("Queen")

    def test_events_one_per_contact(self) -> None:
        times = [[0.1, 0.5], [0.2], [0.3], [0.4], [0.6], [0.7]]
        events = parse(model_events_xml(self.spec, times)).findall("Events")
        self.assertEqual(len(events), QUEEN_EVENTS)
        self.assertEqual([attr(found(e, "Name"), "value") for e in events][:2], [event_name(0)] * 2)
        self.assertTrue(all(attr(found(e, "Type"), "value") == "Custom" for e in events))

    def test_index_filter_selects_hardpoint_index(self) -> None:
        filters = parse(filters_xml(self.spec)).findall("CAttachMethodFilter")
        self.assertEqual(len(filters), QUEEN_FEET)
        keys = filters[2].findall("Keys")
        self.assertEqual([(k.get("Keyword"), k.get("Index")) for k in keys], [("Hardpoint", "3")])
        self.assertEqual(filters_xml(unit("Goliath")), "")  # negative: stock filters, none added

    def test_every_created_actor_is_defined(self) -> None:
        defined = {attr(e, "id") for e in parse(fx_actors_xml(self.spec))}
        ons = unit_ons(self.spec, "Queen")
        created = {attr(o, "Send").split(" ", 1)[1] for o in ons if attr(o, "Send").startswith("Create ")}
        self.assertTrue(created)
        self.assertLessEqual(created, defined)

    def test_splash_only_in_water_dust_only_dry_sound_always(self) -> None:
        ons = unit_ons(self.spec, "Queen")
        first = [o for o in ons if f"ModelEventName {event_name(0)}" in attr(o, "Terms")]
        by_send = {attr(o, "Send"): attr(o, "Terms") for o in first}
        self.assertIn("IsStatus ScobaFootGround 2", by_send["Create QueenFootSplash1"])
        self.assertIn("IsStatus ScobaFootGround 1", by_send["Create QueenFootDust1"])
        self.assertNotIn("ScobaFootGround", by_send["Create QueenFootSound1"])
        # Negative: no engine water-material gate (it stopped all splashes).
        self.assertFalse([o for o in ons if "TerrainPhysicsMaterial" in attr(o, "Terms")])

    def test_every_effect_needs_the_script_switch(self) -> None:
        ons = unit_ons(self.spec, "Queen")
        effects = [o for o in ons if attr(o, "Send").startswith("Create QueenFoot")]
        self.assertEqual(len(effects), EFFECTS_PER_FOOT * len(self.spec.feet))
        for o in effects:
            send = attr(o, "Send")
            gate = (
                "IsStatus ScobaFootGround "
                if ("FootDust" in send or "FootSplash" in send)
                else "IsStatus ScobaFootFx 1"
            )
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

    def test_effect_models_and_sound(self) -> None:
        models = parse(fx_models_xml(self.spec))
        dust = found(models, "CModel[@id='QueenFootDust']")
        self.assertEqual(attr(found(dust, "ScaleMin"), "value").split(",")[0], f"{self.spec.dust[0]:.6f}")
        sound = found(parse(sound_xml(self.spec)), "CSound[@id='QueenFootstep']")
        self.assertEqual(len(sound.findall("AssetArray")), len(self.spec.sound.files))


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
