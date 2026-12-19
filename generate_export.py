"""
Makes a messy customer export for a made-up landscaping company.

Writes three files to /raw plus answer_key.csv, which records every
problem that was planted and what should happen to it. migrate.py never reads the
answer key. Only test_migration.py does, to grade the result.

Run it with:  python generate_export.py
The seed is fixed, so you get the same files every time.
"""
import csv
import os
import random
import sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))

CITIES = [  # city, state, start of zip, area code
    ("Evanston", "IL", "602", "847"), ("Naperville", "IL", "605", "630"),
    ("Chicago", "IL", "606", "312"), ("Milwaukee", "WI", "532", "414"),
    ("Madison", "WI", "537", "608"), ("Boston", "MA", "021", "617"),
    ("Worcester", "MA", "016", "508"), ("Newark", "NJ", "071", "973"),
    ("Hartford", "CT", "061", "860"),
]
STATE_NAMES = {"IL": "Illinois", "WI": "Wisconsin", "MA": "Massachusetts",
               "NJ": "New Jersey", "CT": "Connecticut"}
FIRST = ["Cedar Ridge", "Lakeview", "Oak Park", "Maple Grove", "Stonebridge", "Riverside",
         "Fox Hollow", "Prairie Point", "Elm Street", "Harbor", "Summit", "Willow Creek",
         "Birchwood", "Union Square", "Northgate", "Clearwater", "Heritage", "Pine Hill",
         "Meadowbrook", "Granite", "Silver Lake", "Orchard", "Westfield", "Copper Hill",
         "Ashford", "Bayview", "Beacon", "Briar", "Brookside", "Canal", "Carriage", "Chestnut",
         "Colonial", "Crestview", "Dogwood", "Eastgate", "Fairway", "Forest Glen", "Gateway",
         "Glenwood", "Greenfield", "Hawthorn", "Highland", "Hillcrest", "Ivy", "Juniper",
         "Kingsley", "Laurel", "Liberty", "Linden", "Magnolia", "Millbrook", "Mulberry",
         "Norwood", "Old Mill", "Parkside", "Pebble", "Quarry", "Redwood", "Regency", "Ridgeway",
         "Rosewood", "Sandstone", "Sherwood", "Spruce", "Sterling", "Sunset", "Sycamore",
         "Tanglewood", "Tower", "Valley", "Vista", "Walnut", "Waterford", "Windsor", "Woodland"]
KIND = ["Apartments", "Office Park", "Townhomes", "Senior Living", "Shopping Center",
        "Storage", "Business Center", "Condominiums", "Brewery", "Montessori School",
        "Medical Plaza", "Hotel", "Golf Club", "Warehouse", "Church", "Nursery"]
SUFFIX = ["LLC", "Inc", "Co", ""]
GIVEN = ["Ana", "Marcus", "Priya", "Tom", "Denise", "Omar", "Katie", "Luis", "Grace", "Ben",
         "Nadia", "Kevin", "Sofia", "Will", "Tasha", "Greg", "Mei", "Paul", "Rosa", "Ian"]
FAMILY = ["Alvarez", "Brooks", "Chen", "Dunn", "Evans", "Foster", "Gupta", "Hale", "Ibarra",
          "Jensen", "Kowalski", "Lopez", "Murphy", "Novak", "Owens", "Park", "Quinn", "Reyes"]
STAGES = {"Lead": ["Lead", "lead", "New Lead", "NEW"],
          "Quote Sent": ["Quote Sent", "quoted", "Quote sent ", "Sent quote"],
          "Won": ["Won", "WON", "Closed Won", "Signed"],
          "Lost": ["Lost", "lost", "Closed Lost", "No go"]}


