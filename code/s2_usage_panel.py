"""Step 2: hourly vCPU usage per subscription from the Azure V2 VM table.

A VM is alive on [created, created + max(deleted - created, 300)) seconds, the convention of the dataset's own
analysis notebook; the core bucket ">24" is counted as 30 vCPUs, also as in that notebook. Usage in hour t is
vCPU-seconds alive in the hour divided by 3,600. Hour 720 is incomplete in the trace and is dropped.

Writes data/derived/usage_hourly.npy (n_sub x 719, float32), data/derived/subscriptions.csv (one row per
subscription with stability and size measures) and output/s2_usage_panel.json.
"""
import json

import numpy as np
import pandas as pd

from common import RAW, DERIVED, OUT, VM_COLS, HOUR, T_USE, build_panel, write_json

vm = pd.read_csv(RAW / "azure_v2" / "trace_data_vmtable_vmtable.csv.gz", header=None, names=VM_COLS,
                 usecols=["sub_id", "created", "deleted", "category", "cores"])
subs, sidx, vcpu, life, u_all = build_panel(vm)
vm["vcpu"] = vcpu
n = len(subs)
core_hours_vm = float((vm.vcpu.values * life).sum() / HOUR)
core_hours_panel = float(u_all.sum())
last_hour_ratio = float(u_all[:, -1].sum() / u_all[:, -2].sum())
u = u_all[:, :T_USE].astype(np.float32)  # plan amendment 2: drop incomplete hour 720

# Dominant VM category by vCPU-hours (descriptive only)
vm["core_hours"] = vm.vcpu.values * life / HOUR
cat = vm.groupby(["sub_id", "category"]).core_hours.sum().unstack(fill_value=0)
dominant = cat.idxmax(axis=1).reindex(subs).values

mean = u.mean(axis=1)
sd = u.std(axis=1)
q10 = np.quantile(u, 0.10, axis=1)
idle = (u == 0).mean(axis=1)
active_first = (u[:, :360].sum(axis=1) > 0)
d = pd.DataFrame({
    "sub_idx": np.arange(n), "mean_vcpu": mean, "total_vcpu_hours": u.sum(axis=1, dtype=np.float64),
    "peak_vcpu": u.max(axis=1), "cv": np.where(mean > 0, sd / np.where(mean > 0, mean, 1), np.nan),
    "base_load_ratio": np.where(mean > 0, q10 / np.where(mean > 0, mean, 1), np.nan),
    "idle_share": idle, "n_vms": np.bincount(sidx, minlength=n), "dominant_category": dominant,
    "active_days_1_15": active_first,
})
# Size deciles on mean usage; ties are broken by row order (rank "first"). Step 7 checks ties.
d["size_decile"] = pd.qcut(d.mean_vcpu.rank(method="first"), 10, labels=False) + 1

np.save(DERIVED / "usage_hourly.npy", u)
d.to_csv(DERIVED / "subscriptions.csv", index=False)
# Encrypted trace ids, kept locally to link back to the raw trace; not committed to the repository.
pd.Series(subs, name="sub_id").to_csv(DERIVED / "subscription_ids.csv", index=False)

summary = {
    "n_vms": int(len(vm)), "n_subscriptions": int(n),
    "core_hours_from_vm_table": core_hours_vm, "core_hours_from_panel": core_hours_panel,
    "usage_hour720_over_hour719": last_hour_ratio, "hours_used": T_USE,
    "core_hours_719_hours": float(u.sum(dtype=np.float64)),
    "subscriptions_with_positive_usage": int((mean > 0).sum()),
    "subscriptions_active_days_1_15": int(active_first.sum()),
    "median_mean_vcpu": float(np.median(mean)), "p90_mean_vcpu": float(np.quantile(mean, 0.9)),
    "usage_share_top_decile": float(d.loc[d.size_decile == 10, "total_vcpu_hours"].sum() / d.total_vcpu_hours.sum()),
    "usage_share_top_1pct": float(np.sort(d.total_vcpu_hours.values)[::-1][: max(1, n // 100)].sum()
                                  / d.total_vcpu_hours.sum()),
    "idle_share_quantiles": dict(zip(["p10", "p25", "p50", "p75", "p90"],
                                     np.quantile(idle, [.1, .25, .5, .75, .9]).round(4).tolist())),
    "cv_quantiles": dict(zip(["p10", "p25", "p50", "p75", "p90"],
                             np.nanquantile(d.cv, [.1, .25, .5, .75, .9]).round(4).tolist())),
    "share_idle_zero": float((idle == 0).mean()),
    "dominant_category_counts": d.dominant_category.value_counts().to_dict(),
}
write_json(summary, OUT / "s2_usage_panel.json")
print(json.dumps(summary, indent=2))
