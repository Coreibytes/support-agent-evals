# ADR 0007: Tools are typed specs with risk tiers, exposed over MCP

Status: accepted · Date: 2026-12-14

Context: model-produced arguments are untrusted; other clients (staff tools, partner agents) need the same tools with the same controls.
Decision: `ToolSpec` carries a strict JSON schema, a risk tier, an idempotency key and a scope argument. The registry validates before execution and renders both the Messages API tool shape and the MCP `tools/list` shape. The MCP server runs the same policy engine with an operator-set identity.
Consequences: one definition, several consumers; privilege cannot be claimed by a client; schema errors are returned to the model as data.
