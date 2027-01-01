.PHONY: test evals lint check site site-test live mcp docker
test:  ; pytest -q
lint:  ; ruff check .
evals: ; python -m evals.run_evals
site:
	python -m scripts.build_site_data
	python -m scripts.build_refund_case
	python -m scripts.score_retrieval
site-test: ; node --test tests/site/*.test.cjs   # in-browser rules vs the Python, the cost calculator, and the page copy (needs Node 18 or newer)
check: lint test evals
	python -m scripts.check_config
	python -m scripts.audit_selftest
	python -m scripts.build_site_data --check
	python -m scripts.build_refund_case --check
	python -m scripts.score_retrieval --check
live:  ; python -m evals.run_evals --live --judge
mcp:   ; MCP_PRINCIPAL_ROLE=agent_t1 MCP_PRINCIPAL_SUBJECT=e-101 python -m support_agent.mcp_server
docker:; docker build -t support-agent-evals . && docker run --rm -e ANTHROPIC_API_KEY support-agent-evals
