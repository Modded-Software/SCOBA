"""Host tests for scripts/mapgen/loading_screen.py (REQ-LOADING-SCREEN)."""

from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

import workpaths
from mapbuild.terrain import expand_document_header, expand_mapinfo
from mapgen import loading_screen as ls
from project_root import project_root
from testkit.map_builder import patch_mapinfo

from .built_map import BuiltMapCase

SRC = project_root() / "src" / "SCOBA.SC2Map"


def source_strings() -> dict[str, dict[str, str]]:
    return {locale: ls.read_strings(SRC, locale) for locale in ls.LOCALES}


class WaitForKeyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.data = (SRC / "MapInfo").read_bytes()

    def test_header(self) -> None:
        at = ls.header(self.data)
        self.assertEqual(at.version, 39)
        self.assertEqual(struct.unpack_from("<II", self.data, ls.SIZE_OFF), (128, 128))
        self.assertLessEqual(at.flags_off + 4, len(self.data))
        self.assertEqual(struct.unpack_from("<Q", self.data, ls.HASH_OFF)[0], ls.map_hash(self.data))

    def test_on_and_off(self) -> None:
        on = ls.set_wait_for_key(self.data, True)
        off = ls.set_wait_for_key(self.data, False)
        self.assertTrue(ls.wait_for_key(on))
        self.assertFalse(ls.wait_for_key(off))
        for data in (on, off):
            self.assertEqual(struct.unpack_from("<Q", data, ls.HASH_OFF)[0], ls.map_hash(data))
        # One set flag more: the check value is one lower.
        self.assertEqual(ls.map_hash(off) - ls.map_hash(on), 1)

    def test_only_flag_and_check_value_change(self) -> None:
        at = ls.header(self.data)
        on = ls.set_wait_for_key(self.data, True)
        off = ls.set_wait_for_key(self.data, False)
        self.assertEqual(len(on), len(off))
        changed = {i for i in range(len(on)) if on[i] != off[i]}
        allowed = set(range(ls.HASH_OFF, ls.HASH_OFF + 8)) | set(range(at.flags_off, at.flags_off + 4))
        self.assertTrue(changed)
        self.assertLessEqual(changed, allowed)
        other = struct.unpack_from("<I", on, at.flags_off)[0] ^ struct.unpack_from("<I", off, at.flags_off)[0]
        self.assertEqual(other, ls.WAIT_FOR_KEY)

    def test_idempotent_and_round_trip(self) -> None:
        on = ls.set_wait_for_key(self.data, True)
        self.assertEqual(ls.set_wait_for_key(on, True), on)
        self.assertEqual(ls.set_wait_for_key(ls.set_wait_for_key(on, False), True), on)

    def test_not_a_mapinfo(self) -> None:
        with self.assertRaises(SystemExit):
            ls.header(b"XXXX" + self.data[4:])

    def test_build_sets_it(self) -> None:
        # The build's own MapInfo step: 256 cells, new bounds, the wait on.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "MapInfo"
            expand_mapinfo(SRC / "MapInfo", out)
            data = out.read_bytes()
        at = ls.header(data)
        self.assertTrue(ls.wait_for_key(data))
        self.assertEqual(struct.unpack_from("<II", data, ls.SIZE_OFF), (256, 256))
        self.assertEqual(struct.unpack_from("<4i", data, at.bounds_off), (2, 3, 254, 254))
        self.assertEqual(struct.unpack_from("<Q", data, ls.HASH_OFF)[0], ls.map_hash(data))

    def test_test_map_clears_it(self) -> None:
        # A test map must enter the game by itself (testkit/map_builder).
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "MapInfo"
            path.write_bytes(ls.set_wait_for_key(self.data, True))
            patch_mapinfo(path)
            self.assertEqual(path.read_bytes(), ls.set_wait_for_key(self.data, False))


