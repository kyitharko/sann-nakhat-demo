# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""Resource loading. Paths are resolved from the package location (or the
``SANN_RESOURCES_DIR`` environment variable), never from the working directory."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from .engine import Engine, load_engine, raw_sha256

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RESOURCE_ROOT = PACKAGE_ROOT / "resources"


def resource_root(override: str | Path | None = None) -> Path:
    if override is not None:
        return Path(override).resolve()
    env = os.environ.get("SANN_RESOURCES_DIR")
    return Path(env).resolve() if env else DEFAULT_RESOURCE_ROOT


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass
class LoadedResource:
    path: str
    sha256: str
    data: dict


def _load(root: Path, rel: str) -> LoadedResource:
    p = root / rel
    raw = p.read_bytes()
    return LoadedResource(rel, raw_sha256(raw), json.loads(raw.decode("utf-8")))


class ResourceSet:
    """All resources for one calculation profile."""

    def __init__(self, profile_id: str, root: str | Path | None = None) -> None:
        self.root = resource_root(root)
        index = load_json(self.root / "profiles" / "index.json")
        files = {load_json(self.root / "profiles" / f)["profile_id"]: f for f in index["profiles"]}
        if profile_id not in files:
            raise KeyError(f"unknown profile {profile_id!r}")
        self.profile = _load(self.root, f"profiles/{files[profile_id]}")
        p = self.profile.data
        self.enabled = bool(p.get("calculation_enabled"))
        self.engine: Engine | None = None
        self.terminology = self.layout = None
        if self.enabled:
            self.engine = load_engine(self.root / p["rule_pack"], self.root / "schemas", self.root / "sources" / "resources.json")
            self.terminology = _load(self.root, p["terminology"])
            self.layout = _load(self.root, p["chart_layout"])

    def fresh_engine(self) -> Engine:
        """Engine with an empty trace (one per calculation)."""
        p = self.profile.data
        return load_engine(self.root / p["rule_pack"], self.root / "schemas", self.root / "sources" / "resources.json")

    def label(self, group: str, item_id: int) -> dict:
        """Return {'my': proposed Myanmar label or None, 'src': source label}."""
        for e in self.terminology.data["groups"][group]["entries"]:
            if e["id"] == item_id:
                return {"my": e.get("my"), "src": e["source_label"]}
        raise KeyError(f"no terminology entry {group}/{item_id}")


def list_profiles(root: str | Path | None = None) -> list[dict]:
    r = resource_root(root)
    index = load_json(r / "profiles" / "index.json")
    return [load_json(r / "profiles" / f) for f in index["profiles"]]


def default_profile_id(root: str | Path | None = None) -> str:
    return load_json(resource_root(root) / "profiles" / "index.json")["default"]


def load_locations(root: str | Path | None = None) -> dict:
    return load_json(resource_root(root) / "locations" / "myanmar_cities.json")


def load_example(root: str | Path | None = None) -> dict:
    return load_json(resource_root(root) / "examples" / "fictional_birth.json")


def load_ui_text(root: str | Path | None = None) -> dict:
    return load_json(resource_root(root) / "terminology" / "ui_my.json")


def load_release(root: str | Path | None = None) -> dict:
    return load_json(resource_root(root) / "release.json")
