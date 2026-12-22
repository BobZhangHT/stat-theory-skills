# Setup, bootstrap, quick start, session resume

> Merged reference file: the parts below are the former `workflow-setup-index.md`, `quick-start.md`, `session-resume.md` concatenated verbatim (part banners and this note are the only added lines). Links re-based to `../../stat-shared-references` as before.

---

<!-- PART: workflow-setup-index.md -->

## Workflow

### 0. Setup Workspace

Parse `$ARGUMENTS`: a `.tex` file, a directory (look for `paper.tex` inside it), or a paper name.
Resolve every path to an **absolute** path first; do not derive names with
`basename`, and do not depend on the working directory.

```bash
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" init --workspace "/abs/paper-root" --main "/abs/paper-root/paper.tex" --supplement "/abs/paper-root/supplement.tex" --supplement-mode separate-self-contained --assurance submission --anchor "/abs/anchors/paper-anchor.jsonl" --main-label thm:main
```

`--assurance submission` demands an external anchor file OUTSIDE the workspace (`--anchor ABS` or env
`PROOFAUDIT_ANCHOR`): it is recorded as `anchor_required`, every later mutating command must pass the same
`--anchor`, and the submission gates need the anchor at the current event head (re-run `anchor write` after
`finalize-audit` / `export`). Without an anchor `init` fails unless the user accepts the weaker audit with
`--accept-no-anchor`, which records `anchor_waived: true` and prints "no external anchor; detects
accidental/naive edits only" in `FINAL_MANIFEST.json` and `PROOF_AUDIT.json`. `--main-label LABEL`
(repeatable, also on `freeze`) registers a headline lemma or proposition as a main result; it must name an
auditable unit. `freeze` is strict about the `proof_index.py` cross-check under submission
(`--no-strict-crosscheck` turns that off).

`init` creates only the directories listed in `dirs_created_by_init` of `artifact-paths.json`
(`inbox`, `state_dir`, `reviews_dir`, `snapshots_dir`, `index_dir`, `statements_dir`), the run record
and an empty state; the other `audit/` directories (`02_ledgers` ... `08_post_repair`) are created on
demand by the first command that writes into them. Omit `--supplement` for a single-file paper. `--supplement-mode` is one of
`separate-self-contained`, `linked-appendix`, `none`; set it from the user's submission format (do not
default to the two-file value for a single-file paper). Re-entering an existing workspace: run
`proofaudit resume --workspace ABS` and continue from the phase it returns. Compile the paper before `freeze`: a proof
titled with a printed number ("Proof of Theorem 3") is attributed through the current `.aux`. One that is not beside its
source is named with `--main-aux ABS` / `--supplement-aux ABS`.

#### Reference mode (one-file vs two-file submission)

- **Mode A: single-file** - one .tex compiles to one PDF (arXiv, NeurIPS/ICML).
- **Mode B: two-file** - `paper.tex` + `supplement.tex` compile separately (typical for JASA, AoS,
  JRSS-B, Biometrika, Econometrica, JBES, JOE).

Detection and the cross-file `\ref` rule live in
`../../stat-shared-references/reference-mode-protocol.md`. `init` derives the mode from `--supplement-mode`
and the `index` step below prints it (`reference_mode`); confirm it with the user when the files are
ambiguous. The mode drives the cross-reference audit in Pass 0.

### 1. Bootstrap - Architecture, Index, Freeze

Read the paper and extract the proof architecture. Do NOT check any proofs yet — only map the terrain.

#### 1A. Extract Proof Architecture (working notes; the narrative of the report draws on them)

Read these sections of the LaTeX source:
1. **Introduction** — contributions subsection, look for TikZ dependency diagrams
2. **Proof strategy section** — "Proof Strategy", "Proof Outline", "Overview of Proofs"
3. **Appendix structure section** — the appendix's own roadmap
4. **Main theorem statements**

Produce:
- **Core Proof Strategy** (≤5 sentences): the fundamental challenge, the solution, the key innovation
- **Dependency Diagram** (ASCII art): reconstruct from paper's figures or theorem statements
- **Critical Proof Chains** (3-5 chains): base lemmas → main theorems
- **Key Definitions Table**: notation appearing across multiple sections

#### 1B + 1C. Index and freeze (CLI)

The mechanical parts of Step 1B/1C and of Pass 0 Task 2B are done by the CLI, not by hand-run grep or
a manual topological sort. `index` is a dry-run listing (it writes nothing); `freeze` writes the source manifest, the verbatim statements, and the generated index views:

```bash
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" index --workspace "/abs/paper-root"
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/proofaudit_cli.py" freeze --workspace "/abs/paper-root"
```

The index/freeze pair yields (under logical names, see `proof-audit-schema.md` section 14):

