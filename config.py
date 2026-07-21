"""Config + secret loading.

Loads this project's .env, then falls back to the existing aeo/.env for the
Anthropic key so we don't duplicate the secret into a second file.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

_HERE = Path(__file__).parent
load_dotenv(_HERE / ".env")

# Fall back to the Anthropic key already living in ../aeo/.env
if not os.getenv("ANTHROPIC_API_KEY"):
    load_dotenv(_HERE.parent / "aeo" / ".env", override=False)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
SEATS_AERO_API_KEY = os.getenv("SEATS_AERO_API_KEY")
MODEL = os.getenv("AWARD_MODEL", "anthropic:claude-sonnet-5")

SEATS_AERO_BASE = "https://seats.aero/partnerapi"

# --- Your loyalty balances (no API exists for these; edit to match reality) ---
# Keys are seats.aero `Source` values so the balance check matches real data.
BALANCES: dict[str, int] = {
    "aeroplan": 95_000,
    "united": 140_000,
    "alaska": 22_000,
    "american": 60_000,
}

# --- Redemption policy: max miles you'll spend one-way, per cabin ---
# seats.aero returns no cash price, so we gate on a mileage ceiling, not cpp.
MILEAGE_CEILING: dict[str, int] = {
    "economy": 40_000,
    "premium_economy": 60_000,
    "business": 90_000,
    "first": 130_000,
}
