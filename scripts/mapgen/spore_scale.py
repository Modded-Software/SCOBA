"""Placed unit scales and speeds: spore units, the MissileDefault mover, the psi destroyer.

Build steps, each run once on the staged map (mapbuild/layers.py); none
can run twice. SC2_NO_SPORES=1 builds the map without scale_spores.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from mapbuild import document

SPORE_SCALE = 3.0
# Placed units drawn SPORE_SCALE larger. None since 2026-12-01 (operator):
# the Spore Crawler is stock and the Spore Cannon that replaces it on the
# map keeps its stock scale. The MissileDefault speed step below stays.
SPORE_UNITS: frozenset[str] = frozenset()
PROJECTILE_FACTOR = 1.5
MOVER_ID = "MissileDefault"
MOVERS = str(document.GAME_DATA / "MoverData.xml")
# The map's psi destroyer is the placed PsiDecimator unit.
PSI_DESTROYER_SCALE = 2.0
PSI_DESTROYER_UNITS = {"PsiDecimator"}
# Its animations run this many times slower: the unit model and its death model.
PSI_DESTROYER_ANIM_SLOWDOWN = 10.0  # operator 2026-11-16: 5x slower than the former 2.0
PSI_DESTROYER_MODELS = ("PsiDecimator", "PsiDecimatorDeath")
# AnimSpeed of a CModel that does not set one.
DEFAULT_ANIM_SPEED = 1.0


class NoScale(ValueError):
    def __init__(self, unit_type: str) -> None:
        super().__init__(f"{unit_type} instance has no Scale attribute")


class NoPlacedUnit(ValueError):
    def __init__(self, unit_types: set[str], path: Path) -> None:
        super().__init__(f"no placed unit of type {sorted(unit_types)} in {path}")


class NotPositive(ValueError):
    def __init__(self, slowdown: float) -> None:
        super().__init__(f"slowdown must be positive, got {slowdown}")


class SelfClosing(ValueError):
    def __init__(self, model_id: str) -> None:
        super().__init__(f"CModel {model_id} is self-closing; give it a body first")


class NoCatalogEnd(ValueError):
    def __init__(self) -> None:
        super().__init__("ModelData has no </Catalog> to add a CModel to")


def _faster(tag: str) -> Callable[[re.Match[str]], str]:
    """The replacement of a <tag value=.../> by its value times PROJECTILE_FACTOR."""

    def repl(m: re.Match[str]) -> str:
        return f'<{tag} value="{float(m.group(1)) * PROJECTILE_FACTOR:.4f}"/>'

    return repl


def scale_projectile(map_dir: Path) -> int:
    pattern = re.compile(
        r'(<CMoverMissile\b[^>]*\bid="' + re.escape(MOVER_ID) + r'"[^>]*>)(.*?)(</CMoverMissile>)',
        re.DOTALL,
    )

    def repl(match: re.Match[str]) -> str:
        body = match.group(2)
        for tag in ("MaxSpeed", "Acceleration"):
            body = re.sub(rf'<{tag} value="([0-9.]+)"/>', _faster(tag), body)
        return match.group(1) + body + match.group(3)

    document.edit(map_dir, MOVERS, lambda text: pattern.sub(repl, text))
    return 1


def scale_spores(map_dir: Path) -> int:
    """Run once on the staged map. Returns the count of spore units scaled."""
    map_dir = Path(map_dir)
    text = document.read(map_dir, document.OBJECTS)
    pattern = re.compile(r'<ObjectUnit\b[^>]*\bUnitType="([^"]+)"[^>]*>', re.DOTALL)
    changed = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal changed
        block = match.group(0)
        if match.group(1) not in SPORE_UNITS:
            return block
        scale_match = re.search(r'\bScale="([^"]+)"', block)
        if not scale_match:
            return block
        values = [float(v) * SPORE_SCALE for v in scale_match.group(1).split(",")]
        new_scale = ",".join(f"{v:.4f}" for v in values)
        changed += 1
        return re.sub(r'\bScale="[^"]+"', f'Scale="{new_scale}"', block, count=1)

    document.write(map_dir, document.OBJECTS, pattern.sub(repl, text))
    scale_projectile(map_dir)
    return changed


def scale_unit_instances(text: str, unit_types: set[str], factor: float) -> tuple[str, int]:
    """Multiply the placed Scale of every ObjectUnit whose type is in unit_types."""
    pattern = re.compile(r'<ObjectUnit\b[^>]*\bUnitType="([^"]+)"[^>]*>', re.DOTALL)
    changed = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal changed
        block = match.group(0)
        if match.group(1) not in unit_types:
            return block
        scale_match = re.search(r'\bScale="([^"]+)"', block)
        if not scale_match:
            raise NoScale(match.group(1))
        values = [float(v) * factor for v in scale_match.group(1).split(",")]
        new_scale = ",".join(f"{v:.4f}" for v in values)
        changed += 1
        return re.sub(r'\bScale="[^"]+"', f'Scale="{new_scale}"', block, count=1)

    return pattern.sub(repl, text), changed


def scale_psi_destroyer(map_dir: Path) -> int:
    """Scale the placed psi destroyer, once. Visual only: footprint and radius are unchanged."""
    map_dir = Path(map_dir)
    text, changed = scale_unit_instances(
        document.read(map_dir, document.OBJECTS), PSI_DESTROYER_UNITS, PSI_DESTROYER_SCALE
    )
    if changed == 0:
        raise NoPlacedUnit(PSI_DESTROYER_UNITS, map_dir / document.OBJECTS)
    document.write(map_dir, document.OBJECTS, text)
    return changed


def slow_model_animations(text: str, model_ids: tuple[str, ...], slowdown: float) -> tuple[str, int]:
    """Divide the AnimSpeed of each CModel by slowdown. Missing entries are added."""
    if slowdown <= 0:
        raise NotPositive(slowdown)
    changed = 0
    for model_id in model_ids:
        # A self-closing entry has no body to edit and would be mistaken for the next block.
        if re.search(r'<CModel\b[^>]*\bid="' + re.escape(model_id) + r'"[^>]*/>', text):
            raise SelfClosing(model_id)
        block_pattern = re.compile(
            r'(<CModel\b[^>]*\bid="' + re.escape(model_id) + r'"[^>]*>)(.*?)([ \t]*</CModel>)',
            re.DOTALL,
        )
        match = block_pattern.search(text)
        if match is None:
            if "</Catalog>" not in text:
                raise NoCatalogEnd
            speed = DEFAULT_ANIM_SPEED / slowdown
            entry = f'    <CModel id="{model_id}">\n        <AnimSpeed value="{speed:.6f}"/>\n    </CModel>\n'
            text = text.replace("</Catalog>", entry + "</Catalog>", 1)
            changed += 1
            continue
        body = match.group(2)
        speed_match = re.search(r'<AnimSpeed value="([^"]+)"/>', body)
        if speed_match:
            speed = float(speed_match.group(1)) / slowdown
            body = body.replace(speed_match.group(0), f'<AnimSpeed value="{speed:.6f}"/>', 1)
        else:
            speed = DEFAULT_ANIM_SPEED / slowdown
            body = body + f'        <AnimSpeed value="{speed:.6f}"/>\n'
        text = text[: match.start()] + match.group(1) + body + match.group(3) + text[match.end() :]
        changed += 1
    return text, changed


def slow_psi_destroyer_animations(map_dir: Path) -> int:
    """Slow the psi destroyer's animations, once. Keyframes only: particle emitters keep their own rate."""
    text, changed = slow_model_animations(
        document.read(map_dir, document.MODELS), PSI_DESTROYER_MODELS, PSI_DESTROYER_ANIM_SLOWDOWN
    )
    document.write(map_dir, document.MODELS, text)
    return changed
