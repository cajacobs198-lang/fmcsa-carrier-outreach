"""Build an outreach list of US carriers from FMCSA's public census.

Example: python3 build_list.py --cargo refrigerated --min-trucks 10 --max-trucks 20
"""
import argparse
import csv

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
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    where = fmcsa.build_where(
        args.cargo, args.min_trucks, args.max_trucks,
        interstate=not args.include_intrastate, state=args.state,
        updated_within_days=args.updated_within_days, added_within_days=args.added_within_days)
    rows = fmcsa.fetch_carriers(where)
    shared = fmcsa.fetch_shared_emails()
    people = contacts.rank(contacts.merge_duplicates([contacts.to_contact(r, shared) for r in rows]))
    ready = [c for c in people if not c["review"]]
    owners = [c for c in ready if c["likely_owner"]]
    print(f"{len(rows):>7,} carriers matched")
    print(f"{len(people):>7,} after merging duplicates")
    print(f"{len(ready):>7,} ready to contact")
    print(f"{len(owners):>7,} likely owners")

    selected = owners if args.likely_owners_only else people
    if not selected:
        raise SystemExit("Nothing to write.")
    with open(args.out, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(selected[0]))
        writer.writeheader()
        writer.writerows({k: contacts.safe_cell(v) for k, v in c.items()} for c in selected)
    print(f"Wrote {len(selected):,} rows to {args.out}")


if __name__ == "__main__":
    main()
