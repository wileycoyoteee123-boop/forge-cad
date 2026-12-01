"""DesignModel: the parametric heart of forge-cad.

It holds a parameter graph, a dependency DAG (networkx), a set of equations
and rules, and implements the two headline capabilities:

* **underspecification detection** -- topological analysis of the dependency
  DAG to find parameters with no value and no derivation (the things we must
  ask the user about);
* **resolution** -- run derivations, then sympy/scipy/ortools resolvers, then
  sensible defaults, then report anything still unresolved.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from collections import defaultdict, deque
from typing import Optional
import networkx as nx

from .params import Parameter, CONTINUOUS, CATEGORICAL
from .equations import Equation, Constraint
from .rules import Rule, Finding, evaluate_rules


@dataclass
class DesignModel:
    name: str
    parameters: dict[str, Parameter] = field(default_factory=dict)
    equations: dict[str, Equation] = field(default_factory=dict)
    constraints: dict[str, Constraint] = field(default_factory=dict)
    rules: list[Rule] = field(default_factory=list)
    dependencies: dict[str, tuple[str, ...]] = field(default_factory=dict)

    # ---- dependency graph ------------------------------------------------
    def _dependency_graph(self) -> nx.DiGraph:
        g = nx.DiGraph()
        for name in self.parameters:
            g.add_node(name)
        for name, deps in self.dependencies.items():
            if name not in self.parameters:
                continue
            for dep in deps:
                if dep in self.parameters:
                    g.add_edge(dep, name)
        return g

    # ---- underspecification detection -----------------------------------
    def required_inputs(self) -> tuple[str, ...]:
        """Names with a value but that are *consumed* (have a consumer)."""
        consumed: set[str] = set()
        for deps in self.dependencies.values():
            consumed.update(deps)
        for eq in self.equations.values():
            consumed.update(eq.variables)
        return tuple(sorted(consumed & set(self.parameters)))

    def underspecified_parameters(self) -> tuple[str, ...]:
        """The structural set of user inputs the model needs.

        A parameter is a required input if nothing else in the model produces
        it: it is neither the ``name`` of a ``dependencies`` entry (a dependent
        that is derived from its inputs) nor the ``name`` of an equation. This
        is a structural fact -- it does not change when a default happens to
        fill the value.
        """
        produced = set()
        for name in self.dependencies:
            if name in self.parameters:
                produced.add(name)
        for eq in self.equations.values():
            if eq.name in self.parameters:
                produced.add(eq.name)
        inputs = {n for n in self.parameters if n not in produced}
        return tuple(sorted(inputs))

    # ---- resolution ------------------------------------------------------
    def _resolve(self) -> None:
        """Run resolution in topological order of the dependency DAG."""
        graph = self._dependency_graph()
        try:
            order = list(nx.topological_sort(graph))
        except nx.NetworkXError:
            order = list(self.parameters.keys())

        for name in order:
            p = self.parameters[name]
            if p.is_resolved():
                continue
            val = self._derive_or_solve(name, p, graph)
            if val is not None:
                p.value = val
                p.source = "solver"
                p.derived_from = None

    def _derive_or_solve(self, name, p, graph):
        # 1) solve for `name` using any equation that references it
        for eq in self.equations.values():
            if eq.name == name and not eq.derivation:
                continue
            if name not in eq.variables:
                continue
            # only solve when all of the equation's other (input) vars are set
            input_subs = {v: self.parameters[v].value
                          for v in eq.variables if v != name
                          and self.parameters[v].is_resolved()}
            if len(input_subs) != len(eq.variables) - 1:
                continue

            def residual(values, eq=eq, name=name):
                vals = dict(input_subs)
                vals[name] = values[name]
                return eq.func(vals)

            try:
                if eq.derivation:
                    # the equation expresses `name` in terms of others;
                    # solve f=0 for `name`, ignoring its own bounds.
                    val = resolver_sympy_solve(
                        residual, name, p.default() or 1.0, None, None)
                elif p.domain in (CONTINUOUS, CATEGORICAL) and p.has_bounds():
                    val = resolver_sympy_solve(
                        residual, name, p.default() or 1.0, p.bounds.lb, p.bounds.ub)
                elif p.domain == CONTINUOUS:
                    val = resolver_sympy_solve(
                        residual, name, p.default() or 1.0, None, None)
                elif p.domain in (CATEGORICAL, DISCRETE):
                    val = resolver_ortools_csp(
                        tuple(p.options) if p.options else (int(p.bounds.lb or 0), int(p.bounds.ub or 1)),
                        [lambda x, eq=eq: residual({name: x})])
                else:
                    val = None
            except Exception:
                val = None
            if val is not None and (eq.derivation or p.satisfies_bounds(val)):
                p.derived_from = eq.name
                p.source = eq.source or "solver"
                return val
        # 2) nothing derives it -> default
        return p.default()

    # ---- full solve ------------------------------------------------------
    def solve(self) -> list[Finding]:
        """Run the whole resolution + rules pass. Returns rule findings."""
        self._resolve()
        values = {n: (p.value if p.is_resolved() else None)
                  for n, p in self.parameters.items()}
        return evaluate_rules(self.rules, values)

    def resolve(self, force: bool = True) -> dict[str, str]:
        """Resolve everything, returning a summary of how each param resolved."""
        self.solve()
        return {
            n: (p.source if p.is_resolved() else "missing")
            for n, p in self.parameters.items()
        }

    def summary(self) -> dict:
        self.solve()
        missing = {n for n, p in self.parameters.items() if p.is_missing}
        resolved = {n: p.to_dict() for n, p in self.parameters.items() if p.is_resolved()}
        return {
            "name": self.name,
            "total": len(self.parameters),
            "resolved": len(resolved),
            "missing": sorted(missing),
            "underspecified_inputs": self.underspecified_parameters(),
            "values": resolved,
        }

    def to_dict(self) -> dict:
        return self.summary()


def resolver_sympy_solve(func, target: str, guess: float = 1.0,
                         lb=None, ub=None):
    from .resolver import sympy_solve, scipy_solve
    if lb is not None or ub is not None:
        return sympy_solve(func, target, guess, (lb, ub))
    return sympy_solve(func, target, guess, (None, None))


def resolver_ortools_csp(domain, constraints):
    from .resolver import ortools_csp
    return ortools_csp(domain, constraints)
