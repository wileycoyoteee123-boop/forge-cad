"""Electrical design (EDA) — schematics-as-graph + part registry + exchange.

See research: schematic is a graph (nodes=components/pins, edges=nets),
consumable by the mechanical CAD when parts connect electrically.
"""
from .graph import Schematic, Pin, Net
from .model import EcadProject, Part
from . import exchange

__all__ = ["Schematic", "Pin", "Net", "EcadProject", "Part", "exchange"]
