# Term-Level Bound Verification

Extracted from `theory-simulation` Step 1C′ and Step A2. The skill states the contract;
this file holds the protocol, the diagnostics, and the pitfalls. The mechanical half is
`scripts/bound_terms_check.py` (in the writing repo's `stat-shared-references/scripts/`, next to
`stat_consistency.py`, which it imports; cross-repo like `cache_queue_lint.py`).

A slope tells you a bound has the right *shape*. It does not tell you the bound has the
right *terms*. A bound `E‖θ̂−θ*‖² ≤ C₁σ²s log d/n + C₂ b_n² + C₃ r_n` can show slope −1
while the bias term is mis-specified, the variance term carries the wrong dependence on
`d`, or the explicit constant is violated at small `n`. This protocol makes the
simulation answer for each term separately.

---

## 1. Match levels

Every claim that states a bound, a rate, or an interval formula is assigned a **match
level** in the ledger. The level is what the evidence reaches, not what is hoped for.

| Level | Name | What is verified | Typical evidence |
|---|---|---|---|
| **T** | Trend | that the error divided by the rate stays within a factor fixed in advance (exact rate) or does not grow (upper bound) | normalized loss with its interval, slope on the log rate, local slopes; upper quantiles for an $O_P$ claim (Step 1C) |
| **E** | Envelope | the stated inequality `LHS ≤ RHS` holds, with explicit constants, at every cell | one-sided upper confidence limit of LHS below RHS; tightness ratio LHS/RHS reported |
| **TL** | Term-level | each term of the bound is matched in form, parameter dependence, and constant | per-term exponent vector, per-term ratio to its analytic value, dominance and crossover table |

Required level is set by what the theorem states:

| Theorem states | Required | Ceiling if lower |
|---|---|---|
| $O_P(\cdot)$ / $\Theta(\cdot)$ rate, implicit constants | `T` | none: `YES[strong]` is reachable at `T` if every dimension holds |
| one explicit inequality $L\le C\,r_n$, explicit $C$ | `E` | `PARTIAL[constant]` if $C$ is never checked |
| explicit multi-term bound (sum or max) or explicit interval / variance formula | `TL` | `PARTIAL[term]` |
| exact identity $L=T_1+\dots+T_K$ at every $n$ | `TL`, both sides tested (4.6) | `PARTIAL[constant]`, `PARTIAL[term]` |

A limit alone, such as asymptotic coverage or normality, is none of these and has no level (`n/a`). Its evidence is an
interval inside a tolerance fixed in advance, along the path of the theorem. A finite-sample coverage guarantee is an
explicit inequality (4.5).

Rules:

1. No `YES[*]` is reachable while the required level is unmet. Priority changes the
   severity of the gap, not the state.
2. Do not invent a term decomposition the theorem does not state. A claim with implicit
   constants has `T` as its required level and its ceiling. In a mixed bound, record every explicit
   term with its own result and the implicit constants as estimated; the bound as a whole stays at `T`.
3. A **violated** explicit inequality is `CONTRADICTED[constant]` or `CONTRADICTED[term]`
   only when a violation is *shown* (the decision rule below),
   after the CONTRADICTED protocol (Step A2.5). Failing to certify the inequality is
   `PARTIAL[precision]`, never a contradiction. Check the strictness of the stated
   condition first: `c > m` and `c ≥ m` are different claims, and the test must be run at
   the condition as stated.
4. A pass at any level is a statement about the grid. It is never a proof (Step 5).

**Decision rule used by the checker.** `PASS` means the whole confidence interval lies
inside a *pre-declared* tolerance band (equivalence logic). `FAIL` means the interval lies
entirely outside the band, or a violation is shown. Everything in between is `WARN`: the
data cannot decide at this precision. A target inside the interval is *not* a pass,
because low precision would then pass every wrong constant.

The band belongs to ratios, exponents and reconciliations. An explicit inequality has none. Write it as
$D\le0$: a bound from above gives $D=$ quantity $-$ bound, and a guarantee from below, such as coverage at least
$0.95$, gives $D=0.95-$ coverage. Its simultaneous one-sided limits are compared with 0. A lower limit above 0 is
a shown violation, however small the excess and also when it shrinks with $n$, because the theorem claims every
admissible $n$.

