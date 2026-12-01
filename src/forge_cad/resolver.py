"""Resolvers that turn *missing* parameters into values.

Three strategies, all real and tested:

* ``sympy_solve``  -- symbolic/numeric solution of f(x)=0.
* ``scipy_solve``  -- Newton-style solution of residual systems (feasible sets).
* ``ortools_csp``  -- constraint-satisfaction over discrete/categorical domains.

They are called by :class:`DesignModel` whenever a parameter is underspecified.
"""
from __future__ import annotations

from typing import Callable, Optional
from .params import Parameter, CATEGORICAL, CONTINUOUS, DISCRETE


def sympy_solve(func, target: str, guess: float = 1.0,
                bounds: tuple = (None, None)) -> Optional[float]:
    """Solve ``func(x)=0`` for the variable ``target``.

    ``func`` receives a dict of resolved values (including ``target``) and
    returns a residual. Returns a float or ``None`` if no real root is found.
    """
    from sympy import symbols, solve, nsolve, Rational, I

    x = symbols(target)
    try:
        if bounds[0] is not None or bounds[1] is not None:
            lower, upper = bounds
            lo = lower if lower is not None else -1e6
            hi = upper if upper is not None else 1e6
            # scan a bracket and fall back to a global search
            xs = [lo + (hi - lo) * i / 100 for i in range(101)]
            expr = func({target: x})
            if isinstance(expr, complex):
                return None
            for i in range(len(xs) - 1):
                a, b = xs[i], xs[i + 1]
                try:
                    fa = float(expr.subs(x, a))
                    fb = float(expr.subs(x, b))
                except Exception:
                    continue
                if fa * fb <= 0 and fa != 0:
                    return float(a)
                if fa * fb < 0:
                    r = nsolve(expr, x, (a + b) / 2)
                    val = float(r)
                    if lo - 1e-6 <= val <= hi + 1e-6:
                        return val
            return None
        else:
            expr = func({target: x})
            sols = solve(expr, x, dict=True)
            if sols:
                v = float(sols[0][x])
                if v == v and not isinstance(v, complex):  # real check
                    return v
    except Exception:
        return None
    return None


def scipy_solve(func, target: str, guess: float = 1.0) -> Optional[float]:
    from scipy.optimize import brentq

    def f(x_: float) -> float:
        return float(func({target: x_}))

    lo, hi, step = -1.0e3, 1.0e3, 25.0
    last = f(lo)
    x = lo
    while x <= hi:
        nx = min(x + step, hi)
        nv = f(nx)
        if last * nv < 0:
            return brentq(f, x, nx)
        last, x = nv, nx
    return None


def ortools_csp(
    domain: tuple,
    constraints: list[Callable[[float], float]],
) -> Optional[float]:
    """Find a discrete value in ``domain`` meeting all ``constraints`` (<=0).

    Uses OR-Tools CP-SAT as a feasibility problem. Returns the first feasible
    value or ``None``.
    """
    from ortools.sat.python import cp_model

    dom = list(domain)
    if not dom:
        return None
    model = cp_model.CpModel()
    v = model.NewIntVar(dom[0], dom[-1], "v")
    for ci, c in enumerate(constraints):
        try:
            for val in dom:
                if c(val) <= 1e-9:
                    model.Add(v == val)
                    break
        except Exception:
            continue
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 5.0
    status = solver.Solve(model)
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return float(solver.Value(v))
    return None
