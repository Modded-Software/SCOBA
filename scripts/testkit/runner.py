"""Generic StarCraft II test runner."""

from __future__ import annotations

import logging
import os
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel, ConfigDict

import workpaths
from m3dump.dump_m3_clip_metrics import map_models, write_docs_bank

from .animlog import write_animlog
from .bank import BankData, BankUnreadable, delete_banks, find_latest_bank, read_bank
from .checks import Checks
from .framelog import write_framelog
from .frames import FrameCollector
from .logs import latest_script_error, report_logs
from .summary import RunSummary, write_summary

LOG = logging.getLogger(__name__)

SCRIPTS_DIR = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROJECT_ROOT = Path(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

ANIM_BANK = "SCOBAANIMLOG"
FRAME_BANK = "SCOBAFRAMELOG"
METRICS_BANK = "SCOBACLIPMETRICS"


GONE_S = 5  # the game process missing this long after it ran: the game closed
KILL_GRACE_S = 3  # SIGTERM first; SIGKILL what is left after this


def _xset(command: list[str]) -> None:
    # A failed xset is a warning: the bell is a comfort, not part of the test.
    try:
        subprocess.run(command, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as error:
        LOG.warning("%s failed: %s", " ".join(command), error.stderr.strip())


def disable_bell() -> None:
    for command in (["xset", "b", "off"], ["xset", "b", "0", "0", "0"]):
        _xset(command)


class TestContext:
    __test__ = False  # a run's state, not a pytest test class

    def __init__(self, run_dir: Path, frames: FrameCollector) -> None:
        self.run_dir = run_dir
        self.frames = frames
        self.errors: list[str] = []
        self.frame_data: BankData = {}
        self.anim_data: BankData = {}
        # Seconds from the launch to the first sight of the test bank.
        self.bank_seen_s: float | None = None
        # Seconds from the launch of each key a wait hook pressed.
        self.wait_keys: list[float] = []
        # Screenshots a ready hook took, per bank section: (seconds from the
        # first grab to the end of each grab, file name). None: no hook took any.
        self.orbit_shots: dict[str, list[tuple[float, str]]] | None = None


# The hooks a profile gives the runner.
ReadyHook = Callable[[TestContext, BankData], None]
CheckHook = Callable[[TestContext, BankData, Checks], None]
WaitHook = Callable[[TestContext, float], None]


class TestRunSpec(BaseModel):
    __test__: ClassVar[bool] = False  # a run's settings, not a pytest test class
    model_config = ConfigDict(extra="forbid", frozen=True)

    profile: str
    map_name: str
    map_source: Path
    map_cache_name: str
    bank_names: tuple[str, ...]
    ready_section: str
    ready_key: str
    launch_timeout_s: float
    case_timeout_s: float
    run_root: Path
    on_ready: ReadyHook
    check: CheckHook
    # Called about once a second with (ctx, seconds since the launch) while
    # the test bank is absent: a profile whose map waits for input acts here.
    on_wait: WaitHook | None = None


class PgrepFailed(RuntimeError):
    def __init__(self, code: int) -> None:
        super().__init__(f"pgrep failed with exit code {code}")


PGREP_NONE = 1  # pgrep's exit status when no process matches


def _sc2_pids() -> list[int]:
    try:
        result = subprocess.run(["pgrep", "-f", "SC2_x64.exe"], capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as error:
        if error.returncode != PGREP_NONE:
            raise PgrepFailed(error.returncode) from error
        pids: list[int] = []
    else:
        pids = [int(x) for x in result.stdout.split() if x.isdigit()]
    return pids


def _signal(pid: int, sig: signal.Signals) -> None:
    try:
        os.kill(pid, sig)
    except ProcessLookupError as exc:
        LOG.warning("SC2 process %d already exited during %s: %s", pid, sig.name, exc)


def kill_sc2() -> None:
    pids = _sc2_pids()
    if not pids:
        return
    for pid in pids:
        _signal(pid, signal.SIGTERM)
    # Leave as soon as the game is gone. Force it after KILL_GRACE_S.
    deadline = time.time() + KILL_GRACE_S
    while time.time() < deadline and _sc2_pids():
        time.sleep(0.1)
    for pid in _sc2_pids():
        _signal(pid, signal.SIGKILL)


def _run_id() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


class RunFailed(RuntimeError):
    """The run ended before its checks could run; the message is the FAIL line."""


class LauncherExited(RunFailed):
    def __init__(self) -> None:
        super().__init__("launcher exited before StarCraft II started")


class ScriptFailed(RunFailed):
    def __init__(self, error: str) -> None:
        super().__init__(f"script compile or runtime error: {error}")


class NoTestBank(RunFailed):
    def __init__(self, profile: str) -> None:
        super().__init__(f"no {profile} test bank produced")


class TestBankUnreadable(RunFailed):
    def __init__(self, profile: str, exc: BankUnreadable) -> None:
        super().__init__(f"{profile} test bank unreadable: {exc}")


class TestBankIncomplete(RunFailed):
    def __init__(self, profile: str) -> None:
        super().__init__(f"{profile} test bank incomplete")


class _Liveness:
    """Whether the game process is still there (plain class: it holds the launcher process)."""

    def __init__(self, launcher: subprocess.Popen[bytes]) -> None:
        self.launcher = launcher
        self.seen = False
        self.missing_since: float | None = None

    def gone(self, now: float) -> bool:
        """The game ran and has been missing GONE_S. A launcher that exits before the game starts fails the run."""
        if _sc2_pids():
            self.seen = True
            self.missing_since = None
            return False
        if self.missing_since is None:
            self.missing_since = now
        if not self.seen and self.launcher.poll() is not None:
            raise LauncherExited
        return self.seen and now - self.missing_since >= GONE_S


def _hook(ctx: TestContext, label: str, call: Callable[[], None]) -> None:
    """Run a profile hook; its exception is a run error (the run fails), not a crash of the runner."""
    try:
        call()
    except Exception as exc:  # a profile hook may raise anything; each one is recorded
        ctx.errors.append(f"{label}: {exc}")


def _read_now(bank_path: Path) -> BankData | None:
    """The bank as it is; None while the game writes it (printed)."""
    try:
        return read_bank(bank_path)
    except BankUnreadable as exc:
        print(f"warning: bank read failed, retrying: {exc}", file=sys.stderr)
        return None


def _launch(spec: TestRunSpec, run_dir: Path) -> subprocess.Popen[bytes]:
    env = {**os.environ, "SC2_MAP_SOURCE": str(spec.map_source)}
    # The child keeps its own copy of the log file; the runner's copy closes here.
    with (run_dir / "launch.log").open("ab") as launch_log:
        return subprocess.Popen(
            ["bash", str(SCRIPTS_DIR / "launch-scoba.sh")],
            cwd=PROJECT_ROOT,
            env=env,
            stdout=launch_log,
            stderr=launch_log,
            start_new_session=True,
        )


def _done(data: BankData) -> bool:
    return data.get("meta", {}).get("done") == 1


def _ready(spec: TestRunSpec, ctx: TestContext, data: BankData, ready_done: bool) -> bool:
    """Run the ready hook once, when the map flags it; gives whether it ran by now."""
    if ready_done or data.get(spec.ready_section, {}).get(spec.ready_key) != 1:
        return ready_done
    _hook(ctx, "input hook", partial(spec.on_ready, ctx, data))
    return True


def _waiting(spec: TestRunSpec, ctx: TestContext, started: float) -> None:
    wait = spec.on_wait
    if wait is not None:
        _hook(ctx, "wait hook", partial(wait, ctx, time.time() - started))


def _poll(spec: TestRunSpec, ctx: TestContext, launcher: subprocess.Popen[bytes], started: float) -> Path | None:
    """Wait for the test bank and its `done`; run the wait and ready hooks. Gives the bank, or None."""
    docs = workpaths.path("SC2_DOCUMENTS")
    logs = docs / "GameLogs"
    live = _Liveness(launcher)
    deadline = started + spec.launch_timeout_s
    case_started = False
    ready_done = False
    bank_path: Path | None = None
    while (now := time.time()) < deadline:
        time.sleep(1)
        script_error = latest_script_error(logs, started)
        if script_error is not None:
            report_logs(logs, started)
            raise ScriptFailed(str(script_error))
        if live.gone(now):
            break
        bank_path = find_latest_bank(docs, spec.bank_names[0], started)
        if bank_path is None:
            _waiting(spec, ctx, started)
            continue
        if ctx.bank_seen_s is None:
            ctx.bank_seen_s = time.time() - started
        data = _read_now(bank_path)
        if data is None:
            continue
        if not case_started:
            deadline, case_started = now + spec.case_timeout_s, True
        ready_done = _ready(spec, ctx, data, ready_done)
        if _done(data):
            break
    return bank_path


def _log_bank(ctx: TestContext, bank: str, started: float) -> BankData | None:
    """A log bank of the run; None when the map wrote none. An unreadable one is a run error and reads empty."""
    path = find_latest_bank(workpaths.path("SC2_DOCUMENTS"), bank, started)
    if path is None:
        return None
    try:
        return read_bank(path)
    except BankUnreadable as exc:
        # A log bank that is there but unreadable leaves its checks blind: the run fails.
        ctx.errors.append(f"{bank} bank read failed: {exc}")
        return {}


def _log_banks(ctx: TestContext, started: float) -> None:
    """Dump the log banks. A line the dump could not parse is a run error: its checks read without it."""
    anim_data = _log_bank(ctx, ANIM_BANK, started)
    if anim_data is not None:
        ctx.errors.extend(f"{ANIM_BANK} key malformed: {key}" for key in write_animlog(ctx.run_dir, anim_data))
        ctx.anim_data = anim_data
    frame_data = _log_bank(ctx, FRAME_BANK, started)
    if frame_data is not None:
        ctx.frame_data = frame_data
        ctx.errors.extend(f"{FRAME_BANK} key malformed: {key}" for key in write_framelog(ctx.run_dir, frame_data))


def _final(spec: TestRunSpec, bank_path: Path | None) -> tuple[Path, BankData]:
    """The finished test bank. No bank, or one without `done`, fails the run."""
    if bank_path is None:
        raise NoTestBank(spec.profile)
    try:
        data = read_bank(bank_path)
    except BankUnreadable as exc:
        raise TestBankUnreadable(spec.profile, exc) from exc
    if not _done(data):
        raise TestBankIncomplete(spec.profile)
    return bank_path, data


def run_test(spec: TestRunSpec) -> int:
    disable_bell()
    docs = workpaths.path("SC2_DOCUMENTS")
    cache = workpaths.path("SC2_MAP_CACHE") / spec.map_cache_name
    run_dir = spec.run_root / spec.profile / _run_id()
    run_dir.mkdir(parents=True, exist_ok=False)
    frames = FrameCollector(run_dir)
    ctx = TestContext(run_dir=run_dir, frames=frames)

    if cache.exists():
        shutil.rmtree(cache)
    kill_sc2()
    time.sleep(0.5)
    delete_banks(docs, (*spec.bank_names, ANIM_BANK, FRAME_BANK, METRICS_BANK))
    write_docs_bank(docs, map_models(spec.map_source))
    started = time.time()
    launcher = _launch(spec, run_dir)
    try:
        bank_path, data = _final(spec, _poll(spec, ctx, launcher, started))
    except RunFailed as exc:
        print(f"FAIL: {exc}", flush=True)
        kill_sc2()
        return 1
    _log_banks(ctx, started)

    log_failures, log_data = report_logs(docs / "GameLogs", started)
    checks = Checks(data)
    spec.check(ctx, data, checks)
    # After the check: a check may add errors too.
    checks.run_errors(ctx.errors)
    failures = checks.failures + log_failures
    artifacts = sorted(str(p.relative_to(run_dir)) for p in frames.dir.glob("*.png"))
    write_summary(
        RunSummary(
            run_dir=run_dir,
            profile=spec.profile,
            map_source=spec.map_source,
            bank_path=bank_path,
            failures=failures,
            results=checks.results,
            log_data=log_data,
            artifacts=artifacts,
        )
    )
    print(f"summary: {run_dir / 'summary.txt'}")
    print(f"failures: {failures}")
    # Operator mode: the game stays open after the checks, to play on it.
    if os.environ.get("SC2_KEEP_OPEN") == "1":
        print("SC2_KEEP_OPEN=1: StarCraft II left running", flush=True)
        return 1 if failures else 0
    kill_sc2()
    return 0 if failures == 0 else 1
