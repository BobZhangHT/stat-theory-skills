"""
proof_index.py — mechanical proof-architecture indexer for statistics papers.

Replaces the bash/grep indexing prose in proofcheck Step 1 (Bootstrap) and
Pass 0 (Indexing). Purely mechanical: it builds the inventory and the
dependency graph that the human/model then reasons over. It makes no
judgment about proof correctness.

What it produces
----------------
- Reference mode (single-file vs two-file), driven ONLY by an explicit
  --supplement path. A filename heuristic may emit an INFO hint, nothing more.
- Theorem-like-environment inventory with label, kind, source file and line.
  Environment names are read from \\newtheorem / \\declaretheorem and their
  relatives, restatable and wrapper environments included (tex_theorems.py);
  aliases such as thm/lem/prop/cor/defn and starred forms are handled.
- Proof attribution (proof_attribution.py, the rules the proof audit uses):
  each proof is attached to the result its title names, else to the statement
  it directly follows, else to the result its "Proof of ..." heading names,
  else to the only candidate (INFO attribution_inferred). Text under such a
  heading without a proof environment is a proof too. After the environment,
  text counts when it goes on with the proof or ends it; what is left out is
  listed (proof_end_unclear: WARN when it argues and does not say what it
  belongs to, INFO otherwise). Several candidates give a WARN
  attribution_ambiguous and a title naming an unknown result a WARN
  proof_title_unresolved (it never guesses).
- Dependency edges: `depends_on` (refs the proof USES) versus `mentions`
  (refs in prose such as "is only needed later in Theorem~\\ref{..}" or in
  the proof title). Only depends_on feeds the cycle check.
- Topological layers (Kahn's algorithm) with cycle detection.
- Cross-reference integrity: undefined refs (comma lists, \\cref, \\hyperref,
  \\crefrange all checked per target) and cross-file leaks.
- \\input / \\include are followed (main-file dir first, then the including
  file's dir); a missing file is a WARN, never silent; every unit and finding
  reports its TRUE source file and line.

What it does NOT do
-------------------
- It does not verify any proof, classify strategy, or decide severity.

Exit codes
----------
    0 : indexed cleanly, no FAIL-level finding
    1 : at least one FAIL-level finding (dependency cycle, undefined ref, ...)
    2 : usage or runtime error (missing --main / --supplement, I/O error, ...)

Usage
-----
    uv run python proof_index.py --main paper.tex \\
        --supplement supplement.tex \\
        --supplement-mode separate-self-contained \\
        --json-out audit/proof_index.json \\
        --md-out audit/PROOF_INDEX.md \\
        --freeze-statements audit/statements.json
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import proof_attribution as attribution  # noqa: E402
import proof_index_rules as rules  # noqa: E402
import tex_theorems as tt  # noqa: E402

SCRIPT_VERSION = "1.4.0"

FREEZE_SCHEMA = "proof_index.statements/1"

_INPUT_RE = re.compile(r"\\(?:input|include)\s*\{([^}]+)\}")
_ENV_TOK_RE = re.compile(r"\\(begin|end)\s*\{([^}\n]+)\}")
_LABEL_RE = tt.LABEL_RE


class UsageError(Exception):
    """Invocation problem; maps to exit code 2."""


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class ProofUnit:
    env_type: str          # canonical kind: theorem, lemma, ...
    label: Optional[str]   # first \label OWNED by the environment, if any
    line: int              # line of \begin in its TRUE source file
    summary: str           # first ~80 chars of the statement
    depends_on: list = field(default_factory=list)  # labels its proof USES
    mentions: list = field(default_factory=list)    # labels its proof only mentions
    env_name: str = ""     # environment name as written (thm, lem, theorem*, ...)
    file: str = ""         # true source file (relative to the main file's dir)
    source: str = "main"   # "main" | "supplement"
    line_end: int = 0      # line of \end in its true source file
    starred: bool = False
    proof_attribution: list = field(default_factory=list)  # how proofs were attached


@dataclass
class Finding:
    id: str
    kind: str       # always "mechanical"
    status: str     # PASS | FAIL | WARN | INFO
    severity: str   # CRITICAL | HIGH | MEDIUM | LOW
    message: str
    evidence: dict = field(default_factory=dict)
    fix_hint: Optional[str] = None


def _finding(fid, status, severity, message, evidence=None, fix_hint=None) -> Finding:
    return Finding(id=fid, kind="mechanical", status=status, severity=severity,
                   message=message, evidence=evidence or {}, fix_hint=fix_hint)


@dataclass
class Span:
    name: str
    start: int
    tok_end: int
    body_end: int = 0
    end: int = 0
    closed: bool = False
    labels: list = field(default_factory=list)   # [(label, pos)] owned directly
    title: Optional[str] = None                  # title given in a restatable wrapper
    macro: Optional[str] = None                  # its command, which prints the statement again


@dataclass
class Doc:
    role: str
    root: Path
    text: str
    line_starts: list
    origins: list          # per flat line: (display_file, line_no)
    spans: list = field(default_factory=list)
    files: list = field(default_factory=list)    # display names of all files read
    base: Optional[Path] = None                  # what the display names are relative to
    styles: list = field(default_factory=list)   # texts of the class and style files that lie beside the paper
    imported: dict = field(default_factory=dict)  # name used here -> label of the other document (xr package)
    written: str = ""                            # the text with the imported labels under the names used here
    unread: list = field(default_factory=list)   # what the reader could not follow, for callers that report it

    def declarations(self) -> list:
        """The environments declared in the style files beside the paper and in its text."""
        return [d for t in self.styles for d in tt.declarations(t)] + tt.declarations(self.text)

    def origin(self, pos: int) -> tuple:
        idx = bisect.bisect_right(self.line_starts, pos) - 1
        if idx < 0:
            idx = 0
        return self.origins[idx]


# ---------------------------------------------------------------------------
# Source reading (strict encoding, follows \input / \include)
# ---------------------------------------------------------------------------

def strip_comment(line: str) -> str:
    """Remove a trailing LaTeX comment, respecting \\%, \\\\% and \\verb|..|."""
    i, n = 0, len(line)
    out = []
    while i < n:
        c = line[i]
        if c == "\\":
            if line.startswith("\\verb", i):
                j = i + 5
                if j < n and line[j] == "*":
                    j += 1
                if j < n and not line[j].isalpha() and not line[j].isspace():
                    k = line.find(line[j], j + 1)
                    if k != -1:
                        out.append(line[i:k + 1])
                        i = k + 1
                        continue
            out.append(line[i:i + 2])
            i += 2
            continue
        if c == "%":
            break
        out.append(c)
        i += 1
    return "".join(out)


class SourceReader:
    def __init__(self, root_dir: Path, display_base: Path):
        self.root_dir = root_dir
        self.display_base = display_base
        self.findings: list[Finding] = []
        self.switches: dict = {}            # what the paper says about its conditionals (tt.switches)
        self.read: dict = {}                # path -> text of every file read

    def display(self, p: Path) -> str:
        try:
            return os.path.relpath(str(p), str(self.display_base)).replace("\\", "/")
        except ValueError:
            return str(p).replace("\\", "/")

    def decode(self, path: Path) -> str:
        data = path.read_bytes()
        name = self.display(path)
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = data.decode("gb18030")
                self.findings.append(_finding(
                    "encoding_fallback", "WARN", "MEDIUM",
                    f"{name} is not valid UTF-8; decoded as gb18030.",
                    {"file": name, "encoding": "gb18030"},
                    "Re-save the file as UTF-8 so results do not depend on this guess."))
            except UnicodeDecodeError:
                text = data.decode("utf-8", errors="replace")
                self.findings.append(_finding(
                    "encoding_fallback", "WARN", "HIGH",
                    f"{name} is neither UTF-8 nor gb18030; undecodable bytes were replaced.",
                    {"file": name, "encoding": "utf-8-replace"},
                    "Re-save the file as UTF-8."))
        bad = text.count("\ufffd")
        if bad:
            self.findings.append(_finding(
                "replacement_chars", "WARN", "MEDIUM",
                f"{name} contains {bad} U+FFFD replacement character(s); text was already corrupted.",
                {"file": name, "count": bad},
                "Recover the original text; statements containing U+FFFD cannot be trusted."))
        return text.replace("\r\n", "\n").replace("\r", "\n")

    def _resolve_input(self, name: str, host: Path) -> Optional[Path]:
        bases = [self.root_dir]
        if host.parent != self.root_dir:
            bases.append(host.parent)
        for base in bases:
            cands = [base / name]
            if not name.endswith(".tex"):
                cands.append(base / (name + ".tex"))
            for c in cands:
                if c.is_file():
                    return c.resolve()
        return None

    def expand(self, path: Path, stack: tuple, seen_files: list) -> list:
        """Return flat [(text_line, display_file, lineno)] with \\input inlined."""
        path = path.resolve()
        disp = self.display(path)
        if disp not in seen_files:
            seen_files.append(disp)
        text = self.read[path] = self.decode(path)
        text = tt.blank_spans(text, tt.inactive_spans(text, self.switches, comments=False))
        read = "\n".join(strip_comment(line) for line in text.split("\n"))
        if not stack:                       # the main file of a document says which of its parts are printed
            self.left_out, self.loaders = tt.left_out(read), set()
        defs = tt.loading_commands(read)    # \newcommand{\old}{\input{old}} reads nothing by itself
        self.loaders.update(name for _a, _b, name in defs)
        read = tt.blank_spans(read, [(a, b) for a, b, _name in defs])
        for at, said in tt.other_inputs(read):
            self.findings.append(_finding(
                "input_not_followed", "WARN", "MEDIUM",
                f"{disp}:{read.count(chr(10), 0, at) + 1} '{said}' loads a file that is not read here.",
                {"file": disp, "line": read.count("\n", 0, at) + 1, "name": said},
                "Load the file by \\input{...}: what it states or proves is missing from the index."))
        out = []
        for ln, s in enumerate(read.split("\n"), 1):
            ms = list(_INPUT_RE.finditer(s))
            if not ms:
                out.append((s, disp, ln))
                continue
            last = 0
            for m in ms:
                out.append((s[last:m.start()], disp, ln))
                name = m.group(1).strip()
                if "#" in name or m.group(0).startswith("\\include") and self.left_out(name):
                    last = m.end()
                    continue
                target = self._resolve_input(name, path)
                if target is None:
                    self.findings.append(_finding(
                        "input_not_found", "WARN", "MEDIUM",
                        f"{disp}:{ln} \\input/\\include{{{name}}} could not be resolved "
                        f"(tried the main-file directory, then the including file's directory).",
                        {"file": disp, "line": ln, "name": name},
                        "Check the path; unresolved inputs hide theorems and proofs from the index."))
                elif target in stack:
                    self.findings.append(_finding(
                        "input_cycle", "WARN", "MEDIUM",
                        f"{disp}:{ln} \\input{{{name}}} would include a file already being read.",
                        {"file": disp, "line": ln, "name": name}))
                else:
                    out.extend(self.expand(target, stack + (path,), seen_files))
                last = m.end()
            out.append((s[last:], disp, ln))
        return out

    def read_styles(self, text: str) -> list:
        """Texts of the class and style files that lie beside the paper: they may declare its theorem environments."""
        out, todo, done = [], [text], set()
        while todo:
            for _at, name in tt.style_files(todo.pop()):
                p = (self.root_dir / name).resolve()
                if p in done or not p.is_file() or not p.is_relative_to(self.root_dir.resolve()):
                    continue
                done.add(p)
                out.append(tt.active_source(self.decode(p), self.switches))
                todo.append(out[-1])
        return out

    def build_doc(self, role: str, path: Path) -> Doc:
        seen: list = []
        flat = self.expand(path, (), seen)
        self.switches = tt.switches(self.read.values())
        if self.switches:                   # any file may set a conditional, so its value is known only now
            self.findings.clear()
            seen.clear()
            flat = self.expand(path, (), seen)
        starts, pos = [], 0
        for t, _, _ in flat:
            starts.append(pos)
            pos += len(t) + 1
        text = "\n".join(t for t, _, _ in flat)
        for at, name in tt.uses_of(self.loaders, text):
            file, line = flat[text.count("\n", 0, at)][1:]
            self.findings.append(_finding(
                "input_not_followed", "WARN", "MEDIUM", f"{file}:{line} '{name}' loads a file that is not read here.",
                {"file": file, "line": line, "name": name},
                "Load the file by \\input{...}: what it states or proves is missing from the index."))
        for at, name in tt.open_conditionals(text, self.switches or {}):
            file, line = flat[text.count("\n", 0, at)][1:]
            self.findings.append(_finding(
                "conditional_unsettled", "WARN", "MEDIUM",
                f"{file}:{line} the value of {name} is not settled: what counts is its last plain setting in the preamble, "
                f"or false if there is none, and the text, a group, a definition or another file sets it to something "
                f"else. Both of its branches are read as printed.",
                {"file": file, "line": line, "name": name},
                "See that no result or proof stands in the branch that is not printed."))
        return Doc(role=role, root=path, text=text, line_starts=starts,
                   origins=[(f, l) for _, f, l in flat], files=seen, base=self.display_base,
                   styles=self.read_styles(text))


def plain_references(docs: list) -> None:
    r"""Write in the ordinary way the paper's own commands for labels and references (also those that cite a label
    themselves, see tt.fixed_refs), and the labels that one document imports from the other
    (\externaldocument[S-]{supplement}: \ref{S-a} means \ref{a} there)."""
    sources = [t for d in docs for t in [d.text, *d.styles]]
    commands = tt.key_commands(sources)
    fixed = tt.fixed_refs([tt.plain_keys(t, commands) for t in sources])
    for d in docs:
        d.written = tt.write_fixed(tt.plain_keys(d.text, commands), fixed)
        d.line_starts = [0] + [m.end() for m in re.finditer("\n", d.written)]
    for d, names in zip(docs, tt.imported_labels([(d.root.stem, d.written) for d in docs])):
        d.imported, d.text = names, tt.rename_refs(d.written, names)


def read_tex_source(path: Path, _seen: Optional[set] = None) -> str:
    """Backward-compatible helper: flattened, comment-stripped source text."""
    path = Path(path)
    if not path.exists():
        return ""
    r = SourceReader(path.resolve().parent, path.resolve().parent)
    return r.build_doc("main", path).text


# ---------------------------------------------------------------------------
# Environment parsing
# ---------------------------------------------------------------------------

def _is_theorem(registry: Optional[dict]):
    """Does an environment name hold a theorem-like statement?"""
    reg = registry or {}
    return lambda name: (reg.get(name) or reg.get(name.rstrip("*")) or resolve_kind(None, name)) is not None


def parse_spans(text: str, registry: Optional[dict] = None) -> list:
    """All \\begin..\\end environments (properly nested) with directly-owned labels. Environments inside the
    definition of a command are not the document's; a restatable wrapper counts as the environment it wraps."""
    text = tt.document_text(text, _is_theorem(registry))
    events = []
    for m in _ENV_TOK_RE.finditer(text):
        events.append((m.start(), 0, m))
    for m in _LABEL_RE.finditer(text):
        events.append((m.start(), 1, m))
    events.sort(key=lambda e: (e[0], e[1]))
    spans, stack = [], []
    for pos, typ, m in events:
        if typ == 1:
            if stack:
                stack[-1][1].labels.append((m.group(1).strip(), pos))
            continue
        name = m.group(2).strip()
        if m.group(1) == "begin":
            sp = Span(name=name, start=pos, tok_end=m.end())
            wrapped = tt.restatable_args(text, m.end()) if name in tt.RESTATABLE else None
            if wrapped:
                sp.name, sp.title, sp.macro, sp.tok_end = wrapped.env, wrapped.title, wrapped.macro, wrapped.body_start
            spans.append(sp)
            stack.append((name, sp))
        else:
            idx = next((k for k in range(len(stack) - 1, -1, -1) if stack[k][0] == name), None)
            if idx is None:
                continue
            for _name, sp in stack[idx + 1:]:
                sp.closed = False
                sp.body_end = sp.end = pos
            sp = stack[idx][1]
            sp.closed, sp.body_end, sp.end = True, pos, m.end()
            del stack[idx:]
    for _name, sp in stack:
        sp.closed, sp.body_end, sp.end = False, len(text), len(text)
    return spans


