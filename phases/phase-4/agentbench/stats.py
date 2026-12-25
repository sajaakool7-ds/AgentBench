"""Paired statistics on task means. Repetitions are never independent tasks."""
from itertools import combinations
import numpy as np
import pandas as pd
from scipy import stats


def task_means(rows):
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    agents = sorted(df["agent_id"].unique())
    df = df.dropna(subset=["score"])
    if df.empty:
        return pd.DataFrame(columns=agents)
    return df.pivot_table(index="task_id", columns="agent_id", values="score",
                          aggfunc="mean").reindex(columns=agents).dropna()


def bootstrap_ci(values, seed=0, n_boot=10000):
    x = np.asarray(values, dtype=float)
    if not len(x):
        return None
    rng = np.random.default_rng(seed)
    samples = rng.choice(x, size=(n_boot, len(x)), replace=True).mean(axis=1)
    return np.percentile(samples, [2.5, 97.5]).tolist()


def holm(pvalues):
    """Holm step-down adjusted p-values in original order."""
    order = np.argsort(pvalues)
    result = np.empty(len(order))
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (len(order) - rank) * pvalues[i])
        result[i] = min(1.0, running)
    return result.tolist()


def compare(means, a, b, seed=0, min_tasks=10, practical=0.05):
    d = (means[a] - means[b]).to_numpy(dtype=float)
    n = len(d)
    if n < 2:
        return None
    sd = float(d.std(ddof=1))
    varying = not np.isclose(sd, 0)
    binary = bool(means[[a, b]].isin([0, 1]).all().all())
    p_mcnemar = None
    if binary:
        discordant_a = int(((means[a] == 1) & (means[b] == 0)).sum())
        discordant_b = int(((means[a] == 0) & (means[b] == 1)).sum())
        total = discordant_a + discordant_b
        p_mcnemar = float(stats.binomtest(discordant_a, total, .5).pvalue) if total else 1.0
    return {
        "agent_a": a, "agent_b": b, "n_tasks": n,
        "differences": dict(zip(means.index, d.round(6).tolist())),
        "mean_a": float(means[a].mean()), "mean_b": float(means[b].mean()),
        "mean_diff": float(d.mean()), "median_diff": float(np.median(d)),
        "sd_diff": sd, "ci95_bootstrap": bootstrap_ci(d, seed),
        "cohens_dz": float(d.mean() / sd) if varying else None,
        "p_wilcoxon": float(stats.wilcoxon(d).pvalue) if np.any(d != 0) else None,
        "p_ttest": float(stats.ttest_rel(means[a], means[b]).pvalue) if varying else None,
        "p_shapiro_diff": float(stats.shapiro(d).pvalue) if varying and n >= 3 else None,
        "p_mcnemar": p_mcnemar,
        "practically_relevant": bool(abs(d.mean()) >= practical),
        "too_few_tasks": n < min_tasks,
    }


def repeated_measures_anova(means):
    """One-factor complete-block ANOVA, uncorrected for sphericity."""
    n, k = means.shape
    if n < 3 or k < 3:
        return None
    x = means.to_numpy(dtype=float)
    grand = x.mean()
    ss_agent = n * ((x.mean(axis=0) - grand) ** 2).sum()
    residual = x - x.mean(axis=0) - x.mean(axis=1)[:, None] + grand
    ss_error = (residual ** 2).sum()
    if np.isclose(ss_error, 0):
        return {"status": "undefined: zero residual variance"}
    df1, df2 = k - 1, (n - 1) * (k - 1)
    f = (ss_agent / df1) / (ss_error / df2)
    return {"F": float(f), "df_agent": df1, "df_error": df2,
            "p": float(stats.f.sf(f, df1, df2)),
            "assumption": "Requires sphericity and independent tasks; no correction applied."}


def analyze(rows, seed=0, alpha=0.05):
    means = task_means(rows)
    comparisons = []
    for a, b in combinations(means.columns, 2):
        c = compare(means, a, b, seed)
        if c is not None:
            comparisons.append(c)
    tested = [c for c in comparisons if c["p_wilcoxon"] is not None]
    for c, p in zip(tested, holm([c["p_wilcoxon"] for c in tested])):
        c["p_wilcoxon_holm"] = p
    for c in comparisons:
        p = c.get("p_wilcoxon_holm")
        if c["too_few_tasks"]:
            c["conclusion"] = "Inconclusive: too few tasks."
        elif p is None or p >= alpha:
            c["conclusion"] = "No significant difference detected."
        else:
            c["conclusion"] = "Significant difference; inspect effect size and assumptions."
    return comparisons


def report(rows, difficulties=None, seed=0):
    experiments = {r["experiment_id"] for r in rows if "experiment_id" in r}
    metrics = {r["metric"] for r in rows if "metric" in r}
    if len(experiments) > 1 or len(metrics) > 1:
        raise ValueError("Analyze one experiment and one metric at a time")
    means = task_means(rows)
    descriptive = {}
    for agent in means.columns:
        x = means[agent].to_numpy(dtype=float)
        descriptive[agent] = {"n_tasks": len(x), "mean": float(x.mean()),
                              "median": float(np.median(x)),
                              "sd": float(x.std(ddof=1)) if len(x) > 1 else None,
                              "ci95_bootstrap": bootstrap_ci(x, seed)}
    by_difficulty = {}
    if difficulties:
        for level in sorted(set(difficulties.values())):
            group = means.loc[[t for t in means.index if difficulties.get(t) == level]]
            by_difficulty[level] = {a: float(group[a].mean()) for a in group.columns} if len(group) else {}
    return {"is_synthetic": any(r.get("is_synthetic", False) for r in rows),
            "unit": "task mean across repetitions; complete tasks across agents only",
            "paired_tasks": len(means), "descriptive": descriptive,
            "by_difficulty": by_difficulty, "comparisons": analyze(rows, seed),
            "anova": repeated_measures_anova(means),
            "limitations": ["Small samples give unstable intervals and low power.",
                            "Wilcoxon assumes symmetric paired differences.",
                            "Bootstrap resamples tasks; repeated runs are averaged.",
                            "McNemar is reported only for binary task means.",
                            "Only Wilcoxon pairwise p-values receive Holm correction.",
                            "Difficulty summaries are descriptive."]}
