"""Step 7, POST HOC: robustness and sensitivity analyses added on 2026-12-14. None of them is in the plan.

(a) Construction: the 300 s minimum VM lifetime and the vCPU values given to the core buckets (panel rebuilt
    from the raw VM table for each variant).
(b) Calibration: outcomes at the lowest and highest one- and three-year discounts across the eight instance
    types, and at the EC2 Instance Savings Plan medians; how closely each Savings Plan matches its Reserved
    Instance counterpart by payment option.
(c) Out of sample: size of the losses, a fixed set of committers, and two other splits of the 30 days.
(d) S1: the level uncertainty below which the three-year term beats the one-year term for any usage profile, and
    the effect of the number of quantile nodes.
(e) Size deciles: ties in mean usage.
(f) Facts used in the text: flat profiles, full coverage with a low saving, committers' own coverage, the
    second-half/first-half usage ratio, and the envelope result dR/dd = -sum c*(d)
    (where differentiable, with the same usage distribution for the choice and the bill).

Writes output/s7_robustness.json, output/s7_construction.csv, output/s7_discount_range.csv,
output/s7_oos_splits.csv and output/s7_s1_nodes.csv.
"""
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm, spearmanr

from common import (RAW, DERIVED, OUT, VM_COLS, T_USE, CORE_MAP_MAIN, D_GRID, load_panel, reference_discounts,
                    build_panel, commitment, outcomes, nodes, safe_div, write_json)

LABEL = "post hoc, added on 2026-12-14; not in the plan"
u_main, subs = load_panel()
d1, d3 = reference_discounts()
REF = {"d_1y": d1, "d_3y": d3}
out = {"label": LABEL, "d_1y": d1, "d_3y": d3}


def summarize(u, discounts=REF):
    """Main outcomes at the given discounts for a usage panel (rows with positive usage only)."""
    u = u[u.sum(axis=1) > 0]
    mean = u.mean(axis=1)
    idle = (u == 0).mean(axis=1)
    cv = u.std(axis=1) / mean
    dec = pd.qcut(pd.Series(mean).rank(method="first"), 10, labels=False).values + 1
    s = np.sort(u, axis=1)
    row = {"n_subscriptions": int(u.shape[0]), "vcpu_hours": float(u.sum(dtype=np.float64)),
           "spearman_logsize_idle": float(spearmanr(np.log(mean), idle).statistic),
           "spearman_logsize_cv": float(spearmanr(np.log(mean), cv).statistic)}
    act = u[:, :360].sum(axis=1) > 0
    ua, ub = u[act, :360], u[act, 360:]
    sa, sb = np.sort(ua, axis=1), np.sort(ub, axis=1)
    for name, d in discounts.items():
        o = outcomes(u, commitment(s, d), d)
        R0 = o["od"].sum()
        disc, brk = d * o["covered"].sum() / R0, (1 - d) * o["breakage"].sum() / R0
        c = commitment(sa, d)
        po, ro, fo = outcomes(ua, c, d), outcomes(ub, c, d), outcomes(ub, commitment(sb, d), d)
        row.update({
            f"{name}_commit_rate": float((o["c"] > 0).mean()),
            f"{name}_coverage": float(o["covered"].sum() / R0),
            f"{name}_utilization": float(o["covered"].sum() / o["c"].sum()),
            f"{name}_saving_share": float(o["saving"].sum() / R0),
            f"{name}_revenue_ratio": float(1 - o["saving"].sum() / R0),
            f"{name}_breakage_over_discount": float(brk / disc),
            f"{name}_top_decile_share_of_savings": float(o["saving"][dec == 10].sum() / o["saving"].sum()),
            f"{name}_top_decile_share_of_usage": float(o["od"][dec == 10].sum() / R0),
            f"{name}_oos_planned": float(po["saving"].sum() / po["od"].sum()),
            f"{name}_oos_realized": float(ro["saving"].sum() / ro["od"].sum()),
            f"{name}_oos_foresight": float(fo["saving"].sum() / fo["od"].sum()),
            f"{name}_oos_committers_losing": float((ro["saving"][c > 0] < -1e-9).mean()),
        })
    return row


# --- (a) Construction variants ---------------------------------------------------------------------------------
vm = pd.read_csv(RAW / "azure_v2" / "trace_data_vmtable_vmtable.csv.gz", header=None, names=VM_COLS,
                 usecols=["sub_id", "created", "deleted", "cores"])