def parse_opt_arg(text: str, i: int, limit: int) -> tuple:
    """Optional [..] argument starting at/after i. Returns (content|None, next_index)."""
    j = i
    while j < limit and text[j] in " \t\n":
        j += 1
    if j < limit and text[j] == "[":
        depth_b = depth_c = 0
        k = j
        while k < limit:
            c = text[k]
            if c == "\\":
                k += 2
                continue
            if c == "{":
                depth_c += 1
            elif c == "}":
                depth_c -= 1
            elif depth_c == 0 and c == "[":
                depth_b += 1
            elif depth_c == 0 and c == "]":
                depth_b -= 1
                if depth_b == 0:
                    return text[j + 1:k], k + 1
            k += 1
    return None, i


def resolve_kind(title: Optional[str], envname: str) -> Optional[str]:
    """Map a theorem title / environment name to a canonical kind (or None)."""
    return tt.resolve_kind(title, envname, rules.KIND_ALIASES, rules.PREFIX_ALIASES, rules.PREFIX_REMAINDER_RE)


def build_registry(docs: list, reader_findings: list, line_of) -> dict:
    """env name -> kind (None = declared but unrecognised). Built-in aliases first."""
    reg: dict = dict(rules.KIND_ALIASES)
    styled = [d for doc in docs for t in doc.styles for d in tt.declarations(t)]
    declared = [(di, d) for di, doc in enumerate(docs) for d in tt.declarations(doc.text)]
    kinds: dict = {}
    for _ in range(2):              # twice: a wrapper may rest on a declaration of the other document
        kinds, unknown = tt.theorem_kinds(styled + [d for _di, d in declared], rules.KIND_ALIASES, rules.PREFIX_ALIASES,
                                          rules.PREFIX_REMAINDER_RE, kinds)
    reg.update(kinds)
    for d in unknown:
        reg[d.name] = None
        if tt.states_no_result(d.title, d.name):
            continue
        di, at = next(((k, d.start) for k, x in declared if x is d), (None, None))
        if di is None:              # declared in a style file: it matters where the paper uses it
            uses = [(k, m.start()) for k, doc in enumerate(docs) for m in re.finditer(
                r"\\begin\s*\{" + re.escape(d.name) + r"\}|\\begin\s*\{restatable\*?\}\s*(?:\[[^\]]*\])?\s*\{"
                + re.escape(d.name) + r"\}", doc.text)]
            if not uses:
                continue
            di, at = uses[0]
        f, ln = docs[di].origin(at)
        title = d.title if d.title is not None or not d.bases else d.bases[0]
        reader_findings.append(_finding(
            "unknown_theorem_env", "WARN", "LOW",
            f"{f}:{ln} theorem-like environment '{d.name}' (title {title!r}) is not a recognised "
            f"kind; its instances are NOT indexed.",
            {"file": f, "line": ln, "env_name": d.name, "title": title},
            "Add a recognised title (Theorem/Lemma/...) or extend env_aliases in enums.json."))
    return reg


