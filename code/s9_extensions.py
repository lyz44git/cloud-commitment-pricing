"""Step 9 (post hoc, added on 2026-12-14): extensions. Reads data/derived and the outputs of
steps 1-8. None of these analyses is in the plan; all describe the model on this panel, not customer behaviour.

(a) Losses at the two reference discounts with the group held fixed: the lower-discount losers, the
    higher-discount losers and the losers at both, each billed at both discounts; why the losers at both lose
    more or less (same or larger commitment); the losers at only one discount.
(b) The perfect-foresight shortfall in each holdout split, split by whether the commitment chosen on the
    training window is above or below the commitment that is optimal on the billing window; how concentrated
    the shortfall is.
(c) The change in savings between the two reference discounts, split in both orders (price first, quantity first).
(d) S2 over all discounts, not only the 0.01 grid: the revenue-maximising discount, and what rounding it does.
(e) S1 on a common three-year path: one-year contracts renewed each year at the level seen in the previous
    year against a three-year contract sized once, both under continuous integration.

Writes output/s9_extensions.json, output/s9_holdout_gap.csv, output/s9_s2_continuous.csv and
output/s9_s1_common_path.csv. No earlier table is changed.
"""
import json

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import ndtr, ndtri

from common import CONFIG, OUT, T_USE, commitment, outcomes, load_panel, reference_discounts, write_json

EPS = 1e-9  # economic tolerance per hour for losses and switching, as in steps 3, 4 and 8
FTOL = 1e-12  # floating-point tolerance on discounts: adjacent S2 thresholds at most this far apart are one candidate


def share(a, b):
    """a / b, or NaN (written as null) when the denominator is zero."""
    return float(a / b) if b != 0 else float("nan")


def median(x):
    return float(np.median(x)) if len(x) else float("nan")


# --- (a) loss groups held fixed ------------------------------------------------------------------------------
def loss_groups(u, d1, d3, choose=(0, 360), bill=(360, T_USE)):
    a, b = u[:, slice(*choose)], u[:, slice(*bill)]
    act = a.sum(axis=1) > 0
    a, b = a[act], b[act]
    sa = np.sort(a, axis=1)
    c = {k: commitment(sa, d) for k, d in (("d_1y", d1), ("d_3y", d3))}
    loss = {k: -outcomes(b, c[k], d)["saving"] for k, d in (("d_1y", d1), ("d_3y", d3))}
    base = b.mean(axis=1)
    pos = base > 0
    lose = {k: (c[k] > 0) & (loss[k] > EPS) for k in c}
    rel = {k: np.where(pos, np.maximum(loss[k], 0) / np.where(pos, base, 1), np.nan) for k in c}
    assert np.all(c["d_3y"][c["d_1y"] > 0] > 0)  # same training window: the lower-discount committers commit again

    def med(group):
        return {k: median(rel[k][group]) for k in rel}

    groups = {"losers_at_d_1y": lose["d_1y"] & pos, "losers_at_d_3y": lose["d_3y"] & pos,
              "losers_at_both": lose["d_1y"] & lose["d_3y"] & pos}
    out = {"tolerance": EPS, "measure": "max(bill - on-demand bill, 0) / on-demand bill in the billing window, "
           "zero when the subscription saves; subscriptions with positive billing-window usage"}
    for name, g in groups.items():
        out[name] = {"n": int(g.sum()), "median_at_d_1y": med(g)["d_1y"], "median_at_d_3y": med(g)["d_3y"]}
    both = groups["losers_at_both"]
    same_c = np.isclose(c["d_3y"], c["d_1y"], rtol=0, atol=1e-12)
    less, more = loss["d_3y"] < loss["d_1y"] - EPS, loss["d_3y"] > loss["d_1y"] + EPS
    out["losers_at_both"].update({
        "n_including_zero_usage": int((lose["d_1y"] & lose["d_3y"]).sum()),
        "lose_less_at_d_3y": int((both & less).sum()), "lose_same_at_d_3y": int((both & ~less & ~more).sum()),
        "lose_more_at_d_3y": int((both & more).sum()),
        "same_commitment": int((both & same_c).sum()), "same_commitment_lose_less": int((both & same_c & less).sum()),
        "larger_commitment": int((both & ~same_c).sum()),
        "larger_commitment_lose_less": int((both & ~same_c & less).sum()),
        "median_change_in_relative_excess_pp": 100 * median(rel["d_3y"][both] - rel["d_1y"][both]),
    })
    only1 = lose["d_1y"] & ~lose["d_3y"]
    only3 = lose["d_3y"] & ~lose["d_1y"]
    over3 = np.where(lose["d_3y"], loss["d_3y"], 0)
    out["losing_only_at_d_1y"] = {"n": int(only1.sum()), "n_positive_usage": int((only1 & pos).sum()),
                                  "median_at_d_1y": median(rel["d_1y"][only1 & pos])}
    out["losing_only_at_d_3y"] = {"n": int(only3.sum()), "n_positive_usage": int((only3 & pos).sum()),
                                  "n_new_committers": int((only3 & (c["d_1y"] == 0)).sum()),
                                  "median_at_d_3y": median(rel["d_3y"][only3 & pos]),
                                  "share_of_total_overpayment_at_d_3y": share(over3[only3].sum(), over3.sum())}
    for k in c:
        over = np.where(lose[k], loss[k], 0)
        out["total_overpayment_share_of_on_demand_" + k] = share(over.sum(), base.sum())
    return out


