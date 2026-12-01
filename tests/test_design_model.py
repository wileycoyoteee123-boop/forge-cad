"""Tests for the missing-parameter engine (the headline feature)."""
from forge_cad.design_model import DesignModel
from forge_cad.params import Parameter, Bounds, CATEGORICAL
from forge_cad.equations import Equation
from forge_cad.rules import Rule, evaluate_rules


def make_model():
    d = DesignModel(name="test")
    d.parameters["L"] = Parameter("L", unit="mm", bounds=Bounds(100, 500), source="nl_parse")
    d.parameters["material"] = Parameter("material", domain=CATEGORICAL,
                                         options=("6061", "7075"), source="nl_parse")
    d.parameters["w"] = Parameter("w", unit="mm", bounds=Bounds(10, 50), source="nl_parse")
    d.dependencies["w"] = ("L",)
    # w is derived from L
    d.equations["w_of_L"] = Equation(
        "w_of_L", func=lambda vals: vals["w"] - 2.0 * vals["L"], variables=("L", "w"),
        derivation=True, rhs=2.0)
    d.rules.append(Rule("min_span", predicate=lambda vals: vals["L"] >= 150,
                        severity="error", message="span too small",
                        suggested_action="increase span"))
    return d


def test_underspecified_detects_true_inputs():
    d = make_model()
    inputs = d.underspecified_parameters()
    # w is derivable from L, so only L and material are true inputs
    assert "L" in inputs
    assert "material" in inputs
    assert "w" not in inputs


def test_derivation_resolves_w():
    d = make_model()
    d.solve()
    # w derived from L via equation
    assert d.parameters["w"].is_resolved()
    assert d.parameters["w"].value == 2.0 * d.parameters["L"].value


def test_material_resolves_to_first_option():
    d = make_model()
    d.solve()
    assert d.parameters["material"].is_resolved()
    assert d.parameters["material"].value == "6061"


def test_rule_reports_span_too_small():
    d = make_model()
    d.parameters["L"].value = 100.0
    d.solve()
    findings = d.solve()
    assert any(f.rule == "min_span" for f in findings)


def test_summary_reports_missing():
    d = make_model()
    s = d.summary()
    assert s["total"] == 3
    assert s["missing"] == []  # all resolve
    assert d.underspecified_parameters() == ("L", "material")
