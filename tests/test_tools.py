import json
from unittest.mock import MagicMock, patch
import pytest

import src.tools as tools
from src.agent import SupportAgent


def test_get_order_status_valid():
    result = tools.get_order_status("ORD-1001")
    assert result["status"] == "success"
    assert result["order"]["order_id"] == "ORD-1001"
    assert result["order"]["status"] == "shipped"
    assert result["order"]["tracking_number"] == "TRK-98451203"


def test_get_order_status_case_insensitive_normalization():
    result = tools.get_order_status("  ord-1002 ")
    assert result["status"] == "success"
    assert result["order"]["order_id"] == "ORD-1002"


def test_get_order_status_not_found():
    result = tools.get_order_status("ORD-9999")
    assert result["status"] == "not_found"
    assert "ORD-9999" in result["message"]


def test_get_order_status_invalid_format():
    result = tools.get_order_status("INVALID-123")
    assert result["status"] == "error"
    assert result["error_type"] == "validation_error"


def test_search_faq_returns_policy():
    result = tools.search_faq("return policy opened electronics")
    assert result["status"] == "success"
    assert len(result["matches"]) >= 1
    assert result["matches"][0]["id"] == "FAQ-01"


def test_search_faq_no_matches():
    result = tools.search_faq("quantum teleportation flux")
    assert result["status"] == "no_matches"


def test_create_support_ticket_persists_to_json(tmp_path, monkeypatch):
    temp_tickets_file = tmp_path / "tickets.json"
    monkeypatch.setattr(tools, "TICKETS_FILE", temp_tickets_file)

    result = tools.create_support_ticket(
        issue_description="Laptop screen arrived cracked in box",
        user_id="USR-501",
        priority="high",
    )

    assert result["status"] == "created"
    ticket = result["ticket"]
    assert ticket["ticket_id"].startswith("TKT-")
    assert ticket["priority"] == "high"
    assert ticket["status"] == "open"

    saved_tickets = json.loads(temp_tickets_file.read_text(encoding="utf-8"))
    assert len(saved_tickets) == 1
    assert saved_tickets[0]["ticket_id"] == ticket["ticket_id"]


def test_create_support_ticket_validation_error():
    result = tools.create_support_ticket(
        issue_description="short",
        priority="urgent",  # недопустимый приоритет (разрешены low/medium/high)
    )
    assert result["status"] == "error"
    assert result["error_type"] == "validation_error"


def test_execute_tool_unknown_and_bad_json():
    unknown_res = json.loads(tools.execute_tool("non_existent_tool", "{}"))
    assert unknown_res["status"] == "error"

    bad_json_res = json.loads(tools.execute_tool("get_order_status", "{bad_json"))
    assert bad_json_res["status"] == "error"


def test_agent_tool_calling_loop_mocked(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    # Шаг 1: LLM запрашивает вызов get_order_status("ORD-1001")
    mock_tool_call = MagicMock()
    mock_tool_call.id = "call_123"
    mock_tool_call.function.name = "get_order_status"
    mock_tool_call.function.arguments = '{"order_id": "ORD-1001"}'

    first_msg = MagicMock()
    first_msg.tool_calls = [mock_tool_call]
    first_msg.model_dump.return_value = {
        "role": "assistant",
        "tool_calls": [
            {
                "id": "call_123",
                "type": "function",
                "function": {
                    "name": "get_order_status",
                    "arguments": '{"order_id": "ORD-1001"}',
                },
            }
        ],
    }

    # Шаг 2: LLM возвращает финальный ответ на основе данных инструмента
    second_msg = MagicMock()
    second_msg.tool_calls = None
    second_msg.content = "Order ORD-1001 is shipped with tracking TRK-98451203."
    second_msg.model_dump.return_value = {
        "role": "assistant",
        "content": second_msg.content,
    }

    first_choice = MagicMock()
    first_choice.message = first_msg
    second_choice = MagicMock()
    second_choice.message = second_msg

    with patch("src.agent.OpenAI") as mock_openai_cls:
        mock_client = mock_openai_cls.return_value
        mock_client.chat.completions.create.side_effect = [
            MagicMock(choices=[first_choice]),
            MagicMock(choices=[second_choice]),
        ]

        agent = SupportAgent(model="gpt-5.6-luna")
        answer = agent.ask("Where is ORD-1001?")

        assert "ORD-1001" in answer
        assert "TRK-98451203" in answer
        assert mock_client.chat.completions.create.call_count == 2