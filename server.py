#!/usr/bin/env python3
"""Mavendex Connector — an MCP server for Maven Dex Corps.

Tools:
  - corp_directory : the Maven Dex Corps units (books with canonical prices, apps)
  - ask_kearney    : keyword search over the local listings (listings.json)
  - open_now       : listings open right now in America/Chicago
  - midway_spin    : one random listing, with its current offer if it has one
  - todays_board   : every listing running an offer or event today

Transport: stdio (MCP). Run:
    python3 server.py

Requires the `mcp` package (see requirements.txt). The tool logic lives in
plain functions below so it can be imported and tested without the package;
when `mcp` is missing the functions still import, and running the file
prints the install hint instead of serving.
"""

import json
import random
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
LISTINGS_PATH = HERE / "listings.json"
CHICAGO = ZoneInfo("America/Chicago")
DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

# --------------------------------------------------------------------------
# Maven Dex Corps directory — canonical facts and prices (house sales kit).
# --------------------------------------------------------------------------

CORP_DIRECTORY = {
    "corp": "Maven Dex Corps",
    "founder": "David Klingelhoefer — Mavendex",
    "home_base": "Kearney, Nebraska",
    "books": [
        {
            "title": "FOAK",
            "prices": {"kindle": "$5.99", "paperback": "$13.99"},
        },
        {
            "title": "The Five Lexicons",
            "prices": {
                "pdf": "$14.99",
                "kindle": "$9.99",
                "paperback": "$27.99–29.99",
            },
        },
        {
            "title": "Grimoire of Magickq",
            "prices": None,
        },
        {
            "title": "The Seven Ghouls",
            "prices": {"kindle": "$4.99", "paperback": "$14.99"},
        },
        {
            "title": "The Collection",
            "prices": {"price": "$49.99"},
        },
        {
            "title": "The Library",
            "prices": {"price": "$79.99"},
        },
        {
            "title": "Golden Books",
            "prices": {"price": "$0.99"},
            "note": "99 cents — the vision price, set by David's word alone.",
        },
    ],
    "apps": [
        {
            "name": "Felon Luv",
            "what": "Matchmaking by personality, not looks. No background checks, strictly 18+.",
            "url": "https://thefelonluv.com",
        },
        {
            "name": "Handy Hands",
            "what": "Flat-rate handyman sessions.",
            "price": "$75/session",
            "phone": "(308) 528-2563",
            "url": "https://mavendex-handy-pair.base44.app",
        },
        {
            "name": "Fairy Wisp",
            "what": "Color and tone by true octave transposition, Chakra default.",
            "url": "https://fairy-wisp.base44.app",
        },
        {
            "name": "Walkabout",
            "what": "Carries Muse to David's laptop and phone.",
            "url": "https://walkabout-muse-link.base44.app",
        },
        {
            "name": "The Shop (Maven Dex Shop Vault)",
            "what": "The Corps shop vault.",
            "url": "https://maven-shop-vault.base44.app",
        },
    ],
}


# --------------------------------------------------------------------------
# Listings helpers
# --------------------------------------------------------------------------

def load_listings():
    with LISTINGS_PATH.open(encoding="utf-8") as fh:
        return json.load(fh)


def _now_chicago():
    return datetime.now(CHICAGO)


def _parse_hhmm(value):
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def is_open(listing, when=None):
    """Return (open_bool, note). Hours of null mean no set hours
    (online / by appointment) and count as open."""
    when = when or _now_chicago()
    hours = listing.get("hours")
    if hours is None:
        return True, listing.get("hours_note") or "No set hours — online or by appointment."
    today = hours.get(DAY_KEYS[when.weekday()])
    if not today:
        return False, listing.get("hours_note") or "Closed today."
    start, end = _parse_hhmm(today[0]), _parse_hhmm(today[1])
    current = when.hour * 60 + when.minute
    if start <= current < end:
        return True, "Open now — %s to %s." % (today[0], today[1])
    return False, "Closed now — today's hours are %s to %s." % (today[0], today[1])


