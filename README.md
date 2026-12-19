# CRM Data Migration

When a company switches software, its old data has to come along, and it's usually a mess. This project takes a messy export from a landscaping company, cleans it, loads it into a new CRM and proves nothing got lost.

The company and all of its data are made up.

## What happened to every row

| File | In the export | Loaded | Merged | Held for review | Test records left out |
| --- | --- | --- | --- | --- | --- |
| Customers | 884 | 797 | 71 | 12 | 4 |
| Contacts | 1,334 | 1,271 | 0 | 63 | 0 |
| Quotes | 1,220 | 1,171 | 0 | 45 | 4 |

The quotes in the export add up to $15,317,214.40. Loaded, held and left out quotes add up to the same number, with a difference of $0.00.

Nothing gets guessed. If a value can't be read, the row goes to [`needs_review.csv`](output/needs_review.csv) with a question the customer can answer.

## Three things that were harder than they look

| Problem | The simple version | Why it fails |
| --- | --- | --- |
| Finding duplicates | Match on the exact name | Finds 2 of 71, because the copies are typed differently |
| | Clean up the name, then match | Merges 95, including different companies that share a name |
| | Clean up the name and match the phone too | Merges the right 71. Another 9 have the same name and city but a different phone, so they're loaded and flagged for someone to check |
| Do not contact | Keep the oldest record when merging | The flag was on only one of the two copies for 11 customers, so some would lose it. If any copy has the flag, the merged record gets it |
| Zip codes | Hold anything that isn't 5 digits | Excel drops the zero at the front, so Boston's 02108 turns into 2108. That hit every customer in Massachusetts, New Jersey and Connecticut |

## How it works

| Step | Where |
| --- | --- |
| Requirements, field mapping and the UAT checklist | [`docs/migration_plan.xlsx`](docs/migration_plan.xlsx) |
| Clean, match, load and hold | [`migrate.py`](migrate.py) |
| Table rules that reject bad rows | [`sql/create_tables.sql`](sql/create_tables.sql) |
| Check that rows and money add up | [`sql`](sql) |
| Import files laid out for HubSpot | [`output`](output) |

## How I know it works

I planted 573 problems in the export and kept an answer key that the migration never sees. All 573 were handled the right way. It also ran on 50 new messy exports with 14,942 planted problems and 50 clean ones. Nothing was missed and no good rows were held.

## How to run it

You need Python 3. Only `build_plan.py` needs anything else, which is `pip install openpyxl`.

```
python generate_export.py    # makes the messy files
python migrate.py            # cleans and loads them
python test_migration.py     # grades the result
```

To look around without Python, open `crm.db` in [DB Browser for SQLite](https://sqlitebrowser.org) and follow the UAT sheet in the plan.

## What this doesn't do

- The test exports come from the same generator as the main one. A real customer's data will have problems I didn't think of.
- The import files are laid out for HubSpot, but they haven't been loaded into it.
- It's a one time move. It doesn't keep the two systems in sync.

## What I learned

I learned that a matching name doesn't mean a matching customer. Two companies called Liberty Condominiums were different businesses, while two Highland Golf Club records that looked different were the same one. The fix was to clean the phone and name into one format and require both to match. I saw the same problem with duplicate patients at work. Some patients used their preferred name as their first name, or a completely different name, so we matched them on date of birth, address, phone, email and insurance instead.

## Tools

Python, SQL (SQLite), Excel

I used Claude to generate the data and help vibecode. I ran the duplicate, merge, do not contact and money checks myself in DB Browser and confirmed the results.
