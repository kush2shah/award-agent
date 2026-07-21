# award-agent

An experiment to see what LangChain does and how it works. 

## what I found

`create_agent` gives you the tool-calling loop basically for free — but the Anthropic SDK's
`tool_runner` does that too, so that part isn't special. The bits that actually
justified reaching for LangChain:

- **middleware.** I wrote a `wrap_tool_call` policy engine (`middleware.py`) that
  deterministically vetoes bad bookings — over-budget, not enough miles. The LLM
  can't talk its way past it. Nice clean seam; annoying to hand-roll.
- **human-in-the-loop + LangGraph checkpointing.** Booking pauses for my approval
  and *resumes across an HTTP round-trip* because LangGraph persists the whole run
  under a `thread_id`. That durable pause is the one thing I'd genuinely hate to
  rebuild myself.

## run it

```bash
python3.13 -m venv .venv && ./.venv/bin/pip install -r requirements.txt

./.venv/bin/python demo_policy.py            # the veto logic, no keys needed
./.venv/bin/python run.py "book 60000 aeroplan miles SFO-NRT business 2026-03-14"
./.venv/bin/uvicorn server:app --port 8000   # web ui — flip the 🔬 x-ray toggle
```

The x-ray toggle in the UI badges every element by who owns it (LangChain /
LangGraph / code) — easiest way to see the point above.

## keys

seats.aero key goes in `.env`.
Anthropic key auto-loads from another project. Both git-ignored.

Honest caveats: seats.aero is **cache-only**, so nothing here is live availability
— every result carries an `updated_at`, verify on the airline before trusting it.
And `book_award` is a mock — there's no real award-booking API, which is exactly
why it's the thing gated behind approval.

## files

`agent.py` wiring · `middleware.py` the veto · `tools.py` seats.aero + balances ·
`server.py` FastAPI · `index.html` the UI · `run.py` cli · `demo_policy.py` no-key demo