class LayoutTest(unittest.TestCase):
    """R-LOAD-8: MapInfo names the two-column loading layout."""

    def setUp(self) -> None:
        self.data = (SRC / "MapInfo").read_bytes()

    def test_source_names_none(self) -> None:
        self.assertEqual(ls.layout(self.data), "")

    def test_set_inserts_only_the_path(self) -> None:
        at = ls.header(self.data)
        out = ls.set_layout(self.data, ls.LAYOUT)
        self.assertEqual(ls.layout(out), ls.LAYOUT)
        self.assertEqual(out[: at.layout_off], self.data[: at.layout_off])
        self.assertEqual(out[at.layout_off + len(ls.LAYOUT) :], self.data[at.layout_off :])
        # The check value does not cover the path: it stays valid.
        self.assertEqual(struct.unpack_from("<Q", out, ls.HASH_OFF)[0], ls.map_hash(out))
        self.assertEqual(ls.wait_for_key(out), ls.wait_for_key(self.data))

    def test_round_trip(self) -> None:
        out = ls.set_layout(self.data, ls.LAYOUT)
        self.assertEqual(ls.set_layout(out, ls.LAYOUT), out)
        self.assertEqual(ls.set_layout(out, ""), self.data)

    def test_build_and_test_maps_name_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "MapInfo"
            expand_mapinfo(SRC / "MapInfo", out)
            self.assertEqual(ls.layout(out.read_bytes()), ls.LAYOUT)
            self.assertTrue(ls.wait_for_key(out.read_bytes()))
            # A test map keeps it: only the wait is cleared.
            patch_mapinfo(out)
            self.assertEqual(ls.layout(out.read_bytes()), ls.LAYOUT)
            self.assertFalse(ls.wait_for_key(out.read_bytes()))

    def test_the_layout_file_is_there_and_not_in_desc_index(self) -> None:
        layout = SRC / "Base.SC2Data" / ls.LAYOUT
        self.assertTrue(layout.is_file(), layout)
        index = (SRC / "Base.SC2Data" / "UI" / "Layout" / "DescIndex.SC2Layout").read_text(encoding="utf-8")
        # Negative: in DescIndex, the game would read it with no help of MapInfo.
        self.assertNotIn("ScobaLoading", index)


class DocumentHeaderTest(unittest.TestCase):
    """The game shows the text the DocumentHeader holds, not GameStrings.txt alone."""

    def setUp(self) -> None:
        self.data = (SRC / "DocumentHeader").read_bytes()
        self.strings = source_strings()

    def test_read_round_trip(self) -> None:
        prefix, entries = ls.read_document_header(self.data)
        self.assertEqual(len(entries), 172)
        self.assertEqual(ls.write_document_header(prefix, entries), self.data)
        self.assertIn(ls.HeaderEntry(key="DocInfo/Author", locale="zhTW", value="Blizzard Entertainment"), entries)

    def test_source_header_mismatch_fails(self) -> None:
        # The source header does not match the strings.
        errors = ls.check_document_header(self.data, self.strings)
        self.assertIn("DocumentHeader enUS DocInfo/Name differs from GameStrings", errors)
        self.assertIn("DocumentHeader enGB LoadingScreen/Tip: old text 'PAGE UP'", errors)

    def test_synced_header_matches_the_strings(self) -> None:
        synced = ls.sync_document_header(self.data, self.strings)
        self.assertEqual(ls.check_document_header(synced, self.strings), [])
        entries = {(e.key, e.locale): e.value for e in ls.read_document_header(synced)[1]}
        for locale in ls.LOCALES:
            for field in ls.FIELDS:
                self.assertEqual(entries[(field, locale)], self.strings[locale][field], f"{locale} {field}")
        self.assertEqual(ls.sync_document_header(synced, self.strings), synced)

    def test_only_enus_and_engb_fields_change(self) -> None:
        before = ls.read_document_header(self.data)
        after = ls.read_document_header(ls.sync_document_header(self.data, self.strings))
        self.assertEqual(before[0], after[0])
        old = {(e.key, e.locale): e.value for e in before[1]}
        new = {(e.key, e.locale): e.value for e in after[1]}
        changed = {k for k in new if old.get(k) != new[k]} | (old.keys() - new.keys())
        self.assertTrue(changed)
        self.assertLessEqual(changed, {(f, loc) for f in ls.FIELDS for loc in ls.LOCALES})
        # Negative: the player names keep their text in every locale.
        names = {k for k in old if k[0].startswith("MapInfo/Player")}
        self.assertTrue(names)
        self.assertEqual({k: new[k] for k in names}, {k: old[k] for k in names})
        self.assertEqual(new[("DocInfo/Author", "zhTW")], "SCOBA")

    def test_build_writes_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            map_dir = Path(tmp)
            (map_dir / "DocumentHeader").write_bytes(self.data)
            for locale in ls.LOCALES:
                rel = f"{locale}.SC2Data/LocalizedData/GameStrings.txt"
                (map_dir / rel).parent.mkdir(parents=True)
                (map_dir / rel).write_bytes((SRC / rel).read_bytes())
            expand_document_header(map_dir)
            self.assertEqual(ls.check_document_header((map_dir / "DocumentHeader").read_bytes(), self.strings), [])

    def test_not_a_document_header(self) -> None:
        with self.assertRaises(SystemExit):
            ls.read_document_header(b"XXXX" + self.data[4:])
        with self.assertRaises(SystemExit):
            ls.read_document_header(self.data[:-3])


