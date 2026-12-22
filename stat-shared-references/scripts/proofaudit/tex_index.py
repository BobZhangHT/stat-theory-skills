"""Conservative LaTeX scanner: theorem-like environments, proofs, labels, refs, dependency graph.

Fail-closed policy: nested theorem-like environments, unmatched environments and duplicate labels
are reported as INDEX_AMBIGUOUS instead of being guessed.
"""
import re
from pathlib import Path

import proof_attribution as attribution          # which text proves which result
import tex_theorems as tt                        # declarations, restatable, proof titles: shared by every indexer

from .codec import canonical_sha256, semantic_normalize, sha256_bytes
from .registry import ENUMS

# Theorem-kind sets (finding #22). enums.json keys `inventory_kinds` (every kind that is indexed and may be
# cited, e.g. remark/example) and `auditable_kinds` (kinds that get an audit verdict) are read when present;
# otherwise the built-ins below apply. Module attributes are read at call time so tests can override them.
BUILTIN_INVENTORY_KINDS = list(ENUMS["theorem_kinds"])
INVENTORY_KINDS = list(ENUMS.get("inventory_kinds") or BUILTIN_INVENTORY_KINDS)
AUDITABLE_KINDS = list(ENUMS.get("auditable_kinds") or [])
# Environment-alias table (R2 #14): ONE table, enums.json `env_aliases` (+ `env_alias_prefixes` /
# `env_alias_prefix_remainder`), shared with proof_index_rules.py. The built-in copy is a fallback only and
# every use of it is reported through ALIAS_WARNINGS (scan_sources turns it into a freeze warning).
BUILTIN_ENV_ALIASES = {
    "thm": "theorem", "theo": "theorem", "thrm": "theorem", "lem": "lemma", "lemm": "lemma",
    "prop": "proposition", "propo": "proposition", "prp": "proposition", "cor": "corollary", "coro": "corollary",
    "corol": "corollary", "defn": "definition", "def": "definition", "dfn": "definition", "defi": "definition",
    "defin": "definition", "ass": "assumption", "assump": "assumption", "asm": "assumption",
    "assum": "assumption", "asmp": "assumption", "assumptions": "assumption", "cond": "condition",
    "conj": "conjecture", "hyp": "hypothesis", "hypo": "hypothesis", "clm": "claim", "fct": "fact",
    "propty": "property", "rem": "remark", "rmk": "remark", "rema": "remark", "ex": "example", "exa": "example",
    "exmp": "example", "exam": "example", "observation": "claim", "obs": "claim", "result": "proposition",
    "axiom": "assumption"}
BUILTIN_PREFIXES = ["theorem", "lemma", "proposition", "corollary", "conjecture", "definition", "assumption",
                    "hypothesis", "remark", "thm", "lem"]
BUILTIN_PREFIX_REMAINDER = r"^(?:[A-Za-z]|\d+|app|main|supp|bis|prime)?$"
ALIAS_WARNINGS = []


def _load_alias_table():
    tbl = ENUMS.get("env_aliases")
    if isinstance(tbl, dict) and tbl:
        return (dict(tbl), list(ENUMS.get("env_alias_prefixes") or BUILTIN_PREFIXES),
                ENUMS.get("env_alias_prefix_remainder") or BUILTIN_PREFIX_REMAINDER, "enums.json")
    msg = "enums.json has no env_aliases table: using the built-in alias copy (WARN: may disagree with proof_index)"
    ALIAS_WARNINGS.append({"code": "env_aliases_builtin_fallback", "message": msg})
    import sys
    sys.stderr.write("WARN: proofaudit.tex_index: " + msg + "\n")
    return dict(BUILTIN_ENV_ALIASES), list(BUILTIN_PREFIXES), BUILTIN_PREFIX_REMAINDER, "builtin"


ENV_ALIASES, ENV_ALIAS_PREFIXES, ENV_ALIAS_PREFIX_REMAINDER, ALIAS_SOURCE = _load_alias_table()
find_macro_defs = tt.find_macro_defs
INVENTORY_ONLY_ALIASES = {}      # kept for API compatibility: remark/example aliases now live in env_aliases


def alias_kind(word):
    """Canonical kind for an environment name / title word via the shared table (exact alias or canonical name,
    or canonical-name-with-short-suffix like thmA); None when unknown. Honours the active INVENTORY_KINDS."""
    base = word.rstrip("*")
    name = base.lower()
    k = name if name in INVENTORY_KINDS else (ENV_ALIASES.get(name) or INVENTORY_ONLY_ALIASES.get(name))
    if k is None:
        for pre in sorted(ENV_ALIAS_PREFIXES, key=len, reverse=True):
            if name.startswith(pre) and re.match(ENV_ALIAS_PREFIX_REMAINDER, base[len(pre):]):
                k = pre if pre in INVENTORY_KINDS else ENV_ALIASES.get(pre)
                break
    return k if k in INVENTORY_KINDS else None


def kind_sets():
    """Which kind sets are active and which enums.json keys are missing (for reporting / contract checks)."""
    missing = [k for k in ("inventory_kinds", "auditable_kinds") if not ENUMS.get(k)]
    return {"inventory_kinds": list(INVENTORY_KINDS), "auditable_kinds": list(AUDITABLE_KINDS),
            "inventory_from_enums": bool(ENUMS.get("inventory_kinds")),
            "auditable_from_enums": bool(ENUMS.get("auditable_kinds")), "missing_enum_keys": missing}


VERBATIM_ENVS = {"verbatim", "verbatim*", "lstlisting", "minted", "comment"}
TOKEN_RE = re.compile(r"\\(begin|end)\s*\{\s*([^{}]+?)\s*\}")
LABEL_RE = tt.LABEL_RE
INPUT_RE = re.compile(r"\\(?:input|include)\s*\{([^{}]+)\}")
DISPLAY_ENVS = {"equation", "equation*", "align", "align*", "gather", "gather*", "multline", "multline*",
                "eqnarray", "eqnarray*", "split", "aligned", "cases", "array", "tabular", "figure", "table"}


def mask_comments(text):
    out = []
    for line in text.split("\n"):
        i, n = 0, len(line)
        cut = None
        while i < n:
            ch = line[i]
            if ch == "\\":
                if line.startswith("\\verb", i) and not (i + 5 < n and line[i + 5].isalpha()):
                    j = i + 5
                    if j < n and line[j] == "*":
                        j += 1
                    if j < n:
                        k = line.find(line[j], j + 1)
                        i = (k + 1) if k >= 0 else n
                        continue
                i += 2
                continue
            if ch == "%":
                cut = i
                break
            i += 1
        out.append(line if cut is None else line[:cut] + " " * (n - cut))
    return "\n".join(out)


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def kind_of(envname, extra):
    if envname in extra:
        return extra[envname]
    base = envname.rstrip("*")
    return extra[base] if base in extra else alias_kind(base)


def _aliases():
    """The alias table restricted to the active inventory kinds, canonical names included."""
    table = {k: k for k in INVENTORY_KINDS}
    table.update((a, k) for a, k in {**ENV_ALIASES, **INVENTORY_ONLY_ALIASES}.items() if k in INVENTORY_KINDS)
    return table


def discover_theorem_envs(text, known=None, switches=None):
    """({environment name: kind}, warnings) from the declarations of one file; `known` holds the kinds found in
    other files (a wrapper environment may be built on one of them). A declaration of unknown kind is reported
    unless its title says that it states no result (notation, algorithm, step, ...)."""
    kinds, unknown = tt.theorem_kinds(tt.declarations(tt.active_source(text, switches)), _aliases(), ENV_ALIAS_PREFIXES,
                                      ENV_ALIAS_PREFIX_REMAINDER, known)
    warns = [{"code": "unknown_theorem_env", "env": d.name, "title": (d.title or "").strip().lower()}
             for d in unknown if not tt.states_no_result(d.title, d.name)]
    return kinds, warns


