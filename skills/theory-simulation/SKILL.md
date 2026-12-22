---
name: theory-simulation
description: >-
  Bridge between theoretical results and Monte Carlo simulation, built to
  top-stat-journal standards (AoS, JASA, JRSS-B, Biometrika, Bernoulli). Two modes:
  (1) DESIGN mode — for each theoretical claim, design new simulations that verify
  rates, coverage, stress-test assumptions, and reveal theory-improvement opportunities;
  (2) AUDIT mode — when the paper already has simulations, evaluate whether they
  actually verify the theorems, identify claim-coverage gaps and adequacy flaws,
  and propose targeted improvements (extend / add / reformat) rather than full
  redesign. Produces publication-grade figures (no titles, short captions,
  color-blind safe) and feeds findings back to refine theory. Use when user says
  "simulation plan", "Monte Carlo", "验证理论", "审查 simulation", "audit simulation",
  "模拟实验", "已有 simulation 检查", "stress test theory", "bridge simulation",
  "rate verification", "bound 逐项验证", "term-level", "常数核对", or wants reproducible
  stat-journal simulations tied to theorems. Bound claims are verified term by term
  (form, parameter dependence, explicit constants), not by slope alone.
argument-hint: [path-to-paper.tex or paper-dir]
allowed-tools: Bash(*), Read, Write, Edit, Grep, Glob, Agent, mcp__codex__codex, mcp__codex__codex-reply
model: opus
---

# Theory-Simulation — Bridge Theory and Monte Carlo for Statistics Papers

> 🔬 **Model Recommendation**: Run this skill on **Claude Opus** for best results.
> Designing rate-verifying experiments and reconciling theory with empirical results
> requires deep reasoning. If your session is not on Opus, run `/model opus`.

Bridges theoretical results and simulation experiments, two-way: the simulation checks rates and
stresses assumptions, and what it finds suggests sharper bounds and weaker assumptions.

Built to **top statistics journal standards**: clearly stated DGPs, multiple sample
sizes, Monte Carlo replications, a rate check that fits the kind of claim, stress tests
on every assumption, finite-sample vs asymptotic comparisons, and publication-grade
figures conforming to AoS / JASA / Biometrika / JRSS-B style.

## Context: $ARGUMENTS

---

## Pipeline Position

`/proofcheck` (correct?) → `/proof-repair` (fix) → `/theory-sharpen` (strengthen) →
**`/theory-simulation`** (verify and stress) → `/proof-writer` (write proofs). The skill
also runs standalone on a paper with theorems.

---

## Core Philosophy

A theoretical result is taken seriously by reviewers when simulation:
1. **Confirms** the predicted rate/coverage/bias under stated assumptions. For a bound
   with explicit terms or constants, "confirms" means term by term (form, dependence on
   every path variable, explicit constant), not a slope alone (Step 1C′)
2. **Breaks** in the predicted way when assumptions are violated
3. **Quantifies** the finite-sample regime where asymptotics kick in
4. **Reveals** improvements (sharper rates, weaker assumptions) for theory iteration

A simulation is taken seriously by reviewers when it has **reproducible DGPs** (hierarchical
RNG streams, not a single seed), **several cells along the asymptotic path** of the theorem
(cells over which the rate $r_n$ falls, or a fixed ratio for a proportional limit), a
**replication count set by the MCSE** of each metric, **honest stress tests** with
least-favorable DGPs matched to the theorem, **inference diagnostics beyond the rate**,
**figures that show Monte Carlo uncertainty**, **methods compared on the same replicates**,
and **failures logged and reported** per cell. The steps below say how.

Standards: Morris, White & Crowther (2019, *Stat in Medicine*); Koehler, Brown & Haneuse (2009, *Am.
Stat.*); JASA Reproducibility Editorial (2024).

---

## The Claim Evidence Ledger (the spine)

Everything this skill does is one object: a ledger mapping each theoretical claim to
the evidence that does or does not support it. AUDIT mode and DESIGN mode are two entry
routes into the same ledger — AUDIT populates it from experiments that already exist,
DESIGN populates it as `PLANNED` and then runs them — and Step 5 reads it. There is one
vocabulary, used everywhere in this skill.

Each claim carries a **priority**: `PRIMARY` (the paper is built on it), `SECONDARY`
(supporting), `PERIPHERAL` (decorative). Audit severity is a function of priority and
state, not of state alone.

Each claim terminates in exactly one **state**:

| State | Meaning |
|---|---|
| `PLANNED` | an experiment is designed for this claim but has not been run (DESIGN mode only) |
| `YES[strong]` | an experiment exists and is adequate on every dimension; the claim is genuinely verified |
| `YES[weak]` | adequate by a minimum margin; supported but easily attacked by a referee |
| `PARTIAL[codes]` | an experiment exists but fails on one or more dimensions; the codes say which |
| `NO` | no experiment addresses this claim |
| `CONTRADICTED[code]` | the result conflicts with the prediction — a red flag, follow the CONTRADICTED protocol |
| `HYPOTHESIS-ONLY` | simulation suggests a theory improvement that is not yet proved; it stays a hypothesis until it is (Step 5) |

**Two axes, not one.** *Coverage* asks whether any experiment aims at the claim.
*Evidentiary strength* asks whether that experiment can actually identify the claim at
top-journal standards. Coverage without strength is the most common failure, so a claim
covered by an inadequate experiment is `PARTIAL[...]`, never `YES`.

Reason codes for `PARTIAL` / `CONTRADICTED` (multiple allowed, e.g.
`PARTIAL[grid,precision]`):

| Code | Failure |
|---|---|
| `path` | the grid does not follow the theorem's asymptotic path, or cannot tell the claimed rate from its rivals (e.g. $s\log d/n$ is held fixed while a rate in $s\log d/n$ is claimed) |
| `metric` | the measured quantity is not what the theorem bounds |
| `precision` | too few replications; MCSE too large to identify the claim |
| `grid` | too few cells (three sample sizes fit a slope but do not show whether it is stable) |
| `comparator` | the required baseline is missing or wrong |
| `reporting` | the numbers or figure do not permit verification |
| `stress-coverage` | a robustness claim tested against only one violation type |
| `identification-mismatch` | the setup cannot identify the claim (a single-$\theta$ test for a uniform-over-$\Theta$ claim) |
| `term` | the theorem states a multi-term bound, and the evidence reaches only trend or envelope level; the individual terms are not isolated or matched (Step 1C′) |
| `constant` | the theorem states an explicit constant that is never checked, or is checked and violated |

