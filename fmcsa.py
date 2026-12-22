"""Query FMCSA's public Company Census File on data.transportation.gov."""
import json
import urllib.parse
import urllib.request
from datetime import date, timedelta

DATASET = "https://data.transportation.gov/resource/az4n-8mr2.json"
PAGE = 50_000
MAX_CARRIERS_PER_EMAIL = 3

FIELDS = """dot_number legal_name dba_name company_officer_1 company_officer_2
phone cell_phone email_address phy_city phy_state phy_zip truck_units owntrail
trmtrail trptrail total_drivers classdef crgo_coldfood crgo_produce crgo_meat crgo_genfreight crgo_beverages
add_date mcs150_date""".split()

# Cargo checkboxes from the carrier's registration, as shown on SAFER.
CARGO = {
    "refrigerated": "crgo_coldfood",
    "produce": "crgo_produce",
    "meat": "crgo_meat",
    "general": "crgo_genfreight",
    "beverages": "crgo_beverages",
}


def query(**params):
    """Run one SoQL query, e.g. query(select="count(*)", where="...")."""
    url = DATASET + "?" + urllib.parse.urlencode({"$" + k: v for k, v in params.items()})
    with urllib.request.urlopen(url, timeout=120) as response:
        return json.load(response)


def ymd(day):
    return day.strftime("%Y%m%d")


def build_where(cargo, min_trucks, max_trucks, *, interstate=True, state=None,
                updated_within_days=730, added_within_days=None, today=None):
    """Build the filter that FMCSA's server runs over the whole census."""
    today = today or date.today()
    if state and not (len(state) == 2 and state.isalpha()):
        raise ValueError("state must be a two-letter code")
    clauses = [
        "status_code='A'",
        "phy_country='US'",
        f"{CARGO[cargo]}='X'",
        f"truck_units::number >= {int(min_trucks)}",
        f"truck_units::number <= {int(max_trucks)}",
    ]
    if interstate:
        clauses.append("carrier_operation='A'")
    if state:
        clauses.append(f"phy_state='{state.upper()}'")
    if updated_within_days:
        # Most new registrations have no update date yet, so a recent add date also counts.
        cutoff = ymd(today - timedelta(days=updated_within_days))
        clauses.append(f"(mcs150_date >= '{cutoff}' OR add_date >= '{cutoff}')")
    if added_within_days:
        clauses.append(f"add_date >= '{ymd(today - timedelta(days=added_within_days))}'")
    return " AND ".join(clauses)


def fetch_carriers(where):
    """Return every matching carrier, and fail loudly if any are missing."""
    expected = int(query(select="count(*) as n", where=where)[0]["n"])
    rows = []
    while len(rows) < expected:
        page = query(select=",".join(FIELDS), where=where, order="dot_number",
                     limit=PAGE, offset=len(rows))
        if not page:
            break
        rows += page
    if len(rows) != expected:
        raise RuntimeError(f"expected {expected} carriers, received {len(rows)}")
    return rows


def fetch_shared_emails():
    """Emails registered by many active carriers usually belong to a filing agent."""
    rows = query(select="lower(email_address) as email,count(*) as n",
                 where="status_code='A' AND email_address IS NOT NULL",
                 group="email", having=f"n > {MAX_CARRIERS_PER_EMAIL}", limit=PAGE)
    if len(rows) == PAGE:
        raise RuntimeError("shared-email result was cut off")
    return {r["email"].strip(): int(r["n"]) for r in rows}