**A violation is confirmed before it counts.** The limits are normal ones with an estimated error. Over many cells
they reach far into the tails, where the normal law fails for a skewed loss: with a 0/1 loss of mean 0.98, 2000
replicates and 400 cells, some cell seems to violate a true bound in about 4 of 10 runs. So a violation or a
difference that rests on estimated errors is checked in new runs: every cell that shows it by itself, or all the cells
behind a mean or a fit that shows it. The checker lists them under `run_again` in its JSON report. Take new seeds, a
number of replicates fixed in advance, $\alpha$ split over the comparisons that are repeated, and limits
that suit the loss: exact binomial limits for a 0/1 loss, a replicate-level bootstrap-$t$ for a skewed one. This is
done once. The new runs alone decide about these comparisons, and their result takes the place of the first one.

---

## 2. Bound anatomy (declare before running)

For every TL claim, write the anatomy before any simulation is launched. It is the
term-level analogue of "declare the loss object".

```markdown
### Bound anatomy — Claim {id} ({theorem ref})
Bound: LHS ≤ T₁ + T₂ + … + T_K          (state sum vs max vs product)
LHS: [exact quantity, norm, expectation vs high-probability, loss object]
| Term | Formula in (n,d,s,…) | Constant | Mechanism | Isolating device | Measured proxy | Attainable? |
|------|----------------------|----------|-----------|------------------|----------------|-------------|
| T₁   | …                    | explicit c₁ / implicit | variance | oracle bias = 0 | Var(θ̂) | yes |
| T₂   | …                    | …        | approximation bias | noiseless run | ‖E θ̂ − θ*‖² | yes |
| T₃   | …                    | …        | remainder | large-n limit | R_n | n/a |
Regimes: [the region of the parameter space where each term dominates; predicted crossover points]
```

Column meanings:

- **Constant**: `explicit` if the theorem gives a numerical or closed-form constant,
  `implicit` if it hides it in `O(·)`.
- **Isolating device**: the design that makes this term the only one active (below).
- **Measured proxy**: a quantity the simulation can compute that equals the term's
  mechanism, using the known truth.
- **Attainable?**: whether some DGP in the assumption class makes the term tight. A
  bound is a worst case, so a term that no admissible DGP attains cannot be matched by
  any simulation. Record it as `upper-bound only`.

---

## 3. Isolation devices

A term cannot be matched from the total error alone, because the total mixes terms. Use at
least one of the following per term.

1. **Component decomposition with known truth.** The simulation knows θ*, so it can split
   the error into the pieces the proof splits it into: `θ̂ − θ* = (θ̂ − θ̄) + (θ̄ − θ*)`
   with `θ̄` the population-level or oracle-fitted version. Measure each piece. This is
   the strongest device because it tests the proof's own decomposition.
2. **Regime isolation.** Choose a path on which one term dominates by a stated factor
   (for example `s log d/n` fixed small and the bias knob large). Report the dominance
   ratio per cell. A regime counts as isolating only when the dominance ratio exceeds a
   stated threshold (default 10).
3. **Switch-off design.** Zero a nuisance, make noise vanish, use the oracle for the
   nuisance, or use the noiseless limit, so that all other terms are exactly or nearly
   zero. A cell where the stated value of a term is 0 counts for its inequality, the reconciliation
   and the shares, and leaves the logarithmic fits.

   *Values without Monte Carlo error.* A value that is computed and not simulated, or an identity that holds in every
   replicate, has MCSE 0. List such error columns in `true_zeros`. The value then counts everywhere: the inequalities
   compare it as it is, and it enters the fits as if its relative error were 1% (a tenth of the ratio tolerance, if
   that is smaller). The `fit` line gives the number of such cells and the range of their ratios. Replicates that only
   happened to agree are something else, and the checker refuses their 0. A loss of $T_1(1+1000J)$ with
   $P(J=1)=10^{-5}$ lies 1% above $T_1$ on average, yet 2000 replicates give exactly $T_1$ in 98 of 100 cells. Take
   more replicates or an upper limit that covers what was not seen; a share of 0 or 1 is judged by its counts (4.5).