# --- (b) perfect-foresight shortfall: above or below the hindsight-optimal commitment ------------------------
def holdout_gap(u, d1, d3):
    splits = {"days 1-15 -> 16-30 (planned split)": ((0, 360), (360, T_USE)),
              "days 16-30 -> 1-15 (reversed)": ((360, T_USE), (0, 360)),
              "days 1-7 -> 8-30": ((0, 168), (168, T_USE))}
    archived = pd.read_csv(OUT / "s7_oos_splits.csv").set_index(["split", "discount"])
    rows = []
    for label, (ch, bi) in splits.items():
        a, b = u[:, slice(*ch)], u[:, slice(*bi)]
        act = a.sum(axis=1) > 0
        a, b = a[act], b[act]
        sa, sb = np.sort(a, axis=1), np.sort(b, axis=1)
        total = b.mean(axis=1).sum()
        k = int(np.ceil(0.01 * len(a)))
        for name, d in (("d_1y", d1), ("d_3y", d3)):
            c, f = commitment(sa, d), commitment(sb, d)
            gap = outcomes(b, c, d)["bill"] - outcomes(b, f, d)["bill"]
            assert gap.min() > -1e-10
            ref = archived.loc[(label, name)]
            assert abs(gap.sum() / total - ref.gap_foresight_minus_realized) < 1e-12
            above, below = c > f, c < f
            assert gap[~(above | below)].sum() == 0
            top_gap = np.argsort(-gap, kind="stable")[:k]
            top_size = np.argsort(-a.mean(axis=1), kind="stable")[:k]
            rows.append({
                "split": label, "discount": name, "n_subscriptions": int(len(a)),
                "gap_pp": 100 * gap.sum() / total,
                "above_n": int(above.sum()), "above_pp": 100 * gap[above].sum() / total,
                "below_n": int(below.sum()), "below_pp": 100 * gap[below].sum() / total,
                "same_n": int((~(above | below)).sum()), "top_1pct_n": k,
                "top_1pct_by_ex_post_gap_share": share(gap[top_gap].sum(), gap.sum()),
                "top_1pct_by_training_usage_share": share(gap[top_size].sum(), gap.sum()),
            })
    df = pd.DataFrame(rows)
    change = []
    for label, g in df.groupby("split", sort=False):
        lo, hi = g.iloc[0], g.iloc[1]
        dg, da, db = hi.gap_pp - lo.gap_pp, hi.above_pp - lo.above_pp, hi.below_pp - lo.below_pp
        change.append({"split": label, "change_gap_pp": dg, "change_above_pp": da, "change_below_pp": db,
                       "below_share_of_change": share(db, dg)})
    return df, change


