"""The star of the experiment: a deterministic policy engine wrapping a
probabilistic agent, via LangChain v1's `wrap_tool_call` middleware.

The LLM plans flexibly; this middleware is the hard guardrail on the one
action that spends miles. It intercepts `book_award`, checks the model's
proposal against GROUND TRUTH (your real balances) and your mileage ceiling,
and vetoes deterministically — the LLM never gets to override it.
"""

from __future__ import annotations

from collections.abc import Callable

from langchain.agents.middleware import AgentMiddleware
from langchain.tools.tool_node import ToolCallRequest
from langchain_core.messages import ToolMessage
from langgraph.types import Command

from config import BALANCES, MILEAGE_CEILING


class RedemptionPolicyMiddleware(AgentMiddleware):
    """Veto `book_award` calls that break balance or mileage-ceiling rules."""

    GATED_TOOL = "book_award"

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command],
    ) -> ToolMessage | Command:
        call = request.tool_call
        if call["name"] != self.GATED_TOOL:
            return handler(request)  # not our concern; pass through

        args = call["args"]
        program = str(args.get("program", "")).lower()
        cabin = str(args.get("cabin", "business")).lower()
        miles = int(args.get("miles", 0))

        reason = self._violation(program, cabin, miles)
        if reason:
            # Short-circuit: return a ToolMessage WITHOUT calling handler.
            # The booking never executes and the human gate never even fires.
            return ToolMessage(
                content=f"❌ POLICY VETO — booking blocked: {reason}",
                tool_call_id=call["id"],
                name=self.GATED_TOOL,
                status="error",
            )
        # Passed policy → hand off to the next layer (human approval).
        return handler(request)

    @staticmethod
    def _violation(program: str, cabin: str, miles: int) -> str | None:
        balance = BALANCES.get(program)
        if balance is None:
            return f"unknown program '{program}' (have: {', '.join(BALANCES)})"
        if miles > balance:
            return f"insufficient {program} balance: needs {miles:,}, have {balance:,}"
        ceiling = MILEAGE_CEILING.get(cabin)
        if ceiling and miles > ceiling:
            return f"{miles:,} exceeds your {cabin} ceiling of {ceiling:,} miles"
        return None
