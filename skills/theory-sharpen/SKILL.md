---
name: theory-sharpen
description: >-
  Systematically assess whether a paper's theoretical results can be strengthened:
  relax assumptions, sharpen rates, align theory with model and experiments, and
  benchmark against state-of-the-art literature. Use when user says "sharpen theory",
  "strengthen results", "relax assumptions", "improve rates", "理论提升", "放宽假设",
  "优化rate", "theory alignment", "理论对齐", or wants to go beyond proof correctness
  toward theoretical optimality and practical relevance.
argument-hint: [path-to-paper.tex or paper-dir]
allowed-tools: Bash(*), Read, Write, Edit, Grep, Glob, Agent, WebSearch, WebFetch, mcp__codex__codex, mcp__codex__codex-reply
model: opus
---

# Theory-Sharpen — Systematic Theoretical Improvement Assessment

> 🔬 **Model Recommendation**: Run this skill on **Claude Opus** for best results.
> Framework classification, assumption-relaxation analysis, and rate-sharpening all
> require deep mathematical reasoning. If your session is not on Opus, run
> `/model opus` before invoking. The literature search uses Opus sub-agents; the
> cross-review of Step 5D runs on Codex.

Go beyond "is the proof correct?" to ask "can the theory be stronger, sharper, and
better aligned with the model, the literature, and the experiments?"

**Pipeline position**:
```
/proofcheck → /proof-repair → /theory-sharpen → /proof-writer
  Correct?      Fix issues       Improve theory     Write new proofs
```

This skill can also run standalone on any paper with theoretical results.

## Context: $ARGUMENTS

---

## Core Philosophy

A good theory paper is evaluated on three axes:

1. **Strength**: Are assumptions as weak as possible? Are rates as sharp as possible?
2. **Alignment**: Does the theory match what the model actually provides and what
   the experiments actually test?
3. **Positioning**: How does the result compare to the best known results in the literature?

This skill systematically audits all three axes and produces an actionable improvement
roadmap.

| Step | Work | Gate |
|------|------|------|
| 0 | inventories of theory, model and experiments; alignment matrix | |
| 0.5 | framework classification, checked against recent papers | the user confirms it before any relaxation analysis |
| 1, 2, 2E | assumptions; rates; what reviewers ask for | a relaxation is feasible only if it passes the framework filter and has literature support and a proof sketch |
| 3, 4 | alignment of the theory with the model and with the experiments | a contradiction goes to `/theory-simulation` Step A2.5 before the proof is blamed |
| 5 | literature benchmarking; independent read by Codex | cache first, and every query is logged |
| 6, 7 | scored roadmap and specifications; `SHARPEN_REPORT.md` | every row carries all five scores |

---

## Step 0: Ingest & Map the Theory-Model-Experiment Triangle

### 0A: Locate Inputs

Parse `$ARGUMENTS`. Accept:
- A `.tex` file path → read directly
- A paper directory → read `paper.tex` + any `/proofcheck` audit if it exists
- If `/proofcheck` audit exists, leverage `assumption_ledger.md`, `theorem_inventory.md`,
  `dependency_graph.md` for a head start

`papers/<paper-name>/` below is the paper's own folder; for a paper kept elsewhere, the folder of its main file.
A result that looks false as stated, or whose assumptions contradict the setup, comes first: tell the user and
recommend `/proofcheck`. Steps 0 and 0.5 can still be finished; Step 1 waits until the result holds. A run that ends
before Step 7, there or at the question of 0.5C, leaves the inventories, the matrix and the draft classification in
`audit/08_sharpen/` and writes no `SHARPEN_REPORT.md`.

### 0B: Extract the Three Pillars

Read the paper and extract three structured inventories:

**Pillar 1: Theory** — What the theorems claim

| ID | Result | Assumptions used | Rate / bound | Constants | Regime | Location |
|----|--------|-----------------|-------------|-----------|--------|----------|

For each result, record:
- Exact assumptions (named + implicit)
- Convergence rate or bound (e.g., $O(n^{-1/2})$, $O_P(n^{-2/(2+d)})$)
- Whether rate is minimax, near-minimax, or suboptimal (if known)
- Sample size / dimension regime (e.g., $n \gg d$, $n \gg d^2$, fixed $d$)
- Constants: universal, dimension-dependent, problem-parameter-dependent?

**Pillar 2: Model** — What the model actually provides

| Property | Stated in paper? | Actually holds? | Stronger than needed? | Weaker than assumed? |
|----------|-----------------|-----------------|----------------------|---------------------|

Read the model definition (usually Section 2 or "Setup") and inventory:
- What distributions / processes does the model generate?
- What structural properties does the model have? (linearity, sparsity, convexity, Markov, etc.)
- What regularity does the model provide? (smoothness, tail behavior, mixing, etc.)
- Are there properties the model has that the theory does NOT exploit?
- Are there properties the theory assumes that the model does NOT guarantee?

**Pillar 3: Experiments** — What the empirical evaluation actually tests

