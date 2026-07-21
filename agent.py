"""Assemble the agent: create_agent + policy middleware + human gate.

This is where the whole thread's argument becomes concrete — the two layers
below are the *only* reason to reach for LangChain here over a plain SDK loop.
"""

from __future__ import annotations

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langgraph.checkpoint.memory import InMemorySaver

from config import MODEL
from middleware import RedemptionPolicyMiddleware
from tools import book_award, get_points_balance, search_award_availability

SYSTEM_PROMPT = """You are an award-travel assistant.

Workflow:
1. Use search_award_availability to find CACHED award space. Every result has an
   `updated_at` age — mention it, and remind the user to verify on the airline.
2. Use get_points_balance to check the user actually has the miles.
3. Recommend the best option (fewest miles, direct if possible, enough seats).
4. If the user asks to book, call book_award with the exact program, route, date,
   miles, and cabin. Booking is gated by policy and human approval — that's expected.

Be concise. Never claim a seat is confirmed; seats.aero data is cached."""


def build_agent():
    return create_agent(
        model=MODEL,
        tools=[search_award_availability, get_points_balance, book_award],
        system_prompt=SYSTEM_PROMPT,
        middleware=[
            # Two layers gate book_award, and they fire at DIFFERENT points:
            #   HumanInTheLoopMiddleware interrupts when the model *proposes* the
            #   call; RedemptionPolicyMiddleware.wrap_tool_call runs when it
            #   *executes*. Net effect: the human approves intent, then the
            #   deterministic policy is the hard floor — it can still veto a
            #   human-approved booking that breaks balance/ceiling rules.
            RedemptionPolicyMiddleware(),
            HumanInTheLoopMiddleware(
                interrupt_on={
                    "book_award": {"allowed_decisions": ["approve", "edit", "reject"]}
                }
            ),
        ],
        checkpointer=InMemorySaver(),  # required for the human-in-the-loop pause/resume
    )
