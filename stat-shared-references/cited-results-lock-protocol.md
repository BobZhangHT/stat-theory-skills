---
artifact: shared_reference
scope: cited_results_lock_protocol
source_files: []
theorem_ids: []
assumption_ids: []
issue_ids: []
commit: pending
generated: 2026-05-28
generator: stat-theory-skills cited_results.lock.md ownership protocol, addresses Codex round 3 V8 REQUIRES FIX (threadId 019e7112-283e-74b1-97e5-6344592cd820)
---

# `cited_results.lock.md` Ownership Protocol

Defines who creates and who updates the project-side citation pin manifest `papers/<project>/cited_results.lock.md`. The lock manifest is referenced by every literature-touching skill in `stat-theory-skills` and `stat-writing-skills`, but without a designated owner it would be inconsistently created and silently fall out of sync with the global cache.

Codex round 3 V8 flagged this as REQUIRES FIX: "best fix: a tiny `/lock-citations` skill or shared reference owns the schema and validation; first citation-producing skill creates it, then `proof-repair`, `proof-writer`, `stat-paper-plan`/`write` update it."

This protocol is the lightweight version: no new skill binary, but the responsibility is formalized in the existing skill workflows.

## When to Read

- During `stat-paper-plan` Step 5.7 (the new initialization step) when starting a new project.
- During any skill step that adds, modifies, or removes a citation from a project's artifacts.
- During `/proofcheck --post-repair` when verifying that load-bearing citations have lock-manifest entries.
- During `/stat-mock-review` when checking that fatal-or-major concerns naming a cited theorem resolve to a lock-manifest row.
- During the final author sign-off before submission.

## The Schema

Each project carries one `cited_results.lock.md` file at `papers/<project>/cited_results.lock.md`. Full schema in `citation-purpose-protocol.md`. The columns are:

```
Citation site / Reference / Citation purpose / Role in literature /
Role relative to current paper / Source version at decision /
Entry hash at decision / Verification level at decision /
Axis or lineage bridge recorded / Decision date
```

The file begins with the four-field header shown under Initialization. It is a ledger to which several skills
append, not an artifact generated from sources, so the eleven fields of `proof-audit-schema.md` section 13 do not
apply to it.

## Ownership Map

| Stage | Owner skill | Responsibility |
|---|---|---|
| Initialization | `stat-paper-plan` Step 5.7 | If the file does not exist, create it with its header and an empty table; a step that needs a row earlier (the proof plan of Step 3, `proof-repair`) creates it in the same way and names itself as `generator`. Then append the rows of `PRIOR_WORK_MATRIX.md` Step 5.5. A file that exists keeps its rows. |
| Drafting body | `stat-paper-write` Step 2.5 (after building `CLAIM_SUPPORT_MAP`) and Step 5.5 (after the full draft) | For every claim in `CLAIM_SUPPORT_MAP` that resolves to a cited paper, also one verified before, look for the row in force with its site, reference and purpose, and add the row if there is none. |
| Polishing | `stat-polishing` Step 3 (positioning audit, run per `stat-positioning-and-claims.md` Step 3) | When the audit cites a paper for a positioning or comparative claim, append rows for new citation sites, new purposes, or verification upgrades (Conflict Resolution below). A citation added later in the pass (Step 15 citation hygiene, Step 18 Codex dialogue) goes back through Step 3. With the literature cache absent, leave the lock untouched and report the missing cache verification, as that reference says. |
| Mock review | `stat-mock-review` Step 3 (positioning audit) | Read-only; verifies that every fatal-or-major concern's cited theorem appears in the lock manifest at `independently_checked` or higher. |
| Proof repair | `proof-repair` Step 4 (literature search) and Step 5C (per-repair Codex stress-test) | When a repair file cites a new paper or upgrades a citation's purpose, add or update the row. |
| Proof writing | `proof-writer` applicability blocks | `proof-writer` only **claims** a source status per `CLOSED-CITED` obligation (`claimed_source_status`, crosswalk in `proof-audit-schema.md` section 6); the calling skill (`proof-repair`/`proofcheck`) writes or upgrades the lock row, and only a quote receipt (verbatim span + locator + source hash) upgrades a level. |
| Theory polish | `stat-theory-polish` (read-only) | Uses only an existing admissible row for the same citation site and purpose (a row for the same paper at another site does not count) when a citation replaces a derivation. Creates and upgrades no row: with no admissible row it keeps the derivation and reports the candidate to the owner skills above. |
| Re-audit | `/proofcheck --post-repair` Step P3.7 (NEW) | Read-only; verifies the lock manifest is consistent with the cache state and the patched paper's citations. |
| Final sign-off | author (manual) | Brings every row in force to the sign-off floor of its purpose (last row of the gate in `citation-purpose-protocol.md`; `human_signed` for the load-bearing, benchmark and comparative ones); signs the file. |

## Initialization (stat-paper-plan Step 5.7, NEW)

