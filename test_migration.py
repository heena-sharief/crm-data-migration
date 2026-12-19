"""
Grades the migration against the answer key, then repeats it on new exports.

Run it with:  python test_migration.py
"""
from collections import Counter, defaultdict

from generate_export import build
from migrate import clean_name, clean_phone, match_name, migrate


def grade(customers, contacts, quotes, key):
    """Returns a list of everything that went wrong. Empty means it passed."""
    cust, cont, quot, outcome, review = migrate(customers, contacts, quotes)
    result = {(f, i): (res, detail) for f, i, res, detail in outcome}
    flags = {c["customer_id"]: c["do_not_contact"] for c in cust}
    zips = {c["customer_id"]: c["zip"] for c in cust}
    asked = {i for f, i, reason, _ in review if reason == "possible duplicate"}
    wrong = []
    expected_stop = {}
    for k in key:
        got, detail = result[(k["file"], k["row_id"])]
        want = k["expected"]
        if want in ("held", "excluded"):
            expected_stop[(k["file"], k["row_id"])] = want
            ok = got == want
        elif want.startswith("merged"):
            expected_stop[(k["file"], k["row_id"])] = "merged"
            ok = got == "merged" and detail == want
        elif want == "kept separate":
            ok = got != "merged" and k["row_id"] not in asked
        elif want == "loaded and flagged":
            ok = got == "loaded" and k["row_id"] in asked
        elif want == "flag kept":
            ok = flags.get(k["row_id"]) == 1
        else:                                            # zip fixed
            ok = got in ("held", "merged") or zips[k["row_id"]].startswith("0")
        if not ok:
            wrong.append(("missed", k, got, detail))
    # Anything stopped that should have loaded is a false alarm
    for place, (got, detail) in result.items():
        if got != "loaded" and place not in expected_stop:
            wrong.append(("false alarm", place, got, detail))
    should_ask = {k["row_id"] for k in key if k["expected"] == "loaded and flagged"}
    wrong += [("false alarm", i, "possible duplicate") for i in asked - should_ask]
    if len(outcome) != len(customers) + len(contacts) + len(quotes):
        wrong.append(("rows lost", len(outcome)))
    return wrong


def simple_matching(customers, key):
    """What happens with easier ways of finding duplicates."""
    real_dups = sum(k["problem"] == "duplicate customer" for k in key)
    rows = [c for c in customers if "test" not in c["company_name"].lower()]
    exact = Counter(c["company_name"] for c in rows)
    cleaned = Counter(match_name(c["company_name"]) for c in rows)
    both = Counter((match_name(c["company_name"]), clean_phone(c["phone"])) for c in rows)
    extra = lambda counts: sum(n - 1 for n in counts.values())
    return real_dups, extra(exact), extra(cleaned), extra(both)


if __name__ == "__main__":
    main = build()
    wrong = grade(*main)
    print("Main export:", len(main[3]), "planted problems,", len(wrong), "handled wrong")
    for w in wrong[:10]:
        print("  ", w)

    real, exact, name, both = simple_matching(main[0], main[3])
    print(f"Real duplicates: {real}")
    print(f"  match on exact name would merge {exact}")
    print(f"  match on cleaned name would merge {name}")
    print(f"  match on cleaned name and phone merges {both}")

    bad = planted = 0
    for seed in range(1, 51):
        data = build(seed=seed, n_customers=400)
        planted += len(data[3])
        bad += len(grade(*data))
    print(f"50 new messy exports: {planted} planted problems, {bad} handled wrong")

    bad = sum(len(grade(*build(seed=s, n_customers=400, messy=False))) for s in range(101, 151))
    print(f"50 new clean exports: {bad} false alarms")
