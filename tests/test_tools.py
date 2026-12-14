import io
import json
import urllib.error
from unittest.mock import patch

import src.tools as tools
from src.agent import SupportAgent


class DummyResponse:
    def __init__(self, payload: dict):
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False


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
        priority="urgent",
    )
    assert result["status"] == "error"
    assert result["error_type"] == "validation_error"


def test_get_support_ticket_found_and_normalized(tmp_path, monkeypatch):
    temp_tickets_file = tmp_path / "tickets.json"
    temp_tickets_file.write_text(
        json.dumps(
            [
                {
                    "ticket_id": "TKT-40CD14",
                    "user_id": "GUEST",
                    "issue_description": "Headphones from order ORD-1002 arrived broken.",
                    "priority": "high",
                    "status": "open",
                    "created_at": "2026-11-29T15:12:51.210189",
                }
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(tools, "TICKETS_FILE", temp_tickets_file)

    result = tools.get_support_ticket("  tkt-40cd14 ")
    assert result["status"] == "success"
    assert result["ticket"]["ticket_id"] == "TKT-40CD14"
    assert result["ticket"]["priority"] == "high"


def test_get_support_ticket_not_found_and_invalid(tmp_path, monkeypatch):
    temp_tickets_file = tmp_path / "tickets.json"
    temp_tickets_file.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(tools, "TICKETS_FILE", temp_tickets_file)

    missing = tools.get_support_ticket("TKT-9999")
    assert missing["status"] == "not_found"

    invalid = tools.get_support_ticket("BAD-ID")
    assert invalid["status"] == "error"
    assert invalid["error_type"] == "validation_error"


def test_execute_tool_unknown_and_bad_json():
    unknown_res = json.loads(tools.execute_tool("non_existent_tool", "{}"))
    assert unknown_res["status"] == "error"

    bad_json_res = json.loads(tools.execute_tool("get_order_status", "{bad_json"))
    assert bad_json_res["status"] == "error"


def test_agent_tool_calling_loop_mocked(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    first_response = DummyResponse(
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": None,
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
                }
            ]
        }
    )

    second_response = DummyResponse(
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "Order ORD-1001 is shipped with tracking TRK-98451203.",
                    }
                }
            ]
        }
    )

    with patch("urllib.request.urlopen", side_effect=[first_response, second_response]) as mock_urlopen:
        agent = SupportAgent(model="gpt-5.6-luna")
        answer = agent.ask("Where is ORD-1001?")

        assert "ORD-1001" in answer
        assert "TRK-98451203" in answer
        assert mock_urlopen.call_count == 2


def test_agent_retries_transient_http_error(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr("time.sleep", lambda _sec: None)

    http_503 = urllib.error.HTTPError(
        url="https://openrouter.ai/api/v1/chat/completions",
        code=503,
        msg="Service Unavailable",
        hdrs=None,
        fp=io.BytesIO(b'{"error":"temporary outage"}'),
    )
    ok_response = DummyResponse(
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "Service recovered.",
                    }
                }
            ]
        }
    )

    with patch("urllib.request.urlopen", side_effect=[http_503, ok_response]) as mock_urlopen:
        agent = SupportAgent(model="gpt-5.6-luna")
        answer = agent.ask("Hello")

        assert answer == "Service recovered."
        assert mock_urlopen.call_count == 2


def test_agent_multi_turn_chat_and_reset_history(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    first_turn = DummyResponse(
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "Order ORD-1001 is currently shipped.",
                    }
                }
            ]
        }
    )
    second_turn = DummyResponse(
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "Its tracking number is TRK-98451203.",
                    }
                }
            ]
        }
    )

    with patch("urllib.request.urlopen", side_effect=[first_turn, second_turn]):
        agent = SupportAgent(model="gpt-5.6-luna")
        reply1 = agent.chat("Check order ORD-1001")
        reply2 = agent.chat("What is the tracking number?")

        assert "ORD-1001" in reply1
        assert "TRK-98451203" in reply2
        assert len(agent.history) == 5

        agent.reset_history()
        assert len(agent.history) == 1
        assert agent.history[0]["role"] == "system"


def test_agent_max_iterations_fallback(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    always_tool_call = DummyResponse(
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_loop",
                                "type": "function",
                                "function": {
                                    "name": "get_order_status",
                                    "arguments": '{"order_id": "ORD-1001"}',
                                },
                            }
                        ],
                    }
                }
            ]
        }
    )

    with patch("urllib.request.urlopen", return_value=always_tool_call) as mock_urlopen:
        agent = SupportAgent(model="gpt-5.6-luna", max_iterations=2)
        reply = agent.ask("Keep checking ORD-1001")

        assert "processing limit" in reply.lower()
        assert mock_urlopen.call_count == 2