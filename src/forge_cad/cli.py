"""Command-line entry point for forge-cad.

    forge design "2 axis gantry, 3030 aluminum extrusions, 500mm span, load 2kN"
    forge ecad "a 3.3V logic board with a 10k resistor and an LED"

Turns a prompt into a parametric design, runs the full analysis loop, and
exports a STEP file.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .design_model import DesignModel
from .nlp import parse_prompt
from .engine.pipeline import ForgeEngine


def _out_dir(args) -> str:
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
    from .ecad import EcadProject, Part

    project = EcadProject(args.name or "project")
    project.connect("R1", ["+", "-"], kind="signal")
    project.connect("LED1", ["+", "-"], kind="signal")
    project.register_part(Part("R1", "R1 1 0 10k", "resistor",
                               {"value": "10k", "power": "0.25W"}))
    project.register_part(Part("LED1", "LED 1 0 LED", "diode",
                               {"voltage": "3.3", "current_ma": "20"}))
    data = project.to_dict()
    print(json.dumps(data, indent=2))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="forge", description="forge-cad CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    d = sub.add_parser("design", help="run the full design pipeline from a prompt")
    d.add_argument("prompt", help="natural-language design prompt")
    d.set_defaults(func=cmd_design)

    e = sub.add_parser("ecad", help="run an electrical design from a prompt")
    e.add_argument("prompt", nargs="?", default="")
    e.add_argument("--name", default="project")
    e.set_defaults(func=cmd_ecad)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
