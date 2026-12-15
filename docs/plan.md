# Analysis plan: commitment discounts under uncertain usage

Written 2026-12-13, after checking the two datasets' documentation and licenses and before any usage or price
values were read. Its SHA-256 was recorded on 2026-12-14T00:47:24Z, before the first analysis run. The text as
hashed is `docs/plan_original.md` (check: `shasum -a 256 -c docs/plan_original.sha256`); this file adds the
amendments below. Changes made after
the data are read are listed under "Amendments" at the end, with date and reason. Every analysis fixed in this
plan is reported, whether or not its result supports the predictions.

This is a model plus scenario analysis calibrated to public data. It does not estimate elasticities and it does
not describe the behaviour of AWS customers. Usage covers one 30-day window.

## 1. Decision makers, options, trade-offs

| Who decides | Options | Trade-off |
|---|---|---|
| Customer (one cloud subscription; in practice its finance or FinOps team, with usage driven by engineers) | Pay on demand only; or buy an hourly commitment `c` for a term (1 or 3 years) at a discount `d` off the on-demand price, paying on demand for usage above `c` | Each committed unit costs `(1-d)p` every hour whether used or not. It saves `d·p` in hours when usage exceeds it and wastes `(1-d)p` in hours when it does not. Usage is uncertain, and more so over a longer term |
| Provider | The discount `d` for each term; whether to offer commitments at all | A higher `d` draws more customers and more of their usage into commitments, but it also cuts the price of usage the provider would have sold on demand. Unused commitment ("breakage") is revenue with no usage behind it. The benefits a provider may seek (retained or new usage, steadier demand for capacity planning) are not in these data |

Left out of the model: spot capacity, payment options (upfront vs. monthly) and the time value of money, instance
family restrictions (usage is pooled across VM sizes, as in a compute-wide savings plan), resale of commitments,
risk preferences, and any response of usage to price.

## 2. Customer model

Hours `t = 1..T`. Customer `i` uses `u_it ≥ 0` vCPUs in hour `t` (average vCPUs allocated in the hour). The
on-demand price is `p` per vCPU-hour, normalised to 1 and assumed equal across VM sizes. A commitment `c ≥ 0`
is billed at `(1-d)p` per hour. The hourly bill is

    B_it(c) = (1-d)·p·c + p·max(u_it − c, 0).

The customer chooses `c` to minimise expected hourly cost under its usage distribution `F_i`. The marginal unit
of commitment costs `(1-d)p` and saves `p` with probability `P(u > c)`, so the optimum is the critical fractile
of a newsvendor problem:

    c_i*(d) = F_i^{-1}(d),   the d-quantile of hourly usage.

Implications used below:

- **Who commits.** `c_i* > 0` if and only if the share of idle hours `z_i = P(u_it = 0)` is below `d`. The
  lowest discount at which a subscription commits anything is `z_i`.
- **Coverage** (share of usage billed at the committed rate): `E[min(u, c*)] / E[u]`.
- **Utilisation** (share of the commitment used): `E[min(u, c*)] / c*`.
- **Expected saving** relative to on demand: `S_i(d) = p ∫_0^{c*} (d − F_i(x)) dx ≥ 0`, reported as a share
  of the on-demand bill `p·E[u_i]`.
- **Provider revenue with usage held fixed**: `R(d) = Σ_i E[B_i(c_i*)] = R_0 − Σ_i S_i(d)`, where
  `R_0 = p Σ_i E[u_i]`. With usage fixed, each dollar customers save is a dollar of provider revenue.
  The change decomposes into the discount on covered usage and breakage:
  `R(d) − R_0 = −d·p·Σ E[min(u, c*)] + (1−d)·p·Σ E[(c* − u)^+]`.
  The revenue the discount gives away is also the break-even amount: the discount pays for itself only if it
  retains or attracts at least that much revenue that would otherwise be lost.

