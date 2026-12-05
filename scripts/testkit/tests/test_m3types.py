from __future__ import annotations

import unittest

from m3types import generate
from project_root import project_root
from vendor.m3addon import m3


def history(name: str, *fields: m3.Field) -> m3.M3StructureHistory:
    return m3.M3StructureHistory(name, {}, list(fields))


class DeclarationsTest(unittest.TestCase):
    def test_the_pyi_is_the_generated_one(self) -> None:
        pyi = (project_root() / generate.PYI).read_text()
        self.assertEqual(pyi, generate.render(m3.structures), "run make m3-types")

    def test_the_model_and_its_lists_are_typed(self) -> None:
        text = generate.structure_class(m3.structures["MODL"])
        self.assertIn("    bones: list[BONE]\n", text)
        self.assertIn("    modelName: str | None\n", text)
        self.assertIn("    vertices: bytearray\n", text)

    def test_a_vertex_format_has_its_fields(self) -> None:
        text = generate.structure_class(m3.structures["VertexFormat0x182007d"])
        self.assertIn("    position: VEC3\n", text)
        self.assertIn("    boneLookupIndex0: int\n", text)

    def test_primitives_get_no_class(self) -> None:
        pyi = generate.render(m3.structures)
        for name in ("CHAR", "U8__", "REAL", "I32_", "FLAG"):
            self.assertNotIn(f"\nclass {name}(", pyi)

    def test_a_field_with_no_declared_type_fails(self) -> None:
        with self.assertRaises(generate.UnknownField):
            generate.structure_class(history("ODD_", m3.Field("odd", None, None)))

    def test_a_keyword_field_fails(self) -> None:
        with self.assertRaises(generate.BadName):
            generate.structure_class(history("KEYW", m3.TagField("from", None, None)))

    def test_a_field_that_hides_a_member_fails(self) -> None:
        with self.assertRaises(generate.ShadowedName):
            generate.structure_class(history("HIDE", m3.TagField("structureDescription", None, None)))

    def test_a_structure_with_a_declared_type_name_fails(self) -> None:
        with self.assertRaises(generate.TakenName):
            generate.render({"Field": history("Field")})

    def test_the_header_names(self) -> None:
        self.assertTrue(
            {"Field", "M3Structure", "StrPath", "Instances", "loadModel", "structures"} <= generate.HEADER_NAMES
        )


if __name__ == "__main__":
    unittest.main()
