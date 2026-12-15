# Analytical checks

All sections are post hoc. Step 8 (`code/s8_exact_checks.py`) and step 9 (`code/s9_extensions.py`) compute the
panel results quoted here.

These calculations use the static billing model and the no-upfront Compute Savings Plan medians. They supplement
the original grids. Every comparison is in expected cost per hour at fixed usage, with the on-demand rate set to one.

## S1. Comparing equal commitments and then allowing resizing

Let $s=σ_1$, $t=\sqrt{3}s$, $z=Φ^{-1}(d_1)$ and $M_s=\exp(sZ-s^2/2)$ for a standard normal $Z$.
For $x>0$ and $s>0$, truncated lognormal expectations give

$$
g_s(x)=E[\min(x M_s,1)]
=x Φ(-\log(x)/s-s/2)+Φ(\log(x)/s-s/2).
$$

At zero usage set $g_s(0)=0$. At $s=0$ use $g_0(x)=\min(x,1)$.
Differentiating gives $g'_s(x)=Φ(-\log(x)/s-s/2)$. Therefore the minimum of
$d_3-d_1+g_t(x)-g_s(x)$ occurs at $x=\exp(st/2)$ for $t>s>0$. Its value is
$d_3-d_1-[2Φ((t-s)/2)-1]$. The equal-quantity comparison is strictly positive for $s<0.788453$
at the reference rates, up to rounding.

Now allow different commitments. For any positive one-year amount $c$, set $a=\exp((t-s)z+(t-s)^2/2)$
and compare it with a three-year amount $ac$. The difference in savings per unit of $c$ for an hour with
$x=u/c$ is

$$
G(x)=a[g_t(x/a)-(1-d_3)]-[g_s(x)-(1-d_1)].
$$

The derivative $g'_t(x/a)-g'_s(x)$ changes from negative to positive at $x_0=\exp(s^2/2-sz)$.
Substitution gives $G(x_0)=a[d_3-Φ(z+t-s)]$. When this is positive, the same rescaling works in every hour,
so taking expectations preserves strict dominance. At zero volatility the conclusion follows directly from
the larger discount on the same quantity. The critical value is

$$
s_{\rm choice}=\frac{Φ^{-1}(d_3)-Φ^{-1}(d_1)}{\sqrt{3}-1}\simeq 0.830384.
$$

For a constant positive baseline, the optimized cost per unit is $Φ(s-Φ^{-1}(d))$ at volatility $s$.
The two terms tie at the critical value. Above it that profile strictly prefers one year, proving sharpness
for strict dominance over all profiles under continuous lognormal integration. When opting out is optimal,
zero commitment remains available. Discrete midpoint integration has its own thresholds.

## S2. Retention is determined by the entire interval

Let $Q_i(v)$ be the optimal commitment at discount $v$ and $μ_i>0$ the mean usage. For $d<d_r$, integrating the slope
of the optimized bill gives the rival's advantage in expected hourly bills.

$$
B_i^*(d)-B_i^*(d_r)=\int_d^{d_r} Q_i(v)\,dv.
$$

A subscription leaves if this difference exceeds $sμ_i$, where $s$ now denotes the switching-cost fraction. At $d=d_r-s$
and $s>0$, the decision depends on the average commitment over the interval. The commitment at the right endpoint is only an upper bound on that average.
For instance, with usage 1 for 45% of hours and 2 otherwise, $d_r=0.50$ and $s=0.10$,
the endpoint is 2 and mean usage is 1.55. The saving of 0.15 falls short of the 0.155 switching cost.

Since $Q_i$ is nondecreasing, its average over $[d,d_r]$ is at most its average over $[d,1]$.
Also $\int_0^1 Q_i(v)\,dv=μ_i$. The advantage is therefore at most $(d_r-d)μ_i/(1-d)$.
For the grid's positive costs, offering $\bar d=(d_r-s)/(1-s)$ guarantees retention of every subscription
under the tie rule. This is a sufficient offer, without any claim of continuous optimality.

| Rival discount | Switching cost | Best grid discount | Smaller sufficient discount |
|---:|---:|---:|---:|
| 20% | 2% | 19% | 18.3673% |
| 20% | 5% | 16% | 15.7895% |
| 30% | 2% | 29% | 28.5714% |
| 40% | 2% | 39% | 38.7755% |
| 50% | 2% | 49% | 48.9796% |

Use the formula before rounding. In these five cells both offers retain everyone. Lowering the discount strictly
increases revenue because some subscriptions commit throughout the interval. In a sixth cell (30% rival, 5% cost)
the sufficient discount, 26.32%, lies above the grid's 26% and still earns more (0.7635 against 0.7619), because
the grid choice loses 0.48% of usage. Lying below the grid optimum and earning more are separate questions; step 8
reports both (`below_grid_optimum`, `beats_grid_revenue`). The bound is tight over all distributions (usage zero in
a share `d` of hours and one otherwise reaches it), but on a given sample a lower discount may keep everyone.

## Where the extra saving comes from