# ---------------------------------------------------------------------------
# References
# ---------------------------------------------------------------------------

def iter_refs(text: str, lo: int = 0, hi: Optional[int] = None) -> list:
    """All (pos, target) label references in text[lo:hi], comma lists split."""
    return [(a, k) for a, _b, k in tt.iter_refs(text, lo, hi)]


def all_labels(source: str) -> set:
    return {m.group(1).strip() for m in _LABEL_RE.finditer(source)}


_SENT_END = re.compile(r"[.;:?!](?=\s)")


def is_mention(text: str, pos: int, lo: int, hi: int) -> bool:
    before = text[max(lo, pos - 200):pos]
    cuts = list(_SENT_END.finditer(before))
    if cuts:
        before = before[cuts[-1].end():]
    after = text[pos:min(hi, pos + 300)]
    m = _SENT_END.search(after)
    if m:
        if after[m.start()] == "?":
            # A rhetorical question ("special case of X? No; we do not use it.")
            # continues into the next clause.
            end = m
            for _ in range(2):
                nxt = _SENT_END.search(after, end.end())
                if nxt is None:
                    end = None
                    break
                end = nxt
            after = after if end is None else after[:end.start()]
        else:
            after = after[:m.start()]
    for pat in rules.MENTION_BEFORE_PATTERNS:
        if re.search(pat, before, re.I):
            return True
    sentence = before + after
    for pat in rules.MENTION_SENTENCE_PATTERNS:
        if re.search(pat, sentence, re.I):
            return True
    return False