class BuiltMapTest(BuiltMapCase):
    BUILT = (("MapInfo",),)

    def test_built_map_passes(self) -> None:
        self.assertEqual(ls.check(workpaths.path("SC2_BUILT_MAP")), [])

    def test_built_map_waits_for_a_key(self) -> None:
        data = (workpaths.path("SC2_BUILT_MAP") / "MapInfo").read_bytes()
        self.assertTrue(ls.wait_for_key(data))
        self.assertEqual(struct.unpack_from("<II", data, ls.SIZE_OFF), (256, 256))

    def test_built_map_without_the_flag_fails(self) -> None:
        # Negative: the validator sees a built map that would not wait.
        built = workpaths.path("SC2_BUILT_MAP")
        with tempfile.TemporaryDirectory() as tmp:
            map_dir = Path(tmp)
            for rel in (
                "MapInfo",
                "DocumentHeader",
                "Base.SC2Data/GameData/ButtonData.xml",
                *(f"{loc}.SC2Data/LocalizedData/GameStrings.txt" for loc in ls.LOCALES),
            ):
                (map_dir / rel).parent.mkdir(parents=True, exist_ok=True)
                (map_dir / rel).write_bytes((built / rel).read_bytes())
            (map_dir / "scripts").symlink_to(built / "scripts")
            self.assertEqual(ls.check(map_dir), [])
            (map_dir / "MapInfo").write_bytes(ls.set_wait_for_key((built / "MapInfo").read_bytes(), False))
            self.assertEqual(ls.check(map_dir), ["MapInfo: the wait for a key is off"])

    def test_built_map_with_a_bad_header_fails(self) -> None:
        built = workpaths.path("SC2_BUILT_MAP")
        with tempfile.TemporaryDirectory() as tmp:
            map_dir = Path(tmp)
            for rel in (
                "MapInfo",
                "Base.SC2Data/GameData/ButtonData.xml",
                *(f"{loc}.SC2Data/LocalizedData/GameStrings.txt" for loc in ls.LOCALES),
            ):
                (map_dir / rel).parent.mkdir(parents=True, exist_ok=True)
                (map_dir / rel).write_bytes((built / rel).read_bytes())
            (map_dir / "scripts").symlink_to(built / "scripts")
            (map_dir / "DocumentHeader").write_bytes((SRC / "DocumentHeader").read_bytes())
            self.assertIn("DocumentHeader enUS DocInfo/Name differs from GameStrings", ls.check(map_dir))


if __name__ == "__main__":
    unittest.main()