4. **Multivariate exponent fit.** Vary all path variables on a factorial grid and fit
   `log(value) = a + Σ_j β_j log(p_j)`. Compare the vector `β̂` with the exponents the
   term claims, using a joint confidence region or per-coordinate intervals. This
   identifies dependence on `d`, `s`, signal strength, and not only on `n`.
5. **Crossover location.** If two attained terms cross at a predicted `n*` (or `d*`), compare it with
   the crossing of the two measured components, allowing for its uncertainty and for finite-sample
   remainders. A discrepancy asks for a check of constants, exponents, proxies and fitting window, even
   when each regime shows the right slope. When one of the terms is only an upper bound, the distance
   shows how loose it is, and no more.

---

## 4. Diagnostics

All diagnostics use MCSE-weighted regression and report intervals. None uses a bare point
comparison. `scripts/bound_terms_check.py` implements 4.1 to 4.5; the comparisons in 4.6 are
made separately. A misspelt key in its specification is an error. Its intervals treat each
cell's MCSE as known, re-evaluate the delta-method scale at the fitted value (weights built
from the observed value are correlated with the noise), and inflate by the Birge ratio. They
are approximate; confirm a final claim with a replicate-level bootstrap.

### 4.1 Envelope (level E) and reconciliation

For every cell, with a simultaneous level (the family-wise $\alpha$ split across cells):

- `PASS` if $\hat L + z\,\mathrm{MCSE} \le \mathrm{RHS}$;
- `FAIL` only if $\hat L - z\,\mathrm{MCSE} > \mathrm{RHS}$, a violation shown;
- `WARN` otherwise (not certified at this precision).

The checker takes a bound from above. A guarantee from below for a probability enters as its complement (coverage at
least $0.95$ is noncoverage at most $0.05$, 4.5); any other is compared by hand, as $D\le0$ (Section 1).

When every term is exact (`analytic_exact`), RHS means $\text{factor}\cdot\mathrm{AGG}(\text{terms})$
itself, not the RHS column. Otherwise the column stands for it, and its error belongs in these limits. Give
`rhs_mcse` when the RHS comes from its own runs, or `diff_mcse`, the replicate-level MCSE of
$\mathrm{LHS}-\mathrm{RHS}$, when both use the same replicates. Against exact terms only the error of the LHS
counts: give `lhs_mcse`. The checker does not take a `diff_mcse` for it, unless `rhs_diff_mcse` is there to add. If only the terms carry an
`analytic_mcse`, the checker adds these errors up, which is conservative. With none of these, a term of
undeclared error leaves the envelope `NOT_CHECKED`.

Report the tightness ratio $\hat L/\mathrm{RHS}$ (min, median, max) and the cell where it
peaks. A bound that holds with ratio $10^{-3}$ everywhere is valid and uninformative; it
supports the inequality, not the terms. `envelope.tightness` therefore asks whether the ratio is shown to
reach $q=$ `min_tightness` (default 0.1) in some cell, by simultaneous limits for
$\hat L-q\,\mathrm{RHS}$. The largest of many noisy ratios is no evidence. Without it the mechanical level
stops at `E`: the stated constant was not matched.

Two reconciliations are mandatory before any term is read:

- **RHS reconciliation**: $\mathrm{RHS} = \text{factor}\cdot\mathrm{AGG}(\text{analytic terms})$,
  with AGG the sum or the max the theorem uses. Otherwise the listed terms are not the
  stated bound. Between exact quantities this is an identity and must hold numerically. A simulated
  RHS or term gives two estimates of one number: a difference beyond Monte Carlo error fails at any size,
  and a pass needs its simultaneous interval within the tolerance `rhs` (default 5% of the RHS). Its MCSE
  comes from the column `rhs_diff_mcse`, or from the declared errors, added up. Without that column, two
  columns equal to rounding pass as computed from each other, so give it for separate estimates also where they
  agree. A failure blocks `E` and `TL`; when a term is not exact, `E` needs the pass.
