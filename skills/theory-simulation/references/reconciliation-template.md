# Reconciliation Template

For `theory-simulation` Step 5: `papers/<paper-name>/simulation/RECONCILIATION.md`, with sample rows. What a finding
may and may not be taken to show is in the skill.

```markdown
## Reconciliation: Theory vs Simulation

### Verified predictions
| Theorem | Predicted | Observed | Status |
|---------|-----------|----------|--------|
| Thm 1 rate (exact) | n^{-1/2} | error/rate within a factor 1.2 over n = 50 to 5000 (set: 1.26); slope −0.51, 95% CI [−0.54, −0.48] | ✅ Supported on this grid |
| Thm 2 coverage | 95% | 95.1% [94.7, 95.5] at n=2000, tolerance ±1 point | ✅ Supported on this grid |
| Thm 3 rate (upper bound) | n^{-2/(2+d)} | 90% quantile of error / rate: no growth at d=2, undecided at d=10 | 🟡 Partial |

### Open hypotheses (NOT confirmed theory revisions)
| Finding | Cells tested | What more is needed before a theory claim |
|---------|-------------|------------------------------------------|
| Method works at t_5 (sub-G violated, 4th moment ✓) | 6 cells along path | Test t_4, t_3.1; least-favorable contamination; analytic check whether proof technique extends |
| Slope appears sharper than n^{-1/2} for bounded support | (n,d) grid | Verify whether bounded support is what's responsible (vary support); analytic upper-bound derivation |
| Coverage degrades for n<50 | small-n grid | Verify across more DGPs; locate finite-sample correction in literature |

### Findings that DO support keeping/strengthening an assumption
| Finding | Cells tested | What this evidence supports |
|---------|-------------|----------------------------|
| Method fails at t_3 | 4 cells, multiple θ values, failure persists as n grows | Evidence against an extension to t_3 at these n. A counterexample, and which condition is needed, stay open |
| Coverage breaks at boundary | boundary stress | Evidence for the boundary caveat of Theorem 2 at these n; keep it |

### Recommendations (routing to other skills)
- **/theory-sharpen**: Investigate whether sub-G can be relaxed to bounded 4th moment;
  simulation suggests it but does NOT prove it
- **/proof-writer**: If theory-sharpen's literature check finds support, draft the
  relaxed-assumption theorem and re-verify
- **Open**: Why does coverage overshoot for n > 2000? Suggests higher-order expansion
  term; analytical investigation needed

### Next steps
- Send "Relax A3" finding to /theory-sharpen for literature confirmation
- Send "Strengthen for bounded designs" to /proof-writer for new theorem draft
- Add additional stress test: lognormal X to test bounded vs unbounded boundary
```
