# cad-suite-blueprint — forge-cad Roadmap

Live project notes for forge-cad (CAD + FEA + EDA, AI-driven). Keep updated
as work progresses so a future session can pick up without re-discovering state.

## Current status (v0.1.0)

- CLI works: `forge design "<prompt>"` (full pipeline -> STEP) and
  `forge ecad "[prompt]"` (schematic JSON).
- 25 unit tests pass.
- All heavy backends optional; pipeline falls back to native implementations
  when absent.
- CAD kernel: `kernels.py` actively selects **build123d** (OCC) when installed.
  CadQuery is a documented alternative but not yet wired as the active kernel.
- FEM: `dolfinx` (FEniCS-X) when installed, else beam-fallback.
- Schematic SVG renders via `cairosvg` (pure-Python, headless-friendly).

## Open issues / next work

1. **Wire CadQuery as an active CAD kernel** — currently only build123d is
   selected in `kernels.py::build_parametric_model`. Swap/extend the
   `_have(...)` check to include CadQuery, and add a `CAD_KERNEL` selector in
   the engine config.
2. **Real meshing + FEM** — connect `gmsh` meshing + `dolfinx` FEM so FEA
   stops using beam-fallback. `meshing.py` and `fea.py` have backend hooks.
   NOTE: the meshing native-fallback test needs `libGLU.so.1` (apt
   `libglu1-mesa`) which requires interactive sudo; environmental, not a code
   issue.
3. **Topology optimization backend** — `TopologyOptimizer` uses a heuristic
   until `optunatopt`/`topopt` is installed; wire a real optimizer.
4. **Vision-QA automation** — the `forge-cad-vision-qa` skill already renders
   artifacts to PNGs and inspects with vision. Extend it to auto-run on the
   design pipeline and diff before/after on every fix.
5. **✅ DONE (session 2026-12-02):** EDA now exports files to `--out`/`./output`:
   `<name>_netlist.spice`, `<name>_schematic.xml`, `<name>_schematic.svg`,
   `<name>_odb.json`. The EDA net model was fixed: `ecad/graph.py` gained
   `Schematic.join(a, b)` (union of two pins' nets), `join_net()`, and
   `set_net_kind()`; `Pin.net_kind` tracks each net's electrical kind
   (signal/power/ground). The old `add_component` gave every pin a unique net
   so nothing shared a net — the CLI now wires a real series circuit
   (Vcc -> R1 -> LED1 -> GND). The vision-QA helper (cairosvg) confirms wires
   render. Tests: 25 pass (1 skip is the libGLU env issue).
6. **Material DB expansion** — only 6061/6063/7075 shipped in
   `engine/pipeline.py`; expand `analysis/` materials and allow CSV import.
7. **CLI output** — JSON-only; add `--format` (yaml/json) and a `--view`
   helper that runs the vision-QA helper on the produced artifacts.

## Install recipe (headless, reproducible)

```bash
pip install build123d gmsh cairosvg matplotlib      # CAD, mesh, schematic, plots
# heavy (optional, long install):
pip install FEniCS-X optunatopt                       # FEM, topology
```

## Testing

```bash
python -m pytest tests/ -q          # 25 tests
```

## Session handoff

- Repo: /home/user/forge-cad (git: e095244)
- Python: /home/user/.hermes/installs/66e2f34277b9c296/environments/7b498df3f829499fba16a2dda506e734/venv
  (use `venv/bin/pip` — system pip is PEP 668 locked)
- Vision QA skill: `forge-cad-vision-qa`
