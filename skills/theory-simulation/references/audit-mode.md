# Audit Mode in Detail

For `theory-simulation` in AUDIT or HYBRID mode. The skill lists the steps, the standards and the rules that decide a
state. This file holds the tables to fill, with sample rows, and how to carry out each step. Everything is written
under `papers/<paper-name>/simulation_audit/`.

After the audit, if the user wants the plan carried out, the skill goes on in HYBRID mode: Steps 1 to 6 for the
experiments of `IMPROVEMENT_PLAN.md` only.

## A0: Inventory of the simulation section (`EXISTING_SIMS.md`)

| Item | What to record |
|------|---------------|
| **Experiments** | Each Experiment / Setting / Scenario name + section reference |
| **DGPs** | Data generating processes used (with stated parameters) |
| **Sample sizes** | n values; if multiple, the full grid |
| **Other parameters** | d, sparsity s, signal strength, smoothness — anything varied |
| **Methods** | Proposed method + all comparator baselines |
| **Metrics reported** | Bias, SE, RMSE, MSE, coverage, length, runtime, etc. |
| **B (replications)** | Stated number of Monte Carlo replications per cell |
| **Figures/tables** | What is shown and the caption claims |
| **Stated conclusions** | What the paper claims the simulations demonstrate |

## A1: Claims against evidence (`COVERAGE_MATRIX.md`)

Rank every theoretical claim first:

- **PRIMARY**: central result the paper is built on (main rate, asymptotic distribution, identification)
- **SECONDARY**: supporting result (consistency, conditions, auxiliary lemma)
- **PERIPHERAL**: decorative corollary not needed for the main story

Audit severity (CRITICAL, MAJOR, MINOR) follows from priority and state, by the rule in the skill. The same gap
weighs more on a PRIMARY claim than on a PERIPHERAL one.

Then fill one ledger row per claim, with the states and reason codes of the Claim Evidence Ledger in the skill. An
experiment can exist and still fail to identify the claim, which is why `PARTIAL[...]` carries reason codes. A filled
ledger and a filled audit of one experiment:
`../../stat-shared-references/examples/simulation-audit-example.md`.

## A2: Audit of one experiment (`ADEQUACY_AUDIT.md`)

```markdown
## Audit: Experiment {k} ({section ref}, "{name}")

### What the experiment does
[DGP with parameters; sample sizes; methods; metric; B; what is reported]

### Audit against standards
| Criterion | Status | Issue |
[asymptotic path declared; the grid can tell the claimed rate from its rivals; loss object
matches the theorem; >=6 cells along the path;
MCSE reported; paired replicates; failure rates reported; comparator adequate;
match level reached vs required (T / E / TL) for any claim with explicit terms or
constants: is each term isolated and exercised, was every explicit constant checked,
are per-cell values and MCSE reported so the terms can be recomputed]

### Ledger effect
Claim {id}: {typed state with reason codes}
```

For tables printed as `p (SE)`, the `mcse_blocks` check in
`../../stat-shared-references/scripts/stat_consistency.py` is available, and it is
model-conditional: confirm from the caption or code that the block is one experiment with one
replication count and a Wald binomial SE, and declare that in the spec. Only then does it flag
printed pairs incompatible with the shared R window (reason code `reporting`). Undeclared or
mixed blocks report the compatible R window and flag nothing. Before calling two differing
numbers inconsistent, rule out that they belong to different experiments.

Forensic tables for the adequacy dimensions, signal by signal (reuse A2.6, truth source A2.7, selection A2.8, tuning
A2.9, computation A2.10): `../../stat-shared-references/simulation-adequacy-audit.md`.

## A2.5: The CONTRADICTED protocol, step by step (`CONTRADICTED_<claim_id>.md`)

