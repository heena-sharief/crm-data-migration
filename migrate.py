"""
Moves the old customer export into a new CRM database.

  1. Clean    put phones, states, zips, dates, amounts and statuses in one format
  2. Match    find customers that were entered more than once and merge them
  3. Load     write clean rows to crm.db
  4. Ask      anything that needs a person goes to output/needs_review.csv with a question

Nothing is dropped silently. Every row in the export ends up loaded, merged, held
or excluded, and sql/reconcile.sql proves it.

Run it with:  python migrate.py
"""
import csv
import os
import re
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))

STATES = {"illinois": "IL", "wisconsin": "WI", "massachusetts": "MA", "new jersey": "NJ",
          "connecticut": "CT", "il": "IL", "wi": "WI", "ma": "MA", "nj": "NJ", "ct": "CT"}
ZERO_ZIP_STATES = {"MA", "NJ", "CT"}      # zip codes here start with 0
STAGES = {"lead": "Lead", "new lead": "Lead", "new": "Lead",
          "quote sent": "Quote Sent", "quoted": "Quote Sent", "sent quote": "Quote Sent",
          "won": "Won", "closed won": "Won", "signed": "Won",
          "lost": "Lost", "closed lost": "Lost", "no go": "Lost"}


# ---------- 1. Clean. Each function returns None when it can't be sure. ----------

def clean_phone(text):
    digits = re.sub(r"\D", "", text)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits if len(digits) == 10 else None


def clean_state(text):
    return STATES.get(text.strip().lower())


def clean_zip(text, state):
    z = text.strip()
    if len(z) == 4 and state in ZERO_ZIP_STATES:
        z = "0" + z                       # Excel dropped the zero
    return z if re.fullmatch(r"\d{5}", z) else None


def clean_date(text):
    text = text.strip()
    if re.fullmatch(r"\d{5}", text):      # Excel stores dates as days since 1899-12-30
        return (date(1899, 12, 30) + timedelta(int(text))).isoformat()
    for style in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, style).date().isoformat()
        except ValueError:
            pass
    return None


def clean_email(text):
    e = text.strip().lower()
    return e if re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", e) else None


def clean_cents(text):
    """Money is kept in cents so totals don't pick up rounding errors."""
    t = re.sub(r"[$,\s]|USD", "", text)
    return round(float(t) * 100) if re.fullmatch(r"\d+(\.\d+)?", t) else None


def clean_name(text):
    """Company name for display, with extra spaces gone."""
    return " ".join(text.split())


def match_name(text):
    """Company name for matching only. Drops case, punctuation and LLC/Inc/Co."""
    words = re.sub(r"[^a-z0-9 ]", "", text.lower()).split()
    return " ".join(w for w in words if w not in {"llc", "inc", "co"})


def is_test(name):
    return bool(re.search(r"\btest\b", name.lower()))


# ---------- 2 to 4. Match, load, hold ----------

