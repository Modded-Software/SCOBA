"""The plan as text (R-USC-9): every value written, every link left, and why."""

from __future__ import annotations

from .entries import Plan


def lines(plan: Plan) -> list[str]:
    out = [f"unit scale plan, profiles {plan.profiles_sha}", f"units {len(plan.units)}: {' '.join(plan.units)}"]
    out.append(f"legs (footprint step): {' '.join(plan.legs) or '-'}")
    out.append("")
    out.append("changed: catalog id field: stock -> value (why)")
    for entry in plan.entries:
        for f in entry.fields:
            attrs = dict(f.attrs)
            index = attrs.pop("index", None)
            name = f.tag + (f"[{index}]" if index is not None else "")
            value = " ".join(f"{k}={v}" for k, v in attrs.items())
            stock = f.stock or "-"
            out.append(f"  {entry.catalog} {entry.id} {name}: {stock} -> {value} ({f.why})")
    out.append("")
    out.append(f"footprints {len(plan.footprints)}: {' '.join(ident for ident, _ in plan.footprints)}")
    out.append(f"death copies {len(plan.deaths)}:")
    out.extend(f"  {d.model}: {d.entry} -> {d.target} x{d.stretch}" for d in plan.deaths)
    out.append("")
    out.append(f"left unchanged {len(plan.skipped)}:")
    out.extend(f"  {s.what}: {s.reason}" for s in plan.skipped)
    return out


def text(plan: Plan) -> str:
    return "\n".join(lines(plan)) + "\n"
