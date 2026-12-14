"""TPS overlay checks for scripts/mapbuild/validate.py.

The crosshair and the shot texts are frames of the map's UI layout. They
must not accept the mouse: a frame that does blocks the engine's cursor
pick of every unit behind it (R-TPS-85). The pixel crosshair of cinematic
mode (R-CINE-12) is one more such frame: five round dots.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from mapgen import cine_dot

from .report import fail

UI = Path("Base.SC2Data") / "UI"
LAYOUT = UI / "Layout" / "Custom" / "ScobaTps.SC2Layout"
SYSTEMS = Path("scripts") / "app" / "systems"
PARENT = "GameUI/UIContainer/FullscreenUpperContainer"
TEXT_STYLE = "SCOBAFloaterText"
MIN_TEXT_HEIGHT = 28
TEXT_TEMPLATE = "ScobaTps/ShotTextTemplate"
TEXT_COUNT = 4
CINE_FRAME = "ScobaCineCrosshair"
CINE_DOT = "CineDotTemplate"
CINE_ARMS = ["Arm0", "Arm1", "Arm2", "Arm3"]
# UI units. A frame under 2 can fall between the pixels of a screen under
# 1200 high and is then not drawn (operator 2026-12-01); a space too.
CINE_SIZE = 2  # a dot: radius 1
CINE_GAP = 2  # the space between the centre dot and an arm
CINE_DOT_COLOR = "38,255,38"


def child_value(frame: ET.Element, tag: str) -> str | None:
    node = frame.find(tag)
    return None if node is None else node.get("val")


def check_no_mouse(frame: ET.Element, name: str) -> None:
    if child_value(frame, "AcceptsMouse") != "false":
        fail(f"TPS overlay frame {name} must not accept the mouse")


def check_text_template(root: ET.Element) -> None:
    template = root.find("Frame[@name='ShotTextTemplate']")
    if template is None or template.get("type") != "Label":
        fail("TPS overlay layout lacks the shot text label template")
    check_no_mouse(template, "ShotTextTemplate")
    if child_value(template, "Style") != TEXT_STYLE:
        fail(f"shot text labels must use the {TEXT_STYLE} font style")


def check_crosshair(parent: ET.Element) -> None:
    # The drawn TPS crosshair (REQ-WEAPONS R-WPN-40): a frame with a centre
    # dot and four solid arms, in place of the stock cursor texture. No part
    # takes the mouse; it starts hidden.
    crosshair = parent.find("Frame[@name='ScobaCrosshair']")
    if crosshair is None or crosshair.get("type") != "Frame":
        fail("TPS overlay layout lacks the drawn crosshair frame")
    check_no_mouse(crosshair, "ScobaCrosshair")
    if child_value(crosshair, "Visible") != "false":
        fail("the drawn crosshair must start hidden")
    if child_value(crosshair, "Texture") is not None:
        fail("the drawn crosshair must not draw the stock cursor texture")
    parts = crosshair.findall("Frame")
    names = sorted(part.get("name") or "" for part in parts)
    if names != sorted(["Dot", "Arm0", "Arm1", "Arm2", "Arm3"]):
        fail(f"the drawn crosshair must hold Dot and Arm0 to Arm3, has {names}")
    for part in parts:
        check_no_mouse(part, part.get("name") or "")
        if part.get("name") != "Dot" and child_value(part, "TextureType") != "None":
            fail(f"the drawn crosshair arm {part.get('name')} must be a solid colour, not a texture")


def check_layout(map_dir: Path) -> None:
    index = (map_dir / UI / "Layout" / "DescIndex.SC2Layout").read_text(encoding="utf-8")
    if "UI/Layout/Custom/ScobaTps.SC2Layout" not in index:
        fail("DescIndex.SC2Layout must include the TPS overlay layout")
    root = ET.parse(map_dir / LAYOUT).getroot()
    check_text_template(root)
    parent = root.find(f"Frame[@name='{PARENT}']")
    if parent is None:
        fail(f"TPS overlay frames must be children of {PARENT}")
    check_crosshair(parent)
    panel = parent.find("Frame[@name='ScobaShotText']")
    if panel is None:
        fail("TPS overlay layout lacks the shot text panel")
    check_no_mouse(panel, "ScobaShotText")
    labels = panel.findall("Frame")
    names = [label.get("name") for label in labels]
    if names != [f"Text{index}" for index in range(TEXT_COUNT)]:
        fail(f"the shot text panel must hold Text0 to Text{TEXT_COUNT - 1}, has {names}")
    for label in labels:
        if label.get("type") != "Label" or label.get("template") != TEXT_TEMPLATE:
            fail(f"shot text {label.get('name')} must be a label from {TEXT_TEMPLATE}")


def pixel_offset(frame: ET.Element, side: str) -> int | None:
    for anchor in frame.findall("Anchor"):
        if anchor.get("side") == side and anchor.get("pos") == "Min":
            return int(anchor.get("offset", "0"))
    return None


def check_cine_dot(root: ET.Element) -> None:
    """One dot: a round texture, CINE_SIZE wide, tinted, no mouse."""
    template = root.find(f"Frame[@name='{CINE_DOT}']")
    if template is None or template.get("type") != "Image":
        fail("TPS overlay layout lacks the cinematic dot template")
    check_no_mouse(template, CINE_DOT)
    size = str(CINE_SIZE)
    if (child_value(template, "Width"), child_value(template, "Height")) != (size, size):
        fail(f"a cinematic crosshair dot must be {size} x {size}")
    if child_value(template, "Texture") != cine_dot.ASSET:
        fail(f"a cinematic crosshair dot must draw the disc texture {cine_dot.ASSET}")
    if template.find("TextureType") is not None:
        fail("a cinematic crosshair dot must draw its texture, not a plain colour")


def check_cine_crosshair(map_dir: Path) -> None:
    """R-CINE-12: a centre dot and four arm dots, CINE_GAP between two dots."""
    root = ET.parse(map_dir / LAYOUT).getroot()
    check_cine_dot(root)
    frame = root.find(f"Frame[@name='{PARENT}']/Frame[@name='{CINE_FRAME}']")
    if frame is None or frame.get("type") != "Frame":
        fail("TPS overlay layout lacks the cinematic crosshair frame")
    check_no_mouse(frame, CINE_FRAME)
    if child_value(frame, "Visible") != "false":
        fail("the cinematic crosshair must start hidden")
    dots = cine_dots(frame)
    check_cine_layout(frame, dots)
    if child_value(dots["Dot"], "Color") != CINE_DOT_COLOR:
        fail(f"the cinematic crosshair centre dot must be green ({CINE_DOT_COLOR})")


def cine_dots(frame: ET.Element) -> dict[str, ET.Element]:
    """The crosshair's dots by name: Dot and the arms, each from the template."""
    dots: dict[str, ET.Element] = {}
    for dot in frame.findall("Frame"):
        name = dot.get("name")
        if name is None:
            fail("a cinematic crosshair dot has no name")
        dots[name] = dot
    if sorted(dots) != sorted(["Dot", *CINE_ARMS]):
        fail(f"the cinematic crosshair must hold Dot and {CINE_ARMS}, has {sorted(dots)}")
    for name, dot in dots.items():
        if dot.get("type") != "Image" or dot.get("template") != f"ScobaTps/{CINE_DOT}":
            fail(f"cinematic crosshair dot {name} must be an image from {CINE_DOT}")
    return dots


