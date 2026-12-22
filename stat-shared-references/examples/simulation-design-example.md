# Worked Example: A Filled Experiment Design Block

Extracted from `theory-simulation` Step 1A. The contract is in the skill; this is one
filled ADEMP-style design for a rate claim that is an upper bound. For an exact rate, a proportional
limit and the other kinds of claim, see `../rate-verification-designs.md`.

```markdown
## Experiment E1 — Verify Theorem 1 (√n-consistency)

### Aim
Under Assumptions 1-3 and with d fixed: ‖θ̂ − θ*‖ = O_P(n^{-1/2}). This is an upper bound with
an implicit constant, so the required level is T: the error divided by n^{-1/2} does not grow.

### Asymptotic path
r_n = n^{-1/2} falls 10-fold, from n = 50 to n = 5000, with d and θ* fixed within an arm.

### Data-generating mechanisms
- X_i ~ i.i.d. P_θ* with θ* = [stated value]
- Sample sizes: n ∈ {50, 100, 200, 500, 1000, 2000, 5000}
- Dimensions: d ∈ [values], one arm each

### Estimand
θ*, known exactly from the data-generating mechanism.

### Methods
[proposed estimator], [published competitor], [oracle], all on the same replicates

### Performance measures
- √n‖θ̂ − θ*‖: its 50%, 90% and 99% quantiles, with bootstrap standard errors
- Bias and SD of each coordinate, each with its own MCSE
- Failure rate per cell

### Replication count
B = 4000 per cell, fixed before the main run. The 99% quantile then rests on about 40 observations; in
an independent pilot with B = 500 its relative standard error suggested [value] at B = 4000, small enough
for the rule below.

### Adequacy dimensions
- Truth source: θ* is set by the design, so it has no error of its own.
- Selection discipline: every cell, method and failed run is reported.
- Tuning protocol: [the data-driven rule of each method]; the oracle is labelled as one.
- Computational adequacy: runtime and failure rate per cell; the paper claims no speed.
- Bound fidelity: required level T, since the constant is implicit; no term or constant to check.

### Ledger row
Claim C1 — priority PRIMARY — state PLANNED

### Decision rule (fixed before running)
- Regress the log of each quantile of √n‖θ̂ − θ*‖ on log n.
- The growth allowed over the whole grid is a factor of 1.26, that is a slope of 0.05 on log n
  (0.10 on log(1/r_n)).
- Supported on this grid: the upper 95% limit of every slope is at most 0.05, and the line fits (no lack
  of fit at the 1% level). Without such a fit the largest rise from an earlier to a later n decides: its
  simultaneous upper limit is at most 1.26.
- Undecided: an upper limit above the tolerance with the lower limit at or below it → PARTIAL[precision].
  A new run has its own B, fixed from the standard error it needs.
- A lower limit above the tolerance → CONTRADICTED protocol.
- A slope clearly below 0 agrees with the theorem. It suggests a faster rate on this design and
  enters the ledger as HYPOTHESIS-ONLY.

### Output
- Figure E1: the three quantiles of √n‖θ̂ − θ*‖ against n (log scale) with Monte Carlo intervals
- Table E1: bias, SD, RMSE and failure rate per cell
```