variants = {
    "main: 300 s minimum, >24 cores = 30": (CORE_MAP_MAIN, 300),
    "no minimum lifetime": (CORE_MAP_MAIN, 0),
    ">24 cores = 25": ({**CORE_MAP_MAIN, ">24": 25}, 300),
    ">24 cores = 48": ({**CORE_MAP_MAIN, ">24": 48}, 300),
    ">24 cores = 64": ({**CORE_MAP_MAIN, ">24": 64}, 300),
    "bucket lower bounds (1, 3, 5, 9, 25)": ({"2": 1, "4": 3, "8": 5, "24": 9, ">24": 25}, 300),
}
cons = []
for label, (cmap, floor) in variants.items():
    _, _, _, _, u_all = build_panel(vm, cmap, floor)
    u = u_all[:, :T_USE]
    if label.startswith("main"):
        assert np.array_equal(u.astype(np.float32), u_main.astype(np.float32)), "main variant must match step 2"
    cons.append({"variant": label, **summarize(u)})
    del u_all, u
cons = pd.DataFrame(cons)
cons.to_csv(OUT / "s7_construction.csv", index=False)
out["construction_variants"] = cons.to_dict(orient="records")
del vm

# --- (b) Calibration range ---------------------------------------------------------------------------------------
pr = pd.read_csv(DERIVED / "aws_prices.csv")
nu = pr[pr.purchase_option == "No Upfront"]
csp = nu[nu["product"] == "Compute Savings Plan"]
isp = nu[nu["product"] == "EC2 Instance Savings Plan"]
disc_sets = {
    "reference (median Compute SP)": (d1, d3),
    "lowest Compute SP across types": (csp[csp.term == "1yr"].discount.min(), csp[csp.term == "3yr"].discount.min()),
    "highest Compute SP across types": (csp[csp.term == "1yr"].discount.max(), csp[csp.term == "3yr"].discount.max()),
    "median EC2 Instance SP": (isp[isp.term == "1yr"].discount.median(), isp[isp.term == "3yr"].discount.median()),
}
drows = []
for label, (a, b) in disc_sets.items():
    r = summarize(u_main, {"d_1y": float(a), "d_3y": float(b)})
    drows.append({"discounts": label, "d_1y_value": float(a), "d_3y_value": float(b),
                  **{k: v for k, v in r.items() if k.startswith(("d_1y", "d_3y"))}})
drange = pd.DataFrame(drows)
drange.to_csv(OUT / "s7_discount_range.csv", index=False)
out["discount_range"] = drange.to_dict(orient="records")
# How closely each Savings Plan matches its Reserved Instance counterpart, by payment option (percentage points)
pairs = {"Compute Savings Plan": "RI convertible", "EC2 Instance Savings Plan": "RI standard"}
match = []
for sp, ri in pairs.items():
    for (term, po), g in pr[pr["product"].isin([sp, ri])].groupby(["term", "purchase_option"]):
        w = g.pivot_table(index="instance_type", columns="product", values="discount")
        if sp in w and ri in w:
            diff = (w[sp] - w[ri]).abs()
            match.append({"savings_plan": sp, "reserved_instance": ri, "term": term, "purchase_option": po,
                          "max_abs_diff_pp": float(100 * diff.max())})
out["savings_plan_vs_reserved_instance"] = match

# --- (c) Out of sample: loss sizes, fixed committers, other splits ----------------------------------------------
splits = {"days 1-15 -> 16-30 (planned split)": ((0, 360), (360, T_USE)),
          "days 16-30 -> 1-15 (reversed)": ((360, T_USE), (0, 360)),
          "days 1-7 -> 8-30": ((0, 168), (168, T_USE))}
