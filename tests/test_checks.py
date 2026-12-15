"""Checks of the archived tables, the theory and the step 8 diagnostics (post hoc)."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import ndtr, ndtri
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
from common import DERIVED, OUT, commitment, outcomes, reference_discounts
from s8_exact_checks import audit_panel


def table(stem):
    return pd.read_csv(OUT / (stem + ".csv"), float_precision="round_trip")


def read(stem):
    def reject(token):
        raise ValueError(token)

    return json.loads((OUT / (stem + ".json")).read_text(), parse_constant=reject)


def eq(x, y, tol=2e-11):
    np.testing.assert_allclose(x, y, rtol=0, atol=tol)


def test_strict_results_and_discount_inputs():
    for path in OUT.glob("*.json"):
        read(path.stem)
    rates = pd.read_csv(DERIVED / "aws_prices.csv")
    keys = ["instance_type", "product", "term", "purchase_option"]
    assert len(rates) == 192 and not rates.duplicated(keys).any()
    assert rates.groupby(keys[1:]).size().eq(8).all()
    hours = rates.term.map({"1yr": 8760, "3yr": 26280})
    eq(rates.hourly_fee + rates.upfront_fee.fillna(0) / hours, rates.effective_hourly)
    eq(1 - rates.effective_hourly / rates.on_demand, rates.discount)
    no = rates[rates.purchase_option == "No Upfront"]
    w = no.pivot(index=["instance_type", "term"], columns="product", values="discount")
    eq(w["Compute Savings Plan"], w["RI convertible"])
    eq(w["EC2 Instance Savings Plan"], w["RI standard"])
    ref = w.groupby(level=1)["Compute Savings Plan"].median()
    eq(ref, reference_discounts())
    for row in read("s7_robustness")["savings_plan_vs_reserved_instance"]:
        g = rates[(rates.term == row["term"]) & (rates.purchase_option == row["purchase_option"])]
        p = g.pivot(index="instance_type", columns="product", values="discount")
        eq(100 * (p[row["savings_plan"]] - p[row["reserved_instance"]]).abs().max(), row["max_abs_diff_pp"])
    print("List discount medians", ref.tolist())


def test_decile_reaggregation_and_repricing():
    s = read("s3_results")
    facts = read("s7_robustness")["facts"]
    for name, t in table("s3_deciles").groupby("reference"):
        q = s["reference_outcomes_main"][name]
        assert t.n.sum() == s["n_subscriptions"]
        eq(t.n @ t.commit_rate, s["B_committers_vs_not"][name]["commit"]["n"])
        eq(t.share_of_usage @ t.coverage, q["coverage"])
        eq(t.share_of_usage @ t.saving_share, q["saving_share"])
        eq(t.share_of_usage * t.saving_share / q["saving_share"], t.share_of_savings)
        eq(t.n @ t.share_never_idle, read("s5_posthoc")["never_idle_n"])
        eq(q["coverage"] / q["commit_usage_share"], facts[name]["coverage_among_committers"])
        eq(s[name] * q["coverage"] - q["breakage_revenue"], q["saving_share"])
        eq(-q["coverage"] / q["utilization"], facts[name]["envelope_minus_sum_c"])
        eq(facts[name]["envelope_dR_dd_numeric"], facts[name]["envelope_minus_sum_c"], 1e-8)
        for key in ["coverage", "commit_rate"]:
            eq(spearmanr(t.size_decile, t[key]).statistic, s[f"P2_{name}_spearman_decile_vs_{key}"])
        print(
            name,
            "committers, coverage, saving",
            t.n @ t.commit_rate,
            t.share_of_usage @ t.coverage,
            t.share_of_usage @ t.saving_share,
        )
    a, b = [s["reference_outcomes_main"][name] for name in ("d_1y", "d_3y")]
    gain = b["saving_share"] - a["saving_share"]
    price = (s["d_3y"] - s["d_1y"]) * a["coverage"] / a["utilization"]
    eq(price / gain, 0.974116990632345)
    print("Post hoc: total, repricing, resizing, repricing share", gain, price, gain - price, price / gain)


def test_three_grids_and_oos_trends():
    for spec in ("main", "R1", "R2"):
        g = table("s3_grid_" + spec)
        eq(g.d, np.arange(81) / 100)
        eq(g.revenue_ratio, 1 - g.discount_on_covered + g.breakage_revenue)
        eq(g.discount_on_covered, g.d * g.coverage)
        eq(g.saving_share, 1 - g.revenue_ratio)
        assert g.coverage.is_monotonic_increasing and g.utilization.iloc[1:].is_monotonic_decreasing
        assert g.saving_share.is_monotonic_increasing and g.commit_rate.is_monotonic_increasing
    o = table("s3_oos_grid")
    eq(o.gap_foresight_minus_realized, o.in_sample_bill_window_saving_share - o.realized_saving_share)
    eq(o.gap_planned_minus_realized, o.planned_saving_share - o.realized_saving_share)
    assert o.gap_foresight_minus_realized.min() >= -1e-12
    assert o.realized_revenue_ratio.iloc[1] > 1
    p = o[o.d > 0]
    cols = [
        "share_committers_losing",
        "share_all_losing",
        "gap_planned_minus_realized",
        "gap_foresight_minus_realized",
    ]
    rho = [spearmanr(p.d, p[c]).statistic for c in cols]
    s = read("s3_results")
    eq(
        rho,
        [
            s["P6_spearman_d_vs_" + k]
            for k in ("losing_share_committers", "losing_share_all_subscriptions", "gap", "gap_foresight")
        ],
    )
    steps = [
        (np.diff(p[cols[0]]) > 1e-12).sum(),
        (np.diff(p[cols[2]]) < -1e-12).sum(),
        (np.diff(p[cols[3]]) < -1e-12).sum(),
    ]
    assert steps == [22, 14, 18]
    print("Positive grid Spearman", rho, "reverse steps", list(map(int, steps)))


def test_oos_groups():
    s, loss = read("s3_results"), read("s7_robustness")["oos_losses"]
    t = table("s7_oos_splits")
    eq(t.foresight_saving_share - t.realized_saving_share, t.gap_foresight_minus_realized)
    eq(t.planned_saving_share - t.realized_saving_share, t.gap_planned_minus_realized)
    for _, group in t.groupby("split"):
        assert group.iloc[0].share_committers_losing > group.iloc[1].share_committers_losing
    fixed = loss["fixed_committers"]
    for name, expected in zip(("d_1y", "d_3y"), (250, 181)):
        r = s["F_" + name]
        eq(r["n_committers_losing"] / r["n_committers"], r["share_committers_losing"])
        assert r["n_committers_losing"] - loss[name]["losers_with_no_usage_days_16_30"] == expected
        for mode in ("planned", "realized", "foresight"):
            eq(r[mode + "_discount_on_covered"] - r[mode + "_breakage_revenue"], r[mode + "_saving_share"])
    assert fixed["n"] == s["F_d_1y"]["n_committers"]
    eq(fixed["n"] * fixed["share_losing_d_1y"], 293)
    eq(fixed["n"] * fixed["share_losing_d_3y"], 200)
    added = s["F_d_3y"]["n_committers"] - fixed["n"]
    nloss = s["F_d_3y"]["n_committers_losing"] - round(fixed["n"] * fixed["share_losing_d_3y"])
    assert (added, nloss) == (98, 51)
    print("Post hoc: additional committers, losses", added, nloss)
    print(
        t[
            [
                "split",
                "discount",
                "n_subscriptions",
                "gap_planned_minus_realized",
                "gap_foresight_minus_realized",
                "share_committers_losing",
            ]
        ].to_string(index=False)
    )


def test_sensitivity():
    a = table("s7_construction")
    for suffix in (
        "coverage",
        "saving_share",
        "revenue_ratio",
        "oos_realized",
        "top_decile_share_of_usage",
        "top_decile_share_of_savings",
        "commit_rate",
    ):
        x = a[["d_1y_" + suffix, "d_3y_" + suffix]]
        delta = (x - x.iloc[0]).abs().max() * 100
        print(suffix, "max deviations vs main, pp", delta.tolist())
        if suffix in ("coverage", "saving_share", "revenue_ratio"):
            assert delta.max() < 0.18
    for name in ["d_1y", "d_3y"]:
        eq(a[name + "_saving_share"] + a[name + "_revenue_ratio"], 1)
        b = table("s7_discount_range")
        eq(
            b[name + "_saving_share"],
            b[name + "_coverage"] * b[name + "_value"] * (1 - b[name + "_breakage_over_discount"]),
        )
    ties = read("s7_robustness")["decile_ties"]
    for rule in ["first", "average"]:
        t = ties[rule + "_d_1y"]
        eq(spearmanr(range(10), t["decile_commit_rates"]).statistic, t["spearman_decile_vs_commit_rate"])


def test_envelope_at_kink():
    u = np.array([[0.0, 1.0]])

    def value(d):
        return outcomes(u, commitment(u, d), d)["bill"][0]

    h = 1e-5
    eq((value(0.5) - value(0.5 - h)) / h, 0.0)
    eq((value(0.5 + h) - value(0.5)) / h, -1.0)


def test_dominance_and_midpoint_integration():
    d1, d3 = reference_discounts()
    k = np.sqrt(3)
    f = read("s7_robustness")["S1_dominance"]
    eq(2 * ndtri((1 + d3 - d1) / 2) / (k - 1), f["sigma_1y_bound_any_profile"])
    flat = (ndtri(d3) - ndtri(d1)) / (k - 1)
    eq(flat, f["flat_profile_threshold"]["continuous"])

    def g(s, x):
        return x * ndtr(-np.log(x) / s - s / 2) + ndtr(np.log(x) / s - s / 2)

    for r in f["by_sigma"]:
        s = r["sigma_1y"]
        if s == 0:
            continue
        x = np.exp(k * s * s / 2)
        eq(d3 - d1 + g(k * s, x) - g(s, x), r["min_H_continuous"])
        for n in (50, 200):
            z = ndtri((np.arange(n) + 0.5) / n)
            a, b = np.exp(s * z), np.exp(k * s * z)
            a, b = a / a.mean(), b / b.mean()
            corners = np.r_[0.0, 1 / a, 1 / b][:, None]
            vals = d3 - d1 + (np.minimum(1, corners * b) - np.minimum(1, corners * a)).mean(axis=1)
            eq(vals.min(), r[f"min_H_{n}_nodes"])
    for n in (50, 200, 1000, 4000):
        z = ndtri((np.arange(n) + 0.5) / n)

        def cost(s, d):
            x = np.exp(s * z)
            j = int(n * d)
            return (x[j + 1 :].sum() + (1 + j - n * d) * x[j]) / x.sum()

        root = brentq(lambda t: cost(t, d1) - cost(k * t, d3), 0.5, 1.5)
        eq(root, f["flat_profile_threshold"][f"{n}_nodes"])
        print("nodes, switch, costs at continuous switch", n, root, cost(flat, d1), cost(k * flat, d3))


def test_optimized_bound_post_hoc():
    d1, d3 = reference_discounts()
    z = ndtri(d1)
    for s in (0.1, 0.3, 0.5, 0.75, 0.8, 0.83, 0.84, 1.0, 1.25):
        t = np.sqrt(3) * s
        a = np.exp((t - s) * z + (t - s) ** 2 / 2)
        x0 = np.exp(s * s / 2 - s * z)
        x = np.r_[x0, np.logspace(-4, 4, 12001)]

        def saving(s, x, d):
            return x * ndtr(-np.log(x) / s - s / 2) - ndtr(-np.log(x) / s + s / 2) + d

        diff = a * saving(t, x / a, d3) - saving(s, x, d1)
        eq(diff.min(), a * (d3 - ndtr(z + t - s)))
        eq(diff[0], diff.min())


def test_rival_grid_and_switch_condition():
    rv = table("s4_rival_grid").set_index(["rival_discount", "switch_cost"])
    curves = table("s4_rival_revenue_curves")
    assert len(curves) == 16 * 81 and len(rv) == 16
    for (dr, sc), g in curves.groupby(["rival_discount", "switch_cost"]):
        row = rv.loc[dr, sc]
        eq(g.d, np.arange(81) / 100)
        best = g.loc[g.revenue_ratio.idxmax()]
        assert g.revenue_ratio.eq(best.revenue_ratio).sum() == 1
        eq(best.revenue_ratio, row.revenue_at_max)
        eq(best.d, row.revenue_max_d)
        eq(best.d, dr - sc + (0.01 if sc > 0 else 0))
        eq(1 - best.share_usage_staying, row.share_usage_leaving_at_max)
        at_net = g[g.d.eq(round(dr - sc, 2))].iloc[0]
        eq(1 - at_net.share_usage_staying, row.share_usage_leaving_at_d_rival_minus_switch)
        assert row.median_idle_leavers_d0 < row.median_idle_stayers_d0
        assert row.median_cv_leavers_d0 < row.median_cv_stayers_d0
    v = rv.reset_index()
    bound = (v.rival_discount - v.switch_cost) / (1 - v.switch_cost)
    mask = bound < v.revenue_max_d - 1e-12
    assert mask.sum() == 5 and (v.loc[mask, "share_usage_leaving_at_max"] == 0).all()
    print("Post hoc: grid choices above sufficient all-stay discount")
    print(
        v.assign(sufficient_discount=bound)
        .loc[mask, ["rival_discount", "switch_cost", "revenue_max_d", "sufficient_discount"]]
        .to_string(index=False)
    )
    u = np.array([[1.0] * 9 + [2.0] * 11])

    def bill(d):
        return outcomes(u, commitment(u, d), d)["bill"][0]

    assert commitment(u, 0.5)[0] > u.mean()
    eq(bill(0.4) - bill(0.5), 0.15)
    assert bill(0.4) - bill(0.5) < 0.1 * u.mean()


def test_panel_diagnostics_on_synthetic_profiles():
    u = np.full((1, 719), 24.0)
    u[0, 0] += 1 / 6
    f = audit_panel(u, reference_discounts(), (0, 360), (360, 719))
    assert f["d_1y"]["full_exact"] == 0 and f["d_1y"]["full_approx"] == 1
    u = np.array(
        [[1, 1, 1, 1, 0, 0], [0, 1, 1, 1, 1, 1], [0, 0, 1, 1, 0, 0], [2, 2, 2, 2, 1, 1]], dtype=float
    )
    f = audit_panel(u, (0.2, 0.6), (0, 4), (4, 6))
    assert f["d_3y"]["own"]["n"] == 4 and f["d_3y"]["fixed"]["n"] == 2
    assert f["d_1y"]["own"]["median_denominator_n"] == 1
    assert f["d_3y"]["fixed"]["median_denominator_n"] == 0
    assert f["d_3y"]["fixed"]["median_excess_over_on_demand"] is None


def test_step8_matches_archived_tables():
    s8, s3, s7 = read("s8_exact_checks"), read("s3_results"), read("s7_robustness")
    p = s8["panel"]
    assert p["active"] == table("s7_oos_splits").n_subscriptions.iloc[0]
    assert p["flat_exact"] == s7["facts"]["flat_cv_zero_n"] == p["flat_reconciliation"]["cv_equal_zero"]
    for name in ("d_1y", "d_3y"):
        q = p[name]
        assert q["full_exact"] + q["approx_but_not_exact"] == q["full_approx"]
        assert q["own"]["n"] == s3["F_" + name]["n_committers"]
        assert q["own"]["losing"] == s3["F_" + name]["n_committers_losing"]
        assert q["own"]["losing_zero_usage"] == s7["oos_losses"][name]["losers_with_no_usage_days_16_30"]
        eq(q["own"]["median_excess_over_on_demand"], s7["oos_losses"][name]["loss_share_of_own_bill_median"], 1e-9)
        assert q["fixed"]["n"] == s7["oos_losses"]["fixed_committers"]["n"]
        eq(q["fixed"]["losing"] / q["fixed"]["n"], s7["oos_losses"]["fixed_committers"]["share_losing_" + name], 1e-12)
    assert p["d_1y"]["full_approx"] == s7["facts"]["d_1y"]["n_fully_covered"]
    r = s8["repricing_decomposition"]
    eq(r["repricing"] + r["resizing_and_entry"], r["gain"])
    for row in s8["S2_sufficient_discount"]:
        assert row["share_usage_staying_at_sufficient"] == 1.0
        if row["below_grid_optimum"]:
            assert row["revenue_at_sufficient"] > row["revenue_at_max_grid"]
    assert sum(row["below_grid_optimum"] for row in s8["S2_sufficient_discount"]) == 5