- **LHS reconciliation**: $\mathrm{LHS} = \mathrm{AGG}(\text{measured components})$. The LHS and
  its components come from the same replicates and are strongly correlated, so an
  independent-sum MCSE is not valid and is not used. Either declare `lhs_identity` (an exact
  additive split on shared replicates, sum only, held to a numerical tolerance) or supply
  `lhs_diff_mcse`, the replicate-level
  MCSE of $\mathrm{LHS}-\mathrm{AGG}(\text{components})$; for a max, bootstrap that difference.
  With `lhs_diff_mcse` the simultaneous interval of the difference is compared with the tolerance `lhs`
  (default 5% of the LHS, taken at its lower limit for a pass and at its upper one for a failure): inside it
  is a pass, disjoint from it a failure, and anything else undecided (reason code `precision`). A difference
  inside the tolerance can still be visible; the report lists the cells where exact equality is rejected.
  With neither the check is `NOT_CHECKED` and no `TL` is reachable. Overlapping, omitted or
  non-additive proxies (a cross term, for example) fail it and are measured as their own
  component.

**An exact identity.** When the theorem gives the value itself, $\mathrm{LHS}=T_1+\dots+T_K$ at every $n$, an
upper envelope cannot show it: it looks at one side only, and where the estimate has sampling error it seldom certifies
a value that is equal to the bound. In a single cell it does so with probability $\alpha$ for a standard normal pivot,
and with about $\alpha$ under the normal approximation. The comparison in 4.6 takes its place.

### 4.2 Per-term ratio and form (level TL)

For term $T_k$ with an explicit constant, form $\rho_k = \text{measured}_k/\text{analytic}_k$ per
cell, on the log scale with the analytic term's own error included (`analytic_mcse`) or
declared exact (`analytic_exact`). An undeclared analytic error blocks a clean TL. Analytic error enters only the ratio regression (not the exponent regression), and `analytic_mcse` is treated as independent of the measured error. When both are simulated on the same replicates, give `log_ratio_mcse` as well, the replicate-level MCSE of $\log\rho_k$, which then takes the place of the two separate errors, and `diff_mcse` for the envelope. A cell measured as 0 has no $\log\rho_k$: the column is not read there, and the inequality compares the difference, with the sum of the two errors as its error, so it needs `analytic_mcse`. The same holds where the stated value is 0 as well: a simulated 0 may be the value of a rare event that no replicate has met, and an exact one is declared in `true_zeros`.

- **The term's own inequality** is checked at every cell, so every row of the file must satisfy the
  conditions of the theorem. A sum can stay below its bound while one component exceeds its term. An excess
  beyond Monte Carlo error fails an attained term as well, with no tolerance, whether one cell shows it or
  only the mean ratio of all cells (the level is split between the two). In this mean all cells count equally, also
  those outside the fits and those with exact values. Where the stated value is an estimate too, the ratio has a bias,
  small in one cell and visible in the mean of many, which is taken off first. To second order it is $\rho_kv^2-c$,
  where $u$ and $v$ are the errors of the measured and the stated value and $c$ is their covariance, all relative to
  the stated value. Separate runs have $c=0$. In a joint simulation $2c=u^2/\rho_k+\rho_k(v^2-s^2)$, where $s$ is
  `log_ratio_mcse`, and if `analytic_mcse` is not given, the largest possible bias $us+\rho_ks^2$ is taken. A value
  that holds only up to a factor $1+o(1)$ is no finite-sample constant: give the remainder its own term, or declare
  the constant `implicit`.
- **Form**: regress $\log\rho_k$ on the centred log path variables. Each slope's interval must lie
  inside $\pm$ the slope tolerance (default 0.10). A drift means the term's dependence on that
  variable is not the stated one. A path variable that can be 0 or negative, such as a correlation, has no logarithm:
  list it in `signed`, and the fits use its place on the grid, 0 at the lower end and 1 at the upper one. Its slope is
  then the change of $\log\rho_k$ over the whole range. Such a variable has no power, so the term is independent of it
  or has another form with a name (4.3). A path variable that is constant on the grid leaves the form in it
  untested, `NOT_CHECKED[grid]`, unless the anatomy says that the term does not depend on it and the
  specification lists it in `independent_of`.
- **Level**: the intercept is the fitted ratio at the *centre of the grid*. It is not an
  asymptotic plateau. Use `fit_min` to restrict the fit to a pre-declared asymptotic window
  and say so in the report, and require the interval to lie within a factor $1+r$ of 1, that is in $[1/(1+r),\,1+r]$
  (default $r=0.10$). The window applies to the fits, never to an inequality.
