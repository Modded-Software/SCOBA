"""Install the from-scratch loot reference code into a copied map folder.

The loot profile copies the built map for its engine shell (terrain, game
data, trigger libs), then this replaces the whole of scripts/app with the
loot reference modules. No SCOBA gameplay code remains. The core feature
switches the testkit patches are written as stand-ins (SPEC-LOOT-UI 11).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from . import textures

MODULES = (
    "loot_data",
    "loot_backend",
    "loot_cursor",
    "loot_ui",
    "loot_ui_tip",
    "loot_ui_hover",
    "loot_ui_confirm",
    "loot_ui_sm",
    "loot_ui_smev",
    "loot_ui_input",
    "loot_init",
)

MAIN = (
    "// Module: main (loot reference, generated)\n"
    + "".join(f'include "scripts/app/loot/{name}"\n' for name in MODULES)
    + "\nvoid InitLibs () {\n    gf_LootInitLibs();\n}\n"
    + "\nvoid main () {\n    gf_LootInit();\n}\n"
)

CORE_STUBS = {
    "intro.galaxy": "// Loot reference stand-in.\nconst bool c_INTRO_ENABLED = true;\n",
    "base_ai.galaxy": "// Loot reference stand-in.\nconst bool c_BASE_AI_ENABLED = true;\n",
    "hero_save.galaxy": "// Loot reference stand-in.\nconst bool c_HERO_SAVE_ENABLED = true;\n",
}

# Draggable bag frames (operator 2026-12-13). A Control frame with Draggable
# set is dragged by the engine itself; no mouse triggers are needed. Reference:
# abrahamYG/SC2Reference "Draggable Frame Sample Map". The script hooks each
# frame, sizes it, and places the slots inside it. The frame name is the
# hookup path under UIContainer/FullscreenUpperContainer. The third value is
# the slot count; it must match gv_lootSlots in loot_data.galaxy.
BAG_FRAMES = (
    ("LootBag0", "Bag", 16),
    ("LootBag1", "Bag 1", 8),
    ("LootBag2", "Bag 2", 8),
    ("LootBag3", "Bag 3", 8),
    ("LootBag4", "Bag 4", 8),
    ("LootDoll", "Equipment", 19),
)

# Design D, drag only (operator 2026-12-13, option A). Each slot is a fixed
# empty face (Face{i}) inside its bag frame, and a draggable Button
# ({bag}Slot{i}) at the top level holding the item Icon and Count. The Button
# is shown only while it holds an item (operator: empty slots invisible and
# not draggable); the face takes the hover, so an empty slot is still a drop
# target and shows its tooltip. The Button
# is top-level so a drag is never clipped by its bag (operator: a Button
# inside the bag was cut off at the bag edge). The script pins each Button to
# its face (DialogControlSetPositionRelative), so it follows a dragged bag,
# and pins it back after a drop. Its Click on release is the drop signal
# (SPEC-LOOT-UI 14). Children never take the mouse.
SLOT_EMPTY = "Assets\\Textures\\btn-border-queue-trainingslot01-disabled.dds"
SLOT_PRIORITY = 800

SLOT_FACE = """            <Frame type="Image" name="Face{i}">
                <Anchor side="Top" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Left" relative="$parent" pos="Min" offset="0"/>
                <Width val="48"/>
                <Height val="48"/>
                <Texture val="{empty}"/>
                <AcceptsMouse val="true"/>
            </Frame>
"""

SLOT_BUTTON = """        <Frame type="Button" name="{bag}Slot{i}">
            <Anchor side="Top" relative="$parent" pos="Min" offset="0"/>
            <Anchor side="Left" relative="$parent" pos="Min" offset="0"/>
            <Width val="48"/>
            <Height val="48"/>
            <RenderPriority val="{priority}"/>
            <Draggable val="true"/>
            <DragConstraintFrame val="$parent"/>
            <Visible val="false"/>
            <Frame type="Image" name="Icon">
                <Anchor side="Top" relative="$parent" pos="Min" offset="2"/>
                <Anchor side="Bottom" relative="$parent" pos="Max" offset="-2"/>
                <Anchor side="Left" relative="$parent" pos="Min" offset="2"/>
                <Anchor side="Right" relative="$parent" pos="Max" offset="-2"/>
                <Texture val="{empty}"/>
                <AcceptsMouse val="false"/>
            </Frame>
            <Frame type="Label" name="Count">
                <Anchor side="Bottom" relative="$parent" pos="Max" offset="-4"/>
                <Anchor side="Left" relative="$parent" pos="Min" offset="3"/>
                <Anchor side="Right" relative="$parent" pos="Max" offset="-3"/>
                <Height val="18"/>
                <AcceptsMouse val="false"/>
            </Frame>
        </Frame>
