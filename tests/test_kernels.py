"""Tests for the CAD kernel wrapper (native fallback)."""
from forge_cad.nlp import parse_prompt
from forge_cad.kernels import build_parametric_model
import tempfile, os


def _resolved_params(prompt):
    d = parse_prompt(prompt)
    d.solve()
    return {k: v.value for k, v in d.parameters.items() if v.is_resolved()}


def test_build_native():
    params = _resolved_params("100mm span, aluminum")
    result = build_parametric_model(params)
    assert result.kernel in ("native", "build123d")
    assert result.mass_kg > 0
    assert result.dims_m


def test_step_export(tmp_path=None):
    params = _resolved_params("100mm span, aluminum")
    result = build_parametric_model(params)
    import tempfile
    tmp = tempfile.mkdtemp()
    path = result.export_step(os.path.join(tmp, "part.stp"))
    assert os.path.exists(path)
    with open(path) as fh:
        content = fh.read()
    assert "ISO-10303-21" in content


def test_result_to_dict():
    params = _resolved_params("100mm span, aluminum")
    result = build_parametric_model(params)
    d = result.to_dict()
    assert d["kernel"] in ("native", "build123d")
    assert "dims_m" in d
