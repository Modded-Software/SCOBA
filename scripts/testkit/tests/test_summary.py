from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from testkit.checks import CheckResult
from testkit.logs import LogReport
from testkit.summary import RunSummary, write_summary


class SummaryTests(unittest.TestCase):
    def test_summary_files(self) -> None:
        result = CheckResult(section="case", tag="t0", key="value", got=1, want=1, status="PASS")
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_summary(
                RunSummary(
                    run_dir=run_dir,
                    profile="aim",
                    map_source=Path(tmp) / "map",
                    bank_path=Path("bank"),
                    failures=0,
                    results=[result],
                    log_data=LogReport(),
                    artifacts=[],
                )
            )
            payload = json.loads((run_dir / "summary.json").read_text())
            self.assertEqual(payload["profile"], "aim")
            self.assertEqual(payload["failures"], 0)
            self.assertEqual(
                payload["checks"],
                [{"section": "case", "tag": "t0", "key": "value", "got": 1, "want": 1, "status": "PASS"}],
            )
            self.assertEqual(payload["script_errors"], [])
            text = (run_dir / "summary.txt").read_text()
            self.assertIn("failures: 0", text)
            self.assertIn(result.line(), text)


if __name__ == "__main__":
    unittest.main()