- **Attained terms** (sharpness claim) must land inside the band, and a cell outside the window must be
  certified at or below $1+r$ times the stated value. The band judges attainment only.
- **Upper terms** must stay below the stated value at every cell with the simultaneous one-sided limit,
  and $\rho_k$ must not grow along the path (`decreasing` names the variables that go to 0). Where one line
  does not fit all cells, every arm (cells that differ in one path variable only) is judged by itself, on its
  outer half. $\rho_k$ may fall: a term that shrinks faster than its bound agrees with the bound. Growth below the stated value is no
  violation, but the grid then does not show where it ends: `WARN`, level `E`, until a longer path shows
  that $\rho_k$ levels off. The result is `upper-bound only`: neither the constant nor the exponents of such a
  term are matched, and the median ratio is its empirical tightness. An upper bound with an implicit constant
  has no stated value to test. Step 1C judges its growth, and the checker refuses the declaration.
- **Implicit constants** are estimated: report the centre ratio with its interval as an
  estimate, never as verified, and check it is stable across path variables and DGP families.
- **Lack of fit** (residual scatter beyond the stated MCSE) is reported on its own as `WARN`.
  The Birge inflation widens the intervals, so a pass under lack of fit is weaker than it
  looks, and the form of the term should be re-examined.

### 4.3 Exponent vector

Weighted regression of $\log(\text{measured}_k)$ on $\log p_j$ for every path variable. An attained
term declares each of them once: its power (`exponents`), no dependence (`independent_of`, tested as
power 0) or another form with its name (`form_only`, for example `{"d": "affine in d"}`, judged by the
drift of $\rho_k$). Without a declaration the check is `NOT_CHECKED`. Each
claimed exponent is compared by equivalence within an exponent tolerance (default 0.15),
with the family-wise level split over coordinates. A claimed exponent of a variable that does not vary on
the grid cannot be fitted: `NOT_CHECKED[grid]`. Collinear path variables (for example
$d\propto n$) give a degenerate design and also `NOT_CHECKED[grid]`.

Log factors ($\log d$, $\log n$) are not separable from small power changes on a short grid.
State the grid range of the log factor, and either include the log in the regressors with its
claimed exponent, or declare that the log factor is untested.

### 4.4 Exercised and isolated

For each term the analytic share $T_k/\mathrm{AGG}$ and the dominance ratio
$T_k/\mathrm{AGG}(\text{others})$ per cell.

- **Exercised**: share $\ge$ `min_share` (default 5%) in some cell. Below that everywhere the
  term was never tested, and the check fails.
- **Isolated**: dominance ratio $\ge$ `isolation_ratio` (default 10) in some cell, or the term
  is isolated by design (component decomposition from the known truth, or a switch-off
  design, declared in `isolated_by`). A term that is exercised but neither dominant nor
  isolated by design is confounded with its neighbours: `WARN`.

### 4.5 High-probability bounds

For $P(\mathrm{LHS} > \mathrm{RHS}_\delta)\le\delta$, count exceedances $X$ of $B$ per cell
and use exact Clopper–Pearson limits at the simultaneous level:

- `PASS` if the upper limit is $\le\delta$;
- `FAIL` only if the lower limit exceeds $\delta$ (in a single cell at $\alpha=.05$, for example $X=15$,
  $B=100$, $\delta=.05$; as one of 400 cells it is undecided);
- `WARN` otherwise. $X=6$, $B=100$, $\delta=.05$ is a point estimate above $\delta$ with no
  evidence against the bound, so it is not a violation.

A finite-sample coverage guarantee $P(\theta\in C)\ge1-\alpha$ is such a statement for the noncoverage, with
$\delta=\alpha$.

Set `inequality` to `probability` for such a theorem: level `E` then rests on this check alone. The
statement puts no bound on the mean of the LHS, which can exceed $\mathrm{RHS}_\delta$ while the
statement holds, so an envelope for the mean is needed only when the theorem states one as well (`both`).
The quantiles of the components do not add up, so the mechanical level of a multi-term probability bound
stops at `E`, also with `both`, where the terms are diagnosed for the mean. Reconcile its LHS replicate by
replicate outside the checker, and attach the result. With `inequality` left at `expectation`, an exceedance
block is an extra condition, and the level reached is that of the expectation bound.

