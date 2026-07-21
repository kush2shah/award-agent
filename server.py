"""FastAPI wrapper around the agent, with a real interrupt/resume HTTP flow.

    ./.venv/bin/uvicorn server:app --port 8000   (or: python server.py)

One global agent shares a LangGraph checkpointer across requests, keyed by
thread_id, so the human-approval pause survives the round-trip to the browser.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from langgraph.types import Command
from pydantic import BaseModel

from agent import build_agent
from config import ANTHROPIC_API_KEY, SEATS_AERO_API_KEY

app = FastAPI(title="Award Agent")
AGENT = build_agent()
_HERE = Path(__file__).parent


def _text_of(content) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return " ".join(
            b.get("text", "") for b in content
            if isinstance(b, dict) and b.get("type") == "text"
        ).strip()
    return ""


def _serialize(result: dict) -> dict:
    """Turn agent state into a flat event list + optional pending approval."""
    events = []
    for m in result.get("messages", []):
        kind = getattr(m, "type", "?")
        if kind == "human":
            if t := _text_of(m.content):
                events.append({"kind": "user", "text": t})
        elif kind == "ai":
            if t := _text_of(m.content):
                events.append({"kind": "assistant", "text": t})
            for tc in getattr(m, "tool_calls", None) or []:
                events.append({"kind": "tool_call", "name": tc["name"], "args": tc["args"]})
        elif kind == "tool":
            text = m.content if isinstance(m.content, str) else str(m.content)
            status = "veto" if "POLICY VETO" in text else "hold" if "HOLD PLACED" in text else "ok"
            events.append({"kind": "tool_result", "name": getattr(m, "name", ""),
                           "text": text, "status": status})

    interrupt = None
    if intr := result.get("__interrupt__"):
        v = intr[0].value
        req = v["action_requests"][0]
        cfgs = {c["action_name"]: c for c in v.get("review_configs", [])}
        interrupt = {
            "name": req["name"],
            "args": req["args"],
            "allowed_decisions": cfgs.get(req["name"], {}).get(
                "allowed_decisions", ["approve", "reject"]),
        }
    return {"events": events, "interrupt": interrupt}


class ChatIn(BaseModel):
    message: str
    thread_id: str


class DecisionIn(BaseModel):
    thread_id: str
    decision: dict  # {"type":"approve"} | {"type":"reject","message":..} | {"type":"edit","edited_action":..}


@app.get("/")
def index():
    return FileResponse(_HERE / "index.html")


@app.get("/api/status")
def status():
    return {"anthropic": bool(ANTHROPIC_API_KEY), "seats_aero": bool(SEATS_AERO_API_KEY)}


@app.post("/api/chat")
def chat(body: ChatIn):
    cfg = {"configurable": {"thread_id": body.thread_id}}
    result = AGENT.invoke({"messages": [{"role": "user", "content": body.message}]}, config=cfg)
    return _serialize(result)


@app.post("/api/decision")
def decision(body: DecisionIn):
    cfg = {"configurable": {"thread_id": body.thread_id}}
    result = AGENT.invoke(Command(resume={"decisions": [body.decision]}), config=cfg)
    return _serialize(result)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