First hold the one-year optimum fixed and reprice it at the three-year discount. Changing the discount alone
saves $(d_3-d_1)\sum_i c_i^*(d_1)/R_0$. The commitment ratio equals coverage divided by utilization at the lower discount.
The residual after subtracting this term from the full gain measures resizing and entry. In this order, repricing
accounts for 21.126 of 21.687 percentage points (97.41%); the residual splits into resizing by existing
committers (0.506) and new commitments (0.055). In the reverse order, billing the three-year quantities at the lower
discount saves 0.601 points less than the one-year optimum. Quantities contribute −0.601 points and repricing adds
22.289 (102.77%). Here the price term also covers quantities added at the higher discount. The
comparison holds the usage distribution fixed, omits term-specific uncertainty and estimates no price response.

## S2 over all discounts

Write $S_i(d)=\int_0^d Q_i(v)\,dv$, so the optimized bill is $μ_i-S_i(d)$. A subscription stays at discount $d$ if
$S_i(d)\ge S_i(d_r)-sμ_i$, which defines a threshold $τ_i=\inf\{d\ge0: S_i(d)\ge S_i(d_r)-sμ_i\}$ (zero when
the right side is not positive). With the empirical quantile function, $S_i$ is piecewise linear, so $τ_i$ follows
from the sorted hourly usage and its cumulative sum. Between adjacent thresholds, the set of stayers is fixed and
revenue does not rise with $d$. With ties resolved in favor of staying, revenue over $d\in[0,1]$ reaches its maximum at zero or at one
of the thresholds. If no threshold is zero, nobody stays at $d=0$ and revenue there is zero. Step 9 counts a right
side within rounding error of zero as a tie (threshold zero) and evaluates the largest threshold in each group
linked by adjacent gaps of at most $10^{-12}$; it then checks every bill against the rival's to rounding error and
recomputes revenue from the bills. It reproduces all 16 × 81 archived grid values of revenue and usage kept
(to 1e-10), and with step 4's 1e-9 tolerance agrees to the reported precision, with the same number leaving.
Each positive-cost optimum sits at one subscription's threshold, so small changes in the offer, the tie rule or the
sample move it; rounding the 40%/2% optimum from 38.403% to 38.40% yields less revenue than the grid's 39% discount.

## S1 on a common three-year path

The S1 scenario gives the three-year term a level multiplier with volatility $\sqrt{3}σ$ in every hour, including
year one, and does not renew one-year terms. As a check of that structure, let $M_0=1$ and
$M_j=M_{j-1}\exp(σZ_j-σ^2/2)$ for $j=1,2,3$ with independent standard normal $Z_j$. A one-year commitment is set
each year knowing $M_{j-1}$; it scales with $M_{j-1}$, whose mean is one, so the expected annual-renewal bill equals
the original one-year bill. A three-year commitment is set once and faces, in year $j$, a multiplier with log
volatility $r_j=\sqrt{j}σ$; with years weighted equally its hourly usage distribution is an equal mixture of the
three. No discounting, fixed prices, no renewal cost.

With $\bar g$, $\bar F$ and $\bar H$ the equal-weight averages over $r_1,r_2,r_3$ of $g_r$, the multiplier's
distribution function $F_r(y)=Φ(y/r+r/2)$ and its truncated first moment $H_r(y)=Φ(y/r-r/2)$, set
$q_1=\exp(σΦ^{-1}(d_1)-σ^2/2)$, choose $b$ with $\bar H(\log b)=H_σ(\log q_1)$, and put $a=b/q_1$. For a positive
one-year commitment $c$ and a three-year commitment $ac$, the saving difference per unit of $c$ in an hour with
$x=u/c$ is

$$
G(x)=a[\bar g(x/a)-(1-d_3)]-[g_σ(x)-(1-d_1)],
$$

with minimum $a[d_3-\bar F(\log b)]$ at $x=1/q_1$. The location follows for every $σ>0$: with $y=-\log x$,
$G'(x)=\bar H(y+\log a)-H_σ(y)$; $Φ^{-1}(H_σ(y))$ is linear in $y$ with slope $1/σ$, while
$Φ^{-1}(\bar H(y+\log a))$ has a smaller slope everywhere (because $r_j\geσ$ and $p\mapstoφ(Φ^{-1}(p))$ is
concave), so $G'$ changes sign once, from negative to positive, where the two cross, at $x=1/q_1$ by the choice
of $b$. Step 9 also checks the minimum against $G$ on 20,001 points of $x$. A positive minimum means that in every
hour of any profile the rescaled three-year commitment has a lower expected bill averaged equally over the three
years, so no profile strictly prefers one year. The comparison need not hold in each year. The minimum is positive
at all seven positive volatilities checked; its sign is not proved for other values:

| σ_1y | 0.1 | 0.2 | 0.3 | 0.5 | 0.75 | 1.0 | 1.25 |
|---|---|---|---|---|---|---|---|
| Minimum of G | 0.210 | 0.193 | 0.177 | 0.146 | 0.110 | 0.075 | 0.042 |

For a flat profile the annual-renewal and common-path three-year costs per unit of usage are equal near
σ = 1.5735, against 0.8304 under the original structure; at σ = 1 they are 0.948 and 0.920 with the three-year
commitment reoptimized (0.960 for the original three-year term). The rescaled commitment used above costs 0.924
on average at σ = 1, but 0.882, 0.926 and 0.963 in years one to three, so in year three it costs more than annual
renewal. The numerical check covers only these points. It does not prove the result for every σ or every dynamic
model. The 30 days of data cannot establish which structure better describes customers' risk.
