import pytest
from agentbench.stats import task_means, compare, analyze, holm, report


def rows(a, b):
    return [{"agent_id": g, "task_id": f"t{i:02}", "score": s, "is_synthetic": True}
            for g, vals in (("a", a), ("b", b)) for i, s in enumerate(vals)]


def test_repetitions_and_incomplete_tasks():
    data = rows([1, 1], [0, 1]) + [{"agent_id": "a", "task_id": "t00", "score": 0},
                                   {"agent_id": "a", "task_id": "extra", "score": 1}]
    m = task_means(data)
    assert len(m) == 2
    assert m.loc["t00", "a"] == .5
    assert compare(m, "a", "b")["p_mcnemar"] is None


def test_binary_difference():
    c = analyze(rows([1]*12, [0]*8 + [1]*4))[0]
    assert c["mean_diff"] == pytest.approx(8/12)
    assert c["p_mcnemar"] == pytest.approx(2 / 256)
    assert c["conclusion"].startswith("Significant")


def test_small_and_identical():
    c = analyze(rows([1]*3, [1]*3))[0]
    assert c["p_wilcoxon"] is None
    assert c["cohens_dz"] is None
    assert c["conclusion"].startswith("Inconclusive")


def test_holm_and_empty():
    assert holm([.01, .04, .03]) == pytest.approx([.03, .06, .06])
    assert report([])["paired_tasks"] == 0


def test_report_marks_synthetic():
    result = report(rows([1, 0, 1], [0, 0, 1]), {"t00": "easy"})
    assert result["is_synthetic"]
    assert result["by_difficulty"]["easy"]["a"] == 1


def test_entirely_unscored_agent_is_not_silently_removed():
    data = rows([1, 0], [None, None])
    assert len(task_means(data)) == 0


def test_reject_mixed_experiments():
    data = rows([1, 0], [0, 1])
    data[0]["experiment_id"] = "one"
    data[1]["experiment_id"] = "two"
    with pytest.raises(ValueError):
        report(data)