srows, loss = [], {}
for label, ((a0, a1), (b0, b1)) in splits.items():
    act = u_main[:, a0:a1].sum(axis=1) > 0
    ua, ub = u_main[act, a0:a1], u_main[act, b0:b1]
    sa, sb = np.sort(ua, axis=1), np.sort(ub, axis=1)
    commits = {}
    for name, d in REF.items():
        c = commitment(sa, d)
        po, ro, fo = outcomes(ua, c, d), outcomes(ub, c, d), outcomes(ub, commitment(sb, d), d)
        k = c > 0
        commits[name] = (k, ro)
        lose = ro["saving"] < -1e-9
        Rb = ro["od"].sum()
        srows.append({
            "split": label, "discount": name, "n_subscriptions": int(act.sum()), "n_committers": int(k.sum()),
            "planned_saving_share": float(po["saving"].sum() / po["od"].sum()),
            "realized_saving_share": float(ro["saving"].sum() / Rb),
            "foresight_saving_share": float(fo["saving"].sum() / Rb),
            "gap_planned_minus_realized": float(po["saving"].sum() / po["od"].sum() - ro["saving"].sum() / Rb),
            "gap_foresight_minus_realized": float((fo["saving"].sum() - ro["saving"].sum()) / Rb),
            "share_committers_losing": float(lose[k].mean()),
            "total_loss_over_on_demand_bill": float(-ro["saving"][lose].sum() / Rb),
        })
        if label.startswith("days 1-15"):
            rate = -safe_div(ro["saving"][lose], ro["od"][lose])  # own on-demand bill, separately by discount
            short = safe_div(fo["saving"][k] - ro["saving"][k], ro["od"][k])
            loss[name] = {
                "n_losing": int(lose.sum()),
                "loss_share_of_own_bill_median": float(np.nanmedian(rate)),
                "loss_share_of_own_bill_p95": float(np.nanquantile(rate, 0.95)),
                "losers_with_no_usage_days_16_30": int((ro["od"][lose] == 0).sum()),
                "total_loss_over_on_demand_bill": float(-ro["saving"][lose].sum() / Rb),
                "total_loss_over_realized_saving": float(-ro["saving"][lose].sum() / ro["saving"].sum()),
                "committer_shortfall_vs_foresight_median": float(np.nanmedian(short)),
                "committer_shortfall_vs_foresight_p90": float(np.nanquantile(short, 0.90)),
            }
    if label.startswith("days 1-15"):
        both = commits["d_1y"][0] & commits["d_3y"][0]
        loss["fixed_committers"] = {
            "n": int(both.sum()),
            **{f"share_losing_{name}": float((commits[name][1]["saving"][both] < -1e-9).mean()) for name in REF}}
out["oos_losses"] = loss
splits_df = pd.DataFrame(srows)
splits_df.to_csv(OUT / "s7_oos_splits.csv", index=False)
out["oos_splits"] = srows

# --- (d) S1: dominance bound and number of nodes --------------------------------------------------------------
spread = d3 - d1
# With commitment c and usage u, the three-year saving minus the one-year saving per unit of commitment is
# H(x) = d3 - d1 + E[min(x M3, 1)] - E[min(x M1, 1)], x = u / c. Its minimum over x >= 0 under lognormal M with
# mean 1 is d3 - d1 - (2 Phi((s3 - s1) / 2) - 1). If it is positive, any commitment bought for one year saves more
# as a three-year commitment, for any usage profile.
sigma_star = float(2 * norm.ppf((1 + spread) / 2) / (np.sqrt(3) - 1))


def min_h_nodes(s1, k):
    m1, m3 = nodes(s1, k), nodes(np.sqrt(3) * s1, k)
    xs = np.concatenate([1 / m1, 1 / m3, [1e-9, 1e9]])  # H is piecewise linear in x with kinks at 1/m
    return float(min(spread + np.minimum(x * m3, 1).mean() - np.minimum(x * m1, 1).mean() for x in xs))


def flat_cost(s, d, k=None):
    if k is None:
        return float(norm.cdf(norm.ppf(1 - d) + s)) if s > 0 else 1 - d
    m = nodes(s, k)
    c = np.sort(m)[int(np.ceil(d * len(m) - 1e-9)) - 1]
    return float((1 - d) * c + np.maximum(m - c, 0).mean())


node_rows = []
for s1 in (0, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.25):
    s3 = np.sqrt(3) * s1
    node_rows.append({"sigma_1y": s1, "min_H_continuous": float(spread - (2 * norm.cdf((s3 - s1) / 2) - 1)),
                      "min_H_50_nodes": min_h_nodes(s1, 50), "min_H_200_nodes": min_h_nodes(s1, 200)})
thr = {"continuous": float(brentq(lambda s: flat_cost(s, d1) - flat_cost(np.sqrt(3) * s, d3), 0.3, 1.5))}
for k in (50, 200, 1000, 4000):
    thr[f"{k}_nodes"] = float(brentq(lambda s: flat_cost(s, d1, k) - flat_cost(np.sqrt(3) * s, d3, k), 0.5, 1.5))


def s1_shares(sig, k, chunk=40):
    """S1 choice shares with k nodes (k-th smallest by partition, not a full sort)."""
    od = u_main.mean(axis=1)
    n = len(od)
    costs = np.empty((n, 3))
    costs[:, 0] = od
    for col, (s, d) in enumerate([(sig, d1), (np.sqrt(3) * sig, d3)], start=1):
        m = nodes(s, k)
        for a in range(0, n, chunk):
            x = (u_main[a:a + chunk, :, None] * m[None, None, :]).reshape(min(chunk, n - a), -1)
            j = int(np.ceil(d * x.shape[1] - 1e-9)) - 1
            c = np.partition(x, j, axis=1)[:, j]
            costs[a:a + chunk, col] = (1 - d) * c + np.maximum(x - c[:, None], 0).mean(axis=1)
    choice = np.argmin(costs + np.array([0, 1e-12, 2e-12]) * od[:, None], axis=1)
    return {f"share_{lab}": float((choice == i).mean()) for i, lab in enumerate(["on_demand", "1yr", "3yr"])}


