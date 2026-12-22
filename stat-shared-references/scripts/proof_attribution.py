r"""Which text proves which result. One rule set for proof_index.py and proofaudit/tex_index.py.

Evidence, strongest first:
  recorded   a person gave the place of the proof (proofaudit freeze --proof-at)
  title      the proof's own title names the result, by \ref or by printed number through a current .aux
  adjacent   the untitled proof directly follows the statement (or its \restatable repetition)
  heading    the proof stands under "Proof of <result>" (a section, or a bold run-in heading), with no
             unproved result in between; without a proof environment the text under that heading is the proof.
             Of the text after a proof environment there, only what says that the proof goes on counts: a heading such
             as "Step 2", or "It remains to show" right after the environment. The rest is left out, and
             proof_end_unclear lists all of it by its lines, headings and formulas too; when it argues, or the section
             goes on with the proof or ends it after that text, the result waits for a person's answer. It also waits
             when the text counts and makes two proofs rest on one another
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


# ---------------------------------------------------------------- the text after a proof environment
# The author has ended the proof, and text goes on under the heading. No list of words can tell a last step from a comment
# in every case ("The bound agrees with that of Theorem 2"), so the text counts only where it says that the proof goes on.
# All else is a question for a person: the lists below hold plain cases, and what they do not know is asked.
_KINDS = r"(?:" + "|".join(tt.KIND_WORDS[k] for k in PROVABLE) + r")(?![A-Za-z])"
_PART = r"(?:cases?|parts?|claims?|directions?|inequalit(?:y|ies)|bounds?|terms?|steps?|statements?|assertions?|items?)"
_OWN_PART = (                       # "the second claim", "part (b)", "(ii)"; not "the lower bound", which may be a new claim
    r"(?:(?:the\s+)?(?:(?:first|second|third|fourth|last|other|remaining|general|reverse|opposite)\s+)+" + _PART +
    r"(?![a-z])|(?:the\s+)?" + _PART + r"\s*\(?(?:[ivx]+|[a-z]|\d+)(?![a-z])|(?:the\s+)?converse(?![a-z])|"
    r"\((?:[ivx]+|[a-z]|\d[\d.]*|\x01\d+\x02)\))")
_SECTION = r"(?:this|the|our)\s+(?:(?:sub)?section|paper|appendix|discussion)\b"
_LEAD = (r"(?:(?:now|then|next|finally|lastly|first(?:ly)?|second(?:ly)?|third(?:ly)?|here|below|also|still|briefly|only|must|can|to|we|"
         r"let\s+us|have\s+to|need\s+to|in\s+what\s+follows)[\s,]+)")
_STILL_RE = re.compile(             # "It remains to show", "We are left to bound", "To complete the proof"
    r"\W*(?:(?:it|what|all\s+that|there)\s+(?:(?:now|only|still|thus|therefore)\s+)*remains\s+(?:(?:is|only|now|therefore)\s+)*|"
    r"we\s+are\s+(?:now\s+)?left\s+)to\s+(?:be\s+)?(?P<verb>[a-z]+)|"
    r"\W*" + _LEAD + r"+(?:complet|conclud|finish)[a-z]*\b(?!\s+(?:" + _SECTION + r"|by\b|with\b))", re.I)
_USING_RE = re.compile(             # "It remains to" ... "apply Theorem 2": a step, whatever the theorem says
    r"(?:use|apply|invoke|combine|insert|plug|substitute|employ|appeal|quote|recall|cite)\Z", re.I)
_SPEAKS_OF_RE = re.compile(r"(?:discuss|compare|comment|remark|mention|illustrate|describe|introduce|present|review|explain|interpret|"
                           r"relate|summari[sz]e)\Z", re.I)
_GOES_ON_RE = re.compile(           # at the start of a paragraph: "We turn to the second case", "For part (b)", "Proof of (ii)"
    r"\W*(?:" + _LEAD + r"+(?:(?:re)?turn\s+to|consider|treat|handle|address|discuss|deal\s+with|prove|show|establish|verify|check|"
    r"derive|bound|control)\s+(?:that\s+)?" + _OWN_PART +
    r"|(?:(?:the\s+)?proofs?\s+(?:of|for)|for|as\s+(?:for|to)|regarding|concerning)\s+" + _OWN_PART + r")", re.I)
_THEN_RE = re.compile(r"\W*(?:(?:now|then|next|finally|lastly|similarly|likewise)[\s,]+)?", re.I)
_HEAD_ON_RE = re.compile(r".*\b(?:complet\w+|end|conclusion|rest|remainder|continuation)\b.*\b(?:proof|argument)\b", re.I)
_STEP_HEAD_RE = re.compile(         # a numbered heading belongs to the proof even when it names a result: "Step 2: apply Theorem 2"
    r"\W*(?:sub)?(?:case|part|step|stage|phase)\s*\(?(?:[ivx]+|[a-z]|\d+)(?![a-z])", re.I)
_PROVES_RE = re.compile(r"\W*" + _LEAD + r"+(?:prove|show|establish)\b", re.I)     # "We now prove" ... "Theorem 2"
_NAMED_RE = re.compile(r"\s*(?:(?:the|our|its)\s+)?(?:(?:proofs?|statements?)\s+(?:of|for)\s+(?:the\s+)?)?"
                       r"(?P<name>(?P<kind>" + _KINDS + r")\s*(?:\x01\d+\x02|" + tt.NUMBER + r")|\x01\d+\x02)", re.I)
_MAY_NAME_RE = re.compile(r"\x01|\b" + _KINDS, re.I)
_TURNS_RE = re.compile(             # "Next we discuss" ... "the scope of Theorem 2", or Theorem 2 itself
    r"\W*" + _LEAD + r"*(?:discuss|comment\s+on|remark\s+on|compare|present|introduce|describe|illustrate|review|add|give|make|"
    r"(?:turn|move\s+on)\s+to|(?:conclude|close|end|finish)(?:\s+" + _SECTION + r")?\s+(?:with|by))\s+", re.I)
_TOPIC_RE = re.compile(
    r"(?:(?:the|its|their|an?|some|several|few|two|three|possible|further|other|main|brief|short|these)\s+)*"
    r"(?:scope|implications?|limitations?|significance|interpretations?|literature|(?:related|earlier|previous|existing)\s+"
    r"(?:work|results|literature)|examples?|applications|extensions|simulations?|experiments?|open\s+(?:questions?|problems?)|"
    r"remarks?|comments?|discussion)\b", re.I)
_LABEL_RE = re.compile(r"\W*(?:(?:remarks?|comments?|discussion|examples?)\s*(?:[A-Z]?\d[\d.]*\s*)?(?:\([^()]*\)\s*)?[.:](?=\s|\Z)|"
                       r"it\s+(?:remains|is)\s+(?:an\s+)?(?:\w+\s+)?open\b)", re.I)
_ASIDE_RE = re.compile(
    r"\W*(?:(?:some|further|additional|other|final|concluding|technical|historical|general)\s+)*(?:remarks?|comments?|discussion|"
    r"examples?|simulations?|literature|related\s+work|bibliographic(?:al)?\s+notes|(?:auxiliary|technical|supporting|additional|"
    r"further|other|preliminary)\s+(?:results|lemmas|theorems|propositions|corollaries))"
    r"(?:\s*[A-Z]?\d[\d.]*)?(?:\s*\([^()]*\))?(?:\s+(?:on|about|concerning|regarding)\b.*)?\W*\Z", re.I)
_OPENS_RE = re.compile(             # right before a statement: "The following lemma is a consequence of Theorem 2."
    r"\W*(?:(?:the|our)\s+)?(?:following|next)\s+(?:\w+\s+)?(?:results?|theorems?|lemmas?|propositions?|corollar(?:y|ies))\s+(?:"
    r"(?:is|are)\s+(?:(?:an?|the|our)\s+)?(?:\w+\s+)?(?:immediate|direct|consequences?|results?|corollar(?:y|ies)|extensions?|"
    r"analogues?|versions?|generali[sz]ations?|counterparts?|variants?|special\s+cases?)|"
    r"(?:extends?|generali[sz]es?|strengthens?|refines?|complements?|summari[sz]es?|concerns?|illustrates?))\b", re.I)
_CLOSES_RE = re.compile(            # "This completes the proof of Theorem 1", "The proof is complete", "which proves the claim"
    r"\b(?:(?:(?:complet|conclud|finish|end)(?:es|s|ed|ing)\s+(?:(?:the|our|this|its)\s+)?(?:\w+\s+)?(?:proof|argument)s?|"
    r"(?:proof|argument)s?(?P<of>\s+(?:of|for)\s[^.]{1,80}?)?\s+is\s+(?:(?:now|thus|then|therefore|hence|also)\s+)*"
    r"(?:completed?|finished|concluded|done))|"
    r"(?P<claim>(?:proves|establishes)\s+(?:the|our)\s+(?:theorem|lemma|proposition|corollary|claim|result|assertion|statement))|"
    r"(?P<mark>q\.?\s?e\.?\s?d))\b", re.I)
_NOT_YET_RE = re.compile(r"\b(?:not|never|almost|nearly|essentially|if|once|when|until|before|after|unless|would|could|might)\b[^,;]*\Z",
                         re.I)
_THE_RESULT_RE = re.compile(r"\s*(?:the|our|this)\s+(?:main\s+)?(?:theorem|lemma|proposition|corollary|result)\b", re.I)
_OF_RE = re.compile(r"\s*(?:of|for)\b", re.I)
_BARE_RE = re.compile(r"(?:\W|\b(?:this|that|which|it|and|also|now|so|thus|hence|therefore|then|finally|with|the|of|for)\b)*\Z", re.I)
_MARK_RE = re.compile(r"\\(?P<qed>qed(?:here|symbol)?)?(?(qed)|(?:(?:black)?square|Box|[hH]almos|eop))(?![A-Za-z@])[\s$}]*\Z")
_REASON_RE = re.compile(            # makes a sentence more than an announcement
    r"\b(?:by|hence|thus|therefore|consequently|whence|since|because|so|which|then|holds?|follows?|impl(?:y|ies)|yields?|gives?|"
    r"shows?|proves?|establish(?:es)?|leads?|to\s+(?:show|prove|get|obtain|bound|derive|establish|conclude|complete|finish))\b", re.I)
_ARGUES_RE = re.compile(            # in the words of a stretch or in its source: it may be an argument
    r"\x01|" + _KINDS + r"\s+" + tt.NUMBER + r"|\b(?:by|hence|thus|therefore|consequently|accordingly|whence|since|because|so|then|let|"
    r"suppose|assume|using|via|from|appl(?:y|ies|ying)|combin(?:e|es|ing)|substitut\w+|follows?|impl(?:y|ies)|yields?|gives?|shows?|"
    r"proves?|establish(?:es)?|leads?|needs?|needed|used|requires?|required|we\s+(?:have|obtain|get|conclude|deduce|find|see|note))\b|"
    r"\\\[|\$\$|\\begin\s*\{(?:equation|align|gather|multline|eqnarray)|[=<>\u2264\u2265]|"
    r"\\(?:leq?|geq?|lesssim|gtrsim|to|sim|approx|equiv|subset\w*|in)(?![A-Za-z])", re.I)
_LAYOUT_RE = re.compile(r"\\(?:label|begin|end|[vh]space\*?)\s*\{[^{}]*\}|\\[vh]skip" + tt.GLUE)
_NOTHING_RE = re.compile(
    _LAYOUT_RE.pattern + r"|\\\\\*?(?:\s*\[[^\[\]]*\])?|\\(?:[\s,;:!/]|\Z)|\\color\s*\{[^{}]*\}|"
    r"\\(?:set|addto)(?:counter|length)\s*\{[^{}]*\}\s*\{[^{}]*\}|"
    r"\\(?:(?:small|med|big|good|page|nopage|line|fil)?(?:skip|break)|noindent|par|indent|[hv]fil+|q?quad|hrule|relax|centering|null|strut|"
    r"(?:new|clear|cleardouble)page|FloatBarrier|(?:normal|footnote|script)size|small|tiny|[lL]arge|LARGE|normalfont|allowdisplaybreaks|"
    r"(?:it|up|bf|md|sl|sc|rm|sf|tt)(?:shape|series|family)?)(?![A-Za-z@])|[\s~{}$.,;:]")
_BREAK_RE = re.compile(r"\n[ \t]*\n|\\par(?![A-Za-z@])")
_DISPLAY_END = r"(?:\\\]|\\end\s*\{[^{}]*\})"
_SENTENCE_RE = re.compile(
    r"(?:" + "".join(r"(?<!\b%s)" % x for x in ("cf", r"i\.e", r"e\.g", "vs", "resp", "al", "Eq", "Eqs", "Fig", "Figs", "Sec", "Thm",
                                               "Lem", "Prop", "Cor")) +
    r"[.!?][)}\]'\u2019]*(?:\s*(?:" + _DISPLAY_END + r"|\$\$))*|" + _DISPLAY_END + r")\s+(?=[A-Z\\($])")


def _nothing(text):
    """Does this print neither a word nor a formula? An end-of-proof sign is neither; a command that is not known to be
    layout may be a formula."""
    return not _NOTHING_RE.sub("", _MARK_RE.sub("", text))


def _words(text):
    """(plain words, references) of a sentence or a heading, the layout before the first word left out."""
    return tt.plain_title(re.sub(r"^(?:[\s{}~\[\]]|\\[A-Za-z@]+\*?)+", "", _LAYOUT_RE.sub(" ", text)))


def _sentences(text, stretches, heads):
    """(start, end, place) of what stands in the stretches: the headings ("head") and the sentences ("par" for the first one
    of a paragraph, "" for the others)."""
    def cut(lo, hi, rx):
        ends = [m.end() for m in rx.finditer(text, lo, hi)]
        return [(a, b) for a, b in zip([lo] + ends, ends + [hi]) if a < b]
    for lo, hi in stretches:
        for a, b in [h for h in heads if lo <= h[0] < hi] + [(hi, hi)]:
            for par in cut(lo, a, _BREAK_RE):
                some = [x for x in cut(*par, _SENTENCE_RE) if not _blank(text[x[0]:x[1]]) or _MARK_RE.search(text[x[0]:x[1]])]
                yield from ((*x, "" if n else "par") for n, x in enumerate(some))
            if a < b:
                yield a, b, "head"
            lo = b


class _Reader:
    """What a sentence after the proof environment, or a heading there, says about the proof."""

    def __init__(self, whose, statements, text):
        self.whose, self.statements, self.text = whose, statements, text

    def who(self, words, refs, at):
        """The result named at words[at:]: "ours" (of the heading), "other", "unknown" (a number that cannot be read), or
        None when no result is named there."""
        m = _NAMED_RE.match(words, at)
        if not m:
            return None
        name = re.sub("\x01(\\d+)\x02", lambda x: "\\ref{%s}" % ",".join(refs[int(x.group(1))]), words[m.start("name"):][:200])
        found = self.whose(name)
        return found if found != "unknown" or m.group("kind") else None         # a bare \ref may be an equation

    def names(self, words, refs, at=0):
        """Is another result named in words[at:]? "other", "unknown" (perhaps, by a number that cannot be read) or None."""
        named = {self.who(words, refs, m.start()) for m in _MAY_NAME_RE.finditer(words, at)}
        return next((x for x in ("other", "unknown") if x in named), None)

    def speaks(self, words, refs, place, end):
        """"still" ("It remains to show") or "on" ("(ii)", as an item of a remark may begin too): it says that the proof goes
        on; "away" (it turns to something else), "proves" (it turns to the proof of another result), "opens" (it announces
        the statement that follows) or None. What names another result may set the two side by side ("It remains to show that
        the bound of Theorem 2 is attained"), so it does not go on by itself."""
        if place != "head" and _LABEL_RE.match(words):
            return "away"
        still = _STILL_RE.match(words)
        if still:
            verb = still.group("verb") or ""
            return None if _SPEAKS_OF_RE.match(verb) or self.names(words, refs) and not _USING_RE.match(verb) else "still"
        if place and (_GOES_ON_RE.match(words) or tt.CONTINUES_RE.match(words, _THEN_RE.match(words).end())):
            return None if self.names(words, refs) and not (place == "head" and _STEP_HEAD_RE.match(words)) else "on"
        if place == "head":
            if _ASIDE_RE.match(words) or self.who(words, refs, 0) == "other":
                return "away"
            return "on" if _HEAD_ON_RE.match(words) and not self.names(words, refs) else None
        proves = place and _PROVES_RE.match(words)
        if proves and self.who(words, refs, proves.end()) == "other" and not _REASON_RE.search(words, proves.end()):
            return "proves"
        turn = _TURNS_RE.match(words)
        if turn:
            topic = _TOPIC_RE.match(words, turn.end())
            if (topic or self.who(words, refs, turn.end()) == "other") and not _REASON_RE.search(words, turn.end()):
                return "away"
        opens, at = _OPENS_RE.match(words), min((x for x in self.statements if x >= end), default=None)
        if opens and at is not None and _blank(self.text[end:at]) and not _REASON_RE.search(words, opens.end()):
            return "opens"
        return None

    def ends(self, words, refs, raw):
        """What ends here: "proof", "part" ("the proof of the upper bound", of whatever it is), "other" (the proof of another
        result), "mark" (an end-of-proof sign) or None."""
        found = {"mark"} if _MARK_RE.search(raw) else set()
        for m in _CLOSES_RE.finditer(words):
            if _NOT_YET_RE.search(words[:m.start()]):
                continue
            if m.group("mark") or m.group("claim"):
                found.add("mark" if m.group("mark") else "part")
                continue
            of = _OF_RE.match(words, m.start("of") if m.group("of") else m.end())
            other = self.names(words, refs, of.end()) if of else None
            if other:
                found.add("other" if other == "other" else "part")
                continue
            it = (_NAMED_RE if self.who(words, refs, of.end()) else _THE_RESULT_RE).match(words, of.end()) if of else None
            rest = words[it.end():m.end("of")] if it and m.group("of") else ""
            rest += words[max(m.end(), it.end() if it else 0):]
            found.add("part" if of and not it or re.search(r"[^\W_]", re.sub(r"\\[A-Za-z]+", "", rest)) else "proof")
        return next((x for x in ("proof", "part", "other", "mark") if x in found), None)

    def bare(self, words, refs):
        """Does the sentence say nothing but that a proof has ended? Then it speaks of the environment before it."""
        m = _CLOSES_RE.search(words)
        return not words or bool(m and _BARE_RE.match(words[:m.start()]) and not self.names(words, refs) and not _ARGUES_RE.search(
            re.sub("\x01\\d+\x02|" + _KINDS + r"\s+" + tt.NUMBER, "", words[m.end():])))


def _after_proof(text, stretches, heads, statements, whose, circle=False):
    """The text after the last proof environment under a heading, read sentence by sentence: (the stretches that belong to
    the proof, what is said by the rest [(place, words, why)]).
    The result has its proof. More of it is what says so: a heading ("Step 2"), or the sentence that comes next after the
    environment ("It remains to show"), and all that follows up to the next heading. The title of the environment does not
    count: "Proof of the claim" may prove a step of a proof in running text or the result itself.
    why: "circle" (all of it, when with it two proofs would rest on one another), "conflict" (the paper goes on with the
    proof, or ends it, after that text), "argues" (it may be an argument and does not say of what), "" (none of these).
    statements: where the statements in between begin; whose(name): "ours", "other" or "unknown" for a result named there."""
    reader, kept, out, left, state = _Reader(whose, statements, text), [], [], [], "closed"
    # state: also "open" (the proof goes on), "done" (it is said to be complete), "theirs" (the proof of another result, up to
    # its end), "away" (this paragraph is about something else), "aside" (all under this heading is); out: what was left out
    # since the environment or the last heading, and may turn out to be followed by more of the proof

    def settle(why=None):
        for a, b, words, own in out:
            argues = _ARGUES_RE.search(words) or _ARGUES_RE.search(text[a:b])
            left.append((a, re.sub("\x01\\d+\x02", "(ref)", words) if re.search(r"[^\W_]", words) else text[a:b],
                         (own if why is None else why) if argues or why == "conflict" and (a, b) == here[:2] else ""))
        out.clear()

    for a, b, place in _sentences(text, stretches, heads):
        (words, refs), sign = _words(text[a:b]), _MARK_RE.search(text[a:b])
        here = (a, b, words)
        if _nothing(text[a:b]) and not sign:
            continue                                    # a line break
        if circle:
            out.append((*here, "circle"))
            continue
        if place == "par" and state == "away":          # a turn holds for its paragraph, a heading for all that is under it
            state = "closed"
        says = reader.speaks(words, refs, place, b)
        goes_on = says == "still" or says == "on" and (place == "head" or state in ("open", "closed", "done"))
        if place == "head":
            settle("conflict" if goes_on else None)
            state = "open" if goes_on else "aside" if says else "done" if state == "done" else "closed"
        elif goes_on and state != "open" and (out or state != "closed"):
            out.append((*here, ""))                     # does it go on with the proof, or with what stands in between?
            settle("conflict")
            continue
        elif goes_on:
            settle("conflict")
            state = "open"
        end = None if place == "head" else reader.ends(words, refs, text[a:b])
        if says == "opens" and not end:
            left.append((a, re.sub("\x01\\d+\x02", "(ref)", words), ""))
        elif state == "theirs" and end == "other":      # "This completes the proof of Theorem 2": all of it was that
            out.append((*here, ""))
            settle()
            state = "closed"
        elif state == "open" and says not in ("away", "proves"):
            kept.append((a, b))
            state = {"proof": "done", "mark": "closed"}.get(end, state)
        elif end in ("proof", "part", "mark") and state in ("closed", "done") and not out and reader.bare(words, refs):
            kept.append((a, b))                         # said of the environment
            state = "done" if end == "proof" else state
        elif end == "proof" or end == "part" and state != "done" or end == "mark" and (words or sign and sign.group("qed")):
            out.append((*here, ""))
            settle("conflict")
            state = "done" if end == "proof" else state
        else:
            state = "theirs" if says == "proves" and state != "open" else "away" if says in ("away", "proves") and state in (
                "open", "closed") else state
            out.append((*here, "argues" if state == "closed" else ""))
    settle()
    return kept, sorted(left)


def _excerpt(said, why):
    """How the text that is left out begins, and the first of its sentences that makes the result wait."""
    at = next((i for i, x in enumerate(said) if x[2] == why), 0)
    out, last = "", -1
    for i in [i for i in (0, 1, max(2, at)) if i < len(said)]:
        out += ("; " if i else "") + ("... " if i > last + 1 else "") + "'%s'" % " ".join(said[i][1].split())[:80]
        last = i
    return out + (" ..." if last < len(said) - 1 else "")


def line_range(path, first, last):
    return "%s:%d" % (path, first) if first == last else "%s:%d-%d" % (path, first, last)


class Flat:
    """One document in reading order: the files joined where they are input. Offsets map back to (file, offset)."""

    def __init__(self, role, root, texts, links):
        self.role, self.chunks, self.starts, self.texts = role, [], [], texts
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

    def lines(self, lo, hi):
        """The flat range as "file:first-last", one entry for each file it passes through."""
        out = []
        for p, a, b in self.segments(lo, hi):
            t = self.texts[p]
            a, b = a + len(t[a:b]) - len(t[a:b].lstrip()), a + len(t[a:b].rstrip())
            out.append(line_range(p, t.count("\n", 0, a) + 1, t.count("\n", 0, b) + 1))
        return ", ".join(out)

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


def attribute(units, proofs, labels, docs, numbering, anchors=(), foreign=None, given=None, unnumbered=None, undecided=frozenset()):
    """units: dicts with unit_id, kind, label, title, env, source_path, char_start, char_end;
    proofs: dicts with source_path, char_start, char_end, body_start, body_end, opt (the title or None);
    labels: dicts with label, path, pos; docs: the documents in reading order (Flat, main text first);
    numbering: role -> what its printed numbers rest on (tex_theorems.printed_owner), None when unknown;
    anchors: [(path, start, end, unit_id)], places where a statement is printed again;
    foreign: {(role, label): owner} for results of a document that is not among docs;
    given: unit_id -> [(path, start, end)], the places a person recorded as the proof of a unit (none: it has no
    proof in the source); they replace what the rules below would credit to that unit. A place whose text a title or
    heading gives to another result is void (proof_place_conflict);
    unnumbered: environment name -> declared title, for the environments that print no number;
    undecided: {(doc, start)} of the headings whose text after the proof environment a person has to assign (see circle)."""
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
        if code != "proof_end_unclear" and any(q == k and a <= pos < b for _uid, q, a, b in recorded):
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
        """Is there an argument under a heading (r["body"] to r["end"]) outside the given stretches and the headings in
        between?"""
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

    after = []                                          # (region, the text after its last environment that counts as proof)

    def cited(k, stretches):
        """The results that a text names: by a label in their statement or proof, by number, or between the ends of a range."""
        text, out = docs[k].text, set()

        def units_of(lab):
            ds, unit = defs.get(lab, ()), label_unit.get(lab, in_statement.get(lab))
            w = place(ds[0]["path"], ds[0]["pos"], ds[0]["pos"]) if len(ds) == 1 and ds[0].get("pos") is not None else None
            return {unit} if unit is not None else {o for b in blocks if w and b.doc == w[0] and any(
                x <= w[1] < y for x, y in b.body) for o in b.owners}
        for lo, hi in stretches:
            for _a, _b, lab in tt.iter_refs(text, lo, hi):
                out |= units_of(lab)
            for _a, _b, *ends in tt.ref_ranges(text, lo, hi):
                ends = [s for lab in ends for s in spots if s[3] == label_unit.get(lab)]
                out |= {s[3] for s in spots if ends and min(ends) < s < max(ends) and kinds[s[3]] == kinds[ends[0][3]]}
            for a, b in {x[:2] for x in tt.typed_refs(text, lo, hi)}:
                t = tt.proof_title("Proof of " + text[a:b])
                out |= set(resolve(t, k)[0]) if t else set()
        return out

    def circle(r, stretches):
        """Does the proof of a result that this text names rest on what the heading proves? Whether the text is part of the
        proof or compares the two, a person has to say: counted, it makes the two proofs rest on one another."""
        owners, rests = set(with_restated(r["owners"])), {}
        for b in blocks:
            for o in b.owners:
                rests[o] = rests.get(o, set()) | cited(b.doc, (*b.head, *b.body))
        todo, seen = list(cited(r["doc"], stretches) - owners), set()
        while todo:
            u = todo.pop()
            if u in owners:
                return True
            todo += rests.get(u, set()) - seen
            seen.add(u)
        return False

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
        # What the text after the last full proof of its results is: _after_proof.
        here = [o for o in items if o["doc"] == r["doc"] and r["body"] <= o["start"] < r["end"] and o["owners"]
                and set(o["owners"]) <= set(with_restated(r["owners"])) and not outline(o)] if not outline(r) else []
        if here:
            ours, titled = with_restated(r["owners"]), [o for o in here if o["via"] != "heading"]
            last = max(here, key=lambda o: o["end"])

            def whose(name):
                units = resolve(tt.proof_title("Proof of " + name), r["doc"])[0]
                return "unknown" if not units else "ours" if set(units) & set(ours) else "other"
            holes += held(r["doc"], r["start"], r["end"], r["owners"])
            kept, said = _after_proof(
                text, _subtract(last["end"], r["end"], holes),
                [(a, b) for k, a, b in titles if k == r["doc"] and last["end"] <= a < r["end"]],
                [s[1] for s in spots if s[0] == r["doc"]], whose, (r["doc"], r["start"]) in undecided)
            after += [(r, kept)] if kept else []
            out = [s for s in _subtract(last["end"], r["end"], holes + kept) if not _nothing(text[s[0]:s[1]])]
            holes += [(a, b) for a, b in _subtract(last["end"], r["end"], kept) if not _blank(text[a:b])]
            left = tuple(o for o in r["owners"] if o not in given)
            if out and left:                            # every line that is left out is named: nobody may miss one
                own_words = {u for o in titled for u in with_restated(o["owners"])}
                why = next((w for w in ("circle", "conflict", "argues") if any(x[2] == w for x in said)), "")
                said = said or [(out[0][0], text[slice(*out[0])], "")]
                report("proof_end_unclear", r["doc"], said[0][0], r["title"].text,
                       "the text after the proof environment is not counted as part of the proof%s. Left out: %s (%s)" % (
                           {"circle": ": with it, this proof and that of a result it names would rest on one another",
                            "conflict": ", although the section goes on with the proof, or ends it, after that text",
                            "argues": ", and does not say whether it is", "": ""}[why],
                           ", ".join(docs[r["doc"]].lines(*s) for s in out), _excerpt(said, why)),
                       # a proof with a title of its own does not wait for the answer
                       candidates=left, credits=left if why in ("circle", "conflict") else tuple(
                           o for o in left if o not in own_words) if why else ())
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
        credit(r["owners"], doc=r["doc"], start=r["start"], end=whole[-1][1], via="heading",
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
        again = attribute(units, proofs, labels, docs, numbering, anchors, foreign, kept, unnumbered, undecided)
        again.problems.extend(void.values())
        again.problems.sort(key=lambda x: (x["doc"], x["pos"]))
        return again
    circles = {(r["doc"], r["start"]) for r, some in after if circle(r, some)}
    if circles:                                         # and again without the text that closes them
        return attribute(units, proofs, labels, docs, numbering, anchors, foreign, given, unnumbered, undecided | circles)
    problems.sort(key=lambda x: (x["doc"], x["pos"]))
    blocks.sort(key=lambda b: (b.doc, b.start))
    loose = [Loose(it["i"], "part of a headed proof" if i in absorbed else it["via"], it["cands"])
             for i, it in enumerate(items) if i in absorbed or not it["owners"]]
    return Attribution(blocks, problems, in_statement, loose)
