"""Step 3: analyses B-F of the plan and robustness R1-R2.

Writes output/s3_grid_main.csv, output/s3_grid_R1.csv, output/s3_grid_R2.csv, output/s3_oos_grid.csv,
output/s3_deciles.csv, output/s3_results.json and data/derived/per_sub_reference.csv.
"""
import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from common import OUT, DERIVED, CONFIG, D_GRID, load_panel, reference_discounts, grid, aggregate, commitment, \
    outcomes, safe_div, write_json

u, subs = load_panel()
d1, d3 = reference_discounts()
REF = {"d_1y": d1, "d_3y": d3}
j_of = {name: int(np.argmin(np.abs(D_GRID - round(v, 2)))) for name, v in REF.items()}
results = {"d_1y": d1, "d_3y": d3, "grid_points": {k: float(D_GRID[j]) for k, j in j_of.items()},
           "n_subscriptions": int(u.shape[0]), "hours": int(u.shape[1])}


def exact_reference(u_, mask=None):
    """Outcomes at the exact reference discounts (not rounded to the grid)."""
    s = np.sort(u_, axis=1)
    out = {}
    for name, d in REF.items():
        o = outcomes(u_, commitment(s, d), d)
        m = np.ones(len(o["od"]), bool) if mask is None else mask
        R0 = o["od"][m].sum()
        out[name] = {
            "commit_rate": float((o["c"][m] > 0).mean()),
            "commit_usage_share": float(o["od"][m][o["c"][m] > 0].sum() / R0),
            "coverage": float(o["covered"][m].sum() / R0),
            "utilization": float(o["covered"][m].sum() / o["c"][m].sum()),
            "saving_share": float(o["saving"][m].sum() / R0),
            "saving_share_median_unweighted": float(np.median(o["saving"][m] / o["od"][m])),
            "revenue_ratio": float(1 - o["saving"][m].sum() / R0),
            "discount_on_covered": float(d * o["covered"][m].sum() / R0),
            "breakage_revenue": float((1 - d) * o["breakage"][m].sum() / R0),
        }
        out[name]["breakage_over_discount"] = out[name]["breakage_revenue"] / out[name]["discount_on_covered"]
        out[name]["_per_sub"] = o
    return out


# --- Main sample: B, C, D, E ---------------------------------------------------------------------------------
res = grid(u)
agg = aggregate(res)
agg.to_csv(OUT / "s3_grid_main.csv", index=False)
ref = exact_reference(u)

# P1 (mechanical): commit iff idle share < d
idle = subs.idle_share.values
mismatch = int(sum(((res["c"][:, j] > 0) != (idle < d - 1e-12)).sum() for j, d in enumerate(D_GRID)))
results["P1_commit_iff_idle_below_d_mismatches"] = mismatch
results["P1_commit_rate_monotone_in_d"] = bool(np.all(np.diff(agg.commit_rate) >= -1e-12))

# Committers vs non-committers at the reference discounts
comp = {}
for name in REF:
    o = ref[name]["_per_sub"]
    k = o["c"] > 0
    comp[name] = {
        grp: {"n": int(mask.sum()),
              "median_cv": float(np.nanmedian(subs.cv.values[mask])),
              "median_base_load_ratio": float(np.nanmedian(subs.base_load_ratio.values[mask])),
              "median_idle_share": float(np.median(idle[mask])),
              "median_mean_vcpu": float(np.median(subs.mean_vcpu.values[mask]))}
        for grp, mask in [("commit", k), ("no_commit", ~k)]}
results["B_committers_vs_not"] = comp

# P2 (data): heavier users more stable
logm = np.log(subs.mean_vcpu.values)
rho_idle = spearmanr(logm, idle)
rho_cv = spearmanr(logm, subs.cv.values)
rho_blr = spearmanr(logm, subs.base_load_ratio.values)
results["P2_spearman_logsize_idle"] = [float(rho_idle.statistic), float(rho_idle.pvalue)]
results["P2_spearman_logsize_cv"] = [float(rho_cv.statistic), float(rho_cv.pvalue)]
results["P2_spearman_logsize_base_load_ratio"] = [float(rho_blr.statistic), float(rho_blr.pvalue)]

