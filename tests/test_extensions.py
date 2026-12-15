"""Price-code fee components, step 8 counts, and step 9 (post hoc) on synthetic profiles and against the archived
tables, with edge cases and two rounding cases in the S2 search at the end."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import brentq
from scipy.special import ndtr, ndtri

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
from common import OUT, check_ri_components, commitment, outcomes, reference_discounts
from s9_extensions import (LevelPanel, RivalPanel, common_path_min_gain, flat_costs, loss_groups,
                               repricing_both_orders)


def read(stem):
    def reject(token):
        raise ValueError(token)

    return json.loads((OUT / (stem + ".json")).read_text(), parse_constant=reject)


def table(stem):
    return pd.read_csv(OUT / (stem + ".csv"), float_precision="round_trip")


def eq(x, y, tol=2e-11):
    np.testing.assert_allclose(x, y, rtol=0, atol=tol)


def test_ri_fee_components():
    ok = {("m5.large", "1yr", "No Upfront", "standard"): {"Hrs": 0.06, "vcpu": 2},
          ("m5.large", "1yr", "Partial Upfront", "standard"): {"Hrs": 0.03, "Quantity": 252.0, "vcpu": 2},
          ("m5.large", "1yr", "All Upfront", "standard"): {"Hrs": 0.0, "Quantity": 500.0, "vcpu": 2}}
    check_ri_components(ok)
    bad = [("Partial Upfront", lambda v: v.pop("Quantity")), ("Partial Upfront", lambda v: v.pop("Hrs")),
           ("No Upfront", lambda v: v.pop("Hrs")), ("All Upfront", lambda v: v.pop("Quantity")),
           ("All Upfront", lambda v: v.update(Hrs=0.01))]
    for option, damage in bad:
        ri = {k: dict(v) for k, v in ok.items()}
        damage(ri[("m5.large", "1yr", option, "standard")])
        with pytest.raises(ValueError):
            check_ri_components(ri)
    with pytest.raises(ValueError):
        check_ri_components({("m5.large", "1yr", "Some Upfront", "standard"): {"Hrs": 0.1}})


def test_step8_separates_lower_and_better():
    rows = read("s8_exact_checks")["S2_sufficient_discount"]
    keys = {(r["rival_discount"], r["switch_cost"]) for r in rows}
    assert len(rows) == len(keys) == 12
    assert all(r["share_usage_staying_at_sufficient"] == 1.0 for r in rows)
    beat = [r for r in rows if r["beats_grid_revenue"]]
    assert len(beat) == 6 and sum(r["below_grid_optimum"] for r in beat) == 5
    assert all(r["beats_grid_revenue"] for r in rows if r["below_grid_optimum"])
    assert [(r["rival_discount"], r["switch_cost"]) for r in beat if not r["below_grid_optimum"]] == [(0.3, 0.05)]
    p = read("s8_exact_checks")["panel"]
    assert p["d_3y"]["paired_losers"]["n"] == 180 and p["d_3y"]["paired_losers"]["median_denominator_n"] == 137
    eq(p["paired_share_loss_lower_at_d_3y"], 100 / 137, 1e-12)
    assert p["losing_only_at_d_1y"]["n_positive_usage"] == 113


def test_step9_loss_groups_match_archive():
    g, s8 = read("s9_extensions")["loss_groups_held_fixed"], read("s8_exact_checks")["panel"]
    both = g["losers_at_both"]
    assert (g["losers_at_d_1y"]["n"], g["losers_at_d_3y"]["n"], both["n"]) == (250, 181, 137)
    assert g["losers_at_d_1y"]["n"] == s8["d_1y"]["own"]["median_denominator_n"]
    assert g["losers_at_d_3y"]["n"] == s8["d_3y"]["own"]["median_denominator_n"]
    eq(g["losers_at_d_1y"]["median_at_d_1y"], s8["d_1y"]["own"]["median_excess_over_on_demand"], 1e-12)
    eq(g["losers_at_d_3y"]["median_at_d_3y"], s8["d_3y"]["own"]["median_excess_over_on_demand"], 1e-12)
    eq(both["median_at_d_1y"], s8["d_1y"]["paired_losers"]["median_excess_over_on_demand"], 1e-12)
    eq(both["median_at_d_3y"], s8["d_3y"]["paired_losers"]["median_excess_over_on_demand"], 1e-12)
    assert (both["lose_less_at_d_3y"], both["lose_same_at_d_3y"], both["lose_more_at_d_3y"]) == (100, 0, 37)
    assert both["same_commitment"] == both["same_commitment_lose_less"] == 74
    assert both["same_commitment"] + both["larger_commitment"] == 137 and both["larger_commitment_lose_less"] == 26
    assert both["n_including_zero_usage"] == s8["d_3y"]["paired_losers"]["n"]
    assert g["losing_only_at_d_1y"]["n_positive_usage"] == s8["losing_only_at_d_1y"]["n_positive_usage"]
    only3 = g["losing_only_at_d_3y"]
    assert only3["n"] == 251 - 180 and only3["n_new_committers"] == 51
    oos = read("s3_results")
    assert only3["n"] + both["n_including_zero_usage"] == oos["F_d_3y"]["n_committers_losing"]
    splits = table("s7_oos_splits").iloc[:2]
    eq([g["total_overpayment_share_of_on_demand_d_1y"], g["total_overpayment_share_of_on_demand_d_3y"]],
       splits.total_loss_over_on_demand_bill.to_numpy(), 1e-12)


def test_step9_holdout_gap_table():
    gap, arch = table("s9_holdout_gap"), table("s7_oos_splits")
    assert list(gap.split) == list(arch.split) and list(gap.discount) == list(arch.discount)
    eq(gap.gap_pp / 100, arch.gap_foresight_minus_realized, 1e-12)
    eq(gap.above_pp + gap.below_pp, gap.gap_pp, 1e-10)
    assert (gap.above_n + gap.below_n + gap.same_n == arch.n_subscriptions).all()
    assert (gap.top_1pct_n == np.ceil(arch.n_subscriptions * 0.01)).all()
    change = read("s9_extensions")["holdout_gap_change_d_1y_to_d_3y"]
    assert all(c["change_below_pp"] > 0 for c in change)
    eq(change[0]["change_above_pp"] + change[0]["change_below_pp"], change[0]["change_gap_pp"], 1e-10)


def test_repricing_orders():
    r, s8 = read("s9_extensions")["repricing_both_orders"], read("s8_exact_checks")["repricing_decomposition"]
    eq(r["price_first"]["price"], s8["repricing"], 1e-12)
    eq(r["gain"], s8["gain"], 1e-12)
    eq(r["price_first"]["quantity_resizing"] + r["price_first"]["quantity_entry"], r["price_first"]["quantity"], 1e-12)
    assert r["quantity_first"]["quantity"] < 0 < r["price_first"]["quantity"]
    rng = np.random.default_rng(0)
    u = rng.gamma(0.7, 3.0, size=(40, 97)) * (rng.random((40, 97)) > 0.2)
    u[:5] = 0.0
    u[:5, :60] = 1.0  # idle 37 of 97 hours: these commit only at the higher discount
    d1, d3 = 0.27, 0.49
    x = repricing_both_orders(u, d1, d3)
    c1, c3 = commitment(np.sort(u, axis=1), d1), commitment(np.sort(u, axis=1), d3)
    assert (c1[:5] == 0).all() and (c3[:5] > 0).all() and x["price_first"]["quantity_entry"] > 0
    eq(x["price_first"]["price"], (d3 - d1) * c1.sum() / u.mean(axis=1).sum(), 1e-12)
    eq(x["price_first"]["price"] + x["price_first"]["quantity"], x["gain"], 1e-12)
    eq(x["quantity_first"]["price"] + x["quantity_first"]["quantity"], x["gain"], 1e-12)


def test_continuous_s2_on_small_panel():
    rng = np.random.default_rng(1)
    u = rng.gamma(1.2, 2.0, size=(25, 60)) * (rng.random((25, 60)) > 0.15)
    u[:4] = u[:4, :1]  # flat profiles
    u = np.maximum(u, 0.0)
    u[u.sum(axis=1) == 0, 0] = 1.0
    p = RivalPanel(u)
    s = np.sort(u, axis=1)
    for dr, sc in ((0.3, 0.0), (0.3, 0.05), (0.4, 0.1)):
        # the bill identity behind the search matches the model's own commitment and bill
        for d in (0.05, 0.123, dr):
            eq((p.total - p.saving(d)) / p.T, outcomes(u, commitment(s, d), d)["bill"], 1e-10)
        d_opt, rev, kept, left, _, _ = p.optimum(dr, sc)
        fine = np.linspace(0, 0.8, 16001)
        best_fine = max(p.evaluate(d, dr, sc, eps=0.0)[0] for d in fine)
        assert rev >= best_fine - 1e-12
        eq(p.evaluate(d_opt, dr, sc, eps=0.0)[0], rev, 1e-11)
    c = table("s9_s2_continuous")
    pos = c[c.switch_cost > 0]
    assert len(c) == 16 and (pos.gain_over_grid_pp > 0).all() and (pos.optimum_n_leaving > 0).all()
    eq(c[c.switch_cost == 0].optimum_d, c[c.switch_cost == 0].rival_discount, 1e-12)
    assert (pos.n_marginal == 1).all() and (pos.sufficient_revenue <= pos.optimum_revenue + 1e-12).all()
    grid = table("s4_rival_grid").sort_values(["rival_discount", "switch_cost"]).reset_index(drop=True)
    eq(c.grid_revenue, grid.revenue_at_max, 1e-12)
    eq(c.grid_d, grid.revenue_max_d, 1e-12)


def test_common_path_s1():
    d1, d3 = reference_discounts()
    sigmas = [0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.25]
    gains = [common_path_min_gain(s, d1, d3) for s in sigmas]
    assert all(g > 0 for g in gains) and all(np.diff(gains) < 0)
    # the closed-form minimum is attained at x = 1/q1
    s = 1.0
    r = s * np.sqrt([1.0, 2.0, 3.0])
    y1 = s * ndtri(d1) - s * s / 2
    yb = brentq(lambda y: np.mean(ndtr(y / r - r / 2)) - ndtr(y1 / s - s / 2), -150, 100, xtol=1e-14)
    a = np.exp(yb - y1)

    def g(x, rr):
        return x * ndtr(-np.log(x) / rr - rr / 2) + ndtr(np.log(x) / rr - rr / 2)

    x0 = np.exp(-y1)
    G0 = a * (np.mean([g(x0 / a, rr) for rr in r]) - (1 - d3)) - (g(x0, s) - (1 - d1))
    eq(G0, common_path_min_gain(s, d1, d3), 1e-12)
    # flat profile: original threshold at 0.8304; common-path crossing near 1.5735
    crit = (ndtri(d3) - ndtri(d1)) / (np.sqrt(3) - 1)
    fa, fo, _ = flat_costs(crit, d1, d3)
    eq(fa, fo, 1e-12)
    f = lambda s: flat_costs(s, d1, d3)[0] - flat_costs(s, d1, d3)[2]
    assert f(1.5) > 0 > f(1.6)
    eq(common_path_min_gain(brentq(f, 1.0, 2.0, xtol=1e-13), d1, d3), 0.0, 1e-9)
    t = table("s9_s1_common_path")
    assert (t.common_path_n_1y == 0).all()
    assert (t[t.planned_grid].original_n_1y == 0).all()
    assert t.loc[t.sigma_1y == 1.0, "original_n_1y"].iloc[0] == 5201
    assert (t.original_n_on_demand == t.common_path_n_on_demand).all()
    eq(t.loc[t.sigma_1y == 0, "original_saving"], t.loc[t.sigma_1y == 0, "nodes50_saving"], 1e-12)
    assert (t.common_path_saving >= t.original_saving - 1e-12).all()


def test_edge_cases():
    # equal losses at both discounts count as neither less nor more
    u = np.array([[1.0, 1.0, 2.0, 2.0, 0.125, 0.125]])
    g = loss_groups(u, 0.25, 0.625, choose=(0, 4), bill=(4, 6))["losers_at_both"]
    assert (g["lose_less_at_d_3y"], g["lose_same_at_d_3y"], g["lose_more_at_d_3y"]) == (0, 1, 0)
    # no subscription commits: the bill is on demand
    eq(LevelPanel(np.array([[0.0, 0.0, 1.0]])).cost(0.2656, [0.5]), [1 / 3], 1e-15)
    # two flat subscriptions with the same threshold (d_r - s): both are marginal and both stay at the optimum,
    # whatever the window length, so floating-point error does not split the tie
    for T in (2, 4, 7, 97, 719):
        for loads, dr, sc in (((1.0, 3.0), 0.3, 0.05), ((1.0, 7.0), 0.2, 0.02)):
            p = RivalPanel(np.repeat(np.array(loads)[:, None], T, axis=1))
            d, rev, kept, left, _, marginal = p.optimum(dr, sc)
            eq(d, dr - sc, 1e-12)
            eq(rev, 1 - dr + sc, 1e-12)
            assert left == 0 and kept == 1.0 and len(marginal) == 2


def test_s2_rounding_cases():
    # a target that is zero in exact arithmetic (S(0.2) = 0.4 = 5% of a total of 8) but 1.1e-16 in floating point:
    # the second subscription is indifferent at d = 0, so both stay and revenue equals the on-demand bill
    p = RivalPanel(np.array([[20.0] * 6 + [580.0], [0.0, 1.0, 1.0, 1.0, 1.0, 2.0, 2.0]]))
    d, rev, kept, left, _, marginal = p.optimum(0.2, 0.05)
    assert d == 0.0 and left == 0 and len(marginal) == 0
    eq(rev, 1.0, 1e-15)
    # a bill only 4.5e-12 above the rival's for a subscription whose threshold is 0.2: at the optimum d = 0.05 it
    # leaves; a relative tolerance on bills would have kept it
    p = RivalPanel(np.array([[20.0] * 4 + [420.0], [0.0, 1.00000000001, 3.0, 3.0, 3.0]]))
    d, rev, kept, left, _, marginal = p.optimum(0.3, 0.05)
    eq(d, 0.05, 1e-15)
    eq(rev, 495 / 510.00000000001, 1e-12)
    assert left == 1 and list(marginal) == [0]
    eq(p.evaluate(d, 0.3, 0.05, eps=0.0)[0], rev, 1e-12)