for r in node_rows:
    if r["sigma_1y"] >= 0.75:
        r.update({f"{k}_nodes_{key}": v for k in (50, 200) for key, v in s1_shares(r["sigma_1y"], k).items()})
pd.DataFrame(node_rows).to_csv(OUT / "s7_s1_nodes.csv", index=False)
out["S1_dominance"] = {"discount_spread": float(spread), "sigma_1y_bound_any_profile": sigma_star,
                      "flat_profile_threshold": thr, "by_sigma": node_rows}

# --- (e) Ties in mean usage at decile boundaries ----------------------------------------------------------------
mv = pd.Series(subs.mean_vcpu.values)
dec_first = pd.qcut(mv.rank(method="first"), 10, labels=False).values + 1
dec_avg = pd.qcut(mv.rank(method="average"), 10, labels=False, duplicates="drop").values + 1
out["decile_ties"] = {"n_subscriptions_sharing_a_mean_with_another": int(mv.duplicated(keep=False).sum()),
                      "n_assigned_to_another_decile_with_average_ranks": int((dec_first != dec_avg).sum())}
s_sorted = np.sort(u_main, axis=1)
for rule, dec in (("first", dec_first), ("average", dec_avg)):
    for name, d in REF.items():
        o = outcomes(u_main, commitment(s_sorted, d), d)
        cr = [float((o["c"][dec == q] > 0).mean()) for q in range(1, 11)]
        cov = [float(o["covered"][dec == q].sum() / o["od"][dec == q].sum()) for q in range(1, 11)]
        out["decile_ties"][f"{rule}_{name}"] = {
            "top_decile_share_of_savings": float(o["saving"][dec == 10].sum() / o["saving"].sum()),
            "top_decile_share_of_usage": float(o["od"][dec == 10].sum() / o["od"].sum()),
            "spearman_decile_vs_commit_rate": float(spearmanr(range(1, 11), cr).statistic),
            "spearman_decile_vs_coverage": float(spearmanr(range(1, 11), cov).statistic),
            "decile_commit_rates": cr}

# --- (f) Facts used in the text -----------------------------------------------------------------------------------
od = u_main.mean(axis=1)
R0 = od.sum()
cv = subs.cv.values
s = np.sort(u_main, axis=1)
facts = {"flat_cv_zero_n": int((cv == 0).sum()), "flat_cv_zero_usage_share": float(od[cv == 0].sum() / R0),
         "cv_below_0_05_n": int((cv < 0.05).sum()), "cv_below_0_05_usage_share": float(od[cv < 0.05].sum() / R0)}
for name, d in REF.items():
    o = outcomes(u_main, commitment(s, d), d)
    k = o["c"] > 0
    full = np.isclose(o["covered"], o["od"]) & k
    rate = safe_div(o["saving"], o["od"])
    facts[name] = {
        "coverage_among_committers": float(o["covered"][k].sum() / o["od"][k].sum()),
        "n_fully_covered": int(full.sum()),
        "fully_covered_saving_share_min": float(np.nanmin(rate[full])),
        "fully_covered_saving_below_half_d": int((rate[full] < d / 2).sum()),
        # Envelope theorem: R(d) = sum of bills at c*(d); dR/dd = -sum c*(d) between quantile jumps
        "envelope_dR_dd_numeric": float((outcomes(u_main, commitment(s, d + 1e-7), d + 1e-7)["bill"].sum()
                                         - o["bill"].sum()) / 1e-7 / R0),
        "envelope_minus_sum_c": float(-o["c"].sum() / R0),
    }
act = subs.active_days_1_15.values.astype(bool)
ua, ub = u_main[act, :360], u_main[act, 360:]
facts["usage_total_ratio_days16_30_over_1_15"] = float(ub.sum() / ua.sum())
facts["usage_per_hour_ratio_days16_30_over_1_15"] = float(ub.mean() / ua.mean())
out["facts"] = facts

write_json(out, OUT / "s7_robustness.json")
print(cons.round(4).T.to_string())
print(drange.round(4).T.to_string())
print(splits_df.round(4).to_string())
print(pd.DataFrame(node_rows).round(4).to_string())
print({k: v for k, v in out.items() if k in ("S1_dominance", "oos_losses", "decile_ties", "facts")})
