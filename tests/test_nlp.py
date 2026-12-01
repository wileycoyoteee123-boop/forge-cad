"""Tests for natural-language prompt parsing."""
from forge_cad.nlp import parse_prompt


def test_material_parsed():
    d = parse_prompt("3030 aluminum extrusion, 500mm span")
    assert d.parameters["material"].value == "6061"
    assert d.parameters["length"].value == 500.0


def test_load_parsed():
    d = parse_prompt("load 2kN, steel, 200mm")
    assert d.parameters["load_force"].value == 2.0


def test_cycles_parsed():
    d = parse_prompt("200mm, 5000 cycles")
    assert d.parameters["cycles"].value == 5000


def test_unknown_material_is_choice():
    d = parse_prompt("some exotic material, 300mm")
    assert "material" in d.parameters
    # unknown -> not resolved by default, remains a choice
    assert d.parameters["material"].is_missing


def test_extrusion_parsed():
    d = parse_prompt("4040 aluminum extrusion, 300mm span")
    assert d.parameters["extrusion_profile"].value == "4040"
