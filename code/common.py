"""Shared paths, constants and the customer model (price p normalised to 1 per vCPU-hour)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DERIVED = ROOT / "data" / "derived"
OUT = ROOT / "output"
FIG = ROOT / "figures"
for _p in (DERIVED, OUT, FIG):
    _p.mkdir(parents=True, exist_ok=True)

CONFIG = json.loads((Path(__file__).resolve().parent / "config.json").read_text())

VM_COLS = ["vm_id", "sub_id", "dep_id", "created", "deleted", "max_cpu", "avg_cpu", "p95_max_cpu",
           "category", "cores", "memory"]
HOUR = 3600
T_HOURS = 720            # hours in the trace window
T_END = T_HOURS * HOUR
T_USE = 719              # complete hours used in the analysis (plan amendment 2)
D_GRID = np.round(np.arange(0, 0.8001, 0.01), 2)


RI_COMPONENTS = {"No Upfront": {"Hrs"}, "Partial Upfront": {"Hrs", "Quantity"}, "All Upfront": {"Hrs", "Quantity"}}


def check_ri_components(ri):
    """Each Reserved Instance price must carry the components of its payment option (no upfront: hourly fee only;
    partial upfront: hourly and upfront fees; all upfront: upfront fee and a zero hourly fee). A missing component
    would otherwise be read as a zero fee."""
    for key, v in ri.items():
        option = key[2]
        if option not in RI_COMPONENTS:
            raise ValueError(f"Unknown RI purchase option for {key}")
        fees = set(v) - {"vcpu"}
        if fees != RI_COMPONENTS[option]:
            raise ValueError(f"RI price components {sorted(fees)} for {key}; expected {sorted(RI_COMPONENTS[option])}")
        if option == "All Upfront" and v["Hrs"] != 0:
            raise ValueError(f"Nonzero hourly fee for all-upfront RI {key}")


def safe_div(a, b):
    """a / b with NaN where b == 0 (no division warnings)."""
    a, b = np.broadcast_arrays(np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64))
    return np.divide(a, b, out=np.full(a.shape, np.nan), where=b != 0)


def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def write_json(obj, path):
    """Strict JSON: NaN and infinities become null."""
    Path(path).write_text(json.dumps(_clean(obj), indent=2, allow_nan=False))


SLOT = 300
CORE_MAP_MAIN = {"2": 2, "4": 4, "8": 8, "24": 24, ">24": 30}


def build_panel(vm, core_map=CORE_MAP_MAIN, min_life=SLOT):
    """Hourly vCPUs in use per subscription from a VM table with columns sub_id, created, deleted, cores.

    A VM is alive on [created, created + max(deleted - created, min_life)) seconds; with min_life = 0, VMs with
    deleted <= created contribute nothing. Usage in hour t is vCPU-seconds alive in the hour / 3,600.
    Returns (subscription ids, sub index per VM, vCPUs per VM, lifetimes, usage for all 720 hours)."""
    n_slots = T_HOURS * HOUR // SLOT
    vcpu = vm.cores.astype(str).map(core_map).values.astype(np.int64)
    life = np.maximum(vm.deleted.values - vm.created.values, min_life)
    life = np.maximum(life, 0)
    start = vm.created.values // SLOT
    end = (vm.created.values + life) // SLOT
    assert (vm.created.values % SLOT == 0).all() and (life % SLOT == 0).all() and end.max() <= n_slots
    subs, sidx = np.unique(vm.sub_id.values, return_inverse=True)
    n = len(subs)
    diff = np.zeros(n * (n_slots + 1), dtype=np.int64)
    np.add.at(diff, sidx * (n_slots + 1) + start, vcpu)
    np.add.at(diff, sidx * (n_slots + 1) + end, -vcpu)
    alive = np.cumsum(diff.reshape(n, n_slots + 1), axis=1)[:, :n_slots]
    assert alive.min() >= 0
    u_all = alive.reshape(n, T_HOURS, HOUR // SLOT).mean(axis=2)
    return subs, sidx, vcpu, life, u_all


def load_panel():
    u = np.load(DERIVED / "usage_hourly.npy").astype(np.float64)
    subs = pd.read_csv(DERIVED / "subscriptions.csv")
    return u, subs


def reference_discounts():
    s = json.loads((OUT / "s1_aws_discounts.json").read_text())
    return s["d_1y"], s["d_3y"]


def commitment(u_sorted, d):
    """Optimal commitment: the d-quantile of hourly usage, i.e. the smallest c with F(c) >= d.
    u_sorted is (n, T) sorted along axis 1. Returns zeros when d = 0."""
    T = u_sorted.shape[1]
    k = int(np.ceil(d * T - 1e-9)) - 1
    if k < 0:
        return np.zeros(u_sorted.shape[0])
    return u_sorted[:, k]


def outcomes(u, c, d):
    """Mean hourly quantities when commitment c (vector) is billed against usage u (n, T) at discount d."""
    c = np.asarray(c, dtype=np.float64)
    covered = np.minimum(u, c[:, None]).mean(axis=1)
    od = u.mean(axis=1)
    breakage = c - covered
    overflow = od - covered
    bill = (1 - d) * c + overflow
    return {"c": c, "od": od, "covered": covered, "breakage": breakage, "overflow": overflow, "bill": bill,
            "saving": od - bill}


def grid(u, d_grid=D_GRID):
    """In-sample optimal commitment and outcomes for every d. Returns dict of (n, len(d_grid)) arrays."""
    s = np.sort(u, axis=1)
    keys = ["c", "covered", "breakage", "overflow", "bill", "saving"]
    res = {k: np.empty((u.shape[0], len(d_grid))) for k in keys}
    for j, d in enumerate(d_grid):
        o = outcomes(u, commitment(s, d), d)
        for k in keys:
            res[k][:, j] = o[k]
    res["od"] = u.mean(axis=1)
    return res


def aggregate(res, d_grid=D_GRID, mask=None):
    """Population totals on the d grid (usage-weighted) plus unweighted shares."""
    m = np.ones(res["od"].shape[0], bool) if mask is None else mask
    od = res["od"][m]
    R0 = od.sum()
    c, cov, brk, sav = (res[k][m] for k in ["c", "covered", "breakage", "saving"])
    commit = c > 0
    out = pd.DataFrame({
        "d": d_grid,
        "commit_rate": commit.mean(axis=0),
        "commit_usage_share": (commit * od[:, None]).sum(axis=0) / R0,
        "coverage": cov.sum(axis=0) / R0,
        "utilization": np.where(c.sum(axis=0) > 0, cov.sum(axis=0) / np.maximum(c.sum(axis=0), 1e-12), np.nan),
        "saving_share": sav.sum(axis=0) / R0,
        "saving_share_mean_unweighted": np.nanmean(safe_div(sav, od[:, None]), axis=0),
        "revenue_ratio": 1 - sav.sum(axis=0) / R0,
        "discount_on_covered": d_grid * cov.sum(axis=0) / R0,
        "breakage_revenue": (1 - d_grid) * brk.sum(axis=0) / R0,
    })
    return out


def nodes(sigma, k):
    if sigma == 0:
        return np.ones(1)
    z = norm.ppf((np.arange(k) + 0.5) / k)
    m = np.exp(-sigma ** 2 / 2 + sigma * z)
    return m / m.mean()


def commit_cost(u_chunk, m, d):
    """Optimal commitment and expected hourly bill when usage is M*u, M on nodes m (equal weights)."""
    x = (u_chunk[:, :, None] * m[None, None, :]).reshape(u_chunk.shape[0], -1)
    x.sort(axis=1)
    N = x.shape[1]
    k = int(np.ceil(d * N - 1e-9)) - 1
    c = x[:, k] if k >= 0 else np.zeros(x.shape[0])
    over = np.maximum(x - c[:, None], 0).mean(axis=1)
    return c, (1 - d) * c + over