```
Step 1. Replication check
  - Rerun the exact cell with the saved seed (if available)
  - Verify the reported numbers reproduce
  - If they don't → reporting / archival error; correct and proceed

Step 2. Metric check
  - Verify the plotted/measured quantity matches the theorem's target
  - Theorem on ‖θ̂ − θ*‖? Paper measures MSE? Compute the correct quantity
  - If contradiction disappears → MISTAKEN COMPARISON, not theorem failure

Step 3. DGP check
  - Verify the DGP actually satisfies the theorem's assumptions
  - Verify the asymptotic path was implemented correctly
  - If contradiction disappears under correct DGP → ASSUMPTION VIOLATED IN SIM, not theorem failure

Step 4. Computation check
  - Inspect convergence failures, optimizer tolerances, numerical issues
  - Inspect tuning behavior (oracle vs data-driven)
  - Look for silent failures dropped from aggregation
  - If contradiction disappears under correct computation → IMPLEMENTATION BUG, not theorem failure

Step 5. MC precision check
  - A rate, a limit or an approximation: compute the MCSE of the contradicting quantity and the 95%
    interval for (empirical − theoretical), and compare the whole interval with the tolerance fixed in
    advance. Whether it covers 0 decides nothing:
    inside the tolerance → agreement on this grid, no contradiction
    entirely outside → the difference is material and not Monte Carlo noise; go on to Step 6
    overlapping its edge → INCONCLUSIVE at this B: neither a contradiction nor agreement
  - An explicit inequality: write it as D ≤ 0 first, or the rule below reads a guarantee backwards.
    A bound from above: D = quantity − bound. A guarantee from below: D = guaranteed value − quantity.
    Compare simultaneous one-sided limits of D (the level split over the cells) with 0. The theorem allows no
    tolerance, so the size of an excess does not matter:
    upper limit of D at or below 0 → certified at this cell, no contradiction
    lower limit of D above 0 → a violation is shown. If the limit rests on an estimated error, run these cells
    again, once, with new seeds and limits that suit the loss (term-level-bound-verification.md, Section 1).
    The new runs alone decide; when they show it too, go on to Step 6
    0 between the limits → INCONCLUSIVE at this B
    Example: the claim is E[L] ≤ 1 and the mean is 1.005 with MCSE 0.0005. D = 0.005, and the violation is
    shown, although a practical tolerance of 0.01 would cover it.
    Example: the claim is coverage ≥ 0.95 at every n and the coverage is 0.900 with MCSE 0.003. D = 0.05, and
    the violation is shown. For a probability take exact binomial limits.
  - An exact value at every n is two inequalities: a shown difference on either side goes on to Step 6
    (two-sided calculation: term-level-bound-verification.md, 4.6)

Step 6. Localization
  - Does the contradiction occur in ALL cells, or only specific regimes?
  - Off-assumption only? → robustness limit, not theorem failure
  - An asymptotic claim: small n only, and shrinking as n grows? → finite-sample effect. At all n tried,
    without shrinking? → go on to Step 7
  - A claim for every admissible n (an explicit inequality, an exact value): one admissible cell with a shown
    violation is enough, also when the excess shrinks as n grows → go on to Step 7

Step 7. Escalation routing
  - Implementation / reporting issue (Steps 1, 2, 3, 4) → fix and rerun
  - Inconclusive (Step 5) → PARTIAL[precision]; fix a larger B from the MCSE the decision needs and run
    it once, or use a sequential rule with valid error control. Adding runs until the interval gives the
    wanted answer invalidates the interval
  - Pre-asymptotic only, for an asymptotic claim (Step 6) → reframe as finite-sample regime; consult
    /proof-repair for FS theorem
  - Off-assumption only (Step 6) → reclassify as robustness failure, NOT theorem failure
  - Survives all 6 checks:
      an explicit finite-sample inequality → SHOWN VIOLATION for this design and n
      an asymptotic claim → UNRESOLVED DISCREPANCY on this grid. A limit or a rate says nothing about
        finitely many n; that the claim is false needs an analytic argument
    Either way:
      → trigger /proofcheck for proof audit
      → trigger /theory-sharpen for theory revisit
      → flag to user as a major issue requiring author response
```

Without this discipline, "contradicted" becomes a dramatic label with no rigor behind it.

## A3: Gap analysis (`GAP_ANALYSIS.md`)

**A3.1: Claims with NO experimental evidence** (most serious)
```markdown
| Claim | Why it matters | Required new experiment |
|-------|---------------|-----------------------|
| Theorem 3 rate n^{-2/(2+d)} | Main rate result | Design rate-verification along (n,d) grid; ≥6 cells |
| Cor 1 uniformity over Θ | Strengthens Thm 2 from pointwise to uniform | Sup-error experiment over a θ-grid |
| Computational scalability claim | Stated in abstract | Runtime/memory vs n |
```

