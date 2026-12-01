"""Parametric parameter primitives for the forge-cad design model.

A :class:`Parameter` is the single source of truth for a dimensioned quantity.
It is either *resolved* (has a value or a derivable expression) or *missing*
(the headline "what do we ask the user for" signal).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

# Design spaces for a parameter's domain.
CONTINUOUS = "continuous"
DISCRETE = "discrete"          # integer-ish / numeric-with-bands
CATEGORICAL = "categorical"    # pick from a finite set of options


@dataclass(frozen=True)
class Bounds:
    lb: Optional[float] = None
    ub: Optional[float] = None

    def contains(self, value: float) -> bool:
        if self.lb is not None and value < self.lb:
            return False
        if self.ub is not None and value > self.ub:
            return False
        return True


@dataclass
class Parameter:
    name: str
    value: Optional[float] = None
    unit: Optional[str] = None
    bounds: Bounds = field(default_factory=Bounds)
    domain: str = CONTINUOUS
    options: tuple = ()            # for CATEGORICAL / DISCRETE selection
    bounds_for: Optional[dict] = None  # {option: Bounds} for categorical choices
    source: Optional[str] = None   # "requirement", "nl_parse", "default", "solver", "user"
    derived_from: Optional[str] = None  # requirement id this parameter traces to

    def is_resolved(self) -> bool:
        """A parameter is resolved when it carries a usable value."""
        return self.value is not None and (
            self.domain == CATEGORICAL or isinstance(self.value, (int, float))
        )

    def has_bounds(self) -> bool:
        return self.bounds is not None and (
            self.bounds.lb is not None or self.bounds.ub is not None
        )

    def satisfies_bounds(self, value: Optional[float] = None) -> bool:
        v = value if value is not None else self.value
        if v is None or not self.has_bounds():
            return True
        return self.bounds.contains(float(v))

    def default(self) -> Optional[float]:
        """Best single guess used by the resolver when nothing else resolves it."""
        if self.domain == CATEGORICAL and self.options:
            return self.options[0]
        if not self.has_bounds():
            return None
        lb, ub = self.bounds.lb, self.bounds.ub
        if lb is not None and ub is not None:
            return float((lb + ub) / 2.0)
        if lb is not None:
            return float(lb)
        if ub is not None:
            return float(ub)
        return None

    @property
    def is_missing(self) -> bool:
        return not self.is_resolved()

    def to_dict(self) -> dict:
        d = {
            "name": self.name,
            "domain": self.domain,
            "unit": self.unit,
            "bounds": {"lb": self.bounds.lb, "ub": self.bounds.ub},
            "options": list(self.options) if self.domain == CATEGORICAL else None,
        }
        if self.value is not None:
            d["value"] = float(self.value)
        if self.source:
            d["source"] = self.source
        if self.derived_from:
            d["derived_from"] = self.derived_from
        return d

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        v = self.value
        return f"Parameter({self.name}, value={v}, domain={self.domain})"
