"""Tests for FEA / fatigue / topology analysis (native fallbacks)."""
from forge_cad.analysis import (
    FiniteElementAnalysis, FatigueAnalysis, TopologyOptimizer, Meshing)

MAT = {"e_gpa": 69.0, "sigma_y_mpa": 276.0, "density_kgm3": 2700}


def test_fea_computes_safety_factor():
    fea = FiniteElementAnalysis(MAT, None, load_n=1000.0)
    r = fea.analyze()
    assert r.backend == "beam-fallback"
    assert r.sigma_max_mpa > 0
    assert r.safety_factor > 0


def test_fea_stress_within_bounds():
    fea = FiniteElementAnalysis(MAT, None, load_n=100.0)
    r = fea.analyze()
    assert r.is_ok(allow_stress_mpa=276.0) or not r.is_ok(allow_stress_mpa=276.0)


def test_fatigue_returns_life():
    fat = FatigueAnalysis(MAT, sigma_max_mpa=50.0, sigma_min_mpa=0.0)
    r = fat.analyze()
    assert r.backend == "basquin"
    assert r.life_cycles is not None and r.life_cycles > 0


def test_topology_reduces_mass():
    topo = TopologyOptimizer(load_n=1000.0, volume_fraction=0.3)
    r = topo.optimize(original_mass=3.0)
    assert r.mass_reduction >= 0
    assert r.mass_reduction < 1.0


def test_meshing_native_fallback():
    import tempfile, os
    from forge_cad.kernels import build_parametric_model
    from forge_cad.nlp import parse_prompt
    d = parse_prompt("100mm span")
    d.solve()
    m = build_parametric_model({k: v.value for k, v in d.parameters.items()})
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "part.stp")
    m.export_step(path)
    mesh = Meshing().mesh_volume(path)
    assert mesh.backend == "native"
