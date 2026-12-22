"""Conditions a paper states in running text.

No statement hash covers "Throughout, the errors are independent": when such a sentence changes, or comes to stand in
another section or between other results, every statement and proof still reads the same. The freeze therefore keeps
these sentences and where they stand, a refreeze compares them, and a person says which results a changed one affects
(record --kind prose-change). Until then the audit cannot be finalized. Other changed sentences about the data or the
model are only listed."""
import bisect
import re
from collections import Counter

import tex_theorems as tt

from . import schemas
from .codec import semantic_normalize
from .errors import GateError

_CS_RE = re.compile(r"\\[A-Za-z@]+")
# A sentence states a condition when it imposes one ("assume", "throughout", "the assumption that") or declares a
# property of the data or the model ("the errors are independent", "let X_i be i.i.d."). One that only mentions a
# condition ("under Assumption 2", "for exchangeable data") rests on a statement that has its own hash.
_SUBJECT = (r"(?:errors?|noises?|residuals?|innovations?|disturbances?|observations?|data|datasets?|samples?|units?|subjects?|"
            r"clusters?|covariates?|regressors?|predictors?|features?|instruments?|designs?|responses?|outcomes?|treatments?|"
            r"exposures?|censoring|missingness|(?:co)?variances?|covariance|correlations?|moments?|distributions?|densit(?:y|ies)|"
            r"laws?|priors?|kernels?|link\s+functions?|(?:regression|loss|mean|score|influence|nuisance)\s+functions?|loss|"
            r"parameters?|parameter\s+space|coefficients?|signals?|eigenvalues?|spectrum|operators?|process(?:es)?|"
            r"sequences?|series|chains?|graphs?|networks?|matri(?:x|ces)|weights?|supports?|dimensions?|sample\s+sizes?|"
            r"random\s+(?:variables?|vectors?|effects?)|variables?|vectors?|effects?|models?)")
_DECLARED = (r"(?:(?:un)?bounded|finite\s+(?:\w+\s+){0,2}(?:variances?|moments?|means?|expectations?|support|information|entropy)|"
             r"gaussian|normally\s+distributed|normal\b(?!\s+(?:equations?|vectors?))|heavy-?\s*tailed|light-?\s*tailed|"
             r"continuous(?:ly)?|positive\s+(?:semi-?)?definite|sparse|log-?\s*concave|mean[- ]zero|zero[- ]mean|"
             r"cent(?:er|re)d|(?:un)?correlated|symmetric|unimodal|lipschitz|smooth|differentiable|convex|compact|"
             r"invertible|non-?singular|full\s+(?:\w+\s+)?rank|markov(?:ian)?|missing\s+(?:completely\s+)?at\s+random|"
             r"ignorable|unconfounded|identifiable|non-?degenerate|(?:weakly\s+)?dependent)")
_PROPERTY = (r"(?:independen|i\.\s*i\.\s*d\b|iid\b|exchangeab|identically|stationar|ergodic|mixing\b|"
             r"sub-?\s*(?:gaussian|exponential|weibull)|homosc?k?edastic\b|heterosc?k?edastic\b|non-?random\b)")
