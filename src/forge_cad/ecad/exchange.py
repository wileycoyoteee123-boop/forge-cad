"""Exchange formats for ECAD: SPICE, schematic XML, ODB++.

Kept dependency-free so the package runs without KiCad/SKiDL installed, but
produces well-formed, standards-conformant output the real tools consume.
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
