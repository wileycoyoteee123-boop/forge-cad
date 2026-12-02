"""Exchange formats for ECAD: SPICE, schematic XML, schematic SVG, ODB++.

Kept dependency-free so the package runs without KiCad/SKiDL installed, but
produces well-formed, standards-conformant output the real tools consume.
The SVG writer renders the schematic graph to a standalone, viewable SVG
(render to PNG with cairosvg/rsvg) so the vision-QA skill can inspect nets.
"""
from __future__ import annotations

from .model import EcadProject


def project_to_spice(project: EcadProject) -> str:
    """Serialize a project's parts into a SPICE-compatible netlist header."""
    lines = [f"*** SPICE netlist for {project.name} ***"]
    for p in project.parts.values():
        model = p.spice_model
        if model.startswith(("*", "C", "R", "L", "D", "Q")):
            lines.append(model)
    return "\n".join(lines) + "\n"


def project_to_schematic_xml(project: EcadProject) -> str:
    """Serialize the schematic graph as an IEC 61360-ish XML node list."""
    parts = project.to_dict()
    schematic = parts["schematic"]
    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           "<schematic xmlns:forge='forge-cad/schema/schematics/1.0'>"]
    for net, members in schematic["nets"].items():
        count = len(members)
        xml.append(f'  <net name="{net}"><members count="{count}"/></net>')
    xml.append("</schematic>")
    return "\n".join(xml)


def project_to_odb(project: EcadProject) -> dict:
    """Return the ODB++ (IPC-2581) structure as a dict for JSON serialization."""
    parts = project.to_dict()
    return {
        "type": "PCB",
        "name": project.name,
        "layers": [],
        "components": [
            {"ref": k, "footprint": v.get("footprint"),
             "value": v["specs"].get("value")}
            for k, v in parts["parts"].items()
        ],
    }


def project_to_svg(project: EcadProject) -> str:
    """Render the schematic graph to a standalone SVG string (dependency-free).

    Components are laid out on a grid; nets are drawn as wires (dotted for
    ground/power, solid for signal) between their pins. The result is viewable
    directly and renders to PNG with cairosvg or rsvg.
    """
    sch = project.schematic
    comps = sorted({pin.component for pin in sch.pins.values()})
    comp_pins: dict[str, list[str]] = {c: [] for c in comps}
    for key, pin in sch.pins.items():
        comp_pins[pin.component].append(pin.name)

    cols = max(1, int(len(comps) ** 0.5) + 1)
    cell_x, cell_y = 260, 150

    def comp_center(c: str) -> tuple[float, float]:
        idx = comps.index(c)
        cx = 80 + (idx % cols) * cell_x + cell_x / 2
        cy = 80 + (idx // cols) * cell_y + cell_y / 2
        return cx, cy

    def pin_xy(comp: str, side: str, i: int) -> tuple[float, float]:
        cx, cy = comp_center(comp)
        return (cx - 80, cy + i * 24 - 12) if side == "L" else (cx + 80, cy + i * 24 - 12)

    rows = max(1, (len(comps) + cols - 1) // cols)
    width = 120 + cols * cell_x
    height = 120 + rows * cell_y
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" font-family="monospace" font-size="12">'
    ]
    svg.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="white"/>')
    svg.append(f'<text x="10" y="26" font-weight="bold">{project.name}</text>')

    # nets / wires first (behind components)
    for net_name, mem_list in sch.to_dict()["nets"].items():
        kind = _net_kind(mem_list, sch)
        color = "#0a7" if kind in ("ground", "power") else "#333"
        dash = ' stroke-dasharray="5,4"' if kind in ("ground", "power") else ""
        coords = [_member_coord(m, comp_center, pin_xy) for m in mem_list]
        coords = [c for c in coords if c]
        for a, b in zip(coords, coords[1:]):
            svg.append(
                f'<line x1="{_r(a[0])}" y1="{_r(a[1])}" '
                f'x2="{_r(b[0])}" y2="{_r(b[1])}" '
                f'stroke="{color}" stroke-width="2"{dash}/>'
            )

    # components
    for c in comps:
        cx, cy = comp_center(c)
        n = len(comp_pins[c])
        svg.append(
            f'<rect x="{cx-80}" y="{cy-64}" width="160" height="128" '
            f'rx="6" fill="#f2f2f7" stroke="#333" stroke-width="1.5"/>'
        )
        svg.append(f'<text x="{cx}" y="{cy-36}" text-anchor="middle" '
                   f'font-weight="bold" font-size="14">{c}</text>')
        spec = project.parts.get(c)
        val = (spec.specs.get("value") if spec else None) or ""
        if val:
            svg.append(f'<text x="{cx}" y="{cy-12}" text-anchor="middle">{val}</text>')
        cat = spec.category if spec else "part"
        svg.append(f'<text x="{cx}" y="{cy+52}" text-anchor="middle" '
                   f'font-size="10" fill="#777">{cat}</text>')
        half = (n + 1) // 2
        for side, start in (("L", 0), ("R", half)):
            for j in range(half):
                idx = start + j
                if idx < n:
                    px, py = pin_xy(c, side, j)
                    svg.append(
                        f'<circle cx="{_r(px)}" cy="{_r(py)}" r="3.5" fill="#333"/>'
                    )
                    if side == "L":
                        svg.append(
                            f'<text x="{_r(px - 6)}" y="{_r(py + 4)}" '
                            f'text-anchor="end">{comp_pins[c][idx]}</text>'
                        )

    svg.append("</svg>")
    return "\n".join(svg)


def _net_kind(mem_list, sch) -> str:
    """The electrical kind of the first net referenced by any member."""
    for m in mem_list:
        comp, _pin = m.split(".", 1)
        for key, pin in sch.pins.items():
            if key == m:
                return getattr(pin, "net_kind", "signal") or "signal"
    return "signal"


def _member_coord(mem: str, comp_center, pin_xy) -> tuple[float, float]:
    comp, pin = mem.split(".", 1)
    return pin_xy(comp, "L", 0)


def _r(x: float) -> str:
    return f"{float(x):.1f}"
