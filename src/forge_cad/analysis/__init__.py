"""FEA / structural-analysis backends (optional, installed on demand).

Each backend exposes the same contract so the orchestration layer can pick the
best available solver:

* ``meshing``   -- mesh generation (gmsh / Netgen).
* ``fea``       -- linear static / modal solve (FEniCS-X).
* ``fatigue``   -- S-N / fatigue-life (py-fatigue).
* ``topology``  -- topology optimization (topopt, TU-Delft, fatigue-mode aware).
"""
from .meshing import Meshing, MeshingResult
from .fea import FiniteElementAnalysis, FEAResult
from .fatigue import FatigueAnalysis, FatigueResult
from .topology import TopologyOptimizer, TopoptResult

__all__ = [
    "Meshing", "MeshingResult", "FiniteElementAnalysis", "FEAResult",
    "FatigueAnalysis", "FatigueResult", "TopologyOptimizer", "TopoptResult",
]
