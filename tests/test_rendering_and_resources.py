# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""SVG chart placement, printable report, and resource-driven changes without Python edits."""
import copy
import hashlib
import json
import shutil
import xml.etree.ElementTree as ET
from datetime import date

import pytest

from conftest import RES, ROOT
from core import rendering as R
from core.calculator import BirthInput, calculate
from core.resources import ResourceSet, load_ui_text

UI = load_ui_text()
NS = "{http://www.w3.org/2000/svg}"


def run(rs, d=date(1990, 4, 15), t="09:30:00"):
    return calculate(BirthInput(d, t, 16.8409, 96.1735, "Asia/Yangon", "Yangon"), rs)


def svg_for(rs, res, layout=None):
    lay = layout or rs.layout.data
    return R.chart_svg(res, lay, UI, rs.label("terms", lay["ascendant_term_id"]))


def check_placement(svg, res, layout):
    root = ET.fromstring(svg)
    cs, pad = layout["cell_size"], layout["padding"]
    seen = {}
    for g in root.iter(f"{NS}g"):
        if "data-rasi" not in g.attrib:
            continue
        rasi = int(g.attrib["data-rasi"])
        assert [int(g.attrib["data-row"]), int(g.attrib["data-col"])] == layout["cells"][str(rasi)]
        x0, y0 = pad + int(g.attrib["data-col"]) * cs, pad + int(g.attrib["data-row"]) * cs
        for t in g.iter(f"{NS}text"):
            if "data-body" in t.attrib:
                assert int(t.attrib["data-rasi"]) == rasi
                assert x0 <= float(t.attrib["x"]) < x0 + cs and y0 <= float(t.attrib["y"]) <= y0 + cs
                seen[t.attrib["data-body"]] = rasi
    expected = {str(b["key"]): b["rasi"] for b in res["bodies"]}
    assert seen == expected  # every body (and Lagna) drawn exactly in its calculated rasi


def test_svg_placement_matches_calculated_rasi():
    rs = ResourceSet("vedic_rao_2000")
    for d, t in [(date(1990, 4, 15), "09:30:00"), (date(1975, 1, 1), "00:00"), (date(2030, 8, 8), "18:45")]:
        res = run(rs, d, t)
        check_placement(svg_for(rs, res), res, rs.layout.data)


def test_layout_resource_controls_positions():
    rs = ResourceSet("vedic_rao_2000")
    res = run(rs)
    lay = copy.deepcopy(rs.layout.data)
    lay["cells"]["1"], lay["cells"]["7"] = lay["cells"]["7"], lay["cells"]["1"]  # hypothetical swap
    check_placement(svg_for(rs, res, lay), res, lay)


def test_report_html_contains_all_sections():
    rs = ResourceSet("vedic_rao_2000")
    res = run(rs)
    html = R.report_html(res, svg_for(rs, res), UI)
    assert html.startswith("<!doctype html>") and "<svg" in html and "@media print" in html
    for tab in UI["tabs"][:5]:
        assert tab in html
    assert "Aswini" in html or "Bharani" in html  # untranslated nakshatra shown with original term


def test_label_fallback_to_original_term():
    assert R.fmt({"my": None, "src": "Revati"}) == "Revati"
    assert R.fmt({"my": "မိဿ", "src": "Aries"}) == "မိဿ (Aries)"


def _src_hashes():
    return {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT / "app.py", *sorted((ROOT / "core").glob("*.py"))]}


@pytest.fixture
def res_copy(tmp_path):
    dst = tmp_path / "resources"
    shutil.copytree(RES, dst)
    return dst


