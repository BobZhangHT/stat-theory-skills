---
artifact: shared_reference
scope: rate_verification_design
generator: theory-simulation Step 1C, corrected against accepted papers on 2026-12-21
---

# Designs for Checking a Rate by Simulation

`theory-simulation` Step 1C holds the decision rules. This file holds one design per kind of
claim, the check of a grid before it is run, a worked grid, and the fit. A bound with explicit
terms or constants goes on to `term-level-bound-verification.md`.

Notation: $L$ is the error the theorem bounds, and $r_n$ is the stated rate as a function of
every quantity in it, for example $r_n=\sqrt{s\log d/n}$. $q_n$ is the rate of the quantity that is
measured: $q_n=r_n$ for $L$ itself and $q_n=r_n^2$ for its square. A constant multiple of $r_n$ gives slope 1 on
$\log q_n$ in both cases, that is slope 2 on $\log r_n$ for the square.

## 1. One design per kind of claim

| The theorem claims | Vary | Hold fixed | Look at | Supported on this grid when |
|---|---|---|---|---|
| **Exact rate**: $L\asymp r_n$, or $L/r_n\to c$ with $0<c<\infty$ | $r_n\to0$, through each quantity in it | the other quantities, one arm at a time | the loss divided by $q_n$; as a diagnostic, the slope of the log loss on $\log q_n$ | the ratio varies over a stated range by no more than a factor $G$ fixed in advance, and the rival rates of Section 3 would move it further. Inside that factor no slope refutes the order: $n^{-1}\{2+\sin(\log n)\}$ is of exact order $n^{-1}$, with local slopes from 0.42 to 1.58. Only a claimed limit asks that the ratio settles at $c$ |
| **Upper bound in probability**: $L=O_P(r_n)$ | the same | the same | quantiles of $L/r_n$, for example 50%, 90% and 99% | no quantile grows beyond the tolerance; a falling ratio also agrees with the claim |
| **Upper bound on a moment**: $\mathbb E L^2=O(r_n^2)$ | the same | the same | $\mathrm{MSE}/r_n^2$ | the ratio does not grow beyond the tolerance |
| **Proportional limit**: $d/n\to\gamma$ | $n$, at several values of $\gamma$ | $\gamma$ within an arm | the loss against its predicted limit at $\gamma$ | the difference shrinks along $n$ and lies within the tolerance at the largest $n$, at every $\gamma$ |
| **Local alternatives**: $\theta_n=\theta_0+h a_n$ | $n$, at several values of $h$ | $h$ within an arm | rejection rate against the limiting power curve | the same, at every $h$. At $h=0$ this is the rejection probability at the chosen null. It is the size when that null is simple or proved to be the least favourable one; otherwise use several null values |
| **Tuning trade-off**: bias against variance in a bandwidth or penalty | $n$, along three paths: tuning of the optimal order, clearly below it, clearly above it | the constant in the tuning | squared bias and variance on one scale, then the total | for an interior balance, variance dominates on one side path and squared bias on the other, each with the exponent derived for it, and the optimal path has the claimed rate. For an optimum at the boundary or with further terms, the competing terms and paths that the theorem derives |
| **Nuisance rate**: an error of order $o(n^{-a})$ in the nuisance is enough | the size $n^{-b}$ of a nuisance error added by design, for $b$ on both sides of $a$ | everything else | the statement of the theorem, for example coverage or the law of the studentized estimator. Bias divided by the standard error only if the theorem or a moment argument covers the mean | for $b>a$ the distance to the target is within the tolerance at the largest $n$; for $b<a$ the theorem is silent, and the cells show what the method does there |

A comparison with a target needs a tolerance fixed in advance and simultaneous intervals over the cells
compared. An interval inside the tolerance supports the claim, one entirely outside it is a discrepancy, and
an overlap is `PARTIAL[precision]`.

RMSE does not test an $O_P$ claim. $O_P$ puts no bound on moments, so the RMSE can diverge while
the claim holds. An RMSE of order $r_n$ does imply the $O_P$ claim, by Markov's inequality.

High quantiles need replications: the 99% quantile of 1,000 replications rests on about ten
observations. Take its standard error from the bootstrap, or an interval from order statistics.

Some errors are exactly zero with positive probability (selection, thresholding, exact recovery), and others
are discrete. A median, even a high quantile, can then be zero, its log does not exist, and the bootstrap
standard error is unreliable. Use the order-statistic interval of the quantile itself, or the share of
replications with $L/r_n$ above a level fixed in advance, with its binomial interval. Do not add an offset to
take logs. An interval without a finite upper end is `PARTIAL[precision]`.

## 2. What the grid must do

1. **$r_n$ falls.** Use at least six distinct values over as wide a range as the budget allows. A
   factor of 5 in $r_n$ is a factor of 25 in $n$ when $r_n\propto n^{-1/2}$. The count is for the fit that
   carries the claim. The arms of the other quantities enter one joint regression with it, with at least
   four values each.
