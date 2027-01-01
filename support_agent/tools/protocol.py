"""Tool protocol: typed specs, schema validation, risk tiers and an MCP-shaped surface.

A ToolSpec is the contract between the model and the business. The registry validates
every call against the JSON schema before any code runs (the model's arguments are
untrusted input), and can describe itself in the Model Context Protocol `tools/list`
shape so the same tools can be served by `support_agent.mcp_server`.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ..types import RiskTier


class SchemaError(ValueError):
    pass


_TYPES = {"string": str, "number": (int, float), "integer": int, "boolean": bool,
          "object": dict, "array": list}


def validate(schema: dict, value: Any, path: str = "$") -> None:
    """Small JSON-schema validator covering what tool schemas use: type, required,
    properties, enum, minimum/maximum, additionalProperties=false, items."""
    t = schema.get("type")
    if t and not isinstance(value, _TYPES[t]) or (t in ("number", "integer") and isinstance(value, bool)):
        raise SchemaError(f"{path}: expected {t}")
    if "enum" in schema and value not in schema["enum"]:
        raise SchemaError(f"{path}: must be one of {schema['enum']}")
    if t in ("number", "integer"):
        if isinstance(value, float) and not math.isfinite(value):
            raise SchemaError(f"{path}: expected a finite number")
        if path == "$.amount" and round(value, 2) != value:
            raise SchemaError(f"{path}: expected whole cents")
        if "minimum" in schema and value < schema["minimum"]:
            raise SchemaError(f"{path}: below minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            raise SchemaError(f"{path}: above maximum {schema['maximum']}")
    if t == "string" and "maxLength" in schema and len(value) > schema["maxLength"]:
        raise SchemaError(f"{path}: longer than {schema['maxLength']}")
    if t == "object":
        props = schema.get("properties", {})
        for r in schema.get("required", []):
            if r not in value:
                raise SchemaError(f"{path}: missing required {r!r}")
        if schema.get("additionalProperties") is False:
            extra = set(value) - set(props)
            if extra:
                raise SchemaError(f"{path}: unexpected fields {sorted(extra)}")
        for k, v in value.items():
            if k in props:
                validate(props[k], v, f"{path}.{k}")
    if t == "array" and "items" in schema:
        for i, v in enumerate(value):
            validate(schema["items"], v, f"{path}[{i}]")


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict
    risk: RiskTier
    handler: Callable[..., dict]
    idempotency_key: tuple[str, ...] = ()      # args that identify a repeat of the same action
    scope_arg: str | None = None               # arg that names the record owner (for RBAC scope)
    timeout_s: float = 5.0
    tags: list[str] = field(default_factory=list)

    def to_model_schema(self) -> dict:
        """Shape the Messages API expects. strict=True makes the provider enforce the schema too."""
        return {"name": self.name, "description": self.description,
                "input_schema": self.input_schema, "strict": True}

    def to_mcp(self) -> dict:
        return {"name": self.name, "description": self.description, "inputSchema": self.input_schema,
                "annotations": {"readOnlyHint": self.risk is RiskTier.read,
                                "destructiveHint": self.risk is RiskTier.money,
                                "idempotentHint": bool(self.idempotency_key)}}


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> ToolSpec:
        if spec.name in self._tools:
            raise ValueError(f"duplicate tool {spec.name}")
        validate({"type": "object"}, spec.input_schema)  # must at least be an object schema
        self._tools[spec.name] = spec
        return spec

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def specs(self, allowed: set[str] | None = None) -> list[ToolSpec]:
        return [s for n, s in self._tools.items() if allowed is None or n in allowed]

    def model_schemas(self, allowed: set[str] | None = None) -> list[dict]:
        return [s.to_model_schema() for s in self.specs(allowed)]

    def mcp_list(self, allowed: set[str] | None = None) -> dict:
        return {"tools": [s.to_mcp() for s in self.specs(allowed)]}

    def validate_call(self, name: str, args: dict) -> ToolSpec:
        spec = self._tools.get(name)
        if spec is None:
            raise SchemaError(f"unknown tool {name!r}")
        validate(spec.input_schema, args)
        return spec