"""

# The bag frame is a draggable Button (operator 2026-12-14: a click on the
# title bar must bring the bag on top). The engine sends a Click for a
# Button on a plain click and on the release of a drag (dragprobe 4, 5); a
# draggable Control sends none. Its text lives in layout Labels (Title,
# DollName{i}); the script only sets their text.
LAYOUT_FRAME = """        <Frame type="Button" name="{name}">
            <Anchor side="Top" relative="$parent" pos="Min" offset="0"/>
            <Anchor side="Left" relative="$parent" pos="Min" offset="0"/>
            <Width val="200"/>
            <Height val="200"/>
            <RenderPriority val="500"/>
            <Draggable val="true"/>
            <DragConstraintFrame val="$parent"/>
            <DragCursor val="GripClosed"/>
            <DragHoverCursor val="GripOpen"/>
            <Visible val="false"/>
            <Frame type="Image" name="Background">
                <Anchor side="Top" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Bottom" relative="$parent" pos="Max" offset="0"/>
                <Anchor side="Left" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Right" relative="$parent" pos="Max" offset="0"/>
                <Texture val="{panel}"/>
                <TextureType val="NineSlice"/>
                <Color val="35,35,35"/>
                <AcceptsMouse val="false"/>
            </Frame>
            <Frame type="Label" name="Title">
                <Anchor side="Top" relative="$parent" pos="Min" offset="4"/>
                <Anchor side="Left" relative="$parent" pos="Min" offset="8"/>
                <Anchor side="Right" relative="$parent" pos="Max" offset="-8"/>
                <Height val="20"/>
                <AcceptsMouse val="false"/>
            </Frame>
{slots}        </Frame>
"""

# A paperdoll slot name, beside its face (the script places and fills it).
DOLL_NAME = """            <Frame type="Label" name="DollName{i}">
                <Anchor side="Top" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Left" relative="$parent" pos="Min" offset="0"/>
                <Width val="76"/>
                <Height val="20"/>
                <AcceptsMouse val="false"/>
            </Frame>
"""


# The tooltip lives in the same GameUI layer as the bags, with a higher
# RenderPriority than the bags and the slot Buttons. A trigger dialog cannot
# be raised above a GameUI layout frame, so it is a layout Control too. One
# Label holds every line; with a width and no height it wraps and grows
# (sc2mapster wiki, Layout Tutorial: a label sizes to its text). The fill and
# the faint-green border are anchored to its bottom, so the tooltip grows
# with the text (operator 2026-12-14: wrap, thin faint-green border, rounded).
TIP_W = 225  # 75% of 300 (operator 2026-12-14); loot_ui c_LOOT_UI_TIPW
TIP_PAD = 10
TIP_PRIORITY = 900
TIP_BORDER_COLOR = "110,190,120"
TIP_FRAME = """        <Frame type="Control" name="LootTip">
            <Anchor side="Top" relative="$parent" pos="Min" offset="0"/>
            <Anchor side="Left" relative="$parent" pos="Min" offset="0"/>
            <Width val="{width}"/>
            <Height val="40"/>
            <RenderPriority val="{priority}"/>
            <AcceptsMouse val="false"/>
            <Visible val="false"/>
            <Frame type="Image" name="Fill">
                <Anchor side="Top" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Left" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Right" relative="$parent" pos="Max" offset="0"/>
                <Anchor side="Bottom" relative="$parent/Text" pos="Max" offset="{pad}"/>
                <Texture val="{fill}"/>
                <TextureType val="NineSlice"/>
                <Color val="10,10,12"/>
                <AcceptsMouse val="false"/>
            </Frame>
            <Frame type="Image" name="Border">
                <Anchor side="Top" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Left" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Right" relative="$parent" pos="Max" offset="0"/>
                <Anchor side="Bottom" relative="$parent/Text" pos="Max" offset="{pad}"/>
                <Texture val="{border}"/>
                <TextureType val="NineSlice"/>
                <Color val="{border_color}"/>
                <AcceptsMouse val="false"/>
            </Frame>
            <Frame type="Label" name="Text">
                <Anchor side="Top" relative="$parent" pos="Min" offset="{pad}"/>
                <Anchor side="Left" relative="$parent" pos="Min" offset="12"/>
                <Anchor side="Right" relative="$parent" pos="Max" offset="-12"/>
                <AcceptsMouse val="false"/>
            </Frame>
        </Frame>
