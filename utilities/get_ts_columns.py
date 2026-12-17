import duckdb
import sys

db_path = sys.argv[1]
table = sys.argv[2]

con = duckdb.connect(db_path, read_only=True)
cols = con.execute(f"PRAGMA table_info('{table}')").fetchall()
con.close()

for c in cols:
    if c[1].endswith('_utc') or 'timestamp' in c[1].lower():
        print(c[1])