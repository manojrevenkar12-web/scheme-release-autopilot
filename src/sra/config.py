"""Loads the YAML files in config/. Each package reads only the files it owns (see AGENTS.md)."""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path
from typing import Any

import yaml


def _root() -> Path:
    env = os.environ.get("SRA_ROOT")
    if env:
        return Path(env)
    here = Path(__file__).resolve().parents[2]
    if (here / "config").is_dir():
        return here
    return Path.cwd()


ROOT = _root()
CONFIG = ROOT / "config"
REPORTS = ROOT / "reports"


@cache
def load(name: str) -> dict[str, Any]:
    data = yaml.safe_load((CONFIG / f"{name}.yml").read_text(encoding="utf-8"))
    assert isinstance(data, dict), name
    return data


def catalog() -> dict[str, Any]:
    return load("catalog")


def world() -> dict[str, Any]:
    return load("world")


def platform() -> dict[str, Any]:
    return load("platform")


def designs() -> dict[str, Any]:
    return load("designs")


def gates() -> dict[str, Any]:
    return load("gates")


def seeds() -> dict[str, Any]:
    return load("seeds")
