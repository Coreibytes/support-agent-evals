"""Configuration loading. Everything operators tune lives in config/*.json, not in code."""
from __future__ import annotations

import json
import os
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = Path(os.environ.get("SUPPORT_AGENT_CONFIG_DIR", ROOT / "config"))


@cache
def load(name: str) -> dict:
    path = CONFIG_DIR / f"{name}.json"
    with path.open() as f:
        return json.load(f)


def policy() -> dict:
    return load("policy")


def models() -> dict:
    return load("models")


def roles() -> dict:
    return load("roles")


def runtime_dir() -> Path:
    d = Path(os.environ.get("SUPPORT_AGENT_RUNTIME_DIR", ROOT / ".runtime"))
    d.mkdir(parents=True, exist_ok=True)
    return d
