"""Write run summaries."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from .checks import CheckResult
from .logs import LogReport


class RunSummary(BaseModel):
    """One finished run: what `summary.json` and `summary.txt` hold."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_dir: Path
    profile: str
    map_source: Path
    bank_path: Path
    failures: int
    results: list[CheckResult]
    log_data: LogReport
    artifacts: list[str]


def write_summary(run: RunSummary) -> None:
    payload = {
        "profile": run.profile,
        "run_id": run.run_dir.name,
        "map": str(run.map_source),
        "bank": str(run.bank_path),
        "exit_code": 0 if run.failures == 0 else 1,
        "failures": run.failures,
        "checks": [result.model_dump(mode="json") for result in run.results],
        "script_errors": [str(p) for p in run.log_data.script_errors],
        "error_folders": [str(p) for p in run.log_data.error_dirs],
        "alerts": list(run.log_data.alerts),
        "texture_warnings": list(run.log_data.texture_warnings),
        "artifacts": run.artifacts,
    }
    (run.run_dir / "summary.json").write_text(json.dumps(payload, indent=2) + "\n")
    lines = [
        f"profile: {run.profile}",
        f"run: {run.run_dir}",
        f"map: {run.map_source}",
        f"bank: {run.bank_path}",
        f"failures: {run.failures}",
    ]
    lines.extend(result.line() for result in run.results)
    (run.run_dir / "summary.txt").write_text("\n".join(lines) + "\n")