After Step 5.5 (build `PRIOR_WORK_MATRIX.md`) and Step 5.6 (build `TECHNICAL_RISK_REGISTER.md`), insert a new Step 5.7:

**Step 5.7: Initialize `cited_results.lock.md`**

If `papers/<project-name>/cited_results.lock.md` does not exist, create it as below. If it exists, read it and go on
to the rows: the empty table written over it would erase what a proof plan or a proof repair has recorded.

```markdown
---
artifact: project_citation_lock
project: <project-name>
generated: <YYYY-MM-DD>
generator: <the skill that creates the file, its version and step, e.g. stat-paper-plan Step 5.7>
---

# Citation Lock Manifest

This file records the verification state and citation purpose at the moment each citation decision was made. It prevents retroactive contamination if the global literature cache is later edited.

| Citation site | Reference | Citation purpose | Role in literature | Role relative to current paper | Source version at decision | Entry hash at decision | Verification level at decision | Axis or lineage bridge recorded | Decision date |
|---|---|---|---|---|---|---|---|---|---|
```

Append one row per `PRIOR_WORK_MATRIX.md` entry whose `Read In Full` resolves to a cache entry, unless a row in force already records the same ("Conflict Resolution" below). For each row:

1. **Citation site**: typically `PRIOR_WORK_MATRIX.md#row-<N>` for the initial population.
2. **Reference**: `paper:<bibkey>#<result_id>` per the cache schema. When the whole paper is meant, or while the result is not known yet, `paper:<bibkey>`; no proof can rest on such a row.
3. **Citation purpose**: usually `lineage_positioning` for the initial PRIOR_WORK matrix; benchmarks and load-bearing citations come later in stat-paper-write.
4. **Role in literature** / **Role relative to current paper**: read from the cache entry's `theoretical_lineage` block (or determine from the matrix).
5. **Source version at decision** / **Entry hash at decision**: read from the cache entry.
6. **Verification level at decision**: read from the cache entry's `verification_status`.
7. **Axis or lineage bridge recorded**: for `lineage_positioning` rows, record `primary_line: <line>`; for `benchmark_claim` and `comparative`, fill later.
8. **Decision date**: today.

This file becomes the read-only canonical record. Subsequent skills append rows; they do not edit existing rows, except through documented re-binding or to correct a line that the scripts cannot use (item 6 below).

## Update Discipline (downstream skills)

Each owner skill that updates the lock manifest follows the same discipline:

1. **Read before write**. Read the current state of `cited_results.lock.md` to know which rows already exist.
2. **Append new rows, do not edit old rows** (item 6 has the one exception). The row *in force* for a site, reference and purpose is the last one in the file; earlier ones stay as history and are not gated.
   - A new verification level (higher, or lower because the entry changed): append a row with that level. `/lit-cache verify` reaches `source_checked`; the next two levels are described in `cache-verification-states.md` (Transition rules) and `lit-cache-verify-protocol.md`.
   - A bridge that is completed, corrected or opened again while the level stays (a `TBD` is settled, a constant turns out to be another one): append a row with the new text.
   - A further purpose (e.g., `benchmark_claim` after `lineage_positioning`, because the paper later moved to a comparative claim in the contribution paragraph): append a row with the new purpose. Both rows are in force.
   - A claim that is downgraded, or a citation that is removed: append a row with the same site and reference, the purpose it now has (`none` after a removal) and, as a part of its own between semicolons, `replaces: <old purpose>` in the bridge column. This retires the older row, which would otherwise stay in force: it keeps failing the floor, or keeps supporting a proof that no longer rests on it.
3. **Match the cache entry's verification state at write time** (an LLM-asserted level without a quote receipt is recorded as `unverified_extract`/`NOT_CHECKED`). If the cache entry is `source_checked` when the row is created, the row records `source_checked` even if the entry is later upgraded.
4. **Record the bridge explicitly.** For `partial`, `benchmark_claim` auxiliary axes, and `lineage_positioning` cross-family use, the `Axis or lineage bridge recorded` column must name the specific bridge artifact (Lemma A.4, PATCHES.md Patch-7, etc.); for `same_family` it names the artifact or describes the family relationship. A `standard_tool` row on which a proof rests has `form: <the version used: constants, dimension, dependence>` there, and an `attribution` row the relation and the package obligation with its path, as written under Sources in the register (`variant; PROOF_PACKAGE_thm2.md#O1`), as parts of their own between semicolons. The form is written out in words and formulas; a file or an obligation that belongs to it is named in the next part, after a semicolon ("form: two-sided, independent summands in [0,1]; PROOF_PACKAGE_thm2.md#O1"), and a `form:` that names one is refused. The scripts take a name with an ending for a file (`p.md#O1`, `Lemma 2.Rmd`, also `norm.pdf(x)`: write the density as a formula). **What is still open in this cell is marked `TBD`** ("form: Bernstein, constants TBD"). While the mark stands, no proof can rest on the row, whatever its purpose. (The reference has to be complete from the start: item 6.) The scripts take the mark literally, in capital letters and wherever it stands, also inside a path or an inline comment. Blanks (`___`, `[ ]`, `?`) and many of the usual reminders in plain words ("check the source", "constants missing") stop the row too, but a remark without the mark can pass, so read the column before you rely on the row. A finished entry that they take for a reminder is put in other words, in a new row; the message names the entry.
5. **One row in force per site, reference and purpose.** The same paper at two sites has two rows; at one site it has one row for each purpose it serves there. A `|` inside a cell is written `\|`.
6. **A line that the scripts cannot use is corrected in place**: a header or row that cannot be read, a damaged character, a missing site, a reference that is missing or incomplete (a blank, a question mark or a `TBD` in the key or in the result, as in `smith_TBD`, `smith<year>` and `thm_TBD`; nothing after the `#`, or only the kind of the result, as in `theorem` and `Theorem (number to follow)`; two papers without a semicolon between them), a removal that names no purpose or no row above it. The gates fail until this is done, and a new row beside the line would not change that. Restore what was meant, from the version history if the text is damaged; if it cannot be known, put a row with the present state in its place. Change nothing else in the line.

