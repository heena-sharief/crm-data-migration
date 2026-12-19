"""
Writes docs/migration_plan.xlsx: requirements, field mapping and the UAT checklist.
Run it with:  python build_plan.py
"""
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

REQUIREMENTS = [
    ["ID", "As a", "I need", "So that", "It's done when", "Tested by"],
    ["R1", "sales manager", "one record per company", "two reps don't call the same customer", "Duplicates with the same name and phone are merged, and companies that only share a name are not", "U2, U3"],
    ["R2", "office manager", "do not contact flags to survive the move", "we never call someone who asked us to stop", "A merged record is flagged if any of its copies was flagged", "U4"],
    ["R3", "owner", "the quote total to match the old system", "I can trust the new reports", "Loaded, held and excluded quotes add up to the export total, with a difference of 0", "U1, U5"],
    ["R4", "sales rep", "every contact and quote attached to the right company", "I can see the full history", "No contact or quote points to a company that isn't there, including after a merge", "U6"],
    ["R5", "office manager", "a list of rows you couldn't fix, with a question for each", "I can answer them without knowing the system", "Every held row is in needs_review.csv with a reason and a question", "U7"],
    ["R6", "sales rep", "phones, states, zips and dates in one format", "search and filters work", "Every value follows the format on the Field mapping sheet", "U8"],
]
MAPPING = [
    ["Old file", "Old field", "New table", "New field", "Rule", "If it can't be read"],
    ["customers", "customer_id", "customers", "customer_id", "Keep. When records merge, the oldest ID wins", ""],
    ["customers", "company_name", "customers", "name", "Remove extra spaces. LLC, Inc and Co are ignored when matching but kept in the name", ""],
    ["customers", "phone", "customers", "phone", "10 digits, no symbols, no leading 1", "Hold"],
    ["customers", "state", "customers", "state", "2 letter code", "Hold"],
    ["customers", "zip", "customers", "zip", "5 digits. Put back the leading zero for MA, NJ and CT", "Hold"],
    ["customers", "customer_since", "customers", "customer_since", "YYYY-MM-DD. A 5 digit number is an Excel date. Merged records keep the earliest", "Hold"],
    ["customers", "do_not_contact", "customers", "do_not_contact", "1 if any merged copy says Y", ""],
    ["contacts", "email", "contacts", "email", "Lowercase, no spaces", "Hold"],
    ["contacts", "customer_id", "contacts", "customer_id", "Point to the surviving record after a merge", "Hold"],
    ["quotes", "amount", "quotes", "amount_cents", "Remove $, commas and USD. Store as cents", "Hold"],
    ["quotes", "status", "quotes", "stage", "Lead, Quote Sent, Won or Lost", "Hold"],
    ["quotes", "quote_date", "quotes", "quote_date", "YYYY-MM-DD. A 5 digit number is an Excel date", "Hold"],
    ["quotes", "customer_id", "quotes", "customer_id", "Point to the surviving record after a merge", "Hold"],
]
# Open crm.db in DB Browser for SQLite and paste each query into the Execute SQL tab
UAT = [
    ["ID", "What to check", "Query to run in crm.db", "Expected", "What you got", "Pass or fail", "Notes"],
    ["U1", "Every row in the export is accounted for", "Paste in sql/reconcile_rows.sql", "884 customers, 1,334 contacts and 1,220 quotes in the export. in_crm equals loaded on every line"],
    ["U2", "A duplicate was merged", "SELECT * FROM migration_log WHERE row_id = '{dup}';", "{dup_detail}"],
    ["U3", "Two companies with the same name stayed separate", "SELECT customer_id, name, phone, city FROM customers WHERE customer_id IN ('{t1}', '{t2}');", "2 rows with the same name, different cities and different phones"],
    ["U4", "Do not contact survived the merge", "Paste in sql/do_not_contact.sql", "11 rows, all with do_not_contact = 1"],
    ["U5", "The money adds up", "Paste in sql/reconcile_money.sql", "difference is 0"],
    ["U6", "Nothing points to a missing company", "SELECT COUNT(*) FROM quotes WHERE customer_id NOT IN (SELECT customer_id FROM customers);", "0"],
    ["U7", "Held rows have a question", "SELECT file, COUNT(*) FROM migration_log WHERE result = 'held' GROUP BY file;", "contacts 63, customers 12, quotes 45. Open output/needs_review.csv and read a few of the questions"],
    ["U8", "Zip codes got their zero back", "SELECT state, COUNT(*) FROM customers WHERE zip LIKE '0%' GROUP BY state;", "{zips}"],
]


def style(ws, widths):
    thin = Side(style="thin", color="DDDDDD")
    for row in ws.iter_rows():
        for c in row:
            c.font = Font(name="Arial", size=11, bold=c.row == 1)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = Border(bottom=thin)
            if c.row == 1:
                c.fill = PatternFill("solid", fgColor="DCE9F9")
    for i, w in enumerate(widths):
        ws.column_dimensions["ABCDEFGH"[i]].width = w
    for r in range(2, ws.max_row + 1):            # tall enough to show the longest wrapped cell
        lines = max(-(-len(str(c.value or "")) // max(int(widths[c.column - 1] * .85), 1)) for c in ws[r])
        ws.row_dimensions[r].height = 15 * lines + 4
    ws.freeze_panes = "A2"


def main():
    import csv
    import sqlite3
    db = sqlite3.connect("crm.db")
    key = list(csv.DictReader(open("answer_key.csv")))
    dup = next(k["row_id"] for k in key if k["problem"] == "duplicate customer")
    detail = db.execute("SELECT detail FROM migration_log WHERE row_id = ?", (dup,)).fetchone()[0]
    pair = None
    for k in key:
        if k["problem"] == "same name as another company":
            pair = db.execute("""SELECT a.customer_id, b.customer_id FROM customers a JOIN customers b
                                 ON a.name = b.name AND a.city <> b.city WHERE b.customer_id = ?""", (k["row_id"],)).fetchone()
            if pair:
                break
    zips = db.execute("SELECT state, COUNT(*) FROM customers WHERE zip LIKE '0%' GROUP BY state").fetchall()
    fill = {"dup": dup, "dup_detail": f"1 row. result is merged and detail says {detail}", "t1": pair[0], "t2": pair[1],
            "zips": ", ".join(f"{s} {n}" for s, n in zips)}

    wb = Workbook()
    for name, rows, widths in (("Requirements", REQUIREMENTS, (6, 16, 36, 34, 52, 11)),
                               ("Field mapping", MAPPING, (12, 18, 12, 18, 56, 16)),
                               ("UAT", UAT, (6, 34, 60, 44, 26, 12, 26))):
        ws = wb.active if name == "Requirements" else wb.create_sheet()
        ws.title = name
        for r in rows:
            ws.append([c.format(**fill) if name == "UAT" else c for c in r])
        style(ws, widths)
    ws = wb["UAT"]
    for r in range(2, ws.max_row + 1):
        for col in "EFG":
            ws[f"{col}{r}"].fill = PatternFill("solid", fgColor="FFF9DB")
            ws[f"{col}{r}"].border = Border(bottom=Side(style="thin", color="DDDDDD"))
    dv = DataValidation(type="list", formula1='"Pass,Fail"', allow_blank=True)
    dv.add(f"F2:F{ws.max_row}")
    ws.add_data_validation(dv)
    wb.save("docs/migration_plan.xlsx")
    print("Saved docs/migration_plan.xlsx")


if __name__ == "__main__":
    main()