dec_rows = []
for name in REF:
    o = ref[name]["_per_sub"]
    total_sav = o["saving"].sum()
    total_od = o["od"].sum()
    for dec in range(1, 11):
        m = subs.size_decile.values == dec
        dec_rows.append({
            "reference": name, "size_decile": dec, "n": int(m.sum()),
            "mean_vcpu_median": float(np.median(subs.mean_vcpu.values[m])),
            "commit_rate": float((o["c"][m] > 0).mean()),
            "coverage": float(o["covered"][m].sum() / o["od"][m].sum()),
            "utilization": float(safe_div(o["covered"][m].sum(), o["c"][m].sum())),
            "saving_share": float(o["saving"][m].sum() / o["od"][m].sum()),
            "share_of_usage": float(o["od"][m].sum() / total_od),
            "share_of_savings": float(o["saving"][m].sum() / total_sav),
            "median_cv": float(np.nanmedian(subs.cv.values[m])),
            "median_idle_share": float(np.median(idle[m])),
            "share_never_idle": float((idle[m] == 0).mean()),
        })
dec = pd.DataFrame(dec_rows)
dec.to_csv(OUT / "s3_deciles.csv", index=False)
for name in REF:
    t = dec[dec.reference == name]
    results[f"P2_{name}_spearman_decile_vs_commit_rate"] = float(spearmanr(t.size_decile, t.commit_rate).statistic)
    results[f"P2_{name}_spearman_decile_vs_coverage"] = float(spearmanr(t.size_decile, t.coverage).statistic)
    top = t[t.size_decile == 10].iloc[0]
    results[f"P4_{name}_top_decile_share_of_savings"] = float(top.share_of_savings)
    results[f"P4_{name}_top_decile_share_of_usage"] = float(top.share_of_usage)

# P3, P4, P5 monotonicity on the grid (d > 0)
g = agg[agg.d > 0]
results["P3_coverage_monotone_up"] = bool(np.all(np.diff(g.coverage) >= -1e-12))
results["P3_utilization_monotone_down"] = bool(np.all(np.diff(g.utilization) <= 1e-12))
results["P4_saving_share_monotone_up"] = bool(np.all(np.diff(agg.saving_share) >= -1e-12))
results["P5_revenue_monotone_down"] = bool(np.all(np.diff(agg.revenue_ratio) <= 1e-12))
results["reference_outcomes_main"] = {k: {kk: vv for kk, vv in v.items() if kk != "_per_sub"}
                                      for k, v in ref.items()}

# Per-subscription outcomes at the reference discounts (for figures)
per = subs[["sub_idx", "mean_vcpu", "cv", "idle_share", "base_load_ratio", "size_decile",
            "dominant_category"]].copy()
for name in REF:
    o = ref[name]["_per_sub"]
    per[f"c_{name}"] = o["c"]
    per[f"saving_{name}"] = o["saving"]
    per[f"coverage_{name}"] = np.where(o["od"] > 0, o["covered"] / o["od"], np.nan)
per.to_csv(DERIVED / "per_sub_reference.csv", index=False)

# Descriptive: by dominant VM category at the reference discounts
cat_rows = []
for name in REF:
    o = ref[name]["_per_sub"]
    for cat in sorted(subs.dominant_category.unique()):
        m = subs.dominant_category.values == cat
        cat_rows.append({"reference": name, "category": cat, "n": int(m.sum()),
                         "commit_rate": float((o["c"][m] > 0).mean()),
                         "coverage": float(o["covered"][m].sum() / o["od"][m].sum()),
                         "saving_share": float(o["saving"][m].sum() / o["od"][m].sum())})
results["by_dominant_category"] = cat_rows

