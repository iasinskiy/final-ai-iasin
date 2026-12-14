import json
import logging
import re
import uuid
from pathlib import Path
from typing import Any
from pydantic import ValidationError

from src.schemas import (
    FAQMatch,
    FAQSearchInput,
    OrderRecord,
    OrderStatusInput,
    SupportTicketInput,
    SupportTicketRecord,
    SupportTicketStatusInput,
)

# Определяем пути к JSON-базам и логам относительно корня проекта
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ORDERS_FILE = DATA_DIR / "orders.json"
FAQ_FILE = DATA_DIR / "faq.json"
TICKETS_FILE = DATA_DIR / "tickets.json"

LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "tool_executions.log"

logger = logging.getLogger("support_agent.tools")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)


def get_order_status(order_id: str) -> dict[str, Any]:
    """Проверяет статус заказа по его идентификатору."""
    try:
        validated = OrderStatusInput(order_id=order_id)
    except ValidationError as exc:
        return {
            "status": "error",
            "error_type": "validation_error",
            "message": exc.errors()[0]["msg"],
        }

    if not ORDERS_FILE.exists():
        return {"status": "error", "message": "Orders database is unavailable."}

    with ORDERS_FILE.open("r", encoding="utf-8") as f:
        orders_data = json.load(f)

    raw_order = orders_data.get(validated.order_id)
    if not raw_order:
        return {
            "status": "not_found",
            "order_id": validated.order_id,
            "message": f"Order {validated.order_id} was not found in our system. Please ask the customer to double-check the order number.",
        }

    record = OrderRecord(**raw_order)
    return {
        "status": "success",
        "order": record.model_dump(),
    }


def search_faq(query: str) -> dict[str, Any]:
    """Ищет релевантные ответы в базе знаний магазина (FAQ) по ключевым словам."""
    try:
        validated = FAQSearchInput(query=query)
    except ValidationError as exc:
        return {
            "status": "error",
            "error_type": "validation_error",
            "message": exc.errors()[0]["msg"],
        }

    if not FAQ_FILE.exists():
        return {"status": "error", "message": "FAQ database is unavailable."}

    with FAQ_FILE.open("r", encoding="utf-8") as f:
        faq_items = json.load(f)

    # Токенизация запроса для подсчета совпадений
    query_tokens = set(re.findall(r"\w+", validated.query.lower()))
    if not query_tokens:
        return {"status": "no_matches", "matches": []}

    matches: list[FAQMatch] = []
    for item in faq_items:
        haystack_tokens = set(
            re.findall(
                r"\w+",
                f"{item['question']} {item['answer']} {' '.join(item.get('keywords', []))}".lower(),
            )
        )
        overlap = query_tokens.intersection(haystack_tokens)
        if overlap:
            score = round(min(1.0, len(overlap) / max(1, len(query_tokens))), 2)
            matches.append(
                FAQMatch(
                    id=item["id"],
                    category=item["category"],
                    question=item["question"],
                    answer=item["answer"],
                    relevance_score=score,
                )
            )

    matches.sort(key=lambda m: m.relevance_score, reverse=True)
    top_matches = [m.model_dump() for m in matches[:2]]

    if not top_matches:
        return {
            "status": "no_matches",
            "message": "No matching store policy found in the FAQ database.",
        }

    return {
        "status": "success",
        "matches": top_matches,
    }


def create_support_ticket(
    issue_description: str,
    user_id: str = "GUEST",
    priority: str = "medium",
) -> dict[str, Any]:
    """Создает тикет эскалации для передачи сложного вопроса живому оператору."""
    try:
        validated = SupportTicketInput(
            user_id=user_id,
            issue_description=issue_description,
            priority=priority,  # type: ignore[arg-type]
        )
    except ValidationError as exc:
        return {
            "status": "error",
            "error_type": "validation_error",
            "message": exc.errors()[0]["msg"],
        }

    ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
    ticket = SupportTicketRecord(
        ticket_id=ticket_id,
        user_id=validated.user_id,
        issue_description=validated.issue_description,
        priority=validated.priority,
    )

    tickets: list[dict[str, Any]] = []
    if TICKETS_FILE.exists():
        with TICKETS_FILE.open("r", encoding="utf-8") as f:
            try:
                tickets = json.load(f)
            except json.JSONDecodeError:
                tickets = []

    tickets.append(ticket.model_dump())
    with TICKETS_FILE.open("w", encoding="utf-8") as f:
        json.dump(tickets, f, indent=2, ensure_ascii=False)

    return {
        "status": "created",
        "ticket": ticket.model_dump(),
    }