## Consistency Validation

`/proofcheck --post-repair` (new Step P3.7) and `/stat-mock-review` (Step 3 read) perform read-only validation:

The checks read the rows in force (Update Discipline, item 2).

- Every row's `Reference` resolves to an existing cache entry.
- Every row's `Entry hash at decision` matches the cache entry's current hash, OR the row is flagged STALE in the validation report.
- Every load-bearing row (purpose in `{load_bearing, benchmark_claim, comparative}`) is at `independently_checked` or higher; if not, the row is flagged GAP.
- Every `attribution` row (a re-proved result credited to its owner; `proof-architecture-register.md`) is at `source_checked` or higher, `independently_checked` at sign-off; if not, GAP.
- Every `axis or lineage bridge recorded` column for `partial` rows points to an existing artifact; for `same_family` rows it does so or describes the family relationship.

Validation findings are written to `audit/08_post_repair/lock_manifest_validation.md` (the one location; `proofcheck --post-repair` Step P3.7 writes the same file). The findings are warnings, not blockers, except for verification-floor gaps on load-bearing rows and on `attribution` rows: those block submission until upgraded or downgraded (`cache_queue_lint.py`, which also fails on a line it cannot use, Update Discipline, item 6). At sign-off `cache_queue_lint.py --require-signed` checks the floors of every purpose. All scripts read the table through `citation_lock.py`, so a retired row supports nothing: neither a floor, nor a Lock site of `PROOF_ARCHITECTURE.md`, nor a citation that replaces a proof.

## Conflict Resolution

Several skills may record the same citation (e.g., `stat-paper-write` Step 2.5 and `proof-repair` Step 4 for `REPAIR_PLAN.md#I-03`). Compare the new record with the row in force for its site, reference and purpose:

1. **There is none**: append the row. Rows for other purposes at the same site stay in force beside it.
2. **The verification level of the cache entry has changed**: append a row with the present level, also when it is lower (the source changed, or a check failed). An older, higher row would keep the gate open for a check that no longer holds.
3. **Only the bridge differs** (completed, corrected or opened again): append a row with the present level and the present bridge. The last row counts, so what it leaves out is no longer recorded.
4. **Level and bridge are the same**: two skills recorded one decision. Append nothing.

## Why No Separate `/lock-citations` Skill

Per Codex round 3 V5 ("do not bolt further cross-cutting protocols before extracting more machinery"): the lock-citations responsibility is small enough to live in the existing skill workflows. A separate skill would add invocation overhead without functional benefit. The protocol above is the minimal viable formalization.

If the responsibility grows (e.g., automated reverse-index generation across many projects, batch validation across the cache), a `/lock-citations` skill becomes worth creating. For the MVP, the in-skill update discipline is sufficient.

## Cross-Reference

- `citation-purpose-protocol.md` (the canonical `cited_results.lock.md` schema)
- `cache-verification-states.md` (the verification states the lock records)
- `literature-cache-protocol.md` (router)
- `lit-cache-verify-protocol.md` (the workflow that promotes cache entries; lock manifests record the verification level at decision time)
- `proof-closure-machinery.md` (Repair Closure Matrix and Change Logs reference lock-manifest entries for citations)

## Honest Limits

- The lock manifest is documentation, not enforcement. A skill that fails to update the lock when adding a citation introduces silent drift; the validation step in `--post-repair` and mock-review catches this only post-hoc.
- A skill that writes without reading the manifest first may repeat the row in force. This changes nothing: the last row for a site, reference and purpose counts.
- The schema records `Verification level at decision`, which is what the project's audit history depends on. If the cache entry is later demoted (e.g., re-extraction failed source reconciliation), the row in force keeps the old level until a row with the new one is appended. The downstream re-audit reports the difference; the user decides whether to re-verify the project's decisions against the demoted cache.
