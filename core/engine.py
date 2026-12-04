# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""Deterministic declarative rule engine.

Port of ``reference/drive/06_Algorithms/engine_v0.2.py`` (verified baseline,
946/946 checks). The expression evaluator and pack validation are kept
semantically identical; additions are:

* schema selection by the pack's ``schema_version`` (registry in
  ``resources/schemas/registry.json``) so v0.2.0 and v0.3.0 packs both load;
* ``tables`` may be absent (allowed from schema v0.3.0);
* explicit fingerprints: SHA-256 of the raw file bytes (project convention for
  new resources) plus the legacy v0.2 canonical-JSON digest;
* a per-call evaluation record for the calculation trace.

No arbitrary code is ever executed: only the five integer operators below and
bounded table lookups.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SAFE_INT = 10**15
MAX_DEPTH = 32
MAX_NODES = 256
SUPPORTED_ENGINE = "prototype-int-v2"


class RuleError(ValueError):
    """Raised for invalid packs, unknown rules or invalid rule inputs."""


def checked(n: Any) -> int:
    if type(n) is not int or abs(n) > SAFE_INT:
        raise RuleError("integer outside safe bounds")
    return n


def evaluate(node: dict, inputs: dict, tables: dict, depth: int = 0, budget: list | None = None) -> int:
    if budget is None:
        budget = [MAX_NODES]
    budget[0] -= 1
    if depth > MAX_DEPTH or budget[0] < 0:
        raise RuleError("expression limit exceeded")
    if "ref" in node:
        if node["ref"] not in inputs:
            raise RuleError("unknown input")
        return checked(inputs[node["ref"]])
    if "const" in node:
        return checked(node["const"])
    if "lookup" in node:
        if node["lookup"] not in tables:
            raise RuleError("unknown table")
        idx = evaluate(node["index"], inputs, tables, depth + 1, budget)
        table = tables[node["lookup"]]
        if not 0 <= idx < len(table):
            raise RuleError("lookup out of bounds")
        return checked(table[idx])
    a, b = (evaluate(n, inputs, tables, depth + 1, budget) for n in node["args"])
    op = node["op"]
    if op == "add":
        v = a + b
    elif op == "sub":
        v = a - b
    elif op == "mul":
        v = a * b
    elif op == "mod" and b > 0:
        v = a % b
    elif op == "floor_div" and b > 0:
        v = a // b
    else:
        raise RuleError("unsupported operator or invalid divisor")
    return checked(v)


def raw_sha256(data: bytes) -> str:
    """Project fingerprint convention for new resources: SHA-256 of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def legacy_canonical_sha256(pack: dict) -> str:
    """Legacy v0.2 convention (engine_v0.2.py): sorted keys, compact separators, UTF-8."""
    return hashlib.sha256(
        json.dumps(pack, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


@dataclass
class Evaluation:
    rule_id: str
    rule_version: str
    inputs: dict
    value: int
    unit: str
    source: dict


@dataclass
class Engine:
    pack: dict
    pack_schema: dict
    resources: dict
    resource_schema: dict
    raw_bytes: bytes | None = None
    trace: list[Evaluation] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        self.pack = copy.deepcopy(self.pack)
        Draft202012Validator(self.resource_schema).validate(self.resources)
        Draft202012Validator(self.pack_schema).validate(self.pack)
        if self.pack.get("engine_compatibility") != SUPPORTED_ENGINE:
            raise RuleError("incompatible engine")
        self.sources = {r["source_id"]: r for r in self.resources["sources"]}
        self.rules = {r["rule_id"]: r for r in self.pack["rules"]}
        self.tables = self.pack.get("tables", {})
        if len(self.rules) != len(self.pack["rules"]):
            raise RuleError("duplicate rule ID")
        for r in self.rules.values():
            source = self.sources.get(r["source"]["source_id"])
            pages = r["source"]["pdf_pages"]
            if not source or source["sha256"] != r["source"]["sha256"] or not pages or max(pages) > source["pdf_pages"]:
                raise RuleError("invalid source")
            if any(spec["min"] > spec["max"] for spec in r["inputs"].values()):
                raise RuleError("invalid input range")
            if any(not set(c["lt"]) <= set(r["inputs"]) for c in r.get("constraints", [])):
                raise RuleError("unknown constraint input")
            self._check_refs(r["expression"], r["inputs"])
        self.digest = legacy_canonical_sha256(self.pack)
        self.raw_digest = raw_sha256(self.raw_bytes) if self.raw_bytes is not None else None

    def _check_refs(self, node: dict, inputs: dict, depth: int = 0) -> None:
        if depth > MAX_DEPTH:
            raise RuleError("expression depth")
        if "ref" in node and node["ref"] not in inputs:
            raise RuleError("unknown input")
        if "lookup" in node:
            if node["lookup"] not in self.tables:
                raise RuleError("unknown table")
            self._check_refs(node["index"], inputs, depth + 1)
        for arg in node.get("args", []):
            self._check_refs(arg, inputs, depth + 1)

    def run(self, rule_id: str, inputs: dict) -> int:
        if rule_id not in self.rules:
            raise RuleError(f"unknown rule {rule_id}")
        rule = self.rules[rule_id]
        if set(inputs) != set(rule["inputs"]):
            raise RuleError("input keys mismatch")
        for k, s in rule["inputs"].items():
            if not s["min"] <= checked(inputs[k]) <= s["max"]:
                raise RuleError("input out of range")
        for c in rule.get("constraints", []):
            a, b = c["lt"]
            if not inputs[a] < inputs[b]:
                raise RuleError("constraint failed")
        return evaluate(rule["expression"], inputs, self.tables)

    def apply(self, rule_id: str, inputs: dict) -> int:
        """Run a rule and record it in the calculation trace."""
        value = self.run(rule_id, inputs)
        rule = self.rules[rule_id]
        self.trace.append(Evaluation(rule_id, rule["version"], dict(inputs), value, rule["output"]["unit"], rule["source"]))
        return value


def load_engine(pack_path: Path, schemas_dir: Path, resources_path: Path) -> Engine:
    """Load a rule pack from disk, selecting its schema by ``schema_version``."""
    raw = pack_path.read_bytes()
    pack = json.loads(raw.decode("utf-8"))
    registry = json.loads((schemas_dir / "registry.json").read_text(encoding="utf-8"))
    schema_file = registry["rule_pack"].get(pack.get("schema_version"))
    if schema_file is None:
        raise RuleError(f"unsupported rule-pack schema_version {pack.get('schema_version')!r}")
    return Engine(
        pack=pack,
        pack_schema=json.loads((schemas_dir / schema_file).read_text(encoding="utf-8")),
        resources=json.loads(resources_path.read_text(encoding="utf-8")),
        resource_schema=json.loads((schemas_dir / registry["resources"]).read_text(encoding="utf-8")),
        raw_bytes=raw,
    )
