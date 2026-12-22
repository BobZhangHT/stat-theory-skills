# Pass 5: final report, fact-check lifecycle, acceptance criteria

> Merged reference file: the parts below are the former `report-template.md`, `acceptance-criteria.md` concatenated verbatim (part banners and this note are the only added lines). Links re-based to `../../stat-shared-references` as before.

## Complete per-command sequence (round 4; SKILL.md keeps only the phase-level commands)

Run these in order. The fact-check is a review call and goes through the same begin -> MCP call -> bind ->
complete lifecycle as any reviewer call, so stopping after `factcheck-begin` leaves a `PENDING` call and
`factcheck-record` fails on it. `TIMEOUT` / `ERROR` / `PENDING` calls block `finalize-audit`.

```bash
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" finalize-result --workspace "/abs/paper-root" --unit-id U-0007
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" report-data --workspace "/abs/paper-root"
uv run python -c "import json,pathlib,sys; a,b=map(pathlib.Path,sys.argv[1:]); b.write_text(json.loads(a.read_text('utf-8'))['skeleton'],'utf-8')" "/abs/paper-root/audit/06_reports/REPORT_DATA.json" "/abs/paper-root/audit/inbox/final_report.md"
```

The last command starts the report with the text that `report-data` generated. Write the narrative at its end, below
`## Narrative`, and change nothing above it. (`capture` stores JSON only and is not used for the report.) Then:

```bash
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" report-record --workspace "/abs/paper-root" --input "/abs/paper-root/audit/inbox/final_report.md"
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" factcheck-begin --workspace "/abs/paper-root"
```

Then call `mcp__codex__codex` once (`model: gpt-6.3-astra`, `config: {"model_reasoning_effort": "medium"}`, fresh thread) with the
prompt file that `factcheck-begin` reports, verbatim. The first action on return is `review-bind`, before parsing any content:

```bash
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" review-bind --workspace "/abs/paper-root" --call-id RV-0020 --thread-id "<threadId>"
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" review-complete --workspace "/abs/paper-root" --call-id RV-0020 --response "/abs/paper-root/audit/inbox/RV-0020.response.txt" --receipt "/abs/paper-root/audit/inbox/RV-0020.receipt.json" --trace "/abs/paper-root/audit/inbox/RV-0020.trace.json"
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" factcheck-record --workspace "/abs/paper-root" --call-id RV-0020
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" finalize-audit --workspace "/abs/paper-root"
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" export --workspace "/abs/paper-root" --format proof-audit-v1 --output "/abs/paper-root/PROOF_AUDIT.json"
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" snapshot --workspace "/abs/paper-root" --kind audit-baseline
```

Notes: write the receipt (provider, tool_call_id, thread_id, model `gpt-6.3-astra`, reasoning `medium`, prompt and response sha256) and trace files from the MCP return before `review-complete`; a call without `--trace` is only `DECLARED` (provisional) and cannot support a submission PASS. An `UNSUPPORTED` or `CONTRADICTED` claim in `factcheck-record` sends you back to `report-record` (new candidate, new fact-check); never edit the candidate after the fact-check. `finalize-audit --assurance` may not exceed the run's own assurance: raise it first with `set-assurance --to submission` (see contract-and-principles.md).

---

<!-- PART: report-template.md -->

### 7. Pass 5 - Final Report

The report is produced in a fixed sequence; counts and tables are never typed.

1. `finalize-result` per unit: the verdict (`AUDIT_PASS`, `AUDIT_PASS_CONDITIONAL`, `ISSUE_RECORDED`,
   `UNFINISHED`) is derived by the CLI from issues, inputs, sketches, and review state.
2. `report-data` produces `REPORT_DATA.json`: the counts (results by verdict, issues by S-level and state,
   review calls by state), the result table and the issue table. The counts block names, where there are any,
   the units printed as a sketch (completed in the audit, or with parts still open), those printed without a
   proof, those whose proof was not checked, and S0/S1 issues the author waived. Generated blocks carry a hash
   comment and may not be edited.