Choose $B$ so that the upper limit can fall below $\delta$ at all. With $m$ cells at simultaneous
level $\alpha$ the limit at $X=0$ is $1-(\alpha/m)^{1/B}$, so $\delta=0.01$ and $\alpha=0.05$ need at least
$B=299$ for one cell, 528 for 10 cells and 757 for 100. Every exceedance raises these numbers.

### 4.6 Exact identities, interval and variance formulas

The checker does not decide these claims by itself. Make the comparisons below separately, with paired errors and a
tolerance fixed in advance, and attach them before granting `TL`.

**Exact identity**, $\mathrm{LHS}=T_1+\dots+T_K$ at every $n$. `TL-candidate` needs all of the following:

1. *The split is exact.* Measure the total and its components in the same replicates, so that the components add up to
   the total in each of them (`lhs_identity`). Where a component needs runs of its own, give `lhs_diff_mcse`; then
   `reconcile.lhs` must pass, its list `exact_equality_rejected` must be empty, and the gap between the total and the
   sum of the components is compared in 3 as well, since a gap common to all cells can be too small for each of them.
   The tolerance is for bounds: in an identity, a difference that is shown means that a piece is missing, however small
   it is.
2. *Every check of every term holds.* Run the checker with the identity as the bound, every term `attained`, and no
   `fit_min`. `reconcile.rhs`, `shares` and, for each term, `upper`, `analytic`, `fit`, `form`, `constant` and
   `exponents` must be `PASS`, or `NOT_APPLICABLE` where the checker itself says so. `upper` also judges the mean of all
   cells, so it can fail when no single cell shows an excess, and then the identity fails with it. Only the envelope
   and the `match_level` built on it look at one side, and are left out.
3. *No difference in either direction.* For the total and for each component, compute the ratio of the measured to the
   stated value in each of the $m$ cells, with a two-sided interval on the log scale that includes the error of the
   stated value where that is simulated too, and the mean of these ratios over all cells. A ratio to a simulated value
   is freed of its bias first, as in 4.2, and in a joint simulation this needs `analytic_mcse`. The stated total is the
   sum of the stated terms. Where the split is estimated, take in addition the gap of 1 divided by the stated total,
   with the paired MCSE of the gap; it is compared with 0 and $[-r,r]$, where the ratios are compared with 1 and the
   band. The weights of the mean are fixed before the run, equal ones for example. Weights from the MCSE of the same
   runs are tied to the estimates, and with a skewed loss they pull the mean to one side. The cells and the means have
   half of $\alpha$ each. For independent cells the normal limits use $z_{1-\alpha/(4mQ)}$ and $z_{1-\alpha/(4Q)}$,
   where $Q$ is the number of quantities: the total, the $K$ components and the gap where there is one. With $K=1$ and
   one estimate for both, the total is the component, and $Q=1$; two estimates and their gap make $Q=3$. A value
   without Monte Carlo error (Section 3, item 3) is its own interval, and equal means equal up to rounding.
   - Every interval contains 1, and in every cell it lies inside $[1/(1+r),\,1+r]$, the band of 4.2: no difference was
     found on this grid.
   - Some interval excludes 1, in a cell or for a mean: a difference is shown, also when the interval lies inside the
     band. It goes to Step A2.5, where new runs confirm it (Section 1). No asymptotic error excuses a small $n$, because
     an identity is two inequalities at every $n$.
   - Otherwise the precision does not decide: `PARTIAL[precision]`. The band is for the pass. Without it, low precision
     would pass.

The ledger then says `reached_level: TL-candidate` and names the file of the comparison in 3.

**Signed summands, and stated values of 0.** A covariance can be negative, and a total can be 0 (perfect negative
correlation, a design without noise). The checker refuses a negative term, and 0 has neither a ratio nor a logarithm.
The three requirements stay, on differences:

- *Scale.* Fix a scale $S_i>0$ for every cell in advance: $\sum_k|T_k|$, or, where every summand is 0, a loss named
  beforehand, for example $\sum_k|T_k|$ in a neighbouring cell or the risk of a trivial estimator.
