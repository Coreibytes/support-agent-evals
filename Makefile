.PHONY: test evals lint check live mcp docker
test:  ; pytest -q
lint:  ; ruff check .
evals: ; python -m evals.run_evals
check: lint test evals ; python -m scripts.check_config && python -m scripts.audit_selftest
live:  ; python -m evals.run_evals --live --judge
mcp:   ; MCP_PRINCIPAL_ROLE=agent_t1 MCP_PRINCIPAL_SUBJECT=e-101 python -m support_agent.mcp_server
docker:; docker build -t support-agent-evals . && docker run --rm -e ANTHROPIC_API_KEY support-agent-evals
