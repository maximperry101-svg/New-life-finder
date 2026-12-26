"""
gate.py - hard filter for New Life merged system.
Run BEFORE scoring. A job that fails here is rejected, never scored,
never shown, never used to fill a list to 20.

Usage:
    from gate import passes_gate
    ok, reasons = passes_gate(job)
    if not ok:
        log_rejected(job, reasons)
        continue

job is a dict. It reads these keys if present (all optional except title):
    title, company, location, description, housing (bool/str),
    pay, source, url, track ("local" or "relocation")
"""

import re

# --- Titles that are never a fit, no matter the score ---
BLOCKED_TITLE = [
    "vice president", " vp ", "director", "counsel", "attorney",
    "product manager", "account executive", "account manager",
    "sales", "software", "data engineer", "principal", "staff engineer",
    "senior", "sr.", "chief", "underwriter", "marketing manager",
    "customer success", "demand generation", "business development",
    "clinical", "academic advisor", "accounting supervisor",
    "territory manager", "developer", "design lead", "practice leader",
    "forecasting", "pricing", "legal", "recruiter", "human resources",
]

# Engineer is only OK in a hands-on maintenance sense
ENGINEER_OK = ["maintenance engineer", "building engineer", "facilities engineer"]

# --- Must contain at least one of these to be considered at all ---
TRADE_TERMS = [
    "painter", "painting", "maintenance", "facilities", "warehouse",
    "manufacturing", "production", "assembler", "deckhand", "ranch",
    "custodian", "janitor", "grounds", "lodge", "resort", "hotel",
    "housekeeping", "groundskeeper", "laborer", "construction",
    "renovation", "drywall", "framing", "flooring", "forklift",
    "material handler", "park", "seasonal", "crew", "handyman",
    "property", "apartment", "make ready", "turn technician",
    "hospitality", "kitchen", "dishwasher", "laundry", "caretaker",
]

# --- Requirements he does not hold ---
BLOCKED_REQUIREMENTS = [
    "cdl", "commercial driver", "licensed electrician", "journeyman",
    "master electrician", "hvac certification", "epa certification",
    "bachelor", "master\'s degree", "degree required", "pe license",
    "registered nurse", " rn ", "cpa", "bar admission",
]

HOUSING_TERMS = [
    "employee housing", "housing provided", "housing available",
    "staff housing", "dorm", "bunkhouse", "room and board",
    "live on site", "live-on-site", "on-site housing", "lodging provided",
]

LOCAL_TERMS = ["indianapolis", "carmel", "fishers", "greenwood",
               "lawrence", "beech grove", "speedway", "plainfield",
               "avon", "brownsburg", "noblesville", "cicero", "in "]


def _text(job):
    parts = [str(job.get(k, "")) for k in
             ("title", "company", "location", "description", "housing")]
    return " " + " ".join(parts).lower() + " "


def passes_gate(job):
    """Return (True, []) to keep, or (False, [reasons]) to reject."""
    title = " " + str(job.get("title", "")).lower() + " "
    text = _text(job)
    reasons = []

    if not job.get("title"):
        return False, ["no title"]

    # 1. Blocked corporate/senior titles
    for term in BLOCKED_TITLE:
        if term in title:
            reasons.append(f"blocked title term: {term.strip()}")
            break
    if "engineer" in title and not any(ok in title for ok in ENGINEER_OK):
        reasons.append("engineer title, not maintenance")

    # 2. Must look like a trade/hands-on job
    if not any(term in text for term in TRADE_TERMS):
        reasons.append("no trade term in title/description")

    # 3. Requirements not held
    for req in BLOCKED_REQUIREMENTS:
        if req in text:
            reasons.append(f"requires: {req.strip()}")
            break

    # 4. Housing gate: relocation jobs MUST show housing.
    #    Local jobs are exempt. Track defaults to relocation.
    track = str(job.get("track", "relocation")).lower()
    is_local = track == "local" or any(t in text for t in LOCAL_TERMS)
    has_housing = bool(job.get("housing")) or any(h in text for h in HOUSING_TERMS)
    if not is_local and not has_housing:
        reasons.append("relocation job with no housing shown")

    # 5. Dead/aggregator-only listings
    url = str(job.get("url", "")).lower()
    if url and any(bad in url for bad in
                   ["indeed.com", "ziprecruiter", "simplyhired", "glassdoor"]):
        reasons.append("aggregator link, no direct employer link")

    return (len(reasons) == 0), reasons


MIN_SCORE_TO_SHOW = 70   # never fill the list below this


def filter_jobs(jobs):
    """Gate a list, return (kept, rejected_with_reasons)."""
    kept, rejected = [], []
    for job in jobs:
        ok, reasons = passes_gate(job)
        if ok:
            kept.append(job)
        else:
            rejected.append((job, reasons))
    return kept, rejected