def discover_proof_envs(text, switches=None):
    """{environment name: default title or None} of the environments that hold proofs."""
    return tt.proof_environments(tt.declarations(tt.active_source(text, switches)))


def discover_unnumbered(texts, switches=None):
    """{environment name: declared title} of the environments that print no number, over all files of the paper."""
    return tt.unnumbered([d for t in texts for d in tt.declarations(tt.active_source(t, switches))])


def tokenize_envs(masked):
    """Yield ('begin'|'end', name, start, end). Skips verbatim-like bodies."""
    toks = []
    pos = 0
    while True:
        m = TOKEN_RE.search(masked, pos)
        if not m:
            break
        kind, name = m.group(1), m.group(2)
        if kind == "begin" and name in VERBATIM_ENVS:
            endpat = "\\end{%s}" % name
            j = masked.find(endpat, m.end())
            pos = (j + len(endpat)) if j >= 0 else len(masked)
            continue
        toks.append((kind, name, m.start(), m.end()))
        pos = m.end()
    return toks


def parse_env_tree(masked):
    """Return (blocks, problems). block = dict(name, start, end, body_start, body_end, depth, parent)."""
    stack, blocks, problems = [], [], []
    for kind, name, s, e in tokenize_envs(masked):
        if kind == "begin":
            stack.append({"name": name, "start": s, "body_start": e})
        else:
            # find matching begin
            j = len(stack) - 1
            while j >= 0 and stack[j]["name"] != name:
                j -= 1
            if j < 0:
                problems.append({"code": "unmatched_end", "env": name, "pos": s})
                continue
            for dropped in stack[j + 1:]:
                problems.append({"code": "unmatched_begin", "env": dropped["name"], "pos": dropped["start"]})
            top = stack[j]
            del stack[j:]
            blocks.append({"name": name, "start": top["start"], "end": e, "body_start": top["body_start"],
                           "body_end": s, "depth": len(stack)})
    for rest in stack:
        problems.append({"code": "unmatched_begin", "env": rest["name"], "pos": rest["start"]})
    blocks.sort(key=lambda b: (b["start"], -b["end"]))
    return blocks, problems


def _children(block, blocks):
    return [b for b in blocks if b is not block and b["start"] >= block["body_start"] and b["end"] <= block["body_end"]]


def split_optional(masked, body_start, body_end):
    """If body starts with [..] return (title, content_start)."""
    i = body_start
    while i < body_end and masked[i] in " \t\n":
        i += 1
    if i < body_end and masked[i] == "[":
        depth, j = 0, i
        while j < body_end:
            if masked[j] == "[":
                depth += 1
            elif masked[j] == "]":
                depth -= 1
                if depth == 0:
                    return masked[i + 1:j], j + 1
            j += 1
    return None, body_start


def extract_refs(masked, offset=0, fixed=None):
    """The references of a text, those of the paper's own commands that cite a label themselves (`fixed`) included."""
    return [{"label": lab, "pos": offset + a, "end": offset + b}
            for a, b, lab in sorted(tt.iter_refs(masked) + tt.fixed_uses(masked, fixed or {}), key=lambda r: r[0])]


def theorem_macros(masked, extra):
    """tt.theorem_macros for the environments that `extra` and the alias table know."""
    return tt.theorem_macros(masked, lambda name: kind_of(name, extra))


def extract_file(rel_path, text, extra_envs=None, proof_envs=None, hidden_macros=None, unknown_envs=None,
                 switches=None, plain=None, fixed=None):
    """Scan one normalized file. Returns dict(units, proofs, labels, refs, warnings, ambiguities, anchors).
    switches: what the paper says about its conditionals (tt.switches); text in a dead branch is not read.
    plain: writes the paper's own label and reference commands, and the labels it imports, in the ordinary way.
    fixed: its commands that cite a label themselves (tt.fixed_refs)."""
    extra, warns = discover_theorem_envs(text, extra_envs, switches)
    proof_names = dict(discover_proof_envs(text, switches), **(proof_envs or {}))
    raw_masked = tt.active_source(text, switches)
    raw_masked = plain(raw_masked) if plain else raw_masked
    masked = tt.document_text(raw_masked, lambda name: kind_of(name, extra))
    blocks, problems = parse_env_tree(masked)
    ambiguities = [dict(p, path=rel_path, line=line_of(text, p["pos"]), code="INDEX_AMBIGUOUS:" + p["code"])
                   for p in problems]

    def report(code, pos, **more):
        ambiguities.append(dict(more, code="INDEX_AMBIGUOUS:" + code, path=rel_path, line=line_of(text, pos)))
    units, proofs, ordinal_by_kind = [], [], {}
    wrapped = {}
    for b in blocks:
        if b["name"] in tt.RESTATABLE:
            r = tt.restatable_args(masked, b["body_start"], b["body_end"])
            if r is None:
                report("restatable_unreadable", b["start"], env=b["name"])
            else:
                wrapped[b["start"]] = r

    def block_kind(b):
        r = wrapped.get(b["start"])
        return kind_of(r.env if r else b["name"], extra)
    thm_blocks = [b for b in blocks if block_kind(b)]
    macros = {}
    for b in thm_blocks:
        parent_thm = [p for p in thm_blocks if p is not b and p["start"] <= b["start"] and p["end"] >= b["end"]]
        if parent_thm:
            report("nested_theorem_env", b["start"], env=b["name"])
            continue
        r = wrapped.get(b["start"])
        kind = block_kind(b)
        if INPUT_RE.search(masked, b["body_start"], b["body_end"]):     # its text would not be frozen with it
            report("statement_in_other_file", b["start"], env=b["name"])
        title, cstart = (r.title, r.body_start) if r else split_optional(masked, b["body_start"], b["body_end"])
        kids = _children(b, blocks)
        own = [m.group(1).strip() for lo, hi in ((cstart, b["body_end"]), (b["body_start"], cstart))
               for m in LABEL_RE.finditer(masked, lo, hi) if not any(k["start"] <= m.start() < k["end"] for k in kids)]
        n = ordinal_by_kind.get(kind, 0) + 1
        ordinal_by_kind[kind] = n
        units.append({
            "kind": kind, "env": r.env if r else b["name"], "label": own[0] if own else None, "title": title,
            "source_path": rel_path, "ordinal_in_kind": n,
            "char_start": b["start"], "char_end": b["end"],
            "line_start": line_of(text, b["start"]), "line_end": line_of(text, b["end"] - 1),
            "verbatim_latex": text[b["start"]:b["end"]],
            "refs": [r_["label"] for r_ in extract_refs(masked[b["body_start"]:b["body_end"]], 0, fixed)],
        })
        if r:
            macros[r.macro] = len(units) - 1
    # a command that stores one statement prints it again wherever it is used
    for d in theorem_macros(raw_masked, extra)[1]:
        inside = [i for i, u in enumerate(units) if d["start"] <= u["char_start"] < d["end"]]
        if len(inside) == 1:
            macros[d["name"].lstrip("\\")] = inside[0]
    unknown = dict(unknown_envs or {}, **{w["env"].rstrip("*"): w["title"] for w in warns})
    _check_coverage(masked, blocks, thm_blocks, len(units), unknown, proof_names, hidden_macros or {}, report,
                    {k: r.env for k, r in wrapped.items()})
    for b in blocks:
        base = b["name"].rstrip("*")
        if base not in proof_names:
            continue
        opt, cstart = tt.proof_head(masked, base, b["body_start"], b["body_end"], proof_names[base])
        opt = tt.write_fixed(opt, fixed) if opt and fixed else opt
        body = masked[cstart:b["body_end"]]
        proofs.append({
            "source_path": rel_path, "char_start": b["start"], "char_end": b["end"],
            "line_start": line_of(text, b["start"]), "line_end": line_of(text, b["end"] - 1),
            "opt": opt,
            "opt_refs": [r["label"] for r in extract_refs(opt or "")],
            "body_start": cstart, "body_end": b["body_end"],
            "refs": [r["label"] for r in extract_refs(body, 0, fixed)],
            "sha256_input": text[b["start"]:b["end"]],
        })
    labels = []
    for m in LABEL_RE.finditer(masked):
        labels.append({"label": m.group(1).strip(), "path": rel_path, "line": line_of(text, m.start()),
                       "pos": m.start()})
    refs = [{"label": r["label"], "path": rel_path, "line": line_of(text, r["pos"])} for r in extract_refs(masked, 0, fixed)]
    return {"units": units, "proofs": proofs, "labels": labels, "refs": refs, "warnings": warns,
            "ambiguities": ambiguities, "extra_envs": extra, "text": masked, "restated_by": macros}


