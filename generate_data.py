"""Generate a synthetic accounts-payable dataset (no real company data).

Creates CSV files (for Power BI / Excel) and a SQLite database (for SQL practice).
Run:  python generate_data.py
"""
import csv, random, sqlite3
from datetime import date, timedelta

random.seed(42)
AS_OF = date(2026, 6, 30)          # "today" for ageing analysis
START = date(2025, 7, 1)

CATEGORIES = ["Medical supplies", "Pharmaceuticals", "Cleaning & linen", "IT & software",
              "Catering", "Maintenance", "Equipment lease", "Stationery"]
EXCEPTION_TYPES = ["Price mismatch", "Quantity mismatch", "Missing PO", "Tax error", "Duplicate invoice"]
EXC_WEIGHTS = [34, 26, 18, 12, 10]

# --- Suppliers -------------------------------------------------------------
suppliers = []
for i in range(1, 41):
    suppliers.append({
        "supplier_id": i,
        "supplier_name": f"Supplier {i:02d}",
        "category": random.choice(CATEGORIES),
        "payment_terms_days": random.choice([14, 30, 30, 45, 60]),
        # some suppliers are "messier" than others -> realistic, makes analysis interesting
        "error_rate": random.choice([0.03, 0.05, 0.08, 0.12, 0.20]),
    })

# --- Invoices --------------------------------------------------------------
invoices, n = [], 0
days = (AS_OF - START).days
for _ in range(5000):
    s = random.choice(suppliers)
    n += 1
    inv_date = START + timedelta(days=random.randint(0, days))
    due = inv_date + timedelta(days=s["payment_terms_days"])
    amount = round(random.lognormvariate(6.2, 1.0), 2)
    has_exc = random.random() < s["error_rate"]
    exc = random.choices(EXCEPTION_TYPES, EXC_WEIGHTS)[0] if has_exc else None
    # payment behaviour
    if exc:
        resolve = random.randint(3, 25)
        pay = due + timedelta(days=random.randint(-2, 6) + resolve // 3)
    else:
        pay = due + timedelta(days=random.choice([-5, -3, -1, 0, 0, 0, 1, 2, 4, 8]))
    status = "Paid" if pay <= AS_OF else ("Exception" if exc else "Open")
    invoices.append({
        "invoice_id": n, "supplier_id": s["supplier_id"],
        "invoice_number": f"INV-{s['supplier_id']:02d}-{n:05d}",
        "po_number": None if exc == "Missing PO" else f"PO{random.randint(100000, 999999)}",
        "invoice_date": inv_date.isoformat(), "due_date": due.isoformat(),
        "amount": amount, "status": status, "exception_type": exc,
        "payment_date": pay.isoformat() if status == "Paid" else None,
    })

# Inject true duplicates: same supplier, invoice number and amount entered twice
for inv in random.sample([i for i in invoices if i["exception_type"] is None], 60):
    n += 1
    dup = dict(inv, invoice_id=n, status="Exception", exception_type="Duplicate invoice", payment_date=None)
    invoices.append(dup)

# --- Supplier statements (for reconciliation) ------------------------------
statements = []
for inv in random.sample(invoices, 2500):
    amt = inv["amount"]
    r = random.random()
    if r < 0.04:   amt = round(amt * random.choice([0.9, 1.1, 1.05]), 2)   # amount differs
    inv_no = inv["invoice_number"]
    if r > 0.985:  inv_no = inv_no[:-1] + "X"                               # not in our ledger
    statements.append({"supplier_id": inv["supplier_id"], "statement_month": inv["invoice_date"][:7],
                       "invoice_number": inv_no, "statement_amount": amt})

# --- Write CSVs + SQLite ----------------------------------------------------
def write_csv(name, rows):
    with open(name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)

for s in suppliers: s.pop("error_rate")  # hidden "truth": analysts have to discover it
write_csv("suppliers.csv", suppliers)
write_csv("invoices.csv", invoices)
write_csv("statements.csv", statements)

con = sqlite3.connect("ap.db")
for name, rows in [("suppliers", suppliers), ("invoices", invoices), ("statements", statements)]:
    cols = list(rows[0].keys())
    con.execute(f"DROP TABLE IF EXISTS {name}")
    con.execute(f"CREATE TABLE {name} ({', '.join(cols)})")
    con.executemany(f"INSERT INTO {name} VALUES ({', '.join('?' * len(cols))})",
                    [tuple(r[c] for c in cols) for r in rows])
con.commit(); con.close()
print(f"suppliers={len(suppliers)} invoices={len(invoices)} statements={len(statements)} -> ap.db + CSVs")
