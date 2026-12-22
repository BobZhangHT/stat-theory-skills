# Pass 0: statement gate, inventory, input provenance

> Merged reference file: the parts below are the former `workflow-pass0.md` concatenated verbatim (part banners and this note are the only added lines). Links re-based to `../../stat-shared-references` as before.

---

<!-- PART: workflow-pass0.md -->

### 2. Pass 0 - Statement Gate, Inventory, Provenance

Three parallel proposal tasks (Agent shards extract and propose into `audit/inbox/`; the main thread
records them), followed by two gates.

**Task 2A: Theorem Inventory** (generated view `theorem_inventory`)

| ID | Type | Location | Short name | Statement summary | Depends on | Used by | Status |
|----|------|----------|------------|-------------------|------------|---------|--------|

For each: label, exact location, mathematical objects, assumptions (explicit + inherited), claimed
conclusion, probability/asymptotic regime, constants (universal vs problem-dependent), where used. If
`assumptions.lock.md` exists, record each unit's assumptions as **invoked registry IDs** (`A1, A3`)
resolved against the shared store, never as re-typed statements; an assumption in a proof with no
matching registry ID is itself a finding (Pass 3 check 3b). Never invent an `A_*` identifier: a
needed-but-unregistered assumption is `PROPOSED:<issue-id>:<n>` until the registry step.

**Task 2B: Cross-Reference Audit** - mechanical, produced by `index` and `freeze` (`undefined_refs`, and the
warnings `cross_file_ref_leak` and `typed_number_unread`). Two convention checks stay judgment:

- **Numbers across files**: in two-file mode each "of the supplement" / "of the main text" mention carries a
  hard-coded number ("Lemma S.3 of the supplement"), unless the file imports the labels of the other one (`xr`
  package). The CLI flags a `\ref` that prints `??`; you confirm that the text with the number reads correctly.
- **Supplement numbering consistency**: S-prefixed display numbers (for example
  `\renewcommand{\thelemma}{S.\arabic{lemma}}`), verified by inspection.

**Task 2C: Notation Ledger** (logical keys `notation`, `constants`, `assumptions`)

| Symbol | Meaning | First defined | Domain/type | Parameters | Later uses | Drift risk |
|--------|---------|--------------|-------------|------------|------------|------------|

Check for: symbols used before definition, same symbol for different objects, scalar/vector mismatch,
random/deterministic mismatch, norm changes, constants with changed dependencies. Also record
`assumptions` (ID | Assumption | Location | Scope | Used by | Strength needed | Status) and the
dependency table.

#### Statement gate (before any deep check)

For each numbered result, propose the **canonical statement object** (binders in order with domains,
hypothesis IDs, conclusion, constants with `may_depend_on`, probability mode, asymptotic regime,
uniformity scope) with `capture`/`record`. The CLI stores the verbatim LaTeX and both hashes. A fresh
independent `medium` reviewer (proof-review-protocol template for the statement gate, path-only) judges
canonical-versus-verbatim fidelity. Only `gate.status = PASSED` lets the unit proceed; a rejected
statement gets a new revision, never an in-place patch. Every later object (check, issue, evidence)
cites the statement revision it was made against. The canonical object refers to hypotheses, displays and
results by label (`eq:...`, `lem:...`), never by file and line: line numbers move with every edit, and
`record` rejects a canonical field that cites `file.tex:N` or `line N`.

#### External-input provenance (inputs table)

While checking each unit, record every external fact it consumes as an input row (schema section 6):
`PAPER_CITATION`, `PAPER_ASSERTED_UNPROVED`, `UNSTATED_USED`, `UPSTREAM_ISSUE_CLAUSE`,
`STANDARD_NAMED_FACT`, `PENDING_PREDECESSOR_CLAUSE`, each with `required_form`, `load_bearing`, and a
`verification_status`. Consequences enforced by the CLI: `UNSTATED_USED` auto-creates a
`HIDDEN_ASSUMPTION` issue; a load-bearing input below `EXACT_STATEMENT_CHECKED` caps the unit at
`AUDIT_PASS_CONDITIONAL`; an `UPSTREAM_ISSUE_CLAUSE` forbids an unconditional pass downstream;
top-down checking records a consumer's not-yet-checked predecessor as `PENDING_PREDECESSOR_CLAUSE`
instead of calling the consumer `Verified`.

An input reaches `EXACT_STATEMENT_CHECKED` or `INDEPENDENTLY_CHECKED` only through a review of its own
(`review-begin --role input-review --unit-id U --input-id IN`, then `input-check --input-id IN --review-call RV`).
Every finding of that review needs a disposition, and a later input review that does not validate the input cancels
the receipt. A `PAPER_CITATION` stays `LOCAL_EXCERPT_ONLY` at best, because no command can yet compare a quote with the
cited source; with a load-bearing one the result passes only conditionally. The CLI refuses a higher status that is
merely asserted.
