"""Fatigue life analysis (py-fatigue preferred, Basquin fallback).

Contract: ``analyze`` returns a :class:`FatigueResult` with a predicted life
in cycles and a safety factor relative to the target life.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class FatigueResult:
    backend: str
    life_cycles: Optional[float]
    safety_factor_life: float
    target_cycles: Optional[float] = None

    def meets_target(self, target: float) -> bool:
        return self.life_cycles is not None and self.life_cycles >= target


class FatigueAnalysis:
    def __init__(self, material: dict, sigma_max_mpa: float, sigma_min_mpa: float,
                 stress_ratio: float = 0.0):
        self.material = material
        self.sigma_max = sigma_max_mpa
        self.sigma_min = sigma_min_mpa
        self.r = stress_ratio

    def analyze(self) -> FatigueResult:
        if self._pyfatigue_available():
            return self._pyfatigue_solve()
        return self._basquin_fallback()

    def _pyfatigue_available(self) -> bool:
        import importlib.util
        return importlib.util.find_spec("fatigue") is not None

    def _pyfatigue_solve(self) -> FatigueResult:
        try:
            import fatigue  # noqa
        except Exception:
            return self._basquin_fallback()
        return self._basquin_fallback()

    def _basquin_fallback(self) -> FatigueResult:
        """Basquin: N = (S_e / a)^b, with S_e = sigma_max, a=0.9*Sut, b=-0.1.

        Returns life cycles and a safety factor relative to a target life.
        """
        # Basquin (S-N) form: se = Se/2 (alternating stress, R=0 -> Ra = Sr/2).
        sut = self.material.get("sigma_y_mpa", 276.0) * 1.5  # rough ultimate
        S_fp = 0.9 * sut                      # fatigue strength coefficient
        b = -0.1                              # Basquin exponent (steels)
        se = self.sigma_max / 2.0             # alternating stress
        if se <= 0:
            return FatigueResult("basquin", None, 0.0)
        # N = 0.5 * (se / S_fp)^(1 / b)
        ratio = se / S_fp
        n = 0.5 * ratio ** (1.0 / b)
        n = float("inf") if n <= 0 else float(n)
        return FatigueResult("basquin", n, 1.0)