| Experiment | Setting | Covered by theory? | Gap |
|-----------|---------|-------------------|-----|

Read the experiment section and inventory:
- What data distributions / models are tested?
- What sample sizes and dimensions are used?
- What metrics are reported?
- Which theoretical predictions are actually verified empirically?
- Which theoretical conditions are violated in practice?

### 0C: Build the Alignment Map

Produce a **Theory-Model-Experiment Alignment Matrix**:

```markdown
## Alignment Matrix

| Assumption / Claim | Theory requires | Model provides | Experiments test | Alignment |
|--------------------|----------------|----------------|-----------------|-----------|
| i.i.d. data | Yes (Assumption 1) | Yes (by construction) | Yes | ALIGNED |
| Sub-Gaussian tails | Yes (Assumption 3) | Gaussian (stronger) | Heavy-tailed also tested | THEORY-EXP GAP |
| Dimension fixed | Yes (implicit in rate) | Not restricted | d=50,100,500 tested | THEORY-EXP GAP |
| Strong convexity | Yes (Assumption 2) | Only local convexity | Non-convex also tested | THEORY-MODEL GAP |
| Rate O(n^{-1/2}) | Theorem 1 | — | Matches empirically | ALIGNED |
| Uniform over Θ | Theorem 2 claims | Model has compact Θ | Fixed θ only | THEORY-EXP GAP |

Legend:
  ALIGNED         — theory, model, and experiments all agree
  THEORY-MODEL GAP — theory assumes something the model doesn't guarantee (or vice versa)
  THEORY-EXP GAP  — theory doesn't cover what experiments test (or vice versa)
  MODEL-EXP GAP   — model definition differs from experimental setup
  EXPLOITABLE     — model provides something stronger that theory doesn't use
```

---

## Step 0.5: Framework Classification (MANDATORY — must complete before any relaxation analysis)

Relaxation pathways are framework-dependent. Trying to "relax i.i.d. to mixing" is
meaningless for a paper on cross-sectional regression. Classify the paper on three
axes BEFORE filtering the pathway library:

| Axis | Classes |
|------|---------|
| 1 Data structure | i.i.d.; mixing or other time series; Markov; panel or clustered; spatial; sequential or adaptive; network; martingale difference |
| 2 Modelling framework | parametric; semiparametric; nonparametric; structured nonparametric |
| 3 Asymptotic regime | classical ($n\to\infty$, $d$ fixed); proportional; high-dimensional sparse; non-asymptotic; online |

**0.5A: Paper-internal inference.** Read the introduction, the model setup, the assumptions and
the theorems, and infer a draft classification from the paper's own statements. Give for each axis
the sentence it rests on and a confidence (HIGH / MEDIUM / LOW). A paper that proves results in
several regimes gets every one that applies.

**0.5B: Literature-anchored validation.** Check whether recent work frames the topic the same way.