_STATES = re.compile(
    r"(?i)\b(?:assum(?:e[sd]?|ing)|presum(?:e[sd]?|ing)|suppos(?:e[sd]?|ing)|postulat(?:e[sd]?|ing)|"
    r"impos(?:e[sd]?|ing)|throughout|henceforth|hereafter|from\s+now\s+on|without\s+loss\s+of\s+generality|"
    r"w\.?l\.?o\.?g|we\s+(?:\w+\s+)?(?:require|restrict|maintain|condition\s+on)|required\s+(?:that|to)|"
    r"unless\s+(?:\w+\s+)?(?:stated|noted|specified|mentioned)|(?:assumption|condition|hypothesis|restriction)s?\s+"
    r"(?:that|below\s*:|are\s+(?:in\s+force|maintained)|holds?\s+throughout)|following\s+(?:\w+\s+)?(?:assumption|"
    r"condition|requirement|restriction)s?|standing\s+(?:assumption|condition)s?|regularity\s+conditions?|"
    r"(?:is|are|be|being|were|remains?|consider|observe[ds]?|where|given|drawn?|sampled|let)\b[^.;:]{0,90}?\b"
    + _PROPERTY + r"|(?:design|regressors?|covariates?|predictors?)\b[^.;:]{0,40}?\b(?:deterministic|fixed)\b|"
    r"let\b[^.;:]{0,120}?\b(?:satisf|" + _DECLARED + r")|" + _SUBJECT + r"\b[^.;:]{0,40}?\b(?:is|are|has|have|follows?|"
    r"admits?|satisf(?:y|ies)|need\s+not|may\s+be)\b[^.;:]{0,40}?\b" + _DECLARED + r")")
_ABOUT = re.compile(r"(?i)\$|\\\(|\\\[|\\begin\s*\{" + r"(?:equation|align|gather|multline)|\b" + _SUBJECT + r"\b")
_DRAWN = re.compile(r"(?is)\bdistributedas\b.*\b" + _PROPERTY + r"|\b" + _PROPERTY + r".*\bdistributedas\b")
_MATH = re.compile(r"\$\$.*?\$\$|\$[^$]*\$|\\\(.*?\\\)|\\\[.*?\\\]", re.S)
_IN_MATH = [(re.compile(r"\\[A-Za-z]*(?:iid|IID)[A-Za-z]*"), " distributedas iid "),
            (re.compile(r"\\(?:indep|independent|Perp|upmodels)(?![A-Za-z])|\\perp(?:\s|\\!|\\mkern[^\\]*)*\\perp"),
             " independent "),
            (re.compile(r"\\sim(?![A-Za-z])"), " distributedas ")]
_LISTS = r"(?:itemize|enumerate|description)\*?"
_DISPLAYS = r"(?:equation|align|alignat|gather|multline|eqnarray|displaymath|flalign)\*?"
_BREAK = re.compile(r"\n[ \t]*\n\s*|\\(?:sub)*(?:section|paragraph)\*?(?![A-Za-z])|"
                    r"(?<=[a-z0-9)}$\]][a-z0-9)}$\]][.!?])\s+(?=[A-Z\\$(])")
_NEXT_LIST = re.compile(r"\s*\\begin\s*\{" + _LISTS + r"\}")
_NEXT_DISPLAY = re.compile(r"\s*(?:\\begin\s*\{" + _DISPLAYS + r"\}|\\\[|\$\$)")
SHOWN = 400
NEAR = 40           # how many old sentences, nearest first, an edited one is compared with


def states_condition(sentence):
    """Whether the sentence imposes a condition or declares a property of the data or the model."""
    plain = sentence
    for pattern, word in _IN_MATH:
        plain = pattern.sub(word, plain)
    plain = _MATH.sub(lambda m: re.sub(r"[.;:]", "", m.group(0)), plain)
    plain = _CS_RE.sub(" ", plain)
    return bool(_STATES.search(plain) or _DRAWN.search(plain))


def _list_spans(text):
    spans, depth, start = [], 0, 0
    for m in re.finditer(r"\\(begin|end)\s*\{" + _LISTS + r"\}", text):
        if m.group(1) == "begin":
            if depth == 0:
                start = m.start()
            depth += 1
        elif depth:
            depth -= 1
            if depth == 0:
                spans.append((start, m.end()))
    return spans


def _sentences(text):
    """[(start, end)]. A list belongs to the sentence that introduces it, and so does a display after a sentence
    that has not ended: "We assume that" and the formula, "We assume:" and the items."""
    lists, cuts = _list_spans(text), [0]
    for m in _BREAK.finditer(text):
        if any(a < m.start() < b for a, b in lists) or _NEXT_LIST.match(text, m.end()):
            continue
        if _NEXT_DISPLAY.match(text, m.end()) and text[:m.start() + 1].rstrip()[-1:] not in ".!?":
            continue
        cuts.append(m.end() if m.group(0)[0] in "\n \t" else m.start())
    cuts.append(len(text))
    return [(a, b) for a, b in zip(cuts, cuts[1:]) if a < b]


