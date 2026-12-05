"""Placed flora doodads: a planned plant, and a doodad as the Objects file gets it."""

from __future__ import annotations

from records import Frozen


class Plant(Frozen):
    kind: str
    x: float
    y: float
    rotation: float
    scale: float
    variation: int


class Doodad(Frozen):
    """A doodad to place, at an absolute height z."""

    kind: str
    variation: int
    x: float
    y: float
    z: float
    rotation: float
    scale: float


def doodad_xml(ident: int, doodad: Doodad) -> str:
    """Absolute z (HeightOffset + HeightAbsolute), the format of the editor-placed trees.

    z is the computed ground plus lift_of(kind, scale): operator probe
    2026-11-15 (scripts/flora/probe.py) chose row F, ground +1.0; z 0 buried
    props off low ground. Probe 2026-11-23: small flora at ground +3.0.
    """
    d = doodad
    return (
        f'    <ObjectDoodad Id="{ident}" Variation="{d.variation}" Position="{d.x:g},{d.y:g},{d.z:.4f}"'
        f' Rotation="{d.rotation:g}" Scale="{d.scale:g},{d.scale:g},{d.scale:g}" Type="{d.kind}">\n'
        '        <Flag Index="HeightOffset" Value="1"/>\n'
        '        <Flag Index="HeightAbsolute" Value="1"/>\n'
        "    </ObjectDoodad>\n"
    )
