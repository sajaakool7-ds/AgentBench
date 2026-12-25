import pytest
from agentbench.evaluate import score, summarize, run_sql
from agentbench.schemas import Task

CSV = "g,v\na,1\nb,2\n"

def check(method, expected, answer, status="ok", **kw):
    task = Task(task_id="t", description="q", dataset="d", difficulty="easy",
                method=method, expected=expected, metrics=[], **kw)
    return score(task, {"status": status, "raw_output": answer}, CSV)[0]

@pytest.mark.parametrize("args,want", [
    (("exact", 11, "11"), 1), (("exact", 11, "111"), 0),
    (("numeric", 1.5, "1.5"), 1), (("numeric", 1.5, "about 1.5"), 0),
    (("numeric", 1.5, "nan"), 0),
    (("sql_result", [["a", 1]], "SELECT g, v FROM d WHERE v=1"), 1),
    (("sql_result", [["a", 1]], "SELECT * FROM d"), 0),
    (("sql_result", [["a", 1]], "DROP TABLE d"), 0)])
def test_scoring(args, want):
    assert check(*args) == want

def test_timeout_is_failure_and_rubric_is_unscored():
    assert check("exact", 1, None, status="timeout") == 0
    assert check("human_rubric", None, "text", rubric="r") is None

@pytest.mark.parametrize("query", ["DELETE FROM d", "ATTACH 'x.db' AS x",
    "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT sum(x) FROM c"])
def test_sql_sandbox(query):
    with pytest.raises(Exception):
        run_sql(query, "d", CSV, max_steps=100)

def test_repeats_do_not_outweigh_tasks():
    rows = [{"agent_id": "a", "task_id": t, "score": s}
            for t, s in [("1", 1), ("1", 1), ("1", 1), ("2", 0)]]
    assert summarize(rows)["a"]["success_rate"] == 0.5

def test_failed_rubric_run_is_not_scored_as_zero():
    assert check("human_rubric", None, None, status="error", rubric="r") is None
