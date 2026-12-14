# Final Report

## Fork URL and Final Commit Hash

- **Fork URL:** `https://github.com/darbe/final-ai-iasin` *(replace with your exact GitHub fork URL if different)*
- **Final Commit Hash:** `*(will be updated after final git push)*`

## Demonstrated Level and Functionality

- **Demonstrated Level:** Level C (Tool-Using AI Agent), built on Level D foundations.
- **Core Functionality:** Smart Customer Support & Escalation Agent integrated with the OpenRouter Chat Completions API. The agent answers general questions directly without tools, selects and calls tools when needed, validates arguments and records via Pydantic v2 schemas, handles missing data and transient API failures, supports multi-turn conversation (`chat` and `reset_history`), enforces a loop cap (`max_iterations`), and logs tool executions.
- **Implemented Tools (`src/tools.py`):**
  1. `get_order_status` — looks up order status, tracking number, items, and delivery estimate from `data/orders.json` with `ORD-XXXX` validation and normalization.
  2. `search_faq` — searches store policies and FAQs in `data/faq.json` by keyword overlap and relevance score.
  3. `create_support_ticket` — escalates issues to a human specialist and persists `TKT-XXXXXX` records to `data/tickets.json`.
  4. `get_support_ticket` — retrieves status, priority, and details of an existing ticket by `TKT-...` ID.
  
## Setup and Execution

1. Clone the repository and create/activate the Python virtual environment (`.venv`).
2. Set `OPENROUTER_API_KEY` in the environment (or `.env` if configured).
3. Run single-turn / multi-turn CLI modes or the demo script as configured in the project entry point (`src/agent.py` / CLI).
4. Run unit tests via `.venv\Scripts\python.exe` to avoid Windows App Control launcher restrictions:
   ```powershell
   $env:PYTHONPATH = "."; .\.venv\Scripts\python.exe -m pytest -v
   ```
5. Run repository validation and report checks:
npm run validate


## Architecture and Decisions

Schemas (src/schemas.py): Pydantic v2 models enforce input formats and case-insensitive ID normalization (OrderStatusInput, FAQSearchInput, SupportTicketInput, SupportTicketStatusInput) and structured outputs (OrderRecord, FAQMatch, SupportTicketRecord).

JSON-Backed Data (data/): Local JSON files (orders.json, faq.json, tickets.json) provide deterministic, reproducible state for lookups and ticket creation during development and testing.

Direct HTTP Client & Retries (src/agent.py): Uses Python's standard urllib.request to call OpenRouter directly without heavy framework overhead, with bounded retries (max_retries = 3) on transient HTTP/network errors and a fallback message when max_iterations is reached.

Tool Dispatcher & Logging (src/tools.py): execute_tool parses JSON arguments safely, invokes TOOL_REGISTRY, returns structured JSON results/errors, and logs tool start, arguments, failures, and completion status via Python's logging module (logs/tool_executions.log and console).

## Evaluation Results and Limitations

Evaluation Results: All 15 unit tests in tests/test_tools.py pass via .venv\Scripts\python.exe -m pytest -v, covering valid lookups, case normalization, not_found / no_matches / validation_error responses, ticket persistence, unknown tool/bad JSON handling, mocked tool-calling loops, transient HTTP error retries, multi-turn chat and reset_history, and max_iterations fallback.

Limitations: Backing storage uses local JSON files rather than a transactional database or live order management API, keyword matching in search_faq is lexical rather than semantic/vector search, and live LLM responses depend on external OpenRouter availability and API keys.

## Tool Selection Evidence (C/A)

Dynamic Selection: Tools are registered in TOOLS_SCHEMA and TOOL_REGISTRY and invoked when the LLM emits tool_calls (for example, calling get_order_status for an order ID, search_faq for return/shipping policies, create_support_ticket for escalations/damaged items, or get_support_ticket for ticket status checks), while non-tool prompts receive direct model responses.

Error & Missing Data Handling: Invalid inputs return status: "error" (validation_error), missing orders/tickets return status: "not_found", unmatched FAQ queries return status: "no_matches", and every call is logged in execute_tool.

## State, Multi-step Trace, and Guardrails (A)

Multi-turn State: SupportAgent maintains conversation history across chat() turns and resets back to the system prompt via reset_history().

Loop & Retry Guards: The agent loop is bounded by max_iterations with a fallback response on exhaustion, and API requests are bounded by max_retries = 3 for transient errors. Full Level A autonomous planning/adaptation, 4 dedicated guardrail scenarios, and A-level evaluation were not targeted because the project scope is Level C.

## Research Paper and Presentation (A)

Not applicable — this submission targets Level C, and the Level A research paper and presentation requirement was not claimed.TODO

## AI Assistance Disclosure

TODOAI coding assistance was used during implementation, debugging, test authoring, and report writing; all code, tests, logs, and reports were reviewed and verified manually.
