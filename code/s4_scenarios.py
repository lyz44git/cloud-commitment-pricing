"""Step 4: scenarios S1 (term length under level uncertainty) and S2 (a rival's discount).

S1 rescales each subscription's observed hourly usage by a level multiplier M ~ LogNormal(-sigma^2/2, sigma),
approximated by 50 equally weighted quantile nodes rescaled to mean exactly 1, so the expected on-demand bill is
unchanged. The parameters are assumptions; every grid point is reported.

Writes output/s4_term_choice.csv, output/s4_rival_grid.csv and output/s4_results.json.
"""
import json

import numpy as np
import pandas as pd

from common import OUT, CONFIG, D_GRID, load_panel, reference_discounts, grid, nodes, commit_cost, write_json

u, subs = load_panel()
n, T = u.shape
d1, d3 = reference_discounts()
results = {"d_1y": d1, "d_3y": d3}


# --- S1 ------------------------------------------------------------------------------------------------------
K = CONFIG["s1_nodes"]
od = u.mean(axis=1)
rows, char_rows = [], []
for s1 in CONFIG["s1_sigma_1y"]:
    s3 = np.sqrt(3) * s1
    m1, m3 = nodes(s1, K), nodes(s3, K)
    cost1, cost3, c1, c3 = (np.empty(n) for _ in range(4))
    for a in range(0, n, 300):
        b = min(n, a + 300)
        c1[a:b], cost1[a:b] = commit_cost(u[a:b], m1, d1)
        c3[a:b], cost3[a:b] = commit_cost(u[a:b], m3, d3)
    costs = np.vstack([od, cost1, cost3]).T
    # ties go to the shorter / no commitment (order: on demand, 1-year, 3-year)
    choice = np.argmin(costs + np.array([0, 1e-12, 2e-12]) * od[:, None], axis=1)
    best = costs[np.arange(n), choice]
    for opt, label in enumerate(["on_demand", "1yr", "3yr"]):
        m = choice == opt
        rows.append({"sigma_1y": s1, "sigma_3y": s3, "option": label, "share_subscriptions": m.mean(),
                     "share_usage": od[m].sum() / od.sum(),
                     "median_cv": float(np.nanmedian(subs.cv.values[m])) if m.any() else np.nan,
                     "median_idle_share": float(np.median(subs.idle_share.values[m])) if m.any() else np.nan,
                     "median_mean_vcpu": float(np.median(od[m])) if m.any() else np.nan})
    char_rows.append({"sigma_1y": s1, "expected_saving_share": float((od - best).sum() / od.sum()),
                      "provider_expected_revenue_ratio": float(best.sum() / od.sum()),
                      "commit_1y_over_mean_usage": float(c1.sum() / od.sum()),
                      "commit_3y_over_mean_usage": float(c3.sum() / od.sum())})
term = pd.DataFrame(rows)
term.to_csv(OUT / "s4_term_choice.csv", index=False)
results["S1_summary"] = char_rows
sh3 = term[term.option == "3yr"].share_subscriptions.values
# A constant series is non-increasing but shows no decline; report both so a flat result is not read as support.
results["P7_3yr_share_nonincreasing"] = bool(np.all(np.diff(sh3) <= 1e-12))
results["P7_3yr_share_any_strict_decline"] = bool(np.any(np.diff(sh3) < -1e-12))
results["P7_3yr_vs_1yr_choosers"] = term[term.option != "on_demand"][
    ["sigma_1y", "option", "share_subscriptions", "median_cv", "median_idle_share"]].to_dict(orient="records")

# --- S2 ------------------------------------------------------------------------------------------------------
res = grid(u)
bill, od = res["bill"], res["od"]
R0 = od.sum()
cells, curves = [], []
for dr in CONFIG["s2_rival_discount"]:
    jr = int(np.argmin(np.abs(D_GRID - dr)))
    rival_bill = bill[:, jr]
    for sc in CONFIG["s2_switch_cost"]:
        stay = bill <= (rival_bill + sc * od)[:, None] + 1e-9
        rev = (stay * bill).sum(axis=0) / R0
        jmax = int(np.argmax(rev))
        leave0 = ~stay[:, 0]
        jn = int(np.argmin(np.abs(D_GRID - round(dr - sc, 2))))  # the grid point d = d_r - s
        lv_n = ~stay[:, jn]
        c_r = res["c"][:, jr]
        for j, d in enumerate(D_GRID):
            curves.append({"rival_discount": dr, "switch_cost": sc, "d": float(d), "revenue_ratio": float(rev[j]),
                           "share_usage_staying": float(od[stay[:, j]].sum() / R0)})
        cells.append({
            "rival_discount": dr, "switch_cost": sc, "revenue_max_d": float(D_GRID[jmax]),
            "revenue_at_max": float(rev[jmax]), "revenue_at_d0": float(rev[0]), "revenue_at_rival_d": float(rev[jr]),
            "share_subs_leaving_at_d0": float(leave0.mean()), "share_usage_leaving_at_d0": float(od[leave0].sum() / R0),
            "share_usage_leaving_at_max": float(od[~stay[:, jmax]].sum() / R0),
            "median_idle_leavers_d0": float(np.median(subs.idle_share.values[leave0])) if leave0.any() else np.nan,
            "median_idle_stayers_d0": float(np.median(subs.idle_share.values[~leave0])) if (~leave0).any() else np.nan,
            "median_cv_leavers_d0": float(np.nanmedian(subs.cv.values[leave0])) if leave0.any() else np.nan,
            "median_cv_stayers_d0": float(np.nanmedian(subs.cv.values[~leave0])) if (~leave0).any() else np.nan,
            # Why the optimum sits one grid step above d_r - s
            "d_rival_minus_switch": float(D_GRID[jn]), "revenue_at_d_rival_minus_switch": float(rev[jn]),
            "share_usage_leaving_at_d_rival_minus_switch": float(od[lv_n].sum() / R0),
            "n_leaving_at_d_rival_minus_switch": int(lv_n.sum()),
            "share_of_those_with_commitment_above_mean_usage": float((c_r[lv_n] > od[lv_n]).mean())
            if lv_n.any() else np.nan,
        })
rival = pd.DataFrame(cells)
rival.to_csv(OUT / "s4_rival_grid.csv", index=False)
pd.DataFrame(curves).to_csv(OUT / "s4_rival_revenue_curves.csv", index=False)
results["P8_cells_with_positive_revenue_max_d"] = int((rival.revenue_max_d > 0).sum())
results["P8_n_cells"] = len(rival)

results["P8_revenue_max_d_minus_d_rival_minus_switch"] = sorted(set(
    np.round(rival.revenue_max_d - rival.d_rival_minus_switch, 2).tolist()))
write_json(results, OUT / "s4_results.json")
print(term.round(4).to_string())
print(json.dumps(char_rows, indent=1))
print(rival.round(4).to_string())
