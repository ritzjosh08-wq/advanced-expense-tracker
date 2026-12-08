""""Ask your data": answers questions about your spending with Claude and tool calling.

Claude never sees the database or writes SQL. It can only call the read-only tools below,
each a thin wrapper around an existing crud / analytics function, and every tool is bound
to the logged-in user's id on the server, so a question can only ever reach that user's
own expenses. The loop is capped at a few rounds of tool calls per question.

The feature is switched on by setting ANTHROPIC_API_KEY on the API (ASSISTANT_MODEL and
ASSISTANT_HOURLY_LIMIT are optional). Without a key, /assistant/status reports it as off.
"""

import json
import os
import threading
import time
from collections import defaultdict, deque
from datetime import date
from decimal import Decimal
from functools import lru_cache
from typing import Any

import anthropic
from sqlalchemy.orm import Session

from app import crud
from app.analytics import anomalies, forecasting
from app.currencies import format_money
from app.models import User

DEFAULT_MODEL = "claude-opus-5-5"
MAX_TOOL_ROUNDS = 6
MAX_TOKENS = 4000
MAX_RESULTS = 25
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AssistantUnavailable(Exception):
    """The assistant is switched off, or the model could not be reached."""


# ---------- Configuration ----------


def model() -> str:
    return os.getenv("ASSISTANT_MODEL") or DEFAULT_MODEL


def enabled() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY"))


@lru_cache(maxsize=1)
def _client() -> anthropic.Anthropic:
    return anthropic.Anthropic(max_retries=1, timeout=60.0)  # a stuck call fails in ~2 min, not 3


def get_client() -> anthropic.Anthropic:
    """The API client; replaced in tests so no request ever leaves the machine."""
    if not enabled():
        raise AssistantUnavailable("The assistant is not switched on for this site.")
    return _client()


# ---------- Rate limit: questions per user per hour (in memory, per API process) ----------


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float = 3600):
        self.limit = limit
        self.window = window_seconds
        self._calls: dict[int, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, user_id: int) -> float | None:
        """Record a call and return None, or return the seconds to wait if over the limit."""
        now = time.monotonic()
        with self._lock:
            calls = self._calls[user_id]
            while calls and now - calls[0] >= self.window:
                calls.popleft()
            if len(calls) >= self.limit:
                return self.window - (now - calls[0])
            calls.append(now)
            return None


limiter = RateLimiter(int(os.getenv("ASSISTANT_HOURLY_LIMIT") or 20))


# ---------- Tools ----------

_DATE = {"type": ["string", "null"], "description": "YYYY-MM-DD, or null for no limit"}
_CATEGORY = {"type": ["string", "null"], "description": "Category name, e.g. Food, or null for all"}