def build(seed=2026, n_customers=800, messy=True):
    """Returns customers, contacts, quotes and the answer key as lists of dicts."""
    r = random.Random(seed)
    chance = (lambda p: r.random() < p) if messy else (lambda p: False)
    customers, contacts, quotes, key = [], [], [], []

    def plant(file, row_id, problem, expected):
        key.append({"file": file, "row_id": row_id, "problem": problem, "expected": expected})

    phones = set()

    def new_phone(area):
        while True:
            p = f"{area}555{r.randint(0, 9999):04d}"
            if p not in phones:
                phones.add(p)
                return p

    def show_phone(p):
        if not messy:
            return p
        return r.choice(["({}) {}-{}", "{}-{}-{}", "{}.{}.{}", "{}{}{}", "+1 {} {} {}"]
                        ).format(p[:3], p[3:6], p[6:])

    def show_date(d):
        if not messy:
            return d.isoformat()
        kind = r.random()
        if kind < .45:
            return d.strftime("%m/%d/%Y")
        if kind < .85:
            return d.isoformat()
        return str((d - date(1899, 12, 30)).days)      # how Excel stores a date

    def show_state(s):
        return r.choice([s, s, s, s.lower(), STATE_NAMES[s]]) if messy else s

    # ---------- customers ----------
    combos = [(a, b) for a in FIRST for b in KIND]
    cid = 1000
    real = []
    used = set()
    r.shuffle(combos)
    while len(real) < n_customers:
        city = r.choice(CITIES)
        twin = None
        if len(real) > 20 and chance(.03):          # a different company with the same name
            twin = r.choice(real)
            a, b = twin["pair"]
        else:
            a, b = combos[len(used)]
        if (a, b, city[0]) in used:
            continue
        used.add((a, b, city[0]))
        cid += r.randint(1, 3)
        if twin:
            plant("customers", f"C{cid}", "same name as another company", "kept separate")
        real.append({"id": cid, "pair": (a, b), "base": f"{a} {b}", "suffix": r.choice(SUFFIX), "city": city,
                     "zip": city[2] + f"{r.randint(1, 99):02d}", "phone": new_phone(city[3]),
                     "dnc": r.random() < .06, "since": date(2019, 1, 1) + timedelta(r.randint(0, 2700))})

    def customer_row(c, row_id, name, dnc):
        z = c["zip"]
        if messy and z.startswith("0"):
            z = z[1:]                                   # Excel drops the leading zero
        return {"customer_id": f"C{row_id}", "company_name": name, "phone": show_phone(c["phone"]),
                "city": c["city"][0], "state": show_state(c["city"][1]), "zip": z,
                "customer_since": show_date(c["since"]), "do_not_contact": "Y" if dnc else ""}

    for c in real:
        name = f"{c['base']} {c['suffix']}".strip()
        row = customer_row(c, c["id"], name, c["dnc"])
        rid = row["customer_id"]
        c["ids"] = [rid]
        c["held"] = False
        if len(row["zip"]) == 4:
            plant("customers", rid, "zip lost its leading zero", "fixed")
        if chance(.012):
            row["phone"] = row["phone"][:-2]
            c["held"] = True
            plant("customers", rid, "phone is missing digits", "held")
        elif c["city"][2][0] != "0" and chance(.01):
            row["zip"] = row["zip"][:-1]
            c["held"] = True
            plant("customers", rid, "zip is missing a digit", "held")
        customers.append(row)

    for c in r.sample(real, int(n_customers * .09)) if messy else []:
        if c["held"]:
            continue
        cid += r.randint(1, 3)
        name = r.choice([c["base"].upper(), c["base"] + ", LLC", c["base"].replace(" ", "  "),
                         c["base"] + " Inc.", c["base"].lower()])
        # Sometimes only one of the two copies carries the do not contact flag
        dup_dnc = c["dnc"]
        if c["dnc"] or r.random() < .12:
            dup_dnc = not c["dnc"]
            c["dnc"] = True
            plant("customers", c["ids"][0], "do not contact flag is on only one copy", "flag kept")
        row = customer_row(c, cid, name, dup_dnc)
        c["ids"].append(row["customer_id"])
        customers.append(row)
        plant("customers", row["customer_id"], "duplicate customer", f"merged into {c['ids'][0]}")

    # Probably the same company, but the phone changed. The data can't prove it, so ask.
    for c in r.sample(real, max(1, int(n_customers * .012))) if messy else []:
        if c["held"] or len(c["ids"]) > 1:
            continue
        cid += r.randint(1, 3)
        row = customer_row({**c, "phone": new_phone(c["city"][3])}, cid, c["base"].upper(), c["dnc"])
        customers.append(row)
        plant("customers", row["customer_id"], "same name and city, different phone", "loaded and flagged")

    tests = []
    if messy:
        for name in ["TEST CUSTOMER", "Test - do not use", "zzz test", "Demo Account TEST"]:
            cid += 1
            t = {"id": cid, "city": CITIES[2], "zip": "60601", "phone": new_phone("312"),
                 "since": date(2024, 1, 5)}
            row = customer_row(t, cid, name, False)
            tests.append(row["customer_id"])
            customers.append(row)
            plant("customers", row["customer_id"], "test record", "excluded")

    # ---------- contacts ----------
    k = 5000
    for c in real:
        for _ in range(r.choice([1, 1, 1, 2, 2, 3])):
            k += 1
            f, l = r.choice(GIVEN), r.choice(FAMILY)
            domain = c["base"].lower().replace(" ", "") + c["city"][0].lower()[:3] + ".example"
            email = f"{f}.{l}{k % 97}@{domain}".lower()
            row = {"contact_id": f"P{k}", "customer_id": r.choice(c["ids"]), "first_name": f,
                   "last_name": l, "email": email}
            if c["held"]:
                plant("contacts", row["contact_id"], "belongs to a customer on hold", "held")
            elif chance(.02):
                row["email"] = r.choice([email.replace("@", ""), email.replace("@", "@@"),
                                         email.split(".example")[0]])
                plant("contacts", row["contact_id"], "email is not valid", "held")
            elif chance(.012):
                row["customer_id"] = f"C{r.randint(90000, 99999)}"
                plant("contacts", row["contact_id"], "customer does not exist", "held")
            elif chance(.25):
                row["email"] = r.choice([f" {email}", email.upper(), email + "  "])
            contacts.append(row)

    # ---------- quotes ----------
    q = 20000
    for c in real:
        for _ in range(r.choice([0, 1, 1, 2, 2, 3])):
            q += 1
            amount = round(r.uniform(400, 24000), 2)
            stage = r.choices(list(STAGES), [2, 3, 4, 2])[0]
            row = {"quote_id": f"Q{q}", "customer_id": r.choice(c["ids"]),
                   "amount": (r.choice([f"${amount:,.2f}", f"{amount:.2f}", f"{amount:,.2f} ", f"USD {amount:.2f}"])
                              if messy else f"{amount:.2f}"),
                   "status": r.choice(STAGES[stage]) if messy else stage,
                   "quote_date": show_date(date(2025, 1, 2) + timedelta(r.randint(0, 690)))}
            if c["held"]:
                plant("quotes", row["quote_id"], "belongs to a customer on hold", "held")
            elif chance(.012):
                row["status"] = r.choice(["TBD", "ask Greg", "???"])
                plant("quotes", row["quote_id"], "status has no match", "held")
            elif chance(.008):
                row["amount"] = r.choice(["", "call", "n/a"])
                plant("quotes", row["quote_id"], "amount is not a number", "held")
            quotes.append(row)
    for t in tests:
        q += 1
        quotes.append({"quote_id": f"Q{q}", "customer_id": t, "amount": "$99,999.00",
                       "status": "Won", "quote_date": "2025-06-01"})
        plant("quotes", f"Q{q}", "belongs to a test record", "excluded")

    for rows in (customers, contacts, quotes):
        r.shuffle(rows)
    return customers, contacts, quotes, key


def write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    customers, contacts, quotes, key = build()
    os.makedirs(os.path.join(HERE, "raw"), exist_ok=True)
    write(os.path.join(HERE, "raw", "customers.csv"), customers)
    write(os.path.join(HERE, "raw", "contacts.csv"), contacts)
    write(os.path.join(HERE, "raw", "quotes.csv"), quotes)
    write(os.path.join(HERE, "answer_key.csv"), key)
    print(len(customers), "customers,", len(contacts), "contacts,", len(quotes), "quotes")
    print(len(key), "planted problems")
