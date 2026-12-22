r"""Which text proves which result. One rule set for proof_index.py and proofaudit/tex_index.py.

Evidence, strongest first:
  recorded   a person gave the place of the proof (proofaudit freeze --proof-at)
  title      the proof's own title names the result, by \ref or by printed number through a current .aux
  adjacent   the untitled proof directly follows the statement (or its \restatable repetition)
  heading    the proof stands under "Proof of <result>" (a section, or a bold run-in heading), with no
             unproved result in between; without a proof environment the text under that heading is the proof
  nearest    the one unproved result between the last section heading and the proof
  only       the one unproved result before the proof
Several candidates, or a title that names a result which cannot be found, credit nobody and are reported:
otherwise a neighbouring result passes on the strength of someone else's proof. So is a proof that holds no
argument ("Proof omitted."). Text recorded for one result serves no other one, unless it is recorded for both; a
recorded stretch in turn leaves out the statements in it and what other results have there as their own proofs. When a
title or heading gives the recorded text to another result, the paper's own words decide: the place is void and is
reported. A sketch stays a sketch, wherever its place is recorded and whatever heading it stands under.
"""
import re
from typing import NamedTuple, Optional

import tex_theorems as tt

PROVABLE = ("theorem", "lemma", "proposition", "corollary", "claim", "conjecture", "property", "fact")
_KIND_RE = re.compile(r"(?i)\b(?:" + "|".join(tt.KIND_WORDS[k] for k in PROVABLE) + r")(?![A-Za-z])")
_BLANK_RE = re.compile(r"\\label\s*\{[^{}]*\}|\\(?:small|med|big)skip(?![A-Za-z@])|\\vspace\*?\s*\{[^{}]*\}|"
                       r"\\(?:noindent|par|indent|hfill|clearpage|newpage|qed|qedhere|centering)(?![A-Za-z@])|[\s~]")


class Flat:
    """One document in reading order: the files joined where they are input. Offsets map back to (file, offset)."""

    def __init__(self, role, root, texts, links):
        self.role, self.chunks, self.starts = role, [], []
        seen, parts, n = set(), [], 0

        def walk(path):
            nonlocal n
            if path in seen or path not in texts:
                return
            seen.add(path)
            pos = 0
            for s, e, target in sorted(links.get(path, ())) + [(len(texts[path]), None, None)]:
                if s < pos:
                    continue
                self.chunks.append((path, pos, s))
                self.starts.append(n)
                parts.append(texts[path][pos:s] + "\n")
                n += s - pos + 1
                if target is not None:
                    walk(target)
                    pos = e
        walk(root)
        self.text, self.paths = "".join(parts), seen

    def at(self, path, pos):
        """Flat offset of a position in a file (None when the document does not contain it)."""
        for (p, a, b), start in zip(self.chunks, self.starts):
            if p == path and a <= pos <= b:
                return start + pos - a
        return None

    def segments(self, lo, hi):
        """[(file, start, end)] with text in the flat range."""
        out = []
        for (p, a, b), start in zip(self.chunks, self.starts):
            s, e = max(lo, start), min(hi, start + b - a)
            if s < e and self.text[s:e].strip():
                out.append((p, a + s - start, a + e - start))
        return out

    def where(self, pos):
        """(file, offset) of a flat offset."""
        for (p, a, b), start in zip(self.chunks, self.starts):
            if start <= pos <= start + b - a:
                return p, a + pos - start
        return self.chunks[0][0], 0


class Block(NamedTuple):
    """One stretch of text that proves `owners`. `ranges` is the whole of it, `body` the part whose citations
    count (heading and title left out, results stated in between and their proofs left out)."""
    doc: int
    start: int
    end: int
    owners: tuple
    via: str
    sketch: bool
    ranges: tuple
    body: tuple
    proof: Optional[int]        # index of the proof environment, None for text under a heading
    title: Optional[str]
    candidates: tuple = ()      # statements in a row right before the proof, which may prove them all
    head: tuple = ()            # where the title stands
    named: tuple = ()           # labels the title gives for what is proved
    uses: tuple = ()            # labels it cites as premises ("using Lemma 2")
    uses_typed: tuple = ()      # (kind, number, of the main paper) of the premises it cites by number


