# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""The ported engine (core.engine) re-runs the same 946 baseline checks, plus schema v0.3 behaviour."""
import collections
import copy
import json

import pytest
from jsonschema.exceptions import ValidationError

from conftest import REF, RES
from core.engine import Engine, RuleError, load_engine


def _load(p):
    return json.loads(p.read_text("utf-8"))


@pytest.fixture(scope="module")
def eng():
    return load_engine(RES / "rules/vedic_rao_2000_v0.2.draft.json", RES / "schemas", RES / "sources/resources.json")


def _engine(pack, schema="rule_pack_v0.2.schema.json"):
    return Engine(pack, _load(RES / "schemas" / schema), _load(RES / "sources/resources.json"), _load(RES / "schemas/resource.schema.json"))


def test_port_reproduces_946_baseline_checks(eng):
    cases = _load(REF / "07_Test_Cases/chapter1_test_cases_v0.2.json")
    counts = collections.Counter()
    for c in cases:
        assert eng.run(c["rule_id"], c["inputs"]) == c["expected"], c
        counts[c["rule_id"]] += 1
    invalid = [("RASI-001", {"longitude": x}) for x in [-1, 1296000, 1.5, True]] + [
        ("HORA-001", {"elapsed": 86400, "day_duration": 86400}), ("HORA-001", {"elapsed": 1, "day_duration": 0}),
        ("KARANA-002", {"slot": 61}), ("HORA-002", {"weekday": 0, "hora": 1}), ("BHAVA-001", {"planet_rasi": 1, "reference_rasi": 13}),
        ("RASI-001", {}), ("RASI-001", {"longitude": 0, "extra": 1})]
    for rid, inputs in invalid:
        with pytest.raises(ValueError):
            eng.run(rid, inputs)
    mutations = 0
    for field in ["expression", "table"]:
        p = copy.deepcopy(eng.pack); p["version"] = "0.2.1"
        if field == "expression":
            rule = next(r for r in p["rules"] if r["rule_id"] == "NAKHAT-001"); rule["expression"] = {"const": 2}; rule["version"] = "0.2.1"
            rid, inputs, expected = "NAKHAT-001", {"longitude": 0}, 2
        else:
            p["tables"]["karana_cycle"][0] = 1; rid, inputs, expected = "KARANA-002", {"slot": 1}, 1
        changed = _engine(p)
        assert changed.run(rid, inputs) == expected and eng.run(rid, inputs) != expected and changed.digest != eng.digest
        mutations += 1
    reject = 0
    for mode in ["duplicate", "source", "ref", "table", "operator"]:
        p = copy.deepcopy(eng.pack)
        if mode == "duplicate": p["rules"].append(p["rules"][0])
        elif mode == "source": p["rules"][0]["source"]["sha256"] = "0" * 64
        elif mode == "ref": p["rules"][0]["expression"] = {"ref": "missing"}
        elif mode == "table": p["rules"][0]["expression"] = {"lookup": "missing", "index": {"const": 0}}
        else: p["rules"][0]["expression"] = {"op": "eval", "args": [{"const": 1}, {"const": 2}]}
        with pytest.raises((ValueError, ValidationError)):
            _engine(p)
        reject += 1
    labels = _load(RES / "terminology/terminology_v0.2.json")["groups"]; label_checks = 0
    for group, n in [("graha", 9), ("rasi", 12), ("nakshatra", 27), ("karana", 11), ("yoga", 27), ("tithi", 30), ("paksha", 2), ("weekday", 7), ("terms", 22)]:
        assert [x["id"] for x in labels[group]["entries"]] == list(range(1, n + 1)); label_checks += 1
    total = len(cases) + len(invalid) + mutations + reject + label_checks
    assert (len(cases), len(invalid), mutations, reject, label_checks, total) == (919, 11, 2, 5, 9, 946)
    assert len(eng.rules) == 16 and sum(counts.values()) == 919
    assert eng.digest == "6dff0a1fce54d126410b2ffbf5620594875f698cfe671719ca99412f79c8fde5"


def test_seven_duplicate_baseline_fixtures_are_kept():
    cases = _load(REF / "07_Test_Cases/chapter1_test_cases_v0.2.json")
    keys = collections.Counter((c["rule_id"], json.dumps(c["inputs"], sort_keys=True)) for c in cases)
    assert sum(1 for v in keys.values() if v > 1) == 7 and len(cases) == 919


def test_v03_schema_allows_pack_without_tables(eng):
    p = copy.deepcopy(eng.pack)
    p["schema_version"] = "0.3.0"
    p["rules"] = [r for r in p["rules"] if "lookup" not in json.dumps(r["expression"])]
    del p["tables"]
    e = _engine(p, "rule_pack_v0.3.schema.json")
    assert e.run("RASI-001", {"longitude": 108000}) == 2 and e.tables == {}
    with pytest.raises(ValidationError):  # baseline v0.2 schema still requires tables
        _engine({**p, "schema_version": "0.2.0"})


def test_v03_pack_with_lookup_but_no_tables_rejected(eng):
    p = copy.deepcopy(eng.pack); p["schema_version"] = "0.3.0"; del p["tables"]
    with pytest.raises(RuleError):
        _engine(p, "rule_pack_v0.3.schema.json")


def test_unknown_schema_version_rejected(tmp_path, eng):
    p = copy.deepcopy(eng.pack); p["schema_version"] = "9.9.9"
    f = tmp_path / "pack.json"; f.write_text(json.dumps(p))
    with pytest.raises(RuleError):
        load_engine(f, RES / "schemas", RES / "sources/resources.json")


def test_unknown_rule_rejected(eng):
    with pytest.raises(RuleError):
        eng.run("NOPE-001", {})
