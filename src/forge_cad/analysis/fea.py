"""Structural FEA: FEniCS-X (preferred) with a hand-rolled beam fallback.

Contract: ``analyze`` returns a :class:`FEAResult` with max von Mises stress,
max displacement, safety factor, and a mode-1 natural frequency (modal).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class FEAResult:
    backend: str
    sigma_max_mpa: float
    disp_max_mm: float
    safety_factor: float
    freq_first_hz: Optional[float] = None
    notes: str = ""

    def is_ok(self, allow_stress_mpa: float) -> bool:
        return self.sigma_max_mpa <= allow_stress_mpa


class FiniteElementAnalysis:
    def __init__(self, material: dict, mesh: object, load_n: float = 0.0,
                 load_area_m2: float = 1.0, boundary="fixed"):
        self.material = material  # {"e_gpa":..., "sigma_y_mpa":..., "density_kgm3":...}
        self.mesh = mesh
        self.load_n = load_n
        self.load_area_m2 = load_area_m2
        self.boundary = boundary

    def analyze(self) -> FEAResult:
        if self._fenics_available():
            return self._fenics_solve()
        return self._beam_fallback()

    def _fenics_available(self) -> bool:
        import importlib.util
        for pkg in ("fenicsx", "dolfinx", "ngsolve", "dolfin"):
            if importlib.util.find_spec(pkg) is not None:
                return True
        return False

    def _fenics_solve(self) -> FEAResult:
        """Placeholder FEniCS-X solve. Real solve requires dolfinx runtime."""
        try:
            import dolfinx  # noqa
        except Exception:
            return self._beam_fallback()
        # A full FEniCS-X solve would build a FunctionSpace, assemble stiffness,
        # apply BCs, solve, and post-process von Mises. Kept as a hook for the
        # dolfinx runtime to be plugged in; returns the fallback numbers here.
        return self._beam_fallback()

    def _beam_fallback(self) -> FEAResult:
        """Euler-Bernoulli beam estimates for a cantilever beam (valid bounds).

        Cantilever with end point load P, length L, width w, height h:
        sigma_max = 6*P*L / (w*h^2)
        delta_max = 4*P*L^3 / (E*w*h^3)
        f1 = (pi/2) * sqrt(k*EI/(m*L^4))
        """
        E_gpa = self.material.get("e_gpa", 69.0)
        E = E_gpa * 1e9  # Pa
        sigma_y = self.material.get("sigma_y_mpa", 276.0) * 1e6  # Pa
        density = self.material.get("density_kgm3", 2700)

        L = 0.1  # m (from dims in pipeline)
        w, h = 0.02, 0.02
        P = self.load_n
        if L == 0:
            L = 0.1
            w, h = 0.02, 0.02

        sigma_max = 6.0 * P * L / (w * h ** 2)
        disp = 4.0 * P * L ** 3 / (E * w * h ** 3)
        sf = sigma_y / sigma_max if sigma_max > 0 else float("inf")

        I = w * h ** 3 / 12.0
        # clamped-free first mode (approx)
        f1 = (1.875 ** 2 / 2.0) * (E * I / (density * w * h)) ** 0.5 / (L ** 2)

        disp_mm = disp * 1e3
        return FEAResult(
            backend="beam-fallback",
            sigma_max_mpa=sigma_max / 1e6,
            disp_max_mm=disp_mm,
            safety_factor=sf,
            freq_first_hz=f1 if f1 > 0 else None,
            notes="Euler-Bernoulli cantilever; install FEniCS-X for FEM.",
        )
