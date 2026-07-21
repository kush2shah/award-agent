"""Drive the agent end-to-end against real APIs.

    python run.py "Find me business class SFO->Tokyo award space in March and book the best one"

Shows: real seats.aero cached search -> real Claude reasoning -> the human
approval gate pausing on book_award -> resume. If policy vetoes the booking,
the gate never even fires.
"""

from __future__ import annotations

import sys
import uuid

from langgraph.types import Command

from agent import build_agent
from config import ANTHROPIC_API_KEY, SEATS_AERO_API_KEY

DEFAULT_PROMPT = (
    "Find me business-class award space from SFO to Tokyo (NRT or HND) in March 2026 "
    "using Aeroplan or United, then book the best option for me."
)


def _text_of(content) -> str:
    """Pull human-readable text out of a message, skipping thinking/tool_use blocks."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        return " ".join(p for p in parts if p).strip()
    return ""


def _print_new_messages(messages, seen: int) -> int:
    for m in messages[seen:]:
        role = getattr(m, "type", "?")
        for tc in getattr(m, "tool_calls", None) or []:
            print(f"  🔧 {role} -> {tc['name']}({tc['args']})")
        text = _text_of(m.content)
        if text:
            print(f"  💬 {role}: {text}")
    return len(messages)


def main() -> None:
    if not ANTHROPIC_API_KEY:
        sys.exit("No ANTHROPIC_API_KEY (checked ./.env and ../aeo/.env).")
    if not SEATS_AERO_API_KEY:
        print("⚠️  SEATS_AERO_API_KEY not set — search will return an error result.\n"
              "   Add it to award-agent/.env (https://seats.aero/apikey), then re-run.\n")

    prompt = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PROMPT
    agent = build_agent()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}

    print(f"\n🧑 USER: {prompt}\n" + "─" * 70)
    result = agent.invoke({"messages": [{"role": "user", "content": prompt}]}, config=config)
    seen = _print_new_messages(result["messages"], 0)

    # Human-in-the-loop: agent paused before executing book_award.
    while result.get("__interrupt__"):
        intr = result["__interrupt__"][0].value
        print("─" * 70)
        for req in intr.get("action_requests", []):
            print(f"⏸️  APPROVAL NEEDED: {req['name']}({req['args']})")
        # Auto-approve for this demo. Swap to input() for interactive use, or
        # {"type": "reject", "message": "..."} to decline.
        decision = {"type": "approve"}
        print(f"✅ Auto-decision: {decision['type']}\n" + "─" * 70)
        result = agent.invoke(
            Command(resume={"decisions": [decision]}), config=config
        )
        seen = _print_new_messages(result["messages"], seen)

    print("─" * 70 + "\n✔ done")


if __name__ == "__main__":
    main()
