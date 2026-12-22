"""Compare matching fleets by DOT number without persisting personal details."""
import json
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ("truck_units", "phy_state", "mcs150_date", "add_date", "crgo_produce",
          "crgo_coldfood", "crgo_meat", "crgo_genfreight", "crgo_beverages")


def capture(rows, filters):
    fleets = {}
    for row in rows:
        key = str(row.get("dot_number") or "").strip()
        if not key or key in fleets:
            raise ValueError("Missing or duplicate DOT number. Check the downloaded pages.")
        fleets[key] = {k: row.get(k) for k in FIELDS}
    return {"version": 1, "captured": datetime.now(timezone.utc).isoformat(),
            "filters": filters, "fleets": fleets}


def changes(before, after):
    if before.get("version") != 1 or before.get("filters") != after["filters"]:
        raise ValueError("Compare snapshots with identical filters and format.")
    a, b = before["fleets"], after["fleets"]
    changed = {}
    for key in sorted(a.keys() & b.keys()):
        fields = [f for f in FIELDS if a[key].get(f) != b[key].get(f)]
        if fields:
            changed[key] = fields
    return {"entered": sorted(b.keys() - a.keys()), "left": sorted(a.keys() - b.keys()),
            "changed": changed}


def write(directory, snapshot):
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (snapshot["captured"].replace(":", "-") + ".snapshot.json")
    with path.open("x", encoding="utf-8") as stream:
        json.dump(snapshot, stream, sort_keys=True)
    return path


def explain(contact):
    if contact["review"]:
        return "Review: " + contact["review"]
    if contact["likely_owner"]:
        return "Surname matches company name"
    return "Passed contact checks"
