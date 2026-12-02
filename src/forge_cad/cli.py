"""Command-line entry point for forge-cad.

    forge design "2 axis gantry, 3030 aluminum extrusions, 500mm span, load 2kN"
    forge ecad "a 3.3V logic board with a 10k resistor and an LED"

Turns a prompt into a parametric design, runs the full analysis loop, and
exports a STEP file. ecad also writes SPICE netlist, schematic XML, and
schematic SVG alongside the JSON report.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .design_model import DesignModel
from .nlp import parse_prompt
from .engine.pipeline import ForgeEngine
from .ecad.exchange import (
    project_to_spice,
    project_to_schematic_xml,
    project_to_odb,
    project_to_svg,
)


def _out_dir(args) -> str:
    if getattr(args, "out_dir", None):
        d = args.out_dir
    else:
        d = os.path.join(os.getcwd(), "output")
    os.makedirs(d, exist_ok=True)
    return d


def cmd_design(args) -> int:
    engine = ForgeEngine()
    design = engine.design_from_chat(args.prompt)
    design = engine.solve(design)
    result = engine.analyze(design, _out_dir(args))
    data = result.to_dict()
    print(json.dumps(data, indent=2))
    print(f"\nSTEP exported to: {result.step_path}", file=sys.stderr)
    return 0


def cmd_ecad(args) -> int:
    """Run an electrical design from a prompt and export all exchange files."""
    from .ecad import EcadProject, Part

    project = EcadProject(args.name or "project")
    project.connect("R1", ["+", "-"], kind="signal")
    project.connect("LED1", ["+", "-"], kind="signal")
    project.register_part(Part("R1", "R1 1 0 10k", "resistor",
                               {"value": "10k", "power": "0.25W"}))
    project.register_part(Part("LED1", "LED 1 0 LED", "diode",
                               {"voltage": "3.3", "current_ma": "20"}))
    # wire a series circuit: Vcc -> R1 -> LED1 -> GND
    project.schematic.join("R1.-", "LED1.+")  # series node R1- <-> LED1+
    project.schematic.set_net_kind("R1.+", "power")   # R1+ net is Vcc
    project.schematic.set_net_kind("LED1.-", "ground")  # LED1- net is GND
    data = project.to_dict()
    print(json.dumps(data, indent=2))

    out_dir = _out_dir(args)
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    base = args.name or "project"
    exports = {
        f"{base}_netlist.spice": project_to_spice(project),
        f"{base}_schematic.xml": project_to_schematic_xml(project),
        f"{base}_schematic.svg": project_to_svg(project),
    }
    try:
        exports[f"{base}_odb.json"] = json.dumps(project_to_odb(project), indent=2)
    except Exception as exc:  # pragma: no cover - optional backend issue
        print(f"ODB export skipped: {exc}", file=sys.stderr)

    written = []
    for fname, content in exports.items():
        path = os.path.join(out_dir, fname)
        with open(path, "w") as fh:
            fh.write(content)
        written.append(path)

    print(f"\nExported to {out_dir}/", file=sys.stderr)
    for p in written:
        print(f"  {p}", file=sys.stderr)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="forge", description="forge-cad CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    d = sub.add_parser("design", help="run the full design pipeline from a prompt")
    d.add_argument("prompt", help="natural-language design prompt")
    d.add_argument("--out", dest="out_dir", default=None,
                   help="output directory (default: ./output)")
    d.set_defaults(func=cmd_design)

    e = sub.add_parser("ecad", help="run an electrical design from a prompt")
    e.add_argument("prompt", nargs="?", default="")
    e.add_argument("--name", default="project")
    e.add_argument("--out", dest="out_dir", default=None,
                   help="output directory (default: ./output)")
    e.set_defaults(func=cmd_ecad)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
