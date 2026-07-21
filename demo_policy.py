"""Exercise the policy middleware in isolation — no API keys, no tokens.

Proves the deterministic guardrail fires correctly by calling wrap_tool_call
directly with fake booking requests and a fake handler standing in for "the
booking would succeed".
"""

from __future__ import annotations

from types import SimpleNamespace

from langchain_core.messages import ToolMessage

from middleware import RedemptionPolicyMiddleware

mw = RedemptionPolicyMiddleware()


def fake_handler(_request) -> ToolMessage:
    return ToolMessage(content="✅ booking executed", tool_call_id="x", name="book_award")


def try_book(program, cabin, miles) -> None:
    request = SimpleNamespace(
        tool_call={"name": "book_award", "id": "x",
                   "args": {"program": program, "cabin": cabin, "miles": miles}}
    )
    result = mw.wrap_tool_call(request, fake_handler)
    print(f"  book {miles:>7,} {program:<9} {cabin:<9} -> {result.content}")


print("RedemptionPolicyMiddleware — deterministic gate (balances/ceilings in config.py)\n")
try_book("aeroplan", "business", 60_000)   # ok: within balance + ceiling
try_book("alaska", "business", 55_000)     # veto: balance is only 22k
try_book("united", "business", 120_000)    # veto: over the 90k business ceiling
try_book("delta", "business", 50_000)      # veto: unknown program
try_book("aeroplan", "economy", 30_000)    # ok
