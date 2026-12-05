from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from testkit.bank import BankData, BankSection
from testkit.framelog import analyze, parse_log, parse_section, write_framelog

CONFIG = {"hero": "Tosh", "a4": "Ref_Center"}
ORIGIN = "0,0,0"
STILL = (ORIGIN, ORIGIN)


def frame(ms: int, seq: int, pos: tuple[int, int], points: tuple[str, str] = STILL, lframe: int = 0) -> str:
    """One probe line; `points` are attachments a0 and a4 (a4 is the centre in CONFIG)."""
    return (
        f"ms={ms} seq={seq} up=1 lo=1 uclip=Stand lclip=Stand,Left"
        f" uq=ok lq=ok uframe=0 uframes=81 lframe={lframe} lframes=81"
        f" x={pos[0]} y={pos[1]} a0={points[0]} a4={points[1]}"
    )


def counts_of(frames: BankSection) -> dict[str, int]:
    return analyze(parse_section(frames), [], CONFIG)


class FrameLogTests(unittest.TestCase):
    def test_parse_section(self) -> None:
        records = parse_section({"p1_7": frame(100, 7, (1, 2), ("3,4,5", ORIGIN))})
        self.assertEqual(records[0]["player"], 1)
        self.assertEqual(records[0]["ms"], 100)
        self.assertEqual(records[0]["seq"], 7)
        self.assertEqual(records[0]["uclip"], "Stand")
        self.assertEqual(records[0]["a0"], "3,4,5")

    def test_malformed_keys_are_left_out_and_given_back(self) -> None:
        section: BankSection = {
            "p1_7": frame(100, 7, (1, 2)),
            "junk": frame(100, 8, (1, 2)),
            "p1_9": "seq=9 x=1 y=2",
        }
        records, malformed = parse_log(section)
        self.assertEqual([r["key"] for r in records], ["p1_7"])
        # Negative: no left-out line reads as player 0 or ms 0.
        self.assertEqual(malformed, ["junk", "p1_9"])
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(write_framelog(Path(directory), {"frames": section}), ["junk", "p1_9"])

    def test_missing_position_is_counted_not_zero(self) -> None:
        counts = counts_of({"p1_1": "ms=100 seq=1 x=0 y=0", "p1_2": "ms=200 seq=2 y=900"})
        self.assertEqual(counts["missing_position"], 1)
        self.assertNotIn("teleport", counts)

    def test_order_by_sample_index(self) -> None:
        records = parse_section({"p1_9": frame(900, 9, (0, 0), lframe=5), "p1_2": frame(200, 2, (0, 0), lframe=1)})
        records.sort(key=lambda item: int(item["seq"]))
        counts = analyze(records, [], CONFIG)
        self.assertEqual(counts["frame_advance"], 1)
        self.assertNotIn("clock", counts)

    def test_write_files(self) -> None:
        data: BankData = {"config": dict(CONFIG), "frames": {"p1_1": frame(100, 1, (0, 0))}, "events": {}}
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            self.assertEqual(write_framelog(run_dir, data), [])
            self.assertTrue((run_dir / "framelog.tsv").is_file())
            self.assertTrue((run_dir / "framelog.jsonl").is_file())
            self.assertTrue((run_dir / "frameprobe.txt").is_file())

    def test_slide_and_gap(self) -> None:
        counts = counts_of({"p1_1": frame(100, 1, (0, 0)), "p1_2": frame(700, 2, (20, 0))})
        self.assertEqual(counts["slide"], 1)
        self.assertEqual(counts["gap"], 1)

    def test_spike_and_teleport(self) -> None:
        counts = counts_of({"p1_1": frame(100, 1, (0, 0)), "p1_2": frame(200, 2, (100, 0), ("200,0,0", ORIGIN))})
        self.assertEqual(counts["spike"], 1)
        self.assertEqual(counts["teleport"], 1)

    def test_frame_wrap(self) -> None:
        counts = counts_of({"p1_1": frame(100, 1, (0, 0), lframe=80), "p1_2": frame(200, 2, (0, 0), lframe=0)})
        self.assertEqual(counts["frame_wrap"], 1)

    def test_churn(self) -> None:
        frames: BankSection = {"p1_1": frame(100, 1, (0, 0)), "p1_2": frame(1100, 2, (0, 0))}
        events: BankSection = {
            f"p1_{index}_1": f"ms={index} seq={index} kind=lower_start clip=Walk flags=0 up=2 lo=1"
            for index in range(20)
        }
        counts = analyze(parse_section(frames), parse_section(events), {"hero": "Tosh"})
        self.assertEqual(counts["churn"], 1)


if __name__ == "__main__":
    unittest.main()