**Match level** (bound, rate, and interval-formula claims only). A bound claim carries a
**required level** set by what the theorem states, and a **reached level** set by the
evidence. Neither is a ledger state; both are columns on the claim's row. A limit alone, such as asymptotic
coverage or normality, has no level (`n/a`): the tolerance fixed in advance decides (Step A2.5).

| Theorem states | Required level |
|---|---|
| $O_P(\cdot)$ or $\Theta(\cdot)$ rate with implicit constants | `T` (trend) |
| a single explicit inequality $L\le C\,r_n$ with an explicit constant | `E` (envelope: the inequality holds, with tightness reported) |
| an explicit multi-term bound $L\le T_1+\dots+T_K$ (or a max), an exact identity, or an explicit interval / variance formula | `TL` (term-level) |

Reached below required is `PARTIAL[term]` (terms not isolated or matched) or
`PARTIAL[constant]` (explicit constant never checked); where even the trend is not shown, the codes
of the experiment say why (`metric`, `path`, `grid`, `precision`). Priority changes the severity of
the gap, never the state: no `YES[*]` is reachable while the required level is unmet. A
violated explicit inequality is `CONTRADICTED[constant]` or `CONTRADICTED[term]` only when
a violation is *shown* (without a tolerance, Step A2.5) and after the CONTRADICTED protocol; failing to certify the inequality at low precision is `PARTIAL[precision]`.
Protocol and diagnostics: `../stat-shared-references/term-level-bound-verification.md`.

Every bound claim adds these fields to its ledger row. A rate with implicit constants has both levels too
(required: `T`); only the terms and explicit constants that its theorem does not state are `n/a`:
`required_level | reached_level | terms (matched / upper-bound only / constant only estimated / not isolated / not matched) | constants (explicit checked at k cells / not checked; implicit estimated C_k ± CI)`.

**Severity.** `PRIMARY` + (`NO` or `CONTRADICTED[*]`) is CRITICAL. `SECONDARY` + `PARTIAL[reporting]`,
and any gap of a `PERIPHERAL` claim short of `CONTRADICTED[*]`, is MINOR. Everything else is MAJOR,
ordered by how much the paper's central story leans on the claim.

**Terminal rule.** A ledger with any `PRIMARY` claim left at `NO`, `CONTRADICTED[*]`, or
`PLANNED` is not a finished simulation study, whichever mode produced it.

---

## Adequacy Dimensions (both modes)

A simulation is adequate when it holds on every dimension that applies: the first four always, reuse
legitimacy when existing runs are reused, and bound fidelity when the claim is a bound. AUDIT scores existing
experiments against them; DESIGN builds experiments to satisfy them. The contract is the same for both.

| Dimension | Pass condition | Failure maps to |
|---|---|---|
| **Truth source** | the truth ($\theta^*$, $f^*$, estimand) is the quantity the theorem targets, and its own error is far below the metric's MCSE | `metric` |
| **Selection discipline** | every cell, method, regime, and DGP that was run is reported, or its omission is explained | `reporting` |
| **Tuning protocol** | tuning is described and reproducible, and any claimed advantage holds under data-driven tuning, not only oracle tuning | `comparator` |
| **Computational adequacy** | any practicality claim is backed by runtime, memory, failure rate, and scaling against the baseline | `reporting` |
| **Reuse legitimacy** | reusing or extending an existing run requires its source code, recorded RNG streams, replicate-level outputs, paired sharing, logged failures, the correct truth, and one tuning rule within a cell. Without the code or the RNG records, the baseline is rerun under STRICT reproducibility (Step 2) before anything is added to it | rerun required |
| **Bound fidelity** (conditional) | applies only to bound, rate and interval-formula claims: the evidence reaches the *required* match level (`T` for implicit constants, `E` for a single explicit inequality, `TL` for an explicit multi-term bound or formula), every term was exercised and isolated, and every explicit constant was checked | `term`, `constant` |

**DESIGN**: a planned experiment is finished when it states its position on the four design dimensions and, for a
bound claim, its required level (`T` for implicit constants) and how the run can reach it. Design against the reason
codes, not merely toward "an experiment exists".

**AUDIT**: a claim cannot reach `YES[*]` while any applicable dimension fails. The
failing dimension supplies the reason code.

---

## Step 0: Ingest Theory + Existing Code

### 0A: Locate inputs

Parse `$ARGUMENTS`:
- A `.tex` file → read paper, extract theoretical statements
- A paper directory → read paper.tex + any existing simulation code
- A directory with `theorems/` or `claims/` → read those

`papers/<paper-name>/` below is the paper's own folder; for a paper kept elsewhere, the folder of its main file.

### 0B: Extract simulation-relevant items from theory

Build the **Theory-to-Simulation Mapping Table**:

```markdown
| Theory ID | Statement | Quantities to verify | Assumptions to stress |
|-----------|-----------|---------------------|----------------------|
| Thm 1 | √n-consistency under A1-A3 | 50%, 90%, 99% quantiles of √n‖θ̂ − θ*‖; bias and MSE besides | break A1: i.i.d., A3: tail |
| Thm 2 | Asymptotic normality | coverage of 95% CI | sample size threshold |
| Thm 3 | Rate O(n^{-2/(2+d)}) | growth of error / n^{-2/(2+d)} | d growth, smoothness |
| Cor 1 | Uniform over Θ | sup-norm error vs θ | hardest θ in Θ |
```

### 0C: Detect framework axes (from theory-sharpen if available)

Use the 3-axis classification (Data / Framework / Regime) to tailor simulation:
- **i.i.d. + parametric + classical** → standard n→∞ MC with fixed d
- **mixing TS + semiparametric** → autoregressive DGP, blocked replications
- **i.i.d. + nonparametric + classical** → curves at multiple n, smoothness parameter sweep
- **i.i.d. + parametric + high-d** → vary n and d jointly, sparsity regimes
- **online/sequential** → cumulative regret, anytime guarantees

### 0D: Mode detection — DESIGN vs AUDIT

