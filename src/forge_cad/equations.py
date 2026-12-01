"""Equations and constraints over the parameter graph.

An :class:`Equation` is a residual ``f(vars) = 0`` or a derivation
``lhs = rhs``. An :class:`Constraint` is an inequality ``f(vars) <= 0``.
Variables referenced here drive the dependency graph used for
underspecification detection.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional
from .params import Parameter


@dataclass
class Equation:
    """A residual equation f(vars) = 0, or a derivation expression."""

    name: str
    func: Callable  # callable(params: dict) -> float residual
    variables: tuple[str, ...] = ()
    derivation: bool = False
    rhs: Optional[float] = None  # for derivation: lhs = rhs
    source: Optional[str] = None
    bounds_for: tuple[str, ...] = ()  # parameters whose bounds this equation derives

    def residual(self, values: dict) -> float:
        return self.func(values)

    def depends_on(self, other: str) -> bool:
        return other in self.variables


@dataclass
class Constraint:
    """An inequality constraint f(vars) <= 0."""

    name: str
    func: Callable
    variables: tuple[str, ...] = ()
    kind: str = "inequality"
    source: Optional[str] = None
    severity: str = "violation"

    def violation(self, values: dict) -> float:
        """Return >0 if violated (by how much), 0 if satisfied."""
        v = self.func(values)
        return max(0.0, v)

    def depends_on(self, other: str) -> bool:
        return other in self.variables
