# Semester Week 14 Progress Report

## Completed Work

- Added multi-turn conversation history (`chat()`, `reset_history()`) and interactive CLI chat mode (`python -m src.agent --chat`) alongside the automated scenario demo in `src/agent.py`.
- Replaced SDK-dependent `jiter` calls in `src/agent.py` with direct HTTP requests to OpenRouter (`/api/v1/chat/completions`) via `urllib.request` so the agent runs cleanly under Windows application control policies.
- Created unit and integration tests in `tests/test_tools.py` covering `get_order_status`, `search_faq`, `create_support_ticket` (with isolated `tmp_path` storage), `execute_tool` error handling, and a mocked tool-calling loop.
- Updated `README.md` with project features, repository structure, setup instructions, CLI commands, and test execution steps.

## Important Commits

- Commit hash: *(will be updated after git push)*
- Description: Add interactive CLI chat mode, pytest test suite, README documentation, and Week 14 progress report.

## Current Functionality

- Smart Customer Support & Escalation Agent supporting single queries (`ask`), multi-turn interactive chat (`--chat`) with `reset` and `exit` commands, Pydantic v2 validation, JSON-backed tools, and automated `pytest` verification.

## Problems Encountered

- Running `pytest -v` initially failed with `ModuleNotFoundError: No module named 'src'` due to import path resolution, and `test_search_faq_no_matches` matched a keyword (`warranty`) present in the FAQ dataset.
- Running `python -m src.agent --chat` failed with `ImportError: DLL load failed while importing jiter` because Windows App Control blocked the `jiter` binary module and `pip` in the environment.

## Solutions

- Ran `pytest` with `$env:PYTHONPATH = "."` (and `tests/__init__.py`) and updated the negative search test query to terms absent from `data/faq.json`.
- Switched `SupportAgent` in `src/agent.py` to direct JSON HTTP calls via `urllib.request` against the OpenRouter API while keeping the same tool-calling loop and response format.

## What I Learned

- Writing deterministic unit and integration tests for LLM tool-calling agents by mocking API responses and isolating filesystem writes with `tmp_path`.
- Maintaining resilient CLI tooling and API integrations in restricted desktop environments.

## Next Week

- Expand agent capabilities and resilience in Week 15 (API error/retry handling, additional support/ticket workflows, and broader test coverage).