def get_support_ticket(ticket_id: str) -> dict[str, Any]:
    """Проверяет статус и детали существующего тикета поддержки по его ID."""
    try:
        validated = SupportTicketStatusInput(ticket_id=ticket_id)
    except ValidationError as exc:
        return {
            "status": "error",
            "error_type": "validation_error",
            "message": exc.errors()[0]["msg"],
        }

    if not TICKETS_FILE.exists():
        return {
            "status": "not_found",
            "ticket_id": validated.ticket_id,
            "message": f"Support ticket {validated.ticket_id} was not found.",
        }

    with TICKETS_FILE.open("r", encoding="utf-8") as f:
        try:
            tickets = json.load(f)
        except json.JSONDecodeError:
            tickets = []

    for raw_ticket in tickets:
        if str(raw_ticket.get("ticket_id", "")).upper() == validated.ticket_id:
            record = SupportTicketRecord(**raw_ticket)
            return {
                "status": "success",
                "ticket": record.model_dump(),
            }

    return {
        "status": "not_found",
        "ticket_id": validated.ticket_id,
        "message": f"Support ticket {validated.ticket_id} was not found.",
    }


# --- Диспетчер и OpenAI Tool Calling спецификация ---

TOOL_REGISTRY = {
    "get_order_status": get_order_status,
    "search_faq": search_faq,
    "create_support_ticket": create_support_ticket,
    "get_support_ticket": get_support_ticket,
}

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "Retrieve current shipping status, tracking number, items, and estimated delivery date for a customer order.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "The order ID in format ORD-XXXX (e.g., ORD-1001).",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_faq",
            "description": "Search official store policies and FAQs regarding returns, refunds, shipping times, warranty, cancellations, and payment methods.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Keywords or question describing the store policy to look up.",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_support_ticket",
            "description": "Escalate an unresolved issue, complaint, damaged item claim, or request outside store policy to a human support specialist.",
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "string",
                        "description": "Customer ID if known (e.g., USR-501), otherwise 'GUEST'.",
                    },
                    "issue_description": {
                        "type": "string",
                        "description": "Clear summary of the customer's problem and relevant order details.",
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["low", "medium", "high"],
                        "description": "Urgency level: 'high' for damaged/lost items or angry customers, 'medium' for standard escalations, 'low' for minor inquiries.",
                    },
                },
                "required": ["issue_description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_support_ticket",
            "description": "Look up an existing support ticket by ticket ID (e.g., TKT-1001 or TKT-A1B2C3) to check its current status, priority, and details.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {
                        "type": "string",
                        "description": "Support ticket ID starting with TKT-, e.g. TKT-1001 or TKT-A1B2C3.",
                    }
                },
                "required": ["ticket_id"],
            },
        },
    },
]


def execute_tool(tool_name: str, raw_arguments: str) -> str:
    """Безопасно парсит JSON-аргументы от LLM, запускает инструмент, логирует выполнение и возвращает JSON-строку."""
    logger.info("Tool call started: name=%s raw_arguments=%s", tool_name, raw_arguments)

    tool_fn = TOOL_REGISTRY.get(tool_name)
    if not tool_fn:
        payload = {"status": "error", "message": f"Unknown tool: {tool_name}"}
        logger.warning("Tool call failed: name=%s status=error reason=unknown_tool", tool_name)
        return json.dumps(payload)

    try:
        args = json.loads(raw_arguments) if raw_arguments else {}
    except json.JSONDecodeError:
        payload = {"status": "error", "message": "Invalid JSON arguments provided by model."}
        logger.warning("Tool call failed: name=%s status=error reason=invalid_json", tool_name)
        return json.dumps(payload)

    if not isinstance(args, dict):
        payload = {"status": "error", "message": "Tool arguments must be a JSON object."}
        logger.warning("Tool call failed: name=%s status=error reason=non_dict_args", tool_name)
        return json.dumps(payload)

    try:
        result = tool_fn(**args)
    except TypeError as exc:
        payload = {"status": "error", "message": f"Invalid arguments for tool '{tool_name}': {exc}"}
        logger.warning("Tool call failed: name=%s status=error reason=type_error detail=%s", tool_name, exc)
        return json.dumps(payload)

    status = result.get("status", "unknown") if isinstance(result, dict) else "unknown"
    logger.info("Tool call finished: name=%s status=%s", tool_name, status)
    return json.dumps(result, ensure_ascii=False)