_LAYOUT_ENVS = {"document", "abstract", "equation", "align", "alignat", "gather", "multline", "eqnarray", "flalign",
                "displaymath", "math", "split", "aligned", "cases", "array", "tabular", "tabularx", "figure", "table",
                "center", "flushleft", "flushright", "itemize", "enumerate", "description", "list", "quote", "quotation",
                "minipage", "algorithm", "algorithmic", "algorithm2e", "tikzpicture", "appendix", "appendices",
                "subequations", "supplement", "acks", "frontmatter", "keyword", "keywords", "small", "footnotesize",
                "spacing", "singlespace", "doublespace", "adjustwidth", "landscape", "multicols", "threeparttable"}


def _check_coverage(masked, blocks, thm_blocks, n_units, unknown, proof_names, hidden_macros, report, wrapped):
    """Compare the index with the source: every theorem-like environment must be a unit. Reports a declared
    environment of unknown kind that the text uses (also inside a restatable wrapper; `wrapped` maps the place of
    a wrapper to the environment in it), an environment that a proof follows at once, a theorem hidden
    behind a command, and a count of \\begin commands that the environment tree does not account for."""
    seen, starts = set(), {b["start"]: b for b in blocks}

    def effective(b):
        return wrapped.get(b["start"], b["name"]).rstrip("*")
    for b in blocks:
        base = effective(b)
        if b in thm_blocks or base in proof_names or base in _LAYOUT_ENVS or base in seen:
            continue
        if any(b["start"] <= t["start"] and t["end"] <= b["end"] for t in thm_blocks):
            continue                                    # a box around an indexed theorem
        nxt = starts.get(tt.skip_ws(masked, b["end"]))
        proved = nxt is not None and nxt["name"].rstrip("*") in proof_names and not tt.states_no_result(None, base)
        if base in unknown or proved:
            seen.add(base)
            report("theorem_env_unindexed", b["start"], env=wrapped.get(b["start"], b["name"]), title=unknown.get(base),
                   uses=sum(1 for x in blocks if effective(x) == base))
    names = {b["name"] for b in thm_blocks}
    begun = len([1 for kind, name, _s, _e in tokenize_envs(masked) if kind == "begin" and name in names])
    if begun != len(thm_blocks):
        report("theorem_count_mismatch", 0, in_source=begun, in_index=len(thm_blocks), nested=len(thm_blocks) - n_units)
    for name, env in sorted(hidden_macros.items()):
        m = re.search(re.escape(name) + r"(?![A-Za-z@])", masked)
        if m:
            report("theorem_env_in_macro", m.start(), macro=name, env=env)


STYLE_SUFFIXES = (".sty", ".cls")


def is_style_path(path):
    return str(path).lower().endswith(STYLE_SUFFIXES)


def discover_inputs(main_abs, read_text, root=None, links=None, switches=None):
    r"""Follow \input/\include from main (resolved against the main dir, then the including dir).

    With `root` (the workspace directory) it also follows workspace-local \usepackage / \RequirePackage /
    \documentclass / \LoadClass into .sty / .cls files (R2 #12): a macro or theorem environment declared there
    is part of the audited source. Only files that resolve INSIDE `root` (safepaths.contained: resolved
    relative_to, no symlink/junction component) are followed; a system package simply has no local file and is
    skipped, a local path that escapes the workspace is skipped with a closure_path_rejected warning.

    read_text(path) -> normalized text. `links`, a dict, receives {file: [(start, end, input file)]}. An \input in
    a branch that `switches` or the source itself turns off is not followed, nor an \include that the \includeonly
    of the main file leaves out (warning include_left_out). A file loaded in another way is reported
    (input_not_followed).
    Returns (ordered abs paths incl. main, warnings)."""
    main_abs = Path(main_abs)
    order, seen, warns, loaders, bodies = [], set(), [], set(), []
    left_out = tt.left_out(tt.active_source(read_text(main_abs), switches))

    def inside(c, name, including, line):
        if root is None:
            return False
        from . import safepaths
        try:
            safepaths.contained(root, c, "source closure file")
            return True
        except Exception as exc:  # noqa: BLE001 - any containment failure rejects the file
            warns.append({"code": "closure_path_rejected", "name": name, "including_file": str(including),
                          "line": line, "reason": getattr(exc, "message", str(exc))})
            return False

    def visit(path):
        key = str(path.resolve())
        if key in seen:
            return
        seen.add(key)
        order.append(path.resolve())
        masked = tt.active_source(read_text(path), switches)
        defs = tt.loading_commands(masked)              # \newcommand{\old}{\input{old}} reads nothing by itself
        loaders.update(name for _a, _b, name in defs)
        masked = tt.blank_spans(masked, [(a, b) for a, b, _name in defs])
        bodies.append((path, masked))
        for m in INPUT_RE.finditer(masked):
            name = m.group(1).strip()
            if m.group(0).startswith("\\include") and left_out(name):
                warns.append({"code": "include_left_out", "name": name, "including_file": str(path),
                              "line": line_of(masked, m.start())})
                continue
            cands = []
            for base in (main_abs.parent, path.parent):
                p = base / name
                cands.append(p)
                if p.suffix != ".tex":
                    cands.append(base / (name + ".tex"))
            found = next((c for c in cands if c.is_file()), None)
            if found is None:
                warns.append({"code": "input_not_found", "name": name, "including_file": str(path),
                              "line": line_of(masked, m.start())})
            else:
                if links is not None:
                    links.setdefault(path.resolve(), []).append((m.start(), m.end(), found.resolve()))
                visit(found)
        warns.extend({"code": "input_not_followed", "name": said, "including_file": str(path), "line": line_of(masked, at)}
                     for at, said in tt.other_inputs(masked))
        if root is None:
            return
        for at, name in tt.style_files(masked):
            for base in (main_abs.parent, path.parent):
                c = base / name
                try:
                    hit = c.is_file()
                except OSError:
                    hit = False
                if hit:
                    if inside(c, name, path, line_of(masked, at)):
                        visit(c)
                    break

    visit(main_abs)
    warns.extend({"code": "input_not_followed", "name": name, "including_file": str(path), "line": line_of(body, at)}
                 for path, body in bodies if not is_style_path(path) for at, name in tt.uses_of(loaders, body))
    return order, warns