# --- F: commitment chosen on days 1-15, billed on days 16-30 --------------------------------------------------
a0, a1 = CONFIG["oos_choose_hours"]
b0, b1 = CONFIG["oos_bill_hours"]
m_oos = subs.active_days_1_15.values.astype(bool)
uc, ub = u[m_oos, a0:a1], u[m_oos, b0:b1]
sc = np.sort(uc, axis=1)
rows = []
for d in D_GRID:
    c = commitment(sc, d)
    plan_o = outcomes(uc, c, d)
    real_o = outcomes(ub, c, d)
    k = c > 0
    rows.append({
        "d": d,
        "planned_saving_share": plan_o["saving"].sum() / plan_o["od"].sum(),
        "realized_saving_share": real_o["saving"].sum() / real_o["od"].sum(),
        "realized_revenue_ratio": 1 - real_o["saving"].sum() / real_o["od"].sum(),
        "planned_utilization": float(safe_div(plan_o["covered"][k].sum(), c[k].sum())),
        "realized_utilization": float(safe_div(real_o["covered"][k].sum(), c[k].sum())),
        "commit_rate": k.mean(),
        "share_committers_losing": (real_o["saving"][k] < -1e-9).mean() if k.any() else np.nan,
        "share_all_losing": (real_o["saving"] < -1e-9).mean(),
        "loss_usage_share": real_o["od"][real_o["saving"] < -1e-9].sum() / real_o["od"].sum(),
        "realized_breakage_revenue": (1 - d) * real_o["breakage"].sum() / real_o["od"].sum(),
    })
oos = pd.DataFrame(rows)
# In-sample benchmark on the billing window (commitment chosen with knowledge of days 16-30)
inb = aggregate(grid(ub))
oos["in_sample_bill_window_saving_share"] = inb.saving_share.values
# Two benchmarks for the realised saving: the plan (days 1-15, different window) and perfect foresight
# (commitment chosen with knowledge of days 16-30, same window). Only the second holds the window fixed.
oos["gap_planned_minus_realized"] = oos.planned_saving_share - oos.realized_saving_share
oos["gap_foresight_minus_realized"] = oos.in_sample_bill_window_saving_share - oos.realized_saving_share
oos.to_csv(OUT / "s3_oos_grid.csv", index=False)
results["F_n_subscriptions"] = int(m_oos.sum())
results["F_usage_ratio_days16_30_over_1_15"] = float(ub.sum() / uc.sum())
level_ratio = ub.mean(axis=1) / uc.mean(axis=1)
results["F_subscription_level_ratio_quantiles"] = dict(zip(
    ["p10", "p25", "p50", "p75", "p90"], np.quantile(level_ratio, [.1, .25, .5, .75, .9]).round(4).tolist()))
results["F_share_with_zero_usage_days16_30"] = float((ub.sum(axis=1) == 0).mean())
for name, d in REF.items():
    c = commitment(sc, d)
    plan_o, real_o = outcomes(uc, c, d), outcomes(ub, c, d)
    k = c > 0
    results[f"F_{name}"] = {
        "planned_saving_share": float(plan_o["saving"].sum() / plan_o["od"].sum()),
        "realized_saving_share": float(real_o["saving"].sum() / real_o["od"].sum()),
        "share_committers_losing": float((real_o["saving"][k] < -1e-9).mean()),
        "n_committers_losing": int((real_o["saving"][k] < -1e-9).sum()),
        "loss_usage_share": float(real_o["od"][real_o["saving"] < -1e-9].sum() / real_o["od"].sum()),
        "planned_utilization": float(plan_o["covered"][k].sum() / c[k].sum()),
        "realized_utilization": float(real_o["covered"][k].sum() / c[k].sum()),
        "realized_revenue_ratio": float(1 - real_o["saving"].sum() / real_o["od"].sum()),
        "in_sample_bill_window_revenue_ratio": float(1 - outcomes(ub, commitment(np.sort(ub, axis=1), d), d)
                                                     ["saving"].sum() / real_o["od"].sum()),
    }
    pf_o = outcomes(ub, commitment(np.sort(ub, axis=1), d), d)
    R_b, R_a = real_o["od"].sum(), plan_o["od"].sum()
    results[f"F_{name}"].update({
        "foresight_saving_share": float(pf_o["saving"].sum() / R_b),
        "gap_planned_minus_realized": float(plan_o["saving"].sum() / R_a - real_o["saving"].sum() / R_b),
        "gap_foresight_minus_realized": float((pf_o["saving"].sum() - real_o["saving"].sum()) / R_b),
        "n_committers": int(k.sum()),
        # Revenue decomposition on the same sample, each in its own window (shares of that window's on-demand bill)
        "planned_discount_on_covered": float(d * plan_o["covered"].sum() / R_a),
        "planned_breakage_revenue": float((1 - d) * plan_o["breakage"].sum() / R_a),
        "realized_discount_on_covered": float(d * real_o["covered"].sum() / R_b),
        "realized_breakage_revenue": float((1 - d) * real_o["breakage"].sum() / R_b),
        "foresight_discount_on_covered": float(d * pf_o["covered"].sum() / R_b),
        "foresight_breakage_revenue": float((1 - d) * pf_o["breakage"].sum() / R_b),
    })