# ---------------------------------------------------------------------------
# Unit indexing
# ---------------------------------------------------------------------------

@dataclass
class UnitRec:
    unit: ProofUnit
    doc_idx: int
    span: Span
    kind: str
    body: str


def unnumbered_envs(docs: list) -> dict:
    """environment name -> declared title, for the environments of the paper that print no number."""
    return tt.unnumbered([d for doc in docs for d in doc.declarations()])


def index_units(doc: Doc, doc_idx: int, registry: dict, findings: list, unnumbered=()) -> list:
    recs = []
    for sp in doc.spans:
        base = sp.name.rstrip("*")
        kind = registry.get(sp.name, registry.get(base))
        if kind is None or sp.name in ("proof",):
            continue
        if kind not in rules.THEOREM_ENVIRONMENTS:
            continue
        f, line = doc.origin(sp.start)
        _, line_end = doc.origin(max(sp.body_end, sp.start))
        body = doc.text[sp.tok_end:sp.body_end]
        label = sp.labels[0][0] if sp.labels else None
        opt, after = parse_opt_arg(doc.text, sp.tok_end, sp.body_end)
        sp.title = sp.title if sp.title is not None else opt
        summ_src = doc.text[after:sp.body_end] if opt is not None else body
        summ_src = re.sub(r"\\label\s*\{[^}]+\}", "", summ_src)
        summary = re.sub(r"\s+", " ", summ_src).strip()[:80]
        if not sp.closed:
            findings.append(_finding(
                "unclosed_environment", "WARN", "MEDIUM",
                f"{f}:{line} \\begin{{{sp.name}}} has no matching \\end.",
                {"file": f, "line": line, "env_name": sp.name}))
        unit = ProofUnit(env_type=kind, label=label, line=line, summary=summary,
                         env_name=sp.name, file=f, source=doc.role, line_end=line_end,
                         starred=sp.name.endswith("*") or sp.name in unnumbered)
        recs.append(UnitRec(unit=unit, doc_idx=doc_idx, span=sp, kind=kind, body=body))
    return recs


@dataclass
class ProofRec:
    """A proof environment, or the text under a "Proof of ..." heading (span.name is then empty)."""
    doc_idx: int
    span: Span
    title: Optional[str]
    title_end: int
    owners: list = field(default_factory=list)   # indices into all unit recs
    how: str = ""               # explicit-title, nearest-unproved, heading-title, sole-unproved; ambiguous, orphan,
    #                             unresolved-title, empty (credited to nobody); part (of the proof around it)
    candidates: list = field(default_factory=list)
    sketch: bool = False        # titled as a sketch or outline: attributed, but proves nothing
    ranges: list = field(default_factory=list)   # its own text: results and proofs in between left out
    foreign: list = field(default_factory=list)  # owners in the other document of a separate pair
    named: tuple = ()           # labels its title gives for what it proves

    def body(self, text: str) -> str:
        return "\n".join(text[a:b] for a, b in self.ranges)