def migrate(customers, contacts, quotes):
    """Takes the three raw lists. Returns the clean tables and what happened to every row."""
    outcome = []          # file, row_id, result, detail
    review = []           # rows a person has to look at
    new_id = {}           # old customer id -> the id it has in the new CRM
    status = {}           # old customer id -> loaded, merged, held or excluded

    def log(file, row_id, result, detail=""):
        outcome.append((file, row_id, result, detail))

    def hold(file, row_id, reason, question):
        log(file, row_id, "held", reason)
        review.append((file, row_id, reason, question))

    groups = defaultdict(list)
    for c in sorted(customers, key=lambda c: int(c["customer_id"][1:])):
        cid = c["customer_id"]
        if is_test(c["company_name"]):
            status[cid] = "excluded"
            log("customers", cid, "excluded", "test record")
            continue
        state = clean_state(c["state"])
        row = {"customer_id": cid, "name": clean_name(c["company_name"]), "phone": clean_phone(c["phone"]),
               "city": c["city"].strip(), "state": state, "zip": clean_zip(c["zip"], state),
               "customer_since": clean_date(c["customer_since"]),
               "do_not_contact": int(c["do_not_contact"].strip().upper() == "Y")}
        bad = [f for f in ("phone", "state", "zip", "customer_since") if row[f] is None]
        if bad:
            status[cid] = "held"
            hold("customers", cid, f"{bad[0]} can't be read",
                 f"What is the right {bad[0].replace('_', ' ')} for {row['name']}? The export says '{c[bad[0]]}'.")
            continue
        # Same company only if the name AND the phone match
        groups[(match_name(row["name"]), row["phone"])].append(row)

    crm_customers = []
    for rows in groups.values():
        keep = dict(rows[0])              # the oldest record wins
        # If any copy says do not contact, the merged record has to say it too
        keep["do_not_contact"] = max(r["do_not_contact"] for r in rows)
        keep["customer_since"] = min(r["customer_since"] for r in rows)
        crm_customers.append(keep)
        for i, r in enumerate(rows):
            new_id[r["customer_id"]] = keep["customer_id"]
            status[r["customer_id"]] = "merged" if i else "loaded"
            log("customers", r["customer_id"], "merged" if i else "loaded",
                f"merged into {keep['customer_id']}" if i else "")

    # Same name and city but a different phone might be one company. Load both and ask.
    nearby = defaultdict(list)
    for c in crm_customers:
        nearby[(match_name(c["name"]), c["city"])].append(c)
    for rows in nearby.values():
        for other in rows[1:]:
            review.append(("customers", other["customer_id"], "possible duplicate",
                           f"Is {other['customer_id']} the same company as {rows[0]['customer_id']}? "
                           "Same name and city, different phone. Both were loaded."))

    def find_customer(file, row_id, old):
        """New customer id for a contact or quote. Logs the row itself if there isn't one."""
        if old in new_id:
            return new_id[old]
        if status.get(old) == "excluded":
            log(file, row_id, "excluded", "belongs to a test record")
        elif status.get(old) == "held":
            hold(file, row_id, "customer is on hold", f"Loads once customer {old} is fixed.")
        else:
            hold(file, row_id, "customer does not exist", f"Customer {old} isn't in the export. Who does this belong to?")
        return None

    crm_contacts = []
    for p in contacts:
        pid = p["contact_id"]
        cust = find_customer("contacts", pid, p["customer_id"])
        if cust is None:
            continue
        email = clean_email(p["email"])
        if email is None:
            hold("contacts", pid, "email is not valid",
                 f"What is the right email for {p['first_name']} {p['last_name']}? The export says '{p['email']}'.")
            continue
        crm_contacts.append({"contact_id": pid, "customer_id": cust, "first_name": p["first_name"].strip(),
                             "last_name": p["last_name"].strip(), "email": email})
        log("contacts", pid, "loaded")

    crm_quotes = []
    for q in quotes:
        qid = q["quote_id"]
        cust = find_customer("quotes", qid, q["customer_id"])
        if cust is None:
            continue
        cents, stage, day = clean_cents(q["amount"]), STAGES.get(q["status"].strip().lower()), clean_date(q["quote_date"])
        if cents is None:
            hold("quotes", qid, "amount is not a number", f"What was quote {qid} for? The export says '{q['amount']}'.")
        elif stage is None:
            hold("quotes", qid, "status has no match", f"Is quote {qid} a lead, sent, won or lost? The export says '{q['status']}'.")
        elif day is None:
            hold("quotes", qid, "date can't be read", f"What is the date on quote {qid}? The export says '{q['quote_date']}'.")
        else:
            crm_quotes.append({"quote_id": qid, "customer_id": cust, "amount_cents": cents,
                               "stage": stage, "quote_date": day})
            log("quotes", qid, "loaded")

    return crm_customers, crm_contacts, crm_quotes, outcome, review


def load(path, customers, contacts, quotes, raw, outcome):
    """Builds crm.db. The table rules reject anything that shouldn't get in."""
    if os.path.exists(path):
        os.remove(path)
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys = ON")
    with open(os.path.join(HERE, "sql", "create_tables.sql")) as f:
        db.executescript(f.read())

    def insert(table, rows):
        cols = list(rows[0])
        db.executemany(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                       [tuple(r[c] for c in cols) for r in rows])

    insert("customers", customers)
    insert("contacts", contacts)
    insert("quotes", quotes)
    db.executemany("INSERT INTO migration_log VALUES (?,?,?,?)", outcome)
    db.executemany("INSERT INTO raw_quotes VALUES (?,?)", [(q["quote_id"], clean_cents(q["amount"])) for q in raw])
    db.commit()
    return db


def read(name):
    with open(os.path.join(HERE, "raw", name), newline="") as f:
        return list(csv.DictReader(f))


def write(name, header, rows):
    with open(os.path.join(HERE, "output", name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


if __name__ == "__main__":
    raw_c, raw_p, raw_q = read("customers.csv"), read("contacts.csv"), read("quotes.csv")
    cust, cont, quot, outcome, review = migrate(raw_c, raw_p, raw_q)
    os.makedirs(os.path.join(HERE, "output"), exist_ok=True)
    db = load(os.path.join(HERE, "crm.db"), cust, cont, quot, raw_q, outcome)
    write("needs_review.csv", ["file", "row_id", "reason", "question_for_the_customer"], sorted(review))

    # Import files laid out for HubSpot
    write("import_companies.csv", ["Company ID", "Company name", "Phone number", "City", "State/Region", "Postal code", "Do not contact"],
          [(c["customer_id"], c["name"], c["phone"], c["city"], c["state"], c["zip"], "Yes" if c["do_not_contact"] else "No") for c in cust])
    write("import_contacts.csv", ["First name", "Last name", "Email", "Company ID"],
          [(p["first_name"], p["last_name"], p["email"], p["customer_id"]) for p in cont])
    write("import_deals.csv", ["Deal name", "Amount", "Deal stage", "Create date", "Company ID"],
          [(q["quote_id"], f"{q['amount_cents'] / 100:.2f}", q["stage"], q["quote_date"], q["customer_id"]) for q in quot])

    for name in ("reconcile_rows.sql", "reconcile_money.sql"):
        with open(os.path.join(HERE, "sql", name)) as f:
            cur = db.execute(f.read())
        print("\n" + name)
        print(" | ".join(d[0] for d in cur.description))
        for row in cur:
            print(" | ".join(str(v) for v in row))