The skill operates in two modes depending on what already exists in the paper:

| Mode | Trigger | What this skill does |
|------|---------|---------------------|
| **DESIGN** | Paper has theorems but no simulation section, OR user explicitly requests new sims | Steps 1 to 6 below: design plan → code → run → figures → reconcile → section of the paper |
| **AUDIT** | Paper has BOTH theorems AND an existing simulation section | Steps A0 to A5 below: parse existing sims → assess adequacy → identify gaps → propose targeted improvements |
| **HYBRID** | Existing sims partially cover theory; user wants gap-filling | Run AUDIT first to identify gaps; then DESIGN mode for only the missing experiments |

**Detection**: look for a section on simulations, Monte Carlo, or numerical or empirical studies, and for
figures and tables that report bias, SE, MSE, coverage or replications. If there is one, the mode is AUDIT
or HYBRID.

**Ask the user to confirm the mode** before proceeding; the default is AUDIT when there is such a section.

---

## AUDIT MODE — Assess existing simulation results

When the paper already has simulation experiments, evaluate them BEFORE designing
new ones. This is the standard situation during paper revision or peer review. The
steps, standards and rules are here; the tables to fill, with sample rows, are in
`references/audit-mode.md`. Files go to `papers/<paper-name>/simulation_audit/`.

| Step | Work | File |
|---|---|---|
| **A0** Inventory | every experiment with its section: DGP and parameters, sample sizes, whatever else varies, methods, metrics, B, figures and tables, and what the paper concludes from them | `EXISTING_SIMS.md` |
| **A1** Map to claims | rank every claim first (PRIMARY / SECONDARY / PERIPHERAL), then fill one ledger row per claim. Coverage and strength are scored apart: an experiment can exist and still fail to identify the claim | `COVERAGE_MATRIX.md` |
| **A2** Score each experiment | against the standards below, then on every applicable adequacy dimension | `ADEQUACY_AUDIT.md` |
| **A2.5** Triage | required for every claim tagged `CONTRADICTED` | `CONTRADICTED_<claim_id>.md` |
| **A3** Gaps | claims without evidence; experiments with adequacy problems; reporting and discipline; selection risks; tuning gaps; computational gaps | `GAP_ANALYSIS.md` |
| **A4** Plan | the least work that closes the gaps, not a redesign | `IMPROVEMENT_PLAN.md` |
| **A5** Cross-audit | by Codex; the file is the discussion log, with every finding and its answer. If Codex cannot be reached, it says `NOT_RUN` and why | `codex_audit.md` |

### Step A2: Score every experiment

**Standards.** The asymptotic path is declared, and the grid can tell the claimed rate
from its rivals. The loss is the one the theorem bounds. A rate claim has at least six
cells along the path. MCSE is reported, methods share replicates, failure rates are
reported, and the comparator is adequate. For a claim with explicit terms or constants
the match level reached is the one required (T / E / TL): each term is isolated and
exercised, every explicit constant is checked, and per-cell values and MCSE are given,
so that the terms can be recomputed. For tables printed as `p (SE)`, `stat_consistency.py`
has a check of the standard errors (`references/audit-mode.md`, A2).

**Adequacy dimensions.** Take a position on the four general ones, on reuse legitimacy
where runs are reused, and on bound fidelity for bound claims. A dimension failure maps
to its reason code and caps the claim at `PARTIAL[...]`; a claim reaches `YES[*]` only
when every applicable dimension passes. Three failures get their own flag in the gap
analysis because they routinely sink a submission on their own:

- `SELECTION_RISK` — evidence of selective reporting (omitted cells, methods, regimes,
  DGPs, or failures; a single illustrative seed).
- `TUNING_GAP` — a method advantage shown only under oracle tuning, with no
  data-driven version.
