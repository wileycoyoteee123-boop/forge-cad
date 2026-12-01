"""Natural-language prompt -> candidate parameters with bounds.

This is the LLM-adjacent edge of the missing-parameter pipeline. It is a
deterministic, dependency-free parser (no LLM required) that turns free text
into a *candidate parameter set with sensible bounds*. The LLM sits on the
outside doing entity/number extraction and can override defaults; this module
guarantees the result is always a valid parameter graph.
"""
from __future__ import annotations

import re
from .params import Bounds, Parameter, CONTINUOUS, CATEGORICAL

# Standard aluminum extrusion profiles (mm).
EXTRUSIONS = {
    "2020": {"v": 20, "slot": 4, "max_load_kn": 2.0, "weight_kg_m": 0.41},
    "2040": {"v": 20, "slot": 6, "max_load_kn": 6.0, "weight_kg_m": 0.71},
    "3030": {"v": 30, "slot": 8, "max_load_kn": 8.0, "weight_kg_m": 0.88},
    "3060": {"v": 30, "slot": 10, "max_load_kn": 15.0, "weight_kg_m": 2.0},
    "4040": {"v": 40, "slot": 10, "max_load_kn": 17.0, "weight_kg_m": 2.8},
    "4080": {"v": 40, "slot": 12, "max_load_kn": 30.0, "weight_kg_m": 4.8},
    "40120": {"v": 40, "slot": 12, "max_load_kn": 45.0, "weight_kg_m": 7.2},
}

# Materials: E (GPa), yield (MPa), density (kg/m3).
MATERIALS = {
    "6063": {"e_gpa": 69.0, "sigma_y_mpa": 186.0, "density_kgm3": 2700},
    "6061": {"e_gpa": 69.0, "sigma_y_mpa": 276.0, "density_kgm3": 2700},
    "7075": {"e_gpa": 71.0, "sigma_y_mpa": 503.0, "density_kgm3": 2810},
    "stainless": {"e_gpa": 200.0, "sigma_y_mpa": 290.0, "density_kgm3": 7900},
    "mild": {"e_gpa": 205.0, "sigma_y_mpa": 250.0, "density_kgm3": 7850},
}

_ALIASES = {
    "aluminum": "6061", "aluminium": "6061", "al": "6061",
    "steel": "mild", "mild steel": "mild", "ss": "stainless",
}


def _extract_numbers(text: str) -> list[float]:
    return [float(t) for t in re.findall(r"\d+(?:\.\d+)?", text)
            if _try_float(t) is not None]


def _try_float(tok: str):
    try:
        return float(tok)
    except ValueError:
        return None


def parse_prompt(text: str, name: str = "design") -> "DesignModel":
    """Parse a design prompt into a parameterized :class:`DesignModel`.

    Parameters are populated with *derived bounds* from the text (units,
    material, dimensions, loads, cycles). Exactly what gets handed to the
    underspecification engine.
    """
    from .design_model import DesignModel

    d = DesignModel(name=name)
    lower = text.lower()
    numbers = _extract_numbers(text)

    # --- material ---
    material = None
    for key in MATERIALS:
        alias = _ALIASES.get(key)
        if re.search(rf"\b{re.escape(key)}\b", lower):
            material = key
        elif alias is not None and re.search(rf"\b{re.escape(alias)}\b", lower):
            material = key
    for alias, real in _ALIASES.items():
        if material is None and re.search(rf"\b{re.escape(alias)}\b", lower):
            material = real
    if material and material in MATERIALS:
        # Detected material: resolve it directly.
        p = Parameter("material", unit=None, bounds=Bounds(None, None),
                      domain=CATEGORICAL, options=("6061", "6063", "7075"),
                      source="nl_parse")
        p.value = material
        d.parameters["material"] = p
    else:
        # Unknown material: offer a sensible choice set.
        d.parameters["material"] = Parameter(
            "material", unit=None, bounds=Bounds(None, None),
            domain=CATEGORICAL, options=("6061", "6063", "7075"), source="nl_parse")

    # --- extrusion ---
    extrusion = None
    for key in EXTRUSIONS:
        if (f"{key}mm" in text or f" {key} " in f" {text} "
                or f",{key}" in text or f" {key}," in text):
            extrusion = key
            break
    if extrusion:
        p = Parameter("extrusion_profile", unit=None, bounds=Bounds(None, None),
                      domain=CATEGORICAL, options=tuple(EXTRUSIONS.keys()),
                      source="nl_parse")
        p.value = extrusion
        d.parameters["extrusion_profile"] = p
    else:
        d.parameters["extrusion_profile"] = Parameter(
            "extrusion_profile", unit=None, bounds=Bounds(None, None),
            domain=CATEGORICAL, options=tuple(EXTRUSIONS.keys()), source="nl_parse")

    def add_param(param_name: str, unit: str, lb: float, ub: float,
                  domain: str = CONTINUOUS, options=None):
        d.parameters[param_name] = Parameter(
            param_name, unit=unit, bounds=Bounds(lb, ub),
            domain=domain, options=tuple(options) if options else (),
            source="nl_parse")

    # --- length / span / travel (mm) ---
    len_mm = None
    patterns = [
        rf"\d+(?:\.\d+)?\s*mm",
        rf"(?:span|length|travel)\b[^0-9]*?\d+(?:\.\d+)?\s*mm",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            num = re.search(r"\d+(?:\.\d+)?", m.group(0))
            if num:
                len_mm = float(num.group())
                break
    if len_mm is None:
        for tok in numbers:
            if 5 <= tok <= 20000 and any(
                    w in lower for w in ("length", "span", "travel")):
                len_mm = tok
                break
    if len_mm is not None:
        d.parameters["length"] = Parameter(
            "length", unit="mm", value=len_mm,
            bounds=Bounds(len_mm * 0.5, len_mm * 1.5), source="nl_parse")

    if "width" in lower or re.search(r"\bw\b", text):
        add_param("width", "mm", 5, 1000, CATEGORICAL)
    if "height" in lower or re.search(r"\bh\b", text):
        add_param("height", "mm", 1, 500)

    # --- loads (kN) ---
    m = re.search(r"(?:load|force|weight)\b[^\d]*(\d+(?:\.\d+)?)\s*kN", text, re.I)
    if m:
        val = float(m.group(1))
        d.parameters["load_force"] = Parameter(
            "load_force", unit="kN", value=val,
            bounds=Bounds(val * 0.5, val * 1.5), source="nl_parse")

    # --- cycles ---
    m = re.search(r"(\d+(?:,\d+)*)(?:\s*,)?\s*(?:cycles|times)", text, re.I)
    if m:
        cycles = int(m.group(1).replace(",", ""))
        d.parameters["cycles"] = Parameter(
            "cycles", unit="cycles", value=float(cycles),
            bounds=Bounds(cycles * 0.8, cycles * 1.2), source="nl_parse")

    return d