- *Split.* The total equals the sum of the components with their signs in every replicate, up to rounding. Otherwise the
  gap between the two is one more quantity in the next comparison.
- *Both directions.* Take $D=$ measured $-$ stated, with the MCSE of this difference, and the simultaneous intervals of
  3 for $D/S_i$ in every cell and for its mean. They are compared with 0 in place of 1 and with $[-r,r]$ in place of
  the band. A value without Monte Carlo error must agree up to rounding.
- *Terms.* A summand whose stated and measured values are nonzero and keep one sign goes through the checker by itself,
  in absolute value: one `attained` term, measured by the same column as the LHS. This gives its `upper`, `analytic`,
  `fit`, `form`, `constant` and `exponents`. In the variance $(1+1+2\rho)/n$ of a sum of two estimates these are the
  first two summands, on the whole grid, with $\rho$ in `signed` and in `independent_of`. Where a summand changes its
  sign or vanishes, the comparison above stands in for `upper` and `constant`, and two regressions for the fits: the log
  of its magnitude on the arms where it keeps one sign, which gives the exponents, and over all cells $D/S_i$ on the centred path variables, in logs or on another scale
  that is named beforehand and defined at every cell ($\rho$ itself for a correlation). The interval of every slope has
  to lie inside its tolerance, as in 4.2 and 4.3.
- *Shares.* Judge $|T_k|/\sum_j|T_j|$ as in 4.4, over the cells where a summand is not 0. On a grid without such a cell
  there is no share, no form and no exponent, and the comparison of every value with 0 stands in for them.
- *Record.* A check without a logarithm or a share is entered as `NOT_APPLICABLE` with its reason (`stated value 0 in
  cells 3-5`, `changes sign in rho`) and the comparison that stands in for it. This entry comes before the level: without
  such a comparison the check is `NOT_CHECKED`, and `TL` is not reached.

**Interval and variance formulas.** The parts of the formula take the place of the terms: the summands of a variance
formula, on the variance scale and with their signs; the standard error, the critical value and any bias correction of an
interval. A formula that holds at every $n$ is an exact identity and is read as one. For an asymptotic one the
tolerance holds at the largest sizes along the path, and the departure at the small ones is reported.

Bring both sides to one scale first. A variance formula $v(n,\cdot)$ is compared as $\sqrt v$ with the
empirical SD of the estimator (EmpSE vs ModSE), per cell, with MCSE on both. A Wald half-width
$h=z_{1-\alpha/2}\,\mathrm{se}$ is divided by $z_{1-\alpha/2}$ before the comparison: at 95% the half-width is 1.96
times the standard error, not equal to it. An interval of another kind (percentile bootstrap,
likelihood ratio, confidence sequence) has no such conversion, so check its coverage and its length
directly. For a confidence sequence, coverage is the share of replications in which it contains the truth
at every required time. Add the coverage check in every case. A half-width that matches in exponent but is off by a constant factor fails
TL even when coverage is nominal, because coverage can be nominal for the wrong reason
(conservative terms cancelling). Say which it is.

### 4.7 Lower bounds and minimax

A simulation cannot verify a minimax lower bound
$\inf_{\hat\theta}\sup_{P\in\mathcal P}R_P(\hat\theta)\ge L$. Finding a DGP at which one chosen
estimator has risk above $L$ proves nothing, since a poor estimator does that at any DGP. What
a simulation can do: (i) probe for a least-favourable DGP for the *specified* estimator and see
whether the upper bound's rate and the lower bound's rate can meet; (ii) show that a claimed
matching upper bound is attained there. Both are evidence about the upper bound's sharpness
and stay `HYPOTHESIS-ONLY` for the lower bound. A pass on a lower-bound claim comes from the
analytic proof, and the claim is `PARTIAL[identification-mismatch]` in this ledger until it is
cited to one. A guarantee from below for the procedure itself (its coverage, its power against a stated
alternative) is another kind of claim: a simulation tests it, as $D\le0$ (Section 1).

---

## 5. Pitfalls

1. **Loose bounds cannot be matched.** If no admissible DGP attains a term, the
   simulation will show the empirical error below it, with the same or with a different slope. That is
   not a contradiction. Record the term `upper-bound only` and say which DGP family was
   tried. A persistent gap points to a sharper theorem, which enters the ledger as
   `HYPOTHESIS-ONLY` (Step 5), never as a confirmed improvement.
