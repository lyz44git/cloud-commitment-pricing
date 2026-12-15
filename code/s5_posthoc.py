"""Step 5, POST HOC (not in the plan). (a) S1 with larger level uncertainty. (b) Size and CV among never-idle
subscriptions, because the size-idle correlation in P2 is partly mechanical (a subscription idle most of the month
has a low mean by construction).

(a) S1 with larger level uncertainty.

Within the planned grid (sigma_1y <= 0.5) no subscription chose the 1-year term. For a perfectly flat profile with
M ~ LogNormal(-sigma^2/2, sigma), the minimised expected bill per unit of usage is Phi(z_{1-d} + sigma), so the
1-year term wins only if sigma_1y * (sqrt(3) - 1) > z_{1-d_1y} - z_{1-d_3y}. This script reports that threshold and
reruns S1 at sigma_1y in {0.75, 1.0, 1.25}. Writes output/s5_posthoc_term.csv and output/s5_posthoc.json.
"""
import json

import numpy as np
import pandas as pd
from scipy.stats import norm, spearmanr

from common import OUT, CONFIG, load_panel, reference_discounts, nodes, commit_cost, write_json

u, subs = load_panel()
n = u.shape[0]
d1, d3 = reference_discounts()
threshold = (norm.ppf(1 - d1) - norm.ppf(1 - d3)) / (np.sqrt(3) - 1)
K = CONFIG["s1_nodes"]
od = u.mean(axis=1)
rows = []
for s1 in (0.75, 1.0, 1.25):
    m1, m3 = nodes(s1, K), nodes(np.sqrt(3) * s1, K)
    cost1, cost3 = np.empty(n), np.empty(n)
    for a in range(0, n, 300):
        b = min(n, a + 300)
        cost1[a:b] = commit_cost(u[a:b], m1, d1)[1]
        cost3[a:b] = commit_cost(u[a:b], m3, d3)[1]
    costs = np.vstack([od, cost1, cost3]).T
    choice = np.argmin(costs + np.array([0, 1e-12, 2e-12]) * od[:, None], axis=1)
    for opt, label in enumerate(["on_demand", "1yr", "3yr"]):
        m = choice == opt
        rows.append({"sigma_1y": s1, "option": label, "share_subscriptions": m.mean(),
                     "share_usage": od[m].sum() / od.sum(),
                     "median_cv": float(np.nanmedian(subs.cv.values[m])) if m.any() else np.nan,
                     "mean_cv": float(np.nanmean(subs.cv.values[m])) if m.any() else np.nan,
                     "median_idle_share": float(np.median(subs.idle_share.values[m])) if m.any() else np.nan,
                     "mean_idle_share": float(np.mean(subs.idle_share.values[m])) if m.any() else np.nan})
t = pd.DataFrame(rows)
t.to_csv(OUT / "s5_posthoc_term.csv", index=False)
# (b) size and CV among never-idle subscriptions
ni = subs[subs.idle_share == 0]
rho = spearmanr(np.log(ni.mean_vcpu), ni.cv)
dec_ni = pd.qcut(ni.mean_vcpu.rank(method="first"), 10, labels=False) + 1
cv_by_dec = ni.groupby(dec_ni.values).cv.median().round(4).tolist()
share_flat = ni.groupby(dec_ni.values).cv.apply(lambda x: float((x < 1e-6).mean())).round(3).tolist()
out = {"label": "post hoc, not in the plan", "flat_profile_sigma_1y_threshold": float(threshold),
       "never_idle_n": int(len(ni)), "never_idle_spearman_logsize_cv": [float(rho.statistic), float(rho.pvalue)],
       "never_idle_median_cv_by_size_decile": cv_by_dec, "never_idle_share_flat_by_size_decile": share_flat}
write_json(out, OUT / "s5_posthoc.json")
print(json.dumps(out, indent=1))
print("flat-profile threshold sigma_1y:", round(threshold, 3))
print(t.round(4).to_string())
