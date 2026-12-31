.PHONY: test evals lint check site site-test live mcp docker
test:  ; pytest -q
lint:  ; ruff check .
evals: ; python -m evals.run_evals
site:  ; python -m scripts.build_site_data      # re-record the demo page's data from the real agent
site-test: ; node --test tests/site/engine_parity.test.cjs tests/site/forecast.test.cjs tests/site/content.test.cjs   # in-browser rules vs the Python, the cost calculator, and the page copy (needs Node 18 or newer)
check: lint test evals ; python -m scripts.check_config && python -m scripts.audit_selftest && python -m scripts.build_site_data --check
live:  ; python -m evals.run_evals --live --judge
mcp:   ; MCP_PRINCIPAL_ROLE=agent_t1 MCP_PRINCIPAL_SUBJECT=e-101 python -m support_agent.mcp_server
docker:; docker build -t support-agent-evals . && docker run --rm -e ANTHROPIC_API_KEY support-agent-evals