class _Places:
    """Where a position stands, in the reading order of the document: in which section (the chain of its titles) and
    after how many results."""

    def __init__(self, docs, results):
        self.rows = []
        self.results = [sorted((at, u["unit_id"]) for u in results if u["source_path"] in d.paths
                               for at in [d.at(u["source_path"], u["char_start"])] if at is not None) for d in docs]
        for d in docs:
            chain, rows = {}, []
            for h in tt.headings(d.text):
                if h.level <= tt.LEVELS["subsubsection"]:
                    chain = {k: v for k, v in chain.items() if k < h.level}
                    chain[h.level] = " ".join(tt.plain_title(h.title)[0].split())
                    rows.append((h.start, ("" if d.role == "main" else d.role + ": ") + " > ".join(chain.values())))
            self.rows.append((d, rows))
        self.titles = sorted({t for _d, rows in self.rows for _at, t in rows})

    def sections(self):
        """The section of each result, in the order of `results`."""
        return [[next((t for start, t in reversed(rows) if start <= at), "") for at, _uid in placed]
                for (_d, rows), placed in zip(self.rows, self.results)]

    def of(self, path, pos):
        for k, (d, rows) in enumerate(self.rows):
            at = d.at(path, pos)
            if at is not None:
                return {"section": next((t for start, t in reversed(rows) if start <= at), ""), "doc": k,
                        "after": sum(start < at for start, _uid in self.results[k])}
        return {"section": "", "doc": None, "after": 0}


def read(files, units, nodes, texts, docs):
    """{sentences, others, sections, results}. sentences: [{path, line, text, section, doc, after}], those outside
    statements, credited proofs and the preamble that state a condition; a proof credited to nobody stays in: no other
    hash covers it. `after` counts the results of the document that come first. others: the remaining ones about the
    data or the model. results: the unit ids of each document in reading order; within: the section of each."""
    from .tex_index import AUDITABLE_KINDS
    places = _Places(docs, [u for u in units if u["kind"] in AUDITABLE_KINDS])
    out = {"sentences": [], "others": []}
    for f in files:
        path = f["path"]
        if f.get("role") == "style" or path not in texts:
            continue
        source = text = texts[path]
        holes = [(u["char_start"], u["char_end"]) for u in units if u["source_path"] == path]
        holes += [(s["char_start"], s["char_end"]) for n in nodes for s in n.get("proof_spans") or [] if s["path"] == path]
        begin, end = re.search(r"\\begin\s*\{document\}", text), re.search(r"\\end\s*\{document\}", text)
        holes += [(0, begin.end())] if begin else []
        holes += [(end.start(), len(text))] if end else []
        # the abstract and the captions repeat what the paper says elsewhere
        holes += [m.span() for m in re.finditer(r"(?s)\\begin\s*\{(thebibliography|abstract|(?:figure|table)\*?)\}"
                                                r".*?\\end\s*\{\1\}", text)]
        text = tt.blank_spans(text, holes)
        for h in tt.headings(source):                   # a title is no sentence, and it ends the one before it
            if h.level <= tt.LEVELS["subsubsection"]:
                text = text[:h.start] + "\n\n".ljust(h.end - h.start) + text[h.end:]
        for a, b in _sentences(text):
            said = text[a:b]
            kind = "sentences" if states_condition(said) else "others" if _ABOUT.search(said) else None
            if kind:
                at = a + len(said) - len(said.lstrip())
                out[kind].append({"path": path, "line": source.count("\n", 0, at) + 1, **places.of(path, at),
                                  "text": " ".join(semantic_normalize(said).split())})
    return dict(out, sections=places.titles, results=[[uid for _at, uid in rows] for rows in places.results],
                within=places.sections())


