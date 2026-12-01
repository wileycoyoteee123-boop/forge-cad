"""ECAD project registry: parts, SPICE models, and mechanical footprints.

A part is an electrical component with:
* a SPICE-compatible model (resistor/capacitor/etc.),
* a mechanical footprint (the CAD body / mounting params),
* electrical + mechanical specs (voltage, power, size).

This is the bridge where "electrical" and "mechanical" share the same part.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from .graph import Schematic


@dataclass
class Part:
    name: str
    spice_model: str
    category: str
    specs: dict = field(default_factory=dict)
    footprint: Optional[dict] = None
    mechanical_params: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = {
            "name": self.name,
            "spice_model": self.spice_model,
            "category": self.category,
            "specs": self.specs,
        }
        if self.footprint:
            d["footprint"] = self.footprint
        return d


class EcadProject:
    def __init__(self, name: str = "project"):
        self.name = name
        self.parts: dict[str, Part] = {}
        self.schematic = Schematic()

    def register_part(self, part: Part) -> str:
        self.parts[part.name] = part
        return part.name

    def connect(self, component: str, pins, kind: str = "signal"):
        return self.schematic.add_component(component, pins, kind)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "parts": {k: v.to_dict() for k, v in self.parts.items()},
            "schematic": self.schematic.to_dict(),
        }
