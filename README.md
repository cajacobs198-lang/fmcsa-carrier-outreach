# FMCSA Carrier Outreach

**My first search for new produce haulers found 18 carriers. A change to one filter brought the count to 127.**

I had required a recent update date. Most new carriers had a registration date but no update yet, so the search excluded the very companies I wanted to reach. The [filter](fmcsa.py#L54-L60) now accepts either date for freshness. [Regression tests](tests/test_contacts.py#L88-L103) check the query and catch incomplete downloads.

The extra 109 records are potential prospects that still need qualification. This tool turns the public US trucking registry into a ranked CSV, highlights likely owners and flags shared email addresses for review.

[Inspect a fictional output file](examples/sample_output.csv) · [See a separate refrigerated-fleet example](#results)

## Try three fictional carriers offline

```sh
python3 build_list.py --demo --explain --snapshot-dir history --out demo.csv
python3 build_list.py --demo --since history/*.snapshot.json --out delta.csv
```

Start with an empty history folder. The first run ranks an apparent owner, an ordinary contact and a record for review. The second run finds zero changes. An empty selection leaves existing files untouched, so choose a fresh output path each run.

For live comparisons, use the same cargo, location, fleet size and date windows on both runs. Save the first run with `--snapshot-dir history`. On the next run, pass the exact previous file with `--since` and save another snapshot. The tool fetches the complete matching cohort and exports only contacts linked to new or changed fleets. It reports departures separately. A departure can mean a filter stopped matching.

Snapshot files store DOT numbers, fleet counts, dates, state and cargo flags. Contact-only changes do not trigger an export. The ranking reason column is optional so existing CRM imports retain their original headers.

## Query the public registry

Every carrier with a USDOT number is in FMCSA's [Company Census File](https://data.transportation.gov/d/az4n-8mr2): about 4.5 million records, updated daily. This tool finds the carriers that fit a target, cleans up their contact details, picks out likely owners, and flags anything a person should check before writing to them.

```bash
python3 build_list.py --cargo refrigerated --min-trucks 10 --max-trucks 20
```

The query needs only Python 3.10 or newer. The filter runs on FMCSA’s server, so you can start without an API key or a full census download.

## Results

US interstate carriers with 10 to 20 trucks that haul refrigerated food (run December 21, 2026):

| Step | Carriers |
|---|---|
| Matched the filter | 4,347 |
| After merging duplicates | 4,334 |
| Ready to contact | 4,184 |
| Likely owners | 754 |

## How it works

```mermaid
flowchart LR
    A["FMCSA census<br/>4.5M records"] -->|"filter on the server"| B["Matching carriers"]
    B --> C["Clean names,<br/>phones, emails"]
    C --> D["Merge duplicates"]
    D --> E["Mark likely owners,<br/>flag problems"]
    E --> F["Ranked CSV"]
```

- **Completeness:** the number of rows received has to match FMCSA's own count, or the run stops with an error.
- **Likely owners:** FMCSA lists an officer's name but no title. If the surname is a whole word in the company name, that person is marked as a likely owner.
- **Shared emails:** an address registered by more than three active carriers is flagged, because it probably belongs to a filing agent.
- **Nothing is hidden:** rows with a problem move to the bottom, with the reason in a `review` column.

See [examples/sample_output.csv](examples/sample_output.csv) for the output format. Its contents are made up.

## Finding new carriers

A new registration is a reason to reach out now, since a new carrier has to get its compliance set up.

```bash
python3 build_list.py --cargo produce --min-trucks 1 --max-trucks 20 --added-within-days 30
```

A USDOT number is not the same as authority to haul for hire. That is published separately in [Motus AuthHist](https://data.transportation.gov/d/dm5j-zc6c), which this tool does not use yet.

## What the data taught me

- **New carriers often have no "last updated" date.** Of about 11,200 active records added since November 19, 2026, only about 1,450 had one.
- **Checkboxes miss people.** 424 active carriers typed "potatoes" under other cargo without ticking the fresh produce box. Reading the free text is the next improvement.
- **There is no refrigerated truck count.** FMCSA records total trucks and whether a carrier hauls refrigerated food, so a match may own only a few refrigerated trucks.

## Limits

- A likely owner is a guess. It can match a relative, and it misses owners whose company isn't named after them.
- Carriers report their own details, and emails are not verified. Verify them before sending.
- Public contact details are not consent. Email needs a working opt-out, and calls and texts have their own rules.
- **No real contact data is stored here.** Generated CSV files are ignored by Git.

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

Tests cover name parsing, owner matching, duplicates, the filter and incomplete downloads. They use invented data and make no network calls.

Built with Claude Code. Data: FMCSA, US Department of Transportation. This project is not affiliated with either.
