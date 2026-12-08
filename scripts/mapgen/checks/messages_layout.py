"""Chat and error text places for scripts/mapbuild/validate.py (R-UI-11, R-UI-12).

The layout overrides two stock frames: the chat display goes under the
health and energy bars at 66 % of its stock size, the error text to the
bottom centre. SPEC-UI-PANELS section 8 has the stock numbers.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .report import fail

UI = Path("Base.SC2Data") / "UI"
LAYOUT = UI / "Layout" / "Custom" / "ScobaMessages.SC2Layout"
INDEX = UI / "Layout" / "DescIndex.SC2Layout"
STYLES = UI / "FontStyles.SC2Style"
BARS = Path("scripts") / "app" / "ui" / "player_bars.galaxy"
PARENT = "GameUI/UIContainer/FullscreenUpperContainer"
CHAT = f"{PARENT}/ChatDisplay"
ERROR = f"{PARENT}/ErrorDisplay"

SCALE = 0.66
STOCK_CHAT = (720, 300)
STOCK_CHAT_FONT = 22
CHAT_STYLE = "SCOBAChat"
CHAT_LEFT = 14
BAR_GAP = 8
ERROR_SIZE = (550, 106)
ERROR_BOTTOM = 80


def scaled(value: int) -> int:
    return round(value * SCALE)


def child_value(frame: ET.Element, tag: str) -> str | None:
    node = frame.find(tag)
    return None if node is None else node.get("val")


def anchor_attr(anchor: ET.Element, name: str) -> str:
    value = anchor.get(name)
    if value is None:
        fail(f"an Anchor without {name}: {ET.tostring(anchor, encoding='unicode').strip()}")
    return value


def anchors(frame: ET.Element) -> dict[str, tuple[str, str, int]]:
    found = {}
    for anchor in frame.findall("Anchor"):
        # An Anchor without offset sits at offset 0, as the engine reads it.
        offset = int(anchor.get("offset", "0"))
        found[anchor_attr(anchor, "side")] = (anchor_attr(anchor, "relative"), anchor_attr(anchor, "pos"), offset)
    return found


def bars_bottom(map_dir: Path) -> int:
    """Lower edge of the energy bar dialog: the top left dialog lowest down."""
    text = (map_dir / BARS).read_text(encoding="utf-8")
    found = re.findall(r"DialogCreate\(\d+, (\d+), c_anchorTopLeft, \d+, (\d+), false\);", text)
    if not found:
        fail(f"{BARS} has no top left bar dialog")
    return max(int(height) + int(y) for height, y in found)


def frame(root: ET.Element, name: str) -> ET.Element:
    found = root.find(f"Frame[@name='{name}']")
    if found is None or found.get("type") != "GameMessageDisplay" or found.get("file") != "GameUI":
        fail(f"messages layout lacks the stock frame override {name}")
    if child_value(found, "AcceptsMouse") != "false":
        fail(f"{name} must not accept the mouse")
    return found


def check_size(found: ET.Element, name: str, size: tuple[int, int]) -> None:
    got = (child_value(found, "Width"), child_value(found, "Height"))
    if got != (str(size[0]), str(size[1])):
        fail(f"{name} must be {size[0]} x {size[1]}, is {got}")


def check_chat(map_dir: Path, root: ET.Element) -> None:
    chat = frame(root, CHAT)
    width, height = scaled(STOCK_CHAT[0]), scaled(STOCK_CHAT[1])
    check_size(chat, "ChatDisplay", (width, height))
    top = bars_bottom(map_dir) + BAR_GAP
    want = {
        "Top": ("$parent", "Min", top),
        "Left": ("$parent", "Min", CHAT_LEFT),
        "Bottom": ("$parent", "Min", top + height),
        "Right": ("$parent", "Min", CHAT_LEFT + width),
    }
    if anchors(chat) != want:
        fail(f"ChatDisplay anchors must be {want} (under the bars), are {anchors(chat)}")
    if child_value(chat, "Style") != CHAT_STYLE:
        fail(f"ChatDisplay must use the {CHAT_STYLE} style")


def check_error(root: ET.Element) -> None:
    error = frame(root, ERROR)
    check_size(error, "ErrorDisplay", ERROR_SIZE)
    half = ERROR_SIZE[0] // 2
    want = {
        "Top": ("$parent", "Max", -(ERROR_BOTTOM + ERROR_SIZE[1])),
        "Left": ("$parent", "Mid", -half),
        "Bottom": ("$parent", "Max", -ERROR_BOTTOM),
        "Right": ("$parent", "Mid", half),
    }
    if anchors(error) != want:
        fail(f"ErrorDisplay anchors must be {want} (bottom centre), are {anchors(error)}")


def check_style(map_dir: Path) -> None:
    styles = ET.parse(map_dir / STYLES).getroot()
    found = [style for style in styles.iter("Style") if style.get("name") == CHAT_STYLE]
    if len(found) != 1:
        fail(f"{CHAT_STYLE} font style missing or doubled")
    style = found[0]
    if style.get("template") != "ChatDisplay":
        fail(f"{CHAT_STYLE} must take the stock ChatDisplay style as template")
    if style.get("height") != str(scaled(STOCK_CHAT_FONT)):
        fail(f"{CHAT_STYLE} height must be {scaled(STOCK_CHAT_FONT)} (66 % of {STOCK_CHAT_FONT})")
    if style.get("vjustify") != "Top":
        fail(f"{CHAT_STYLE} must start its lines at the top")


def check_messages_layout(map_dir: Path) -> None:
    index = (map_dir / INDEX).read_text(encoding="utf-8")
    if "UI/Layout/Custom/ScobaMessages.SC2Layout" not in index:
        fail("DescIndex.SC2Layout must include the messages layout")
    root = ET.parse(map_dir / LAYOUT).getroot()
    check_chat(map_dir, root)
    check_error(root)
    check_style(map_dir)
