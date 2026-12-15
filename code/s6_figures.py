"""Step 6: figures. Reads the outputs of steps 1-5; writes figures/fig1..fig8 (PNG).

Style: a navy, blue and grey palette with orange kept for the quantity being explained (the reference discounts,
the commitment, the discount given up), thin grids, bold lettered panel titles and direct labels instead of
legends where possible. Every number is read from the result files.
"""
import argparse
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import patheffects
from PIL import Image, ImageChops
from scipy.stats import norm

from common import CONFIG, OUT, FIG, DERIVED, load_panel, reference_discounts, commitment

INK, INK2, MUTED, GRID = "#1d232b", "#4b5563", "#7b8490", "#e9e6df"
NAVY, BLUE, LIGHT, PALE, GREY, ORANGE = "#1f3b5c", "#3f78b0", "#a9c4de", "#dfe6ee", "#9aa3ad", "#e07b39"
HALO = [patheffects.withStroke(linewidth=3, foreground="white")]
PCT = matplotlib.ticker.PercentFormatter(1, decimals=0)

plt.rcParams.update({
    "font.family": ["Arial", "Helvetica", "DejaVu Sans"], "font.size": 8.5, "axes.titlesize": 9.5,
    "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5,
    "legend.frameon": False, "text.color": INK, "axes.labelcolor": INK2, "axes.edgecolor": "#b9bec5",
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.linewidth": 0.6, "xtick.major.size": 0, "ytick.major.size": 0,
    "xtick.major.pad": 4, "ytick.major.pad": 4, "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.7,
    "axes.axisbelow": True, "figure.facecolor": "white", "savefig.facecolor": "white", "lines.linewidth": 2,
    "lines.solid_capstyle": "round", "lines.dash_capstyle": "round"})
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--skip-profile", action="store_true",
                    help="Skip Fig. 2 when only aggregate tables are available. Leave any existing Fig. 2 untouched.")
args = parser.parse_args()
d1, d3 = reference_discounts()


def panel(ax, letter, title):
    ax.set_title(f"{letter}   {title}" if letter else title, loc="left", fontweight="bold", color=INK, pad=12)


def ref_lines(ax, label=True):
    for d, lab in ((d1, "1-yr ref."), (d3, "3-yr ref.")):
        ax.axvline(d, color=ORANGE, lw=0.8, ls=(0, (3, 3)), zorder=1, alpha=0.8)
        if label:
            ax.text(d + 0.008, 1.0, lab, transform=ax.get_xaxis_transform(), color=ORANGE, fontsize=7,
                    va="bottom", ha="left")


def end_label(ax, x, y, text, color, dy=0):
    ax.scatter([x], [y], s=26, color=color, edgecolor="white", linewidth=1, zorder=5)
    ax.annotate(text, (x, y), xytext=(6, dy), textcoords="offset points", color=color, fontsize=7.5,
                fontweight="bold", va="center", ha="left", path_effects=HALO)


def d_axis(ax, right=0.98):
    ax.set_xlim(0, right)
    ax.set_xticks(np.arange(0, 0.81, 0.2))
    ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel("Commitment discount d")


def align_panel_titles(fig):
    """Put the lettered panel titles of one row on one baseline, the highest in that row."""
    fig.canvas.draw()
    items = []
    for ax in fig.axes:
        t = ax._left_title
        if t.get_visible() and re.match(r"^[A-Z] {2,}", t.get_text()):
            x, y = t.get_transform().transform(t.get_position())
            items.append((ax.get_position(), t, x, y))
    rows = []
    for it in sorted(items, key=lambda i: -i[0].y1):
        for r in rows:
            if it[0].y0 < r[0][0].y1 and it[0].y1 > r[0][0].y0:
                r.append(it)
                break
        else:
            rows.append([it])
    inv = fig.transFigure.inverted()
    for r in rows:
        if len(r) < 2:
            continue
        top = max(i[3] for i in r)
        for _, t, x, y in r:
            fx, fy = inv.transform((x, top))
            fig.text(fx, fy, t.get_text(), fontproperties=t.get_fontproperties(), color=t.get_color(), ha="left",
                     va="baseline")
            t.set_visible(False)