- **Proof unit inventory**: every theorem-like environment (theorem, lemma, proposition, corollary,
  definition, assumption, condition, remark, claim, fact, plus any `\newtheorem` alias) with type,
  label, source span, and statement. The kind follows the printed title of the environment ("Theorem 3" is a
  theorem whatever the environment is called), in the main file, the supplement and every input file.
- **Proof of each result**, in the main file or the supplement, credited on this evidence in this order: its title
  names the result (`\ref`, or a printed number through a current `.aux`); it follows the statement directly; it
  stands under a "Proof of ..." heading; the result is the only unproved one it can belong to. With several
  candidates, or a title that names nothing the index can find, no result is credited. Under such a heading the proof
  is over at the end of its last proof environment, and later text counts only when it says that the proof goes on: a
  heading ("Step 2", "The converse"), or the sentence right after the environment ("It remains to show", "(ii)"), and
  what follows up to the next heading. Whatever else stands there is left out, displays and subordinate headings
  included, also a sentence that uses another result and the rest of a proof in running text after an environment
  such as "Proof of the claim", and `proof_end_unclear` names every line of it. Read those lines in the source: it is
  the one place where the index leaves printed text out of a proof. Text that LaTeX does not print (`\iffalse`, the
  `comment` environment, a switch set to false, anything after `\end{document}`) and a proof without an argument
  ("Proof omitted", "See Appendix B") count as no proof; a text headed as a sketch counts as a sketch.
- **Dependency graph**, topological layers (a valid check order) and `cycles` (results that cite one another).
- **Cross-reference integrity**: `\ref`/`\cref` targets with no `\label` (`undefined_refs`), and under
  `separate-self-contained` references to a label of the other file (`cross_file_ref_leak`). Labels that a file
  imports with the `xr` package count as its own, and a command of the paper that sets or cites a label counts as
  the `\label` or `\ref` it stands for.
- **Reference mode**, and from `freeze` the file `EXECUTION_ORDER.md` (the DAG in layers).
- In the freeze manifest: tool version, extractor, normalization profile.

Five lists need an answer before the results they name can pass. `index` prints the first four, `freeze` all five:

| List | Meaning | Answer |
|---|---|---|
| `unproved` | no proof credited (`sketch_only`: only a text titled as a sketch) | find the proof in the paper and give its place: `freeze --proof-at KEY=PATH:FIRST-LAST` (KEY is a label or unit id; repeat it for a proof in parts; `--new-revision` once frozen). No proof in the paper: `sketch_class NO_PROOF` in the local check |
| `ambiguous_proofs` | a proof that the index could not attribute, or only in part, with the reason (next table) | the same `--proof-at`; `KEY=none` when the index credits a text that is not the proof, `KEY=auto` to drop a recorded place |
| `self_citations` | the lines where a proof cites the result it proves | read each and answer it in the local check (`self_references`: `MENTION`, `HYPOTHESIS`, `EARLIER_PART` or `CIRCULAR`; Pass 1) |
| `proof_cycles` | results whose proofs use one another; `cycle_citations` gives the line of every citation between them | a citation that only names the other result, its conditions or its notation: `record --kind edge` with `type: mention_only` and a `note` that says so. A circular argument: an issue `CIRCULAR_DEPENDENCY` that names every result of the cycle (`unit_id` and `affected_claim_ids`) |
| `prose_changes` (after a refreeze) | a condition stated in running text changed ("Throughout, the errors are independent"), or now stands in another section, between other results, or in a section that covers other results ("this section" in a subsection may mean the section above it) | `record --kind prose-change` `{change_ids, affects: [unit ids] or "all", reason}`; the affected results and their consumers go `STALE` and need their statement gate again |

| Reason in `ambiguous_proofs` | Meaning |
|---|---|
| `proof_title_unresolved` | the title or heading names a result that is not in the paper, or a printed number that no current `.aux` explains; `credits` lists the results it names correctly, and they do not pass either until the title is corrected or their place is given |
| `proof_unattributed` | several unproved results come before the proof, or none |
| `proof_place_conflict` | the place recorded for a result holds a proof that a title or heading gives to another result, or only statements; the recorded place is void |
| `proof_end_unclear` | text after the proof environment under a "Proof of ..." heading is not counted as proof; the reason gives all its lines (`FILE:FIRST-LAST`) and quotes how it begins, with the first sentence that makes the results wait. The results in `credits` wait for an answer in three cases: the text argues and does not say that the proof goes on ("By Theorem 2 the bound holds", "The rate agrees with that of Theorem 2"); the section goes on with the proof, or ends it ("This completes the proof"), after that text; the text does go on with the proof, but with it this proof and that of a result it names would rest on one another. Read it, then record the whole proof with `--proof-at`, with that text or without it; what is recorded counts in full, a circle too. With empty `credits` nothing waits (a remark, the next result, or a comment after a proof with a title of its own): read the text once, and record the place if it is an argument after all |
| `proof_without_argument` | the text says no more than that a proof is omitted or stands elsewhere |
| `restatement_differs` | a repeated statement does not read as the original, so its proof is not credited to the original |