# --- (c) repricing split in both orders ---------------------------------------------------------------------
def repricing_both_orders(u, d1, d3):
    s = np.sort(u, axis=1)
    c1, c3 = commitment(s, d1), commitment(s, d3)
    R0 = u.mean(axis=1).sum()

    def saving(c, d):
        return outcomes(u, c, d)["saving"].sum() / R0

    gain = saving(c3, d3) - saving(c1, d1)
    price_first = saving(c1, d3) - saving(c1, d1)
    entry = c1 == 0
    c_resize = np.where(entry, 0, c3)  # existing committers move to c3; entrants stay at zero
    resize = saving(c_resize, d3) - saving(c1, d3)
    quantity_first = saving(c3, d1) - saving(c1, d1)
    return {
        "gain": gain,
        "price_first": {"price": price_first, "quantity": gain - price_first, "price_share": share(price_first, gain),
                        "quantity_resizing": resize, "quantity_entry": gain - price_first - resize},
        "quantity_first": {"quantity": quantity_first, "price": gain - quantity_first,
                           "price_share": share(gain - quantity_first, gain)},
    }


# --- (d) S2 over all discounts -------------------------------------------------------------------------------
class RivalPanel:
    """Optimal bills over continuous d. saving(d) = T * integral_0^d Q(v) dv for the empirical quantile function
    Q used by common.commitment, so the bill at d is total - saving(d) (in vCPU-hours over the window)."""

    def __init__(self, u):
        self.x = np.sort(u, axis=1)
        self.n, self.T = self.x.shape
        self.prefix = np.c_[np.zeros(self.n), self.x.cumsum(axis=1)]
        self.total = self.prefix[:, -1]
        self.R0 = self.total.sum()
        # bound on the rounding error of a computed saving or bill: sums of at most T + 2 terms, none above total
        self.err = (self.T + 8) * np.finfo(float).eps * self.total

    def saving(self, d):
        k = min(int(self.T * d), self.T - 1)
        return self.prefix[:, k] + (self.T * d - k) * self.x[:, k]

    def evaluate(self, d, dr, s, eps=EPS):
        """Revenue ratio, usage share kept and number leaving at discount d, on the same basis as step 4
        (eps: economic tolerance per hour, as in steps 3, 4 and 8)."""
        bill = self.total - self.saving(d)
        stay = bill <= self.total - self.saving(dr) + s * self.total + eps * self.T
        return bill[stay].sum() / self.R0, self.total[stay].sum() / self.R0, int((~stay).sum())

    def optimum(self, dr, s, eps=0.0):
        """Each subscription stays for d at or above its threshold; between thresholds revenue does not rise, so
        the maximum over d in [0, 1] is at zero or at a threshold. Ties stay (eps = 0) unless eps is given. A target
        within rounding error of zero is a tie, so its threshold is zero. Adjacent thresholds at most FTOL apart
        are one candidate, evaluated at the group's largest threshold; the stayers are the subscriptions up to it
        in threshold order. Their bills are then checked against the rival's, to rounding error, and the revenue
        recomputed from the bills."""
        target = self.saving(dr) - s * self.total - eps * self.T
        th = np.zeros(self.n)
        idx = np.flatnonzero(target > self.err)
        if s == 0 and eps == 0:
            th[idx] = dr
        else:
            k = (self.prefix[:, 1:] < target[:, None]).sum(axis=1)[idx]
            th[idx] = (k + (target[idx] - self.prefix[idx, k]) / self.x[idx, k]) / self.T
        order = np.argsort(th, kind="stable")
        cand = th[order]
        last = np.r_[np.diff(cand) > FTOL, True]
        cell = np.minimum(np.floor(cand * self.T).astype(int), self.T - 1)
        rev = np.full(self.n, -np.inf)
        for k in np.unique(cell):
            m = (cell == k) & last
            intercept = (self.total - self.prefix[:, k])[order].cumsum()
            slope = self.x[order, k].cumsum()
            rev[m] = (intercept[m] - (self.T * cand[m] - k) * slope[m]) / self.R0
        w = int(rev.argmax())
        d = float(cand[w])
        stay = np.zeros(self.n, bool)
        stay[order[:w + 1]] = True
        bill = self.total - self.saving(d)
        excess = bill - (self.total - self.saving(dr) + s * self.total + eps * self.T)  # above zero: prefers the rival
        assert (excess[stay] <= self.err[stay]).all() and (excess[~stay] > -self.err[~stay]).all()
        assert abs(bill[stay].sum() / self.R0 - rev[w]) < 1e-11
        first = np.flatnonzero(np.r_[True, last[:-1]])  # first index of each candidate group
        start = first[first <= w].max()
        marginal = np.sort(order[start:w + 1]) if d > 0 else np.array([], int)
        kept = float(self.total[stay].sum() / self.R0)
        return d, float(rev[w]), kept, int((~stay).sum()), float(cand[-1]), marginal


