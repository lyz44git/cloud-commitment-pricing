"""Checks of the model code and of the usage panel. Run from the project root: python3 -m pytest -q tests"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
from common import OUT, commitment, outcomes, grid, aggregate, nodes, commit_cost  # noqa: E402

rng = np.random.default_rng(20261213)


def toy_usage(n=40, T=200):
    base = rng.gamma(2.0, 5.0, size=(n, 1))
    u = base * rng.lognormal(0, rng.uniform(0, 1, size=(n, 1)), size=(n, T))
    u[rng.random((n, T)) < rng.uniform(0, 0.6, size=(n, 1))] = 0.0  # idle hours
    return u


def test_quantile_commitment_minimises_expected_bill():
    u = toy_usage()
    s = np.sort(u, axis=1)
    for d in (0.1, 0.27, 0.49, 0.7):
        best = outcomes(u, commitment(s, d), d)["bill"]
        for i in range(u.shape[0]):
            cands = np.concatenate([[0.0], np.unique(u[i])])
            bills = [(1 - d) * c + np.maximum(u[i] - c, 0).mean() for c in cands]
            assert best[i] <= min(bills) + 1e-9


def test_commit_iff_idle_share_below_d():
    u = toy_usage()
    idle = (u == 0).mean(axis=1)
    s = np.sort(u, axis=1)
    for d in np.arange(0.01, 0.8, 0.01):
        assert np.array_equal(commitment(s, d) > 0, idle < d - 1e-12)


def test_revenue_identity():
    u = toy_usage()
    res = grid(u, np.array([0.0, 0.27, 0.49]))
    a = aggregate(res, np.array([0.0, 0.27, 0.49]))
    lhs = a.revenue_ratio
    rhs = 1 - a.discount_on_covered + a.breakage_revenue
    assert np.allclose(lhs, rhs)
    assert a.revenue_ratio.iloc[0] == 1.0


def test_flat_profile_closed_form_under_level_uncertainty():
    for sigma, d in ((0.3, 0.27), (0.8, 0.49)):
        m = nodes(sigma, 4000)
        assert abs(m.mean() - 1) < 1e-12
        _, cost = commit_cost(np.ones((1, 1)), m, d)
        assert abs(cost[0] - norm.cdf(norm.ppf(1 - d) + sigma)) < 2e-3


def test_panel_matches_vm_table_core_hours():
    s = json.loads((OUT / "s2_usage_panel.json").read_text())
    assert abs(s["core_hours_from_panel"] / s["core_hours_from_vm_table"] - 1) < 1e-9
    assert s["n_subscriptions"] == 6687 and s["n_vms"] == 2695548


# --- Post hoc checks (2026-12-14) ------------------------------------------------------------------------------

def test_tie_resolved_to_smallest_commitment():
    # Half the hours idle, half at 1: every c in [0, 1] is optimal at d = 0.5; the rule picks c = 0, so a
    # subscription commits only when d is strictly above its idle share.
    u = np.array([[0.0] * 50 + [1.0] * 50])
    s = np.sort(u, axis=1)
    assert commitment(s, 0.5)[0] == 0.0 and commitment(s, 0.51)[0] == 1.0
    bills = [(1 - 0.5) * c + np.maximum(u[0] - c, 0).mean() for c in (0.0, 0.5, 1.0)]
    assert np.allclose(bills, bills[0])


def test_full_coverage_does_not_give_saving_d():
    # Usage 1 in half the hours and 2 in the other half; at d = 0.6 the commitment is 2: all usage is covered,
    # yet a quarter of the commitment is idle, so the saving share is below d.
    u = np.array([[1.0] * 50 + [2.0] * 50])
    d = 0.6
    o = outcomes(u, commitment(np.sort(u, axis=1), d), d)
    assert np.isclose(o["covered"][0], o["od"][0])
    assert o["saving"][0] / o["od"][0] < d - 0.1
    assert np.isclose(o["saving"][0] / o["od"][0], d * 1 - (1 - d) * o["breakage"][0] / o["od"][0])


def test_envelope_revenue_derivative():
    # Usage fixed: dR/dd = -sum_i c_i*(d) away from quantile jumps.
    u = toy_usage()
    s = np.sort(u, axis=1)
    d, h = 0.3025, 1e-6  # d * T = 60.5: away from a quantile jump
    b0 = outcomes(u, commitment(s, d), d)["bill"].sum()
    b1 = outcomes(u, commitment(s, d + h), d + h)["bill"].sum()
    assert np.isclose((b1 - b0) / h, -commitment(s, d).sum(), rtol=1e-6)


def test_three_year_beats_one_year_below_the_bound():
    # Below sigma*, any positive one-year commitment saves more as a three-year commitment, for any profile.
    d1, d3 = 0.2656, 0.4927
    sig_star = 2 * norm.ppf((1 + d3 - d1) / 2) / (np.sqrt(3) - 1)
    u = toy_usage()
    for sig in (0.1, 0.3, 0.5, 0.75):
        assert sig < sig_star
        m1, m3 = nodes(sig, 50), nodes(np.sqrt(3) * sig, 50)
        c1, cost1 = commit_cost(u, m1, d1)
        _, cost3 = commit_cost(u, m3, d3)
        k = c1 > 0
        assert np.all(cost3[k] <= cost1[k] + 1e-9)


def test_panel_builder_on_a_small_vm_table():
    import pandas as pd
    from common import build_panel
    vm = pd.DataFrame({"sub_id": ["a", "a", "b"], "created": [0, 3300, 7200], "deleted": [3600, 3300, 9000],
                       "cores": ["2", ">24", "4"]})
    subs, _, vcpu, life, u = build_panel(vm)
    assert list(subs) == ["a", "b"] and list(vcpu) == [2, 30, 4] and list(life) == [3600, 300, 1800]
    # sub a: 2 vCPUs in hour 1, plus 30 vCPUs for the last 300 s of hour 1 (minimum lifetime)
    assert np.isclose(u[0, 0], 2 + 30 * 300 / 3600) and u[0, 1] == 0
    assert np.isclose(u[1, 2], 4 * 1800 / 3600)
    _, _, _, life0, u0 = build_panel(vm, min_life=0)
    assert list(life0) == [3600, 0, 1800] and np.isclose(u0[0, 0], 2)