def check_cine_layout(frame: ET.Element, dots: dict[str, ET.Element]) -> None:
    at = {name: (pixel_offset(dot, "Left"), pixel_offset(dot, "Top")) for name, dot in dots.items()}
    # The frame is centred on the screen centre, so the centre dot must be
    # in its middle: three dots and two spaces a side.
    step = CINE_SIZE + CINE_GAP
    side = str(2 * step + CINE_SIZE)
    if (child_value(frame, "Width"), child_value(frame, "Height")) != (side, side):
        fail(f"the cinematic crosshair frame must be {side} x {side}")
    if at["Dot"] != (step, step):
        fail(f"the cinematic crosshair centre dot must stand at ({step}, {step}), is at {at['Dot']}")
    want = {(step, 0), (step, 2 * step), (0, step), (2 * step, step)}
    if {at[name] for name in CINE_ARMS} != want:
        fail(f"the cinematic crosshair arms must stand {CINE_GAP} from the centre dot on the 4 sides, are {at}")


def check_cine_texture(map_dir: Path) -> None:
    """The built map holds the disc texture the dots draw."""
    for problem in cine_dot.check(map_dir):
        fail(problem)


def check_cine_script(combined: str) -> None:
    for line in (
        f'c_UI_CINE_RETICLE_FRAME = "UIContainer/FullscreenUpperContainer/{CINE_FRAME}";',
        f"c_CINE_RETICLE_ARMS = {len(CINE_ARMS)};",
        f"c_CINE_RETICLE_DOT = {CINE_SIZE};",
        f"c_CINE_RETICLE_GAP = {CINE_GAP};",
    ):
        if line not in combined:
            fail(f"the script must state {line}")
    if "gf_CineReticleTint(" not in combined or "gf_ReticleColor(lp_kind)" not in combined:
        fail("the cinematic crosshair arms must take the regular crosshair's colours")


def check_font(map_dir: Path) -> None:
    styles = ET.parse(map_dir / UI / "FontStyles.SC2Style").getroot()
    floater = [style for style in styles.iter("Style") if style.get("name") == TEXT_STYLE]
    height = floater[0].get("height") if len(floater) == 1 else None
    if height is None or int(height) < MIN_TEXT_HEIGHT:
        fail(f"{TEXT_STYLE} font style missing or smaller than {MIN_TEXT_HEIGHT}")


def check_script(map_dir: Path, combined: str) -> None:
    if "storm_ui_cursor_default_enemy" in combined or "storm_ui_cursor_default_friendly" in combined:
        fail("reticle must use the crosshair texture, not arrow cursors")
    if "gf_ReticleColor" not in combined:
        fail("reticle must be tinted per state")
    if "gf_UiFloaterShow" not in combined or "gf_AimMissFloater" in combined:
        fail("shot outcome text must be the UI-layer floater")
    if f"c_UI_FLOATER_POOL = {TEXT_COUNT};" not in combined:
        fail(f"the script text pool must match the {TEXT_COUNT} layout labels")
    for constant, frame in (("c_UI_FLOATER_FRAME", "ScobaShotText"), ("c_UI_RETICLE_FRAME", "ScobaCrosshair")):
        if f'{constant} = "UIContainer/FullscreenUpperContainer/{frame}";' not in combined:
            fail(f"{constant} must name the layout frame {frame}")
    # A trigger dialog takes the mouse over its whole rectangle.
    for name in ("aim.galaxy", "ui_floaters.galaxy"):
        text = (map_dir / SYSTEMS / name).read_text(encoding="utf-8", errors="replace")
        if "DialogCreate(" in text or "libNtve_gf_CreateDialogItem" in text:
            fail(f"{name} must hook up layout frames, not create a trigger dialog")
        if "DialogControlHookupStandard(" not in text:
            fail(f"{name} must hook up its layout frame")


def check_tps_overlay(map_dir: Path, combined: str) -> None:
    check_layout(map_dir)
    check_cine_crosshair(map_dir)
    check_cine_texture(map_dir)
    check_font(map_dir)
    check_script(map_dir, combined)
    check_cine_script(combined)
