"""Braintrust integration for the Northlight support agent (portfolio demo).

The agent runtime stays dependency-free. Everything that needs the Braintrust SDK lives
here: the eval definition, scorers, trace export, dataset sync, the CI gate and the
production-logging helpers.
"""
PROJECT = "northlight-support-agent"