3. Write **the narrative only**, below the generated part (commands above): final judgment, main dependency chain,
   scope, conditional results, recommended repairs. Each sentence cites `unit_id` / `issue_id` / `input_id` /
   `evidence_id`; a submission audit admits no fenced block. `report-record` yields `FINAL_REPORT.candidate.md` and
   `REPORT_CLAIMS.json`, the claims for the fact-check: every sentence, every table row, and every heading other
   than Overview, Scope, Method, Results, Issues, Limitations, Next steps and Appendix.
4. Independent read-only fact-check bound to the candidate's sha256 (`factcheck-begin`, a fresh
   `medium` thread over the candidate, `REPORT_DATA.json`, statements, issues, inputs, evidence, no
   coordinator notes; then `factcheck-record`). Any `UNSUPPORTED` or `CONTRADICTED` claim sends you
   back to step 3; editing the candidate after the fact-check invalidates it.
5. `finalize-audit` verifies the gates and copies the identical bytes to `FINAL_REPORT.md`
   (logical name `final_report`); then `export --format proof-audit-v1` (it needs a current successful `finalize-audit`; before that the export is only `WARN` / `not_finalized`) writes the root
   `PROOF_AUDIT.json` (never hand-written, always produced, `NOT_APPLICABLE` if the paper has no
   theorem). Optional LaTeX/PDF rendering is non-authoritative; its failure is a WARN.
6. `snapshot --kind audit-baseline` freezes the audit for `/proof-repair`.

```bash
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" report-data --workspace "/abs/paper-root"
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" finalize-audit --workspace "/abs/paper-root"
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" export --workspace "/abs/paper-root" --format proof-audit-v1 --output "/abs/paper-root/PROOF_AUDIT.json"
```

Report structure (G: generated, N: your narrative):

```markdown
# Audit report (non-formal)   G
(counts)                      G  results by verdict, open issues; where there are any: sketches, results without a proof, proofs not checked, S0/S1 issues waived by the author
(results)                     G  one row per result: state, verdict, open issues
(issues)                      G  one row per issue: severity, category, state
## Narrative                  G  (the heading)
### Overview                  N  final judgment [Correct (audit pass, non-formal) / Correct modulo repairs / Incomplete / Incorrect], then the main dependency chain
### Scope                     N  what was checked and what was not
### Results                   N  the conditional results, each with the input, sketch or dependency it rests on
### Issues                    N  the open issues, the most severe first
### Next steps                N  recommended repairs (hints only; /proof-repair decides)
```

The report has no manifest header, because its first lines are generated; `FINAL_MANIFEST.json` holds its hashes. The
Markdown files that a skill writes itself begin with the header of `../../stat-shared-references/proof-audit-schema.md`
section 13; those under `audit/08_post_repair/` carry `scope: dependency_expanded`. Issues keep the IDs of
`issues.json` (`I-NNNN`), which the repair Closure Matrix uses.

---

---

<!-- PART: acceptance-criteria.md -->

## Final Acceptance Criteria

A proof check is complete only when (and a passing result is labelled `AUDIT_PASS (non-formal)`, never "proved"):
- Every main theorem dependency identified
- Every critical dependency locally checked or marked conditional
- No unresolved S0 issues
- All S1 issues repaired, downgraded, or explicitly reported
- Assumption propagation checked
- Notation drift checked
- Constants/rates/probability/quantifiers checked for main chain
- Circular dependencies ruled out or reported
- Final report states checked AND unchecked scope honestly, generated counts fact-checked and hash-bound, and `PROOF_AUDIT.json` exported by the CLI
- Sketches with open parts are reported and cap the judgment at Incomplete; every mandatory Codex review is `accepted` or an explicit draft-assurance `NOT_RUN` waiver

A repair cycle is complete only when, after `/proof-repair`:
- `/proofcheck --post-repair` has been invoked (HARD GATE if any S0 or S1 issue existed in the original audit)
- `CONVERGENCE_VERDICT` reports `CONVERGED` (reached by a fresh `medium` convergence review, not self-declared) and `RE-AUDIT_REPORT.md` records the terminal state `CONVERGED` (diff-ledger and lock-row checks included)
- Every original S0/S1 issue has a terminal closure status (`CLOSED-VERIFIED`, `CLOSED-WEAKENED`, or `CLOSED-BLOCKAGE`)
- The diff ledger has no unjustified rows
- No `NEW-S0` or `NEW-S1` issues introduced by patches remain open
