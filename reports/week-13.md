# Semester Week 13 Progress Report

## Completed Work

- Implemented all three core customer support tools in `src/tools.py`:
  - `get_order_status`: looks up customer order records from `data/orders.json` with strict `OrderStatusInput` Pydantic validation and structured `not_found` handling.
  - `search_faq`: performs keyword-scored retrieval across `data/faq.json` and returns ranked `FAQMatch` results.
  - `create_support_ticket`: generates unique ticket IDs (`TKT-XXXXXX`), validates priority and description constraints via `SupportTicketInput`, and persists escalated tickets to `data/tickets.json`.
- Defined OpenAI-compatible JSON Schema tool definitions (`TOOLS_SCHEMA`) and safe argument dispatcher (`execute_tool`) with JSON parsing and `ValidationError` guardrails.
- Upgraded `SupportAgent` in `src/agent.py` with a bounded multi-turn tool-calling execution loop (`max_iterations=5`) and grounded system prompt rules.
- Verified end-to-end tool selection and execution across order tracking (`ORD-1001`), policy retrieval (`FAQ-01`), and high-priority ticket escalation (`TKT-40CD14`).

## Important Commits

- Commit hash: *(will be updated after git push)*
- Description: Implement core support tools, JSON tool schemas, and multi-turn tool-calling agent loop for Week 13.

## Current Functionality

- Full end-to-end CLI agent (`python -m src.agent`) capable of autonomously selecting and executing `get_order_status`, `search_faq`, and `create_support_ticket` via OpenRouter (`gpt-5.6-luna`).
- Persistent ticket logging into `data/tickets.json` and validated error handling for malformed or missing inputs.

## Problems Encountered

- Running `python src/agent.py` directly as a file path causes Python relative/package import resolution issues when importing `from src.tools import ...`.
- Ensuring the LLM handles missing records or malformed tool arguments gracefully without crashing the execution loop.

## Solutions

- Standardized module execution via `python -m src.agent` from the repository root so `src` resolves cleanly as a package.
- Wrapped tool execution in `execute_tool` to catch `json.JSONDecodeError` and Pydantic `ValidationError`, returning structured error dictionaries back to the model for self-correction.

## What I Learned

- Implementing OpenAI-compatible Function Calling loops (`assistant` tool calls -> `tool` role responses -> final synthesis).
- Designing defensive tool dispatchers that convert validation failures into structured feedback for the LLM rather than unhandled runtime exceptions.

## Next Week

- Add an interactive CLI chat mode in `src/agent.py` with conversation history across turns.
- Write unit and integration tests using `pytest` (`tests/test_tools.py`) covering valid lookups, missing orders, invalid inputs, and ticket persistence.
- Complete final project documentation (`README.md`) and Week 14 summary report.

## Important Commits

- Commit hash: `3903a52`
- Description: Implement core support tools, JSON tool schemas, and multi-turn tool-calling agent loop for Week 13.