def public_listing(listing, when=None):
    open_bool, note = is_open(listing, when)
    return {
        "id": listing["id"],
        "name": listing["name"],
        "category": listing["category"],
        "description": listing["description"],
        "address": listing.get("address"),
        "city": listing.get("city"),
        "phone": listing.get("phone"),
        "url": listing.get("url"),
        "hours_note": listing.get("hours_note"),
        "open_now": open_bool,
        "open_note": note,
        "offer": listing.get("offer"),
        "event": listing.get("event"),
        "founding_free": listing.get("founding_free", False),
        "barker_audio": listing.get("barker_audio"),
    }


# --------------------------------------------------------------------------
# Tool logic (plain functions — importable and testable without the mcp pkg)
# --------------------------------------------------------------------------

def corp_directory():
    """The Maven Dex Corps units: books with canonical prices, and the apps."""
    return CORP_DIRECTORY


def ask_kearney(query: str):
    """Keyword search over the local listings. Matches name, category,
    description and keywords; returns matching listings with open status."""
    terms = [t for t in query.lower().replace(",", " ").split() if t]
    when = _now_chicago()
    scored = []
    for listing in load_listings():
        haystack = " ".join(
            [
                listing["name"],
                listing["category"],
                listing["description"],
                " ".join(listing.get("keywords", [])),
            ]
        ).lower()
        score = sum(1 for t in terms if t in haystack)
        if score:
            scored.append((score, listing))
    scored.sort(key=lambda pair: -pair[0])
    results = [public_listing(listing, when) for _, listing in scored]
    return {
        "query": query,
        "count": len(results),
        "results": results,
        "note": None
        if results
        else "Nothing on the midway matches that yet. The mall is young — new listings land as Kearney signs up.",
    }


def open_now():
    """Listings open right now in Kearney (America/Chicago), with hours notes."""
    when = _now_chicago()
    open_listings = []
    for listing in load_listings():
        open_bool, _ = is_open(listing, when)
        if open_bool:
            open_listings.append(public_listing(listing, when))
    return {
        "now": when.strftime("%A %Y-%m-%d %H:%M %Z"),
        "count": len(open_listings),
        "open": open_listings,
    }


def midway_spin():
    """The Midway Spin: one random listing off the midway, with its current
    offer if it is running one."""
    listings = load_listings()
    listing = random.choice(listings)
    result = public_listing(listing)
    if listing.get("offer"):
        result["spin_line"] = "The wheel stops on %s — and they've got a deal on: %s" % (
            listing["name"],
            listing["offer"],
        )
    else:
        result["spin_line"] = (
            "The wheel stops on %s. No special spinning today — "
            "but the midway always has something. Spin again." % listing["name"]
        )
    return result


def todays_board():
    """Today's board: every listing running an offer or an event right now."""
    when = _now_chicago()
    board = []
    for listing in load_listings():
        if listing.get("offer") or listing.get("event"):
            entry = public_listing(listing, when)
            board.append(entry)
    return {
        "date": when.strftime("%A %Y-%m-%d"),
        "count": len(board),
        "board": board,
        "note": None
        if board
        else "The board is quiet today — no offers or events posted.",
    }


# --------------------------------------------------------------------------
# MCP wiring (FastMCP). Logic above stays importable without the package.
# --------------------------------------------------------------------------

try:
    try:
        from mcp.server.fastmcp import FastMCP as _ServerClass  # mcp 1.x
    except ImportError:
        from mcp.server.mcpserver import MCPServer as _ServerClass  # mcp 2.x

    mcp = _ServerClass("mavendex-connector")
    mcp.tool()(corp_directory)
    mcp.tool()(ask_kearney)
    mcp.tool()(open_now)
    mcp.tool()(midway_spin)
    mcp.tool()(todays_board)
except ImportError:  # pragma: no cover - exercised only without the package
    mcp = None


def main():
    if mcp is None:
        raise SystemExit(
            "The 'mcp' package is not installed. Install it with:\n"
            "    pip install -r requirements.txt\n"
            "then run: python3 server.py"
        )
    mcp.run()  # stdio transport by default


if __name__ == "__main__":
    main()