def test_resource_change_changes_results_without_python_changes(res_copy):
    """Hypothetical edits to prove configurability — NOT valid astrological doctrine."""
    before_src = _src_hashes()
    base = run(ResourceSet("vedic_rao_2000", root=res_copy))

    pack_path = res_copy / "rules" / "vedic_rao_2000_v0.2.draft.json"
    pack = json.loads(pack_path.read_text("utf-8"))
    pack["version"] = "0.2.99"
    pack["tables"]["nakshatra_lords"] = [1] * 27  # table edit
    rule = next(r for r in pack["rules"] if r["rule_id"] == "TITHI-001")
    sub = rule["expression"]["args"][0]["args"][0]["args"][0]
    sub["args"] = list(reversed(sub["args"]))  # expression edit: (sun - moon) instead of (moon - sun)
    new_path = res_copy / "rules" / "vedic_hypothetical.json"
    new_path.write_text(json.dumps(pack, ensure_ascii=False, indent=1), "utf-8")
    prof_path = res_copy / "profiles" / "vedic_rao_2000.json"
    prof = json.loads(prof_path.read_text("utf-8")); prof["rule_pack"] = "rules/vedic_hypothetical.json"
    prof_path.write_text(json.dumps(prof, ensure_ascii=False), "utf-8")

    changed = run(ResourceSet("vedic_rao_2000", root=res_copy))
    assert all(b["nakshatra_lord"] == 1 for b in changed["bodies"])
    assert any(b["nakshatra_lord"] != 1 for b in base["bodies"])
    assert changed["panchanga"]["tithi"] != base["panchanga"]["tithi"]
    # unaffected outputs stay identical
    assert [b["rasi"] for b in changed["bodies"]] == [b["rasi"] for b in base["bodies"]]
    assert changed["resources"]["rule_pack"]["version"] == "0.2.99"
    assert changed["resources"]["rule_pack"]["sha256_raw"] != base["resources"]["rule_pack"]["sha256_raw"]
    assert _src_hashes() == before_src


def test_v03_pack_loads_via_profile_without_python_changes(res_copy):
    pack_path = res_copy / "rules" / "vedic_rao_2000_v0.2.draft.json"
    pack = json.loads(pack_path.read_text("utf-8")); pack["schema_version"] = "0.3.0"; pack["version"] = "0.3.0"
    (res_copy / "rules" / "v03.json").write_text(json.dumps(pack), "utf-8")
    prof_path = res_copy / "profiles" / "vedic_rao_2000.json"
    prof = json.loads(prof_path.read_text("utf-8")); prof["rule_pack"] = "rules/v03.json"
    prof_path.write_text(json.dumps(prof), "utf-8")
    base = run(ResourceSet("vedic_rao_2000"))
    r = run(ResourceSet("vedic_rao_2000", root=res_copy))
    assert r["resources"]["rule_pack"]["schema_version"] == "0.3.0"
    assert [b["sidereal_arcsec"] for b in r["bodies"]] == [b["sidereal_arcsec"] for b in base["bodies"]]


def test_incompatible_pack_fails_closed(res_copy):
    pack_path = res_copy / "rules" / "vedic_rao_2000_v0.2.draft.json"
    pack = json.loads(pack_path.read_text("utf-8")); pack["engine_compatibility"] = "prototype-int-v9"
    pack_path.write_text(json.dumps(pack), "utf-8")
    with pytest.raises(Exception):
        ResourceSet("vedic_rao_2000", root=res_copy)


def test_cwd_independence(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert ResourceSet("vedic_rao_2000").engine is not None


def test_out_of_range_rule_change_fails_closed(res_copy):
    """A hypothetical 60-slot TITHI-001 yields values the dependent TITHI-002 rejects: no guessed output."""
    from core.engine import RuleError
    pack_path = res_copy / "rules" / "vedic_rao_2000_v0.2.draft.json"
    pack = json.loads(pack_path.read_text("utf-8"))
    rule = next(r for r in pack["rules"] if r["rule_id"] == "TITHI-001")
    rule["expression"]["args"][0]["args"][1]["const"] = 21600
    pack_path.write_text(json.dumps(pack), "utf-8")
    with pytest.raises(RuleError):
        run(ResourceSet("vedic_rao_2000", root=res_copy))
