"""Paired analysis. The unit is the task, never the repetition."""
from itertools import combinations
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.contingency_tables import mcnemar
from statsmodels.stats.multitest import multipletests

def task_means(results):
    """Rows: tasks. Columns: agents. Only tasks scored for every agent are kept."""
    if not results:
        return pd.DataFrame()
    df = pd.DataFrame(results)
    agents = sorted(df.agent_id.unique())
    df = df.dropna(subset=["score"])
    if df.empty:
        return pd.DataFrame(columns=agents)
    return df.pivot_table(index="task_id", columns="agent_id", values="score").reindex(columns=agents).dropna()

def compare(means, a, b, seed=0, n_boot=10_000, practical=0.05, min_tasks=10):
    d = (means[a] - means[b]).to_numpy(float)
    n = len(d)
    if n < 2:
        raise ValueError("need at least 2 paired tasks")
    rng = np.random.default_rng(seed)
    boot = rng.choice(d, (n_boot, n)).mean(axis=1)
    sd = d.std(ddof=1)
    varies = not np.isclose(sd, 0)
    out = {"agent_a": a, "agent_b": b, "n_tasks": n,
           "differences": dict(zip(means.index, d.round(6).tolist())),
           "mean_a": float(means[a].mean()), "mean_b": float(means[b].mean()),
           "mean_diff": float(d.mean()), "median_diff": float(np.median(d)),
           "sd_diff": float(sd), "ci95_bootstrap": np.percentile(boot, [2.5, 97.5]).tolist(),
           "cohens_dz": float(d.mean() / sd) if varies else None,
           "p_wilcoxon": float(stats.wilcoxon(d).pvalue) if np.any(d != 0) else None,
           "p_ttest": float(stats.ttest_rel(means[a], means[b]).pvalue) if varies else None,
           "p_shapiro_diff": float(stats.shapiro(d).pvalue) if varies and n >= 3 else None,
           "p_mcnemar": None}
    pair = means[[a, b]]
    if pair.isin([0, 1]).all().all():  # binary per task only
        table = [[int(((pair[a] == i) & (pair[b] == j)).sum()) for j in (1, 0)] for i in (1, 0)]
        out["p_mcnemar"] = float(mcnemar(table, exact=True).pvalue)
    out["practically_relevant"] = bool(abs(d.mean()) >= practical)
    out["too_few_tasks"] = n < min_tasks
    return out

def analyze(results, seed=0, alpha=0.05):
    means = task_means(results)
    if len(means) < 2:
        return []
    comps = [compare(means, a, b, seed) for a, b in combinations(means.columns, 2)]
    tested = [c for c in comps if c["p_wilcoxon"] is not None]
    if tested:  # Holm correction across agent pairs
        adjusted = multipletests([c["p_wilcoxon"] for c in tested], alpha, method="holm")[1]
        for c, p in zip(tested, adjusted):
            c["p_wilcoxon_holm"] = float(p)
    for c in comps:
        p = c.get("p_wilcoxon_holm")
        if c["too_few_tasks"]:
            c["conclusion"] = "Inconclusive: too few tasks."
        elif p is None or p >= alpha:
            c["conclusion"] = "No significant difference detected (not proof of equality)."
        else:
            size = "practically relevant" if c["practically_relevant"] else "small in practice"
            c["conclusion"] = f"Significant difference, {size}."
    return comps