**A3.2: Experiments with adequacy problems** (medium serious)
```markdown
| Existing experiment | Flaw | Fix |
|---------------------|------|-----|
| Exp 1 MSE vs n | 3 cells, no CI for the trend | Extend to 6-8 n values; report the growth of the normalized loss + 95% CI |
| Exp 1 figure | No MC uncertainty | Add MCSE error bars |
| Exp 2 coverage | Single n | Extend to 4-6 n values to show convergence to nominal |
| Exp 3 stress test | Only t_3 | Add t_5 (intermediate), AR(1) (dependence), misspec |
```

**A3.3: Reporting / discipline issues** (revision quality)
```markdown
| Issue | Where | Fix |
|-------|-------|-----|
| No B justification | Throughout | State MCSE target and how B was chosen |
| No paired comparison | Tables | Report paired loss differences method-vs-method |
| Design details missing | All figures | State DGP, n, B and the theoretical prediction in the text that cites the figure |
| No failure rates | All cells | Add failure-rate column |
| Missing baselines | Exp 1-2 | Add at least one published competitor + oracle |
| Single θ value | Exp 1-3 | Vary θ at least 3 values, or argue why one is representative |
```

**A3.4: Selection risks** (forensic table A2.8)
```markdown
| Signal | Evidence | Required action |
|--------|----------|----------------|
| SELECTION_RISK: omitted cells | Paper says "additional simulations available on request" | Force inclusion of all cells or explicit exclusion rationale |
| SELECTION_RISK: omitted DGPs | Stress menu has 1 entry | Expand stress menu per theorem-matched least-favorable design |
| SELECTION_RISK: omitted failures | No failure-rate column | Reanalyze raw outputs and report failure rates |
```

**A3.5: Tuning gaps** (forensic table A2.9)
```markdown
| Gap | Method | Required action |
|-----|--------|----------------|
| TUNING_GAP | Proposed method shown only under oracle λ | Add data-driven λ (CV) and report performance gap |
| TUNING_GAP | CV variability not reported | Add variability over CV folds / random init |
```

**A3.6: Computational gaps** (forensic table A2.10)
```markdown
| Gap | Where claimed | Required action |
|-----|---------------|----------------|
| COMP_GAP: no runtime | Abstract says "scalable" | Add runtime + memory vs n,d |
| COMP_GAP: no failure rate | Method uses iterative optimization | Add convergence statistics |
```

## A4: Targeted improvement plan (`IMPROVEMENT_PLAN.md`)

Based on the gap analysis, produce a **minimal targeted plan** — only what's needed
to close gaps, not a full redesign:

```markdown
# Targeted Improvement Plan

## Priority 1: Close critical claim-gaps (NEW experiments)
- E_new1: Verify Theorem 3 rate (six or more values of r_n = n^{-2/(2+d)}, one arm per d)
- E_new2: Computational scalability (runtime + peak memory vs n)
- E_new3: Uniformity over Θ for Corollary 1

## Priority 2: Extend / strengthen existing experiments
- Extend Exp 1 to n ∈ {50, 100, 200, 500, 1000, 2000, 5000} with MCSE bars
- Extend Exp 2 coverage to multiple n; add Wilson CIs
- Add t_5 and AR(1) to Exp 3 stress tests

## Priority 3: Reporting + discipline fixes (NO new runs needed)
- Recompute slope estimates with weighted regression + CI
- Rewrite captions to state content, panels, units and uncertainty; put design and reading in the text
- Add paired-difference reporting where possible
- Report B-selection rationale (target MCSE per metric)

## What CAN be reused from existing runs
- Exp 1 raw results: extend rather than rerun if seed/code recoverable
- Exp 2 raw results: extend coverage to new n
- Exp 3 raw results: reuse t_3 cell; add t_5 + AR(1) as new cells

## What MUST be rerun
- If existing code is lost / seeds not stored, baseline experiments must be redone
  with STRICT-tier reproducibility before extension
```

## A5: Codex cross-audit (`codex_audit.md`)

Prompt text: `../../stat-shared-references/examples/simulation-codex-review-prompts.md`. The dialogue follows
`../../stat-shared-references/codex-protocol.md`. Paste the four files of A1 to A4 into the prompt: the reviewer can
question only a verdict that it sees. The file is written in every case, with `NOT_RUN` and the reason when Codex
cannot be reached.
