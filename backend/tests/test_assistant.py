"""'Ask your data' with a fake Claude client: no network, no API key needed."""

import json
from types import SimpleNamespace

import pytest

import anthropic
import httpx2

from app import assistant


def text(value):
    return SimpleNamespace(type="text", text=value)


def tool_call(name, args, call_id="call_1"):
    return SimpleNamespace(type="tool_use", id=call_id, name=name, input=args)


def reply(*blocks, stop_reason="end_turn"):
    return SimpleNamespace(content=list(blocks), stop_reason=stop_reason)


class FakeClient:
    """Plays back scripted responses and records every request."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **request):
        # Snapshot the messages: the caller keeps appending to the same list.
        self.requests.append({**request, "messages": list(request["messages"])})
        return self.responses.pop(0)

    def tool_results(self, request_index):
        return self.requests[request_index]["messages"][-1]["content"]


@pytest.fixture
def fake(monkeypatch):
    """Switch the assistant on with a fake client and a fresh rate limiter."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(assistant, "limiter", assistant.RateLimiter(3))
    holder = {}

    def install(*responses):
        holder["client"] = FakeClient(*responses)
        monkeypatch.setattr(assistant, "get_client", lambda: holder["client"])
        return holder["client"]

    return install


def test_status_is_off_without_a_key(anon_client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    assert anon_client.get("/assistant/status").json()["enabled"] is False


def test_ask_is_refused_when_switched_off(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    response = client.post("/assistant/ask", json={"question": "How much on food?"})

    assert response.status_code == 503


def test_ask_needs_login(anon_client, fake):
    fake(reply(text("hi")))

    assert anon_client.post("/assistant/ask", json={"question": "Hi"}).status_code == 401


def test_answer_uses_tools_over_your_own_data(client, make_expense, fake):
    make_expense(amount=40, category="Food", note="Tesco", expense_date="2026-11-03")
    make_expense(amount=25, category="Food", note="Lidl", expense_date="2026-11-20")
    make_expense(amount=60, category="Transport", note="Trainline", expense_date="2026-11-05")
    claude = fake(
        reply(tool_call("spending_summary",
                        {"start_date": "2026-11-01", "end_date": "2026-11-30", "category": "Food"}),
              stop_reason="tool_use"),
        reply(text("You spent £65.00 on food in November 2026.")),
    )

    response = client.post("/assistant/ask", json={"question": "How much did I spend on food in November?"})

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["answer"] == "You spent £65.00 on food in November 2026."
    assert [t["name"] for t in data["tools_used"]] == ["spending_summary"]
    result = claude.tool_results(1)[0]
    assert result["is_error"] is False
    summary = json.loads(result["content"])
    assert summary["total"] == "65.00" and summary["count"] == 2
    request = claude.requests[0]
    assert request["model"] == assistant.DEFAULT_MODEL
    assert all(tool["strict"] for tool in request["tools"])
    assert "GBP" in request["system"][1]["text"]


def test_tools_never_see_another_users_expenses(anon_client, register_and_login, fake):
    other = register_and_login("other@example.com")
    anon_client.post("/expenses", headers=other, json={"amount": 999, "category": "Food",
                                                       "note": "Secret dinner",
                                                       "expense_date": "2026-11-10"})
    me = register_and_login("me@example.com")
    claude = fake(
        reply(tool_call("find_expenses", {"text": "secret", "category": None, "start_date": None,
                                          "end_date": None, "min_amount": None,
                                          "sort": "largest", "limit": 25}),
              stop_reason="tool_use"),
        reply(text("I couldn't find that.")),
    )

    anon_client.post("/assistant/ask", headers=me, json={"question": "Find my secret dinner"})

    found = json.loads(claude.tool_results(1)[0]["content"])
    assert found == {"matched": 0, "expenses": []}


def test_find_expenses_filters_and_sorts(client, make_expense, fake):
    for amount, note in [(5, "Tesco Express"), (80, "Tesco Extra"), (30, "Aldi")]:
        make_expense(amount=amount, note=note)
    claude = fake(
        reply(tool_call("find_expenses", {"text": "tesco", "category": None, "start_date": None,
                                          "end_date": None, "min_amount": 1,
                                          "sort": "largest", "limit": 500}),
              stop_reason="tool_use"),
        reply(text("done")),
    )

    client.post("/assistant/ask", json={"question": "Biggest Tesco shops?"})

    found = json.loads(claude.tool_results(1)[0]["content"])
    assert found["matched"] == 2
    assert [e["note"] for e in found["expenses"]] == ["Tesco Extra", "Tesco Express"]


def test_parallel_tool_calls_are_answered_together(client, make_expense, fake):
    make_expense(amount=12)
    claude = fake(
        reply(tool_call("forecast_next_month", {}, "a"), tool_call("unusual_expenses", {}, "b"),
              stop_reason="tool_use"),
        reply(text("All good.")),
    )

    client.post("/assistant/ask", json={"question": "Anything to worry about?"})

    results = claude.tool_results(1)
    assert [r["tool_use_id"] for r in results] == ["a", "b"]
    assert all(r["is_error"] is False for r in results)


def test_bad_tool_input_goes_back_as_an_error(client, fake):
    claude = fake(
        reply(tool_call("budget_status", {"month": "December"}), stop_reason="tool_use"),
        reply(tool_call("made_up_tool", {}, "call_2"), stop_reason="tool_use"),
        reply(text("Sorry.")),
    )

    client.post("/assistant/ask", json={"question": "Budgets?"})

    first, second = claude.tool_results(1)[0], claude.tool_results(2)[0]
    assert first["is_error"] and "2026-12" in first["content"]
    assert second["is_error"] and "Unknown tool" in second["content"]


def test_tool_rounds_are_capped(client, fake):
    loop = [reply(tool_call("forecast_next_month", {}), stop_reason="tool_use")] * (
        assistant.MAX_TOOL_ROUNDS + 1
    )
    claude = fake(*loop)

    data = client.post("/assistant/ask", json={"question": "Keep going"}).json()

    assert "more lookups" in data["answer"]
    assert len(claude.requests) == assistant.MAX_TOOL_ROUNDS + 1


def test_refusal_gets_a_polite_answer(client, fake):
    fake(reply(stop_reason="refusal"))

    data = client.post("/assistant/ask", json={"question": "Something off-topic"}).json()

    assert "can't help" in data["answer"]


def test_history_is_sent_and_must_start_with_a_question(client, fake):
    claude = fake(reply(text("Same as before.")))
    history = [
        {"role": "assistant", "content": "Hello! Ask me anything."},
        {"role": "user", "content": "How much on food?"},
        {"role": "assistant", "content": "£65.00."},
    ]

    client.post("/assistant/ask", json={"question": "And last month?", "history": history})

    sent = claude.requests[0]["messages"]
    assert [m["role"] for m in sent] == ["user", "assistant", "user"]
    assert sent[-1]["content"] == "And last month?"


def test_rate_limit(client, fake):
    fake(*[reply(text("ok"))] * 4)

    codes = [client.post("/assistant/ask", json={"question": "Hi"}).status_code for _ in range(4)]

    assert codes == [200, 200, 200, 429]


def test_rate_limit_is_per_user():
    limiter = assistant.RateLimiter(1)

    assert limiter.check(1) is None
    assert limiter.check(2) is None
    assert limiter.check(1) > 0


def test_question_length_is_limited(client, fake):
    fake(reply(text("ok")))

    assert client.post("/assistant/ask", json={"question": "x" * 501}).status_code == 422


def test_api_errors_become_a_clear_message(client, fake):
    claude = fake()

    def connection_fails(**request):
        raise anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.invalid"))

    claude.beta.messages.create = connection_fails

    response = client.post("/assistant/ask", json={"question": "Hi"})

    assert response.status_code == 503
    assert "couldn't be reached" in response.json()["detail"]