"""

# Engine drag probe (operator 2026-12-13, design C). LootDragTop is a
# draggable item icon on its own; LootDragBag is a draggable box holding a
# draggable item icon (the slot case). Hidden until the dragprobe group shows
# them. The probe records what the engine reports during and after a drag.
DRAG_ICON = "Assets\\Textures\\btn-ability-kerrigan_revive.dds"

DRAG_ITEM = """{indent}<Frame type="{ftype}" name="{name}">
{indent}    <Anchor side="Top" relative="$parent" pos="Min" offset="{y}"/>
{indent}    <Anchor side="Left" relative="$parent" pos="Min" offset="{x}"/>
{indent}    <Width val="64"/>
{indent}    <Height val="64"/>
{indent}    <RenderPriority val="{priority}"/>
{indent}    <Draggable val="true"/>
{indent}    <DragConstraintFrame val="{constraint}"/>
{indent}    <DragCursor val="GripClosed"/>
{indent}    <DragHoverCursor val="GripOpen"/>
{indent}    <Visible val="{visible}"/>
{indent}    <Frame type="Image" name="Icon">
{indent}        <Anchor side="Top" relative="$parent" pos="Min" offset="0"/>
{indent}        <Anchor side="Bottom" relative="$parent" pos="Max" offset="0"/>
{indent}        <Anchor side="Left" relative="$parent" pos="Min" offset="0"/>
{indent}        <Anchor side="Right" relative="$parent" pos="Max" offset="0"/>
{indent}        <Texture val="{icon}"/>
{indent}        <AcceptsMouse val="false"/>
{indent}    </Frame>
{indent}</Frame>
"""

DRAG_BAG = """        <Frame type="Control" name="LootDragBag">
            <Anchor side="Top" relative="$parent" pos="Min" offset="300"/>
            <Anchor side="Left" relative="$parent" pos="Min" offset="900"/>
            <Width val="220"/>
            <Height val="160"/>
            <RenderPriority val="600"/>
            <Draggable val="true"/>
            <DragConstraintFrame val="$parent"/>
            <Visible val="false"/>
            <Frame type="Image" name="Background">
                <Anchor side="Top" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Bottom" relative="$parent" pos="Max" offset="0"/>
                <Anchor side="Left" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Right" relative="$parent" pos="Max" offset="0"/>
                <Color val="60,35,35"/>
                <AcceptsMouse val="false"/>
            </Frame>
{item}        </Frame>
"""


# Drop targets: a row of slots under the drag area, Buttons like the real bag
# slots. Probe 3 listens for every control event on them.
DRAG_SLOTS = 4

DRAG_SLOT = """        <Frame type="Button" name="LootDragSlot{k}">
            <Anchor side="Top" relative="$parent" pos="Min" offset="520"/>
            <Anchor side="Left" relative="$parent" pos="Min" offset="{x}"/>
            <Width val="72"/>
            <Height val="72"/>
            <RenderPriority val="550"/>
            <AcceptsMouse val="true"/>
            <Visible val="false"/>
            <Frame type="Image" name="Background">
                <Anchor side="Top" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Bottom" relative="$parent" pos="Max" offset="0"/>
                <Anchor side="Left" relative="$parent" pos="Min" offset="0"/>
                <Anchor side="Right" relative="$parent" pos="Max" offset="0"/>
                <Color val="35,60,35"/>
                <AcceptsMouse val="false"/>
            </Frame>
        </Frame>
