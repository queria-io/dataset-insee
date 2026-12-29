"""README、列の説明、再実行結果をリポジトリ直下から検査する。"""
import re
import sys
from pathlib import Path

import duckdb
import yaml

db = duckdb.connect("target/insee.duckdb", read_only=True)
db.execute("load spatial")
if len(sys.argv) > 1:
    db.execute("attach '" + sys.argv[1].replace("'", "''") + "' as previous (read_only)")
expected = dict(db.sql("select table_name, observation_count from insee.catalog.datasets where selected").fetchall())
actual = {}
for file in sorted(Path("models").glob("*/mart/*.fdl.yml")):
    doc = yaml.safe_load(file.read_text())
    table = doc["table"]
    columns = db.sql(f"select * from insee.{table} limit 0").columns
    assert columns == [c["name"] for c in doc["columns"] if c["description"]["ja"]]
    if table.startswith("melodi."):
        actual[table] = db.sql(f"select count(*) from insee.{table}").fetchall()[0][0]
    print(table, len(columns), "columns")
    if len(sys.argv) > 1:
        for left, right in [("previous", "insee"), ("insee", "previous")]:
            diff = db.sql(f"select * from {left}.{table} except all select * from {right}.{table}")
            assert not diff.limit(1).fetchall(), table
assert actual == expected, (expected.items() - actual.items(), actual.items() - expected.items())
print("Melodi", len(actual), "tables", sum(actual.values()), "observations")
for query in re.findall(r"```sql\n(.*?)```", Path("README.md").read_text(), re.S):
    rows = db.sql(query).fetchall()
    assert len(rows) == 1 and all(x is not None for x in rows[0])
    print("SQL OK", rows[0][:3])