2. **Remainder terms at small `n`.** Higher-order terms inflate the small-`n` cells.
   Report the remainder share, fit leading-term diagnostics on cells where the remainder
   share is below the stated bound, and show the excluded cells. If an explicit term fails there
   although the conditions of the theorem hold, give the remainder a term and a component of its own.
3. **Constants hidden in `O(·)` depend on the DGP.** Matching `C` across two DGPs is a
   statement about those DGPs.
4. **Strict vs non-strict conditions.** Test thresholds at the stated condition. A
   condition `c_k > m_k` is violated at `c_k = m_k`.
5. **Finite-grid claims.** TL on a grid supports "no term mismatch was detected at
   these cells, at this precision". It does not support "the bound is sharp".
6. **Truth error.** The analytic term is evaluated at the truth. Its own numerical
   error (quadrature, Monte Carlo evaluation of a population quantity) must be far
   below the MCSE of the measured proxy, or the comparison tests the quadrature.
7. **Sum versus max.** A sum of $K$ nonnegative terms is at most $K$ times their maximum, so
   matching a sum with `max` can hide a constant as large as $K$. State which form the theorem uses and
   use the same.
8. **Norm and loss object.** The measured proxy must use the same norm, scaling and
   expectation as the term. A term stated for `‖·‖_∞` is not matched by an `ℓ₂` proxy.
9. **Selection.** Report every cell, including those excluded by the remainder rule.

---

## 6. Ledger entry

For every TL-eligible claim, the ledger row carries, in addition to priority and state,

```
required_level: T | E | TL      reached_level: T | E | TL-candidate | none
terms: T₁ [matched / upper-bound only / constant only estimated / not isolated / not matched], …
constants: explicit [checked at k cells / not checked], implicit [estimated C_k = … ± …]
```

State rules are in Section 1. `bound_terms_check.py` produces the numbers for these lines
and a mechanical `match_level` check (`E` or `TL-candidate`, with one of these labels per term; trend
level `T` is assessed by Step 1C); it does not assign the state. A state is a judgment on all adequacy dimensions, and
the script decides only the mechanical checks. The ledger says `TL` in place of `TL-candidate` once the review of
Section 7 is closed and the comparisons of 4.6 are attached where they apply. Exit code 3 means no check failed but
the required level was not reached.

---

## 7. Codex gate

Term-level claims involve rates, constants and quantifiers, so the medium review in
`codex-protocol.md` applies: the anatomy table, the choice of isolating device, and every
`CONTRADICTED[term|constant]` go to Codex before the verdict is written. Codex is an
adversarial reviewer here, not a verifier. Record ACCEPT, PUSH BACK or CLARIFY.

---

## 8. Known limitations of the checker

- Intervals treat each cell's MCSE as known and inflate by the reduced chi-square when scatter
  exceeds it; they are approximate. The stage-1 fit that fixes the weights is unweighted OLS and
  is not robust to one extreme cell: inspect residuals, and confirm a final claim with a
  replicate-level bootstrap.
- `alpha` is per diagnostic. Cells and coordinates are Bonferroni-split within a diagnostic; there
  is no joint control across diagnostics, terms, or the drift and exponent families.
- `analytic_mcse` is treated as independent of the measured error. `log_ratio_mcse` is taken as given,
  covariance included.
- The limits of a single cell are normal ones. For a loss with a long left tail they show too many violations (Section 1).
  For a loss with a long right tail the upper limits are too low: confirm a narrow pass with a replicate-level bootstrap.
- The mean ratio of all cells in the `upper` check of an attained term weights them equally. One cell with a large error
  then hides a small common excess, so plan replicates that give relative errors of similar size.
- `max` aggregation needs the user's own bootstrap of the LHS difference.
- The growth check of an upper term fits one line in the log path variables, and one per arm (or per pair
  of neighbouring cells) where that does not fit. Monte Carlo errors of 10% or more can hide the lack of fit,
  and with it the growth on one arm.
- Only the mechanical level (`E`, `TL-candidate`) is computed; trend level `T` and every ledger
  state remain judgments made in the skill.

