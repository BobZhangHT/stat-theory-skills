# Report Templates (theory-sharpen Steps 6C and 7)

The required parts are in the skill; this file holds a worked specimen of one improvement and
the skeleton of the report. The specimen shows the shape: the paper, its numbering and its line ranges are
invented. What makes it an improvement and not a candidate is the part "Why it applies".

## Specimen: one improvement (6C)

```markdown
## Improvement I-1: Remove log factor in Theorem 3

### Current state
Theorem 3 claims sup E‖θ̂ − θ*‖₂ ≤ C√(d log n / n) for the M-estimator θ̂ over the ball ‖θ‖₂ ≤ R, where the
supremum is over ‖θ*‖₂ ≤ R, with R fixed and d ≤ n. The log n factor comes from a union bound over an ε-net in
the proof of Lemma D.4.

### Target state
sup E‖θ̂ − θ*‖₂ ≤ C√(d / n) over the same class, under the assumptions of Theorem 3. It matches, up to a
constant, the lower bound of Theorem 5: c√(d/n) for the same expected loss over the same ball, in the Gaussian
location model with unit variance, which satisfies A2 and A4.

### Technique
Replace ε-net + union bound (Lemma D.4, lines 842-867) with Dudley's entropy integral on shells
around θ*.

### Why it applies
- Increments: by A2, ‖ℓ_θ − ℓ_θ'‖_ψ2 ≤ L‖θ − θ'‖₂, so the centred loss process is sub-Gaussian.
- Entropy: a ball of radius δ in ℝ^d has log N(ε) ≤ d log(3δ/ε), and ∫₀^δ √(log N(ε)) dε ≤ Cδ√d. There
  is no log n in it: with probability at least 1 − 2exp(−u²) the supremum over the ball is at most
  CLδ(√d + u)/√n.
- Rate: the risk grows quadratically on the whole ball (A4), so the shells give
  P(‖θ̂ − θ*‖₂ > t√(d/n)) ≤ C exp(−ct²d) for t ≥ t₀. The constants depend on L, R and the constant of A4 only, and
  the integral of the tail bounds the expectation over the class.
- Comparison: both bounds are for E‖·‖₂, over the same ball, at the same noise scale. A rate in probability could
  not be set against a lower bound for the risk, because it leaves the expectation open.
Without these four the item is a candidate: the logarithm may belong to the quantity itself, as in the
maximum of n independent N(0,1) variables, which is of order √(log n).

### Which proof steps change
- Lemma D.4: replace entirely with chaining-based uniform bound
- Theorem 3 proof: update the line citing Lemma D.4's bound
- No other lemmas affected (D.4 is used only by Theorem 3)

### Literature support
| Reference | Venue (Tier) | Credibility | What it provides |
|-----------|-------------|-------------|------------------|
| van der Vaart & Wellner (1996), Weak Convergence, Ch. 2.2 | Springer (T1) | GOLD | Entropy integral for sub-Gaussian processes, in the ψ₂-norm, which gives the tail |
| van der Vaart & Wellner (1996), Theorem 3.2.5 | Springer (T1) | GOLD | The argument by shells (there for a rate in probability) |
| Wainwright (2019), High-Dimensional Statistics, Ch. 14 | Cambridge (T1) | GOLD | Localized Rademacher complexity |

### Alignment impact
- Resolves log n discrepancy between theoretical rate and empirical rate in Fig 4
- Upper and lower bound then agree in n and d, up to a constant

### Downstream effects
- Theorem 3 rate improves: this propagates to Corollary 3.1 and Section 5 applications
- No assumptions change → all existing results remain valid

### Estimated effort
MEDIUM — requires rewriting one lemma proof (Lemma D.4) using chaining technique.
The technique is standard in empirical process theory.

### Connection to pipeline
- If accepted: feed to `/proof-repair` as a voluntary improvement (not a bug fix)
- The new Lemma D.4 proof should be written via `/proof-writer` with full rigor
```

## Skeleton: SHARPEN_REPORT.md (7)

```markdown
# Theory Sharpening Report: [Paper Title]

## Executive Summary
- Assumptions analyzed: N
- Relaxable assumptions: K (M with T1 literature support)
- Rates analyzed: R
- Sharpenable rates: S
- Theory-model gaps: G_M
- Theory-experiment gaps: G_E
- Top priority improvements: [list top 3]

## Theory-Model-Experiment Alignment Matrix
[From Step 0C]

## Assumption Relaxation Opportunities
### Feasible (T1 literature support)
[table]
### Possible (T2/T3 support or new technique needed)
[table]
### Infeasible (fundamental barriers)
[table]

## Rate Sharpening Opportunities
### Achievable (known techniques)
[table]
### Research-level (requires new ideas)
[table]

## Minimax Optimality Status
| Result | Current rate | Minimax lower bound | Optimal? | Gap source |

## Theory-Model Gaps
[From Step 3A-3C, with resolution strategies]

## Theory-Experiment Gaps
[From Step 4A-4C, including contradictions]

## Competitive Positioning
[From Step 5B — how this paper compares to state of the art]

## Codex Cross-Assessment (independent second opinion)
### Agreement summary
- Findings where Claude + Codex agree: X (HIGH confidence)
- Findings where they disagree: Y (needs human review ⚠)
- Findings only Codex found: Z (added to roadmap)
[From Step 5D, the Codex reconciliation table]

## Improvement Roadmap (prioritized)
[From Step 6B — ranked improvements with scores, integrating Codex findings]

## Detailed Improvement Specifications
[From Step 6C — one section per top improvement]

## New References
| # | Key | Full citation | Venue (Tier) | Credibility | Supports |
[All references found, venue-tiered]

## Recommended Actions for Authors
### Quick wins (1-2 days each)
1. [improvement]
### Medium effort (1-2 weeks each)
1. [improvement]
### Future work suggestions
1. [improvement]
```