def save(fig, name, pad=54):
    """Save at 300 dpi, crop to the visible content and add the same white margin on every side."""
    align_panel_titles(fig)
    path = FIG / name
    fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)
    im = Image.open(path).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, "white")).point(lambda v: 255 if v > 30 else 0).getbbox()
    if box:
        left, top, right, bottom = box
        out = Image.new("RGB", (right - left + 2 * pad, bottom - top + 2 * pad), "white")
        out.paste(im.crop(box), (pad, pad))
        out.save(path, dpi=(300, 300))


# --- Fig 1: AWS discounts ------------------------------------------------------------------------------------
pr = pd.read_csv(DERIVED / "aws_prices.csv")
pr = pr[pr.purchase_option == "No Upfront"]
products = ["Compute Savings Plan", "RI convertible", "EC2 Instance Savings Plan", "RI standard"]
fig, ax = plt.subplots(figsize=(7.4, 2.9))
for i, prod in enumerate(products):
    for term, col in (("1yr", BLUE), ("3yr", NAVY)):
        v = np.sort(pr[(pr["product"] == prod) & (pr.term == term)].discount.values)
        jit = np.linspace(-0.22, 0.22, len(v))  # spread vertically so the eight types stay visible when equal
        ax.scatter(v, i + jit, s=22, color=col, edgecolor="white", linewidth=0.8, zorder=3)
        m = np.median(v)
        ref = prod == "Compute Savings Plan"
        ax.plot([m, m], [i - 0.33, i + 0.33], color=ORANGE if ref else INK, lw=2 if ref else 1.4, zorder=4)
        if ref:
            ax.text(m, i - 0.38, f"median {m:.1%}", color=ORANGE, fontsize=7.5, fontweight="bold", ha="center",
                    va="bottom", path_effects=HALO)
ax.set_yticks(range(len(products)), products)
ax.tick_params(axis="y", colors=INK, labelsize=8)
ax.set_xlim(0.22, 0.6)
ax.set_ylim(len(products) - 0.5, -1.2)
ax.xaxis.set_major_formatter(PCT)
ax.grid(axis="y", visible=False)
ax.grid(axis="x", visible=True)
ax.spines["bottom"].set_visible(False)
ax.set_xlabel("Discount off the on-demand hourly price (no upfront payment)")
ax.text(0.244, -1.0, "1-year term", color=BLUE, fontsize=8, fontweight="bold", va="center")
ax.text(0.47, -1.0, "3-year term", color=NAVY, fontsize=8, fontweight="bold", va="center")
panel(ax, None, "AWS list discounts, eight Linux instance types, us-east-1")
save(fig, "fig1_aws_discounts.png")

# --- Fig 2: example profiles ---------------------------------------------------------------------------------
if args.skip_profile:
    print("Skipped Fig. 2 (--skip-profile). Existing profile PNG, if any, was not updated.")
else:
    u, subs = load_panel()
    res = json.loads((OUT / "s3_results.json").read_text())
    ex = res["example_profiles"]
    fig, axes = plt.subplots(1, 3, figsize=(10, 2.9), sharex=True)
    hours = np.arange(1, u.shape[1] + 1) / 24
    for ax, letter, (key, title) in zip(axes, "ABC", [("cv_p10", "Low variability (10th CV percentile)"),
                                                      ("cv_p50", "Median variability"),
                                                      ("cv_p90", "High variability (90th CV percentile)")]):
        i = ex[key]["sub_idx"]
        ui = u[i]
        s = np.sort(ui)[None, :]
        ax.fill_between(hours, 0, ui, color=PALE, lw=0, zorder=1)
        ax.plot(hours, ui, color=BLUE, lw=0.8, zorder=2)
        cs = [commitment(s, d)[0] for d in (d1, d3)]
        top = ui.max() * 1.22 if ui.max() > 0 else 1
        ax.axhline(cs[0], color=ORANGE, lw=1.6, zorder=3)
        ax.axhline(cs[1], color=NAVY, lw=1.6, ls=(0, (4, 3)), zorder=4)
        if np.isclose(cs[0], cs[1]):
            ax.text(29.6, cs[0] + 0.03 * top, f"both commitments = {cs[0]:,.0f}", color=NAVY, fontsize=7.5,
                    fontweight="bold", ha="right", va="bottom", path_effects=HALO)
        ax.set_ylim(0, top)
        ax.set_xlim(0, 30)
        ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
        panel(ax, letter, title)
        ax.text(0, 1.015, f"CV {ex[key]['cv']:.3f}, mean {ex[key]['mean_vcpu']:,.0f} vCPUs", transform=ax.transAxes,
                color=MUTED, fontsize=7.5, va="bottom")
        ax.set_xlabel("Day of trace")
    axes[0].set_ylabel("Allocated vCPUs (hourly mean)")
    handles = [matplotlib.patches.Patch(color=PALE, ec=BLUE, lw=0.8), plt.Line2D([], [], color=ORANGE, lw=1.6),
               plt.Line2D([], [], color=NAVY, lw=1.6, ls=(0, (4, 3)))]
    fig.legend(handles, ["hourly usage", "optimal commitment at the 1-yr discount",
                         "optimal commitment at the 3-yr discount"],
               loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.06), fontsize=7.5)
    fig.tight_layout(w_pad=2.5)
    save(fig, "fig2_example_profiles.png")