class _View:
    """A Doc as proof_attribution reads it."""

    def __init__(self, k: int, doc: Doc, text: str):
        self.k, self.doc, self.role, self.text = k, doc, doc.role, text

    def at(self, path, pos):
        return pos if path == self.k else None

    def where(self, pos):
        return self.k, pos

    def lines(self, lo, hi):
        """The range as "file:first-last", one entry for each file it passes through."""
        spots: list = []
        for part in self.text[lo:hi].split("\n"):
            if part.strip():
                f, line = self.doc.origin(lo)
                if spots and spots[-1][0] == f:
                    spots[-1][2] = line
                else:
                    spots.append([f, line, line])
            lo += len(part) + 1
        return ", ".join(attribution.line_range(*s) for s in spots)


HOW = {"title": "explicit-title", "adjacent": "nearest-unproved", "nearest": "nearest-unproved",
       "heading": "heading-title", "only": "sole-unproved"}


def read_numbering(docs: list, recs: list, aux: Optional[dict] = None) -> dict:
    """role -> what the printed numbers of that document rest on: its .aux (given, else beside the source)."""
    out: dict = {}
    for di, d in enumerate(docs):
        out[d.role] = tt.printed_numbering(
            [(r.kind, r.unit.label, r.unit.starred) for r in recs if r.doc_idx == di],
            [m.group(1).strip() for m in _LABEL_RE.finditer(d.text)],
            (aux or {}).get(d.role) or d.root.with_suffix(".aux"),
            [d.base / f for f in d.files] if d.base else [d.root])
    return out


def attribute_proofs(docs: list, recs: list, known: set, findings: list, registry: Optional[dict] = None,
                     numbering: Optional[dict] = None, foreign: Optional[dict] = None) -> list:
    """Attach proofs to the units they prove (proof_attribution.py) and compute depends_on / mentions."""
    texts = [tt.document_text(d.text, _is_theorem(registry)) for d in docs]
    names: dict = {}
    for d in docs:
        names.update(tt.proof_environments(d.declarations()))
    proofs: list = []
    for di, doc in enumerate(docs):
        for sp in doc.spans:
            base = sp.name.rstrip("*")
            if base not in names or resolve_kind(None, sp.name):
                continue
            title, after = tt.proof_head(doc.text, base, sp.tok_end, sp.body_end, names[base])
            t = tt.proof_title(title)
            proofs.append(ProofRec(doc_idx=di, span=sp, title=title, title_end=after,
                                   sketch=bool(t and t.sketch), ranges=[(after, sp.body_end)]))
    proofs.sort(key=lambda p: (p.doc_idx, p.span.start))

    units = [{"unit_id": i, "kind": r.kind, "label": r.unit.label, "title": r.span.title, "env": r.span.name,
              "source_path": r.doc_idx,
              "char_start": r.span.start, "char_end": max(r.span.end, r.span.body_end)} for i, r in enumerate(recs)]
    raw = [{"source_path": p.doc_idx, "char_start": p.span.start, "char_end": max(p.span.end, p.span.body_end),
            "body_start": p.title_end, "body_end": p.span.body_end, "opt": p.title} for p in proofs]
    labels = [{"label": m.group(1).strip(), "path": di, "pos": m.start()}
              for di, t in enumerate(texts) for m in _LABEL_RE.finditer(t)]
    anchors = [(di, m.start(), m.end(), i) for i, r in enumerate(recs) if r.span.macro for di, t in enumerate(texts)
               for m in re.finditer(r"\\" + re.escape(r.span.macro) + r"\*?(?![A-Za-z@*])", t)]
    found = attribution.attribute(units, raw, labels, [_View(di, d, texts[di]) for di, d in enumerate(docs)],
                                  numbering or {}, anchors, foreign, unnumbered=unnumbered_envs(docs))
    for x in found.loose:
        pr = proofs[x.proof]
        pr.how = {"ambiguous": "ambiguous", "orphan": "orphan", "title": "unresolved-title", "empty": "empty",
                  "under an unresolved heading": "unresolved-title"}.get(x.via, "part")
        pr.candidates = list(x.candidates)
    for b in found.blocks:
        if b.proof is not None:
            pr = proofs[b.proof]
        else:                       # text under a heading; the proof environments it takes in are "part"
            pr = ProofRec(doc_idx=b.doc, title=b.title, title_end=b.body[0][0], ranges=list(b.body), span=Span(
                name="", start=b.start, tok_end=b.body[0][0], body_end=b.end, end=b.end, closed=True))
            proofs.append(pr)
        pr.how, pr.candidates, pr.uses, pr.sketch = HOW[b.via], list(b.candidates), b.uses, b.sketch
        pr.owners = [o for o in b.owners if isinstance(o, int)]
        pr.foreign = [o for o in b.owners if not isinstance(o, int)]
    proofs.sort(key=lambda p: (p.doc_idx, p.span.start))

    # findings + dependency edges
    named = lambda ids: ", ".join(str(recs[i].unit.label or f"{recs[i].unit.file}:{recs[i].unit.line}")
                                  for i in ids if isinstance(i, int))
    for x in found.problems:
        f, ln = docs[x["doc"]].origin(x["pos"])
        where = {"file": f, "line": ln, "title": x["title"], "reason": x["reason"]}
        if x["code"] == "proof_title_unresolved":
            credit = "credited only to " + named(x["credits"]) if x["credits"] else "credited to nobody"
            findings.append(_finding(
                "proof_title_unresolved", "WARN", "MEDIUM",
                f"{f}:{ln} the proof titled '{x['title']}' is {credit}: {x['reason']}.", where,
                "Name the result by \\ref, or compile so that its printed number can be read from the .aux."))
        elif x["code"] == "proof_end_unclear":
            findings.append(_finding(
                "proof_end_unclear", "WARN" if x["credits"] else "INFO", "MEDIUM" if x["credits"] else "LOW",
                f"{f}:{ln} under '{x['title']}': {x['reason']}.", where,
                "If this text belongs to the proof, move the end of the environment behind it; if it is a comment on the "
                "proof, nothing is needed."))
        elif x["code"] == "proof_without_argument":
            findings.append(_finding(
                "proof_without_argument", "WARN", "MEDIUM",
                f"{f}:{ln} the proof{' of ' + named(x['candidates']) if x['candidates'] else ''} {x['reason']}; "
                f"no other proof was found.", where, "Write the proof, or say where it stands."))
        elif x["code"] == "restatement_differs":
            findings.append(_finding(
                "restatement_differs", "WARN", "MEDIUM",
                f"{f}:{ln} '{x['title']}': {x['reason']} ({named(x['candidates'])} has no proof of its own).", where,
                "Print the statement again in the same words, or give each version its proof."))
    for pr in proofs:
        doc = docs[pr.doc_idx]
        f, ln = doc.origin(pr.span.start)
        if pr.how in ("part", "unresolved-title", "empty"):
            continue
        if pr.candidates:
            said = "cannot be attributed to a single result" if pr.how == "ambiguous" else \
                "is attributed to the last of the statements before it and may prove them all"
            findings.append(_finding(
                "attribution_ambiguous", "WARN", "MEDIUM",
                f"{f}:{ln} proof block {said} ({len(pr.candidates)} unproved candidates)"
                + ("; its references were NOT used as edges." if pr.how == "ambiguous" else "."),
                {"file": f, "line": ln,
                 "candidates": [recs[i].unit.label or f"{recs[i].unit.file}:{recs[i].unit.line}"
                                for i in pr.candidates]},
                "Give the proof an explicit title: \\begin{proof}[Proof of Theorem~\\ref{...}]."))
        if pr.how == "ambiguous":
            continue
        if pr.how == "orphan":
            findings.append(_finding(
                "proof_without_statement", "WARN", "LOW",
                f"{f}:{ln} proof block has no unproved theorem-like statement to attach to.",
                {"file": f, "line": ln},
                "Add an explicit title naming the result, or check for a missing statement."))
            continue
        if pr.how == "sole-unproved" and pr.owners:      # an owner in the other document is the caller's to report
            o = recs[pr.owners[0]].unit
            findings.append(_finding(
                "attribution_inferred", "INFO", "LOW",
                f"{f}:{ln} proof block attributed by elimination to "
                f"{o.label or o.file + ':' + str(o.line)} (the only unproved result).",
                {"file": f, "line": ln, "owner": o.label}))
        owner_labels = {recs[i].unit.label for i in pr.owners if recs[i].unit.label}
        used, mentioned = set(), set()
        for lo, hi in pr.ranges:
            for pos, t in iter_refs(texts[pr.doc_idx], lo, hi):
                if t not in known or t in owner_labels:
                    continue
                (mentioned if is_mention(doc.text, pos, lo, hi) else used).add(t)
        used |= {t for t in pr.uses if t in known and t not in owner_labels}         # "Proof of Theorem 2 using Lemma 1"
        if pr.sketch and any(set(o.owners) & set(pr.owners) and not o.sketch for o in proofs):
            mentioned |= used           # a sketch stands for the proof only while there is no full one
            used = set()
        mentioned -= used
        for i in pr.owners:
            u = recs[i].unit
            u.depends_on = sorted(set(u.depends_on) | used)
            u.mentions = sorted((set(u.mentions) | mentioned) - set(u.depends_on))
            u.proof_attribution.append(pr.how + (" (sketch)" if pr.sketch else ""))
    return proofs