def _schema(properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


TOOLS = [
    {
        "name": "spending_summary",
        "description": "Total, number and average of expenses, and totals per category, for an "
                       "optional date range and category. Use for 'how much did I spend on X'.",
        "input_schema": _schema({"start_date": _DATE, "end_date": _DATE, "category": _CATEGORY}),
    },
    {
        "name": "monthly_totals",
        "description": "Total spending per calendar month (YYYY-MM), oldest first, optionally "
                       "for one category and a date range. Use for trends and comparisons.",
        "input_schema": _schema({"start_date": _DATE, "end_date": _DATE, "category": _CATEGORY}),
    },
    {
        "name": "find_expenses",
        "description": "Individual expenses matching filters: text in the note (e.g. a shop "
                       "name), category, dates, minimum amount. Sorted newest or largest first; "
                       f"at most {MAX_RESULTS} are returned along with how many matched.",
        "input_schema": _schema({
            "text": {"type": ["string", "null"], "description": "Words to find in the note"},
            "category": _CATEGORY,
            "start_date": _DATE,
            "end_date": _DATE,
            "min_amount": {"type": ["number", "null"], "description": "In the base currency"},
            "sort": {"type": "string", "enum": ["newest", "largest"]},
            "limit": {"type": "integer", "description": f"1 to {MAX_RESULTS}"},
        }),
    },
    {
        "name": "budget_status",
        "description": "Each monthly budget for a month (YYYY-MM): limit, spent, remaining and "
                       "status (ok, close to the limit, over).",
        "input_schema": _schema({"month": {"type": ["string", "null"],
                                           "description": "YYYY-MM, or null for this month"}}),
    },
    {
        "name": "forecast_next_month",
        "description": "Predicted spending for next month with 80% and 95% ranges, the model "
                       "used, and how it scored in a backtest.",
        "input_schema": _schema({}),
    },
    {
        "name": "unusual_expenses",
        "description": "Expenses that are unusually large for their category, with reasons.",
        "input_schema": _schema({}),
    },
]
for tool in TOOLS:
    tool["strict"] = True


class ToolError(ValueError):
    """A tool was called with input it cannot use; the message goes back to Claude."""


def _date(value: str | None, field: str) -> date | None:
    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ToolError(f"{field} must be a date like 2026-12-08, not {value!r}.") from None


def _filters(args: dict) -> dict:
    return {
        "category": args.get("category"),
        "start_date": _date(args.get("start_date"), "start_date"),
        "end_date": _date(args.get("end_date"), "end_date"),
    }


def _plain(value: Any) -> Any:
    """Decimals and dates as strings, so results are exact JSON."""
    if isinstance(value, Decimal | date):
        return str(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def _spending_summary(db: Session, user: User, args: dict) -> dict:
    filters = _filters(args)
    return {
        **crud.get_summary(db, user.id, **filters),
        "by_category": crud.get_totals_by_category(db, user.id, **filters),
    }


def _monthly_totals(db: Session, user: User, args: dict) -> dict:
    return {"months": crud.get_monthly_totals(db, user.id, **_filters(args))}


def _find_expenses(db: Session, user: User, args: dict) -> dict:
    expenses = crud.list_expenses(db, user.id, **_filters(args))
    if args.get("text"):
        words = args["text"].lower().split()
        expenses = [e for e in expenses if all(w in (e.note or "").lower() for w in words)]
    if args.get("min_amount") is not None:
        expenses = [e for e in expenses if e.amount >= Decimal(str(args["min_amount"]))]
    if args.get("sort") == "largest":
        expenses.sort(key=lambda e: e.amount, reverse=True)
    else:
        expenses.sort(key=lambda e: (e.expense_date, e.id), reverse=True)
    limit = max(1, min(int(args.get("limit") or 10), MAX_RESULTS))
    return {
        "matched": len(expenses),
        "expenses": [
            {
                "date": e.expense_date,
                "category": e.category.name,
                "note": e.note,
                "amount": e.amount,
                **({"paid": f"{e.original_amount} {e.currency}"}
                   if e.currency != user.base_currency else {}),
            }
            for e in expenses[:limit]
        ],
    }


def _budget_status(db: Session, user: User, args: dict) -> dict:
    month = args.get("month") or date.today().strftime("%Y-%m")
    try:
        crud.month_bounds(month)
    except ValueError:
        raise ToolError(f"month must look like 2026-12, not {month!r}.") from None
    return crud.get_budget_report(db, user.id, month)


def _forecast(db: Session, user: User, args: dict) -> dict:
    result = forecasting.forecast(crud.get_monthly_totals(db, user.id), date.today())
    result.pop("history", None)
    return result


def _unusual(db: Session, user: User, args: dict) -> dict:
    expenses = {e.id: e for e in crud.list_expenses(db, user.id)}
    found = anomalies.find([
        anomalies.Item(e.id, e.category.name, e.amount, e.note, e.currency, user.base_currency)
        for e in expenses.values()
    ])
    return {
        "unusual": [
            {"date": expenses[f.expense_id].expense_date, "note": expenses[f.expense_id].note,
             "category": expenses[f.expense_id].category.name,
             "amount": expenses[f.expense_id].amount, "usually": f.typical, "reasons": f.reasons}
            for f in found[:10]
        ]
    }


HANDLERS = {
    "spending_summary": _spending_summary,
    "monthly_totals": _monthly_totals,
    "find_expenses": _find_expenses,
    "budget_status": _budget_status,
    "forecast_next_month": _forecast,
    "unusual_expenses": _unusual,
}


def run_tool(db: Session, user: User, name: str, args: dict) -> tuple[str, bool]:
    """(JSON result, is_error). The user always comes from the session, never from Claude."""
    handler = HANDLERS.get(name)
    if handler is None:
        return f"Unknown tool {name!r}.", True
    try:
        return json.dumps(_plain(handler(db, user, args or {}))), False
    except ToolError as error:
        return str(error), True


# ---------- The conversation ----------

SYSTEM = """You answer questions about one person's own expenses in a personal expense \
tracker. Use the tools to look up the figures; never guess or invent numbers. If the \
tools can't answer a question (for example, it is not about their spending), say so \
briefly.

Amounts from the tools are already in the person's base currency unless marked "paid". \
Reply in plain, friendly sentences, short paragraphs or a short list, with amounts \
formatted like the examples in the request. Mention the date range you used. Don't give \
investment or financial advice beyond noticing patterns in their own spending."""


def _system(user: User) -> list[dict]:
    today = date.today()
    return [
        {"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}},
        {
            "type": "text",
            "text": f"Today is {today:%A %d %B %Y}. Base currency: {user.base_currency} "
                    f"(format amounts like {format_money(Decimal('1234.5'), user.base_currency)}).",
        },
    ]


def _text(content) -> str:
    return "\n\n".join(b.text for b in content if b.type == "text").strip()


def ask(db: Session, user: User, question: str, history: list[dict]) -> dict:
    """Answer one question; `history` is the earlier turns as plain text."""
    client = get_client()
    messages: list[dict] = [{"role": t["role"], "content": t["content"]} for t in history]
    messages.append({"role": "user", "content": question})
    used: list[dict] = []

    for _ in range(MAX_TOOL_ROUNDS + 1):
        try:
            response = client.beta.messages.create(
                model=model(),
                max_tokens=MAX_TOKENS,
                system=_system(user),
                tools=TOOLS,
                messages=messages,
                output_config={"effort": "low"},  # short factual answers; keeps replies quick
                betas=[FALLBACK_BETA],
                fallbacks="default",  # another model answers if this one declines
            )
        except anthropic.RateLimitError:
            raise AssistantUnavailable("The assistant is busy. Try again in a minute.") from None
        except anthropic.AuthenticationError:
            raise AssistantUnavailable("The assistant's API key was not accepted.") from None
        except (anthropic.APIStatusError, anthropic.APIConnectionError):
            raise AssistantUnavailable("The assistant couldn't be reached. Try again.") from None

        if response.stop_reason == "refusal":
            return {"answer": "Sorry, I can't help with that one. Try asking about your "
                              "spending, budgets or forecast.", "tools_used": used}
        if response.stop_reason != "tool_use":
            answer = _text(response.content) or "I couldn't find an answer to that."
            return {"answer": answer, "tools_used": used}

        # Keep the whole turn (thinking and tool calls) and answer every tool call at once.
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            content, is_error = run_tool(db, user, block.name, block.input)
            used.append({"name": block.name, "input": block.input})
            results.append({"type": "tool_result", "tool_use_id": block.id,
                            "content": content, "is_error": is_error})
        messages.append({"role": "user", "content": results})

    return {"answer": "That needed more lookups than I'm allowed for one question. "
                      "Try asking something narrower.", "tools_used": used}