def s2_continuous(u):
    p = RivalPanel(u)
    curves = pd.read_csv(OUT / "s4_rival_revenue_curves.csv")
    rows, marginal_ids = [], []
    for (dr, s), g in curves.groupby(["rival_discount", "switch_cost"]):
        g = g.sort_values("d")
        rec = np.array([p.evaluate(d, dr, s)[:2] for d in g.d])
        assert np.abs(rec - g[["revenue_ratio", "share_usage_staying"]].to_numpy()).max() < 1e-10
        best = g.iloc[int(rec[:, 0].argmax())]
        bound = (dr - s) / (1 - s)
        rb, kb, nb = p.evaluate(bound, dr, s)
        assert nb == 0
        d, rev, kept, left, retain_all, marg = p.optimum(dr, s)
        d_eps, rev_eps, _, left_eps, _, _ = p.optimum(dr, s, eps=EPS)
        assert abs(rev - rev_eps) < 1e-9 and left == left_eps
        rounded = round(d, 4)
        if s > 0:
            marginal_ids.extend(int(i) for i in marg)
        rows.append({
            "rival_discount": dr, "switch_cost": s, "grid_d": float(best.d), "grid_revenue": float(best.revenue_ratio),
            "sufficient_d": bound, "sufficient_revenue": rb,
            "sufficient_below_grid": bool(bound < best.d - 1e-12),
            "sufficient_beats_grid_revenue": bool(rb > best.revenue_ratio + 1e-12),
            "lowest_d_keeping_all": retain_all, "optimum_d": d, "optimum_revenue": rev,
            "gain_over_grid_pp": 100 * (rev - float(best.revenue_ratio)),
            "optimum_usage_kept": kept, "optimum_n_leaving": left, "n_marginal": int(len(marg)),
            "rounded_d_basis_point": rounded, "rounded_revenue": p.evaluate(rounded, dr, s)[0],
        })
    df = pd.DataFrame(rows)
    pos = df[df.switch_cost > 0]
    summary = {
        "n_positive_cost_cells": int(len(pos)),
        "sufficient_keeps_all_cells": int(len(pos)),
        "sufficient_below_grid_cells": int(pos.sufficient_below_grid.sum()),
        "sufficient_beats_grid_revenue_cells": int(pos.sufficient_beats_grid_revenue.sum()),
        "sufficient_beats_grid_and_below_grid_cells":
            int((pos.sufficient_beats_grid_revenue & pos.sufficient_below_grid).sum()),
        "zero_cost_cells_optimum_equals_rival": int(np.isclose(df[df.switch_cost == 0].optimum_d,
                                                               df[df.switch_cost == 0].rival_discount).sum()),
        "positive_cost_gain_pp_min": float(pos.gain_over_grid_pp.min()),
        "positive_cost_gain_pp_max": float(pos.gain_over_grid_pp.max()),
        "positive_cost_usage_kept_min": float(pos.optimum_usage_kept.min()),
        "positive_cost_n_leaving_max": int(pos.optimum_n_leaving.max()),
        "positive_cost_cells_one_marginal_subscription": int((pos.n_marginal == 1).sum()),
        "most_cells_sharing_one_marginal_subscription": int(np.bincount(marginal_ids).max()),
        "cells_rounded_revenue_below_grid": int((pos.rounded_revenue < pos.grid_revenue).sum()),
    }
    return df, summary


