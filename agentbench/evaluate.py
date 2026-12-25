"""Deterministic scoring. score: 1.0, 0.0, or None (not scored, which is not zero)."""
import io, json, math, re, sqlite3
import pandas as pd

VERSION = "1"
FORMATS = {"exact": "Reply with only the final value.",
           "numeric": "Reply with only the number, without units.",
           "sql_result": "Reply with only one SQL SELECT statement.",
           "human_rubric": "Reply in a short paragraph."}

def run_sql(query: str, table: str, csv_text: str, max_steps=1000):
    """Run untrusted SQL on a throwaway in-memory copy, reads only."""
    con = sqlite3.connect(":memory:")
    try:
        pd.read_csv(io.StringIO(csv_text)).to_sql(table, con, index=False)
        allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
        con.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK
                           if action in allowed else sqlite3.SQLITE_DENY)
        steps = [0]
        def budget():
            steps[0] += 1
            return steps[0] > max_steps  # true aborts the query
        con.set_progress_handler(budget, 1000)
        return [list(r) for r in con.execute(query).fetchmany(10_000)]
    finally:
        con.close()

def same(a, b):
    if isinstance(b, float):
        return isinstance(a, (int, float)) and math.isclose(a, b, abs_tol=1e-6)
    if isinstance(b, list):
        return isinstance(a, list) and len(a) == len(b) and all(map(same, a, b))
    return a == b

def score(task, run, csv_text):
    if task.method == "human_rubric":
        return None, "awaiting human review"
    if run["status"] != "ok":
        return 0.0, run["status"]  # failures count against success
    text = run["raw_output"].strip()
    try:
        if task.method == "sql_result":
            query = re.sub(r"^```(?:sql)?|```$", "", text).strip()
            ok = same(run_sql(query, task.dataset, csv_text), task.expected)
        elif task.method == "numeric":
            ok = math.isclose(float(text), task.expected, abs_tol=task.tolerance or 0)
        else:
            ok = text.casefold() == str(task.expected).casefold()
    except Exception as e:  # unparseable answer or invalid SQL
        return 0.0, f"invalid answer: {type(e).__name__}"
    return float(ok), "match" if ok else "mismatch"

def evaluate(log_path, tasks, datasets):
    with open(log_path) as f:
        rows = [json.loads(line) for line in f]
    results = []
    for r in (r for r in rows if r["event"] == "run"):
        task = tasks[r["task_id"]]
        if task.version != r["task_version"]:
            raise ValueError("task version differs from the one that was run")
        value, detail = score(task, r, datasets[task.dataset])
        results.append({k: r[k] for k in ("experiment_id", "agent_id", "task_id",
                                          "repetition", "is_synthetic")}
                       | {"metric": "success", "score": value, "detail": detail,
                          "evaluator": "deterministic", "evaluator_version": VERSION})
    return results

def summarize(results):
    """Average repetitions within each task first, then across tasks."""
    df = pd.DataFrame(results)
    out = {}
    for agent, g in df.groupby("agent_id"):
        per_task = g.dropna(subset=["score"]).groupby("task_id").score.mean()
        out[agent] = {"success_rate": float(per_task.mean()) if len(per_task) else None,
                      "tasks_scored": len(per_task),
                      "runs_unscored": int(g.score.isna().sum())}
    return out