gap = oos.planned_saving_share - oos.realized_saving_share
results["P6_gap_monotone_up_in_d"] = bool(np.all(np.diff(gap[oos.d > 0]) >= -1e-12))
pos = oos[oos.d > 0]
# P6 concerns committing subscriptions ("some committing subscriptions pay more than on demand; the share that loses
# money ... grows"). The trend statistic (Spearman over the grid) was chosen after the plan; both shares are reported.
results["P6_trend_statistic"] = "Spearman correlation with d over the 80 positive grid points (chosen after the plan)"
results["P6_losing_share_committers_monotone_up_in_d"] = bool(np.all(np.diff(pos.share_committers_losing) >= -1e-12))
results["P6_spearman_d_vs_losing_share_committers"] = float(spearmanr(pos.d, pos.share_committers_losing).statistic)
results["P6_losing_share_committers_steps_up"] = int((np.diff(pos.share_committers_losing) > 1e-12).sum())
results["P6_spearman_d_vs_losing_share_all_subscriptions"] = float(spearmanr(pos.d, pos.share_all_losing).statistic)
results["P6_n_adjacent_steps"] = int(len(pos) - 1)
results["P6_spearman_d_vs_gap"] = float(spearmanr(pos.d, gap[oos.d > 0]).statistic)
results["P6_gap_steps_down"] = int((np.diff(gap[oos.d > 0]) < -1e-12).sum())
results["P6_spearman_d_vs_gap_foresight"] = float(spearmanr(pos.d, pos.gap_foresight_minus_realized).statistic)

# --- Robustness R1, R2 ---------------------------------------------------------------------------------------
m_r1 = subs.total_vcpu_hours.values >= CONFIG["r1_min_vcpu_hours"]
aggregate(res, mask=m_r1).to_csv(OUT / "s3_grid_R1.csv", index=False)
k0, k1 = CONFIG["r2_keep_hours"]
u_r2 = u[:, k0:k1]
m_r2 = u_r2.sum(axis=1) > 0
res_r2 = grid(u_r2[m_r2])
aggregate(res_r2).to_csv(OUT / "s3_grid_R2.csv", index=False)
rob = {}
for label, uu, mm in [("R1", u, m_r1), ("R2", u_r2[m_r2], None)]:
    r = exact_reference(uu, mm)
    rob[label] = {k: {kk: vv for kk, vv in v.items() if kk != "_per_sub"} for k, v in r.items()}
