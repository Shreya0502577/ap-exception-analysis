"""Run every query in analysis.sql, print results, and save each as results/<name>.csv"""
import sqlite3, csv, os, re

con = sqlite3.connect("ap.db")
os.makedirs("results", exist_ok=True)
blocks = re.split(r"-- name: ", open("analysis.sql").read())[1:]
for b in blocks:
    name, _, rest = b.partition("\n")
    sql = "\n".join(l for l in rest.splitlines() if not l.startswith("--"))
    cur = con.execute(sql)
    cols = [c[0] for c in cur.description]; rows = cur.fetchall()
    with open(f"results/{name.strip()}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols); w.writerows(rows)
    print(f"\n== {name.strip()} ({len(rows)} rows)")
    print(" | ".join(cols))
    for r in rows[:6]: print(" | ".join(str(x) for x in r))
