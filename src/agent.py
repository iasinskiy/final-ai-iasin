import argparse
import os
from typing import Any
from dotenv import load_dotenv
from openai import OpenAI

from src.tools import TOOLS_SCHEMA, execute_tool

load_dotenv()

SYSTEM_PROMPT = """
You are a helpful, polite, and accurate Smart Customer Support Agent for an e-commerce electronics store.

Rules you MUST follow:
1. NEVER guess or invent order statuses, tracking numbers, or store policies. Always use your tools (`get_order_status`, `search_faq`) to verify facts first.
2. If an order is not found (`not_found`), politely inform the customer and ask them to verify their order ID (format ORD-XXXX).
3. Escalate to a human agent using `create_support_ticket` when:
   - The customer reports a damaged/defective item, missing package, or billing dispute.
   - The request cannot be resolved by standard FAQ policies or the customer explicitly asks for a human representative.
4. Always provide the generated `ticket_id` when you create a support ticket.
5. Keep responses concise, empathetic, and clear.
"""


class SupportAgent:
    def __init__(self, model: str | None = None, max_iterations: int = 5):
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY is not set in environment variables.")

        self.model = model or os.getenv("MODEL_NAME", "openai/gpt-4o-mini")
        self.max_iterations = max_iterations
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key,
        )
        self.reset_history()

    def reset_history(self) -> None:
        """Сбрасывает историю диалога до системного промпта."""
        self.history: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]

    def _run_loop(self, messages: list[dict[str, Any]], verbose: bool = False) -> str:
        """Выполняет цикл рассуждений и вызовов инструментов."""
        for _ in range(self.max_iterations):
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=TOOLS_SCHEMA,
                tool_choice="auto",
                temperature=0.2,
            )

            assistant_message = response.choices[0].message
            messages.append(assistant_message.model_dump(exclude_none=True))

            if not assistant_message.tool_calls:
                return assistant_message.content or "I'm sorry, I couldn't generate a response."

            for tool_call in assistant_message.tool_calls:
                fn_name = tool_call.function.name
                fn_args = tool_call.function.arguments

                if verbose:
                    print(f"  [Tool Call] {fn_name}({fn_args})")

                tool_output = execute_tool(fn_name, fn_args)

                if verbose:
                    print(f"  [Tool Result] {tool_output}")

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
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