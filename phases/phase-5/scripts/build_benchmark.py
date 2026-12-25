"""Compute ground truth from the data with reference code (never typed by hand)."""
import hashlib, json, sqlite3
from pathlib import Path
import pandas as pd
from agentbench.schemas import Task

root = Path(__file__).parents[1]
path = root / "data/penguins.csv"
df = pd.read_csv(path)
con = sqlite3.connect(":memory:")
df.to_sql("penguins", con, index=False)
sql = "SELECT island, COUNT(*) FROM penguins GROUP BY island ORDER BY island"
mass = df.body_mass_g
q1, q3 = mass.quantile([.25, .75])
outliers = int(((mass < q1 - 1.5*(q3-q1)) | (mass > q3 + 1.5*(q3-q1))).sum())

def task(i, level, method, text, **kw):
    return Task(task_id=f"PENG-{i:03}", dataset="penguins", difficulty=level,
                method=method, description=text, metrics=["success", "latency", "tokens"], **kw)

tasks = [
    task(1, "easy", "exact", "How many values are missing in the sex column?",
         expected=int(df.sex.isna().sum())),
    task(2, "medium", "numeric", "Mean body_mass_g of Gentoo penguins, ignoring missing values.",
         expected=float(df[df.species == "Gentoo"].body_mass_g.mean()), tolerance=0.5),
    task(3, "medium", "exact", "Count body_mass_g outliers by the 1.5*IQR rule (linear quantiles).",
         expected=outliers),
    task(4, "hard", "sql_result", "Write SQLite SQL for table penguins: row count per island, ordered by island.",
         expected=[list(r) for r in con.execute(sql)], reference=sql),
    task(5, "hard", "human_rubric", "Explain how body mass differs across species and what limits the conclusion.",
         rubric="0-2 each: correct figures; acknowledges confounders (sex, island); no causal claims."),
]
out = {"dataset": {"id": "penguins", "license": "CC0",
                   "source": "github.com/allisonhorst/palmerpenguins",
                   "sha256": hashlib.sha256(path.read_bytes()).hexdigest()},
       "tasks": [t.model_dump() for t in tasks]}
(root / "benchmarks/penguins_v1.json").write_text(json.dumps(out, indent=2))
