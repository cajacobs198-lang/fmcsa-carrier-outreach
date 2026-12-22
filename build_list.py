"""Build an outreach list of US carriers from FMCSA's public census.

Example: python3 build_list.py --cargo refrigerated --min-trucks 10 --max-trucks 20
"""
import argparse
import csv
import json
from pathlib import Path

import snapshots

import contacts
import fmcsa


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cargo", choices=fmcsa.CARGO, default="refrigerated")
    p.add_argument("--min-trucks", type=int, default=10)
    p.add_argument("--max-trucks", type=int, default=20)
    p.add_argument("--state", help="two-letter state, e.g. FL")
    p.add_argument("--include-intrastate", action="store_true")
    p.add_argument("--updated-within-days", type=int, default=730)
    p.add_argument("--added-within-days", type=int, help="only carriers newly added to the census")
    p.add_argument("--likely-owners-only", action="store_true")
    p.add_argument("--out", default="outreach.csv")
    p.add_argument("--snapshot-dir", help="save timestamped fleet data without contact fields")
    p.add_argument("--since", type=Path, help="export only new or changed fleets since a snapshot")
    p.add_argument("--explain", action="store_true", help="add a ranking explanation to the CSV")
    p.add_argument("--demo", action="store_true", help="use a fixed fictional cohort offline")
    args = p.parse_args(argv)
    if args.demo and any(getattr(args, k) != p.get_default(k) for k in
                         ("cargo", "min_trucks", "max_trucks", "state", "include_intrastate",
                          "updated_within_days", "added_within_days")):
        p.error("The offline demo uses a fixed cohort. Omit live census filters.")
    return args


def main(argv=None):
    args = parse_args(argv)
    where = fmcsa.build_where(
        args.cargo, args.min_trucks, args.max_trucks,
        interstate=not args.include_intrastate, state=args.state,
        updated_within_days=args.updated_within_days, added_within_days=args.added_within_days)
    if args.demo:
        rows = json.loads((Path(__file__).parent / "examples/demo.json").read_text())
        shared = {}
    else:
        rows = fmcsa.fetch_carriers(where)
        shared = fmcsa.fetch_shared_emails()
    filters = {k: v for k, v in vars(args).items()
               if k not in ("snapshot_dir", "since", "out", "explain", "likely_owners_only")}
    current = snapshots.capture(rows, filters)
    affected = None
    if args.since:
        delta = snapshots.changes(json.loads(args.since.read_text(encoding="utf-8")), current)
        affected = set(delta["entered"]) | set(delta["changed"])
        print("Fleet changes:", {k: len(v) for k, v in delta.items()})
    print("Missing update date:", sum(not r.get("mcs150_date") for r in rows))
    if args.snapshot_dir:
        print("Fleet snapshot:", snapshots.write(args.snapshot_dir, current))
    people = contacts.rank(contacts.merge_duplicates([contacts.to_contact(r, shared) for r in rows]))
    ready = [c for c in people if not c["review"]]
    owners = [c for c in ready if c["likely_owner"]]
    print(f"{len(rows):>7,} carriers matched")
    print(f"{len(people):>7,} after merging duplicates")
    print(f"{len(ready):>7,} ready to contact")
    print(f"{len(owners):>7,} likely owners")

    selected = owners if args.likely_owners_only else people
    if affected is not None:
        selected = [c for c in selected if affected.intersection(
            [c["dot_number"], *c["other_dot_numbers"].split()])]
    if args.explain:
        for c in selected:
            c["rank_reason"] = snapshots.explain(c)
    if not selected:
        print("No matching contacts. No CSV written. Existing output files are unchanged.")
        return
    with open(args.out, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(selected[0]))
        writer.writeheader()
        writer.writerows({k: contacts.safe_cell(v) for k, v in c.items()} for c in selected)
    print(f"Wrote {len(selected):,} rows to {args.out}")


if __name__ == "__main__":
    main()