"""


def _drag_probe() -> str:
    slots = "".join(DRAG_SLOT.format(k=k, x=400 + k * 90) for k in range(DRAG_SLOTS))
    button = DRAG_ITEM.format(
        ftype="Button",
        indent=" " * 8,
        name="LootDragBtn",
        x=600,
        y=300,
        priority=700,
        constraint="$parent",
        visible="false",
        icon=DRAG_ICON,
    )
    top = DRAG_ITEM.format(
        ftype="Control",
        indent=" " * 8,
        name="LootDragTop",
        x=400,
        y=300,
        priority=700,
        constraint="$parent",
        visible="false",
        icon=DRAG_ICON,
    )
    nested = DRAG_ITEM.format(
        ftype="Control",
        indent=" " * 12,
        name="Item",
        x=20,
        y=40,
        priority=650,
        constraint="$parent/$parent",
        visible="true",
        icon=DRAG_ICON,
    )
    return slots + top + button + DRAG_BAG.format(item=nested)


def _bag_frame(name: str, title: str, slots: int) -> str:
    body = "".join(SLOT_FACE.format(i=i, empty=SLOT_EMPTY) for i in range(slots))
    if name == "LootDoll":
        body += "".join(DOLL_NAME.format(i=i) for i in range(slots))
    return LAYOUT_FRAME.format(name=name, title=title, slots=body, panel=textures.layout_path(textures.FILL50))


def _tip_frame() -> str:
    return TIP_FRAME.format(
        width=TIP_W,
        priority=TIP_PRIORITY,
        pad=TIP_PAD,
        fill=textures.layout_path(textures.FILL),
        border=textures.layout_path(textures.BORDER),
        border_color=TIP_BORDER_COLOR,
    )


def _slot_buttons(name: str, slots: int) -> str:
    return "".join(SLOT_BUTTON.format(bag=name, i=i, priority=SLOT_PRIORITY, empty=SLOT_EMPTY) for i in range(slots))


def _layout() -> str:
    frames = "".join(_bag_frame(n, t, s) for n, t, s in BAG_FRAMES)
    frames += "".join(_slot_buttons(n, s) for n, _, s in BAG_FRAMES)
    frames += _tip_frame()
    frames += _drag_probe()
    return (
        '<?xml version="1.0" encoding="utf-8" standalone="yes"?>\n'
        "<Desc>\n"
        '    <Frame type="Frame" name="GameUI/UIContainer/FullscreenUpperContainer" file="GameUI">\n'
        f"{frames}"
        "    </Frame>\n"
        "</Desc>\n"
    )


def _install_layout(map_root: Path) -> None:
    layout_dir = map_root / "Base.SC2Data" / "UI" / "Layout"
    custom = layout_dir / "Custom"
    custom.mkdir(parents=True, exist_ok=True)
    (custom / "LootBags.SC2Layout").write_text(_layout(), encoding="utf-8", newline="\n")
    index = layout_dir / "DescIndex.SC2Layout"
    text = index.read_text(encoding="utf-8")
    include = '    <Include path="UI/Layout/Custom/LootBags.SC2Layout"/>\n'
    if "LootBags.SC2Layout" not in text:
        text = text.replace("</Desc>", include + "</Desc>")
        index.write_text(text, encoding="utf-8", newline="\n")


def install(map_root: Path, galaxy_dir: Path) -> None:
    app = map_root / "scripts" / "app"
    if app.exists():
        shutil.rmtree(app)
    test = map_root / "scripts" / "test"
    if test.exists():
        shutil.rmtree(test)
    loot = app / "loot"
    loot.mkdir(parents=True)
    for name in MODULES:
        shutil.copy2(galaxy_dir / f"{name}.galaxy", loot / f"{name}.galaxy")
    core = app / "core"
    core.mkdir(parents=True)
    for name, text in CORE_STUBS.items():
        (core / name).write_text(text, encoding="utf-8", newline="\n")
    (app / "main.galaxy").write_text(MAIN, encoding="utf-8", newline="\n")
    _install_layout(map_root)
    textures.apply(map_root)