- `COMP_GAP` — a paper marketing practicality ("fast", "scalable", "works for large
  $n$") without runtime, memory, failure-rate, and scaling diagnostics.

Signal-by-signal forensic tables (what to look for, and what each finding implies):
`../stat-shared-references/simulation-adequacy-audit.md`.

### Step A2.5: CONTRADICTED protocol (required when a claim is tagged CONTRADICTED)

When a simulation conflicts with the theoretical prediction, work through these checks in
order; how to carry out each one is in `references/audit-mode.md`. A conflict that
disappears at a step has the cause named there and is no failure of the theorem.

| Step | Check | If it is the cause |
|---|---|---|
| 1 Replication | rerun the cell with its saved seed: do the reported numbers reproduce? | reporting or archival error: correct it |
| 2 Metric | is the measured quantity the one the theorem bounds? | mistaken comparison: compute the right quantity |
| 3 DGP | does the DGP satisfy the assumptions, and does the grid follow the asymptotic path? | assumption violated in the simulation: rerun under a correct DGP |
| 4 Computation | nonconvergence, tolerances, tuning, failures dropped from the averages | implementation bug: fix and rerun |
| 5 Precision, for a rate, a limit or an approximation | the 95% interval for (empirical − theoretical) against the tolerance fixed in advance | inside: no contradiction on this grid. Across its edge: `PARTIAL[precision]`. Entirely outside: go on |
| 5 Precision, for an explicit inequality | write it as $D\le 0$: a bound from above gives $D$ = quantity − bound, a guarantee from below such as coverage ≥ 0.95 gives $D$ = 0.95 − coverage. Compare the simultaneous one-sided limits of $D$ with 0: such a claim has no tolerance | upper limit of $D$ at or below 0: no contradiction at this cell. 0 between the limits: `PARTIAL[precision]`. Lower limit above 0, also in new runs of these cells (`../stat-shared-references/term-level-bound-verification.md`, Section 1): a violation is shown, however small. Go on |
| 6 Localization | all cells or some; small $n$ only, and shrinking as $n$ grows; off the assumptions only | off the assumptions: a robustness limit. Shrinking: a finite-sample regime of an asymptotic claim, `/proof-repair` for a finite-sample theorem. An explicit inequality claims every admissible $n$, so one admissible cell with a shown violation goes on, also when it shrinks |
| 7 What survives | for an explicit finite-sample inequality, a shown violation: the claim fails for this design and $n$. For an asymptotic claim, a discrepancy that this grid does not resolve: only an analytic argument shows that the claim is false | either way `/proofcheck` on the proof, `/theory-sharpen` on the claim, and tell the user: it needs the author's response |

Where a tolerance applies, whether the interval covers 0 decides nothing. A larger B is fixed once,
from the MCSE the decision needs, or comes from a sequential rule with valid error control.
Adding runs until the interval gives the wanted answer invalidates the interval.

### Steps A3 to A5: Gaps, plan, cross-audit

The plan has four parts: new experiments for critical claims; extensions of existing
experiments; reporting and discipline fixes that need no run; what can be reused and what
must be rerun (reuse legitimacy). Then Codex checks the audit under
`../stat-shared-references/codex-protocol.md`, with the prompt in
`../stat-shared-references/examples/simulation-codex-review-prompts.md`. It receives the theorems, the
simulation section and the audit itself (coverage matrix, adequacy audit, gap analysis, plan), and is asked
whether any `YES[*]` is only `PARTIAL[...]` and which gap was missed: the failure mode here is an audit
that is too generous to the paper. Reconcile findings explicitly (ACCEPT / PUSH BACK / REQUEST
CLARIFICATION with reasoning); a Codex objection is not automatically correct. Record the exchange, and
never downgrade or upgrade a ledger state silently to match Codex.

---

## Step 1: Design the Simulation Plan (ADEMP-style, claim-based)

Write `papers/<paper-name>/simulation/SIMULATION_PLAN.md`.

**This is the DESIGN entry route into the Claim Evidence Ledger.** Open a ledger row
for every claim before designing anything, each starting at `PLANNED`, with its
priority set. The design target for a row is the evidence that would move it to
`YES[strong]` — not merely to "an experiment exists", which is what produces
`PARTIAL[...]` rows in audits of other people's papers. Design against the reason
codes: pick the grid that defeats `[grid]`, the metric that defeats `[metric]`, the
replication count that defeats `[precision]`.

**Design by CLAIM, not by theorem.** A single theorem typically implies multiple
empirical claims (rate, limiting distribution, variance consistency, tuning
sensitivity, failure behavior). Each gets its own block. Follow the ADEMP framework
(Morris, White & Crowther 2019):

- **A**ims (which specific empirical claim is being tested)
- **D**ata-generating mechanisms (DGP, with explicit asymptotic path)
- **E**stimands (the quantity the theorem is about, and how its true value is obtained)
- **M**ethods (the estimators or tests compared, including baselines)
- **P**erformance measures (metrics, their MCSE formulas and target precision, summary plots)

### 1A: For each CLAIM, design a verification experiment

```markdown
## Experiment E{k} — Verify {claim} ({theorem ref})

### Aim: the theoretical prediction
[the exact quantity the theorem bounds, with its rate and the assumptions in force]

### Asymptotic path
[what falls and what is held, per arm, e.g. r_n = sqrt(s log d / n) falling through n, d and s in
turn; which rival rates the grid can rule out]

### Bound anatomy (required when the theorem states explicit terms or constants)
[sum vs max; one row per term: formula in (n,d,s,…), explicit or implicit constant,
mechanism, isolating device, measured proxy, attainable or upper-bound only; the
regimes where each term dominates and the predicted crossovers. Template and devices:
`../stat-shared-references/term-level-bound-verification.md` §2–3. Required match level: E for a single explicit inequality, TL for an explicit multi-term bound or formula.]

### Data-generating mechanism and estimand
[generating mechanism with explicit parameters, why it is the right difficulty, and the true value]

### Methods
[proposed estimator + the baselines a referee will expect, run on paired replicates]

### Performance measures and MCSE
[the measured quantity, matched to what the theorem bounds; MCSE formula per metric;
target precision that makes the claim identifiable]

### Grid and replication count
[>= 6 values of r_n for a rate claim; B chosen from the target MCSE, not a round number]

### Adequacy dimensions (all four design dimensions plus bound fidelity required; a design missing any is unfinished)
- Truth source: [how theta*/f*/the estimand is defined, and why its own error is far
  below the metric's MCSE]
- Selection discipline: [what will be reported — every cell, method, and regime run,
  including the unflattering ones; state up front that nothing is reported selectively]
- Tuning protocol: [how tuning is chosen, and the data-driven version that must
  accompany any oracle-tuned comparison]
- Computational adequacy: [runtime, memory, failure rate, scaling vs baseline — required
  whenever the paper claims practicality]
- Bound fidelity: [required match level T / E / TL from what the theorem states, the
  isolating device for each term, and which explicit constants will be checked at which cells;
  terms and constants are n/a where the theorem states none, as in an O_P rate at level T]

### Ledger row
Claim {id} — priority {PRIMARY/SECONDARY/PERIPHERAL} — state PLANNED
```

A filled example: `../stat-shared-references/examples/simulation-design-example.md`.

### 1B: Stress tests — two-layer design (diagnostic + robustness-claim)

A stress test serves one of two distinct purposes:

**Layer 1: Diagnostic (one-at-a-time)**.
For each assumption that is theoretically critical, violate ONLY that assumption.
This isolates which assumption matters — a referee needs this to attribute failure.

**Layer 2: Robustness-claim (factorial / crossed stress)**.
If the paper *claims* robustness to multiple violations simultaneously
(e.g., heavy tails AND weak signal, misspecification AND dependence), one-at-a-time
is NOT sufficient. A method can survive each violation alone yet fail when they
co-occur. Run a targeted crossed design — usually a 2×2 or 2×3 factorial of the
critical-pair violations, not a full factorial.

**Choosing stressors.** Match each one to an assumption of your theorem, and add a
least-favorable DGP for it. A generic stressor often misses the assumption: t₃ errors
still have a finite variance, and AR(1) dependence is short memory. State the prediction
for each stress. Where the theorem does not cover the case there is none, and a failure
is evidence against dropping the assumption, not a counterexample. Menu with the usual
mismatches, and a worked set: `references/stress-tests.md`.

### 1C: Rate verification protocol

The design depends on what the theorem claims. One design per kind of claim (exact rate, upper bound,
moment bound, proportional limit, local alternatives, tuning trade-off, nuisance rate), the check of a
grid before it is run, a worked grid, and the fit: `../stat-shared-references/rate-verification-designs.md`.

**Step 1: State the claim and the loss.** Do not run anything before both are written down.

| Theorem claims | Compute | Expect |
|---|---|---|
| exact rate: the error is of order $r_n$ from above and below | the stated loss and its own rate $q_n$: $r_n$, or $r_n^2$ for a squared loss | loss$/q_n$ varies by no more than a factor fixed in advance (it settles only if a limit is claimed); slope 1 on $\log q_n$ if it is constant |
| `‖θ̂ − θ*‖ = O_P(r_n)` | quantiles of error$/r_n$: 50%, 90%, 99% | no quantile grows; a falling ratio also agrees |
| `E‖θ̂ − θ*‖² = O(r_n²)` | MSE$/r_n^2$ | the ratio does not grow |
| `P(error > C r_n) ≤ δ` with explicit C | exceedance rate per cell | at most δ (level E, Step 1C′) |
| an exact value $R_n$ of the risk at every $n$ | the mean of the stated loss over $R_n$, per cell (MSE$/R_n$ for a squared loss only); where $R_n=0$, that mean over a loss fixed in advance | the two-sided interval inside the tolerance around 1, or around 0 where $R_n=0$, and no departure shown at any $n$ or on average; its terms by Step 1C′ |

RMSE does not test an $O_P$ claim: $O_P$ puts no bound on moments, so the RMSE can diverge while the
claim holds. An upper bound alone never predicts a two-sided slope.

**Step 2: Let $r_n$ fall, and vary every quantity in it.** Holding $s\log d/n$ fixed holds the bound
fixed: a slope on $\log r_n$ cannot be estimated, and no power of $r_n$ can be told from another, since $r_n$,
$r_n^{1/2}$ and $r_n^2$ all predict a constant error. Fix a ratio when the theorem is about a proportional limit such as
$d/n\to\gamma$. With $n$ alone varying, $s\log d/n$ and $d/n$ look the same, so $d$ and $s$ get their own arms.

**Step 3: Check the grid before running it.** Tabulate the predicted error per cell under the claimed
rate and under the rates a referee would name. If two predictions differ by less than the Monte Carlo
error, the grid cannot decide between them: change it. Use at least six distinct values of $r_n$, with B from
the MCSE target (Step 1D).

**Step 4: Fit on the log scale.** Regress log loss on $\log q_n$ with weights $1/\mathrm{se}^2$, where se is the
standard error of the *log* loss, about MCSE/loss. (Weights from the raw MCSE let the largest $n$
dominate.) Report the slope with its 95% interval, the local slopes between neighbouring cells, and
loss$/q_n$ with its Monte Carlo interval.

**Step 5: Decide, with a tolerance fixed before running.**

- Exact rate: loss$/q_n$ varies over the grid by no more than a factor $G$ that the rival rates of Step 3
  would exceed. The slope is a diagnostic. A claimed limit also needs the ratio to settle at it.
- Upper bound: the upper confidence limit for the growth of each quantile (or of MSE$/r_n^2$) is within the
  tolerance, stated as a growth factor over the arm (its slope depends on the coordinate). Where the log line
  does not fit, the largest rise between two cells is compared with that factor. A falling ratio is no
  failure, and a sharper rate is at most `HYPOTHESIS-ONLY`.
- An interval that contains the value but is wider than the tolerance cannot decide:
  `PARTIAL[precision]`, never a pass. A ratio that grows beyond the tolerance goes to Step A2.5.

These criteria reach match level **T** (trend) only. When the theorem states a bound with explicit
terms or constants, they are not sufficient: continue to Step 1C′.

### 1C′: Term-level bound verification (REQUIRED when the theorem states an explicit multi-term bound, an exact identity or an explicit interval / variance formula; a single explicit inequality needs level E)

A slope can pass while a term has the wrong dependence on $d$, the bias term is
mis-specified, or an explicit constant is violated. For a bound
$\mathrm{LHS}\le T_1+\dots+T_K$, the simulation must answer for each term.

1. **Write the bound anatomy first** (Step 1A template): terms, constants (explicit or
   implicit), mechanism, isolating device, measured proxy, attainable or upper-bound only,
   and the regimes where each term dominates. No simulation is launched before this.
2. **Isolate each term** with at least one device: component decomposition using the known
   truth (the proof's own split of the error), regime isolation with a stated dominance
   ratio, switch-off design, a multivariate exponent fit on a factorial grid, or crossover
   location.
3. **Run the mechanical checks** with `../stat-shared-references/scripts/bound_terms_check.py`
   (verify `--selftest` first): envelope with tightness ratio, RHS and LHS reconciliation
   (the listed terms really are the bound, and the measured components really sum to the
   LHS), each explicit term's own inequality at every cell without a tolerance, per-term ratio to the analytic value
   (level and drift), exponent vector, exercised and isolated shares, and for a probability bound the
   exceedance with Clopper–Pearson limits. Declare the dependence of a term on every path variable, and an MCSE
   of 0 only for a value that is computed: replicates that all agree do not show that there is no error. An
   inequality is compared with the bound itself. Ratios, exponents and reconciliations use a tolerance
   band fixed in advance: a pass needs the whole interval inside it, a fail needs it entirely outside, and
   anything between is `WARN` for precision. Its output feeds the ledger lines and a mechanical
   `match_level` check; it never assigns a state. It tests upper bounds. An exact identity, an interval and a
   variance formula also need §4.6 of the protocol: a split that is exact, no difference shown in either
   direction, and differences on a fixed scale where a summand is negative or a stated value is 0.
4. **Read the results by match level.** `E` (the inequality holds) with ratio far below 1
   supports validity and says nothing about the terms. An unexercised term (below the
   `min_share` everywhere) was not tested, whatever the plots show. A term no admissible DGP
   attains is recorded `upper-bound only`; a persistent gap there is a sharpness hypothesis
   and enters the ledger as `HYPOTHESIS-ONLY` (Step 5).
5. **Implicit constants are estimated, not verified.** Report the grid-centre ratio of the term
   with its interval, check it is stable across path variables and DGP families, and label it
   as an estimate. A bound that contains one has ceiling `T`.
6. **A violated explicit inequality is not yet a failed theorem, and an uncertified one is
   not a violation.** Only a shown violation (lower limit of $D$ above 0, Step A2.5)
   can lead to `CONTRADICTED[term|constant]`, and only after the CONTRADICTED protocol
   (Step A2.5). Low precision is `PARTIAL[precision]`. Test thresholds at the condition exactly as stated, since
   `c > m` and `c ≥ m` are different claims.
7. **Codex gate.** The anatomy table, the isolating device for each term, and every
   `CONTRADICTED[term|constant]` go to Codex at medium before the verdict is written
   (Step 4F, `codex-protocol.md`).

Full protocol, diagnostics, and pitfalls: `../stat-shared-references/term-level-bound-verification.md`.

### 1D: Inference diagnostics (REQUIRED for any paper with CIs/tests)

Coverage ALONE is not enough for a top-stat-journal inference paper. A referee
will demand at minimum:

| Diagnostic | Why | How |
|-----------|-----|-----|
| **Empirical coverage** | Direct check of 1−α claim | Fraction of CIs containing θ*; Wilson or Jeffreys CI on the coverage itself |
| **Empirical size** | Validity of tests under null | Reject rate at level α under H₀; for a composite null at several nuisance values, since size is the supremum over the null |
| **Local power** | Detection ability under H₁ | Reject rate at θ* + h_n/√n for h_n ∈ grid |
| **Interval length** | Efficiency of CI procedure | Mean / median CI width and its MCSE |
| **EmpSE vs ModSE** | SE calibration | EmpSE = empirical SD of θ̂; ModSE = root mean of the estimated variances, √(mean V̂); ratio should be ≈ 1 |
| **Bias-eliminated coverage** | Disentangle SE error from bias | Share of the *original* intervals that contain the mean estimate θ̄ instead of θ* (Morris et al. 2019); nominal here but low for θ* suggests that bias contributes. Compare the two with their Monte Carlo error. Shifting every interval to θ̄ gives no coverage |

**B from MCSE target, NOT from a fixed threshold**:
- Choose target MCSE per metric (e.g., MCSE ≤ 0.005 for coverage near 0.95 → B ≥ 1900)
- Take the final B from an independent pilot or a conservative calculation. If stopping depends on the results (the estimated MCSE is one), use an interval that is valid for that rule. Near 0 or 1 use binomial limits: the plug-in MCSE can be 0 there
- Document each metric's chosen target MCSE in the plan

On intervals for a proportion: Brown, Cai & DasGupta (2001, *Statistical Science*).

### 1D′: Metric-specific MCSE formulas (DO NOT use `sd/√B` for everything)

| Metric | MCSE formula |
|--------|-------------|
| Mean of per-rep scalar | `sd / √B` |
| Coverage / rejection rate | `√(p̂(1−p̂)/B)`: independent replications, one probability, and B not chosen by the outcomes |
| RMSE | Delta method, `MCSE(MSE) / (2 RMSE)`, or jackknife |
| Relative efficiency (ratio of MSEs) | Delta method or paired bootstrap |
| Median / quantile | Bootstrap or an order-statistic interval; only the latter for a discrete loss or one with an atom at zero. Not the delete-one jackknife, which is inconsistent for quantiles |
| Fitted slope of log loss on $\log q_n$ | Weighted regression with the standard errors of the *log* loss, MCSE/loss |
| Paired loss difference | `sd_diff / √B_pair`: SD and number of the usable pairs (1E) |

For a coverage or a size, give the Wilson (or Jeffreys) interval. At level 0.05, B = 1000 leaves
an MCSE of about 0.0069.

### 1E: Method comparison — REQUIRED to be paired across replicates

Always include ≥1 of:
- Competing method from the literature (e.g., MLE vs proposed estimator)
- Oracle (knows nuisance) — a reference point. It need not have the smaller loss: with an
  estimated propensity score, an estimator can be more efficient than with the true one
- Naive baseline (e.g., empirical mean)

**Paired-replicate rule (NOT optional)**: all methods compared in a cell must
evaluate on the SAME replicate datasets (same RNG stream per replicate). In a cell the
difference between methods A and B is the mean over replicates of loss(A) − loss(B), and
its MCSE is the standard deviation of these paired differences divided by √B_pair, where B_pair
counts the replicates in which both methods gave a result. That comparison is conditional on both
succeeding: report B, B_pair and the failures of each method beside it. If a failure has a loss fixed in
advance, it counts with that loss and the denominator is B. Report paired differences with MCSE, not just
per-method means, and keep the loss of every replicate: averages do not give the paired error.

### 1F: Conditional diagnostics — REQUIRED when the corresponding claim exists

| If the paper claims... | You MUST run this experiment |
|---------------------|------------------------------|
| Method requires tuning (λ, h, K, ...) | Compare **oracle tuning** (knows ground truth) vs **data-driven tuning** (CV, BIC, plug-in). Report the gap. A theorem about fixed values is checked at fixed values and needs no such run. |
| Method uses CV / sample splitting / random init | Report **variability over tuning randomness** with multiple seeds at the tuning layer |
| Method has computational advantage / scalability | Report **runtime and peak memory** along the asymptotic path; not just metric values |
| Method has theoretical robustness to misspecification | Layer-2 factorial stress (multiple violations co-occurring) |
| Inference is asymptotic | Report **size + local power + interval length + EmpSE/ModSE ratio** (already required in 1D) |

Each is mandatory once its trigger exists: referees will ask for it.

### 1G: Anti-cherry-picking discipline (preregister the headline)

Before running, preregister:

| Item | Why |
|------|-----|
| **Primary cells**: which cells are headline results | Prevents picking favorable cells post-hoc |
| **Primary summaries**: which metric × cell × method combinations report in the abstract | One paper-level claim per primary summary |
| **Deviation threshold**: what counts as a "meaningful" deviation from theoretical prediction | A tolerance in the units of the metric (e.g. coverage within 1 point); choose B so that the MCSE is a small part of it. A threshold in MCSEs moves with B |
| **Anti-narration rule**: do NOT narrate one-off cell results as general conclusions | "in cell X" wording, not "in general" |

Record these in `SIMULATION_PLAN.md` BEFORE running anything. If the data later
contradict the predesignated headline, REPORT the contradiction — do not silently
swap the headline to a more flattering cell.

This is no multiplicity correction. It separates support for the method from cells found to support it.

---

## Step 2: Write the Simulation Code

Full operational detail — language choice, code structure, reproducibility tiers,
manifest-driven immutable cells, storage format, and edge cases — is in
`../stat-shared-references/simulation-execution-protocol.md`.

Hard gates for this step:

- **STRICT reproducibility is the default** for top-stat-journal work: hierarchical
  RNG streams (not a single global seed), the reproducibility tier declared
  explicitly, and every cell re-runnable in isolation.
- **Manifest-driven, immutable cells.** A cell's inputs are fixed once written; a
  changed design is a new cell, never an edited one. This is what makes partial
  reruns trustworthy.
- **Failure handling is required, not optional.** Nonconvergence, singular Hessians,
  and optimizer stalls are caught, logged per cell, and reported. A silently dropped
  failure is a referee magnet and biases every metric in that cell.
- **Paired replicates.** All methods run on the same synthetic data within a
  replicate, so comparisons are paired rather than independent.

## Step 3: Run + Collect Results

### 3A: Run order

1. **Pilots**: small B (50), small n grid, all experiments — catch coding bugs
2. **Baseline experiments**: full B for the main rate-verification figures
3. **Stress tests**: full B for the assumption-violation figures
4. **Sensitivity**: vary nuisance params (smoothness, signal strength, etc.)

### 3B: Result aggregation per cell

For each (n, d, DGP) cell, aggregate B replications into:
- mean, sd, median, IQR of the per-replicate values, and the metric itself
- the metric's own Monte Carlo standard error from 1D′ (sd / sqrt(B) only for a mean)
- a 95% Monte Carlo interval for the metric

Write aggregated to `results/aggregated.csv` for plotting.

### 3C: Reproducibility check

Re-run one experiment with the same seeds and compare it with the declared target: identical
numbers for a bitwise target, otherwise agreement within a numerical tolerance fixed in advance.
Document this in `README.md`.

---

## Step 4: Publication-Grade Figures

General figure conventions — no plot titles, short captions, legend
placement, colour-blind-safe palettes, redundant encoding, multi-panel labelling,
vector output, per-venue rules — are owned by `stat-figure-design.md` (writing repo;
resolves in the shared install). Follow it; do not restate it here.

Simulation-specific requirements this skill adds:

- **Monte Carlo uncertainty is mandatory (hard gate).** Every plotted point carries an MCSE bar or a
  band; where that is smaller than the symbol, the caption gives the largest MCSE instead. The MCSE of
  every cell stays in `results/`. What the paper has to print is in `stat-evidence-checks.md` (Step 6).
- **Theory reference lines.** Show the predicted rate slope (dashed black) and any
  nominal level such as 0.95 coverage (dashed grey), so the reader can see prediction
  against evidence in one glance.
- **Failed runs are reported** per cell, however few; above 5% in any cell they get their own display.

Figure choice follows the simulation claim:

| Claim | Display |
|---|---|
| Rate of convergence | Exact rate: log error vs $\log r_n$ with the claimed slope and MC bands, plus the normalized loss. Upper bound: quantiles of error$/r_n$ vs $n$ |
| Limiting distribution | QQ plot of the studentized pivot vs $N(0,1)$, plus density or ECDF |
| CI coverage | Empirical coverage vs $n$ with Wilson intervals and the nominal line; add interval length |
| Test size and power | Size vs $n$; power vs local alternative, referenced at nominal $\alpha$ |
| EmpSE vs ModSE calibration | Ratio or scatter against target ratio 1, one point per cell |
| Paired method comparison | Paired-difference plot with MC CIs (more informative than overlaid lines beyond three methods) |
| Two-parameter sweep | Heatmap on viridis/cividis, never jet |
| Failure rates | Bar or heatmap of nonconvergence per cell |

Runnable matplotlib template and the full convention detail:
`../stat-shared-references/examples/simulation-figure-template.md`.

## Step 4F: Codex Adversarial Review of Simulation Design

Follow `../stat-shared-references/codex-protocol.md`. Codex is an adversarial
reviewer to discuss with iteratively, not an oracle: every finding gets an explicit
ACCEPT / PUSH BACK / REQUEST CLARIFICATION with reasoning. This matters more here
than elsewhere, because reflexively accepting a Codex objection can trigger CPU-days
of needless reruns.

Two passes: **pre-run** on the plan, before the full runs of Step 3 (claim coverage, DGP difficulty,
n-grid range, replication count per metric, baseline choice, rate-identification protocol), and
**post-run** on the findings (does the evidence actually support each claim). If Codex cannot be
reached, the log says `NOT_RUN` and why. Pilots go on, and the full runs wait for the pass or for
the user's word to drop it. Step 6 does not wait for the post-run pass, and the report says that it is missing.

Emit `simulation/codex_discussion.md`: the record round by round and, for every finding, its severity, the
Codex position and the action taken.

**Hard rule:** when Codex flags a claim OVERCLAIMED or a result SUSPICIOUS, never
silently edit `RECONCILIATION.md` to match. Surface the disagreement to the user and
record both positions.

Prompt text and reconciliation-table shape:
`../stat-shared-references/examples/simulation-codex-review-prompts.md`.

## Step 5: Theory ↔ Simulation Reconciliation (HYPOTHESIS GENERATION ONLY)

**CRITICAL DISCIPLINE**: Simulation findings can SUGGEST hypotheses for theory
extension. They CANNOT validate theorem-weakening. A finite grid of DGPs is not
a proof; "method survived t_5" is NOT evidence that the sub-Gaussian assumption
can be dropped — the worst-case DGP may be elsewhere in the space.

Use simulation feedback to **generate hypotheses for analytic follow-up**, not
to declare theory upgrades. Every such finding enters the Claim Evidence Ledger as
`HYPOTHESIS-ONLY` and stays there until a proof lands — it is never promoted to
`YES[*]` by more simulation, however favourable.

| Simulation finding | Valid interpretation | INVALID interpretation |
|--------------------|---------------------|----------------------|
| Method works at t_5 too | "Worth investigating whether sub-G can be relaxed to bounded 4th moment" | "Sub-G can be relaxed" (overclaim — t_5 is only one point) |
| Slope sharper than predicted | "Suggests rate may be improvable; needs proof" | "Rate is improvable" |
| A term sits persistently below its stated upper value with the same exponent | "Suggests the constant of that term may be improvable; needs proof" | "The constant is improvable" (the DGPs tried may simply not attain the term) |
| Measured term ratio plateaus at 1 across the grid | "No term mismatch detected at these cells at this precision" | "The bound is sharp" |
| No coverage drop near boundary | "Theory's boundary caveat may be conservative" | "Boundary is fine" |
| Method fails at t_3 | "Evidence against an extension to t_3, at these n" | "The conclusion does not extend to t_3" (asymptotically this needs a counterexample); "The assumption is necessary" (a weaker one may also exclude t_3) |

Asymmetry: a failure outside an assumption, once Step A2.5 has ruled out the other causes, is evidence
against dropping it for these designs and sample sizes. That an asymptotic conclusion fails is a
hypothesis until there is an analytic counterexample. A violation of a finite-sample inequality is shown
for its own design and n. Absence of failure in a finite grid is no evidence for dropping an assumption.

To upgrade a "hypothesis" to a "theory revision claim", you must:
1. Expand the least-favorable search (more DGPs, adversarial directions, smaller h_n)
2. Identify what proof technique would handle the relaxation
3. Get the analytic follow-up done by `/proof-writer` or human

Without these, the finding stays `HYPOTHESIS-ONLY`.

Write `papers/<paper-name>/simulation/RECONCILIATION.md` with these parts (sample rows:
`references/reconciliation-template.md`):

1. **Verified predictions**: theorem, predicted, observed with its interval and the tolerance fixed in
   advance, and a status that says "supported on this grid", not "confirmed".
2. **Open hypotheses**, which are not theory revisions: finding, cells tested, and what is still needed
   before the theory may claim it.
3. **Findings that support keeping or strengthening an assumption**: finding, cells tested, and what this
   evidence supports.
4. **Recommendations and next steps**, each with the skill it goes to.

### How findings feed back into the pipeline (hypothesis vs evidence)

| Discovery type | Strength | Feed to | Action |
|---------------|---------|---------|--------|
| Slope is steeper than predicted at every cell along the path | HYPOTHESIS only | `/theory-sharpen` | Investigate sharper rate; do NOT claim until proof updated |
| The error divided by the rate grows beyond the tolerance | EVIDENCE of problem | Step A2.5, then `/proofcheck` | Rule out data, metric and precision first; then re-audit the proof |
| Assumption violated in finitely many cells, method still works | HYPOTHESIS only | `/theory-sharpen` | Investigate relaxation; expand stress search; analytic follow-up |
| Assumption violated, method FAILS | EVIDENCE against dropping it at these n, HYPOTHESIS for an asymptotic claim | Step A2.5, then `/proof-writer` | Look for an analytic counterexample; refine the assumption statement |
| Coverage degrades at small n | EVIDENCE for finite-sample regime | `/proof-repair` or `/theory-sharpen` | Add finite-sample theorem version |

A finding marked EVIDENCE can update the paper directly. A HYPOTHESIS needs a literature search and an
analytic follow-up first; until then the paper names it at most as an open question in the Discussion.

---

## Step 6: Write the Simulation Section for the Paper

Write `papers/<paper-name>/simulation/SIMULATION_SECTION.tex` for the user to drop in; the paper itself is not
edited. It follows the paper's argument, not the order of the plan, whose codes (E1, S2) stay in the plan.

- **What the main text holds.** The experiments that its claims lean on: as a rule the comparison
  with existing methods, the finite-sample behaviour of the inference, and what happens where an
  assumption fails. A subsection on the rate belongs there when the theorem gives an exact rate and the
  paper's argument uses it. Checks the argument does not lean on, often the rate of an upper bound,
  single terms and constants, and sensitivity, go to the supplement, with a sentence in the main text
  that says what they show.
- **Opening.** Say what the experiments are for, which results they examine, the number of
  replications with the Monte Carlo standard error it gives for the main metric, and point to the
  supplement for the implementation.
- **Subsections** under plain headings ("Estimation error", "Coverage", "Dependent errors"). Each one
  gives the design in prose (DGP, grid, baselines), what the theory predicts, what the figure or table
  shows with its uncertainty, and the reading. One or two displays each. The caption names content,
  panels, units and uncertainty; design and reading stand in the paragraph that cites the figure. The
  prose quotes a number only when the claim turns on it. A detail that the plan and the results do not
  record is marked `[AUTHOR: what is needed]`, not guessed.
- **What was run is reported**: failed runs, and the cells and methods where the proposed method does
  worse, with the reason if it is known.
- **Findings that suggest an extension of the theory** are open questions for the Discussion, written as a
  comment at the end of the file.
- **Implementation** (software, packages, seeds, computing) and the checks named above go to
  `SIMULATION_SUPPLEMENT.tex`. The supplement inputs it; a paper without a separate supplement inputs it
  after `\appendix`. References between a paper and its separate supplement follow
  `../stat-shared-references/reference-mode-protocol.md`.

What a referee asks of these displays (Monte Carlo error, paired differences, failed runs, validation
by goal): `../stat-shared-references/stat-evidence-checks.md` (writing repo; resolves in the shared
install).

---

## Quick Mode

For a single theorem's quick verification:

```
/theory-simulation papers/my-paper/ --thm "Theorem 1" --quick
```

Runs the check of that theorem only (Step 1C for a rate), B=200, fewer sample sizes, single figure. This is a
pilot: it finds coding errors and gross disagreement, and it never moves a claim beyond `PARTIAL[precision,grid]`.

---

## Output Summary

When complete, report to the user:

- how many experiments were run (verification, stress, sensitivity) and the total CPU time, or planned only;
- the final ledger state of every claim: how many of the N predictions are supported, how many
  discrepancies there are, and where they were traced (`RECONCILIATION.md`);
- how many hypotheses go to `/theory-sharpen` and to `/proof-writer`, and how many questions stay open;
- the files under `simulation/`: `SIMULATION_PLAN.md`, `RECONCILIATION.md`, `SIMULATION_SECTION.tex` and
  `SIMULATION_SUPPLEMENT.tex`, `src/`, `results/*.csv` (raw and aggregated), `figures/*.pdf`; after an audit,
  the files of the table in AUDIT MODE.

Then name the next steps: read `RECONCILIATION.md` for ideas on the theory, compile the paper with
`SIMULATION_SECTION.tex`, and see that every figure renders correctly at its final size.
