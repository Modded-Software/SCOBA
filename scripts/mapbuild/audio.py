"""The map's own sounds (operator 2026-11-18): res/audio/*.wav into Assets\\Sounds.

Ogg Vorbis, the stock music format and a tenth of the size. The encode is
kept under SC2_OUT/audio (SPEC-PATHS) and redone when the wav is newer.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import workpaths
from project_root import project_root

AUDIO_SRC = Path("res") / "audio"
AUDIO_DST = Path("Assets") / "Sounds"
AUDIO_CACHE = "audio"


class EncodeFailed(RuntimeError):
    def __init__(self, wav: Path, stderr: str) -> None:
        super().__init__(f"ffmpeg failed on {wav}: {stderr}")


class NoAudio(RuntimeError):
    def __init__(self, folder: Path) -> None:
        super().__init__(f"no audio in {folder}")


def encode_ogg(wav: Path, ogg: Path) -> None:
    ogg.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(wav),
        "-map_metadata",
        "-1",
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
        ogg = cache / (wav.stem + ".ogg")
        if not ogg.is_file() or ogg.stat().st_mtime < wav.stat().st_mtime:
            encode_ogg(wav, ogg)
        shutil.copy2(ogg, map_dir / AUDIO_DST / ogg.name)