# --- (e) S1 on a common three-year path ----------------------------------------------------------------------
class LevelPanel:
    """Each subscription's hourly profile as distinct positive levels with weights, plus its idle share."""

    def __init__(self, u):
        self.u = u
        n, T = u.shape
        x = np.sort(u, axis=1)
        rows, starts = np.where(np.c_[np.ones(n, bool), np.diff(x, axis=1) != 0])
        levels = x[rows, starts]
        run = np.diff(np.r_[rows * T + starts, n * T])
        pos = levels > 0
        self.ids, self.logx, self.w = rows[pos], np.log(levels[pos]), run[pos] / T
        self.n = n
        self.mu = u.mean(axis=1)
        self.idle = (u == 0).mean(axis=1)
        assert np.allclose(self.sum(self.w), 1 - self.idle, atol=1e-12)

    def sum(self, v):
        return np.bincount(self.ids, weights=v, minlength=self.n)

    def cost(self, d, vols):
        """Minimised expected hourly bill when usage is the profile times M, M an equal mixture of
        LogNormal(-r^2/2, r) over r in vols. Optimal c solves P(uM <= c) = d; the bill then equals E[uM 1{uM > c}]."""
        if max(vols) == 0:
            c = commitment(np.sort(self.u, axis=1), d)
            return outcomes(self.u, c, d)["bill"]
        active = self.idle < d
        if not active.any():  # no one commits
            return self.mu.copy()

        def cdf(y):
            v = y[self.ids] - self.logx
            return self.idle + self.sum(self.w * sum(ndtr(v / r + r / 2) for r in vols) / len(vols))

        lo, hi = np.full(self.n, -75.0), np.full(self.n, 40.0)
        for _ in range(60):
            mid = (lo + hi) / 2
            below = cdf(mid) < d
            lo, hi = np.where(below, mid, lo), np.where(below, hi, mid)
        y = (lo + hi) / 2
        assert np.abs(cdf(y)[active] - d).max() < 1e-11
        v = self.logx - y[self.ids]
        tail = self.sum(self.w * np.exp(self.logx) * sum(ndtr(v / r + r / 2) for r in vols) / len(vols))
        return np.where(active, tail, self.mu)


def flat_costs(s, d1, d3):
    """Per unit of usage, flat profile: annual renewal, original three-year, common-path three-year."""
    r = s * np.sqrt([1.0, 2.0, 3.0])
    y = brentq(lambda y: np.mean(ndtr(y / r + r / 2)) - d3, -75, 40, xtol=1e-14)
    return ndtr(s - ndtri(d1)), ndtr(np.sqrt(3) * s - ndtri(d3)), float(np.mean(ndtr(r / 2 - y / r)))


def common_path_min_gain(s, d1, d3):
    """Minimum over x = u/c of the per-unit saving of a rescaled three-year commitment over a one-year commitment
    on the common path (the scaling check in docs/analytical_checks.md). Positive means three years dominates."""
    r = s * np.sqrt([1.0, 2.0, 3.0])
    y1 = s * ndtri(d1) - s * s / 2
    h1 = ndtr(y1 / s - s / 2)
    yb = brentq(lambda y: np.mean(ndtr(y / r - r / 2)) - h1, -150, 100, xtol=1e-14)
    a = np.exp(yb - y1)

    def g(x, rr):
        return x * ndtr(-np.log(x) / rr - rr / 2) + ndtr(np.log(x) / rr - rr / 2)

    xs = np.exp(-y1) * np.exp(np.linspace(-11, 11, 20001))
    G = a * (np.mean([g(xs / a, rr) for rr in r], axis=0) - (1 - d3)) - (g(xs, s) - (1 - d1))
    closed = a * (d3 - np.mean(ndtr(yb / r + r / 2)))
    assert G.min() >= closed - 1e-10
    return float(closed)