# --- Fig 3: customer response to the discount ----------------------------------------------------------------
g = pd.read_csv(OUT / "s3_grid_main.csv")
fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.4))
gg = g[g.d > 0]
for col, name, color, dy in (("commit_rate", "subscriptions committing", NAVY, -5),
                             ("coverage", "usage covered", BLUE, 3), ("utilization", "commitment used", GREY, 0)):
    a.plot(gg.d, gg[col], color=color)
    end_label(a, gg.d.iloc[-1], gg[col].iloc[-1], name, color, dy)
a.set_ylim(0.75, 1.005)
a.yaxis.set_major_formatter(PCT)
d_axis(a, 1.12)
panel(a, "A", "Who commits and how much (d > 0)")
ref_lines(a)
b.plot(g.d, g.d, color=GREY, lw=1, ls=(0, (1, 2)))
b.text(0.74, 0.79, "upper bound: saving = d", color=MUTED, fontsize=7.5, ha="right", va="bottom")
b.plot(g.d, g.saving_share, color=NAVY)
end_label(b, g.d.iloc[-1], g.saving_share.iloc[-1], "usage-weighted", NAVY, 4)
b.plot(g.d, g.saving_share_mean_unweighted, color=BLUE)
end_label(b, g.d.iloc[-1], g.saving_share_mean_unweighted.iloc[-1], "mean across\nsubscriptions", BLUE, -8)
b.yaxis.set_major_formatter(PCT)
d_axis(b, 1.05)
panel(b, "B", "Expected saving, share of the on-demand bill")
ref_lines(b)
fig.tight_layout(w_pad=3)
save(fig, "fig3_customer_response.png")

# --- Fig 4: self-selection by size ---------------------------------------------------------------------------
dec = pd.read_csv(OUT / "s3_deciles.csv")
fig, axes = plt.subplots(1, 3, figsize=(10, 3.0))
w = 0.38
for ax, letter, col, title in ((axes[0], "A", "share_never_idle", "Never idle in 719 hours"),
                               (axes[1], "B", "commit_rate", "Subscriptions committing"),
                               (axes[2], "C", "coverage", "Usage covered")):
    if col == "share_never_idle":
        t = dec[dec.reference == "d_1y"]
        ax.bar(t.size_decile, t[col], width=0.7, color=NAVY, edgecolor="white", linewidth=1)
    else:
        for name, color, off in (("d_1y", BLUE, -w / 2), ("d_3y", NAVY, w / 2)):
            t = dec[dec.reference == name]
            ax.bar(t.size_decile + off, t[col], width=w, color=color, edgecolor="white", linewidth=1,
                   label="at the 1-yr discount" if name == "d_1y" else "at the 3-yr discount")
    ax.set_xticks(range(1, 11))
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_xlabel("Size decile (mean vCPUs, 1 = smallest)")
    panel(ax, letter, title)
h, lab = axes[1].get_legend_handles_labels()
fig.tight_layout(w_pad=2.5)
fig.legend(h, lab, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.07), fontsize=7.5)
save(fig, "fig4_self_selection.png")

