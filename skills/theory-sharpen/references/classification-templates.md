# Framework Classification: Templates (theory-sharpen Step 0.5)

The steps and the gate are in the skill, the queries in
`../../stat-shared-references/theory-search-templates.md`. The papers and counts below are
invented samples of the shape.

## Literature Anchor Table (0.5B)

```markdown
## Recent T1 Papers in This Framework (top 5-10)

| # | Paper | Venue (Year) | Cite | Their Axis 1 | Their Axis 2 | Their Axis 3 | Key technique |
|---|-------|-------------|------|--------------|--------------|--------------|---------------|
| 1 | Chen & Li (2024) | AoS | 25 | mixing TS | SEMI | CLA | Orthogonal scores + HAC |
| 2 | Zhang et al. (2023) | Econometrica | 80 | mixing TS | SEMI | CLA + FS | Cross-fitting + DML |
| 3 | Wang & Park (2024) | JASA | 12 | mixing TS | NONPAR | CLA | Sieve + peeling |
| 4 | Kim (2023) | NeurIPS | 50 | i.i.d. | SEMI | HD | RSC + LASSO |
| 5 | ... |
```

## Validation report (0.5B)

Write it when the literature disagrees with the paper-internal inference on an axis.

```markdown
## Classification Validation Report

### Axis 1 (Data): paper says i.i.d.
Literature check: Of 10 recent papers on the same topic ("dynamic treatment effect 
under adaptive randomization"), 7 frame it as sequential-adaptive, 2 as i.i.d.-with-
conditioning, 1 as Markov.
Verdict: ⚠ MISMATCH — paper's i.i.d. framing may be unconventional for this topic.
Recommendation: Reclassify as `SEQ` and re-examine i.i.d. assumption.

### Axis 2 (Framework): paper says parametric
Literature check: 8/10 recent papers use semiparametric framework with nuisance.
Verdict: ⚠ POSSIBLE MISMATCH — modern treatment may have shifted to SEMI.
Note: If paper genuinely is PAR, this is fine but flag as a positioning issue.

### Axis 3 (Regime): paper says classical asymptotic
Literature check: 6/10 recent papers prove non-asymptotic bounds.
Verdict: 🟡 TREND — field is moving toward finite-sample; classical is acceptable
but consider adding finite-sample version.
```

## Message to the user (0.5C)

```markdown
## Draft Framework Classification (please confirm or correct)

### Axis 1: Data Structure
- Paper-internal inference: [class] (confidence: HIGH/MEDIUM/LOW)
- Paper evidence: "Section 2 line 47 defines X_i as i.i.d. samples from P"
- Literature check (last 3-5 years, T1 only): X of N recent papers in this topic
  use the same framing; Y use [alternative]
- Verdict: ✅ CONSISTENT / ⚠ MISMATCH / 🟡 TREND / NOT_CHECKED (no search was possible)
- Sample recent T1 papers in same framing:
  • Chen & Li (2024, AoS, 25 cites)
  • Zhang et al. (2023, Ectrica, 80 cites)

### Axis 2: Modeling Framework
- Paper-internal inference: [parametric / semiparametric / nonparametric / structured-nonpar]
- Paper evidence: "Parameter θ ∈ R^d with d fixed" / "Target β with nuisance η(·)"
- Literature check: X of N recent T1 papers use [same framework]; trend = [observation]
- Verdict: ✅ / ⚠ / 🟡 / NOT_CHECKED
- Sample papers: ...

### Axis 3: Asymptotic Regime
- Paper-internal inference: [classical / proportional / high-d sparse / non-asymptotic / online]
- Paper evidence: "Theorem 1 states 'as n→∞' with no d dependence"
- Literature check: X of N recent papers prove [same regime]; field trend = ...
- Verdict: ✅ / ⚠ / 🟡 / NOT_CHECKED
- Sample papers: ...

### Cross-axis consistency
- Does the (Data, Framework, Regime) triple match common combinations in literature?
- Are there standard "default" choices being deviated from? (e.g., NEMS is usually
  framed as SEMI + finite-sample, but this paper uses PAR + classical)

### Multi-regime papers
If the paper proves results in MULTIPLE regimes (common!), list all that apply.

### What the recent papers relax (no analysis of this paper yet; leave it out when no search was possible)
Reviewers are likely to ask about the relaxations that recent T1 papers in this framework make:
- [pathway 1 — supported by N recent T1 papers]
- [pathway 2 — supported by M recent T1 papers]
- [pathway 3 — emerging direction in last 12 months]
```

The user can then:

1. CONFIRM the classification → proceed to Step 1 with filtered pathways
2. CORRECT one or more axes → agent updates and reruns the filter
3. ASK for more detail on a specific paper from the literature anchor table
4. REQUEST classification under a DIFFERENT venue's framing (e.g., "show me how an
   Econometrica reviewer would classify this vs a NeurIPS reviewer")
