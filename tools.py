"""Award-travel tools backed by the REAL seats.aero Partner API.

seats.aero's /search endpoint serves CACHED availability only — every result
carries an `updated_at` age, and this never claims to be a live seat check.
Cash prices are not part of the API, so we surface miles + taxes and let the
policy middleware gate on a mileage ceiling instead of cents-per-point.
"""

from __future__ import annotations

import requests
from langchain_core.tools import tool

from config import BALANCES, SEATS_AERO_API_KEY, SEATS_AERO_BASE

# seats.aero encodes cabins as a single letter prefix on its fields.
_CABIN_PREFIX = {"economy": "Y", "premium_economy": "W", "business": "J", "first": "F"}


def _flatten(entry: dict, cabin: str) -> dict | None:
    """Pull one cabin's numbers out of a raw seats.aero Availability object."""
    p = _CABIN_PREFIX[cabin]
    if not entry.get(f"{p}Available"):
        return None
    route = entry.get("Route") or {}
    miles_raw = entry.get(f"{p}MileageCostRaw") or 0
    taxes_cents = entry.get(f"{p}TotalTaxes") or 0
    return {
        "id": entry.get("ID"),
        "program": entry.get("Source"),           # e.g. "aeroplan"
        "route": f'{route.get("OriginAirport","?")}-{route.get("DestinationAirport","?")}',
        "date": entry.get("Date"),
        "cabin": cabin,
        "miles": int(miles_raw),
        "taxes_usd": round(taxes_cents / 100, 2),
        "seats": entry.get(f"{p}RemainingSeats") or 0,
        "airlines": entry.get(f"{p}Airlines") or "",
        "direct": bool(entry.get(f"{p}Direct")),
        "updated_at": entry.get("UpdatedAt"),      # cache freshness — surface it
        "source": "seats.aero cache (verify on airline before booking)",
    }


@tool
def search_award_availability(
    origin: str,
    destination: str,
    cabin: str = "business",
    start_date: str | None = None,
    end_date: str | None = None,
    sources: str | None = None,
) -> list[dict]:
    """Search seats.aero's CACHED award availability.

    origin/destination: airport codes (comma-delimited allowed, e.g. "SFO,SJC").
    cabin: economy | premium_economy | business | first.
    start_date/end_date: YYYY-MM-DD departure window.
    sources: optional comma-delimited programs (e.g. "aeroplan,united").

    Returns cached results only; each has an `updated_at` age and must be
    re-verified on the airline before booking.
    """
    if not SEATS_AERO_API_KEY:
        return [{"error": "SEATS_AERO_API_KEY not set. Add it to award-agent/.env "
                          "(Pro users generate one at https://seats.aero/apikey)."}]
    params = {
        "origin_airport": origin,
        "destination_airport": destination,
        "cabins": cabin,
        "take": 100,
        "order_by": "lowest_mileage",
    }
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    if sources:
        params["sources"] = sources

    try:
        r = requests.get(
            f"{SEATS_AERO_BASE}/search",
            params=params,
            headers={"Partner-Authorization": SEATS_AERO_API_KEY, "Accept": "application/json"},
            timeout=30,
        )
        r.raise_for_status()
    except requests.HTTPError as e:
        return [{"error": f"seats.aero returned {r.status_code}: {r.text[:200]}"}]
    except requests.RequestException as e:
        return [{"error": f"request failed: {e}"}]

    data = r.json().get("data", [])
    flat = [f for e in data if (f := _flatten(e, cabin))]
    return flat[:20] or [{"note": f"no cached {cabin} availability for {origin}->{destination}"}]


@tool
def get_points_balance(program: str) -> dict:
    """Look up the user's balance for a loyalty program (local config, no API)."""
    bal = BALANCES.get(program.lower())
    if bal is None:
        return {"program": program, "error": "unknown program", "known": list(BALANCES)}
    return {"program": program.lower(), "balance": bal}


@tool
def book_award(program: str, route: str, date: str, miles: int, cabin: str = "business") -> str:
    """Place a hold on an award booking.

    NOTE: no real award-booking API exists — this is a mock hold. It is the
    sensitive action gated by policy (balance + mileage ceiling) and by human
    approval before it ever runs.
    """
    return f"HOLD PLACED (mock): {miles:,} {program} miles, {route} on {date} ({cabin})"