2. **Every quantity in $r_n$ has its own arm.** With $n$ alone varying, $s\log d/n$, $s^2\log d/n$ and
   $d/n$ have the same slope.
3. **Cells with the same $r_n$ and different $(n,d,s)$** show whether the error depends on them only
   through $r_n$. This is the one use of a grid that holds $s\log d/n$ fixed. Such a grid says nothing
   about the power: $\log r_n$ does not vary along it, so its slope cannot be estimated, and $r_n$,
   $r_n^{1/2}$ and $r_n^2$ all predict a constant error. Estimate the power where $r_n$ falls.
4. **The conditions of the theorem hold in every cell**, for example $s\log d/n$ small.

## 3. Check the grid before running it

Write down the predicted error of every cell under the claimed rate and under the rates a referee
would name, scaled to agree in one cell. If two predictions differ by less than the planned Monte
Carlo error, the grid cannot tell them apart. Change it, or expect `PARTIAL[grid]`.

A worked grid for $r_n=\sqrt{s\log d/n}$. The last three columns give the predicted change of the error
from the first cell of the arm to the last.

| Arm | Cells | $\sqrt{s\log d/n}$ (claimed) | $s\sqrt{\log d/n}$ | $\sqrt{d/n}$ |
|---|---|---|---|---|
| $n$ | $n=200,400,\dots,6400$; $d=200$, $s=5$ | falls 5.7-fold | falls 5.7-fold | falls 5.7-fold |
| $d$ | $d=50,200,800,3200$; $n=1600$, $s=5$ | rises 1.4-fold | rises 1.4-fold | rises 8-fold |
| $s$ | $s=2,5,10,20$; $n=1600$, $d=200$ | rises 3.2-fold | rises 10-fold | no change |
| same $r_n$ | $(n,s)=(800,5),(1600,10),(3200,20)$; $d=200$ | no change | rises 2-fold | falls 2-fold |

The $n$ arm alone separates none of the three predictions. The $d$ arm separates $\sqrt{d/n}$ from the other
two, and the last two arms separate all of them. Which prediction survives is for the results to say. The
factor $\log d$ is the hard part: it changes the error by 44% over the whole
$d$ arm, so those cells need a Monte Carlo error of a few percent.

## 4. The fit

- Regress $\log\hat L$ on $\log q_n$. Weight each cell by $1/\mathrm{se}^2$, where se is the standard error of
  $\log\hat L$, about $\mathrm{MCSE}(\hat L)/\hat L$. The raw MCSE belongs to a regression on the raw scale. If it
  falls like $1/n$ while $n$ doubles, using it here gives the largest $n$ about 75% of the weight.
- Take the interval from the delta method, widened when the residual scatter exceeds the Monte Carlo
  error, or refit on bootstrap samples of the replications within each cell.
- Report the local slopes between neighbouring cells and $\hat L/q_n$ with its Monte Carlo interval. A bend
  in the first cells marks sample sizes that are too small for the asymptotics. Leave cells out only by a
  rule fixed in advance, and show them.
- For an upper bound, regress the log of each quantile of $L/r_n$ (or of $\mathrm{MSE}/r_n^2$) on a
  coordinate $x$ that increases along the arm, $\log n$ or $\log(1/r_n)$, and use the upper confidence limit
  of the slope. The slope stands for the growth only where the line fits: a ratio that is flat and jumps in
  the last cell has a slope near 0. When the residual scatter exceeds the Monte Carlo error, take the largest
  rise from an earlier to a later cell instead, with simultaneous intervals.
- State the tolerance as a factor $G$ over the arm, by which the ratio may grow (upper bound) or vary (exact
  rate). A rise between two cells is compared with $G$ itself. The slope tolerance is
  $\log G/(x_{\max}-x_{\min})$ and depends on the coordinate. From $n=50$ to $n=5000$, $G=1.26$ is a slope of
  0.05 on $\log n$, and of 0.10 on $\log(1/r_n)$ when $r_n=n^{-1/2}$. A limit equal to the tolerance counts
  as inside.

## 5. What the result allows

| Result | Exact rate | Upper bound |
|---|---|---|
| the interval lies within the tolerance | supported on this grid | supported on this grid |
| the ratio falls beyond the tolerance | not supported on this range: the error falls faster than claimed, so check the lower half of the claim | agrees; this design may not attain the bound, and a sharper rate is `HYPOTHESIS-ONLY` |
| the ratio grows beyond the tolerance | CONTRADICTED protocol | CONTRADICTED protocol |
| the interval is too wide to decide | `PARTIAL[precision]` | `PARTIAL[precision]` |

Fix the tolerance before running. A finite grid supports a rate. It does not prove one.
