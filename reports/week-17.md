# Semester Week 17 Progress Report

## Completed Work

- Completed final verification of the Smart Customer Support & Escalation Agent (Level C) across schemas (`src/schemas.py`), tools (`src/tools.py`), agent loop and retries (`src/agent.py`), and JSON mock databases (`data/`).
- Reviewed project documentation (`README.md`), CLI single-query and multi-turn chat (`--chat`) modes, history reset (`reset_history`), and loop limits (`max_iterations`).
- Verified all 15 unit tests in `tests/test_tools.py` via `.venv\Scripts\python.exe -m pytest -v` and confirmed repository validation passes.

## Important Commits

- Commit hash: *(will be updated after git push)*
- Description: Finalize Week 17 report, verify documentation and test suite, and complete Level C submission.

## Current Functionality

- End-to-end customer support and escalation agent with Pydantic v2 validation, order status lookup (`get_order_status`), FAQ search (`search_faq`), support ticket creation (`create_support_ticket`), support ticket lookup (`get_support_ticket`), direct OpenRouter API integration with retries, multi-turn conversation handling, and automated unit tests.

## Problems Encountered

- Windows App Control blocked direct `pytest.exe` execution and required consistent module execution (`python.exe -m pytest`), alongside careful indentation and schema validation during feature additions.

## Solutions

- Standardized test runs on `.venv\Scripts\python.exe -m pytest -v`, validated input/output schemas with Pydantic v2, and tested edge cases including case normalization, invalid inputs, transient HTTP errors, multi-turn chat state, and iteration caps.

## What I Learned

- Building a reliable tool-calling agent requires strict schema validation, explicit error/not-found contracts, bounded retries and iteration guards, and deterministic unit tests.
- Keeping reports, commit hashes, and validation checks up to date makes final project handoff clean and reproducible.

## Next Week

- Final project submission complete for CSS 4007 (Level C).