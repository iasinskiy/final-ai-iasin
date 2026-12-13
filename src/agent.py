import argparse
import json
import os
import time
import urllib.error
import urllib.request
from typing import Any
from dotenv import load_dotenv

from src.tools import TOOLS_SCHEMA, execute_tool

load_dotenv()

OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
RETRYABLE_HTTP_CODES = {429, 500, 502, 503, 504}

SYSTEM_PROMPT = """
You are a helpful, polite, and accurate Smart Customer Support Agent for an e-commerce electronics store.

Rules you MUST follow:
1. NEVER guess or invent order statuses, tracking numbers, ticket statuses, or store policies. Always use your tools (`get_order_status`, `search_faq`, `get_support_ticket`) to verify facts first.
2. If an order is not found (`not_found`), politely inform the customer and ask them to verify their order ID (format ORD-XXXX).
3. Escalate to a human agent using `create_support_ticket` when:
  - The customer reports a damaged/defective item, missing package, or billing dispute.
  - The request cannot be resolved by standard FAQ policies or the customer explicitly asks for a human representative.
4. Always provide the generated `ticket_id` when you create a support ticket, and use `get_support_ticket` when a customer asks for updates on an existing ticket (format TKT-XXXX).
5. Keep responses concise, empathetic, and clear.
"""


class SupportAgent:
    def __init__(self, model: str | None = None, max_iterations: int = 5):
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY is not set in environment variables.")

        self.api_key = api_key
        self.model = model or os.getenv("MODEL_NAME", "openai/gpt-4o-mini")
        self.max_iterations = max_iterations
        self.reset_history()

    def reset_history(self) -> None:
        """Сбрасывает историю диалога до системного промпта."""
        self.history: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]

    def _request_completion(
        self,
        messages: list[dict[str, Any]],
        max_retries: int = 3,
        base_delay: float = 0.5,
    ) -> dict[str, Any]:
        """Отправляет запрос к OpenRouter Chat Completions через urllib с ретраями."""
        payload = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "tools": TOOLS_SCHEMA,
                "tool_choice": "auto",
                "temperature": 0.2,
            }
        ).encode("utf-8")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/iasinskiy/final-ai-iasin",
            "X-Title": "Smart Customer Support Agent",
        }

        for attempt in range(1, max_retries + 1):
            req = urllib.request.Request(
                OPENROUTER_CHAT_URL,
                data=payload,
                headers=headers,
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    raw_body = resp.read().decode("utf-8")
                    return json.loads(raw_body)
            except urllib.error.HTTPError as exc:
                error_body = exc.read().decode("utf-8", errors="replace")
                if exc.code in RETRYABLE_HTTP_CODES and attempt < max_retries:
                    time.sleep(base_delay * attempt)
                    continue
                raise RuntimeError(
                    f"OpenRouter API returned HTTP {exc.code}: {error_body}"
                ) from exc
            except urllib.error.URLError as exc:
                if attempt < max_retries:
                    time.sleep(base_delay * attempt)
                    continue
                raise RuntimeError(
                    f"Network error while contacting OpenRouter API: {exc.reason}"
                ) from exc
            except json.JSONDecodeError as exc:
                raise RuntimeError("Invalid JSON response received from OpenRouter API.") from exc

        raise RuntimeError("Failed to get response from OpenRouter API.")

    def _run_loop(self, messages: list[dict[str, Any]], verbose: bool = False) -> str:
        """Выполняет цикл рассуждений и вызовов инструментов."""
        for _ in range(self.max_iterations):
            response = self._request_completion(messages)
            choices = response.get("choices") or []
            if not choices:
                return "I'm sorry, I couldn't generate a response."

            assistant_message: dict[str, Any] = choices[0].get("message") or {}
            clean_message: dict[str, Any] = {
                "role": assistant_message.get("role", "assistant"),
            }
            if assistant_message.get("content") is not None:
                clean_message["content"] = assistant_message["content"]

            tool_calls = assistant_message.get("tool_calls") or []
            if tool_calls:
                clean_message["tool_calls"] = tool_calls

            messages.append(clean_message)

            if not tool_calls:
                content = assistant_message.get("content")
                return content or "I'm sorry, I couldn't generate a response."

            for tool_call in tool_calls:
                call_id = tool_call.get("id", "")
                fn_block = tool_call.get("function") or {}
                fn_name = fn_block.get("name", "")
                fn_args = fn_block.get("arguments", "{}")

                if verbose:
                    print(f"  [Tool Call] {fn_name}({fn_args})")

                tool_output = execute_tool(fn_name, fn_args)

                if verbose:
                    print(f"  [Tool Result] {tool_output}")

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call_id,
                        "content": tool_output,
                    }
                )

        return "I'm sorry, I reached the processing limit while handling your request. Please try again or contact support."

    def ask(self, user_message: str, verbose: bool = False) -> str:
        """Выполняет одиночный независимый запрос без сохранения истории."""
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ]
        return self._run_loop(messages, verbose=verbose)

    def chat(self, user_message: str, verbose: bool = False) -> str:
        """Отправляет сообщение в рамках многоходового диалога с сохранением истории."""
        self.history.append({"role": "user", "content": user_message})
        return self._run_loop(self.history, verbose=verbose)


def run_demo(agent: SupportAgent) -> None:
    demo_queries = [
        "Hi! Can you check the status of my order ORD-1001?",
        "What is your return policy for opened electronics?",
        "My headphones from order ORD-1002 arrived broken! Please escalate this to a human agent.",
    ]
    for query in demo_queries:
        print("=" * 60)
        print(f"User: {query}")
        reply = agent.ask(query, verbose=True)
        print(f"Agent: {reply}\n")


def run_interactive_cli(agent: SupportAgent) -> None:
    print("=" * 60)
    print(f"Smart Customer Support Agent ({agent.model})")
    print("Type your message below. Commands: 'reset' to clear history, 'exit' to quit.")
    print("=" * 60)

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSession ended.")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break
        if user_input.lower() == "reset":
            agent.reset_history()
            print("Conversation history cleared.")
            continue

        reply = agent.chat(user_input, verbose=True)
        print(f"Agent: {reply}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Smart Customer Support & Escalation Agent")
    parser.add_argument(
        "--chat",
        action="store_true",
        help="Run in interactive multi-turn CLI chat mode.",
    )
    args = parser.parse_args()

    support_agent = SupportAgent()
    if args.chat:
        run_interactive_cli(support_agent)
    else:
        run_demo(support_agent)