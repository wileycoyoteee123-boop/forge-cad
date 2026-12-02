# forge-cad

An AI-first, CLI-driven CAD + FEA + EDA suite. You describe a part in plain
language; forge-cad parses it into a parametric model, resolves any missing
parameters, runs structural / fatigue / topology optimization, and exports a
STEP file. It also turns a prompt into an electrical schematic.

Everything is dependency-tolerant: if a heavy backend (CAD kernel, FEM engine,
meshing, schematic renderer) is installed it is used, otherwise a native
fallback keeps the pipeline from hard-failing. Install the backends to unlock
real geometry and real FEM.

## Quick start

```bash
# 1) install dependencies (run from this repo)
pip install -e .

# 2) design a part from a prompt
python -m forge_cad.cli design "2 axis gantry, 3030 aluminum extrusions, 300mm span, load 500N"

# 3) design an electrical board
python -m forge_cad.cli ecad "3.3V logic board with a 10k resistor and an LED" --name my_board
```

Both commands print a JSON result. `design` also writes a STEP file to
`./output/`. `ecad` also writes `<name>_netlist.spice`, `<name>_schematic.xml`,
`<name>_schematic.svg`, and `<name>_odb.json` to the output dir (pass
`--out <dir>` to choose).

## The `design` pipeline

`forge_cad/engine/pipeline.py` drives the loop:

```
prompt
  -> parse_prompt()          parse natural language -> DesignModel (parameters, equations, rules)
  -> design.solve()          resolve every parameter: derivation, then solver, then default
  -> build_parametric_model() build a solid (build123d if installed, else native)
  -> export_step()           write STEP (ISO-10303-214) to ./output/<name>_parametric.stp
  -> FiniteElementAnalysis()  beam/FEA (dolfinx if installed, else beam-fallback)
  -> FatigueAnalysis()        basquin life estimate
  -> TopologyOptimizer()      reduce material for fatigue life (heuristic if no backend)
```

`underspecified` in the output lists parameters the chat could not infer.
`findings` lists rule violations (e.g. safety-factor, load, or cycle breaches).

### The `ecad` subcommand

Parses a prompt into an `EcadProject` of `Part` entries with SPICE models,
categories, and specs. `connect()` wires nets (signal / power). Output is a
JSON project description and a schematic SVG (rendered to PNG by the
vision-QA helper once `cairosvg` is installed).

## Backends (optional — install to unlock real analysis)

| Layer          | Backend              | Install command              | Activated when present |
|----------------|----------------------|------------------------------|------------------------|
| CAD kernel     | build123d            | `pip install build123d`      | yes (uses OCC)         |
| CAD kernel alt | CadQuery             | `pip install CadQuery`       | available (see note)   |
| Meshing        | gmsh                 | `pip install gmsh`           | yes                    |
| FEM            | dolfinx (FEniCS-X)   | `pip install FEniCS-X`       | yes                    |
| Schematic SVG  | cairosvg             | `pip install cairosvg`       | yes                    |
| Plots          | matplotlib           | `pip install matplotlib`     | yes                    |
| Topology       | optunatopt / topopt  | `pip install optunatopt`     | yes                    |

**Note on the CAD kernel:** `forge_cad/kernels.py` actively selects
`build123d` when available. CadQuery is a supported OCC alternative listed for
information; to make it the active kernel, swap the `_have("build123d")` check
in `kernels.py::build_parametric_model` to check CadQuery first.

If nothing is installed, every layer falls back to a native/lightweight
implementation (native beam geometry, beam-fallback FEA, heuristic topology)
so the CLI still produces a valid result.

## Material database

`forge_cad/engine/pipeline.py` ships a small material DB (override via
`ForgeEngine(analysis_material={...})`):

| Material | E (GPa) | Sigma_y (MPa) | Density (kg/m3) |
|----------|---------|---------------|-----------------|
| 6061     | 69      | 276           | 2700            |
| 6063     | 69      | 186           | 2700            |
| 7075     | 71      | 503           | 2810            |

## Source layout

```
src/forge_cad/
  cli.py                  argparse entry: design / ecad
  engine/
    pipeline.py           chat -> resolve -> model -> FEA/fatigue/topo -> STEP
    orchestration.py
  design_model.py         DesignModel: parameters, dependencies, equations, rules
  params.py               Parameter, Bounds, domains (CONTINUOUS/CRETE/CATEGORICAL)
  equations.py            Equation (implicit or explicit with rhs/derivation)
  nlp.py                  parse_prompt() + MATERIALS; natural language -> params
  resolver.py             sympy/ortools solvers
  kernels.py              CAD kernel selection + STEP writer
  ecad/
    model.py              EcadProject / Part
    graph.py              schematic graph + net connectivity
                          (Schematic.join, join_net, set_net_kind; Pin.net_kind)
    exchange.py           SPICE/XML/ODB schematic output + SVG writer
  analysis/
    fea.py                FiniteElementAnalysis (dolfinx or beam-fallback)
    meshing.py            meshing backend selection
    fatigue.py            fatigue life (basquin)
    topology.py           TopologyOptimizer
  rules.py                Finding + design rules (safety factor, load, cycle)
tests/
  25 unit tests: design_model, nlp, kernels, ecad, analysis
```

## Running tests

```bash
python -m pytest tests/ -q
```

## Vision QA (optional, autonomous)

`forge-cad` emits artifacts (STEP geometry, FEA contours, schematic SVG) that
unit tests can't eyeball. A Hermes skill renders those to PNGs and inspects
them with vision:

- Skill: `forge-cad-vision-qa`
- Helper: `~/.hermes/skills/software-development/forge-cad-vision-qa/scripts/artifacts_to_images.py`
- Run: `python <helper> output/ images/` then `vision_analyze images/<file>.png "<check>"`

See the skill's `references/checklist.md` for the defect taxonomy.

## Output

- `output/<name>_parametric.stp` — the STEP file
- JSON on stdout: `name`, `model` (kernel/material/mass/volume/dims),
  `underspecified`, `fea`, `fatigue`, `topology`, `findings`

## Notes / limitations

- The CAD/FEA backends are installed on demand, not required for the CLI to run.
- FEM analysis needs `dolfinx` (FEniCS-X); without it, a beam-fallback runs.
- `cad-suite-blueprint.md` (repo root) holds the project roadmap and open issues.
