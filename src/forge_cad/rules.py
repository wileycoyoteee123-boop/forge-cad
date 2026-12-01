"""Rule / DFM engine.

Rules are declarative predicates over the resolved parameter set, evaluated
after every resolution pass — exactly like a KLayout DRC deck. Each rule yields
a finding with a severity and a recommended corrective action.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

SEV_ERROR = "error"        # blocks the design
SEV_WARNING = "warning"
SEV_NOTE = "note"


@dataclass
class Rule:
    name: str
    predicate: Callable  # (params: dict) -> bool (True = passes)
    severity: str = SEV_WARNING
    message: str = ""
    suggested_action: str = ""
    depends_on: tuple[str, ...] = ()

    def check(self, values: dict) -> bool:
        return self.predicate(values)


@dataclass
class Finding:
    rule: str
    severity: str
    message: str
    action: str = ""
    variables: tuple[str, ...] = ()


def evaluate_rules(
    rules: list[Rule], values: dict
) -> list[Finding]:
    """Evaluate all rules in dependency order and return findings for violations."""
    findings: list[Finding] = []
    for rule in rules:
        try:
            if not rule.check(values):
                findings.append(
                    Finding(
                        rule=rule.name,
                        severity=rule.severity,
                        message=rule.message,
                        action=rule.suggested_action,
                        variables=rule.depends_on,
                    )
                )
        except Exception as exc:  # pragma: no cover - defensive
            findings.append(
                Finding(
                    rule=rule.name,
                    severity=SEV_ERROR,
                    message=f"rule error: {exc}",
                )
            )
    return findings
