"""forge-cad: open-source, AI-first CAD suite.

Parametric CAD + electrical (EDA) + FEA, driven by a chat-driven CLI/pipeline
that algorithmically identifies missing parameters, resolves them, builds a
parametric solid, runs structural + fatigue + topology analysis, and exports STEP.

Public API:
    from forge_cad import ForgeEngine
    from forge_cad import design_model, params, rules, nlp, kernels
    from forge_cad.ecad import EcadProject, Part, Schematic
    from forge_cad.analysis import FiniteElementAnalysis, FatigueAnalysis, TopologyOptimizer
    from forge_cad.engine import LLMClient, ProviderRouter
"""
from __future__ import annotations

from .params import Parameter, Bounds, CONTINUOUS, DISCRETE, CATEGORICAL
from .equations import Equation, Constraint
from .rules import Rule, Finding, evaluate_rules
from .design_model import DesignModel
from .nlp import parse_prompt
from .kernels import build_parametric_model
from . import analysis
from . import ecad
from .engine import ForgeEngine, PipelineResult
from .engine import LLMClient, ProviderRouter

__version__ = "0.1.0"
__all__ = [
    "Parameter", "Bounds", "CONTINUOUS", "DISCRETE", "CATEGORICAL",
    "Equation", "Constraint", "Rule", "Finding", "evaluate_rules",
    "DesignModel", "parse_prompt", "build_parametric_model",
    "analysis", "ecad", "ForgeEngine", "PipelineResult",
    "LLMClient", "ProviderRouter",
]