# ---------------------------------------------------------------------------
# Topological layering (Kahn) with cycle detection
# ---------------------------------------------------------------------------

def topological_layers(units: list) -> tuple:
    """Return (layers, cycle_labels). Only depends_on edges participate."""
    label_to_deps = {}
    for u in units:
        if u.label:
            label_to_deps[u.label] = [d for d in u.depends_on if d != u.label]
    indexed = set(label_to_deps.keys())
    for lab in label_to_deps:
        label_to_deps[lab] = [d for d in label_to_deps[lab] if d in indexed]

    remaining = dict(label_to_deps)
    layers = []
    placed: set = set()
    while remaining:
        ready = [lab for lab, deps in remaining.items() if all(d in placed for d in deps)]
        if not ready:
            return layers, sorted(remaining.keys())
        ready.sort()
        layers.append(ready)
        for lab in ready:
            placed.add(lab)
            del remaining[lab]
    return layers, []


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def check_undefined_refs(docs: list, supplement_mode: str) -> list:
    findings = []
    own = [all_labels(d.text) for d in docs]
    for di, doc in enumerate(docs):
        other = set()
        for dj, labs in enumerate(own):
            if dj != di:
                other |= labs
        for pos, target in iter_refs(doc.written or doc.text):
            f, line = doc.origin(pos)
            if target in own[di] or target in doc.imported:
                continue
            ev = {"file": f, "line": line, "target": target, "source": doc.role}
            if target in other:
                if supplement_mode == "separate-self-contained":
                    findings.append(_finding(
                        "cross_file_ref_leak", "FAIL", "HIGH",
                        f"{f}:{line} \\ref{{{target}}} resolves only via the other file; under "
                        f"separate-self-contained this is '??' on standalone compile.",
                        ev, "Use a textual reference (e.g., 'Theorem 1 of the main paper')."))
                continue
            findings.append(_finding(
                "undefined_ref", "FAIL", "HIGH",
                f"{f}:{line} \\ref{{{target}}} has no matching \\label.",
                ev, "Add the \\label or correct the \\ref key."))
    return findings


def check_cycle(cycle_labels: list) -> list:
    if not cycle_labels:
        return []
    return [_finding(
        "dependency_cycle", "FAIL", "CRITICAL",
        "A dependency cycle was detected among proof units; the proof order is not well-founded.",
        {"units_in_or_below_cycle": cycle_labels},
        "Break the circular dependency; one of these proofs must not rely on another.")]