def s1_common_path(u, d1, d3):
    lp = LevelPanel(u)
    mu = lp.mu
    planned = {r["sigma_1y"]: r["expected_saving_share"]
               for r in json.loads((OUT / "s4_results.json").read_text())["S1_summary"]}
    nodes = pd.concat([pd.read_csv(OUT / f) for f in ("s4_term_choice.csv", "s5_posthoc_term.csv")])
    sigmas = sorted(nodes.sigma_1y.unique())
    crit = (ndtri(d3) - ndtri(d1)) / (np.sqrt(3) - 1)
    rows = []
    for s in sigmas:
        annual = lp.cost(d1, [s])
        r = s * np.sqrt([1.0, 2.0, 3.0])
        original3 = lp.cost(d3, [r[-1]])
        common3 = lp.cost(d3, list(r)) if s > 0 else original3
        rec = {"sigma_1y": s, "planned_grid": bool(s in planned),
               "nodes50_share_1y": float(nodes[(nodes.sigma_1y == s) & (nodes.option == "1yr")]
                                         .share_subscriptions.iloc[0]),
               "nodes50_saving": planned.get(s, np.nan)}
        for case, three in (("original", original3), ("common_path", common3)):
            v = np.column_stack([mu, annual, three]) / mu[:, None]
            choice = np.argmin(v + [0.0, 1e-12, 2e-12], axis=1)  # ties: on demand, then one year
            assert np.array_equal(choice == 0, lp.idle >= d3)
            if case == "original" and s < crit:
                assert not (choice == 1).any()
            for j, k in enumerate(("on_demand", "1y", "3y")):
                rec[f"{case}_n_{k}"] = int((choice == j).sum())
            rec[case + "_share_1y"] = float(np.mean(choice == 1))
            rec[case + "_saving"] = float(1 - (mu * v.min(axis=1)).sum() / mu.sum())
        if s > 0:
            rec["common_path_min_gain_3y_over_1y"] = common_path_min_gain(s, d1, d3)
            flat = np.ptp(u, axis=1) == 0
            fa, fo, fc = flat_costs(s, d1, d3)
            assert np.allclose((annual / mu)[flat], fa, atol=1e-10) and np.allclose((common3 / mu)[flat], fc, atol=1e-10)
        rows.append(rec)
    df = pd.DataFrame(rows)
    root = brentq(lambda s: flat_costs(s, d1, d3)[0] - flat_costs(s, d1, d3)[2], 1.0, 2.0, xtol=1e-12)
    summary = {
        "flat_threshold_original": float(crit), "flat_threshold_common_path": float(root),
        "flat_costs_at_sigma_1": dict(zip(("annual_renewal", "original_three_year", "common_path_three_year"),
                                          map(float, flat_costs(1.0, d1, d3)))),
        "assumptions": "M_0 = 1, M_j = M_(j-1) exp(sigma Z_j - sigma^2/2), Z_j iid standard normal; one-year "
                       "commitments set each year knowing M_(j-1); three-year commitment set once; years weighted "
                       "equally, no discounting, fixed prices, no renewal cost; continuous integration",
    }
    return df, summary


if __name__ == "__main__":
    u, _ = load_panel()
    d1, d3 = reference_discounts()
    out = {"label": "POST HOC, added on 2026-12-14; not in the plan",
           "loss_groups_held_fixed": loss_groups(u, d1, d3, CONFIG["oos_choose_hours"], CONFIG["oos_bill_hours"])}
    gap, change = holdout_gap(u, d1, d3)
    gap.to_csv(OUT / "s9_holdout_gap.csv", index=False)
    out["holdout_gap_change_d_1y_to_d_3y"] = change
    out["repricing_both_orders"] = repricing_both_orders(u, d1, d3)
    s2, out["S2_continuous"] = s2_continuous(u)
    s2.to_csv(OUT / "s9_s2_continuous.csv", index=False)
    s1, out["S1_common_path"] = s1_common_path(u, d1, d3)
    s1.to_csv(OUT / "s9_s1_common_path.csv", index=False)
    write_json(out, OUT / "s9_extensions.json")
    print(json.dumps(out, indent=1))
    print(gap.round(4).to_string())
    print(s2.round(5).to_string())
    print(s1.round(5).to_string())
