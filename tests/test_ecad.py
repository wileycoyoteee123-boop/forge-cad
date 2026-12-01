"""Tests for the ECAD (electrical) graph + exchange."""
from forge_cad.ecad import EcadProject, Part, Schematic
from forge_cad.ecad.exchange import (
    project_to_spice, project_to_schematic_xml, project_to_odb)


def test_schematic_net_connection():
    s = Schematic()
    s.connect("R1", ["+", "-"], kind="signal")
    s.connect("R2", ["+", "-"], kind="signal")
    # R1+ and R2+ are on different nets unless wired; check net_of
    assert s.net_of("R1", "+") is not None


def test_part_registry():
    p = EcadProject("p1")
    p.register_part(Part("R1", "R1 1 0 10k", "resistor", {"value": "10k"}))
    assert "R1" in p.parts
    d = p.to_dict()
    assert d["parts"]["R1"]["specs"]["value"] == "10k"


def test_spice_serialization():
    p = EcadProject("p1")
    p.register_part(Part("R1", "R1 net1 net2 10000", "resistor", {}))
    out = project_to_spice(p)
    assert "R1" in out


def test_odb_export():
    p = EcadProject("p1")
    p.register_part(Part("R1", "R1 1 0 10k", "resistor", {}))
    odb = project_to_odb(p)
    assert odb["type"] == "PCB"
    assert odb["components"][0]["ref"] == "R1"


def test_schematic_xml():
    p = EcadProject("p1")
    p.connect("R1", ["+", "-"], kind="signal")
    out = project_to_schematic_xml(p)
    assert "schematic" in out
