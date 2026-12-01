"""End-to-end pipeline: chat -> missing-parameter prompt -> resolve -> model
-> analyze (FEA + fatigue + topology) -> STEP export.

This is the product loop made runnable. A chat message is parsed into a
parameterized design, underspecified parameters are reported and resolved, a
parametric solid is built, structural + fatigue + topology analysis runs, and a
STEP file is exported.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional

from ..design_model import DesignModel
from ..params import Parameter, Bounds
from ..nlp import parse_prompt
from ..kernels import build_parametric_model
from ..analysis import FiniteElementAnalysis, FatigueAnalysis, TopologyOptimizer
from ..rules import Finding


@dataclass
class PipelineResult:
    name: str
    design: DesignModel
    model: object
    step_path: str
    fea: object
    fatigue: object
    topology: object
    findings: list[Finding] = field(default_factory=list)
    underspecified: tuple = ()

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "model": self.model.to_dict(),
            "step_path": self.step_path,
            "underspecified": list(self.underspecified),
            "fea": {k: v for k, v in self.fea.__dict__.items() if not k.startswith("_")},
            "fatigue": {k: v for k, v in self.fatigue.__dict__.items() if not k.startswith("_")},
            "topology": {k: v for k, v in self.topology.__dict__.items() if not k.startswith("_")},
            "findings": [{"rule": f.rule, "severity": f.severity,
                          "message": f.message} for f in self.findings],
        }


class ForgeEngine:
    """Drives a design from a chat prompt through to STEP."""

    def __init__(self, analysis_material: dict = None):
        self.material_db = analysis_material or {
            "6061": {"e_gpa": 69.0, "sigma_y_mpa": 276.0, "density_kgm3": 2700},
            "6063": {"e_gpa": 69.0, "sigma_y_mpa": 186.0, "density_kgm3": 2700},
            "7075": {"e_gpa": 71.0, "sigma_y_mpa": 503.0, "density_kgm3": 2810},
        }

    def design_from_chat(self, prompt: str) -> DesignModel:
        """Parse a natural-language prompt into a parameterized design."""
        return parse_prompt(prompt, name="design")

    def solve(self, design: DesignModel) -> DesignModel:
        """Resolve all parameters (derivations, then solvers, then defaults)."""
        design.solve()
        return design

    def analyze(self, design: DesignModel, output_dir: str,
                load_n: float = 1000.0) -> PipelineResult:
        """Full loop: model + FEA + fatigue + topology + STEP export."""
        vals = {n: p.value for n, p in design.parameters.items() if p.is_resolved()}
        material_name = vals.get("material", "6061")
        mat = self.material_db.get(material_name, self.material_db["6061"])

        design.findings = design.rules and list(design.solve())

        result_model = build_parametric_model(vals)
        step_path = os.path.join(output_dir, f"{design.name}_parametric.stp")
        result_model.export_step(step_path)

        # FEA
        mesh_obj = None  # real meshing needs a mesh backend
        fea = FiniteElementAnalysis(mat, mesh_obj, load_n=load_n)
        fea_result = fea.analyze()

        # Fatigue
        fatigue = FatigueAnalysis(mat, fea_result.sigma_max_mpa, 0.0)
        fatigue_result = fatigue.analyze()

        # Topology optimization (less material for fatigue life)
        topo = TopologyOptimizer(load_n=load_n, fatigue=True,
                                 target_cycles=fatigue_result.life_cycles
                                 if hasattr(fatigue_result, "life_cycles") else None)
        topo_result = topo.optimize(result_model.mass_kg)

        findings = design.solve() if not hasattr(design, "findings") else design.findings

        return PipelineResult(
            name=design.name,
            design=design,
            model=result_model,
            step_path=step_path,
            fea=fea_result,
            fatigue=fatigue_result,
            topology=topo_result,
            findings=findings,
            underspecified=design.underspecified_parameters(),
        )