class Loose(NamedTuple):
    """A proof environment that is credited to nobody: `via` says why, `candidates` whom it may prove."""
    proof: int
    via: str
    candidates: tuple


class Attribution(NamedTuple):
    blocks: list
    problems: list              # {code, doc, pos, title, reason, candidates, credits}
    in_statement: dict          # label inside a statement -> unit
    loose: list


def _blank(text):
    return not _BLANK_RE.sub("", text)


def _short(text):
    """The words of a stretch that holds no argument, for a message."""
    t = tt.blank_spans(text, [m.span() for m in _BLANK_RE.finditer(text)])
    t = re.sub(r"\\[A-Za-z]*cite[A-Za-z]*\*?\s*(?:\[[^\]]*\]\s*)*\{([^{}]*)\}", r" [\1]", t)
    return " ".join(re.sub("\x01\\d+\x02", "(ref)", tt.plain_title(t)[0]).split())[:80] or "nothing"


def _subtract(lo, hi, holes):
    out = []
    for a, b in sorted(holes):
        if a > lo:
            out.append((lo, min(a, hi)))
        lo = max(lo, b)
        if lo >= hi:
            break
    if lo < hi:
        out.append((lo, hi))
    return [(a, b) for a, b in out if a < b]


def attribute(units, proofs, labels, docs, numbering, anchors=(), foreign=None, given=None, unnumbered=None):
    """units: dicts with unit_id, kind, label, title, env, source_path, char_start, char_end;
    proofs: dicts with source_path, char_start, char_end, body_start, body_end, opt (the title or None);
    labels: dicts with label, path, pos; docs: the documents in reading order (Flat, main text first);
    numbering: role -> what its printed numbers rest on (tex_theorems.printed_owner), None when unknown;
    anchors: [(path, start, end, unit_id)], places where a statement is printed again;
    foreign: {(role, label): owner} for results of a document that is not among docs;
    given: unit_id -> [(path, start, end)], the places a person recorded as the proof of a unit (none: it has no
    proof in the source); they replace what the rules below would credit to that unit. A place whose text a title or
    heading gives to another result is void (proof_place_conflict);
    unnumbered: environment name -> declared title, for the environments that print no number."""
    given, unnumbered = given or {}, unnumbered or {}
    label_unit, defs = {}, {}
    for l in labels:
        defs.setdefault(l["label"], []).append(l)
    for u in units:
        if u.get("label"):
            label_unit.setdefault(u["label"], u["unit_id"])
    in_statement = {}
    for lab, ds in defs.items():
        if lab in label_unit or len(ds) != 1 or ds[0].get("pos") is None:
            continue
        own = next((u["unit_id"] for u in units if u["source_path"] == ds[0]["path"]
                    and u["char_start"] <= ds[0]["pos"] < u["char_end"]), None)
        if own is not None:
            in_statement[lab] = own

    def place(path, a, b):
        for k, d in enumerate(docs):
            s = d.at(path, a)
            if s is not None:
                e = d.at(path, b)
                return k, s, e if e is not None else s + b - a
        return None

    kinds = {u["unit_id"]: u["kind"] for u in units}
    spots = []                                          # (doc, start, end, unit) in reading order
    for path, a, b, uid in [(u["source_path"], u["char_start"], u["char_end"], u["unit_id"]) for u in units] \
            + list(anchors):
        w = place(path, a, b)
        if w:
            spots.append((*w, uid))
    spots.sort(key=lambda s: s[:3])
    provable = [s for s in spots if kinds[s[3]] in PROVABLE]
    keys = {}                                           # statement -> its words, to compare two printings of it
    restates = {}                                       # result -> results that its proof proves too

    def key(uid):
        if uid not in keys:
            u = next(x for x in units if x["unit_id"] == uid)
            w = place(u["source_path"], u["char_start"], u["char_end"])
            keys[uid] = tt.statement_key(docs[w[0]].text[w[1]:w[2]]) if w else None
        return keys[uid]

    def with_restated(owners):
        return dict.fromkeys(list(owners) + [x for o in owners for x in restates.get(o, ())])

    problems, twice = [], {}                            # twice: reason -> two results with one number and other words
    source = {(uid, *w): (uid, tuple(p)) for uid, places in given.items() for p in places for w in [place(*p)] if w}
    recorded, void = list(source), {}                   # void: recorded place -> the problem with it

    def covers(rec, k, lo, hi):
        """Does a recorded place take in text[lo:hi], blanks at its end aside?"""
        while hi > lo and docs[k].text[hi - 1:hi].isspace():
            hi -= 1
        return rec[1] == k and rec[2] <= lo and hi <= rec[3]

    def of_others(uid, owners):
        """Does a title or heading give this text to other results, whose own place nobody recorded?"""
        return uid not in with_restated(owners) and any(o not in given for o in with_restated(owners))

    def held(k, lo, hi, owners):
        """What a person recorded for other results inside the proof text[lo:hi] of `owners`. A place that covers the
        whole proof takes nothing from it: there the proof is left out of the place."""
        mine = with_restated(owners)
        return [(r[2], r[3]) for r in recorded if r[1] == k and r[2] < hi and lo < r[3] and r[0] not in mine
                and not covers(r, k, lo, hi)]

    def report(code, k, pos, title=None, reason=None, candidates=(), credits=()):
        if any(q == k and a <= pos < b for _uid, q, a, b in recorded):
            return                                      # inside a place that a person has already assigned
        problems.append({"code": code, "doc": k, "pos": pos, "title": title, "reason": reason,
                         "candidates": tuple(candidates), "credits": tuple(credits)})

    def resolve(t, k):
        """(units a title names, reasons why a named result was not found). "Proof of (12)", for an equation of
        the running text or of a longer proof, names a step: no unit and no reason."""
        own, why = [], []
        for lab in t.labels:
            u = label_unit.get(lab, in_statement.get(lab))
            if u is not None:
                own.append(u)
            elif lab not in defs or _KIND_RE.search(re.sub(r"\\ref\{[^{}]*\}", "", t.text)):
                why.append("\\ref{%s} names no indexed result" % lab)
        for kind, num in t.printed:
            local = numbering.get("supplement") if docs[k].role == "supplement" else None
            hit, reason = tt.printed_owner(kind, num, t.main_paper, numbering.get("main"), local, PROVABLE)
            if hit is None and local is not None:       # Theorem 1 of both documents: one theorem printed twice?
                pair = [label_unit.get(h[1]) for side in (numbering.get("main"), local)
                        for h in [tt.printed_owner(kind, num, False, side, None, PROVABLE)[0]] if h]
                if len(pair) == 2 and pair[0] in restates.get(pair[1], ()):
                    own.append(pair[0])
                    continue
                if len(pair) == 2 and any({*d[:2]} == {*pair} for d in differs):
                    twice[reason] = set(pair)           # restatement_differs asks about it
            here = label_unit if hit and hit[0] in {d.role for d in docs} else None
            u = None if hit is None else here.get(hit[1]) if here is not None else (foreign or {}).get(hit)
            if u is not None:
                own.append(u)
            else:
                why.append(reason or "%s %s has no label" % (kind, num))
        return list(dict.fromkeys(own)), why

    differs = []
    for u in units:
        for title in (u.get("title"), unnumbered.get(u.get("env"))):
            t, w = tt.proof_title(title) if title else None, place(u["source_path"], u["char_start"], u["char_end"])
            again = bool(t and re.search(r"(?i)\brestat|\brepeat|\brecall", t.text))
            if t is None or w is None:
                continue
            if tt.names_one_result(t) and (t.labels or t.other_labels or t.main_paper or again
                                           or u.get("env") in unnumbered) or again:
                named = resolve(t, w[0])[0] or [label_unit[x] for x in t.other_labels if x in label_unit]
                for x in named:                         # one statement printed twice: one proof serves both
                    if x == u["unit_id"] or x not in kinds:
                        continue
                    apart = tt.difference(key(x) or (), key(u["unit_id"]) or ())
                    if apart is None:
                        restates.setdefault(u["unit_id"], []).append(x)
                        restates.setdefault(x, []).append(u["unit_id"])
                    else:
                        differs.append((u["unit_id"], x, w, t.text, apart))

    items = []
    for i, p in enumerate(proofs):
        w = place(p["source_path"], p["char_start"], p["char_end"])
        if w:
            a, b = (docs[w[0]].at(p["source_path"], p[x]) for x in ("body_start", "body_end"))
            t = tt.proof_title(p["opt"])
            items.append({"i": i, "doc": w[0], "start": w[1], "end": w[2], "body": a, "body_end": b, "title": t,
                          "owners": [], "via": None, "cands": (), "sketch": bool(t and t.sketch),
                          "empty": tt.no_argument(docs[w[0]].text[a:b])})
    items.sort(key=lambda x: (x["doc"], x["start"]))

    def take(it):
        """What people recorded inside a proof environment for other results than its own, and whether that is all."""
        text = docs[it["doc"]].text
        it["held"] = held(it["doc"], it["start"], it["end"], it["owners"])
        it["taken"] = bool(it["held"]) and tt.no_argument(
            "\n\n".join(text[x:y] for x, y in _subtract(it["body"], it["body_end"], it["held"])))

    regions, breaks, titles = [], [], []
    for k, d in enumerate(docs):
        heads = tt.headings(d.text)
        titles += [(k, h.start, h.end) for h in heads]
        breaks += [(k, h.start) for h in heads if h.level <= tt.LEVELS["subsubsection"]]
        for r in tt.proof_regions(d.text, heads):
            own, why = resolve(r.title, k)
            if why and own:
                report("proof_title_unresolved", k, r.heading.start, r.title.text, "; ".join(why), credits=own)
            elif not own and not why:
                continue                                # a step of the text around it
            # a run-in heading inside a proof environment announces a part of that proof
            inside = max((it for it in items if it["doc"] == k and it["body"] <= r.heading.start < it["end"]),
                         key=lambda it: it["start"], default=None)
            regions.append({"doc": k, "start": r.heading.start, "body": r.heading.end, "owners": own,
                            "end": min(r.end, inside["body_end"]) if inside else r.end, "inside": inside,
                            "title": r.title, "why": "; ".join(why)})

    for it in items:                                    # what it stands in: a proof, or a place recorded by a person
        around = [(o["start"], o["end"], "part of the enclosing proof") for o in items if o is not it and o["doc"] == it["doc"]
                  and o["start"] <= it["start"] and it["end"] <= o["end"]]
        around += [(r[2], r[3], "recorded") for r in recorded if covers(r, it["doc"], it["start"], it["end"])]
        it["outer"] = min(around, key=lambda o: o[1] - o[0], default=None)
    proved = {u for r in regions if r["inside"] is None and not r["title"].sketch for u in with_restated(r["owners"])}
    proved |= set(given)
    rest = []
    for it in items:
        t = it["title"]
        if t is None or not (t.labels or t.printed):    # "Proof using Lemma 2" names nothing that it proves
            take(it)
            if it["empty"] or it["taken"]:
                it["via"] = "empty" if it["empty"] else "recorded"
            else:
                rest.append(it)
            continue
        it["owners"], why = resolve(t, it["doc"])
        it["via"] = "title"
        take(it)
        if it["empty"] or it["taken"] and not it["owners"]:
            it["cands"], it["owners"], it["via"] = tuple(it["owners"]), [], "empty" if it["empty"] else "recorded"
            continue
        if why:
            report("proof_title_unresolved", it["doc"], it["start"], t.text, "; ".join(why), credits=it["owners"])
        elif not it["owners"]:                          # the title cites something that is no result: no name given
            rest.append(it)
        if not it["sketch"]:
            proved |= set(with_restated(it["owners"]))
    for it in rest:
        k, start = it["doc"], it["start"]
        text = docs[k].text
        parts = [r for r in regions if r["inside"] is it]
        if parts and it["title"] is None and _blank(text[it["body"]:parts[0]["start"]]):
            it["via"] = "holds the headed proofs"        # \begin{proof} \textbf{Proof of Theorem 1.} ...
            proved |= {u for r in parts if not r["title"].sketch for u in with_restated(r["owners"])}
            continue
        if it["title"] is not None and it["title"].labels:
            it["via"] = "step"                          # "Proof of (12)": what it is part of owns it
            continue
        lo, _hi, inside = it["outer"] or (-1, None, None)
        before = [s for s in provable if s[0] == k and lo <= s[1] and s[2] <= start]
        last = max(before, key=lambda s: s[2], default=None)
        open_ = [s for s in before if s[3] not in proved]
        since = max((b for q, b in breaks if q == k and b < start), default=-1)
        near = {s[3]: s for s in open_ if s[1] >= since}
        reg = max((r for r in regions if r["doc"] == k and r["body"] <= start < r["end"]
                   and (inside != "recorded" or lo <= r["start"])), key=lambda r: r["start"], default=None)
        under = {s[3] for s in open_ if reg is not None and s[1] >= reg["body"]}
        everything = {s[3] for s in open_}
        if inside is None:                              # a supplement proof may prove a result of the main text
            everything |= {s[3] for s in provable if s[0] < k and s[3] not in proved}
        if last is not None and _blank(text[last[2]:start]):
            it["owners"], it["via"] = [last[3]], "adjacent"
            row = [last]                                # Lemma 1, Lemma 2, Proof: the proof may cover both
            for s in sorted(open_, key=lambda s: s[2], reverse=True):
                if s[2] <= row[-1][1] and _blank(text[s[2]:row[-1][1]]):
                    row.append(s)
            it["cands"] = tuple(s[3] for s in reversed(row)) if len(row) > 1 else ()
        elif inside is not None and not open_ and (inside != "recorded" or reg is None):
            it["via"] = inside
            continue
        elif reg is not None and not under:
            it["owners"], it["via"] = list(reg["owners"]), "heading"
            it["sketch"] = it["sketch"] or reg["title"].sketch
            if not reg["owners"]:
                it["via"] = "under an unresolved heading"   # reported with the heading
                continue
        elif len(near) == 1:
            it["owners"], it["via"] = list(near), "nearest"
        elif len(everything) == 1:
            it["owners"], it["via"] = list(everything), "only"
        else:
            it["via"], it["cands"] = "ambiguous" if everything else "orphan", tuple(near or sorted(everything, key=str))
            report("proof_unattributed", k, start, candidates=it["cands"],
                   reason="%d unproved results come before it" % len(everything))
            continue
        if not it["sketch"]:
            proved |= set(with_restated(it["owners"]))

    def argues(r, holes):
        """Is there an argument under a heading outside the given stretches and the headings in between?"""
        holes = holes + [(a, b) for k, a, b in titles if k == r["doc"] and r["body"] <= a < r["end"]]
        return not tt.no_argument("\n\n".join(docs[r["doc"]].text[a:b] for a, b in _subtract(r["body"], r["end"], holes)))

    for r in regions:                                   # an unresolved heading matters when a proof rests on it alone
        if r["owners"]:
            continue
        under = [o for o in items if o["doc"] == r["doc"] and r["body"] <= o["start"] < r["end"]]
        holes = [(s[1], s[2]) for s in spots if s[0] == r["doc"] and r["body"] <= s[1] < r["end"]]
        holes += [(o["start"], o["end"]) for o in under                 # settled, or reported in their own right
                  if o["owners"] or o["via"] in ("title", "ambiguous", "orphan", "empty", "recorded")]
        holes += [(o["start"], o["end"]) for o in regions if o is not r and o["doc"] == r["doc"]
                  and r["body"] <= o["start"] < r["end"]]
        holes += held(r["doc"], r["start"], r["end"], ())
        if any(o["via"] == "under an unresolved heading" for o in under) or argues(r, holes):
            report("proof_title_unresolved", r["doc"], r["start"], r["title"].text, r["why"])

    blocks, hollow = [], []

    def credit(owners, **more):
        owners = tuple(o for o in with_restated(owners) if o not in given)
        if owners:
            blocks.append(Block(owners=owners, **more))

    def conflict(rec, o=None):
        """A recorded place holds text that the title or heading of `o` gives to other results, or only statements."""
        left = tuple(u for u in o["owners"] if u not in given) if o else ()
        if left or o is None:
            void.setdefault(rec, {
                "code": "proof_place_conflict", "doc": rec[1], "pos": o["start"] if o else rec[2],
                "title": o["title"].text if o else None, "candidates": (rec[0], *left),
                "credits": (rec[0],) if len(given[rec[0]]) > 1 else (),
                "reason": "the text recorded for the first of these results belongs to the proof that this title gives to "
                          "the others" if o else "the text recorded for this result holds only statements"})

    def lost(o):
        """Everything a title or heading gives to its results is recorded for others."""
        for rec in recorded:
            if rec[1] == o["doc"] and rec[2:] in held(o["doc"], o["start"], o["end"], o["owners"]):
                conflict(rec, o)

    spans = lambda some: [(o["start"], o["end"]) for o in some]
    outline = lambda o: o["sketch"] if "sketch" in o else o["title"].sketch         # a proof environment, a heading
    for rec in recorded:
        uid, k, a, b = rec
        holes = [(s[1], s[2]) for s in spots if s[0] == k and s[1] < b and a < s[2]]
        holes += [r[2:] for r in recorded if covers(rec, *r[1:]) and not covers(r, *rec[1:])]
        own, others = [], []
        for o in items + regions:
            if o["doc"] == k and o["start"] < b and a < o["end"]:
                (others if o["owners"] and of_others(uid, o["owners"]) else own).append(o)
        for o in others:
            if covers(rec, k, o["start"], o["end"]):
                holes.append((o["start"], o["end"]))
            elif a < o["body"] and (o in regions or o["via"] == "title"):       # its title, but not all of it
                conflict(rec, o)
        heads = [o for o in own if o in regions and outline(o)]
        full = [o for o in own if o in items and not o["empty"] and not outline(o) and (
            o["via"] == "title" or not any(h["start"] <= o["start"] < h["end"] for h in heads))]
        if full:                                        # beside the full proof its sketch is not needed
            holes += spans(o for o in own if outline(o))
        ranges = tuple(_subtract(a, b, holes))
        if tt.no_argument("\n\n".join(docs[k].text[x:y] for x, y in ranges)):
            if tt.no_argument(docs[k].text[a:b]):
                hollow.append((k, a, b, None, (uid,)))
            else:
                conflict(rec, next((o for o in others if o in regions or o["via"] == "title"), None))
            continue
        blocks.append(Block(doc=k, start=a, end=b, owners=(uid, *(o for o in with_restated([uid]) if o not in given)),
                            via="recorded", sketch=not full and any(outline(o) for o in own), ranges=ranges, body=ranges,
                            proof=None, title=None))
    absorbed = {i for i, it in enumerate(items) if not it["owners"] and it["via"] != "empty"
                and any(covers(r, it["doc"], it["start"], it["end"]) for r in recorded)}
    for r in regions:
        if not r["owners"] or r["inside"] and set(r["owners"]) <= set(r["inside"]["owners"]):
            continue
        if any(o is not r and o["doc"] == r["doc"] and o["start"] <= r["start"] and r["end"] <= o["end"]
               and set(r["owners"]) <= set(o["owners"]) and outline(o) == outline(r) for o in regions):
            continue                                    # inside a longer stretch that proves the same results
        text = docs[r["doc"]].text
        holes = [(s[1], s[2]) for s in spots if s[0] == r["doc"] and r["body"] <= s[1] < r["end"]]
        holes += [(o["start"], o["end"]) for o in regions if o is not r and o["doc"] == r["doc"]
                  and r["body"] <= o["start"] < r["end"] and not set(o["owners"]) <= set(r["owners"])]
        mine = []
        for i, it in enumerate(items):
            if it["doc"] == r["doc"] and r["body"] <= it["start"] < r["end"]:
                if it["owners"] and set(it["owners"]) == set(r["owners"]):
                    mine.append(i)                      # a proof of one of several targets stays that target's own
                elif it["owners"] or it["via"] in ("empty", "ambiguous", "orphan"):
                    holes.append((it["start"], it["end"]))
        # Beside a full proof its sketch is not needed; without one, the words around a sketch do not make it a proof.
        full = [i for i in mine if not outline(items[i])]
        inner = [o for o in regions if o is not r and o["doc"] == r["doc"] and r["body"] <= o["start"] < r["end"]
                 and outline(o) and set(o["owners"]) <= set(r["owners"])]
        apart = full if outline(r) else [i for i in mine if i not in full] if full else []
        holes += spans(items[i] for i in apart) + (spans(inner) if full and not outline(r) else [])
        own = [i for i in mine if i not in apart]
        taken = held(r["doc"], r["start"], r["end"], r["owners"])
        if not argues(r, holes + taken + spans(items[i] for i in own) + spans(inner)):
            if not mine and not inner and taken and argues(r, holes):
                lost(r)
            elif not mine and not inner:
                hollow.append((r["doc"], r["start"], r["end"], r["title"].text, tuple(r["owners"])))
            continue                                    # nothing but proofs with a title or heading of their own
        absorbed |= set(own)
        body = [(a, b) for a, b in _subtract(r["body"], r["end"], holes + taken) if not _blank(text[a:b])]
        whole = [(r["start"], body[0][1])] + body[1:] if body[0][0] == r["body"] else [(r["start"], r["body"])] + body
        credit(r["owners"], doc=r["doc"], start=r["start"], end=r["end"], via="heading",
               sketch=outline(r) or not full and bool(own or inner), ranges=tuple(whole), body=tuple(body), proof=None,
               title=r["title"].text, head=((r["start"], r["body"]),), named=r["title"].labels, uses=r["title"].uses,
               uses_typed=r["title"].uses_typed)
    for i, it in enumerate(items):
        if it["owners"] and i not in absorbed:
            t = it["title"]
            if it["taken"]:
                lost(it)
                continue
            credit(it["owners"], doc=it["doc"], start=it["start"], end=it["end"], via=it["via"], sketch=it["sketch"],
                   ranges=tuple(_subtract(it["start"], it["end"], it["held"])), proof=it["i"], candidates=it["cands"],
                   body=tuple(_subtract(it["body"], it["body_end"], it["held"])), title=t.text if t else None,
                   head=((it["start"], it["body"]),), named=t.labels if t else (), uses=t.uses if t else (),
                   uses_typed=t.uses_typed if t else ())
        elif it["via"] == "empty":
            before = [s for s in provable if s[0] == it["doc"] and s[2] <= it["start"]]
            last = max(before, key=lambda s: s[2], default=None)
            near = (last[3],) if last and _blank(docs[it["doc"]].text[last[2]:it["start"]]) else ()
            hollow.append((it["doc"], it["body"], it["body_end"], it["title"].text if it["title"] else None,
                           it["cands"] or near))
    done = {o for b in blocks if not b.sketch for o in b.owners}
    for k, a, b, title, owners in hollow:               # it matters when the result has no other proof
        left = [o for o in owners if o not in done]
        if left or not owners:
            problems.append({"code": "proof_without_argument", "doc": k, "pos": a, "title": title, "candidates": tuple(left),
                             "reason": "holds no argument (%s)" % _short(docs[k].text[a:b]), "credits": ()})
    for one, other, w, title, apart in differs:         # so does a repetition with other words
        left = [o for o in (one, other) if o not in done and o not in given]
        if left:
            report("restatement_differs", w[0], w[1], title, "the statement differs from the one it repeats: %s; record the "
                   "proof of each" % apart, left)
    asked = {o for x in problems if x["code"] == "restatement_differs" for o in x["candidates"]}
    problems = [x for x in problems if x["code"] != "proof_title_unresolved" or x["credits"]
                or not twice.get(x["reason"], set()) & asked]
    if void:                                            # read the paper again without these places
        kept = {uid: [p for p in places if all((uid, tuple(p)) != source[rec] for rec in void)]
                for uid, places in given.items()}
        again = attribute(units, proofs, labels, docs, numbering, anchors, foreign, kept, unnumbered)
        again.problems.extend(void.values())
        again.problems.sort(key=lambda x: (x["doc"], x["pos"]))
        return again
    problems.sort(key=lambda x: (x["doc"], x["pos"]))
    blocks.sort(key=lambda b: (b.doc, b.start))
    loose = [Loose(it["i"], "part of a headed proof" if i in absorbed else it["via"], it["cands"])
             for i, it in enumerate(items) if i in absorbed or not it["owners"]]
    return Attribution(blocks, problems, in_statement, loose)
