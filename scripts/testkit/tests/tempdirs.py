"""A temporary folder that is removed when the test ends (host tests)."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path


def temp_dir(case: unittest.TestCase) -> Path:
    """A new folder under TMPDIR (SC2_TMP), removed after the test, pass or fail."""
    folder = Path(tempfile.mkdtemp())
    case.addCleanup(shutil.rmtree, folder, ignore_errors=True)
    return folder
