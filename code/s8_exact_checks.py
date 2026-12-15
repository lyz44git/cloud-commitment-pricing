"""Step 8 (post hoc): exact checks. Reads data/derived and the outputs of steps 1-5.

(a) Exact checks on the hourly panel: full coverage as peak usage <= commitment (step 7 used a numerical
    tolerance on means), constant profiles as max = min (step 7 used CV = 0), and the out-of-sample loss groups
    (each discount's own committers, the committers common to both discounts, and losers at both).
(b) The change in savings between the two reference discounts split into repricing the one-year commitments
    and resizing plus entry.
(c) S2: evaluate the sufficient discount (d_r - s)/(1 - s), which provably keeps every subscription, in every
    positive-cost cell, and compare its revenue and level with the grid optimum.

Writes output/s8_exact_checks.json. No archived table is changed.
"""
import json

import numpy as np
import pandas as pd

from common import CONFIG, OUT, D_GRID, commitment, outcomes, load_panel, reference_discounts, write_json


def audit_panel(u, discounts, choose, bill):
    u = np.asarray(u, dtype=float)
    a, b = u[:, slice(*choose)], u[:, slice(*bill)]
    active = a.sum(axis=1) > 0
    a, b = a[active], b[active]
    names = ("d_1y", "d_3y")
    s, sa = np.sort(u, axis=1), np.sort(a, axis=1)
    flat = np.ptp(u, axis=1) == 0
    result = {
        "active": int(active.sum()),
        "flat_exact": int(flat.sum()),
        "flat_exact_usage_share": float(u[flat].sum() / u.sum()),
    }
    losses, participants = {}, {}
    for name, d in zip(names, discounts, strict=True):
        c = commitment(s, d)
        o = outcomes(u, c, d)
        exact = (c > 0) & (u.max(axis=1) <= c)
        near = (c > 0) & np.isclose(o["covered"], o["od"], rtol=1e-5, atol=1e-8)
        result[name] = {
            "full_exact": int(exact.sum()),
            "full_approx": int(near.sum()),
            "approx_but_not_exact": int((near & ~exact).sum()),
            "full_exact_below_half_d": int((exact & (o["saving"] < d * o["od"] / 2)).sum()),
        }
        ch = commitment(sa, d)
        participants[name] = ch > 0
        losses[name] = -outcomes(b, ch, d)["saving"]
    base = b.mean(axis=1)
    both = participants[names[0]] & participants[names[1]]
    paired = both & (losses[names[0]] > 1e-9) & (losses[names[1]] > 1e-9)
    for name in names:
        for key, group in [("own", participants[name]), ("fixed", both), ("paired_losers", paired)]:
            lose = group & (losses[name] > 1e-9)
            eligible = lose & (base > 0)
            result[name][key] = {
                "n": int(group.sum()),
                "losing": int(lose.sum()),
                "losing_zero_usage": int((lose & (base == 0)).sum()),
                "median_denominator_n": int(eligible.sum()),
                "median_excess_over_on_demand": (
                    float(np.median(losses[name][eligible] / base[eligible])) if eligible.any() else None
                ),
            }
    e = paired & (base > 0)  # same subscriptions at both discounts: does the loss itself grow?
    result["paired_share_loss_lower_at_" + names[1]] = (
        float(np.mean(losses[names[1]][e] < losses[names[0]][e])) if e.any() else None)
    only = both & (losses[names[0]] > 1e-9) & ~(losses[names[1]] > 1e-9) & (base > 0)
    result["losing_only_at_" + names[0]] = {
        "n_positive_usage": int(only.sum()),
        "median_excess_over_on_demand_at_" + names[0]: (
            float(np.median(losses[names[0]][only] / base[only])) if only.any() else None),
    }
    return result


def repricing(s3):
    """Gain in the in-sample saving rate from d_1y to d_3y, split by holding the d_1y commitments fixed first."""
    a, b = (s3["reference_outcomes_main"][k] for k in ("d_1y", "d_3y"))
    gain = b["saving_share"] - a["saving_share"]
    price = (s3["d_3y"] - s3["d_1y"]) * a["coverage"] / a["utilization"]  # (d3 - d1) * sum c_1y / R0
    return {"gain": gain, "repricing": price, "resizing_and_entry": gain - price, "repricing_share": price / gain}


def s2_sufficient_discount(u, rival):
    """For each positive switching cost, the discount (d_r - s)/(1 - s) keeps every subscription (bound in
    docs/analytical_checks.md). Report its revenue on the same basis as step 4 and whether it lies below the grid
    optimum and whether it earns more (two separate questions)."""
    s = np.sort(u, axis=1)
    od = u.mean(axis=1)
    R0 = od.sum()
    rows = []
    for r in rival.itertuples():
        if r.switch_cost == 0:
            continue
        jr = int(np.argmin(np.abs(D_GRID - r.rival_discount)))
        d_r = float(D_GRID[jr])
        rival_bill = outcomes(u, commitment(s, d_r), d_r)["bill"]
        d_bar = (d_r - r.switch_cost) / (1 - r.switch_cost)
        bill = outcomes(u, commitment(s, d_bar), d_bar)["bill"]
        stay = bill <= rival_bill + r.switch_cost * od + 1e-9
        rows.append({
            "rival_discount": r.rival_discount, "switch_cost": r.switch_cost, "revenue_max_d_grid": r.revenue_max_d,
            "revenue_at_max_grid": r.revenue_at_max, "sufficient_discount": d_bar,
            "below_grid_optimum": bool(d_bar < r.revenue_max_d - 1e-12),
            "beats_grid_revenue": bool((stay * bill).sum() / R0 > r.revenue_at_max + 1e-12),
            "share_usage_staying_at_sufficient": float(od[stay].sum() / R0),
            "revenue_at_sufficient": float((stay * bill).sum() / R0),
        })
    return rows


if __name__ == "__main__":
    u, subs = load_panel()
    disc = reference_discounts()
    out = {"panel": audit_panel(u, disc, CONFIG["oos_choose_hours"], CONFIG["oos_bill_hours"])}
    flat = np.ptp(u, axis=1) == 0
    cv = subs.cv.values
    out["panel"]["flat_reconciliation"] = {
        "cv_equal_zero": int((cv == 0).sum()), "cv_below_1e_6": int((cv < 1e-6).sum()),
        "exact_flat_with_cv_nonzero": int((flat & (cv != 0)).sum()),
        "cv_zero_not_exact_flat": int((~flat & (cv == 0)).sum()),
    }
    s3 = json.loads((OUT / "s3_results.json").read_text())
    out["repricing_decomposition"] = repricing(s3)
    out["unused_share_of_committed_units"] = {k: 1 - s3["reference_outcomes_main"][k]["utilization"]
                                              for k in ("d_1y", "d_3y")}
    rival = pd.read_csv(OUT / "s4_rival_grid.csv")
    out["S2_sufficient_discount"] = s2_sufficient_discount(u, rival)
    write_json(out, OUT / "s8_exact_checks.json")
    print(json.dumps(out, indent=1))
