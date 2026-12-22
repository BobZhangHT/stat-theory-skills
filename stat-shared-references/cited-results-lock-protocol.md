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

The file begins with the standard artifact manifest header per `proof-audit-schema.md` section 13.

## Ownership Map

| Stage | Owner skill | Responsibility |
|---|---|---|
| Initialization | `stat-paper-plan` Step 5.7 (NEW) | Create the file with manifest header and an empty table. Populate first rows from `PRIOR_WORK_MATRIX.md` Step 5.5. |
| Drafting body | `stat-paper-write` Step 2.5 (after building `CLAIM_SUPPORT_MAP`) | For every claim in `CLAIM_SUPPORT_MAP` that resolves to a cited paper, add a row. |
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

Create `papers/<project-name>/cited_results.lock.md` with:

```markdown
---
artifact: project_citation_lock
project: <project-name>
generated: <YYYY-MM-DD>
generator: stat-paper-plan v1.x.x Step 5.7
---

# Citation Lock Manifest

This file records the verification state and citation purpose at the moment each citation decision was made. It prevents retroactive contamination if the global literature cache is later edited.

| Citation site | Reference | Citation purpose | Role in literature | Role relative to current paper | Source version at decision | Entry hash at decision | Verification level at decision | Axis or lineage bridge recorded | Decision date |
|---|---|---|---|---|---|---|---|---|---|
```

Populate the table with one row per `PRIOR_WORK_MATRIX.md` entry whose `Read In Full` resolves to a cache entry. For each row:

1. **Citation site**: typically `PRIOR_WORK_MATRIX.md#row-<N>` for the initial population.
2. **Reference**: `paper:<bibkey>#<result_id>` per the cache schema.
3. **Citation purpose**: usually `lineage_positioning` for the initial PRIOR_WORK matrix; benchmarks and load-bearing citations come later in stat-paper-write.
4. **Role in literature** / **Role relative to current paper**: read from the cache entry's `theoretical_lineage` block (or determine from the matrix).
5. **Source version at decision** / **Entry hash at decision**: read from the cache entry.
6. **Verification level at decision**: read from the cache entry's `verification_status`.
7. **Axis or lineage bridge recorded**: for `lineage_positioning` rows, record `primary_line: <line>`; for `benchmark_claim` and `comparative`, fill later.
8. **Decision date**: today.

This file becomes the read-only canonical record. Subsequent skills append rows; they do not edit existing rows except through documented re-binding.

## Update Discipline (downstream skills)

Each owner skill that updates the lock manifest follows the same discipline:

1. **Read before write**. Read the current state of `cited_results.lock.md` to know which rows already exist.
2. **Append new rows, do not edit old rows.** The row *in force* for a site, reference and purpose is the last one in the file; earlier ones stay as history and are not gated.
   - A new verification level (higher, or lower because the entry changed): append a row with that level. `/lit-cache verify` reaches `source_checked`; the next two levels are described in `cache-verification-states.md` (Transition rules) and `lit-cache-verify-protocol.md`.
   - A further purpose (e.g., `benchmark_claim` after `lineage_positioning`, because the paper later moved to a comparative claim in the contribution paragraph): append a row with the new purpose. Both rows are in force.
   - A claim that is downgraded, or a citation that is removed: append a row with the purpose it now has (`none` after a removal) and, as a part of its own between semicolons, `replaces: <old purpose>` in the bridge column. This retires the older row, which otherwise keeps failing the floor.
3. **Match the cache entry's verification state at write time** (an LLM-asserted level without a quote receipt is recorded as `unverified_extract`/`NOT_CHECKED`). If the cache entry is `source_checked` when the row is created, the row records `source_checked` even if the entry is later upgraded.
4. **Record the bridge explicitly.** For `partial`, `same_family`, `benchmark_claim` auxiliary axes, and `lineage_positioning` cross-family use, the `Axis or lineage bridge recorded` column must name the specific bridge artifact (Lemma A.4, PATCHES.md Patch-7, etc.) or describe the family relationship.
5. **One row in force per site, reference and purpose.** The same paper at two sites has two rows; at one site it has one row for each purpose it serves there. A `|` inside a cell is written `\|`.

## Consistency Validation

`/proofcheck --post-repair` (new Step P3.7) and `/stat-mock-review` (Step 3 read) perform read-only validation:

The checks read the rows in force (Update Discipline, item 2).

- Every row's `Reference` resolves to an existing cache entry.
- Every row's `Entry hash at decision` matches the cache entry's current hash, OR the row is flagged STALE in the validation report.
- Every load-bearing row (purpose in `{load_bearing, benchmark_claim, comparative}`) is at `independently_checked` or higher; if not, the row is flagged GAP.
- Every `attribution` row (a re-proved result credited to its owner; `proof-architecture-register.md`) is at `source_checked` or higher, `independently_checked` at sign-off; if not, GAP.
- Every `axis or lineage bridge recorded` column for `partial` rows points to an existing artifact.

Validation findings are written to `audit/08_post_repair/lock_manifest_validation.md` (the one location; `proofcheck --post-repair` Step P3.7 writes the same file). The findings are warnings, not blockers, except for verification-floor gaps on load-bearing rows and on `attribution` rows: those block submission until upgraded or downgraded (`cache_queue_lint.py`, which also fails on a row it cannot read). At sign-off `cache_queue_lint.py --require-signed` checks the floors of every purpose.

## Conflict Resolution

Several skills may record the same citation (e.g., `stat-paper-write` Step 2.5 and `proof-repair` Step 4 for `REPAIR_PLAN.md#I-03`). Compare the new record with the row in force for its site, reference and purpose:

1. **There is none**: append the row. Rows for other purposes at the same site stay in force beside it.
2. **The verification level of the cache entry has changed**: append a row with the present level, also when it is lower (the source changed, or a check failed). An older, higher row would keep the gate open for a check that no longer holds.
3. **The level is the same**: two skills recorded one decision. Append nothing.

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
