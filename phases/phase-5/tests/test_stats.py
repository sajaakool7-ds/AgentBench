import pytest
from agentbench.stats import analyze, task_means

def rows(a, b):
    return [{"agent_id": g, "task_id": f"t{i:02}", "score": s}
            for g, values in (("a", a), ("b", b)) for i, s in enumerate(values)]

def test_repeats_averaged_and_unpaired_dropped():
    data = rows([1, 1], [0, 1]) + [{"agent_id": "a", "task_id": "t00", "score": 0},
                                   {"agent_id": "a", "task_id": "x", "score": 1}]
    m = task_means(data)
    assert list(m.index) == ["t00", "t01"] and m.loc["t00", "a"] == 0.5

def test_clear_difference():
    c = analyze(rows([1]*12, [0]*8 + [1]*4))[0]
    assert c["mean_diff"] == pytest.approx(8/12)
    assert c["p_mcnemar"] == pytest.approx(2 * 0.5**8)
    assert c["conclusion"].startswith("Significant")

def test_identical_and_small_samples():
    same = analyze(rows([1]*12, [1]*12))[0]
    assert same["p_wilcoxon"] is None and same["cohens_dz"] is None
    assert analyze(rows([1, 1, 1], [0, 0, 0]))[0]["conclusion"].startswith("Inconclusive")
