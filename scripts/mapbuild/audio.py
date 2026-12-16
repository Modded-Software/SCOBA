"""The map's own sounds (operator 2026-11-18): res/audio/*.wav into Assets\\Sounds.

Ogg Vorbis, the stock music format and a tenth of the size. The encode is
kept under SC2_OUT/audio (SPEC-PATHS) and redone when the wav is newer.
"""

from __future__ import annotations

import shutil
import subprocess
import wave
from pathlib import Path

import workpaths
from project_root import project_root

AUDIO_SRC = Path("res") / "audio"
AUDIO_DST = Path("Assets") / "Sounds"
AUDIO_CACHE = "audio"
# Stems that also get a reversed copy, <stem>Rev.ogg (REQ-BULLET-TIME).
REVERSED = {"ScobaBulletTime", "ScobaBulletTimeVinyl"}
# Stems with a linear gain at encode (REQ-BULLET-TIME: the swoosh +75 %,
# the vinyl overlay +100 %).
GAIN = {"ScobaBulletTime": 1.75, "ScobaBulletTimeVinyl": 2.0}
# Stems that also get slowed copies, one per bullet time game speed below
# Normal (operator 2026-12-16: Tosh's shot and reload, pitched down by the
# speed's own factor; Slower 0.6, Slow 0.8). Played back like a slowed
# tape: pitch and length both by the factor (REQ-BULLET-TIME R-BT-6).
PITCHED = {"ScobaReload", "ScobaToshShot1", "ScobaToshShot2"}
PITCHES = {60: 0.6, 80: 0.8}  # name suffix P<n>: the game speed in percent


def rev_name(stem: str) -> str:
    """The reversed copy's name, the one SoundData names (ScobaBulletTimeRev)."""
    return f"{stem}Rev.ogg"


def pitch_name(stem: str, percent: int) -> str:
    """The slowed copy's name, the one SoundData names (ScobaReload_P60)."""
    return f"{stem}_P{percent}.ogg"


def sample_rate(wav: Path) -> int:
    with wave.open(str(wav), "rb") as source:
        return source.getframerate()


class EncodeFailed(RuntimeError):
    def __init__(self, wav: Path, stderr: str) -> None:
        super().__init__(f"ffmpeg failed on {wav}: {stderr}")


class NoAudio(RuntimeError):
    def __init__(self, folder: Path) -> None:
        super().__init__(f"no audio in {folder}")


def encode_ogg(wav: Path, ogg: Path, reverse: bool = False, gain: float = 1.0, slow: float = 1.0) -> None:
    ogg.parent.mkdir(parents=True, exist_ok=True)
    filters: list[str] = []
    if slow != 1.0:
        # The samples played at slow x the rate, then resampled back: pitch
        # and length by the factor, as a slowed tape.
        rate = sample_rate(wav)
        filters.append(f"asetrate={round(rate * slow)},aresample={rate}")
    if reverse:
        filters.append("areverse")
    if gain != 1.0:
        filters.append(f"volume={gain}")
    command = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(wav),
        "-map_metadata",
        "-1",
    ]
    if filters:
        command += ["-af", ",".join(filters)]
    command += [
        "-c:a",
        "libvorbis",
        "-q:a",
        "6",
        "-ar",
        "44100",
        str(ogg),
    ]
    try:
        subprocess.run(command, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as error:
        raise EncodeFailed(wav, error.stderr.strip()) from error


def import_audio(map_dir: Path) -> None:
    """Every res/audio wav, as ogg, into the map (SoundData names them)."""
    root = project_root()
    files = sorted((root / AUDIO_SRC).glob("*.wav"))
    if not files:
        raise NoAudio(root / AUDIO_SRC)
    (map_dir / AUDIO_DST).mkdir(parents=True, exist_ok=True)
    cache = workpaths.path("SC2_OUT") / AUDIO_CACHE
    for wav in files:
        gain = GAIN.get(wav.stem, 1.0)
        suffix = "" if gain == 1.0 else f"_g{gain:g}"
        ogg = cache / (wav.stem + suffix + ".ogg")
        if not ogg.is_file() or ogg.stat().st_mtime < wav.stat().st_mtime:
            encode_ogg(wav, ogg, gain=gain)
        shutil.copy2(ogg, map_dir / AUDIO_DST / (wav.stem + ".ogg"))
        if wav.stem in REVERSED:
            rev = cache / (wav.stem + "Rev" + suffix + ".ogg")
            if not rev.is_file() or rev.stat().st_mtime < wav.stat().st_mtime:
                encode_ogg(wav, rev, reverse=True, gain=gain)
            shutil.copy2(rev, map_dir / AUDIO_DST / rev_name(wav.stem))
        if wav.stem in PITCHED:
            for percent, slow in PITCHES.items():
                name = pitch_name(wav.stem, percent)
                slowed = cache / (Path(name).stem + suffix + ".ogg")
                if not slowed.is_file() or slowed.stat().st_mtime < wav.stat().st_mtime:
                    encode_ogg(wav, slowed, gain=gain, slow=slow)
                shutil.copy2(slowed, map_dir / AUDIO_DST / name)
