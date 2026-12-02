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
    net_kind: str = "signal"  # the electrical kind of this pin's net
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

    def join(self, key_a: str, key_b: str) -> None:
        """Connect two pins (across components) onto the same net (union).

        Merges the two nets: every pin on key_b's net is re-labelled onto
        key_a's net. O(n) per call, fine for schematic-sized graphs. Does NOT
        rewrite the kind label; use set_net_kind for that.
        """
        pa, pb = self.pins.get(key_a), self.pins.get(key_b)
        if pa is None or pb is None:
            raise KeyError(f"no such pin: {key_a} / {key_b}")
        na, nb = pa.net, pb.net
        if na == nb:
            return
        for pin in self.pins.values():
            if pin.net == nb:
                pin.net = na
        pa.net = na

    def join_net(self, key_a: str, key_b: str) -> None:
        """Alias kept for the CLI wiring helpers (two-pin union)."""
        self.join(key_a, key_b)

    def set_net_kind(self, key: str, kind: str) -> None:
        """Label the net a given pin belongs to (ground/power/signal)."""
        pin = self.pins.get(key)
        if pin is None:
            raise KeyError(key)
        pin.net_kind = kind
        for other in self.pins.values():
            if other.net == pin.net:
                other.net_kind = kind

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
