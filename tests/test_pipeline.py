"""End-to-end pipeline test."""
import tempfile, os
from forge_cad.engine import ForgeEngine


def test_full_pipeline():
    engine = ForgeEngine()
    prompt = "2 axis gantry, 3030 aluminum extrusions, 500mm span, load 2kN, 10000 cycles"
    design = engine.design_from_chat(prompt)
    assert "material" in design.parameters
    design = engine.solve(design)
    tmp = tempfile.mkdtemp()
    result = engine.analyze(design, tmp)
    assert result.model.mass_kg > 0
    assert result.fea.sigma_max_mpa > 0
    assert result.fatigue.life_cycles is not None
    assert result.topology.mass_reduction >= 0
    assert os.path.exists(result.step_path)
    data = result.to_dict()
    assert data["model"]["kernel"] in ("native", "build123d")


def test_pipeline_respects_target_cycles():
    engine = ForgeEngine()
    prompt = "200mm span, 6061, 1000000 cycles"
    design = engine.design_from_chat(prompt)
    design = engine.solve(design)
    tmp = tempfile.mkdtemp()
    result = engine.analyze(design, tmp)
    assert result.design.parameters["cycles"].value == 1000000.0