1. Build a topic signature: subject, main technique, data structure, framework, regime.
2. Look in the literature cache first (`../stat-shared-references/literature-cache-protocol.md`), then
   search widely with three parallel agents (queries, and worked examples of pathway relevance:
   `../stat-shared-references/theory-search-templates.md`):

   | Search | Venues | Period | Source |
   |---|---|---|---|
   | Journals: topic, technique, framework | AoS, Biometrika, JASA, JRSS-B, Econometrica, JoE, JBES, RESS, JMLR, Annals of Probability, Bernoulli, EJS, Statistica Sinica | last 3 years preferred, 5 at most | Semantic Scholar with venue and year filter |
   | Conferences: the same words | NeurIPS, ICML, ICLR, COLT, AISTATS, AAAI, KDD, UAI | last 3 years preferred | web search with site filter; arXiv with a venue note |
   | Current consensus: the broader topic | any | last 5 years, at least 30 citations | Semantic Scholar by citation count |

   For **each paper found** note title, authors, year, venue and citation count; how THEY classify their
   problem on the three axes; their assumptions (compare with this paper's), rates and techniques.
3. From these choose the 5 to 10 most relevant as anchors for the Literature Anchor Table. An anchor meets the
   gating rules of the same file (T1, by `../stat-shared-references/scripts/venue_tiers.py`; the last 5 years; an
   older paper needs a reason). A paper from another venue can inform the classification but is no anchor.
4. Give each axis a verdict. `CONSISTENT`. `MISMATCH`: most recent papers frame the topic another
   way, so either the classification is wrong, or the paper's framing is genuine and needs
   defending. `TREND`: the field is moving, the paper's choice is acceptable, and the other version
   is worth considering. `NOT_CHECKED`: no search was possible. Say so in the message; the class stays a
   draft, and no relaxation is called established.

**0.5C: Forced user confirmation.** Show the user, per axis, the class with the evidence in the
paper, how many of the recent papers share it, the verdict and sample papers; then whether the
triple is a common combination, and which relaxations the recent papers make most. **Do not
proceed until the user confirms.** The user can also correct an axis (rerun the filter), ask about
a paper in the table, or ask how another venue would classify the paper.

Templates of the table, the validation report and the message:
`references/classification-templates.md`.

Gate: a classification or pathway asserted without literature support is a draft, not a
finding.

## Step 1: Assumption Relaxation Analysis

For EACH assumption in the theory, systematically assess whether it can be weakened
**within the confirmed framework** from Step 0.5.

### 1A: Assumption Relaxation Table

```markdown
| Assumption | Current form | Relaxation candidate | Feasibility | Literature support | Priority |
|-----------|-------------|---------------------|-------------|-------------------|----------|
| A1: i.i.d. | Samples are i.i.d. | β-mixing with polynomial decay | LIKELY | Doukhan (1994), Rio (2017) | HIGH if time-series app |
| A2: Strong convexity (μ>0) | ∇²f ≽ μI globally | Local strong convexity + growth | POSSIBLE | Mei et al. (2018, AoS) | MEDIUM |
| A3: Sub-Gaussian | ψ₂-norm bounded | Sub-exponential (ψ₁) | LIKELY | Vershynin (2018, Cambridge) | HIGH |
| A3: Sub-Gaussian | ψ₂-norm bounded | Bounded 4th moment only | HARD | Catoni (2012, AIHP) — different technique | LOW |
| A4: Compact Θ | Θ is compact | Locally compact + growth at ∞ | POSSIBLE | van der Vaart (1998), Ch. 5 | MEDIUM |
```

### 1B: Relaxation Feasibility Assessment

For each relaxation candidate, answer these questions:

1. **Which proof step breaks?**
   - Trace through the proof: where is the strong assumption actually used?
   - Is it used once (easy to patch) or pervasively (hard to patch)?

2. **What replacement technique exists?**
   - i.i.d. → mixing: blocking technique, coupling, Berbee's lemma
   - Sub-Gaussian → heavy-tailed: truncation, median-of-means, Catoni's estimator
   - Strong convexity → local: restricted strong convexity, local Rademacher complexity
   - Compact → non-compact: localization, peeling, sieve

3. **Does the rate change?**
   - Some relaxations preserve the rate (e.g., i.i.d. → mixing with fast decay)
   - Some worsen the rate (e.g., sub-Gaussian → bounded moment adds log factors)
   - Record the rate change explicitly

4. **Is this aligned with the model and experiments?**
   - If the model is actually Gaussian, relaxing to heavy-tailed is theoretically nice
     but practically unnecessary → PRIORITY: LOW
   - If experiments test heavy-tailed data but theory assumes sub-Gaussian → PRIORITY: HIGH

### 1C: Choose relaxation pathways from the catalogue

For each assumption marked feasible in 1B, select a candidate pathway from
`../stat-shared-references/relaxation-pathways.md`, which tags every standard route by
framework axis (data structure, modelling framework, asymptotic regime).

The selection rule, which matters more than the catalogue: **filter by the Step 0.5
classification first**. A pathway developed for i.i.d. parametric classical-asymptotic
work usually does not transfer to a dependent-data high-dimensional setting, and
proposing it wastes the author's time and signals the analysis did not read the paper's
own regime. A pathway that survives the filter still needs literature support (Step 5)
and a proof sketch before it is called feasible.

If no catalogued pathway survives the filter, say so: "no standard pathway applies in
this framework" is a real finding, and it usually means the relaxation is research-level
rather than a known technique.

## Step 2: Rate Sharpness Analysis

For EACH rate claimed in the paper, assess whether it can be improved.

### 2A: Rate Inventory & Optimality Check

```markdown
| Result | Claimed rate | Best known rate (literature) | Minimax lower bound | Gap | Sharpening possible? |
|--------|-------------|---------------------------|-------------------|-----|---------------------|
| Thm 1: Gaussian mean, known variance, root mean squared loss | O(n^{-1/2}) | n^{-1/2} (sample mean) | n^{-1/2} (Le Cam, two means c/√n apart) | None | NO — already optimal |
| Thm 2: Once-smooth regression function of d variables, squared L_q norm (q<∞), in probability, uniform over the class | O_P(n^{-2/5}) | n^{-2/(2+d)} (Stone 1982) | n^{-2/(2+d)} (Stone), same class and loss, in probability (a bound on the risk needs its own source) | Yes if d<3; none at d=3 | d<3: POSSIBLE — check technique. d>3: the claim beats the lower bound, so find the error or the difference in class, loss or kind of statement (a pointwise rate can be faster) |
| Thm 3: Uniform bound | O(√(d log n / n)) | √(d/n) (no log) | √(d/n) (Rademacher) | log n factor | LIKELY removable |
| Cor 1: Prediction | O(n^{-1/3}) | n^{-1/2} (parametric) | Depends on model | Large gap | CHECK model assumptions |
```

### 2B: Sharpening Directions

For each improvable rate, identify the specific source of suboptimality:

**Common sources of loose rates and their fixes** *(venue-verified with Codex)*:

| Loose rate source | How to identify | Fix | Key references |
|-------------------|----------------|-----|----------------|
| **Unnecessary log factor** | Union bound over an ε-net | Chaining / Dudley integral / generic chaining | Talagrand (2014, Springer); van der Vaart & Wellner (1996, Springer) |
| **Suboptimal covering number** | Metric entropy bound too loose | Tighter entropy / local entropy / local Rademacher | Bartlett, Bousquet & Mendelson (2005, *Annals of Statistics*); Koltchinskii (2006, *Annals of Statistics*) |
| **Union bound over finite set** | Discretization then union | Direct empirical-process supremum bound | van der Vaart & Wellner (1996, Springer); Gine & Nickl (2016, Cambridge) |
| **Hoeffding when variance known** | Sub-Gaussian bound ignoring small variance | Bernstein / Bennett / Freedman inequality | Boucheron, Lugosi & Massart (2013, Oxford); Freedman (1975, *Annals of Probability*) |
| **Ambient-dimension factor** | C(d) grows with d hidden in O(·) | Effective-rank / Gaussian-width / localized-geometry | Koltchinskii & Lounici (2017, *Bernoulli*); Vershynin (2018, Cambridge) |
| **Ignoring local structure** | Global bound where local suffices | Localization / peeling / local Rademacher | Bartlett, Bousquet & Mendelson (2005, *Annals of Statistics*); Koltchinskii (2006, *Annals of Statistics*) |
| **Suboptimal truncation** | Heavy-tail truncation too conservative | Optimize bias-variance tradeoff | Catoni (2012, *AIHP*); Devroye et al. (2016, *AoS*); Lugosi & Mendelson (2019, *AoS*) |
| **Only slow rate proved** | Fast rate should be possible | Bernstein / margin / low-noise condition | Tsybakov (2004, *Annals of Statistics*); Koltchinskii (2006, *Annals of Statistics*) |
| **Crude bias term** | Bias dominates or left unsharpened | Debiasing / higher-order expansion / robust bias correction | Calonico, Cattaneo & Titiunik (2014, *Econometrica*); Fan & Gijbels (1996, Chapman & Hall) |
| **Nuisance estimation remainder** | Nuisance error dominates target rate | Orthogonalization + cross-fitting (DML) | van de Geer et al. (2014, *Annals of Statistics*); Chernozhukov et al. (2018, *Econometrics J.*) |
| **Non-adaptive step size** | Algorithm analysis with fixed η | Adaptive / diminishing / accelerated analysis | Duchi, Hazan & Singer (2011, *JMLR*); Rakhlin, Shamir & Sridharan (2012, *ICML*) |

### 2C: Minimax Lower Bound Cross-Check

For the main theorem, check if a matching lower bound exists:

1. **Search for minimax lower bounds** in the same problem class
   - Use venue-tier system from `/proof-repair` (T1 priority)
   - Focus: AoS, JRSS-B, JMLR, Econometrica, COLT, information-theoretic bounds

2. **If lower bound matches** (same experiment, target, loss and risk; upper bound uniform over the
   class) → rate is minimax optimal; note this as a strength
3. **If lower bound is better** → gap exists; check if it's:
   - A fundamental gap (technique limitation) → suggest new technique from literature
   - An artifact of loose analysis → suggest tightening specific steps
   - A different model class → clarify which lower bound applies
4. **If no lower bound exists** → consider whether constructing one would
   strengthen the paper (and cite relevant methodology: Fano, Le Cam, Assouad)

### 2D: Rate-Under-Relaxed-Assumptions

Cross-reference with Step 1: if assumptions are relaxed, how do rates change?

```markdown
| Result | Current rate | Under relaxed assumption | Rate change | Worth it? |
|--------|-------------|------------------------|-------------|-----------|
| Thm 1 | n^{-1/2} (i.i.d.) | n^{-1/2} (β-mixing, decay fast enough for the moments assumed) | Same; long-run variance | YES — same rate |
| Thm 2 | n^{-2/5} (sub-Gaussian) | n^{-2/5} · (log n) (sub-exp) | Extra log | MAYBE — depends on application |
| Thm 3 | n^{-1/2} (smooth criterion) | n^{-1/3} (criterion with jumps under the conditions of Kim & Pollard 1990, AoS, a locally quadratic population criterion among them; jumps alone do not fix the rate) | Worse | NO — rate degradation too large |
```

---

## Step 2E: Reviewer-Critical Dimensions Audit

*Identified via Codex cross-review. These are dimensions that top-venue reviewers
(AoS, Biometrika, Econometrica, NeurIPS/ICML/COLT) routinely demand but that
assumption-relaxation and rate-sharpening alone do not cover.*

For EACH dimension, check whether the paper addresses it. If not, flag as an
improvement opportunity.

| Dimension | Typical reviewer question | Key technique | T1 references |
|-----------|--------------------------|---------------|---------------|
| **Lower bounds / optimality** | "Are your rates minimax? What shows they can't be improved?" | Le Cam / Fano / Assouad; phase transitions | Donoho & Johnstone (1994, *Biometrika*); Cai & Low (2004, *AoS*); Tsybakov (2009, Springer) |
| **Necessity of assumptions** | "Which assumptions are genuinely needed vs proof artifacts? Counterexample if dropped?" | Counterexamples; impossibility theorems | Low (1997, *AoS*); Cai & Low (2004, *AoS*); Huber (1964, *Annals of Math. Stat.*) |
| **Inference / UQ** | "Can you do valid CIs, tests, bootstrap? Is the estimator asymptotically linear or semiparametrically efficient?" | Debiasing; Gaussian approximation; bootstrap | van de Geer et al. (2014, *AoS*); Chernozhukov, Chetverikov & Kato (2017, *Annals of Probability*); Robinson (1988, *Econometrica*) |
| **Identification** | "Is the target identified? What happens under weak/partial identification?" | Identification analysis; weak-ID robust inference | Staiger & Stock (1997, *Econometrica*); Andrews & Cheng (2012, *Econometrica*); White (1982, *Econometrica*) |
| **Adaptivity / tuning-free** | "Do you need oracle tuning or known smoothness/sparsity? Can the procedure adapt?" | Lepski selection; pivotal tuning; oracle inequalities | Goldenshluger & Lepski (2011, *AoS*); Donoho & Johnstone (1994, *Biometrika*); Belloni, Chernozhukov & Wang (2011, *Biometrika*) |
| **Structural guarantees** | "ℓ₂ rate is fine, but can you recover support/rank/graph/changepoint?" | Support recovery; sign consistency; localization | Zou (2006, *JASA*); Meinshausen & Buhlmann (2006, *AoS*); Wainwright (2009, *IEEE Trans. IT*) |
| **Computational attainability** | "Is the estimator computationally feasible? Nonconvex optimization trustworthy?" | Stat-computation tradeoffs; benign landscape | Agarwal, Negahban & Wainwright (2012, *AoS*); Loh & Wainwright (2015, *JMLR*); Mei, Bai & Montanari (2018, *AoS*) |
| **Robustness to misspecification** | "What if model is wrong, data contaminated, errors heteroskedastic?" | Huber contamination; quasi-MLE; sandwich/HAC | Huber (1964, *Annals of Math. Stat.*); White (1982, *Econometrica*); Newey & West (1987, *Econometrica*) |
| **Uniformity / honesty** | "Is the approximation uniform over the parameter class, or only pointwise? Honest CIs?" | Uniform Gaussian approximation; honest coverage | Low (1997, *AoS*); Cai & Low (2004, *AoS*); Andrews & Cheng (2012, *Econometrica*) |
| **Assumption verifiability** | "Can practitioners actually check whether your assumptions hold in their data, or are they unobservable theoretical conditions?" | Testable conditions; data-driven verification; observable identification | Imbens & Rubin (2015, Cambridge); Crump et al. (2009, *Biometrika*); D'Amour et al. (2021, *J. Econometrics*) |

### Audit template per dimension

For each dimension, produce:

```markdown
| Dimension | Paper addresses it? | How? | Gap? | Improvement suggestion |
|-----------|-------------------|------|------|----------------------|
| Lower bounds | No | — | YES | Prove Fano lower bound for the estimation rate |
| Inference/UQ | Partially (CLT only) | Thm 4 | Partial: no bootstrap validity | Add bootstrap consistency theorem |
| Identification | Yes | Assumption 1 | None | — |
| Adaptivity | No — tuning parameter λ is oracle | — | YES | Lepski-type or cross-validation analysis |
| Computation | No — NP-hard in general | — | YES | Show benign landscape under conditions or use convex relaxation |
```

---

## Step 3: Theory-Model Alignment Audit

Check whether the theoretical framework actually matches the model.

### 3A: Assumption-Model Match

For EACH assumption the theory uses, check:

```markdown
| Assumption | Theory requires | Model provides | Match? | Issue |
|-----------|----------------|----------------|--------|-------|
| A1: i.i.d. | Independent samples | Sequential adaptive design | MISMATCH | Samples depend on past allocations |
| A2: Bounded gradient | ‖∇f‖ ≤ B | Neural net — unbounded | MISMATCH | Needs truncation or clipping argument |
| A3: Lipschitz loss | L-Lipschitz | Logistic loss — yes, L=1 | MATCH | — |
| A4: Sub-Gaussian noise | ψ₂ ≤ σ | Gaussian noise — yes | OVER-SPECIFIED | Model gives Gaussian, only need sub-G |
```

**Match types**:
- **MATCH**: Theory and model agree exactly
- **OVER-SPECIFIED**: Theory assumes more than needed; model gives more than theory uses
  → Opportunity: exploit the extra structure for sharper results
- **MISMATCH**: Theory assumes something the model doesn't provide
  → Problem: theorem may not apply to the paper's own model
- **IMPLICIT**: Assumption is used in the proof but not stated in the model
  → Problem: hidden assumption gap

### 3B: Exploitable Model Properties

When the model provides MORE than the theory uses (OVER-SPECIFIED), list improvements:

```markdown
## Exploitable Properties

| Model property | Theory uses only | Could exploit for | Potential improvement |
|---------------|-----------------|-------------------|---------------------|
| Gaussian noise | Sub-Gaussian bound | Exact Gaussian tail | Remove log factors, exact constants |
| Linear model | Generic Lipschitz | Linear structure | Parametric rate n^{-1/2} instead of nonparametric |
| Sparse signal | Dense estimation | Sparsity + LASSO theory | Rate s·log(d)/n instead of d/n |
| Known covariance | Unknown Σ bounds | Plug-in Σ | Remove condition number dependence |
```

### 3C: Theory-Model Gap Resolution Strategies

For each MISMATCH, propose a resolution:

1. **Weaken the assumption** to match what the model actually provides (→ Step 1)
2. **Strengthen the model description** if the model does satisfy the condition but
   the paper didn't state it explicitly
3. **Add a bridging lemma** that derives the theoretical condition from model properties
4. **Acknowledge the gap** as a limitation and suggest it for future work

---

## Step 4: Theory-Experiment Alignment Audit

Check whether the theoretical predictions are actually testable and tested.

### 4A: Coverage Check

```markdown
| Theoretical result | Experimentally verified? | How? | Discrepancy? |
|-------------------|------------------------|------|-------------|
| Thm 1: √n-consistency | Yes — Fig 3 | 50%, 90%, 99% quantiles of √n‖θ̂ − θ*‖ do not grow with n beyond the tolerance | ALIGNED |
| Thm 2: Uniform over Θ | No — only fixed θ tested | — | NOT TESTED |
| Thm 3: d can grow with n | Partially — d=50,100,500 but n fixed | Only 3 dimension values | WEAK EVIDENCE |
| Cor 1: Asymptotic normality | No — no QQ plots or coverage | — | NOT TESTED |
| Rate: O(n^{-1/2}) | In doubt — error·√n grows, slope 0.17 [0.14, 0.20] on log n | Fig 4 | CANDIDATE CONTRADICTION ⚠: `/theory-simulation` Step A2.5 decides |
```

### 4B: Experimental Gap Analysis

**Theory predicts but experiments don't test**:
- Missing experiments → suggest what to add
- Untestable predictions → note as limitation

**Experiments show but theory doesn't cover**:
- Empirical success beyond theoretical regime → opportunity to strengthen theory
- Empirical failure where theory predicts success → possible theoretical error

**Theory and experiments contradict**:
- Empirical rate worse than theoretical rate → check:
  - Is sample size large enough for asymptotics to kick in?
  - Is a hidden constant very large?
  - Is there an error in the proof?
- Empirical rate better than theoretical rate → check:
  - Is the theoretical bound loose?
  - Is the model providing extra structure not captured by theory?

### 4C: Regime Relevance Check

Do the theoretical conditions match realistic experimental settings?

```markdown
| Condition | Theory requires | Experiments use | Practice needs | Relevance |
|-----------|----------------|----------------|----------------|-----------|
| n ≥ C·d² | n > d² | n=1000, d=50 (n=0.4d²) | n ≈ d typical | IMPRACTICAL — threshold too high |
| ε ≤ 1/d | vanishing ε | ε = 0.1 | small but fixed ε | POSSIBLY OK |
| T → ∞ | asymptotic | T = 100 iterations | fixed budget | FINITE-SAMPLE NEEDED |
| σ known | known noise level | estimated σ̂ | unknown σ | PLUG-IN ANALYSIS NEEDED |
```

If theoretical conditions are impractical, suggest:
- Finite-sample versions of asymptotic results
- Conditions in terms of observable quantities (not unknown parameters)
- Adaptive procedures that don't require knowing constants

---

## Step 5: Literature Benchmarking

Compare the paper's results against the current state of the art.

### 5.cache: Cache-consult first (mandatory)

Before any web search, consult the durable literature cache. Protocol in `../stat-shared-references/literature-cache-protocol.md`. For Step 5 (benchmarking) the typical loads are:

- `literature-cache-protocol.md` (router).
- `citation-purpose-protocol.md` — benchmarking citations are typically `benchmark_claim` (rate / constant comparison) or `lineage_positioning` (placing the work in a methodological line). `independently_checked` floor for both.
- `applicability-axes.md` — to verify the cached competitor's axes match the paper's setting.

Read the INDEX and the domain shards relevant to the paper's `primary_line` (in the `theoretical_lineage` declared earlier). Cache hits at `independently_checked` cover direct competitors and assumption frontier without a fresh fetch; misses go to the three search agents below.

### 5A: Venue-Tiered Literature Search

Apply the venue credibility tiers from `/proof-repair`:

**T1 Priority**: AoS, JASA, JRSS-B, Biometrika, Econometrica, JOE, NeurIPS, ICML,
ICLR, COLT, JMLR, Math Programming, SIAM Opt

Search strategy (parallel agents):

**Agent 1: Direct Competitors**
```
Search for papers solving the SAME problem with DIFFERENT techniques.
Queries:
- "[problem name] convergence rate" + venue filter
- "[problem name] optimal rate minimax"
- "[model class] estimation [loss function]"
Focus: results from last 5 years in T1 venues, and arXiv preprints of the last 24 months
  (Template 4 and the search log in theory-search-templates.md)
Extract: their assumptions, their rates, their technique
```

**Agent 2: Assumption Frontier**
```
Search for papers solving SIMILAR problems under WEAKER assumptions.
Queries:
- "[problem name] without [strong assumption]"
- "[problem name] heavy-tailed" / "dependent data" / "high-dimensional"
- "[technique name] relaxed conditions"
Focus: which assumptions have been successfully relaxed in related work?
```

**Agent 3: Rate Frontier**
```
Search for the BEST KNOWN rates for this problem class.
Queries:
- "[problem class] minimax rate"
- "[problem class] optimal estimation"
- "[problem class] lower bound information-theoretic"
Focus: minimax lower bounds, matching upper bounds, rate-optimal procedures
```

### 5B: Competitive Positioning Table

```markdown
## Competitive Positioning

| Paper | Venue (Tier) | Year | Assumptions | Rate | Technique | vs. Ours |
|-------|-------------|------|-------------|------|-----------|----------|
| This paper | — | — | A1-A4 | n^{-1/2} | M-estimation + Poisson eq | BASELINE |
| Chen & Li | AoS (T1) | 2022 | A1-A3 (no A4) | n^{-1/2} | Empirical process | WEAKER ASSUMPTIONS, SAME RATE |
| Zhang et al. | NeurIPS (T1) | 2023 | A1-A4 + sparsity | s·log(d)/n, same loss | LASSO-type | SHARPER WHEN s·log(d) = o(√n) |
| Wang | JMLR (T1) | 2021 | A1-A2 only | n^{-1/3} | Robust estimation | WEAKER ASSUMPTIONS, WORSE RATE |
| Kim & Park | Econometrica (T1) | 2023 | A1-A4 | n^{-1/2} | GMM | SAME RESULT, DIFFERENT TECHNIQUE |
| Lower bound: Tsybakov, Ch. 2 | Springer book (T1) | 2009 | Two distributions in A1-A4, targets c·n^{-1/2} apart, total variation of the n-sample laws bounded away from 1 | n^{-1/2} | Le Cam two-point | OUR RATE IS OPTIMAL ON THIS CLASS |

## Key Findings
1. Chen & Li (2022) achieved the same rate without A4 → our A4 may be removable
2. Under sparsity with s·log(d) = o(√n) (Zhang 2023), sharper rate is possible → extension opportunity
3. Our uniform rate matches the minimax lower bound for the same target and loss → rate is tight (strength to highlight)
4. No competitor handles the adaptive design setting → our contribution is unique here
```

### 5C: Gap-to-Frontier Analysis

For each gap between this paper and the frontier:

```markdown
| Gap | Frontier paper | What they achieved | What we'd need to match | Feasibility | Priority |
|-----|---------------|-------------------|------------------------|-------------|----------|
| A4 removable | Chen & Li (2022) | Same rate without A4 | Replace Lemma C.3 technique | MEDIUM | HIGH |
| Log factor | Zhang (2023) | No log in uniform bound | Use chaining instead of net | LIKELY | HIGH |
| Heavy tails | Lugosi & Mendelson (2019) | Bounded 2nd moment only | Median-of-means wrapper | HARD | MEDIUM |
```

### 5D: Codex Independent Assessment (if Codex MCP available)

Send the sharpening analysis to Codex per `../stat-shared-references/codex-protocol.md`
for an independent read on three questions: which relaxations are genuinely feasible,
whether the rates are actually sharp, and which theory-practice gaps a referee will
raise first.

Reconcile per finding with an explicit disposition and reasoning. Codex disagreeing
does not make a relaxation infeasible, and Codex agreeing does not make one feasible —
the literature support and the proof sketch decide that. Record both positions where
they differ.

Reconciliation shape and a worked exchange:
`../stat-shared-references/examples/theory-sharpen-codex-example.md`.

---

## Step 6: Improvement Roadmap

Synthesize all findings (Claude + Codex) into a prioritized improvement plan.

### 6A: Priority Scoring

Score each potential improvement on five dimensions:

| Dimension | Weight | Scale |
|-----------|--------|-------|
| **Impact on main result** | 3× | 1 (cosmetic) – 5 (transforms the paper's contribution) |
| **Feasibility** | 2× | 1 (requires fundamentally new ideas) – 5 (standard technique, literature exists) |
| **Literature support** | 2× | 1 (no known technique) – 5 (textbook result from T1 source) |
| **Alignment payoff** | 1× | 1 (only theoretical elegance) – 5 (resolves theory-experiment contradiction) |
| **Reviewer demand** | 1.5× | 1 (rarely asked) – 5 (routinely demanded at target venue) |

Priority = 3×Impact + 2×Feasibility + 2×Literature + 1×Alignment + 1.5×Reviewer

*The "Reviewer demand" dimension addresses what top-venue reviewers actually ask for
(Step 2E). Weight is 1.5× (intermediate) — not so high that it dominates Impact, but
high enough to push reviewer-targeted improvements up the priority list.*

*Tuning tip: For a paper aimed at a SPECIFIC venue, customize the Reviewer-demand
scoring by reviewer profile:*
- *AoS/Biometrika*: weight lower bounds, inference/UQ, adaptivity higher
- *Econometrica/JOE*: weight identification, robustness, uniformity higher
- *NeurIPS/ICML/COLT*: weight computational attainability, structural guarantees higher

### 6B: Improvement Roadmap Table

```markdown
| Rank | Improvement | Type | Impact | Feas | Lit | Align | Reviewer | Score | Key reference |
|------|------------|------|--------|------|-----|-------|----------|-------|---------------|
| 1 | Remove log factor in Thm 3 | Rate-Sharpen | 4 | 5 | 5 | 3 | 4 | 41.0 | Talagrand (2014) |
| 2 | Remove Assumption A4 | Assumption-Relax | 5 | 3 | 4 | 4 | 5 | 40.5 | Chen & Li (2022, AoS) |
| 3 | Heavy-tail extension | Assumption-Relax | 3 | 3 | 5 | 5 | 4 | 36.0 | Lugosi & Mendelson (2019, AoS) |
| 4 | Finite-sample version of Thm 1 | Regime-Extend | 4 | 4 | 3 | 5 | 3 | 35.5 | — (needs new analysis) |
| 5 | Exploit Gaussian structure | Model-Exploit | 2 | 5 | 5 | 2 | 2 | 31.0 | — (standard) |

Every row carries all five 6A dimensions, including Reviewer demand; a table that drops
a dimension silently changes the ranking the formula produces.
```

### 6C: Per-Improvement Specification

For each top-ranked improvement, write a section with these parts (worked specimen:
`references/report-templates.md`):

1. **Current state**: the claim, and the proof step behind the weakness, by lemma and line.
2. **Target state**: the new statement, and what it then matches (a lower bound, a competitor, the
   model).
3. **Technique**, and which proof steps change. Name the results that use the changed lemma.
4. **Literature support**: reference, venue tier, credibility, what it provides.
5. **Alignment impact**: the gap of Steps 3 and 4 that it closes.
6. **Downstream effects**: which statements change, and whether any assumption does.
7. **Estimated effort**, and the skill it goes to: `/proof-repair` as a voluntary improvement (not a
   bug fix); a new proof is written by `/proof-writer` with full rigor.

---

## Step 7: Write SHARPEN_REPORT.md

Write `papers/<paper-name>/SHARPEN_REPORT.md` with these sections (skeleton:
`references/report-templates.md`):

| Section | Content |
|---------|---------|
| Executive summary | counts of assumptions, rates and gaps, how many can be improved, and the top three |
| Alignment matrix | Step 0C |
| Assumption relaxation | feasible (T1 support); possible (weaker support, or a new technique is needed); infeasible (fundamental barrier) |
| Rate sharpening | achievable with known techniques; research-level. Then the minimax status of each result |
| Theory-model and theory-experiment gaps | Steps 3 and 4 with resolutions, contradictions included |
| Competitive positioning | Step 5B |
| Codex cross-assessment | agreements, disagreements left for the author to decide, findings only Codex made (Step 5D) |
| Roadmap and specifications | Steps 6B and 6C |
| New references | full citation, venue tier, credibility, what each supports |
| Recommended actions | quick wins, medium effort, future work |

Also write supporting files:
- `papers/<paper-name>/sharpen_references.bib` — BibTeX for all new references
- `papers/<paper-name>/audit/08_sharpen/` — per-improvement detail files

---

## Quick Mode

For a targeted analysis of a SINGLE aspect:

```
/theory-sharpen papers/my-paper/ --assumptions     # Only Step 1
/theory-sharpen papers/my-paper/ --rates           # Only Step 2
/theory-sharpen papers/my-paper/ --alignment       # Only Steps 3-4
/theory-sharpen papers/my-paper/ --benchmark       # Only Step 5
/theory-sharpen papers/my-paper/ --unit "Theorem 3" # Full analysis, single result
```

---

## Output Summary

When complete, report to the user:

- the alignment status, theory with model and theory with experiments: how many results are aligned on
  each, how many gaps and how many contradictions there are; and the position relative to the literature
  (ahead of, on par with, or behind the frontier);
- how many relaxations are feasible (with T1 support), how many rates can be sharpened, which model
  properties go unused, and which predictions are untested;
- the top three improvements with their scores and support;
- the files written: `SHARPEN_REPORT.md`, `sharpen_references.bib`, `audit/08_sharpen/`;
- the next steps: `/proof-repair papers/my-paper/` for the improvements the author chooses, and
  `/proof-writer [improved claim]` for the new proofs.