def _between(doc, a, known=None):
    """[the last result before a sentence, the first one after it], of those in `known`; None when nobody kept them."""
    if a is None or doc.get("results") is None or a.get("doc") is None:
        return None
    row, n = doc["results"][a["doc"]], a["after"]
    return [next((u for u in rows if known is None or u in known), None) for rows in (row[:n][::-1], row[n:])]


_THIS_SECTION = re.compile(r"\bth(?:is|e\s+(?:present|current|same))\s+((?:sub)*)(?:section|appendix|chapter|part)\b", re.I)


def _cover(doc, a):
    """[[the results in the section of a sentence, all others], ...]: "Throughout this section, ..." covers the first. In a
    subsection the words may mean the section that holds it, so that the pairs of those above follow, the outermost first.
    None when nobody kept the results."""
    if a is None or doc.get("within") is None or a.get("doc") is None:
        return None
    here, every = a["section"], {uid for row in doc["results"] for uid in row}
    said, steps = _THIS_SECTION.search(a["text"]), here.split(" > ")
    above = [" > ".join(steps[:k]) for k in range(1 + len(said.group(1)) // 3, len(steps))] if said else []
    out = []
    for title in [here] + above:
        inside = {uid for uid, t in zip(doc["results"][a["doc"]], doc["within"][a["doc"]])
                  if not title or t == title or t.startswith(title + " > ")}
        out.append([sorted(inside), sorted(every - inside)])
    return out


def _crossed(was, now):
    """[the results that have come into the section of a sentence, those that have left it], of those both versions have."""
    came, left = set(), set()
    for (x_in, x_out), (y_in, y_out) in zip(was or (), now or ()):
        came |= set(x_out) & set(y_in)
        left |= set(x_in) & set(y_out)
    return [sorted(came), sorted(left)]


def _moved(a, b, old, new, both):
    """The same sentence in another place: between other results of those that `both` versions have, in a section with
    others of them, or in another section. A section with a new title is still the same place, and so is one that has
    gained a new result or lost one that is gone."""
    near = _between(old, a, both), _between(new, b, both)
    if None not in near and near[0] != near[1] or any(_crossed(_cover(old, a), _cover(new, b))):
        return True
    if "section" not in a or a["section"] == b["section"]:
        return False
    return a["section"] in ("", *new["sections"]) or b["section"] in ("", *old["sections"])


def compare(old, new, key="sentences"):
    """[(old sentence or None, new sentence or None)]: what changed or moved, with an edited sentence next to its old
    form. Only sentences that stand near one another are taken for two forms of one, so the work stays linear."""
    was, after, moved = {}, [], []
    both = set.intersection(*({u for row in doc.get("results") or () for u in row} for doc in (old, new)))
    for a in old.get(key, []):
        was.setdefault(a["text"], []).append(a)
    for b in new[key]:
        same = was.get(b["text"], [])
        a = next((a for a in same if not _moved(a, b, old, new, both)), None)
        if a is None:
            after.append(b)
        else:
            same.remove(a)
    for j, b in enumerate(after):                       # what is left of the same words stands elsewhere now
        if was.get(b["text"]):
            moved.append((was[b["text"]].pop(0), j))
    pairs = [(a, after[j]) for a, j in moved]
    gone = {j for _a, j in moved}
    after = [b for j, b in enumerate(after) if j not in gone]
    before = sorted((a for rows in was.values() for a in rows), key=lambda a: a["line"])
    words = lambda r: Counter(r["text"][:2000].split())
    counts_a, counts_b, ranked = [words(a) for a in before], [words(b) for b in after], []
    pools = {None: list(range(len(before)))}
    for i, a in enumerate(before):
        pools.setdefault(a["path"], []).append(i)
    lines = {p: [before[i]["line"] for i in rows] for p, rows in pools.items()}
    for j, b in enumerate(after):
        p = b["path"] if b["path"] in pools else None
        at = bisect.bisect_left(lines[p], b["line"])
        for i in pools[p][max(0, at - NEAR // 2):at + NEAR // 2]:
            alike = 2 * sum((counts_a[i] & counts_b[j]).values()) / (sum(counts_a[i].values()) + sum(counts_b[j].values()))
            if alike >= 0.5:
                ranked.append((before[i]["path"] == b["path"], alike, -i, -j))
    used_a, used_b = set(), set()
    for _same, _alike, i, j in sorted(ranked, reverse=True):
        if -i not in used_a and -j not in used_b:
            used_a.add(-i)
            used_b.add(-j)
            pairs.append((before[-i], after[-j]))
    pairs += [(a, None) for i, a in enumerate(before) if i not in used_a]
    pairs += [(None, b) for j, b in enumerate(after) if j not in used_b]
    return sorted(pairs, key=lambda p: ((p[1] or p[0])["path"], (p[1] or p[0])["line"]))


def uncompared(tx, path, freeze_id, event_seq):
    """The open question after the first freeze that keeps these sentences, when the sources changed since the last one
    (an audit begun with an older version)."""
    return {"change_id": tx.alloc("PC"), "old": None, "new": "(the last freeze kept no conditions of the running text, and "
            "the sources have changed since: compare them by hand)", "affects": [], "reason": None, "state": "PENDING",
            "since_event_seq": event_seq, "old_section": None, "old_between": None, "new_section": None,
            "new_between": None, "freeze_id": freeze_id, "path": path, "line": 1}


def refresh(tx, old_doc, now, freeze_id, work_done, event_seq):
    """The new prose document of a freeze (`now`: see read). Changes against the last freeze join the open ones; a
    sentence changed again keeps its number, and one that reads as before is settled by itself. Before any result has
    passed its statement gate nothing rests on the old wording, so nothing is recorded."""
    changes = [dict(c) for c in (old_doc or {}).get("changes", [])]
    for a, b in compare(old_doc, now) if old_doc and work_done else ():
        near = _between(old_doc, a)
        c = next((c for c in changes if c["state"] == "PENDING" and a is not None and c["new"] == a["text"]
                  and c.get("new_section") == a.get("section") and c.get("new_between") in (None, near)), None)
        if c is None:
            c = {"change_id": tx.alloc("PC"), "old": a["text"] if a else None, "affects": [], "reason": None,
                 "state": "PENDING", "since_event_seq": event_seq, "old_section": a.get("section") if a else None,
                 "old_between": near, "old_cover": _cover(old_doc, a)}
            changes.append(c)
        c.update({"freeze_id": freeze_id, "path": (b or a)["path"], "line": (b or a)["line"],
                  "new": b["text"] if b else None, "new_section": b["section"] if b else None,
                  "new_between": _between(now, b), "new_cover": _cover(now, b)})
        if c["new"] == c["old"] and c.get("old_between") in (None, c["new_between"]) \
                and not any(_crossed(c.get("old_cover"), c["new_cover"])) \
                and (c.get("old_section") in (None, c["new_section"]) or c["old_section"] not in now["sections"] + [""]):
            c.update({"state": "SETTLED", "reason": "the sentence reads as before"})
    return dict(now, schema_version="2.0", freeze_id=freeze_id, changes=changes)


def other_changes(old_doc, now):
    """A warning about changed sentences that speak of the data or the model but that no rule takes for a condition;
    None when there are none. It asks for a look, not for an answer."""
    pairs = compare(old_doc, now, "others") if old_doc and "others" in old_doc else []
    pairs = [p for p in pairs if p[0] is None or p[1] is None or p[0]["text"] != p[1]["text"]]
    if not pairs:
        return None
    return {"code": "prose_text_changed", "count": len(pairs), "examples": [
        {k: v for k, v in shown({"change_id": None, "path": (b or a)["path"], "line": (b or a)["line"], "old": a and a["text"],
                                 "new": b and b["text"]}).items() if k != "change_id"} for a, b in pairs[:10]],
        "detail": "other sentences about the data or the model changed. If one of them states a condition, the results "
                  "it affects need their gate again (advance --to STALE)"}


def pending(ws):
    return [c for c in (ws.read_json("prose_conditions") or {}).get("changes", []) if c["state"] == "PENDING"]


def shown(change):
    """A change for the output: long sentences are cut down to the stretch that differs."""
    old, new = change["old"] or "", change["new"] or ""
    at = next((i for i, (x, y) in enumerate(zip(old, new)) if x != y), min(len(old), len(new)))
    lo = 0 if max(len(old), len(new)) <= SHOWN else max(0, at - SHOWN // 4)

    def cut(s):
        return None if s is None else ("..." if lo else "") + s[lo:lo + SHOWN] + ("..." if len(s) > lo + SHOWN else "")
    out = {"change_id": change["change_id"], "path": change["path"], "line": change["line"],
           "old": cut(change["old"]), "new": cut(change["new"])}
    if old == new:
        came, left = _crossed(change.get("old_cover"), change.get("new_cover"))
        out["moved"] = {"from": _where(change.get("old_section"), change.get("old_between")),
                        "to": _where(change.get("new_section"), change.get("new_between")),
                        **({"now_in_its_section": came} if came else {}), **({"no_longer_in_it": left} if left else {})}
    return out


def _where(section, between):
    before, after = between or (None, None)
    beside = "between %s and %s" % (before, after) if before and after else "after %s" % before if before else \
        "before %s" % after if after else ""
    return ", ".join(x for x in (section or "before the first section", beside) if x)


def record_change(ws, tx, sub):
    """Settle changed conditions: {change_ids, affects: [unit ids] or "all", reason}. The affected results and
    everything that rests on them go STALE and need their statement gate again."""
    from . import diffing, tex_index
    k = schemas._Chk(sub, "prose-change")
    if k.ok_dict():
        k.str_list("change_ids")
        k.field("reason", (str,), nonempty=True)
        if sub.get("affects") != "all":
            k.str_list("affects")
        k.unknown(["change_ids", "affects", "reason"])
    schemas.raise_if(k.errs, "prose-change")
    doc = tx.read_json("prose_conditions") or {"changes": []}
    open_ = {c["change_id"]: c for c in doc["changes"] if c["state"] == "PENDING"}
    bad = [x for x in sub["change_ids"] if x not in open_]
    if bad or not sub["change_ids"]:
        raise GateError("change_ids must name open prose changes (open: %s)" % (sorted(open_) or "none"), unknown=bad)
    units = tx.results["results"]
    live = {u for u, r in units.items() if r["auditable"] and r["workflow_state"] != "SUPERSEDED"}
    affects = sorted(live) if sub["affects"] == "all" else sorted(set(sub["affects"]))
    bad = [u for u in affects if u not in live]
    if bad:
        raise GateError("affects must name auditable results of the current freeze: %s" % bad, unknown=bad)
    cons = tex_index.transitive_consumers(tx.doc("graph"), tx.doc("semantic_edges"), set(affects)) & live
    ids = ", ".join(sorted(sub["change_ids"]))
    why = {u: ["condition_in_prose_changed (%s)" % ids] for u in affects}
    why.update({u: ["depends_on_a_changed_unit"] for u in cons})
    stale = diffing.mark_stale(tx.results, sorted(set(affects) | cons), "prose_change:" + ids, why=why)
    for x in sub["change_ids"]:
        open_[x].update({"state": "SETTLED", "affects": affects, "reason": sub["reason"],
                         "settled_event_seq": tx.results["event_head"] + 1})
    tx.write_json("prose_conditions", doc)
    ev = tx.commit("record_prose_change", detail={"change_ids": sorted(sub["change_ids"]), "affects": affects,
                                                  "stale": stale, "reason": sub["reason"]})
    return {"change_ids": sorted(sub["change_ids"]), "affects": affects, "stale": stale, "event_head": ev["seq"]}