def tarjan_scc(nodes, deps):
    index, low, onstack, stack, out = {}, {}, set(), [], []
    counter = [0]

    def strong(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        onstack.add(v)
        for w in deps.get(v, ()):
            if w not in index:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in onstack:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                onstack.discard(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1:
                out.append(sorted(comp))

    for n in sorted(nodes):
        if n not in index:
            strong(n)
    return sorted(out)


def build_graph(units, proofs, all_labels, all_refs, sha_fn, sem_fn=None, layout=None):
    """units: list of dicts with unit_id,label,kind,source_path,refs,char range;
    proofs: list of raw proofs; layout: the documents in reading order, their texts and printed numbers, and the
    proofs whose place was given by hand (see freeze.scan_sources). Returns graph dict (no semantic edges)."""
    label_to_unit = {}
    dup = []
    label_defs = {}
    for l in all_labels:
        label_defs.setdefault(l["label"], []).append(l)
    for lab, defs in label_defs.items():
        if len(defs) > 1:
            dup.append({"label": lab, "locations": [{"path": d["path"], "line": d["line"]} for d in defs]})
    for u in units:
        if u.get("label") and u["label"] not in label_to_unit:
            label_to_unit[u["label"]] = u["unit_id"]
    by_id = {u["unit_id"]: u for u in units}
    docs, texts, raw = layout["docs"], layout["texts"], layout["raw"]
    anchors = [(path, m.start(), m.end(), u["unit_id"]) for u in units for name in u.get("printed_by", ())
               for path in texts for m in re.finditer(r"\\" + re.escape(name) + r"\*?(?![A-Za-z@*])", texts[path])]
    given = {uid: places for key, places in layout.get("given", {}).items()
             for uid in [key if key in by_id else label_to_unit.get(key)] if uid}
    found = attribution.attribute(units, proofs, all_labels, docs, layout["numbering"], anchors, given=given,
                                  unnumbered=layout.get("unnumbered"))
    ambiguous = []
    for a in found.problems:
        path, pos = docs[a["doc"]].where(a["pos"])
        ambiguous.append({"code": "INDEX_AMBIGUOUS:" + a["code"], "path": path, "line": line_of(raw[path], pos),
                          "title": a["title"], "reason": a["reason"], "candidates": list(a["candidates"]),
                          "credits": list(a["credits"])})
    proofs_by_unit = {}
    typed, between = _typed_reader(layout["numbering"], label_to_unit), _between(units, docs, label_to_unit, layout)
    for b in found.blocks:
        text = _proof_text(b, docs, texts, raw, typed, by_id, between, layout.get("fixed"))
        for uid in b.owners:
            proofs_by_unit.setdefault(uid, []).append(text)
    # Secondary labels (an equation, item or step labelled inside a unit's statement or inside a proof) resolve to
    # the unit that owns them. A reference into a statement is an ordinary dependency on that unit; a reference
    # into a proof is a proof_ref: the citing unit relies on the proof text, so a proof change reaches it. Where
    # proofs lie inside one another (a lemma proved within a section that proves a theorem) the smallest one owns
    # the label.
    secondary, steps = {lab: (uid, None) for lab, uid in found.in_statement.items()}, {}
    for lab, defs in label_defs.items():
        if lab in label_to_unit or lab in secondary or len(defs) != 1 or defs[0].get("pos") is None:
            continue
        path, pos = defs[0]["path"], defs[0]["pos"]
        holding = [(b - a, uid, n) for uid, ps in proofs_by_unit.items() for n, p in enumerate(ps)
                   for q, a, b in p["segments"] if q == path and a <= pos < b]
        if holding:
            _size, uid, n = min(holding)
            secondary[lab] = (uid, "proof_ref")
            steps[lab] = (uid, proofs_by_unit[uid][n], path, pos)
    # A sketch stands for the proof only while the paper gives no full one.
    for ps in proofs_by_unit.values():
        if not all(p["sketch"] for p in ps):
            for p in ps:
                p["idle"] = p["sketch"]
    edges, seen = [], {}

    def add(frm, to, where, et=None, uses=True, step=None):
        if frm == to:                   # a proof that cites its own result: see self_citations
            return
        tkind = by_id[to]["kind"]
        et = et or ("definition_dependency" if tkind == "definition" else
                    "assumption_dependency" if tkind in ("assumption", "condition", "hypothesis") else "syntactic_ref")
        key = (frm, to, et, where)
        if key not in seen:
            seen[key] = {"from": frm, "to": to, "type": et, "provenance": "syntactic", "where": where}
            edges.append(seen[key])
            if where == "proof":
                seen[key]["uses"] = uses
        elif uses and where == "proof":
            seen[key]["uses"] = True
        if step and uses:
            seen[key].setdefault("steps", [])
            seen[key]["steps"] = sorted(set(seen[key]["steps"]) | {step})

    def resolve(frm, lab, where, uses=True):
        if lab in label_to_unit:
            add(frm, label_to_unit[lab], where, None, uses)
        elif lab in secondary:
            to, et = secondary[lab]
            add(frm, to, where, et, uses, lab if et == "proof_ref" and where == "proof" else None)

    def names_only(proof, lab, role):
        joint = label_to_unit.get(lab) in proof["owners"]           # one text that proves both: "to prove Theorem 2"
        return role is not None if joint else role == "names"

    for u in units:
        for lab in u["refs"]:
            resolve(u["unit_id"], lab, "statement")
        for a, b, first, last in tt.ref_ranges(texts[u["source_path"]], u["char_start"], u["char_end"]):
            for uid in between(first, last):
                add(u["unit_id"], uid, "statement")
        for p in proofs_by_unit.get(u["unit_id"], []):
            for lab, _pos, _path, role, say in () if p["idle"] else p["cites"]:     # nothing rests on a sketch that is
                if lab is not None:                                                 # not needed
                    resolve(u["unit_id"], lab, "proof", uses=not names_only(p, lab, role))
                elif say[0].startswith(IN_RANGE):
                    add(u["unit_id"], say[1][0], "proof", uses=role != "names")
    edges.sort(key=lambda e: (e["from"], e["to"], e["type"], e["where"]))
    deps = {}
    for e in edges:
        deps.setdefault(e["from"], set()).add(e["to"])
    cycles = tarjan_scc([u["unit_id"] for u in units], deps)
    # A display inside a proof rests on what that proof cited before it, not on what it cites later.
    def spot(path, pos):
        return next((k, d.at(path, pos)) for k, d in enumerate(docs) if path in d.paths)
    proof_steps = {}
    for lab in sorted({x for e in edges for x in e.get("steps", ())}):
        uid, proof, path, pos = steps[lab]
        here = spot(path, pos)
        proof_steps[lab] = {"unit_id": uid, "rests_on": sorted({
            label_to_unit.get(c) or "#" + c for c, cpos, cpath, role, _say in proof["cites"]
            if c is not None and (label_to_unit.get(c, uid) != uid or c in steps and c != lab)
            and spot(cpath, cpos) < here and not names_only(proof, c, role)})}
    proof_cycles = inference_cycles([u["unit_id"] for u in units], edges, proof_steps)
    self_cited = []
    for u in units:
        for p in proofs_by_unit.get(u["unit_id"], []):
            for lab, pos, path, role, say in p["cites"]:    # by its label, a label inside its statement, or in words
                own = u["unit_id"] in (label_to_unit.get(lab), found.in_statement.get(lab)) if lab is not None \
                    else u["unit_id"] in say[1]
                if own and role is None and not p["idle"]:
                    line, name = line_of(raw[path], pos), lab if lab is not None else say[0]
                    last = self_cited[-1] if self_cited else {"unit_id": None}
                    if last["unit_id"] == u["unit_id"] and (last["path"], last["line"]) == (path, line):
                        if name not in last["label"].split(", "):
                            last["label"] += ", " + name    # one line, one answer
                        continue
                    n = last["n"] + 1 if last["unit_id"] == u["unit_id"] else 1
                    self_cited.append({"unit_id": u["unit_id"], "n": n, "label": name, "path": path, "line": line,
                                       "text": raw[path].split("\n")[line - 1].strip()[:200]})
    ring, carried = {uid: k for k, c in enumerate(proof_cycles) for uid in c}, []
    for frm in (u["unit_id"] for u in units if u["unit_id"] in ring):
        for p in proofs_by_unit.get(frm, []):               # the places that make the proofs of a cycle rest on one another
            for lab, pos, path, role, say in () if p["idle"] else p["cites"]:
                to = (label_to_unit.get(lab) or secondary.get(lab, (None,))[0]) if lab is not None else \
                    say[1][0] if say[0].startswith(IN_RANGE) else None
                if to != frm and ring.get(to) == ring[frm] and not (names_only(p, lab, role) if lab else role == "names"):
                    line = line_of(raw[path], pos)
                    row = {"from": frm, "to": to, "path": path, "line": line,
                           "text": raw[path].split("\n")[line - 1].strip()[:200]}
                    carried += [row] if row not in carried else []
    unread = {(path, line_of(raw[path], pos), say[2]) for ps in proofs_by_unit.values() for p in ps
              for lab, pos, path, _role, say in p["cites"] if lab is None and say[2] and not p["idle"]}
    undefined = sorted({(r["path"], r["line"], r["label"]) for r in all_refs if r["label"] not in label_defs})
    nodes = []
    for u in units:
        ps = proofs_by_unit.get(u["unit_id"], [])
        nodes.append({
            "unit_id": u["unit_id"], "label": u.get("label"), "kind": u["kind"], "source_path": u["source_path"],
            "proof_spans": [{"path": q, "line_start": line_of(raw[q], a), "line_end": line_of(raw[q], b - 1),
                             "char_start": a, "char_end": b} for p in ps for q, a, b in p["segments"]],
            "proof_via": [p["via"] for p in ps],
            "proof_sha256": sha_fn("\n".join(p["sha256_input"] for p in ps)) if ps else None,
        })
        if sem_fn is not None:   # comment/whitespace-insensitive proof fingerprint + dependency tokens
            ptxt = "\n".join(p["sha256_input"] for p in ps)
            nodes[-1]["statement_semantic_sha256"] = sem_fn(u["verbatim_latex"])
            nodes[-1]["proof_semantic_sha256"] = sem_fn(ptxt) if ps else None
            nodes[-1]["proof_cs"] = control_tokens(ptxt) if ps else []
            nodes[-1]["proof_words"] = text_words(ptxt) if ps else []
            nodes[-1]["proof_mentions_assumption"] = mentions_assumption(ptxt) if ps else False
    return {
        "schema_version": "2.0", "nodes": nodes, "edges": edges, "cycles": cycles, "proof_cycles": proof_cycles,
        "proof_steps": proof_steps,
        "duplicate_labels": sorted(dup, key=lambda d: d["label"]),
        "undefined_refs": [{"path": a, "line": b, "label": c} for a, b, c in undefined],
        "ambiguous_proofs": ambiguous,
        "self_citations": self_cited,
        "cycle_citations": carried,
        "unread_numbers": [{"path": a, "line": b, "text": c} for a, b, c in sorted(unread)],
        "unproved": [{"unit_id": u["unit_id"], "label": u.get("label"), "kind": u["kind"], "path": u["source_path"],
                      "line": u["line_start"], "sketch_only": bool(proofs_by_unit.get(u["unit_id"]))}
                     for u in units if u["kind"] in attribution.PROVABLE
                     and all(p["sketch"] for p in proofs_by_unit.get(u["unit_id"], ()))],
    }


def _carries(edge):
    """Does a proof rest on what this edge points to?"""
    return edge.get("where") == "proof" and edge.get("uses", True) or edge.get("provenance") == "semantic" \
        and edge["type"] in ("semantic_dependency", "hardcoded_reference")


def inference_cycles(unit_ids, edges, steps=None, mention_only=()):
    """Results whose proofs rest on one another: strongly connected sets over what the proofs use and the recorded
    semantic dependencies. A citation inside a statement ("under the conditions of Theorem 1") does not make one
    result rest on another, and neither does citing a display of another proof that was established before the
    result came in: `steps` maps such a display to its unit and to what that proof cited before it.
    mention_only: (from, to) pairs recorded as naming a result without using it."""
    steps = steps or {}
    deps = {"#" + lab: {x for x in s["rests_on"] if (x[1:] in steps if x.startswith("#")
                                                     else (s["unit_id"], x) not in mention_only)}
            for lab, s in steps.items()}
    for e in edges:
        if _carries(e) and (e["from"], e["to"]) not in mention_only:
            deps.setdefault(e["from"], set()).update(["#" + x for x in e.get("steps", ())] or [e["to"]])
    found = [{steps[x[1:]]["unit_id"] if x.startswith("#") else x for x in comp}
             for comp in tarjan_scc(list(unit_ids) + ["#" + lab for lab in steps], deps)]
    return sorted(sorted(c) for c in found if len(c) > 1)


def mention_only(graph, semantic_edges):
    """{(from, to)}: citations recorded as naming a result without resting on what it says. A record binds the text
    of the citing result (statement and proof); once that changes it no longer counts."""
    now = {n["unit_id"]: text_binding(n) for n in graph.get("nodes", [])}
    return {(e["from"], e["to"]) for e in semantic_edges.get("edges", [])
            if e["type"] == "mention_only" and {k: e.get(k) for k in BINDING} == now.get(e["from"])}


BINDING = ("statement_semantic_sha256", "proof_semantic_sha256")


def text_binding(node):
    return {k: node.get(k) for k in BINDING}


def unit_files(graph, unit_id):
    """The files that hold a result: its statement and every part of its proof."""
    node = next((n for n in graph.get("nodes", []) if n["unit_id"] == unit_id), None) or {}
    return sorted({p for p in [node.get("source_path")] + [s["path"] for s in node.get("proof_spans") or []] if p})


class Cycle(list):
    """The results (unit ids) of one proof cycle. `key`: a hash of which proof uses which result, and of the proofs. A
    decision about this cycle carries the key, so that it does not pass for one about another cycle of these results."""
    key = None


def open_cycles(graph, semantic_edges):
    """Results whose proofs rest on one another ([Cycle]), counting the recorded semantic dependencies and leaving out
    the citations recorded as mention_only. Empty for a graph frozen before proofs carried this information."""
    if "proof_cycles" not in graph:
        return []
    edges, named = list(graph["edges"]) + list(semantic_edges.get("edges", [])), mention_only(graph, semantic_edges)
    proofs, out = {n["unit_id"]: n.get("proof_semantic_sha256") for n in graph["nodes"]}, []
    for ring in inference_cycles(list(proofs), edges, graph.get("proof_steps"), named):
        out.append(Cycle(ring))
        uses = {(e["from"], e["to"]) for e in edges if e["from"] in ring and e["to"] in ring and _carries(e)} - named
        out[-1].key = canonical_sha256([sorted(uses), [[u, proofs[u]] for u in ring]])
    return out


def _typed_reader(numbering, label_to_unit):
    """typed(kind, number, main_paper, role of the document) -> (label or None, may it be any result of its kind):
    what a number typed by hand names, read from the compiled .aux."""
    seen = {}

    def typed(kind, number, main_paper, role):
        k = (kind, number, main_paper, role)
        if k not in seen:
            local = numbering.get("supplement") if role == "supplement" else None
            hit, why = tt.printed_owner(kind, number, main_paper, numbering.get("main"), local, attribution.PROVABLE)
            seen[k] = (hit[1], False) if hit and hit[1] in label_to_unit else \
                (None, hit is None and not why.startswith("no %s is printed" % kind))
        return seen[k]
    return typed


IN_RANGE = "in the range "              # how a citation reads that names a result between the ends of \crefrange


def _between(units, docs, label_to_unit, layout):
    r"""between(first, last) -> the results of the same kind that are printed between two labels of a \crefrange."""
    places, by_id = {}, {u["unit_id"]: u for u in units}
    for u in units:
        k = next((k for k, d in enumerate(docs) if u["source_path"] in d.paths), None)
        places[u["unit_id"]] = (k, docs[k].at(u["source_path"], u["char_start"])) if k is not None else (None, 0)

    def between(first, last):
        a, b = label_to_unit.get(first), label_to_unit.get(last)
        if a is None or b is None or places[a][0] != places[b][0] or by_id[a]["kind"] != by_id[b]["kind"]:
            return []
        return [x for x, at in places.items() if places[a] < at < places[b] and by_id[x]["kind"] == by_id[a]["kind"]
                and not by_id[x]["env"].endswith("*") and by_id[x]["env"] not in (layout.get("unnumbered") or ())]
    return between


_SELF_RE = re.compile(r"\b(?:by|from|using|via|apply(?:ing)?|invok(?:e|ing)|recall(?:ing)?|thanks\s+to|because\s+of|since|in\s+view\s+"
                      r"of)\s+(?:(?:this|the\s+present|the\s+current|our)\s+(?P<a>[A-Za-z]+)|the\s+(?P<b>[A-Za-z]+)(?:\s+itself)?"
                      r"(?=\s*(?:[.,;:]|\\end)))", re.I)


def _proof_text(block, docs, texts, raw, typed, by_id, between, fixed=None):
    """A proof block as file segments, the text that is hashed, and its citations [(label or None, offset, file, role,
    (words, units it may name, the unread number or None) when there is no label)]: references, numbers typed by hand,
    "by this theorem", and what the title cites as a premise ("using Lemma 2")."""
    doc = docs[block.doc]
    segs = [x for a, b in block.ranges for x in doc.segments(a, b)]
    cites = []

    def by_number(kind, number, main, pos, path, role):
        lab, open_ = typed(kind, number, main, doc.role)
        if lab is None and not open_:
            return
        same = tuple(o for o in block.owners if by_id[o]["kind"] == kind)
        cites.append((lab, pos, path, role, None if lab is not None else (
            "%s %s (typed by hand, not readable)" % (kind, number), same, "%s %s" % (kind.capitalize(), number))))
    for x, y in block.head:
        q, a, _b = next(iter(doc.segments(x, y)), (None, 0, 0))
        for s, e, first, last in tt.ref_ranges(texts[q], a, _b) if q else ():
            for uid in between(first, last) if {first, last} & set(block.uses) else ():
                cites.append((None, s, q, None, (IN_RANGE + " ".join(texts[q][s:e].split()), (uid,), None)))
        for lab in block.uses if q else ():
            cites.append((lab, max([r["pos"] for r in extract_refs(texts[q][a:_b], a, fixed) if r["label"] == lab], default=a),
                          q, None, None))
        for kind, number, main in block.uses_typed if q else ():
            by_number(kind, number, main, a, q, None)
    for x, y in block.body:
        for q, a, b in doc.segments(x, y):
            text = texts[q]
            for r in extract_refs(text[a:b], a, fixed):
                cites.append((r["label"], r["pos"], q, _citation_role(text, a, b, r["pos"], r["end"]), None))
            for s, e, first, last in tt.ref_ranges(text, a, b):
                for uid in between(first, last):
                    say = (IN_RANGE + " ".join(text[s:e].split()), (uid,), None)
                    cites.append((None, s, q, _citation_role(text, a, b, s, e), say))
            for s, e, kind, number, main in tt.typed_refs(text, a, b):
                by_number(kind, number, main, s, q, _citation_role(text, a, b, s, e))
            for m in _SELF_RE.finditer(text, a, b):
                word = (m.group("a") or m.group("b")).lower()
                same = tuple(o for o in block.owners if by_id[o]["kind"] == word)
                if same:
                    cites.append((None, m.start(), q, None, (" ".join(m.group(0).split()), same, None)))
    cites.sort(key=lambda c: doc.at(c[2], c[1]) or 0)
    return {"segments": segs, "via": block.via, "sketch": block.sketch, "owners": block.owners, "idle": False,
            "sha256_input": "\n".join(raw[q][a:b] for q, a, b in segs), "cites": cites}


# A proof may name its own result to say what is being proved ("this completes the proof of Theorem 1", "it remains
# to show Theorem 1(ii)") or under which conditions and notation ("the constants of Theorem 1"). It may also use the
# result, or a part of it, as a premise. What decides is the last telling word before the citation: "prove",
# "conclude", "conditions of" name it; "by", "using", "from" use it, and so do "shown in", "stated in" and "given by".
# Whatever is not clearly a naming is reported and the local check has to classify it.
_AIMS = (r"(?:proofs?|prov(?:es?|ing)|establish(?:es|ing)?|show(?:s|ing)?|complet(?:es?|ing)|conclud(?:es?|ing)|"
         r"demonstrat(?:es?|ing)|verif(?:y|ies|ying)|deriv(?:es?|ing)|deduc(?:es?|ing)|obtain(?:s|ing)?|"
         r"finish(?:es|ing)?|turn\s+to|return\s+to|yield(?:s|ing)?|giv(?:es?|ing)|impl(?:y|ies|ying)|(?:proved|proven|"
         r"established|shown|showed|completed|concluded|demonstrated|verified|derived|deduced|obtained|finished|yielded|"
         r"implied)(?!\s+(?:\w+\s+)?(?:in|at|under|through|by|from|via|with)\b))")
_FRAMES = (r"(?:(?:conditions?|assumptions?|hypothes[ie]s|premises?|settings?|setup|notations?|constants?|definitions?|"
           r"parameters?|regimes?|context)\s+(?:of|in|from|for|to)|(?:defined|introduced|specified|imposed)\s+(?:in|by))")
_NAMING = re.compile(r"\b(?:" + _AIMS + r"|" + _FRAMES + r")\b", re.I)
_BY_ITS_PROOF = re.compile(r"\b(?:by|from|via|using)\s+(?:the\s+)?$", re.I)
_USING = re.compile(
    r"\b(?:by|using|uses?|used|from|since|because|due\s+to|in\s+view\s+of|thanks\s+to|according\s+to|via|"
    r"apply(?:ing)?|applie[sd]|application\s+of|invok(?:e[sd]?|ing)|combin(?:e[sd]?|ing)|with|together|recalling|as)\b", re.I)
_NAMED_AFTER = re.compile(
    r"[\s,~]*(?:\([ivxabc\d]+\)\s*)?(?:(?:now|thus|then|therefore|hence|also|directly|immediately|itself)\s+)*"
    r"(?:follows?|(?:is|are)\s+(?:\w+\s+)?(?:proved|proven|established|complete[d]?|shown|verified|obtained))"
    r"(?![A-Za-z])", re.I)


_PROOF_EDGE_RE = re.compile(r"\\(?:begin|end)\s*\{\s*proof[^{}]*\}", re.I)


def _citation_role(text, lo, hi, pos, end):
    """What the citation text[pos:end] inside a proof does, read from the words of its sentence: "names" (says what
    is proved or where a condition stands, and no word of use comes before it), "closes" (the naming word is the
    last telling one: "By Lemma 2, this completes the proof of Theorem 1"), or None (it may use the result)."""
    before = _PROOF_EDGE_RE.sub(" . ", text[max(lo, pos - 300):pos])        # "\end{proof}" is no word of the sentence
    before = re.sub(r"\$[^$]*\$|\\\((?:.|\n)*?\\\)", " M ", before)
    before = re.split(r"(?<=[.;:!?])\s", re.sub(r"\s+", " ", _CS_RE.sub(" ", before)))[-1]
    using = list(_USING.finditer(before))
    naming = [m for m in _NAMING.finditer(before)       # "by the proof of Theorem 1" uses it
              if not (m.group(0).lower().startswith("proof") and _BY_ITS_PROOF.search(before[:m.start()]))]
    gap = before[naming[-1].end():] if naming else ","
    after = text[end:min(hi, end + 160)]
    if naming and (not using or using[-1].start() < naming[-1].start()) and "," not in gap and len(gap.split()) <= 9 \
            and not re.search(r"\b(?:that|which|if|when|where|so|and\s+(?:then|thus|hence))\b", gap, re.I):
        return "closes" if using else "names"
    return "names" if not using and _NAMED_AFTER.match(after) else None


def transitive_consumers(graph, semantic_edges, seeds):
    """All units that (transitively) depend on any seed: union of syntactic and semantic edges."""
    rev = {}
    for e in list(graph.get("edges", [])) + list(semantic_edges.get("edges", [])):
        rev.setdefault(e["to"], set()).add(e["from"])
    out, frontier = set(), list(seeds)
    while frontier:
        x = frontier.pop()
        for c in rev.get(x, ()):
            if c not in out and c not in seeds:
                out.add(c)
                frontier.append(c)
    return out


def proof_ref_consumers(edges, seeds):
    """Units whose text cites a label inside the proof of a seed (edge type proof_ref), transitively along
    proof_ref edges: a proof change of a seed reaches them although its statement is unchanged."""
    rev = {}
    for e in edges:
        if e.get("type") == "proof_ref":
            rev.setdefault(e["to"], set()).add(e["from"])
    out, frontier = set(), list(seeds)
    while frontier:
        x = frontier.pop()
        for c in rev.get(x, ()):
            if c not in out and c not in seeds:
                out.add(c)
                frontier.append(c)
    return out


def all_dependencies(graph, semantic_edges, unit_id):
    """Units this unit rests on: every citation and recorded dependency except the mention-only ones."""
    named = mention_only(graph, semantic_edges)
    return sorted({e["to"] for e in list(graph.get("edges", [])) + list(semantic_edges.get("edges", []))
                   if e["from"] == unit_id and (unit_id, e["to"]) not in named})


def statement_context_sha(fingerprints, graph, semantic_edges, unit_id):
    """Hash of everything outside a statement's own text that fixes its meaning: every assumption and definition
    of the paper, the units its statement points to (transitively), the macros all of these use, and the preamble.
    A gate review records it; a gate may be carried over only while it is unchanged. None without fingerprints."""
    if not fingerprints:
        return None
    units, macros = fingerprints.get("units") or {}, fingerprints.get("macros") or {}
    follow, proof_cited = {}, {}
    for e in (graph or {}).get("edges", []):
        if e.get("where") == "statement" or e.get("type") in ("assumption_dependency", "definition_dependency"):
            follow.setdefault(e["from"], set()).add(e["to"])
        if e.get("where") == "statement" and e.get("type") == "proof_ref":
            proof_cited.setdefault(e["from"], set()).add(e["to"])
    for e in (semantic_edges or {}).get("edges", []):
        if e.get("type") != "mention_only":             # that one is about a proof, not about the statement
            follow.setdefault(e["from"], set()).add(e["to"])
    context = {u for u, v in units.items() if v.get("kind") in ("definition", "assumption", "condition", "hypothesis")}
    frontier = [unit_id] + sorted(context)
    while frontier:
        for t in follow.get(frontier.pop(), ()):
            if t not in context:
                context.add(t)
                frontier.append(t)
    # a statement that cites a label inside another unit's proof rests on that proof text
    proofs = set()
    for u in context | {unit_id}:
        proofs |= proof_cited.get(u, set())
    proofs.discard(unit_id)
    context.discard(unit_id)
    used, todo = set(), []
    for u in context | {unit_id}:
        todo += (units.get(u) or {}).get("cs_stmt", [])
    for u in proofs:
        todo += (units.get(u) or {}).get("cs_proof", [])
    while todo:
        name = todo.pop()
        if name in macros and name not in used:
            used.add(name)
            todo += macros[name].get("cs", [])
    doc = {"units": {u: (units.get(u) or {}).get("sem_sha") for u in sorted(context)},
           "macros": {n: macros[n].get("sha") for n in sorted(used)},
           "preamble": (fingerprints.get("residue") or {}).get("sha")}
    if proofs:       # only then: gates recorded without statement-level proof refs keep their context hash
        doc["proofs"] = {u: (units.get(u) or {}).get("proof_sem_sha") for u in sorted(proofs)}
    return canonical_sha256(doc)


def statement_proof_ref_units(edges, targets):
    """Units whose STATEMENT cites a label inside the proof of a unit in `targets` (a statement-level proof_ref):
    a change of that proof touches the statement's meaning, not only its proof."""
    return {e["from"] for e in edges if e.get("type") == "proof_ref" and e.get("where") == "statement"
            and e["to"] in targets}


# ---------------------------------------------------------------- macros / fingerprints (finding #12)
_CS_RE = re.compile(r"\\([A-Za-z@]+)")
_BEGIN_RE = re.compile(r"\\begin\s*\{([^{}]+)\}")
_WORD_RE = re.compile(r"[A-Za-z]{3,}")
_ASSUMP_RE = re.compile(r"(?i)\b(?:assum|hypothes|condition|regularity|standing|throughout|maintained)")
_TERM_RE = re.compile(r"\\(?:emph|textit|textbf|textsl|defn|defi|term|index)\s*\{([^{}]+)\}")
def control_tokens(text):
    """Sorted set of control sequences (`\\cs`) and begun environments (`env:NAME`) in the comment-free text."""
    t = semantic_normalize(text)
    toks = {"\\" + m.group(1) for m in _CS_RE.finditer(t)}
    toks |= {"env:" + m.group(1).strip() for m in _BEGIN_RE.finditer(t)}
    return sorted(toks)


def text_words(text):
    t = _CS_RE.sub(" ", semantic_normalize(text))
    return sorted({w.lower() for w in _WORD_RE.findall(t)})


def mentions_assumption(text):
    return bool(_ASSUMP_RE.search(_CS_RE.sub(" ", semantic_normalize(text))))


def definition_terms(text):
    return sorted({" ".join(m.group(1).lower().split()) for m in _TERM_RE.finditer(semantic_normalize(text))})


def _metadata_spans(masked):
    spans = []
    for cmd in ("title", "author", "date", "thanks"):
        pat = re.compile(r"\\%s(?![A-Za-z@])" % cmd)
        pos = 0
        while True:
            m = pat.search(masked, pos)
            if not m:
                break
            g = tt.group_end(masked, tt.skip_ws(masked, m.end()))
            if g:
                spans.append((m.start(), g))
            pos = m.end()
    return spans


def file_macros_and_residue(text, path=None):
    """(macro_defs, residue_text) for one normalised source file.

    residue = the preamble (text before \\begin{document}; the whole file when it has no \\begin at all) with macro
    definitions and \\title/\\author/\\date/\\thanks removed. Anything in it (\\usepackage, \\theoremstyle, ...) that
    changes cannot be localised, so it stales every auditable unit. The residue is cut from the ORIGINAL text (not the
    comment-masked copy) so comment handling follows semantic_normalize: a comment line is not a paragraph break.
    """
    masked = mask_comments(text)
    defs = tt.find_macro_defs(masked)
    for d in defs:
        d["text"] = text[d["start"]:d["end"]]
    blanked = tt.blank_spans(text, [(d["start"], d["end"]) for d in defs] + _metadata_spans(masked))
    m = re.search(r"\\begin\s*\{document\}", masked)
    if path is not None and is_style_path(path):
        residue = blanked      # .sty/.cls are preamble code throughout, even when a macro body contains \begin
    elif m:
        residue = blanked[:m.start()]
    elif "\\begin" not in masked:      # pure preamble/macro file pulled in by \input
        residue = blanked
    else:
        residue = ""
    return defs, residue


def compute_fingerprints(files, units, nodes):
    """Fingerprints of everything an auditable unit can silently depend on.

    files: [{path, _text}] (scan files); units: raw units that carry unit_id; nodes: graph nodes (proof data).
    """
    macros, residues = {}, {}
    for f in files:
        defs, residue = file_macros_and_residue(f["_text"], f.get("path"))
        residues[f["path"]] = sha256_bytes(semantic_normalize(residue).encode("utf-8"))
        for d in defs:
            e = macros.setdefault(d["name"], {"kind": d["kind"], "texts": []})
            e["texts"].append(semantic_normalize(d["text"]))
    mac = {}
    for name, e in macros.items():
        joined = "\n".join(e["texts"])
        mac[name] = {"kind": e["kind"], "sha": sha256_bytes(joined.encode("utf-8")),
                     "cs": [t for t in control_tokens(joined) if t != name]}
    by_node = {n["unit_id"]: n for n in nodes}
    uf = {}
    for u in units:
        n = by_node.get(u["unit_id"], {})
        stmt = u["verbatim_latex"]
        words = set(text_words(stmt)) | set(n.get("proof_words") or [])
        cs_stmt = set(control_tokens(stmt)) | {"env:" + (u.get("env") or "").rstrip("*")}
        uf[u["unit_id"]] = {
            "kind": u["kind"], "sem_sha": sha256_bytes(semantic_normalize(stmt).encode("utf-8")),
            "proof_sem_sha": n.get("proof_semantic_sha256"),
            "cs_stmt": sorted(cs_stmt), "cs_proof": list(n.get("proof_cs") or []),
            "words": sorted(words),
            "mentions_assumption": mentions_assumption(stmt) or bool(n.get("proof_mentions_assumption")),
            "terms": definition_terms(stmt) if u["kind"] == "definition" else [],
        }
    return {"version": 1, "macros": mac,
            "residue": {"sha": canonical_sha256(residues), "files": residues}, "units": uf}


def _macro_closure(changed, macros_old, macros_new):
    """changed macro names + every macro whose body (old or new) uses one of them, transitively."""
    impacted, grew = set(changed), True
    while grew:
        grew = False
        for table in (macros_old, macros_new):
            for name, e in table.items():
                if name not in impacted and impacted & set(e.get("cs", ())):
                    impacted.add(name)
                    grew = True
    return impacted


def fingerprint_impact(old_fp, new_fp, edges, changed_units=(), added_units=(), removed_units=(),
                       sources_changed=False):
    """Localise the effect of macro / preamble / definition / assumption changes.

    Returns {stale_all, reasons, macros_changed, preamble_changed, statement_units, proof_units, macro_impacts}.
    Whatever cannot be localised sets stale_all with a reason (conservative). edges: iterable of {from,to}
    (syntactic + semantic) used to decide whether an assumption change is fully covered by dependency edges.
    """
    res = {"stale_all": False, "reasons": [], "macros_changed": [], "preamble_changed": False,
           "statement_units": set(), "proof_units": set(), "macro_impacts": {}}
    if old_fp is None or new_fp is None:
        if sources_changed:
            res["stale_all"] = True
            res["reasons"].append("fingerprints_unavailable:cannot_localise_source_change")
        return res
    mo, mn = old_fp["macros"], new_fp["macros"]
    changed = sorted(n for n in set(mo) | set(mn) if (mo.get(n) or {}).get("sha") != (mn.get(n) or {}).get("sha"))
    res["macros_changed"] = changed
    if old_fp["residue"]["sha"] != new_fp["residue"]["sha"]:
        res["preamble_changed"] = True
        res["stale_all"] = True
        res["reasons"].append("preamble_changed:%s" % ",".join(
            sorted(p for p in set(old_fp["residue"]["files"]) | set(new_fp["residue"]["files"])
                   if old_fp["residue"]["files"].get(p) != new_fp["residue"]["files"].get(p))))
    imp = _macro_closure(changed, mo, mn) if changed else set()
    impacts = {}
    for uid, u in new_fp["units"].items():
        hit_s = sorted(imp & set(u["cs_stmt"]))
        hit_p = sorted(imp & set(u["cs_proof"]))
        if hit_s:
            res["statement_units"].add(uid)
        elif hit_p:
            res["proof_units"].add(uid)
        for mname in hit_s + hit_p:
            impacts.setdefault(mname, set()).add(uid)
    res["macro_impacts"] = {k: sorted(v) for k, v in sorted(impacts.items())}
    rev = {}
    for e in edges:
        rev.setdefault(e["to"], set()).add(e["from"])

    def consumers(seed):
        out, fr = set(), [seed]
        while fr:
            x = fr.pop()
            for c in rev.get(x, ()):
                if c not in out:
                    out.add(c)
                    fr.append(c)
        return out

    for uid in sorted(set(changed_units) | set(added_units) | set(removed_units)):
        versions = [fp["units"][uid] for fp in (new_fp, old_fp) if uid in fp["units"]]
        if not versions:
            continue
        u = versions[0]
        if any(v["kind"] == "definition" for v in versions):         # also one that has become a lemma
            terms = {t for v in versions for t in v["terms"]}
            if not terms:
                res["stale_all"] = True
                res["reasons"].append("definition_without_extractable_term:%s" % uid)
                continue
            for v, vu in new_fp["units"].items():
                if v != uid and any(set(t.split()) <= set(vu["words"]) for t in terms):
                    res["statement_units"].add(v)
        elif any(v["kind"] in ("assumption", "condition", "hypothesis") for v in versions):
            covered = consumers(uid) | {uid}
            for v, vu in new_fp["units"].items():
                if v not in covered and vu["kind"] in AUDITABLE_KINDS and vu["mentions_assumption"]:
                    res["stale_all"] = True
                    res["reasons"].append("assumption_changed_%s_mentions_assumptions_without_edge:%s" % (uid, v))
                    break
    res["reasons"] = sorted(set(res["reasons"]))
    return res