# --- Fig 5: provider revenue ---------------------------------------------------------------------------------
fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.4), gridspec_kw={"width_ratios": [1.15, 1]})
a.plot(g.d, g.revenue_ratio, color=NAVY)
end_label(a, g.d.iloc[-1], g.revenue_ratio.iloc[-1], "provider revenue", NAVY)
a.plot(g.d, g.discount_on_covered, color=ORANGE)
end_label(a, g.d.iloc[-1], g.discount_on_covered.iloc[-1], "discount on covered usage (−)", ORANGE)
a.plot(g.d, g.breakage_revenue, color=BLUE)
end_label(a, g.d.iloc[-1], g.breakage_revenue.iloc[-1], "payments for unused\ncommitments (+)", BLUE, 6)
a.set_ylim(0, 1.02)
a.yaxis.set_major_formatter(PCT)
d_axis(a, 1.22)
a.set_ylabel("Share of all-on-demand revenue")
panel(a, "A", "Provider revenue with usage held fixed")
ref_lines(a)
t = dec[dec.reference == "d_1y"]
b.bar(t.size_decile - w / 2, t.share_of_usage, width=w, color=LIGHT, edgecolor="white", linewidth=1)
b.bar(t.size_decile + w / 2, t.share_of_savings, width=w, color=NAVY, edgecolor="white", linewidth=1)
b.text(9.6, t.share_of_usage.iloc[-1] + 0.02, f"usage\n{t.share_of_usage.iloc[-1]:.1%}", ha="right", va="bottom",
       fontsize=7.5, color=BLUE, fontweight="bold")
b.text(10.4, t.share_of_savings.iloc[-1] + 0.02, f"savings\n{t.share_of_savings.iloc[-1]:.1%}", ha="left",
       va="bottom", fontsize=7.5, color=NAVY, fontweight="bold")
b.set_ylim(0, 0.98)
b.set_xlim(0.4, 11.2)
b.set_xticks(range(1, 11))
b.yaxis.set_major_formatter(PCT)
b.set_xlabel("Size decile (1 = smallest)")
panel(b, "B", "Shares of usage and net savings, 1-yr discount")
fig.tight_layout(w_pad=3)
save(fig, "fig5_provider_revenue.png")

# --- Fig 6: out of sample ------------------------------------------------------------------------------------
o = pd.read_csv(OUT / "s3_oos_grid.csv")
s3 = json.loads((OUT / "s3_results.json").read_text())
ref = [s3["F_d_1y"], s3["F_d_3y"]]
fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.4))
o["gap_planned"] = 100 * o.gap_planned_minus_realized
o["gap_known"] = 100 * o.gap_foresight_minus_realized
a.plot(o.d, o.gap_known, color=NAVY)
a.plot(o.d, o.gap_planned, color=BLUE, ls=(0, (4, 3)))
for key, color in (("gap_foresight_minus_realized", NAVY), ("gap_planned_minus_realized", BLUE)):
    a.scatter([d1, d3], [100 * r[key] for r in ref], s=26, color=color, edgecolor="white", linewidth=1, zorder=5)
end_label(a, o.d.iloc[-1], o.gap_known.iloc[-1], "perfect foresight\n− realized (post hoc)", NAVY, 14)
end_label(a, o.d.iloc[-1], o.gap_planned.iloc[-1], "plan (days 1–15)\n− realized", BLUE, -14)
d_axis(a, 1.12)
a.set_ylim(0, None)
a.set_ylabel("Saving-rate gap (percentage points)")
panel(a, "A", "Realized saving below two benchmarks")
ref_lines(a)
oo = o[o.d > 0]
b.plot(oo.d, oo.share_committers_losing, color=NAVY)
b.plot(oo.d, oo.loss_usage_share, color=BLUE, ls=(0, (4, 3)))
b.scatter([d1, d3], [r["share_committers_losing"] for r in ref], s=26, color=NAVY, edgecolor="white", zorder=5)
b.scatter([d1, d3], [r["loss_usage_share"] for r in ref], s=26, color=BLUE, edgecolor="white", zorder=5)
end_label(b, oo.d.iloc[-1], oo.share_committers_losing.iloc[-1], "committers paying\nmore than on demand", NAVY, 4)
end_label(b, oo.d.iloc[-1], oo.loss_usage_share.iloc[-1], "their share of\nusage, days 16–30", BLUE, 10)
d_axis(b, 1.12)
b.set_ylim(0, max(oo.share_committers_losing.max(), oo.loss_usage_share.max()) * 1.08)
b.yaxis.set_major_formatter(PCT)
panel(b, "B", "Commitments that lose money in days 16–30")
ref_lines(b)
fig.tight_layout(w_pad=3)
save(fig, "fig6_out_of_sample.png")

# --- Fig 7: term scenario ------------------------------------------------------------------------------------
tc = pd.read_csv(OUT / "s4_term_choice.csv")
ph = pd.read_csv(OUT / "s5_posthoc_term.csv")
allt = pd.concat([tc[["sigma_1y", "option", "share_subscriptions"]].assign(post=False),
                  ph[["sigma_1y", "option", "share_subscriptions"]].assign(post=True)])