## 3. Data (checked before this plan was written)

- **Usage.** Azure Public Dataset V2 (2019), VM table: one row per VM with encrypted subscription id, creation
  and deletion timestamps (seconds from trace start, 30 consecutive days), and a virtual-core bucket
  (2, 4, 8, 12, 24, 30). Licence CC-BY 4.0. The trace is a representative subset of Microsoft's *first-party*
  (internal) VM workload in one region, not external customers. 6,687 subscriptions are documented.
  The 5-minute CPU readings (156 GB compressed) are not needed: commitments are billed on allocated capacity,
  not CPU utilisation.
- **Prices.** AWS Price List bulk files for us-east-1: the EC2 offer file (version 20261211174825) for on-demand
  and Reserved Instance prices, and the Compute Savings Plans file (version 20261211024853). The files carry
  AWS's own disclaimer and no open licence; this project uses a small table of list prices derived from them,
  cites the source and version, and does not redistribute the files.

## 4. Construction

- **Instance types** for calibration: m5.large, m6i.large, m7i.large, c6i.large, r6i.large, m6g.large,
  m7g.large, t3.medium. Linux/UNIX, shared tenancy, no pre-installed software, us-east-1.
- **Discounts.** For each type: `d = 1 − committed hourly rate / on-demand hourly rate` for the 1-year and 3-year
  Compute Savings Plan and the 1-year and 3-year Standard Reserved Instance, no upfront. Partial and all upfront
  RIs are converted to an effective hourly rate (upfront fee spread over the term's hours, no discounting) and
  reported in the calibration table. The reference discounts `d_1y` and `d_3y` are the medians across the eight
  types of the Compute Savings Plan, no upfront. The range across types and products is shown.
- **Usage panel.** For each subscription, `u_it` = vCPU-seconds of its VMs alive in hour `t`, divided by 3,600,
  for `t = 1..720`. A VM is alive on `[created, deleted)`, clipped to `[0, 30 days)`; the core bucket "30"
  (more than 24 cores) is used as 30 vCPUs.
- **Sample.** All subscriptions with positive VM time in the window. Results are reported both per
  subscription (unweighted) and weighted by usage.
- **Stability and size measures.** Idle share `z_i`; coefficient of variation of hourly usage `CV_i`; base-load
  ratio `q10_i / mean_i` (10th percentile over mean); size = mean hourly vCPUs. Size deciles are cut on mean
  usage.
- **Discount grid.** `d` from 0 to 0.80 in steps of 0.01, with markers at `d_1y` and `d_3y`.

## 5. Analyses and predictions

Predictions marked *mechanical* follow from the model for any usage data; they serve as code checks, and their
magnitudes are the empirical content. The others depend on the data and can fail.

**A. Calibration.** Table and figure of on-demand and committed rates and discounts by type and product.

**B. Self-selection on the extensive margin.**
- P1 (mechanical): the share of subscriptions committing rises with `d`; subscription `i` commits iff `z_i < d`.
- P2 (data): heavier users have more stable usage. Spearman correlation of log mean usage with `z_i` and with
  `CV_i` is negative; at `d_1y` and `d_3y` the commit rate and coverage rise across size deciles.

**C. Intensive margin.**
- P3 (mechanical in direction): coverage rises with `d`; in-sample utilisation of the commitment falls with `d`.

**D. Customer cost.**
- P4 (data): the expected saving share rises with `d` and is concentrated among stable, heavy subscriptions: the
  top size decile's share of total savings exceeds its share of total usage.

**E. Provider revenue, usage held fixed.**
- P5 (mechanical in sign): `R(d)/R_0` falls with `d`. Reported with its decomposition and with the share of the
  revenue given away that goes to each size decile. Data prediction: at `d_1y`, breakage offsets less than a
  quarter of the discount on covered usage.

**F. Commitment chosen under uncertainty (out of sample).** Each subscription chooses `c` from its own usage on
days 1–15 (hours 1–360) and is billed on days 16–30 (hours 361–720). Sample: subscriptions with positive usage in
days 1–15.
- P6 (data): realised savings are below planned savings at `d_1y` and `d_3y`; some committing subscriptions pay
  more than on demand; the share that loses money and the planned-minus-realised gap both grow with `d`.
  Provider revenue under realised usage is reported next to the in-sample `R(d)`.

**S1. Scenario: term length.** The level of usage over a term is uncertain. For each subscription, usage over a
term is `M·u_it`, with `u_it` drawn from the subscription's observed 30-day distribution and a single level
multiplier `M ~ LogNormal(−σ²/2, σ)` (mean 1) for the whole term, unknown when committing. `σ_3y = √3·σ_1y`, and
`σ_1y ∈ {0, 0.1, 0.2, 0.3, 0.5}`. Each subscription picks the option with the lowest expected hourly cost among
on demand only, a 1-year commitment at `d_1y`, and a 3-year commitment at `d_3y` (each with its own optimal `c`;
`M` integrated over 50 quantile nodes). Reported: shares of subscriptions and of usage choosing each option, for
every `σ_1y`.
- P7: as `σ_1y` rises, the 3-year share falls, and 3-year choosers have lower `CV` and idle share than 1-year
  choosers.

**S2. Scenario: a rival's discount.** A rival charges the same on-demand price and offers commitments at discount
`d_r ∈ {0.2, 0.3, 0.4, 0.5}`. Switching costs `s ∈ {0, 0.02, 0.05, 0.10}` of the subscription's on-demand bill.
A subscription stays if its expected bill at the provider is at most its bill at the rival plus `s·p·E[u_i]`;
otherwise it moves all usage. For each cell the provider's revenue is computed on the `d` grid. Reported, for all
16 cells: the revenue-maximising `d`, revenue at that `d` and at `d = 0` relative to `R_0`, and the stability of
subscriptions that leave at `d = 0`.
- P8: the revenue-maximising `d` is positive when `s` is small relative to the savings a rival commitment offers
  stable subscriptions; the subscriptions lost at `d = 0` have lower idle share and `CV` than those kept.

**Robustness (fixed here).** R1: drop subscriptions with less than 24 vCPU-hours in the window. R2: drop the first
and last day (hours 1–24 and 697–720) to limit edge effects from VMs that start before or end after the window.
B–E are repeated under R1 and R2.

**Example profiles (selection rule fixed here).** Among subscriptions with mean usage at or above the median, the
three whose `CV` is closest to the 10th, 50th and 90th percentile of `CV` in that group are plotted with
`c*` at `d_1y` and `d_3y`.

## 6. What the data can and cannot say

Can: how the optimal commitment and its cost consequences vary with the discount across a large set of real
hourly usage profiles; which kinds of profiles select into commitments; how much revenue a discount gives away
when usage does not respond to it.

Cannot: how much usage responds to price or contract terms (no price variation in the trace); how AWS customers
behave; usage over a 1- or 3-year term (30 days observed); costs or the value of predictable demand to the
provider; competition. S1 and S2 rest on assumed parameters and are reported over their full grids.

## 7. Reporting rules

- All analyses above are reported, including those that do not support the predictions.
- No simulated usage is presented as observed. S1 rescales observed profiles by an assumed multiplier and is
  labelled as a scenario.
- Seeds are fixed in `code/config.json` (S1 uses deterministic quantile nodes; no random draws are needed).

## Amendments

All made on 2026-12-13, after the structure check (`output/s0_verify_data.txt`) and the first build of the usage
panel, before any analysis in Section 5 was run.

1. **VM lifetime.** 5.4% of VMs have `deleted = created`. Following the dataset's own analysis notebook, a VM is
   alive on `[created, created + max(deleted − created, 300 s))`. The core bucket is labelled `>24` in the raw
   file (not `30`); it is counted as 30 vCPUs, as in that notebook. No `12` bucket appears in the VM table.
2. **Last hour.** Timestamps end at 2,591,400 s, and VMs still running at the end of the trace are recorded as
   deleted then, so each shows at most 50 of the 60 minutes of hour 720. *[Corrected on 2026-12-14: this
   item first said that no VM time falls in the last 600 s. In fact 114 VMs created at
   2,591,400 s run to 2,591,700 s under the 300 s minimum lifetime; only the last 300 s are empty.]* The panel
   therefore uses the 719 complete hours. The out-of-sample billing window (F) becomes hours 361–719, and R2 drops hours 1–24 and
   697–719.
3. **Savings Plans file.** The Compute Savings Plans price file also lists EC2 Instance Savings Plans (tied to one
   instance family). Both are reported in the calibration table. The reference discounts `d_1y` and `d_3y` remain
   the Compute Savings Plan, no upfront, as planned.

## Post hoc additions (2026-12-14)

None of these alters the planned analyses above; they are listed so that the plan and the code can be compared.
The original plan and its checksum are unchanged.

- **P6, share losing money.** The plan's P6 refers to committing subscriptions. The first run correlated `d` with
  the share of *all* subscriptions that lose money; the code reports the share among committers, as planned, and
  the other share beside it. The trend statistic (Spearman correlation over the positive grid points) was chosen
  after the plan; so were the perfect-foresight benchmark in F, the description by dominant VM category, the
  base-load-ratio correlation and the comparison with convertible Reserved Instances.
- **R1 and R2.** The plan repeats B–E under R1 and R2. The code reports P1, P3, P4 and P5 checks and every size
  decile's shares of savings and usage under both.
- **Presentation and choices made after the plan.** Analysis A is shown as a table by type
  (`data/derived/aws_prices.csv`) and a figure of no-upfront discounts only. The size-decile rank correlations, row
  order for ties, the S2 diagnostics at the rival discount net of switching costs, the reported CV cutoffs and the
  near-full-coverage tolerance were not fixed in advance. Dominant VM category uses the 720-hour construction
  window; the outcomes use 719 hours. The participation threshold is an infimum, ties go to the smallest
  commitment, and the S1 diagnostic bounds uncertainty from above for a given discount spread.
- **Step 7** (`code/s7_robustness.py`): alternative VM-lifetime and vCPU-bucket rules, the range of list discounts
  across instance types, loss sizes and two other splits of the 30 days, the uncertainty threshold below which the
  three-year term dominates in S1, the number of quantile nodes in S1, and ties in mean usage at size-decile
  boundaries.
- **Step 8** (`code/s8_exact_checks.py`, `output/s8_exact_checks.json`): exact full coverage (peak usage at or below
  the commitment), exact constant profiles (maximum equals minimum), the loss groups (own participants, common
  participants, and subscriptions losing at both discounts), the repricing decomposition, and the revenue at the
  sufficient S2 discount `(d_r − s)/(1 − s)`. Of the holdout loss figures only the two own-group frequencies were
  planned. The 50-node S1 analysis and the 0.01 S2 grid are kept as planned.
- **Step 9** (`code/s9_extensions.py`): losses at both discounts with the group held fixed; the perfect-foresight
  shortfall split by over- and under-commitment in all three splits; the repricing decomposition in both orders;
  the revenue-maximising S2 discount over all discounts; and S1 on a common three-year path with annual renewal.
  It writes `output/s9_extensions.json`, `output/s9_holdout_gap.csv`, `output/s9_s2_continuous.csv` and
  `output/s9_s1_common_path.csv`.
- Derivations are in `docs/analytical_checks.md`; steps 8 and 9 are tested in `tests/test_checks.py` and
  `tests/test_extensions.py`. `code/s1_aws_prices.py` checks that each Reserved Instance price carries the fee
  components of its payment option.