A recorded place is kept across freezes and found again by its text; `proof_places` reports one that is gone. It must
hold an argument. A text that proves two results is recorded for both in the same command.

These warnings of `freeze` ask for a look:
- `typed_number_unread`: citations such as "Lemma 7", typed by hand, that no current `.aux` explains. They give no
  dependency. Compile the paper, or record each dependency with `record --kind edge`.
- `prose_text_changed`: other sentences about the data or the model that changed since the last freeze. If one of them
  states a condition, send the results it affects back to their gate (`advance --to STALE`).
- `include_left_out`: an `\include` that the `\includeonly` of the paper leaves out. What stands in it is not audited.
- `reference_command_unread`: a command of the paper builds a label from parts (`\ref{thm:#1}`), which the index cannot
  read where the command is used. Write the whole label in the source, or record each dependency with
  `record --kind edge`. A command that holds the whole label (`\newcommand{\mainref}{Theorem~\ref{thm:a}}`) is read.
- `conditional_unsettled`: the index cannot tell the value of a switch. What counts is its last plain setting in the
  preamble, or false without one. Where the text, a group, a definition or another file sets it to something else,
  both branches of `\iflong` are read as printed. See that no result or proof stands in the one that is not.

`freeze` records the source manifest (raw and normalized sha256 per file, encoding, line endings) and
extracts each result's **verbatim statement** with its span and hash. Both commands exit `0` when they could read the
paper, so read the lists above and `undefined_refs`; exit code `1` from `freeze` means that nothing was frozen (the
message says why: for example a theorem environment the index cannot read, an `\input` file that is missing, or one
loaded in a way that the index does not follow, such as `\subfile` or a command of the paper that holds the `\input`; `--allow-ambiguous` freezes all the same, and what could not be read stays outside the audit); exit code `3` from a later command means the source changed since the freeze (STALE). The old `proof_index.py` stays as a compatibility wrapper
only (the `--engine` switch is not yet implemented in the CLI); do not call it directly from this
workflow.

What the CLI does NOT produce, and you supply by judgment (as proposals through `capture`):
- The **core proof strategy narrative** (1A): the fundamental challenge, the key innovation. Read the
  introduction and proof-strategy section.
- **Critical proof chains** and the frozen `main_result_ids`: the topological layers are the raw
  material; deciding the critical path is judgment, and it is fixed at freeze time so GLOBAL/LOCAL
  impact is computed, not argued later.
- Per-unit **assumption strength** and **regime** (Task 2A judgment columns below).

---

<!-- PART: quick-start.md -->

## Quick-Start Mode

If time is limited, do the minimal version. A quick-start run is `--assurance draft`: its report says so,
it cannot export `PASS`, and any skipped mandatory Codex review is recorded as an explicit `NOT_RUN`
waiver, never silently omitted:

1. Build theorem/lemma inventory
2. Identify main theorem's dependency chain
3. Check final theorem proof
4. Check each direct dependency
5. Track assumptions + notation while checking
6. Run hidden-assumption search on main chain
7. Run constants/rates check on main chain
8. Produce issue log with severity
9. State final confidence + unchecked scope

---

---

<!-- PART: session-resume.md -->

## Session Management and Resume

- **State is CLI-managed.** `RESULTS.json` (current state), `events.jsonl` (append-only, hash-chained),
  `run.json` (phase), and `review_calls.json` are updated after every phase and every review call. The
  old "write PROOF_CHECK_STATE.json at the end" and hand-maintained `PROGRESS.md` are retired.
- **Status and resume.** `proofaudit status --workspace ABS` prints the progress table;
  `proofaudit resume --workspace ABS` returns the first phase that is not terminal and accepted. A
  phase marked done but not accepted is redone; a review call that `RETURNED` but is not `accepted` is
  re-reviewed. Re-entry after a crash starts there, not from a prose note.
- **Staleness.** Each result carries hashes of its statement, source span, and dependency closure.
  `validate` and `resume` detect a changed source (exit code 3, result `STALE`); stale results are
  re-frozen (`freeze --new-revision`) and re-checked, never carried forward. Only the statement gate may
  carry over: a `STALE` unit whose statement text and canonical object are unchanged, and whose stale cause
  is its proof or a dependency, returns to `GATE_PASSED` with `advance --to GATE_PASSED` and is then
  re-checked from `CHECKING`.
- **Parallel shards.** Sub-agents write only per-unit shards to `audit/inbox/`; the main thread merges
  them through the CLI. No two writers touch a shared ledger.
- **One run, one dated report.** A new run writes new dated artifacts; the previous run's artifacts are
  archived read-only and are never fed to a reviewer as context (cross-run freshness). There is no
  cumulative `PROOF_AUDIT.md`.