def check_unlabeled_units(units: list) -> list:
    findings = []
    for u in units:
        if u.label is None:
            findings.append(_finding(
                "unlabeled_environment", "WARN", "LOW",
                f"{u.env_type} at {u.file}:{u.line} has no \\label; it cannot be a dependency target.",
                {"env_type": u.env_type, "file": u.file, "line": u.line, "summary": u.summary},
                "Add a \\label if other results cite this one."))
    return findings


def detect_reference_mode(main_path: Path, supplement_path: Optional[Path]) -> str:
    """Explicit --supplement is authoritative; there is no filename heuristic here."""
    return "two-file" if supplement_path is not None and supplement_path.exists() else "single-file"


def supplement_name_hint(main_path: Path, closure_files: list, base: Path) -> list:
    """Sibling files that look like a supplement (hint only)."""
    done = {Path(base / f).resolve() for f in closure_files}
    done.add(main_path.resolve())
    hits = []
    for s in sorted(main_path.parent.glob("*.tex")):
        if s.resolve() in done:
            continue
        if re.search(rules.SUPPLEMENT_NAME_RE, s.stem, re.I):
            hits.append(s.name)
    return hits


# ---------------------------------------------------------------------------
# Statement freeze
# ---------------------------------------------------------------------------

def build_statements(recs: list) -> list:
    out = []
    for r in recs:
        u = r.unit
        body = r.body.replace("\r\n", "\n").replace("\r", "\n")
        out.append({
            "result_id": u.label,
            "kind": u.env_type,
            "env_name": u.env_name,
            "source": u.source,
            "file": u.file,
            "line_start": u.line,
            "line_end": u.line_end,
            "body": body,
            "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        })
    return out


def render_freeze(statements: list, context: dict) -> str:
    return json.dumps({
        "schema": FREEZE_SCHEMA,
        "script_version": context["script_version"],
        "rules_digest": context["rules_digest"],
        "main": context["main"],
        "supplement": context["supplement"],
        "statements": statements,
    }, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def render_json(units, layers, findings, context) -> str:
    prov = {k: v for k, v in context.items() if k != "statements"}
    return json.dumps({
        "provenance": prov,
        "reference_mode": context["reference_mode"],
        "inventory": [asdict(u) for u in units],
        "topological_layers": layers,
        "findings": [asdict(f) for f in findings],
        "statements": context.get("statements", []),
        "summary": _summarize(findings),
    }, indent=2, ensure_ascii=False)


def _cell(s: str) -> str:
    return s.replace("|", "\\|")


def render_markdown(units, layers, findings, context) -> str:
    lines = ["# Proof Index", ""]
    lines.append(f"- Script version: `{context['script_version']}`")
    lines.append(f"- Rules version: `{context['rules_version']}`")
    lines.append(f"- Rules digest: `{context['rules_digest']}`")
    lines.append(f"- Reference mode: `{context['reference_mode']}`")
    lines.append(f"- Supplement mode: `{context['supplement_mode']}`")
    lines.append("")
    s = _summarize(findings)
    lines.append("## Summary")
    lines.append(f"- Indexed units: {len(units)}")
    lines.append(f"- Mechanical FAIL: {s['FAIL']}")
    lines.append(f"- Mechanical WARN: {s['WARN']}")
    lines.append(f"- Topological layers: {len(layers)}")
    lines.append("")
    lines.append("## Proof Unit Inventory")
    lines.append("")
    lines.append("| Type | Label | File:Line | Depends on | Mentions | Summary |")
    lines.append("|---|---|---|---|---|---|")
    for u in units:
        deps = ", ".join(u.depends_on) if u.depends_on else "-"
        ment = ", ".join(u.mentions) if u.mentions else "-"
        label = u.label or "(unlabeled)"
        lines.append(f"| {u.env_type} | `{label}` | {u.file}:{u.line} | {_cell(deps)} | "
                     f"{_cell(ment)} | {_cell(u.summary)} |")
    lines.append("")
    lines.append("## Suggested Check Order (topological layers)")
    lines.append("")
    if layers:
        for k, layer in enumerate(layers):
            lines.append(f"- Layer {k}: {', '.join('`' + l + '`' for l in layer)}")
    else:
        lines.append("- (no labeled inter-unit dependencies found)")
    lines.append("")
    if findings:
        lines.append("## Findings")
        lines.append("")
        for f in findings:
            lines.append(f"### `{f.id}` [{f.status} / {f.severity}]")
            lines.append("")
            lines.append(f.message)
            if f.evidence:
                lines.append("")
                for k, v in f.evidence.items():
                    lines.append(f"- `{k}`: `{v}`")
            if f.fix_hint:
                lines.append("")
                lines.append(f"Fix: {f.fix_hint}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _summarize(findings) -> dict:
    out = {"PASS": 0, "FAIL": 0, "WARN": 0, "INFO": 0}
    for f in findings:
        out[f.status] = out.get(f.status, 0) + 1
    return out


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def compute_rules_digest() -> str:
    """sha256 over script body, rules file and the two parsing modules, CRLF->LF normalized (16 hex chars)."""
    parts = []
    for p in (Path(__file__).resolve(), HERE / "proof_index_rules.py", HERE / "proof_attribution.py",
              HERE / "tex_theorems.py"):
        if not p.exists():
            return "unknown"
        parts.append(p.read_bytes().replace(b"\r\n", b"\n"))
    return hashlib.sha256(b"\n--proof_index_rules.py--\n".join(parts)).hexdigest()[:16]


def _dedupe(findings: list) -> list:
    seen, out = set(), []
    for f in findings:
        key = (f.id, json.dumps(f.evidence, sort_keys=True, default=str), f.message)
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


def run_index(args) -> tuple:
    main_path = Path(args.main).resolve()
    if not main_path.exists():
        raise FileNotFoundError(f"Main file not found: {main_path}")
    supp_arg = getattr(args, "supplement", None)
    supplement_path = Path(supp_arg).resolve() if supp_arg else None
    if supplement_path is not None:
        if not supplement_path.is_file():
            raise FileNotFoundError(f"Supplement file not found: {supplement_path}")
        if supplement_path == main_path:
            raise UsageError("--supplement must differ from --main")

    findings: list = []
    mode = getattr(args, "supplement_mode", None)
    if supplement_path is not None and mode is None:
        mode = "separate-self-contained"
        findings.append(_finding(
            "supplement_mode_defaulted", "INFO", "LOW",
            "--supplement given without --supplement-mode; assuming separate-self-contained "
            "(cross-file \\ref counts as a leak). Pass --supplement-mode linked-appendix to relax."))
    if mode is None:
        mode = "none"
    if supplement_path is None and mode != "none":
        findings.append(_finding(
            "supplement_mode_without_supplement", "WARN", "LOW",
            f"--supplement-mode {mode} was given but no --supplement; the mode has no effect."))

    base = main_path.parent
    reader_main = SourceReader(main_path.parent, base)
    docs = [reader_main.build_doc("main", main_path)]
    findings += reader_main.findings
    if supplement_path is not None:
        reader_supp = SourceReader(supplement_path.parent, base)
        docs.append(reader_supp.build_doc("supplement", supplement_path))
        findings += reader_supp.findings
    ref_mode = detect_reference_mode(main_path, supplement_path)

    if supplement_path is None:
        hits = supplement_name_hint(main_path, docs[0].files, base)
        if hits:
            findings.append(_finding(
                "supplement_hint", "INFO", "LOW",
                f"Files that look like a supplement were found next to the main file but "
                f"--supplement was not given: {', '.join(hits)}.",
                {"files": hits},
                "Pass --supplement <file> to index it and enable the cross-file checks."))

    plain_references(docs)
    registry = build_registry(docs, findings, None)
    for d in docs:
        d.spans = parse_spans(d.text, registry)

    recs: list = []
    for di, d in enumerate(docs):
        recs += index_units(d, di, registry, findings, unnumbered_envs(docs))
    units = [r.unit for r in recs]

    known: set = set()
    for d in docs:
        known |= all_labels(d.text)
    aux = {"main": getattr(args, "main_aux", None), "supplement": getattr(args, "supplement_aux", None)}
    attribute_proofs(docs, recs, known, findings, registry, read_numbering(docs, recs, aux))

    layers, cycle = topological_layers(units)

    findings += check_undefined_refs(docs, mode)
    findings += check_cycle(cycle)
    findings += check_unlabeled_units(units)
    findings = _dedupe(findings)

    context = {
        "script_version": SCRIPT_VERSION,
        "rules_version": rules.RULES_VERSION,
        "rules_digest": compute_rules_digest(),
        "reference_mode": ref_mode,
        "supplement_mode": mode,
        "main": str(main_path),
        "supplement": str(supplement_path) if supplement_path else None,
        "files": [f for d in docs for f in d.files],
        "statements": build_statements(recs),
    }
    return units, layers, findings, context


_EPILOG = """\
--freeze-statements PATH writes a JSON file (schema "proof_index.statements/1"):
  {"schema", "script_version", "rules_digest", "main", "supplement",
   "statements": [ {result_id, kind, env_name, source, file, line_start,
                    line_end, body, sha256}, ... ]}
One entry per theorem-like unit, in document order (main file first).
  result_id   the first \\label owned by the environment (null if unlabeled)
  kind        canonical kind: theorem, lemma, proposition, corollary, ...
  source      "main" or "supplement";  file/line_*: TRUE source file and lines
  body        LaTeX between \\begin{env} and \\end{env} (optional [title] kept),
              LaTeX comments removed, newlines normalized to LF
  sha256      hex sha256 of body encoded as UTF-8
The same list is also present as the "statements" key of --json-out.

Exit codes: 0 clean, 1 FAIL-level findings, 2 usage/runtime error.
"""


def _stdio_utf8() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv=None) -> int:
    _stdio_utf8()
    p = argparse.ArgumentParser(
        description="Mechanical proof-architecture indexer.",
        epilog=_EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--main", required=True)
    p.add_argument("--supplement", default=None,
                   help="Supplement .tex file. Explicit and authoritative: it alone makes "
                        "reference_mode two-file. A path that does not exist is an error (exit 2).")
    p.add_argument("--supplement-mode",
                   choices=["separate-self-contained", "linked-appendix", "none"],
                   default=None,
                   help="Default: separate-self-contained when --supplement is given, else none.")
    p.add_argument("--main-aux", default=None, metavar="AUX",
                   help="Compiled .aux of the main file, for proofs titled by printed number "
                        "(default: beside the source).")
    p.add_argument("--supplement-aux", default=None, metavar="AUX")
    p.add_argument("--json-out", default=None)
    p.add_argument("--md-out", default=None)
    p.add_argument("--freeze-statements", default=None, metavar="PATH",
                   help="Write per-unit verbatim statements + sha256 to PATH (see below).")
    try:
        args = p.parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else (0 if e.code is None else 2)

    try:
        units, layers, findings, context = run_index(args)
        json_payload = render_json(units, layers, findings, context)
        md_payload = render_markdown(units, layers, findings, context)

        if args.json_out:
            Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json_out).write_text(json_payload, encoding="utf-8")
        if args.md_out:
            Path(args.md_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.md_out).write_text(md_payload, encoding="utf-8")
        if args.freeze_statements:
            Path(args.freeze_statements).parent.mkdir(parents=True, exist_ok=True)
            Path(args.freeze_statements).write_text(
                render_freeze(context["statements"], context), encoding="utf-8")
        if not args.json_out and not args.md_out and not args.freeze_statements:
            print(json_payload)
    except (FileNotFoundError, UsageError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: unexpected: {type(e).__name__}: {e}", file=sys.stderr)
        return 2

    return 1 if any(f.status == "FAIL" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
