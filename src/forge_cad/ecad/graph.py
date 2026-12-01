"""Schematic graph model.

Schematics are graphs: nodes are components/pins, edges are nets (wires). This
mirrors the "schematics-as-graphs" insight and is consumed by the mechanical
CAD when parts connect electrically (e.g. a motor pin -> a connector -> a bus).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from collections import defaultdict
from typing import Iterable


@dataclass
class Pin:
    name: str
    component: str
    kind: str = "signal"      # signal, power, ground, net
    net: str = None
    direction: str = "i"       # input/output (for hierarchy)


@dataclass
class Net:
    """A net = connected group of pins on the same electrical node."""
    name: str
    members: set[str] = field(default_factory=set)


class Schematic:
    def __init__(self):
        self.pins: dict[str, Pin] = {}
        self.nets: dict[str, Net] = {}

    def connect(self, name: str, pins: Iterable[str], kind: str = "signal"):
        """Alias for add_component: register a component and its pins."""
        return self.add_component(name, pins, kind)

    def add_component(self, name: str, pins: Iterable[str], kind: str = "signal"):
        """Register a component and its pins on a net."""
        for p in pins:
            pin = Pin(name=p, component=name, kind=kind)
            pin.net = name + "_" + p
            self.pins[name + "." + p] = pin
        return name

    def net_of(self, component: str, pin: str) -> str:
        key = component + "." + pin
        return self.pins[key].net if key in self.pins else None

    def connected(self, a: tuple, b: tuple) -> bool:
        """True if pin a and pin b share a net."""
        na = self.net_of(a[0], a[1])
        nb = self.net_of(b[0], b[1])
        return bool(na) and na == nb

    def net_members(self, component: str, pin: str) -> list[str]:
        net_name = self.net_of(component, pin)
        if net_name is None:
            return []
        return sorted({m for m, p in self.pins.items() if p.net == net_name})

    def to_dict(self) -> dict:
        pins = list(self.pins.values())
        components = sorted({pin.component for pin in pins})
        nets = {}
        for net in {pin.net for pin in pins}:
            if not net:
                continue
            members = sorted(m for m, pin in self.pins.items()
                             if pin.net == net)
            nets[net] = members
        return {"components": components, "nets": nets}
