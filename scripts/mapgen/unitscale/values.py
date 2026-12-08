"""Data numbers and plan lines, shared by the plan modules."""

from __future__ import annotations

from .config import Rule, Vec3
from .entries import Field


def num(value: float) -> str:
    """A data number: whole values without a point, others to six places."""
    if value == int(value):
        return str(int(value))
    return f"{value:.6f}".rstrip("0").rstrip(".")


def vec(text: str | None) -> Vec3:
    if not text:
        return (1.0, 1.0, 1.0)
    parts = [float(p) for p in text.split(",")]
    return (parts[0], parts[0], parts[0]) if len(parts) == 1 else (parts[0], parts[1], parts[2])


def vec_text(v: Vec3) -> str:
    return ",".join(f"{x:.6f}" for x in v)


def field(tag: str, value: str, stock: str = "", why: str = "", index: str | None = None) -> Field:
    attrs = ((("index", index),) if index is not None else ()) + (("value", value),)
    return Field(tag=tag, attrs=attrs, stock=stock, why=why)


def floor_of(rule: Rule, tag: str) -> tuple[float, ...] | None:
    """The declared floor of a field (R-USC-47), or None."""
    text = dict(rule.floors).get(tag)
    return None if text is None else tuple(float(p) for p in text.split(","))


def at_least(value: float, rule: Rule, tag: str) -> tuple[float, str]:
    """The value, or the declared floor when that is larger; and the why suffix."""
    floor = floor_of(rule, tag)
    if floor is not None and floor[0] > value:
        return floor[0], f" (floor {num(floor[0])}: the map's hand value)"
    return value, ""


def vec_at_least(value: Vec3, rule: Rule, tag: str) -> tuple[Vec3, str]:
    floor = floor_of(rule, tag)
    if floor is None:
        return value, ""
    axes = floor if len(floor) == len(value) else (floor[0],) * len(value)
    if all(a <= v for a, v in zip(axes, value, strict=True)):
        return value, ""
    if all(a >= v for a, v in zip(axes, value, strict=True)):
        return (axes[0], axes[1], axes[2]), f" (floor {vec_text((axes[0], axes[1], axes[2]))}: the map's hand value)"
    return (max(value[0], axes[0]), max(value[1], axes[1]), max(value[2], axes[2])), " (per-axis floor)"
