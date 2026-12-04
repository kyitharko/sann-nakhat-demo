# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""Baseline: the ORIGINAL reference engine/prototype, byte-identical, run unchanged."""
import hashlib
import json
import shutil
import subprocess
import sys

from conftest import REF, RES, ROOT

V02_FILES = ["06_Algorithms/engine_v0.2.py", "05_Calculation_Rules/vedic_rao_2000_v0.2.draft.json",
             "05_Calculation_Rules/rule_pack_v0.2.schema.json", "01_Source_Books/resources.json",
             "01_Source_Books/resource.schema.json", "07_Test_Cases/chapter1_test_cases_v0.2.json",
             "04_Terminology/terminology_v0.2.json"]
V01_FILES = ["06_Algorithms/prototype.py", "05_Calculation_Rules/vedic_rao_2000.draft.json",
             "05_Calculation_Rules/rule_pack.schema.json", "01_Source_Books/resources.json",
             "01_Source_Books/resource.schema.json", "07_Test_Cases/test_cases.json"]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_reference_files_match_recorded_sha256():
    lines = (ROOT / "reference" / "SHA256SUMS").read_text().splitlines()
    assert len(lines) == 13
    for line in lines:
        digest, rel = line.split("  ", 1)
        assert sha(REF / rel) == digest, rel


def _flat_run(tmp_path, files, script):
    for rel in files:
        shutil.copyfile(REF / rel, tmp_path / rel.split("/")[-1])
    return subprocess.run([sys.executable, "-I", str(tmp_path / script)], capture_output=True, text=True, cwd=tmp_path, timeout=120)


def _norm(s):
    return [l.rstrip() for l in s.strip().splitlines()]


def test_original_v02_engine_946_checks(tmp_path):
    r = _flat_run(tmp_path, V02_FILES, "engine_v0.2.py")
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines()[0].startswith("946/946 PASS | 16 rules | 919 calculation fixtures")
    assert _norm(r.stdout) == _norm((REF / "07_Test_Cases/chapter1_test_report_v0.2.txt").read_text())


def test_original_v01_prototype_36_checks(tmp_path):
    r = _flat_run(tmp_path, V01_FILES, "prototype.py")
    assert r.returncode == 0, r.stderr
    assert _norm(r.stdout) == _norm((REF / "07_Test_Cases/test_report.txt").read_text())


def test_runtime_resources_are_unmodified_baseline_copies():
    pairs = {"rules/vedic_rao_2000_v0.2.draft.json": "05_Calculation_Rules/vedic_rao_2000_v0.2.draft.json",
             "schemas/rule_pack_v0.2.schema.json": "05_Calculation_Rules/rule_pack_v0.2.schema.json",
             "schemas/resource.schema.json": "01_Source_Books/resource.schema.json",
             "sources/resources.json": "01_Source_Books/resources.json",
             "terminology/terminology_v0.2.json": "04_Terminology/terminology_v0.2.json"}
    for runtime, ref in pairs.items():
        assert sha(RES / runtime) == sha(REF / ref), runtime


def test_legacy_fingerprint_conventions():
    from core.engine import legacy_canonical_sha256, raw_sha256
    v01 = REF / "05_Calculation_Rules/vedic_rao_2000.draft.json"
    v02 = REF / "05_Calculation_Rules/vedic_rao_2000_v0.2.draft.json"
    assert raw_sha256(v01.read_bytes()) == "53302105e8ae69024b67b0ecb9280a93ff1de94de311dcdc730409c122299771"  # v0.1: raw bytes
    assert legacy_canonical_sha256(json.loads(v02.read_text("utf-8"))) == "6dff0a1fce54d126410b2ffbf5620594875f698cfe671719ca99412f79c8fde5"  # v0.2: canonical
    assert raw_sha256(v02.read_bytes()) == "f8550405e03a89cd7d150f8c557270137d6505b11f2bc6d8d7845b0356d75cdf"  # new convention


def test_source_pdf_hashes_registered():
    reg = json.loads((RES / "sources/resources.json").read_text("utf-8"))
    assert {s["source_id"]: s["sha256"] for s in reg["sources"]} == {
        "SRC-001": "698b5134b1a26c8ad49570a0be5cbb96727b3ba23cd06a805c8f5547a515d983",
        "SRC-002": "1cafa828f34764ed5e85816882df2e8f0bc014c5c57ccdb27169416e117fd4db"}


def test_private_drive_ids_redacted_in_public_files():
    for p in (REF / "01_Source_Books/resources.json", RES / "sources/resources.json"):
        ids = {s["drive_file_id"] for s in json.loads(p.read_text("utf-8"))["sources"]}
        assert ids == {"REDACTED-PRIVATE-DRIVE-ID"}, p
    original = ROOT / "private" / "resources.original.json"  # present only on the owner's machine (git-ignored)
    if original.exists():
        assert hashlib.sha256(original.read_bytes()).hexdigest() == "22f32d4f6c1a656d7fae80fd4e525cc4315e3c7817d53b79f1604d664c75d156"
        a, b = original.read_text("utf-8").splitlines(), (RES / "sources/resources.json").read_text("utf-8").splitlines()
        diff = [(x, y) for x, y in zip(a, b) if x != y]
        assert len(a) == len(b) and len(diff) == 2 and all('"drive_file_id"' in x and "REDACTED" in y for x, y in diff)