sig = list(dict.fromkeys(allt.sigma_1y))
fig, ax = plt.subplots(figsize=(7.4, 3.0))
bottom = np.zeros(len(sig))
for opt, color, lab in (("on_demand", PALE, "on demand only"), ("1yr", BLUE, "1-year commitment"),
                        ("3yr", NAVY, "3-year commitment")):
    v = np.array([allt[(allt.sigma_1y == s) & (allt.option == opt)].share_subscriptions.iloc[0] for s in sig])
    ax.bar(range(len(sig)), v, bottom=bottom, width=0.7, color=color, edgecolor="white", linewidth=2, label=lab)
    bottom += v
ax.set_xticks(range(len(sig)), [f"{s:g}" for s in sig])
ax.axvline(tc.sigma_1y.nunique() - 0.5, color=MUTED, lw=0.8, ls=(0, (3, 3)))
ax.text(tc.sigma_1y.nunique() - 0.4, 1.02, "post hoc grid", color=MUTED, fontsize=7.5, va="bottom")
ax.text(-0.4, 1.02, "planned grid", color=MUTED, fontsize=7.5, va="bottom")
ax.set_ylim(0, 1.1)
ax.yaxis.set_major_formatter(PCT)
ax.set_xlabel("Assumed level uncertainty over one year, σ (over three years √3·σ)")
ax.set_ylabel("Share of subscriptions")
ax.grid(axis="x", visible=False)
panel(ax, None, f"Scenario S1: contract choice at list discounts ({CONFIG['s1_nodes']} quantile nodes)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3)
sig_star = 2 * norm.ppf((1 + d3 - d1) / 2) / (np.sqrt(3) - 1)  # below it, 3-yr beats 1-yr for any profile
sig_choice = (norm.ppf(d3) - norm.ppf(d1)) / (np.sqrt(3) - 1)  # threshold when each term picks its own commitment
print(f"Fig. 7 bounds (post hoc): same commitment {sig_star:.3f}, own commitment {sig_choice:.3f}")
save(fig, "fig7_term_scenario.png")

# --- Fig 8: rival scenario -----------------------------------------------------------------------------------
rv = pd.read_csv(OUT / "s4_rival_grid.csv")
drs, scs = sorted(rv.rival_discount.unique()), sorted(rv.switch_cost.unique())
M = np.array([[rv[(rv.rival_discount == dr) & (rv.switch_cost == s)].revenue_max_d.iloc[0] for s in scs]
              for dr in drs])
Rv = np.array([[rv[(rv.rival_discount == dr) & (rv.switch_cost == s)].revenue_at_max.iloc[0] for s in scs]
               for dr in drs])
fig, ax = plt.subplots(figsize=(5.8, 3.5))
cmap = matplotlib.colors.LinearSegmentedColormap.from_list("seq", [PALE, LIGHT, BLUE, NAVY])
im = ax.imshow(M, cmap=cmap, vmin=0, vmax=0.55, aspect="auto")
for i in range(len(drs)):
    for j in range(len(scs)):
        ax.text(j, i, f"d = {M[i, j]:.2f}\nrevenue {Rv[i, j]:.1%}", ha="center", va="center", fontsize=7.5,
                color="white" if M[i, j] > 0.3 else INK)
for i in range(len(drs) + 1):
    ax.axhline(i - 0.5, color="white", lw=2)
for j in range(len(scs) + 1):
    ax.axvline(j - 0.5, color="white", lw=2)
ax.set_xticks(range(len(scs)), [f"{s:.0%}" for s in scs])
ax.set_yticks(range(len(drs)), [f"{d:.0%}" for d in drs])
ax.set_xlabel("Switching cost, share of the subscription's on-demand bill")
ax.set_ylabel("Rival's commitment discount")
ax.grid(False)
for sp in ax.spines.values():
    sp.set_visible(False)
panel(ax, None, "Scenario S2: revenue-maximizing discount, 0.01 grid")
cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03, format=PCT)
cb.set_label("revenue-maximizing d", color=INK2)
cb.outline.set_visible(False)
cb.ax.tick_params(size=0)
save(fig, "fig8_rival_scenario.png")
print("figures written:", sorted(p.name for p in FIG.glob("fig[1-8]_*.png")
                                 if not (args.skip_profile and p.name.startswith("fig2_"))))
