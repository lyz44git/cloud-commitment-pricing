# Who buys cloud commitments, and what does the discount cost?

**At the median one-year Compute Savings Plan discount of 26.6%, 82% of subscriptions commit in the model.
Those committers hold 99% of usage, and commitments (capacity paid for every hour, used or not) cover 92.2% of all usage.**

When does a discount persuade a customer to commit for one or three years instead of paying on demand?
And what does the provider give up or gain?

A customer commits only when the discount exceeds its idle share.
It then commits up to the d-quantile of its hourly usage, where d is the discount.
With usage held fixed, the provider gives up 24% of on-demand revenue at the one-year discount and 46% at the three-year discount of 49.3%.
Breakage (revenue from unused commitments) offsets 2.5–3% of the gross discount on covered usage.
The provider's potential gains come from retained or new usage and from capacity planning; a rival-offer scenario illustrates retention.

**Scope.** This is a model plus scenario analysis calibrated to public data.
Discounts come from the AWS Price List (eight Linux instance types, us-east-1).
Usage comes from the [Azure Public Dataset V2](https://github.com/Azure/AzurePublicDataset): 6,687 anonymized subscriptions over 30 days of Microsoft's own (first-party) workload.
The data contain no price variation and no observed AWS contract choices, so the analysis does not estimate demand, measure long-term contract risk or describe AWS customers, and it is not a pricing recommendation.

<a id="question"></a>
## 1. Idle share decides who commits; the usage quantile decides how much

**A committed unit saves money in hours when it is used and costs money in hours when it sits idle.**

| Who decides | Options | Trade-off |
|---|---|---|
| Model customer (one subscription) | On demand only; or an hourly commitment `c` for 1 or 3 years at discount `d`, with usage above `c` billed on demand | Each committed unit costs `(1−d)p` every hour, used or not. It saves `d·p` in hours when usage exceeds it and wastes `(1−d)p` when it does not. Usage is uncertain; scenario S1 assumes greater level uncertainty over the longer term |
| Provider | The discount for each term; whether to offer commitments at all | A higher `d` can draw more subscriptions and usage into commitments. It also cuts the price of usage the provider would have sold on demand. Unused commitment ("breakage") generates revenue without usage. The data do not capture potential gains from retained or new usage or from steadier demand for capacity planning |

**Customer model.** Customer `i` uses `u_it` vCPUs in hour `t` and minimizes its expected hourly bill.
Customers are risk-neutral and take usage as given, unaffected by the price schedule.
The model normalizes the on-demand price `p` to 1 per vCPU-hour, with the same rate per vCPU across VM sizes; an actual [AWS Compute Savings Plan](https://docs.aws.amazon.com/savingsplans/latest/userguide/what-is-savings-plans.html) is a commitment in dollars per hour, with discounts that vary by instance type.
Under commitment `c`, the hourly bill is `B_it(c) = (1−d)·c + max(u_it − c, 0)`.
The marginal committed unit costs `1−d` and saves 1 with probability `P(u > c)`, which gives the newsvendor critical fractile
([Arrow, Harris and Marschak, 1951](https://doi.org/10.2307/1906813)):

    c_i*(d) = F_i^{-1}(d) = min{c ≥ 0 : F_i(c) ≥ d},   the d-quantile of the customer's hourly usage.

Four implications guide the analysis.

- **Participation.** A customer commits a positive amount if and only if its idle share `z_i` is below `d`, so `z_i` is the participation threshold.
- **Coverage and utilization.** Coverage, the share of usage covered by commitments (`E[min(u, c*)]/E[u]`), is nondecreasing in `d`. Utilization, the share of a positive commitment that is used (`E[min(u, c*)]/c*`), is nonincreasing in `d`.
- **Savings.** Expected saving is `S_i(d) = ∫_0^{c*} (d − F_i(x)) dx ≥ 0`. For `E[u] > 0` and `0 < d < 1`, the saving rate equals `d × coverage − (1−d) × E[(c* − u)^+]/E[u]`, so it reaches its upper bound `d` only when all usage is covered *and* no commitment is idle.
- **Provider revenue.** With usage held fixed, provider revenue equals the sum of customers' bills, so `R(d) = R_0 − Σ_i S_i(d)`. The change splits into the discount on covered usage and breakage: `R(d) − R_0 = −d·Σ E[min(u, c*)] + (1−d)·Σ E[(c* − u)^+]`. When the same usage distribution determines both the optimal commitment and the expected bill, the envelope theorem gives `dR/dd = −Σ_i c_i*(d) ≤ 0` wherever the derivative exists. With usage fixed and no rival, a zero discount maximizes expected revenue; realized revenue in a different window can exceed the on-demand baseline.

The analysis quantifies the revenue change, the distribution of savings and the amount of breakage.

Offering both rates sorts customers by the shape of their usage profiles.
This is the logic of screening models ([Mussa and Rosen, 1978](https://doi.org/10.1016/0022-0531(78)90085-6), [Maskin and Riley, 1984](https://doi.org/10.2307/2555674)); the model evaluates list discounts rather than solving for an optimal menu.
Consumers choosing calling plans sort in a similar way ([Miravete, 2003](https://doi.org/10.1257/000282803321455304), [Lambrecht, Seim and Skiera, 2007](https://doi.org/10.1287/mksc.1070.0283), [Grubb, 2009](https://doi.org/10.1257/aer.99.5.1770)).

The model omits spot capacity, the time value of upfront payments, instance-family restrictions, per-type rates and resale of commitments.

**Predictions fixed in the plan.**

- P1 (mechanical): the share committing rises with `d`; a subscription commits iff `z_i < d`.
- P2 (data): heavier users have steadier usage, so commit rates and coverage rise across size deciles.
- P3 (mechanical in direction): coverage rises and utilization falls with `d`.
- P4 (data): savings rise with `d` and are concentrated among stable, heavy subscriptions (top size decile's share of savings above its share of usage).
- P5: revenue falls with `d` (mechanical in sign), and at the one-year discount breakage offsets less than a quarter of the discount on covered usage.
- P6 (data): commitments chosen on days 1–15 save less on days 16–30 than planned, some committing subscriptions lose money, and both the shortfall and the share of committers losing money grow with `d`.
- P7 and P8 concern the two scenarios in Section 7.

<details>
<summary>Technical detail: ties and kinks</summary>

When several commitments are optimal (at `d = z_i` every `c` between zero and the next usage level costs the same), the model selects the smallest, so a subscription commits only when the discount strictly exceeds `z_i`. At a quantile jump, the left and right slopes of revenue equal the negatives of the smallest and largest optimizers, respectively.

</details>

<a id="data"></a>
## 2. The calibration pairs AWS list discounts with 30 days of Azure usage

**Usage.** Usage is hourly allocated vCPU capacity, the quantity commitments are billed on.
The [Azure Public Dataset V2](https://github.com/Azure/AzurePublicDataset) VM table ([Cortez et al., 2017](https://doi.org/10.1145/3132747.3132772), CC-BY 4.0) covers 2,695,548 VMs.
Each row records an encrypted subscription ID, creation and deletion timestamps over 30 consecutive days and a virtual-core bucket.
The trace is a representative subset of Microsoft's first-party workload in one region.
Hourly usage sums the vCPU-seconds allocated to a subscription's VMs in the hour and divides by 3,600.
The panel keeps the 719 complete hours, totaling 468.9 million vCPU-hours, and excludes CPU utilization readings.

Across all 6,687 subscriptions, usage is highly concentrated and mostly steady.
The median subscription averages 17.7 vCPUs. The top size decile accounts for 77.6% of usage and the top 1% for 34.1%. Of the subscriptions, 77.4% have positive allocated capacity in every observed hour, and the median coefficient of variation (CV) is about 0.018.

**Prices.** The reference discounts are the medians for Compute Savings Plans with no upfront payment (`d_1y` = 26.6% and `d_3y` = 49.3%).
They come from the us-east-1 AWS Price List bulk files for eight shared-tenancy Linux instance types with no pre-installed software.
The discount equals one minus the ratio of the committed hourly rate to the on-demand rate.
[`data/README.md`](data/README.md) lists download instructions, versions and checksums.

**Plan.** A dated analysis plan, [`docs/plan.md`](docs/plan.md), records the model, the eight predictions and the primary analyses (A–F, S1, S2, R1 and R2).
Post hoc analyses are labeled throughout, with derivations in [`docs/analytical_checks.md`](docs/analytical_checks.md).

<details>
<summary>Technical detail: panel construction, price files and the plan record</summary>

Following the dataset's own analysis notebook, a VM lives `max(deleted − created, 300)` seconds. Core counts are bucket-based proxies. As in the notebook, the analysis uses the labels for buckets 2, 4, 8 and 24 and counts `>24` as 30 vCPUs (Section 8 varies both rules). Over all 720 hours the panel's total equals the VM table's 469.4 million vCPU-hours (the documentation states "more than 380 million"). Hour 720 is incomplete: timestamps end at 2,591,400 s, and VMs still running then are recorded as deleted at that time, so the hour's usage is 84% of hour 719's.

The analysis filters the AWS Price List bulk files for us-east-1 (EC2 offer version 20261211174825, Savings Plans version 20261211024853) to shared-tenancy Linux instances with no pre-installed software. The eight instance types are m5.large, m6i.large, m7i.large, c6i.large, r6i.large, m6g.large, m7g.large and t3.medium. Reserved Instance upfront fees are spread over the term's hours without discounting. For Savings Plans, the code reads the published `DiscountedRate` directly.

The author reports writing [`docs/plan.md`](docs/plan.md) after checking the documentation and licenses for both datasets but before reading any per-subscription usage or price values, and recording the plan's SHA-256 before the first analysis run. The hash shows that [`docs/plan_original.md`](docs/plan_original.md) is the text as hashed (`shasum -a 256 -c docs/plan_original.sha256`); it cannot by itself show when the text was written. The amendments in `docs/plan.md` place the lifetime convention, last-hour exclusion and second Savings Plan product after the structure check and the first panel build, before the Section 5 analyses. Analyses A–F, S1, S2, R1 and R2 are reported. Post hoc analyses include the trend statistic for P6, the perfect-foresight benchmark in Section 6, the description by dominant VM category, the base-load-ratio correlation and the comparison with convertible Reserved Instances. The other post hoc analyses are in `code/s5_posthoc.py`, `code/s7_robustness.py` (Section 8), `code/s8_exact_checks.py` and `code/s9_extensions.py`, with derivations in [`docs/analytical_checks.md`](docs/analytical_checks.md); `docs/plan.md` lists them.

</details>

<a id="calibration"></a>
## 3. Family-specific products carry list discounts 6 to 7 points higher

<img src="figures/fig1_aws_discounts.png" alt="Dot plot of no-upfront discounts for eight Linux instance types under four commitment products, one-year and three-year terms, with medians marked." width="80%">

**Figure 1. AWS list discounts.** *Notes:* Each point is one of eight Linux instance types in us-east-1, no upfront payment; bars are medians across types. The orange bars are the Compute Savings Plan medians used as reference discounts throughout: 26.6% for one year and 49.3% for three years. Source: AWS Price List files (`data/README.md`).

Family-specific products carry larger no-upfront list discounts than the Compute Savings Plan and the convertible Reserved Instance.
The [full calibration table](data/derived/aws_prices.csv) gives on-demand rates, effective rates and discounts
by instance type. The figure summarizes contracts with no upfront payment. The convertible RI comparison is post hoc.

| Product, no upfront | 1-year: median [min, max] | 3-year: median [min, max] |
|---|---|---|
| Compute Savings Plan (any family) | 26.6% [26.0, 27.9] | 49.3% [47.8, 51.7] |
| EC2 Instance Savings Plan (one family) | 33.9% [33.8, 37.5] | 55.3% [54.6, 57.3] |
| Reserved Instance, convertible | 26.6% [26.0, 27.9] | 49.3% [47.8, 51.7] |
| Reserved Instance, standard | 33.9% [33.8, 37.5] | 55.3% [54.6, 57.3] |

For each of the eight instance types, the Compute Savings Plan and the convertible Reserved Instance have the same no-upfront discount.
So do the EC2 Instance Savings Plan and the standard Reserved Instance.
With partial or full upfront payment, the discounts within each pair differ by up to 0.6 points (post hoc).

The family-specific products carry discounts about 7 points higher over one year and 6 points higher over three years.
For all-upfront Compute Savings Plans, the published rates imply median discounts of 31.4% and 54.0%.
The products differ in more than family flexibility, so the gap prices a bundle of features rather than flexibility alone, and the upfront comparison does not isolate the value of paying early.

<a id="selection"></a>
## 4. Modeled committers hold 99.1% of usage, and commitments cover 92.2%

<img src="figures/fig2_example_profiles.png" alt="Three panels of hourly allocated vCPUs over 30 days for subscriptions of low, median and high variability, with the optimal commitments at the two reference discounts." width="100%">

**Figure 2. Three usage profiles and their optimal commitments.** *Notes:* Hourly allocated vCPUs over the 30-day trace for three subscriptions at or above median size, chosen by the planned rule (coefficient of variation closest to its 10th, 50th and 90th percentiles). The lines are the optimal commitments, the d-quantile of hourly usage, at the one-year (orange) and three-year (dashed navy) reference discounts.

The gap between committers' share of usage (99.1%) and coverage (92.2%) is usage above each committer's d-quantile, which is billed on demand.
Non-committers have low median usage and a high median idle share.
A flat profile commits its full usage.

| | 1-year discount (26.6%) | 3-year discount (49.3%) |
|---|---|---|
| Subscriptions committing | 82.1% (5,488) | 84.3% (5,635) |
| Their share of usage | 99.1% | 99.6% |
| Usage covered by commitments, share of all usage | 92.2% | 95.3% |
| Usage covered, share of committers' own usage (post hoc) | 93.1% | 95.7% |
| Commitment used | 99.1% | 97.2% |
| Median idle share: committers / others | 0.00 / 0.90 | 0.00 / 0.94 |
| Median CV: committers / others | 0.0001 / 3.34 | 0.0003 / 4.32 |
| Median size, vCPUs: committers / others | 28.3 / 0.34 | 27.2 / 0.21 |

<img src="figures/fig3_customer_response.png" alt="Two panels: commit rate, usage coverage and utilization by discount; expected saving by discount against the upper bound saving equals d." width="100%">

**Figure 3. Customer response to the discount.** *Notes:* Panel A shows, for each positive discount on the 0.01 grid, the share of the 6,687 subscriptions that commit, the share of all usage covered by commitments and the share of committed capacity used. Panel B shows the expected saving as a share of the on-demand bill, weighted by usage and averaged across subscriptions; the dotted line is the upper bound, a saving equal to d. Dashed orange lines mark the reference discounts. Usage is held fixed.

The 5,173 never-idle subscriptions (77.4%) commit at any positive discount and set a floor on participation.
Another 718 enter as the discount rises from 1% to 80%, lifting the commit rate by 10.7 points, from 77.9% to 88.6%.
Over the same range, coverage rises from 87% to 98% of all usage.
The commit rule holds with no exceptions on the 81-point discount grid (P1; a code check).

<img src="figures/fig4_self_selection.png" alt="Three bar charts by size decile: share never idle, share committing and share of usage covered, at the one- and three-year discounts." width="100%">

**Figure 4. Who commits, by size.** *Notes:* Subscriptions are grouped into deciles of mean vCPU usage. Panel A shows the share with positive usage in all 719 hours. Panels B and C show the share of subscriptions that commit and the share of usage covered, at the one-year and three-year reference discounts.

Participation rises broadly with size, though neither the commit rate nor coverage rises monotonically.
Larger subscriptions are idle less often (Spearman ρ between log mean usage and idle share −0.62) and have lower CV (ρ = −0.29). At the one-year discount, the commit rate climbs from 0% and 58% in the two smallest deciles to 98–100% from the sixth decile up (post hoc decile correlations: 0.89 for the commit rate, 0.88 for coverage).
Decile 5 commits and covers less than decile 4.
The top decile covers 91.9% of its usage, against 96.3% and 96.5% in deciles 7 and 8.

**Post hoc.** Among the 5,173 never-idle subscriptions, larger ones are *less* steady (ρ between log size and CV +0.36): 89% of the smallest decile have constant usage in every hour, against 8% of the largest.
Part of the size–idle link is mechanical, since idle hours lower mean usage.
In the model, only the idle share decides who commits.
For never-idle subscriptions, coverage depends on the shape of the usage distribution relative to the chosen quantile, not on its scale.

<details>
<summary>Technical detail: example profiles, constant usage and the size–idle link</summary>

The three example profiles follow the rule fixed in the plan (CV closest to the 10th, 50th and 90th percentile among subscriptions at or above median size). Ties go to the first row in panel order: 1,299 subscriptions tie at the 10th percentile, where the CV is zero, and two at the median.

Constant usage means a CV below 0.000001; an exact check of maximum against minimum gives the same set. Part of the size–idle link is mechanical: mean usage equals the share of active hours times mean usage in active hours, so a subscription idle most of the month tends to have a low mean unless its usage is high when active.

</details>

<a id="revenue"></a>
## 5. At fixed usage, breakage offsets only 2.5–3% of the gross discount

<img src="figures/fig5_provider_revenue.png" alt="Two panels: provider revenue, discount on covered usage and payments for unused commitments by discount; shares of usage and of net savings by size decile." width="100%">

**Figure 5. Provider revenue with usage held fixed.** *Notes:* Panel A expresses provider revenue as a share of the revenue if all usage were billed on demand, and splits the change into the discount given on covered usage (subtracted) and payments for unused commitments (added). Panel B compares each size decile's share of total usage with its share of total net savings at the one-year reference discount.

| Usage held fixed | 1-year discount | 3-year discount |
|---|---|---|
| Expected saving, share of on-demand bill (usage-weighted) | 23.9% | 45.6% |
| Median saving across subscriptions | 26.3% | 49.0% |
| Provider revenue / on-demand revenue | 0.761 | 0.544 |
| Discount on covered usage (−) | 24.5% | 47.0% |
| Revenue from unused commitments (+) | 0.6% | 1.4% |
| Breakage as a share of the gross discount on covered usage | 2.5% | 3.0% |
| Top size decile: share of savings / share of usage | 77.2% / 77.6% | 77.4% / 77.6% |

With usage held fixed, provider revenue falls one-for-one with customers' net savings.
Unused capacity is 0.9% of committed units at the one-year discount and 2.8% at the three-year discount, and breakage offsets much less than a quarter of the gross discount (P5).

Savings scale with usage: the top size decile receives 77.2% of savings for 77.6% of usage.
Its saving rate is 23.75%, slightly below the full-sample rate of 23.88%.

<details>
<summary>Technical detail: full coverage and the saving bound</summary>

The upper bound `d` requires full coverage and no idle commitment for `0 < d < 1`. At the one-year discount, 3,286 subscriptions have usage at or below their commitment in every hour, and 31 of them save less than half of `d` (post hoc; a count with a numerical tolerance on mean usage gives 3,295).

</details>

<a id="uncertainty"></a>
## 6. Holdout savings stay close to perfect foresight, and fewer committers overpay at deeper discounts

Each of the 6,284 subscriptions active in days 1–15 sets its commitment at the d-quantile of its days 1–15 usage and is billed on days 16–30.
Total usage is nearly flat across the two halves: days 16–30 (359 hours) carry 1.003 times the usage of days 1–15 (360 hours), or 1.006 times per hour.
Across subscriptions, the ratio of second-half to first-half mean hourly usage runs from 0.60 at the 10th percentile to 1.15 at the 90th, and 5.9% of subscriptions have no usage on days 16–30.

<img src="figures/fig6_out_of_sample.png" alt="Two panels: saving-rate gaps to the plan and to perfect foresight by discount; share of committers paying more than on demand and their share of usage." width="100%">

**Figure 6. Commitments chosen on days 1–15 and billed on days 16–30.** *Notes:* 6,284 subscriptions active in days 1–15. Panel A shows how far the realized saving rate falls below the rate the plan implied and below a same-window perfect-foresight benchmark (post hoc), in percentage points. Panel B shows the share of committing subscriptions that pay more than on demand and their share of total usage in days 16–30. Lines join the 0.01 discount grid; dots mark the exact reference discounts.

| | 1-year discount | 3-year discount |
|---|---|---|
| Committing subscriptions | 5,570 | 5,668 |
| Planned saving (days 1–15) | 24.5% | 46.3% |
| Realized saving (days 16–30) | 22.2% | 43.6% |
| Saving with days 16–30 known (perfect foresight, post hoc) | 24.7% | 46.7% |
| Plan minus realized, percentage points | 2.3 | 2.7 |
| Perfect foresight minus realized, percentage points | 2.5 | 3.1 |
| Commitment used: planned / realized | 99.4% / 97.2% | 97.5% / 95.0% |
| Committers paying more than on demand | 5.3% (293) | 4.4% (251) |
| The same 5,570 committers paying more (post hoc) | 5.3% | 3.6% |
| Median excess cost / own on-demand cost among positive-usage losers in each scenario (post hoc) | 28% | 61% |
| Median excess / own on-demand bill, the 250 positive-usage losers at the lower discount (post hoc) | 28% | 2.5% |
| Median excess / own on-demand bill, the 181 positive-usage losers at the higher discount (post hoc) | 58% | 61% |
| Median excess / own on-demand bill, the same 137 positive-usage losers at both (post hoc) | 123% | 63% |
| Sum of positive overpayments / total holdout on-demand bill (post hoc) | 0.75% | 0.74% |
| Losers' share of second-half usage | 2.4% | 0.6% |
| Revenue / on-demand revenue: realized / perfect foresight (post hoc) | 0.778 / 0.753 | 0.564 / 0.533 |
| Breakage revenue / on-demand bill in days 16–30, realized / perfect foresight (post hoc) | 2.0% / 0.4% | 2.5% / 0.9% |

Commitments sized on days 1–15 keep most of their savings on days 16–30.
At the one-year discount, the realized saving is 22.2%, against 24.7% with perfect foresight and 24.5% planned.
At the three-year discount, it is 43.6%, against 46.7% and 46.3%.
The plan benchmark compares across windows, so it mixes forecast error with changes in usage.
The perfect-foresight benchmark (post hoc) compares within the same billing window and measures the cost of sizing the commitment on the earlier window: 2.5 and 3.1 points.
Both gaps widen with the discount, though not strictly (Spearman ρ with `d` 0.98 against plan and 0.91 against perfect foresight over the 80 positive grid points; the trend statistic was chosen after the plan).

The share of committers that overpay generally falls as the discount deepens: from 5.3% at the one-year discount to 4.4% at the three-year discount (ρ = −0.90 over the grid; it rises in 22 of the 79 steps).
A commitment at discount `d` breaks even once `1−d` of it is used, so for a given quantity a deeper discount tolerates more idle commitment.

**Loss measures (post hoc).** Whether losses per loser grow or shrink depends on which group is held fixed.
Total overpayment stays flat at 0.75% and 0.74% of the holdout on-demand bill.
Across the two discount-specific groups of positive-usage losers, the median excess cost rises from 28% to 61% of each subscription's own on-demand bill.
Among the 137 positive-usage subscriptions that overpay at both discounts, it falls from 123% to 63%.
Frequency, conditional size and total overpayment have to be read together ([`output/s8_exact_checks.json`](output/s8_exact_checks.json), [`output/s9_extensions.json`](output/s9_extensions.json)).

At the lower discount, realized revenue is 0.778 of the on-demand bill versus 0.753 with perfect foresight.
The realized commitments cover less usage and leave more capacity idle; breakage is 2.0% versus 0.4% of the on-demand bill.

**Other splits and the source of the shortfall (post hoc).** Two alternative splits also show fewer committers overpaying at the three-year discount ([`output/s7_oos_splits.csv`](output/s7_oos_splits.csv)).
Committing too little drives most of the wider shortfall at the higher discount: the gap to perfect foresight widens by 0.57 points, and under-commitment accounts for 0.36 of that (63%).
After the fact, the 63 subscriptions (1%) with the largest shortfalls account for 68% and 69% of the totals at the two discounts, while the 63 largest by days 1–15 usage account for only 23% and 19% ([`output/s9_holdout_gap.csv`](output/s9_holdout_gap.csv)).
All gaps are measured against the best quantity in hindsight.

<details>
<summary>Technical detail: loss groups, other splits and over- versus under-commitment</summary>

Of the 5,570 subscriptions committing at both discounts, 293 (5.3%) pay more than on demand at the lower discount and 200 (3.6%) at the higher one. Of the 98 additional committers at the higher discount, 51 overpay. This brings the higher-discount total to 251 of 5,668 (4.4%). Among subscriptions with positive billing-window usage, 250 overpay at the lower discount and 181 at the higher one. The groups differ. Median excess cost as a share of each subscription's own on-demand bill is 28% and 61%, respectively. Another 43 and 70 overpay with zero usage. They count in the frequencies and total overpayments, which equal 0.75% and 0.74% of the sample's on-demand bill. Median excess cost rose across the two discount-specific loss groups. Among the 137 positive-usage subscriptions that overpay at both discounts (180 including those with zero usage), the median fell from 123% to 63% of the on-demand bill: excess cost fell for 100 (73%) and rose for 37. All 74 of them that hold the same commitment at both discounts lose less, since the same commitment costs less. Of the 63 that commit more at the higher discount, 26 lose less and 37 lose more. The 113 that overpay only at the lower discount have a median excess cost of 5.6%. Holding the 250 lower-discount losers fixed, their median falls from 28% to 2.5%; holding the 181 higher-discount losers fixed, it rises from 58% to 61% (post hoc). The 71 subscriptions that overpay only at the higher discount (51 of them new committers, 27 without usage) account for 58% of its total overpayment.

The splits overlap, and the reversed split is retrospective. Choosing on days 16–30 and billing days 1–15, the perfect-foresight shortfall is 2.4 and 2.7 points and 4.0% and 3.4% of committers lose money; choosing on days 1–7 and billing days 8–30, it is 2.6 and 2.7 points and 5.9% and 4.3% ([`output/s7_oos_splits.csv`](output/s7_oos_splits.csv)).

Billing the same window at the same price, the shortfall against perfect foresight splits by whether the commitment chosen on days 1–15 is above or below the one that is optimal for days 16–30. At the lower discount, 849 subscriptions commit too much (1.46 points) and 793 too little (1.05 points); 4,642 choose the hindsight-optimal quantity. From the lower to the higher discount the shortfall widens by 0.57 points, and committing too little accounts for 0.36 of that (63%). In the two other splits the under-commitment part also widens (by 0.59 and 0.60 points) while the over-commitment part narrows. The shortfall is concentrated after the fact: ranked separately at each discount, the 63 subscriptions (1%) with the largest shortfalls account for 68% and 69% of the respective totals. The 63 largest by days 1–15 usage account for only 23% and 19%, so this concentration does not show whom to screen in advance ([`output/s9_holdout_gap.csv`](output/s9_holdout_gap.csv)). The splits share days and are not independent replications. These are gaps against the best quantity in hindsight; they do not show what a feasible forecast could recover.

</details>

<a id="scenarios"></a>
## 7. Term choice depends on how uncertainty is modeled, and a rival makes discounting pay

Level uncertainty shrinks optimal commitments, and its structure can change term choice.
The rival scenario shows how a discount retains usage.
Both scenarios rest on assumed parameters and are reported over their full grids.

**S1. Contract term under level uncertainty.** In this scenario, the three-year term dominates on the grid fixed in the plan.
Usage over a term is the observed profile scaled by a level multiplier `M ~ LogNormal(−σ²/2, σ)`, unknown at purchase, with `σ_3y = √3·σ_1y`.
Each subscription picks the lowest expected bill among on demand, a one-year commitment at 26.6% and a three-year commitment at 49.3%.
The three-year volatility applies to every hour of the three-year contract; annual renewal along a common path is checked separately below.

<img src="figures/fig7_term_scenario.png" alt="Stacked bars of the share of subscriptions choosing on demand, a one-year or a three-year commitment, by assumed level uncertainty." width="80%">

**Figure 7. Scenario S1: contract term under level uncertainty.** *Notes:* Share of subscriptions choosing on demand only, a one-year commitment or a three-year commitment at the reference discounts, by the assumed one-year level uncertainty σ, with 50 quantile nodes. Values of σ from 0 to 0.5 are the planned grid; 0.75 to 1.25 are post hoc. Under continuous lognormal shocks, a post hoc derivation gives σ ≈ 0.788 as the bound when both terms hold the same commitment and 0.830 when each term picks its own; below 0.830 no usage profile strictly prefers one year ([`docs/analytical_checks.md`](docs/analytical_checks.md)).

For every `σ_1y` on the grid fixed in the plan (0 to 0.5), 84.3% of subscriptions choose the three-year term and none the one-year term.
Higher uncertainty lowers the three-year commitment from 0.98 to 0.67 of mean usage and the expected saving from 45.6% to 18.3%.
Multiplicative level uncertainty changes how much to commit, never *whether* to commit, so the on-demand share stays at 15.7%.

**Why three years dominates (post hoc).** The result follows from the scenario's assumptions (the discount gap relative to the assumed uncertainty), not from the Azure profiles (checked numerically in `code/s7_robustness.py` and `tests/`).
When both terms hold the same commitment, three years saves more than one year for any usage profile whenever `σ_1y` is below about 0.788, a sufficient bound.
When each term chooses its own commitment, the sharp bound under continuous integration is about 0.8304: below it no profile strictly prefers one year, and above it a flat profile does ([`docs/analytical_checks.md`](docs/analytical_checks.md)).
The 84.3% itself comes from the data: it is the share of subscriptions whose idle share is below `d_3y`.

**Larger shocks (post hoc).** At `σ_1y` = 1.0, 76.5% choose one year and 7.8% three years (50 nodes).
One-year choosers are steadier: median CV 0.000 versus 0.78 and median idle share 0 versus 0.12.
Real one-year purchases can also reflect the cost of capital, the risk of leaving the platform, budget cycles and technology change, which the model leaves out.

**A common three-year path (post hoc).** When one-year contracts are renewed and resized each year along the same usage path as a three-year contract, no subscription chooses one year at any σ checked, up to 1.25.
Years carry equal weight, with no discounting, fixed prices and no renewal cost.
Expected savings are higher on the common path at every positive volatility (22.8% against 18.0% at `σ_1y` = 0.5).
At `σ_1y` = 1, with continuous integration, the 5,201 one-year choosers under the original structure disappear, and the flat-profile switch moves from 0.830 to about 1.573.
The three-year advantage holds for the bill averaged equally over three years, not necessarily in each year ([`output/s9_s1_common_path.csv`](output/s9_s1_common_path.csv)).

<details>
<summary>Technical detail: S1 bounds, quadrature nodes and the common-path setup</summary>

For a given hour and the same positive commitment `c`, the three-year saving minus the one-year saving, per unit of commitment, is `H(x) = d_3y − d_1y + E[min(x·M_3, 1)] − E[min(x·M_1, 1)]` with `x = u/c`. Its minimum over `x` is `d_3y − d_1y − (2Φ((σ_3y − σ_1y)/2) − 1)`, which is positive whenever `σ_1y` is below about 0.788 at these reference discounts. This bound is sufficient for equal commitments: below it, any positive one-year commitment would save more as a three-year commitment of the same size, whatever the usage profile.

For a flat profile, the minimized expected cost per unit of usage is `Φ(z_{1−d} + σ)`, so the one-year term wins when `σ_1y` exceeds approximately 0.8304. Under continuous integration, 0.8304 is the sharp bound for excluding a strict one-year preference across all profiles: below it no usage profile strictly prefers one year; above it a flat profile does, though not every profile switches there (the 147 subscriptions idle in a share of hours between `d_1y` and `d_3y` never commit for one year). The 50 midpoint nodes, normalized to have mean one, undersample the upper tail more severely at the higher volatility. They shift the flat-profile switch to 0.880 (0.849 with 200, 0.837 with 1,000 and 0.833 with 4,000 nodes, post hoc). On the five grid points fixed in the plan the minimum of `H` stays positive under continuous integration and with 50 and 200 nodes. The implied term shares agree there, though optimal quantities and costs can differ. In the extended grid (post hoc), at `σ_1y` = 1.0, 76.5% choose one year and 7.8% three years with 50 nodes (77.3% and 7.0% with 200).

In this check, one-year contracts are renewed twice along the same path as a three-year contract: `M_0 = 1`, `M_j = M_{j−1}·exp(σZ_j − σ²/2)` with independent standard normal `Z_j`. Each one-year commitment is set knowing `M_{j−1}`; the three-year commitment is set once. Years are weighted equally, with no discounting, fixed prices and no renewal cost, and all costs use continuous integration. On the grid fixed in the plan the choice shares are unchanged. Expected savings are equal at zero volatility and higher on the common path at each positive volatility (22.8% against 18.0% at `σ_1y` = 0.5; the 50 nodes give 18.3%). In the extended grid the one-year choosers disappear: at `σ_1y` = 1, 5,201 subscriptions choose one year under the original structure and none on the common path. For a flat profile the switch moves from 0.830 to about 1.573. A scaling argument ([`docs/analytical_checks.md`](docs/analytical_checks.md)), evaluated at each positive `σ_1y` checked, rescales any positive one-year commitment into a three-year commitment with a lower expected bill averaged equally over the three years, in every hour of the profile. The comparison need not hold in each year: for a flat profile at `σ_1y` = 1, the rescaled commitment's year-three bill is 0.963 against 0.948 under annual renewal (both relative to on demand).

</details>

**S2. A rival's discount.** A rival charges the same on-demand price and offers commitments at discount
`d_r ∈ {20, 30, 40, 50%}`. A subscription moves all its usage if its expected bill would exceed the rival's by more
than a switching cost `s ∈ {0, 2, 5, 10%}` of its on-demand bill.

<img src="figures/fig8_rival_scenario.png" alt="Heat map of the revenue-maximizing discount and the revenue it earns, by rival discount and switching cost." width="65%">

**Figure 8. Scenario S2: the revenue-maximizing discount against a fixed rival offer.** *Notes:* Each cell gives the discount on the 0.01 grid that maximizes provider revenue when a rival offers the discount in the row and switching costs the share of the on-demand bill in the column, and the revenue at that discount relative to on-demand revenue with no rival. It is a best response to a fixed offer, measured in revenue rather than profit, and not an equilibrium.

In all 16 cells, the discount that maximizes revenue on the 0.01 grid is positive (P8). With no switching cost
it equals `d_r`. In the 12 positive-cost cells it lies one grid step above `d_r − s`.

**Net discount, retention and continuous search (post hoc).** Matching the rival's discount net of switching costs, `d = d_r − s`, loses some subscriptions that commit above their mean usage; they hold 10.1–35.5% of usage across the 12 positive-cost cells.
The discount `(d_r − s)/(1 − s)` keeps every subscription in all 12 cells and earns more than the grid optimum in six of them ([`output/s8_exact_checks.json`](output/s8_exact_checks.json); [post hoc bounds](docs/analytical_checks.md)).
The best discount over the continuous range earns 0.04–0.63 points of baseline revenue more than the grid optimum in every positive-cost cell and keeps at least 97.89% of usage ([`output/s9_s2_continuous.csv`](output/s9_s2_continuous.csv)).

At zero discount, 93–99.6% of usage leaves and revenue falls to 0.4–6.9% of the all-on-demand baseline.
The leavers are steady: their median idle share is zero and their median CV is near zero, while stayers' median idle share ranges from 0.76 to 0.94.
As a post hoc description, 2,709 subscriptions (13.4% of usage) have constant usage in every hour (exact check), and subscriptions with CV below 0.05 hold 72% of usage.
S2 is a grid best response to a fixed rival offer with all-or-nothing switching and a revenue objective.
Full revenue curves are in [`output/s4_rival_revenue_curves.csv`](output/s4_rival_revenue_curves.csv).

<details>
<summary>Technical detail: S2 net discount, retention bound and continuous optimum</summary>

At `d = d_r − s`, flat profiles are indifferent and stay. Others leave if the average of their optimal commitments over the interval from `d_r − s` to `d_r` exceeds their mean usage. All leavers therefore commit more than their mean usage at `d_r`. That endpoint condition alone does not imply departure. Leavers at the net discount account for 10.1–35.5% of usage in those 12 cells. At the grid optimum, up to 2.24% of usage still leaves. Since optimal commitments rise with the discount and their average over all discounts from 0 to 1 equals mean usage, the discount `(d_r − s)/(1 − s)` keeps every subscription; on the panel it does so in all 12 positive-cost cells. It earns more than the grid optimum in six of them: it is lower than the grid optimum in five and higher in one (a 30% rival with a 5% switching cost). Against a 20% rival with a 2% switching cost, 0.18/0.98 (about 18.37%) yields 0.8366 of the on-demand baseline, against 0.8309 at the grid's 19% ([`output/s8_exact_checks.json`](output/s8_exact_checks.json)). These six grid choices are therefore not optimal over continuous discounts. See the [post hoc bounds](docs/analytical_checks.md) for the argument.

Each subscription stays at any discount at or above its threshold. Revenue does not rise between thresholds, so checking zero and every threshold gives the revenue-maximizing discount over the full range. This calculation also reproduces all 1,296 grid values. With no switching cost the optimum matches the rival. In each of the 12 positive-cost cells the continuous optimum earns 0.04–0.63 points of baseline revenue more than the grid optimum and lets a few subscriptions leave (at most 215, keeping at least 97.89% of usage). Against a 20% rival with a 2% switching cost it is about 18.21%, earning 0.8372 while 42 subscriptions with 0.09% of usage leave. Each of these optima sits at one subscription's indifference point, and one subscription is marginal in five cells, so the optimum is fragile: rounded to a basis point, the 40%/2% optimum (38.403% to 38.40%) earns 0.6439, below the 0.6440 of the grid's 39% ([`output/s9_s2_continuous.csv`](output/s9_s2_continuous.csv)).

</details>

<a id="robustness"></a>
## 8. Cost and revenue results hold across sample and construction checks

**Fixed in the plan.** R1 drops subscriptions with less than 24 vCPU-hours; R2 drops the first and last day.

| At the 1-year / 3-year discount | Main | R1: ≥ 24 vCPU-hours | R2: drop first and last day |
|---|---|---|---|
| Subscriptions | 6,687 | 6,384 | 6,652 |
| Committing | 82.1% / 84.3% | 86.0% / 88.3% | 82.5% / 84.8% |
| Coverage | 92.2% / 95.3% | 92.2% / 95.3% | 92.3% / 95.4% |
| Saving share | 23.9% / 45.6% | 23.9% / 45.6% | 23.9% / 45.6% |
| Breakage / discount | 2.5% / 3.0% | 2.5% / 3.0% | 2.4% / 2.9% |
| Top decile at 1-year discount: savings / usage | 77.2 / 77.6% | 76.7 / 77.0% | 77.2 / 77.6% |
| ρ(log size, idle share) | −0.62 | −0.54 | −0.61 |
| ρ(log size, CV) | −0.29 | −0.18 | −0.27 |

Dropping the smallest subscriptions raises the commit rate and weakens the size correlations; the usage-weighted
cost and revenue figures barely move. Under both R1 and R2, P1 holds with no exceptions and the P3–P5 checks give
the same verdicts as in the main sample.

**Post hoc.** Five alternative VM construction rules barely move the main outcomes. Each rule builds the panel again
from the raw VM table, and the main outcomes are also recomputed at the extremes of the list discounts
([`output/s7_construction.csv`](output/s7_construction.csv), [`output/s7_discount_range.csv`](output/s7_discount_range.csv)).

| At the 1-year discount | vCPU-hours (millions) | Committing | Coverage | Saving | Top decile: savings / usage | Realized saving, days 16–30 |
|---|---|---|---|---|---|---|
| Main: 300 s minimum lifetime, `>24` = 30 vCPUs | 468.9 | 82.1% | 92.2% | 23.9% | 77.2 / 77.6% | 22.2% |
| No minimum lifetime (6,658 subscriptions) | 468.9 | 82.4% | 92.2% | 23.9% | 77.2 / 77.6% | 22.2% |
| `>24` = 25 vCPUs | 467.8 | 82.1% | 92.2% | 23.9% | 77.2 / 77.6% | 22.2% |
| `>24` = 48 vCPUs | 472.8 | 82.1% | 92.1% | 23.9% | 77.3 / 77.7% | 22.2% |
| `>24` = 64 vCPUs | 476.3 | 82.1% | 92.0% | 23.8% | 77.4 / 77.9% | 22.1% |
| Assumed bucket lower bounds (1, 3, 5, 9, 25) | 272.8 | 82.1% | 92.1% | 23.9% | 77.6 / 78.0% | 22.2% |

Relative to baseline, coverage, the saving rate and the revenue ratio move by at most 0.18 percentage points, and top-decile shares by at most 0.43 points.
Usage levels are sensitive to the core-count rule.

<details>
<summary>Technical detail: discount range, EC2 Instance Savings Plan discounts and decile ties</summary>

Across the eight instance types the one-year list discount ranges from 26.0% to 27.9%; at these ends the expected saving is 23.4% and 25.1%, and the share of committers losing money in days 16–30 is 5.2% at both. Substituting only the EC2 Instance Savings Plan median discounts (33.9% and 55.3%) gives model saving rates of 30.7% and 51.5%. Size deciles break ties in mean usage by row order; with tied subscriptions given the same rank, 268 of them change decile, the top-decile shares are unchanged, and the decile correlations at the one-year discount move from 0.89 to 0.88 (commit rate) and from 0.88 to 0.85 (coverage).

</details>

<a id="scorecard"></a>
## 9. Six of the eight predictions hold at least in part

| | Prediction (fixed in the plan) | Result | Verdict |
|---|---|---|---|
| P1 | Commit iff idle share < d; commit rate rises with d | No exceptions on 81 discounts | Holds (mechanical) |
| P2 | Heavier users steadier; commit rate and coverage rise across size deciles | ρ = −0.62 (idle), −0.29 (CV); post hoc decile ρ of 0.89 and 0.88 at the one-year discount. Only the size–CV correlation reverses among never-idle subscriptions (post hoc) | Partly supported |
| P3 | Coverage rises, utilization falls with d | Both monotone (by construction) | Holds (mechanical) |
| P4 | Savings rise with d and concentrate in the top size decile | Savings nondecreasing in d (by construction). Top decile 77.2% of savings vs 77.6% of usage | Not supported |
| P5 | Revenue falls with d; breakage < ¼ of the discount at d_1y | Breakage 2.5% of the discount | Supported (sign mechanical) |
| P6 | Realized < planned. Some lose money. Both the gap and loss frequency grow with d | Gaps of 2.3 and 2.7 points against plan. At the two reference discounts, 5.3% and 4.4% of committers overpay. Their loss frequency generally falls with d (post hoc ρ = −0.90) | Partly supported |
| P7 | Three-year share falls with σ; its choosers steadier | Constant 84.3%, no one-year choosers in the plan's grid, which the scenario's assumptions imply (post hoc derivation); the CV and idle-share ordering reverses at σ = 1 and 1.25 (post hoc) | Not supported |
| P8 | Positive revenue-maximizing d when switching costs are small relative to rival savings. Leavers at d = 0 have lower idle share and CV | Positive grid optimum in 16/16 cells. Both medians are lower for leavers in all 16 | Supported on this grid |

<a id="discussion"></a>
## 10. Repricing drives nearly all added modeled savings at the higher discount

Under the newsvendor rule, each customer commits up to the d-quantile of its hourly usage.
At the lower reference discount, committers account for 99.1% of usage and commitments cover 92.2%.
At the higher reference discount these shares rise to 99.6% and 95.3%.

**Post hoc.** Most of the added in-sample savings at the higher discount come from repricing, not resizing or entry.
With usage held fixed, each dollar customers save reduces provider revenue by one dollar.
Raising the discount from 26.56% to 49.27% increases in-sample savings by 21.69 percentage points of the on-demand bill.
In a price-first decomposition, repricing the commitments chosen at the lower discount accounts for 21.13 of the 21.69 points (97.4%; `(d_3y − d_1y) × Σc_1y / R_0`); resizing then adds 0.51 points and new commitments add 0.06.
In a quantity-first decomposition, changing quantities first reduces savings by 0.60 points, because the quantities chosen at the higher discount are first billed at the lower discount's higher unit price; repricing then adds 22.29 points (102.8%).
In either order, repricing accounts for nearly all of the gain. The exact share depends on the order, and the identity estimates no price response.

In the rival scenario, a positive discount protects revenue by retaining steady subscriptions.
With a fixed rival offer, all-or-nothing switching and a revenue objective, the grid optimum matches the rival's discount when switching costs are zero.
At positive switching costs on this grid, it is one percentage point above the rival's discount net of switching costs.

**Post hoc.** In the 359-hour holdout, realized saving rates are 2.5 and 3.1 percentage points below the same-window perfect-foresight benchmark at the lower and higher discounts.
At the higher discount, fewer committing subscriptions overpay, although more pay for entirely unused commitments.
Most subscriptions that overpay at both discounts lose less at the higher discount, and commitments that prove too small account for most of the increase in the shortfall.

In S1, the three-year term dominates on the grid fixed in the plan because its discount advantage is large relative to the assumed range of uncertainty.
Post hoc derivations show that no strict one-year preference is possible below σ ≈ 0.83 when each term chooses its own commitment, and that 0.788 is a sufficient bound when both terms hold the same commitment.
With annual renewal on a common path, no one-year choice appears at any σ checked up to 1.25 (post hoc).
Within the range fixed in the plan, one-year purchases need explanations beyond these level shocks.

<a id="limitations"></a>
## 11. What the model answers, and what it leaves to demand data

With usage held fixed, the model shows how the optimal commitment and its costs vary with the discount across many real hourly usage profiles, which profiles select into commitments and how much revenue a discount gives away.
Four boundaries mark what needs other data.

- **Demand and competition.** The trace has no price variation, so no elasticity is estimated and responses of usage to price or contract terms lie outside the data. Gains from retained or new usage and from capacity planning are not measured. Provider costs and rival responses are omitted, so the S2 results are not a pricing recommendation.
- **Long-term risk.** The panel covers 30 days. Usage over a one- or three-year term, the uncertainty structure customers face and the reasons for one-year purchases lie outside the trace.
- **External workloads.** The usage is Microsoft's internal workload in one region in 2019, not AWS customers' usage; external workloads may differ in stability and service lifetimes.
- **Measurement and prices.** Core counts are bucket proxies, and the price list is a snapshot of December 2026. Prices are assumed proportional to vCPUs across VM sizes, and the scenario results depend on their assumed parameters.

<a id="reproduction-steps"></a>
## 12. Reproduction

```bash
pip install -r requirements.txt
# download the raw files into data/raw/ as described in data/README.md
./run_all.sh            # steps s0-s9, tests and output checksums
```

| Path | Contents |
|---|---|
| `docs/plan.md` | analysis plan, amendments and the list of post hoc additions |
| `docs/analytical_checks.md` | post hoc derivations: the S1 threshold with separate commitments, the common-path check, the S2 retention bound and continuous optimum, the repricing split |
| `docs/plan_original.md`, `docs/plan_original.sha256` | the plan as hashed, and its hash |
| `code/common.py` | paths, the panel builder, the optimal commitment, bills, aggregation, scenario helpers |
| `code/s0_verify_data.py` | structure check of the raw files |
| `code/s1_aws_prices.py` | list prices and discounts (Section 3) |
| `code/s2_usage_panel.py` | hourly usage panel and per-subscription measures (Section 2) |
| `code/s3_customer_provider.py` | who commits, cost, revenue, out of sample, robustness (Sections 4–6, 8) |
| `code/s4_scenarios.py` | S1 and S2 (Section 7) |
| `code/s5_posthoc.py` | post hoc: larger σ in S1; size and CV among never-idle subscriptions |
| `code/s7_robustness.py` | post hoc: construction and discount sensitivity, loss sizes and other splits, the S1 dominance bound and node counts, decile ties |
| `code/s8_exact_checks.py` | post hoc: exact full coverage and constant profiles, loss groups (own, common, losing at both), the repricing split, the S2 retention bound on the panel |
| `code/s9_extensions.py` | post hoc: loss groups held fixed, the holdout shortfall by over- and under-commitment, the repricing split in both orders, S2 over all discounts, S1 on a common three-year path |
| `code/s6_figures.py` | figures |
| `output/` | JSON, CSV and text results of every step, and `SHA256SUMS` |
| `tests/test_model.py` | ten checks: the quantile rule minimizes the bill, the commit rule, the tie rule, the revenue identity, the envelope result, full coverage without saving `d`, the closed form and the dominance bound under level uncertainty, the panel builder on a small VM table, the panel totals |
| `tests/test_checks.py` | eleven more: the price table, re-aggregation of the decile tables, the three grids, the loss groups, the sensitivity tables, the envelope at a kink, the S1 bounds and node counts, the S2 grid and retention bound, the step 8 diagnostics on synthetic profiles and against the archived tables |
| `tests/test_extensions.py` | nine more: the fee components in the price code, the step 8 counts, the step 9 loss groups, the shortfall split, the repricing orders, the continuous S2 search on a small panel, the common-path S1 check, edge cases (equal losses, no commitments, tied S2 thresholds) and two rounding cases in the S2 search |

The tests use synthetic profiles and the archived tables, so `python3 -m pytest -q tests` runs without the raw
files. `python3 code/s6_figures.py --skip-profile` redraws the seven figures that need only those tables.

Settings are in [`code/config.json`](code/config.json). The analyses are deterministic. `output/SHA256SUMS` lists the
checksums of the CSV, JSON and text outputs, and `run_all.sh` checks a rerun against it; on the machine used here,
two full reruns gave identical files. Figures are excluded because PNG bytes depend on the Matplotlib build. The
tests check the model code on synthetic data and the panel builder on a small VM table; the full panel can only be
rebuilt from the raw trace. Run logs are written to `logs/` (not in the repository). The analysis ran with Python
3.13, NumPy 2.1.3, pandas 2.2.3, SciPy 1.15.3 and Matplotlib 3.10.0.

## References

- Arrow, K. J., Harris, T., and Marschak, J. (1951). Optimal inventory policy. *Econometrica*, 19(3), 250–272. https://doi.org/10.2307/1906813
- Cortez, E., Bonde, A., Muzio, A., Russinovich, M., Fontoura, M., and Bianchini, R. (2017). Resource Central:
  Understanding and predicting workloads for improved resource management in large cloud platforms. *Proceedings
  of the 26th Symposium on Operating Systems Principles (SOSP '17)*, 153–167. https://doi.org/10.1145/3132747.3132772
- Grubb, M. D. (2009). Selling to overconfident consumers. *American Economic Review*, 99(5), 1770–1807. https://doi.org/10.1257/aer.99.5.1770
- Lambrecht, A., Seim, K., and Skiera, B. (2007). Does uncertainty matter? Consumer behavior under three-part
  tariffs. *Marketing Science*, 26(5), 698–710. https://doi.org/10.1287/mksc.1070.0283
- Maskin, E., and Riley, J. (1984). Monopoly with incomplete information. *RAND Journal of Economics*, 15(2),
  171–196. https://doi.org/10.2307/2555674
- Miravete, E. J. (2003). Choosing the wrong calling plan? Ignorance and learning. *American Economic Review*,
  93(1), 297–310. https://doi.org/10.1257/000282803321455304
- Mussa, M., and Rosen, S. (1978). Monopoly and product quality. *Journal of Economic Theory*, 18(2), 301–317. https://doi.org/10.1016/0022-0531(78)90085-6

## Data license

The [Azure Public Dataset](https://github.com/Azure/AzurePublicDataset) is licensed under CC-BY 4.0 (Microsoft Azure). The
raw trace is not redistributed here. The derived per-subscription tables in `data/derived/` use a row index
instead of the trace's IDs and are shared under the same license with attribution to
[Cortez et al. (2017)](https://doi.org/10.1145/3132747.3132772). AWS publishes the AWS Price List files for informational purposes without an open license. The files are
not redistributed here. Only a table of 192 list prices derived from them is included. This project is not
affiliated with Amazon Web Services or Microsoft.