s_r1 = subs[m_r1]
rob["R1"]["n"] = int(m_r1.sum())
rob["R1"]["spearman_logsize_idle"] = float(spearmanr(np.log(s_r1.mean_vcpu), s_r1.idle_share).statistic)
rob["R1"]["spearman_logsize_cv"] = float(spearmanr(np.log(s_r1.mean_vcpu), s_r1.cv).statistic)
uu = u_r2[m_r2]
mean2 = uu.mean(axis=1)
cv2 = uu.std(axis=1) / mean2
idle2 = (uu == 0).mean(axis=1)
rob["R2"]["n"] = int(m_r2.sum())
rob["R2"]["spearman_logsize_idle"] = float(spearmanr(np.log(mean2), idle2).statistic)
rob["R2"]["spearman_logsize_cv"] = float(spearmanr(np.log(mean2), cv2).statistic)
for label, uu_, mm_ in [("R1", u, m_r1), ("R2", u_r2[m_r2], None)]:
    r = exact_reference(uu_, mm_)
    m_ = np.ones(uu_.shape[0], bool) if mm_ is None else mm_
    od_ = uu_.mean(axis=1)[m_]
    dec_ = pd.qcut(pd.Series(od_).rank(method="first"), 10, labels=False).values + 1
    for name in REF:
        o = r[name]["_per_sub"]
        sav = o["saving"][m_]
        rob[label][name]["top_decile_share_of_savings"] = float(sav[dec_ == 10].sum() / sav.sum())
        rob[label][name]["top_decile_share_of_usage"] = float(od_[dec_ == 10].sum() / od_.sum())
        rob[label][name]["decile_commit_rates"] = [float((o["c"][m_][dec_ == q] > 0).mean()) for q in range(1, 11)]
        rob[label][name]["decile_coverage"] = [float(o["covered"][m_][dec_ == q].sum() / od_[dec_ == q].sum())
                                               for q in range(1, 11)]
        rob[label][name]["decile_share_of_savings"] = [float(sav[dec_ == q].sum() / sav.sum()) for q in range(1, 11)]
        rob[label][name]["decile_share_of_usage"] = [float(od_[dec_ == q].sum() / od_.sum()) for q in range(1, 11)]
    # P1, P3, P4, P5 on the grid under this specification
    res_ = res if label == "R1" else res_r2
    agg_ = aggregate(res_, mask=mm_)
    idle_ = (uu_ == 0).mean(axis=1)[m_]
    rob[label]["P1_mismatches"] = int(sum(((res_["c"][m_][:, j] > 0) != (idle_ < d - 1e-12)).sum()
                                          for j, d in enumerate(D_GRID)))
    g_ = agg_[agg_.d > 0]
    rob[label]["P3_coverage_monotone_up"] = bool(np.all(np.diff(g_.coverage) >= -1e-12))
    rob[label]["P3_utilization_monotone_down"] = bool(np.all(np.diff(g_.utilization) <= 1e-12))
    rob[label]["P4_saving_share_monotone_up"] = bool(np.all(np.diff(agg_.saving_share) >= -1e-12))
    rob[label]["P5_revenue_monotone_down"] = bool(np.all(np.diff(agg_.revenue_ratio) <= 1e-12))
results["robustness"] = rob

# --- Example profiles (selection rule fixed in the plan) -------------------------------------------------------
big = subs[subs.mean_vcpu >= subs.mean_vcpu.median()]
ex = {}
for q in (0.10, 0.50, 0.90):
    target = big.cv.quantile(q)
    row = big.iloc[int(np.argmin(np.abs(big.cv.values - target)))]
    ex[f"cv_p{int(q * 100)}"] = {"sub_idx": int(row.sub_idx), "cv": float(row.cv), "target_cv": float(target),
                                 "mean_vcpu": float(row.mean_vcpu), "idle_share": float(row.idle_share)}
results["example_profiles"] = ex

write_json(results, OUT / "s3_results.json")
print(json.dumps({k: v for k, v in results.items() if k not in ("robustness", "by_dominant_category")}, indent=1))
print(agg[agg.d.isin([0.1, 0.2, 0.27, 0.3, 0.4, 0.49, 0.5, 0.6, 0.7])].round(4).to_string())
print(dec.round(3).to_string())
print(oos[oos.d.isin([0.1, 0.2, 0.27, 0.3, 0.4, 0.49, 0.6, 0.7])].round(4).to_string())
