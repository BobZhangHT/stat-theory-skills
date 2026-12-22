"""Cases that a full audit let through until 2026-12-21. Each one is tested twice: what has to be blocked, and the
ordinary case next to it that has to pass."""
import json
import unittest
from pathlib import Path
from unittest import mock

from proofaudit.store import Workspace

from . import common
from . import test_findings_reviews as t08
from .common import issue_sub
from .test_round3_hardening import Helpers

HEAD = common.CLEAN_TEX[:common.CLEAN_TEX.index("\\begin{lemma}")]
END = "\\end{document}\n"
LEMMA = "\\begin{lemma}\\label{lem:id}\nFor all real $x$, $(x+1)^2 = x^2+2x+1$.\n\\end{lemma}\n"
LEMMA_PROOF = "\\begin{proof}\nExpand the square.\n\\end{proof}\n"
THEOREM = "\\begin{theorem}\\label{thm:main}\nFor every real $x$, $x^2 \\ge 2x-1$.\n\\end{theorem}\n"


def tex(*parts):
    return HEAD + "".join(parts) + END


def proof(text, head=""):
    return "\\begin{proof}%s\n%s\n\\end{proof}\n" % (head, text)


def line_of(text, needle):
    return text[:text.index(needle)].count("\n") + 1


def gap(*issue_ids):
    """GAP steps, one per issue."""
    return [{"step_id": "S%d" % n, "claim": "c", "justification": "j", "status": "GAP", **({"issue_id": i} if i else {})}
            for n, i in enumerate(issue_ids, 1)]


class Base(common.WS):
    def start(self, source, **kw):
        self.paper.write_bytes(source.encode("utf-8"))
        self.init(**kw)
        return self.ok("freeze")

    def edit(self, old, new, *extra):
        s = self.paper.read_text(encoding="utf-8")
        assert s.count(old) == 1, old
        self.paper.write_bytes(s.replace(old, new).encode("utf-8"))
        return self.ok("freeze", "--new-revision", *extra)

    def gate(self, unit):
        self.ok("record", "--kind", "statement-gate", "--input",
                self.inbox("gate-%s-%d.json" % (unit, len(self.calls())), {"unit_id": unit, "canonical": common.CANONICAL}))
        self.review("statement-gate", unit)
        self.ok("advance", "--unit-id", unit, "--to", "CHECKING")

    def checked(self, unit, status="VERIFIED", **over):
        self.gate(unit)
        self.local_check(unit, status, **over)
        self.ok("advance", "--unit-id", unit, "--to", "CHECKED")

    def refused_check(self, unit, status="VERIFIED", **over):
        """The local check that does not carry the unit to CHECKED; returns the reason."""
        self.local_check(unit, status, **over)
        return self.fail("advance", "--unit-id", unit, "--to", "CHECKED")["error"]

    def record(self, kind, expect=0, **sub):
        self._rec = getattr(self, "_rec", 0) + 1
        args = ("record", "--kind", kind, "--input", self.inbox("rec-%d.json" % self._rec, sub))
        return self.ok(*args) if expect == 0 else self.fail(*args, expect=expect)

    def issue(self, unit, a="UNJUSTIFIED", **kw):
        return self.record("issue", **issue_sub(unit, a, **kw))["issue_id"]

    receipt = t08.IssueLifecycleTests.user_receipt

    def issues(self):
        d = json.loads((self.ws / "audit/06_reports/issues.json").read_text(encoding="utf-8"))
        return {i["issue_id"]: i for i in d["issues"]}

    def graph(self):
        return json.loads(next((self.ws / "audit").rglob("graph.json")).read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------- a result without a proof
class NoProofTests(Base):
    BARE = tex(LEMMA, LEMMA_PROOF, THEOREM, "\\begin{lemma}\\label{lem:side}\nFor $x>1$, $x^2>x$.\n\\end{lemma}\n")

    def setUp(self):
        super().setUp()
        self.out = self.start(self.BARE)
        self.thm = self.uid("thm:main")

    def test_the_freeze_names_the_result(self):
        self.assertEqual([u["label"] for u in self.out["unproved"]], ["thm:main", "lem:side"])

    def test_a_full_proof_cannot_be_claimed(self):
        self.gate(self.thm)
        why = self.refused_check(self.thm)
        self.assertIn("found no proof", why)
        self.assertIn("--proof-at", why)

    def test_no_proof_never_passes_by_itself(self):
        self.gate(self.thm)
        for status in ("VERIFIED", "CONDITIONALLY_VERIFIED"):
            self.assertIn("gives no proof", self.refused_check(self.thm, status, sketch_class="NO_PROOF"))

    def test_a_recorded_gap_goes_on_and_ends_as_issue_recorded(self):
        for unit, verdict in ((self.uid("lem:side"), "ISSUE_RECORDED"), (self.thm, None)):
            iid = self.issue(unit)
            self.gate(unit)
            self.local_check(unit, "GAP_FOUND", sketch_class="NO_PROOF", steps=gap(iid))
            self.ok("advance", "--unit-id", unit, "--to", "CHECKED")
            self.review("unit-review", unit)
            if verdict:
                self.assertEqual(self.ok("finalize-result", "--unit-id", unit)["verdict"], verdict)
            else:                       # on a main result the gap is an S1, open until evidence or the author settles it
                self.assertIn("unresolved_s0_s1_candidate", self.fail("finalize-result", "--unit-id", unit)["reasons"])

    def test_a_result_quoted_from_elsewhere_follows_its_source(self):
        self.gate(self.thm)
        iid = self.quoted("For every real $x$, $x^2 \\ge 2x-1$.")
        self.local_check(self.thm, "CONDITIONALLY_VERIFIED", sketch_class="NO_PROOF")
        self.ok("advance", "--unit-id", self.thm, "--to", "CHECKED")
        self.review("unit-review", self.thm)
        fin = self.ok("finalize-result", "--unit-id", self.thm)
        self.assertEqual(fin["verdict"], "AUDIT_PASS_CONDITIONAL")
        self.assertIn("unchecked_load_bearing_input:" + iid, json.dumps(fin))

    def quoted(self, statement):
        return self.new_input(self.thm, statement, provenance="PAPER_CITATION",
                              source_ref={"bibkey": "hardy1952", "result_locator": "Theorem 5"})

    def test_another_fact_does_not_stand_in_for_the_result(self):
        self.gate(self.thm)
        for n, statement in enumerate(("Jensen's inequality.", "For every real $x$, $x^2 \\ge 2x$."), 1):
            iid = self.quoted(statement)
            why = self.refused_check(self.thm, "VERIFIED", sketch_class="NO_PROOF")
            self.assertIn("%s states something else" % iid, why)


class ConjectureTests(Base):
    TEXT = common.CLEAN_TEX.replace("\\newtheorem{lemma}{Lemma}", "\\newtheorem{lemma}{Lemma}\n"
                                    "\\newtheorem{conjecture}{Conjecture}").replace(
        END, "\\begin{conjecture}\\label{con:c}\nThe bound is sharp for every even $n$.\n\\end{conjecture}\n" + END)

    def test_a_conjecture_may_stand_without_a_proof_but_is_not_verified(self):
        self.start(self.TEXT)
        c = self.uid("con:c")
        self.gate(c)
        self.assertIn("conjecture", self.refused_check(c, "VERIFIED", sketch_class="NO_PROOF"))
        self.local_check(c, "CONDITIONALLY_VERIFIED", sketch_class="NO_PROOF")
        self.ok("advance", "--unit-id", c, "--to", "CHECKED")


class SketchTests(Base):
    def test_a_titled_sketch_is_not_a_full_proof(self):
        self.start(tex(LEMMA, LEMMA_PROOF, THEOREM, proof("Write it as a square.", "[Sketch of proof]")))
        thm = self.uid("thm:main")
        self.gate(thm)
        self.assertIn("sketch", self.refused_check(thm))

    def sketched(self):
        self.start(tex(LEMMA, LEMMA_PROOF, THEOREM, proof("Write it as a square.", "[Sketch of proof]")))
        self.thm = self.uid("thm:main")
        self.drive(self.uid("lem:id"))
        self.gate(self.thm)

    def test_a_closed_sketch_names_what_it_supplies_and_passes_conditionally(self):
        self.sketched()
        closed = [{"omitted": "why the square is nonnegative", "step_id": "S1"}]
        self.assertIn("sketch_closure", self.refused_check(self.thm, sketch_class="SKETCH_CLOSED"))
        self.local_check(self.thm, expect=2, sketch_class="SKETCH_CLOSED",
                         sketch_closure=[{"omitted": "x", "step_id": "S9"}])
        self.local_check(self.thm, sketch_class="SKETCH_CLOSED", sketch_closure=closed)
        self.ok("advance", "--unit-id", self.thm, "--to", "CHECKED")
        self.review("unit-review", self.thm)
        fin = self.ok("finalize-result", "--unit-id", self.thm)
        self.assertEqual(fin["verdict"], "AUDIT_PASS_CONDITIONAL")
        self.assertIn("proof_printed_as_sketch", json.dumps(fin))
        rows = self.ok("report-data")["counts"]
        self.assertEqual(rows["sketches_closed_by_the_audit"], [self.thm])
        self.assertNotIn("not_checked", rows)

    def test_an_open_sketch_goes_on_with_an_issue_per_gap(self):
        self.sketched()
        self.assertIn("SKETCH_OPEN", self.refused_check(self.thm, sketch_class="SKETCH_OPEN"))
        iid = self.issue(self.thm)
        self.assertIn("SKETCH_CLOSED", self.refused_check(
            self.thm, "GAP_FOUND", sketch_class="SKETCH_CLOSED", steps=gap(iid),
            sketch_closure=[{"omitted": "x", "step_id": "S1"}]))
        self.local_check(self.thm, "GAP_FOUND", sketch_class="SKETCH_OPEN", steps=gap(iid))
        self.ok("advance", "--unit-id", self.thm, "--to", "CHECKED")
        self.assertEqual(self.ok("report-data")["counts"]["sketches_open"], [self.thm])

    def test_a_discarded_sketch_makes_no_circle(self):
        sketch, full = proof("By Theorem~\\ref{thm:main}.", "[Sketch]"), proof("Expand it.", "[Proof of Lemma~\\ref{lem:id}]")
        for text, circles in ((sketch + full, 0), (sketch, 1)):
            with self.subTest(circles=circles):
                self.start(tex(LEMMA, text, THEOREM, proof("By Lemma~\\ref{lem:id}."))) if not circles else \
                    self.edit(full, "")
                self.assertEqual(len(self.graph()["proof_cycles"]), circles)


class ProofPlaceTests(Base):
    """freeze --proof-at: a person names the place of a proof that the index cannot attribute."""
    LOOSE = tex(LEMMA, THEOREM, "Here is why the bound holds.\nThe square $(x-1)^2$ is nonnegative.\nHence the claim.\n")

    def place(self, first="Here is why", last="Hence the claim"):
        s = self.paper.read_text(encoding="utf-8")
        return "thm:main=%s:%d-%d" % (self.paper, line_of(s, first), line_of(s, last))

    def spans(self, label="thm:main"):
        return next(n for n in self.graph()["nodes"] if n["label"] == label).get("proof_spans") or []

    def test_the_place_carries_the_proof(self):
        self.start(self.LOOSE)
        thm = self.uid("thm:main")
        self.assertEqual(self.spans(), [])
        out = self.ok("freeze", "--new-revision", "--proof-at", self.place())
        self.assertNotIn("thm:main", [u["label"] for u in out["unproved"]])
        self.assertEqual(len(self.spans()), 1)
        self.checked(thm)

    def test_the_place_is_found_again_by_its_text(self):
        self.start(self.LOOSE)
        self.ok("freeze", "--new-revision", "--proof-at", self.place())
        before = self.spans()[0]["line_start"]
        out = self.edit("Here is why", "A remark.\n\nHere is why")
        self.assertEqual(self.spans()[0]["line_start"], before + 2)
        self.assertEqual([p["found"] for p in out["proof_places"]], ["unchanged"])
        out = self.edit("is nonnegative", "is at least zero")
        self.assertEqual([p["found"] for p in out["proof_places"]], ["edited"])
        self.assertEqual(self.units()[self.uid("thm:main")]["revision"], 1)
        out = self.edit("Here is why the bound holds.\n", "")
        self.assertEqual([p["found"] for p in out["proof_places"]], ["gone"])
        self.assertIn("thm:main", [u["label"] for u in out["unproved"]])

    def test_none_and_auto(self):
        self.start(tex(LEMMA, LEMMA_PROOF, THEOREM, proof("The square $(x-1)^2$ is nonnegative.")))
        self.assertEqual(len(self.spans()), 1)
        out = self.ok("freeze", "--new-revision", "--proof-at", "thm:main=none")
        self.assertEqual(self.spans(), [])
        self.assertIn("thm:main", [u["label"] for u in out["unproved"]])
        self.ok("freeze", "--new-revision", "--proof-at", "thm:main=auto")
        self.assertEqual(len(self.spans()), 1)

    def test_a_place_without_an_argument_is_refused(self):
        self.start(tex(LEMMA, LEMMA_PROOF, THEOREM, "The proof is omitted.\n\nIt will appear elsewhere.\n"))
        out = self.fail("freeze", "--new-revision", "--proof-at", self.place("The proof is", "The proof is"))
        self.assertIn("hold no argument", out["error"])
        self.assertIn("thm:main=none", out["error"])

    def test_one_proof_is_not_given_to_two_results(self):
        self.start(tex(LEMMA, THEOREM, proof("Expand the square.")))
        self.assertEqual(len(self.spans()), 1)
        out = self.ok("freeze", "--new-revision", "--proof-at",
                      self.place("\\begin{proof}", "\\end{proof}").replace("thm:main", "lem:id"))
        self.assertEqual((len(self.spans("lem:id")), self.spans()), (1, []))
        self.assertEqual([u["label"] for u in out["unproved"]], ["thm:main"])

    def test_a_place_in_the_proof_of_another_result_is_refused(self):
        """the title that the paper prints decides over the lines that a person gives"""
        self.start(tex(LEMMA, THEOREM, proof("Expand the square.", "[Proof of Lemma~\\ref{lem:id}]")))
        out = self.fail("freeze", "--new-revision", "--proof-at", self.place("Expand the", "Expand the"))
        self.assertIn("gives to lem:id", out["error"])
        both = self.place("Expand the", "Expand the")
        out = self.ok("freeze", "--new-revision", "--proof-at", both, "--proof-at", both.replace("thm:main", "lem:id"))
        self.assertEqual(out["unproved"], [])

    def test_a_title_written_later_overrules_a_recorded_place(self):
        self.start(self.LOOSE)
        self.ok("freeze", "--new-revision", "--proof-at", self.place())
        out = self.edit("Here is why", "\\paragraph{Proof of Lemma~\\ref{lem:id}.}\nHere is why")
        self.assertEqual([a["code"] for a in out["ambiguous_proofs"]], ["INDEX_AMBIGUOUS:proof_place_conflict"])
        self.assertEqual([u["label"] for u in out["unproved"]], ["thm:main"])

    def test_a_lemma_proved_inside_a_longer_proof(self):
        """the recorded lines carry the lemma; the text around them still proves the theorem"""
        self.start(tex(THEOREM, proof("First we expand.\nThe square is $x^2+2x+1$.\nThe claim follows from $(x-1)^2\\ge0$.",
                                      "[Proof of Theorem~\\ref{thm:main}]"), "Words.\n", LEMMA))
        lines = self.place("The square is", "The square is").replace("thm:main", "lem:id")
        out = self.ok("freeze", "--new-revision", "--proof-at", lines)
        self.assertEqual((out["unproved"], out["ambiguous_proofs"]), ([], []))
        self.assertEqual((len(self.spans("lem:id")), bool(self.spans())), (1, True))

    def test_the_preview_knows_a_place_recorded_by_unit_id(self):
        self.start(self.LOOSE)
        thm = self.uid("thm:main")
        self.ok("freeze", "--new-revision", "--proof-at", self.place().replace("thm:main", thm))
        self.assertNotIn("thm:main", [u["label"] for u in self.ok("index")["unproved"]])

    def test_bad_places_are_refused_and_nothing_is_frozen(self):
        self.start(self.LOOSE)
        n = line_of(self.LOOSE, "\\begin{theorem}\\label{thm:main}")
        for spec, code in (("thm:main", 2), ("thm:main=%s:9-3" % self.paper, 2), ("thm:main=%s:1-9999" % self.paper, 2),
                           ("nobody=none", 1), ("as:A=none", 1), ("thm:main=%s:%d-%d" % (self.paper, n, n + 1), 1)):
            self.fail("freeze", "--new-revision", "--proof-at", spec, expect=code)
        self.assertEqual(self.ok("status").get("active_freeze_id", "FRZ-0001")[-1], "1")


class FalsePassTests(Base):
    """In each source the theorem has no proof, or a proof that assumes it. However favourable everything else is, no
    command ends in a pass, at either level."""
    TITLE = "Proof of Theorem~\\ref{thm:main}"
    ARGUMENT = "The square $(x-1)^2$ is nonnegative."
    CASES = {
        "an empty proof": proof("% TODO"),
        "a heading over nothing": "\\section{%s}\nProof omitted.\n" % TITLE,
        "a proof switched off": "\\iffalse\n" + proof(ARGUMENT) + "\\fi\n",
        "a heading in a comment environment": "\\begin{comment}\n\\section{%s}\n%s\n\\end{comment}\n" % (TITLE, ARGUMENT),
        "a proof after the end of the document": END + proof(ARGUMENT, "[%s]" % TITLE) + "%",
        "a proof of another theorem": proof(ARGUMENT, "[Proof of Theorem 99]"),
        "a proof of this theorem and an unknown one": proof(ARGUMENT, "[Proof of \\cref{thm:main,gone}]"),
        "only a sketch": proof(ARGUMENT, "[Sketch of proof]"),
        "by this theorem": proof("By this theorem."),
        "by its number": proof("By Theorem 1."),
        "by a display of its statement": proof("By \\eqref{eq:claim}."),
        "after recalling it": proof("Recall \\cref{thm:main}. The claim follows."),
    }
    MAIN = "\\begin{theorem}\\label{thm:main}\nFor every real $x$,\n\\begin{equation}\\label{eq:claim}x^2 \\ge 2x-1.\\end{equation}\n" \
           "\\end{theorem}\n"

    def walk(self, assurance):
        for name, text in self.CASES.items():
            with self.subTest(name, assurance=assurance):
                self.setUp()
                self.start(tex(LEMMA, LEMMA_PROOF, self.MAIN, text), assurance=assurance)
                self.drive(self.uid("lem:id"))
                thm = self.uid("thm:main")
                self.gate(thm)
                self.refused_check(thm)
                self.fail("finalize-result", "--unit-id", thm)
                self.fail("finalize-audit")
                out = self.ws / "PROOF_AUDIT.json"
                code, _ = self.run_cli("export", "--output", str(out))
                self.assertTrue(code or json.loads(out.read_text(encoding="utf-8"))["verdict"] not in ("PASS", "WARN"))
                self.tearDown()

    def test_draft(self):
        self.walk("draft")

    def test_submission(self):
        self.walk("submission")


# ------------------------------------------------------------------------------------------- arguments in a circle
class SelfReferenceTests(Base):
    CIRCULAR = tex(LEMMA, LEMMA_PROOF, THEOREM, proof("This is Theorem~\\ref{thm:main}."))

    def setUp(self):
        super().setUp()
        self.start(self.CIRCULAR)
        self.thm = self.uid("thm:main")
        self.gate(self.thm)

    def test_the_citation_has_to_be_read(self):
        self.assertIn("cites the result it proves", self.refused_check(self.thm))
        self.assertIn("does not list", self.refused_check(self.thm, self_references=[
            {"n": 1, "use": "MENTION", "reason": "r"}, {"n": 2, "use": "MENTION", "reason": "r"}]))

    def test_a_circular_use_needs_its_issue_and_never_passes(self):
        use = [{"n": 1, "use": "CIRCULAR", "reason": "the claim is its only support"}]
        self.assertIn("CIRCULAR_DEPENDENCY", self.refused_check(self.thm, self_references=use))
        other = self.issue(self.thm)
        circle = self.issue(self.thm, category="CIRCULAR_DEPENDENCY")       # recorded, but the gap names another issue
        self.assertIn("CIRCULAR_DEPENDENCY", self.refused_check(self.thm, "GAP_FOUND", steps=gap(other), self_references=use))
        self.local_check(self.thm, "GAP_FOUND", steps=gap(circle), self_references=use)
        self.ok("advance", "--unit-id", self.thm, "--to", "CHECKED")
        self.review("unit-review", self.thm)
        self.assertIn("unresolved_s0_s1_candidate", self.fail("finalize-result", "--unit-id", self.thm)["reasons"])

    def test_a_mention_and_a_hypothesis_pass(self):
        for use in ("MENTION", "HYPOTHESIS"):
            self.local_check(self.thm, self_references=[{"n": 1, "use": use, "reason": "it says which result is proved"}])
        self.ok("advance", "--unit-id", self.thm, "--to", "CHECKED")

    def test_the_schema_is_strict(self):
        for bad in ([{"n": 1, "use": "HARMLESS", "reason": "r"}], [{"n": 1, "use": "MENTION", "reason": ""}],
                    [{"n": 1, "use": "MENTION", "reason": "r"}] * 2, [{"use": "MENTION", "reason": "r"}]):
            self.local_check(self.thm, expect=2, self_references=bad)


class ProofCycleTests(Base):
    MUTUAL = tex(LEMMA, proof("By Theorem~\\ref{thm:main}, with $x$ replaced by $x+1$."),
                 THEOREM, proof("By Lemma~\\ref{lem:id}."))

    def reviewed(self):
        self.out = self.start(self.MUTUAL)
        self.lem, self.thm = self.uid("lem:id"), self.uid("thm:main")
        for u in (self.lem, self.thm):
            self.checked(u)
            self.review("unit-review", u)

    def mention(self, frm, to, expect=0, note="it only names the bound"):
        return self.record("edge", expect, **{"from": frm, "to": to, "type": "mention_only", "note": note})

    def test_two_proofs_that_rest_on_each_other_do_not_pass(self):
        self.reviewed()
        self.assertEqual(self.out["proof_cycles"], [[self.lem, self.thm]])
        for u in (self.lem, self.thm):
            self.assertIn("rest on one another", self.fail("finalize-result", "--unit-id", u)["error"])
        self.assertEqual(self.units()[self.lem]["verdict"], None)
        self.assertIn("rest on one another", " ".join(self.ok("validate")["warnings"]))

    def test_the_recorded_circle_ends_as_issue_recorded(self):
        self.reviewed()
        self.issue(self.lem, category="CIRCULAR_DEPENDENCY")
        out = self.fail("finalize-result", "--unit-id", self.thm)       # the issue does not name the theorem
        self.assertIn("affected_claim_ids", out["error"])
        self.issue(self.lem, category="CIRCULAR_DEPENDENCY", affected_claim_ids=[self.thm])
        self.assertEqual(self.ok("finalize-result", "--unit-id", self.thm)["verdict"], "ISSUE_RECORDED")
        self.assertIn("unresolved_s0_s1_candidate", self.fail("finalize-result", "--unit-id", self.lem)["reasons"])

    def test_a_circle_the_author_accepts_is_conditional(self):
        self.reviewed()
        iid = self.issue(self.lem, category="CIRCULAR_DEPENDENCY", affected_claim_ids=[self.thm])
        self.ok("issue-waive", "--issue-id", iid, "--user-receipt", self.receipt(iid))
        for u in (self.lem, self.thm):
            fin = self.ok("finalize-result", "--unit-id", u)
            self.assertEqual(fin["verdict"], "AUDIT_PASS_CONDITIONAL")
            self.assertIn("proof_cycle_waived_by_author", json.dumps(fin))

    def test_the_waiver_holds_for_the_circle_the_author_saw(self):
        self.reviewed()
        iid = self.issue(self.lem, category="CIRCULAR_DEPENDENCY", affected_claim_ids=[self.thm])
        self.ok("issue-waive", "--issue-id", iid, "--user-receipt", self.receipt(iid))
        self.assertNotIn("rest on one another", " ".join(self.ok("validate")["warnings"]))
        self.edit("with $x$ replaced by $x+1$", "with $x$ replaced by $x+2$")           # another proof, another circle
        self.assertIn("rest on one another", " ".join(self.ok("validate")["warnings"]))
        self.ok("advance", "--unit-id", self.lem, "--to", "STATEMENT_FROZEN")
        self.checked(self.lem)
        self.review("unit-review", self.lem)
        self.assertIn(iid, self.fail("finalize-result", "--unit-id", self.lem)["error"])
        self.record("issue-state", issue_id=iid, state="SUSPECT")
        self.ok("issue-waive", "--issue-id", iid, "--user-receipt", self.receipt(iid, signed_at="2026-12-20T00:00:00Z"))
        self.assertEqual(self.ok("finalize-result", "--unit-id", self.lem)["verdict"], "AUDIT_PASS_CONDITIONAL")

    def test_what_makes_two_circles_the_same(self):
        from proofaudit.tex_index import open_cycles
        def key(uses, proofs="pqr", named=()):
            graph = {"nodes": [{"unit_id": u, "proof_semantic_sha256": p} for u, p in zip("abc", proofs)], "proof_cycles": [],
                     "edges": [{"from": x, "to": y, "type": "textual_ref", "where": "proof"} for x, y in uses.split()]}
            rings = open_cycles(graph, {"edges": [dict({"from": x, "to": y, "type": "mention_only"}, from_proof_sha256=dict(
                zip("abc", proofs))[x]) for x, y in named]})
            return [r.key for r in rings]
        seen = key("ab bc ca")
        self.assertEqual(len(seen), 1)
        self.assertEqual(key("ca ab bc ab"), seen)
        for other in (key("ac cb ba"), key("ab bc ca ac"), key("ab bc ca", "pqs")):
            self.assertEqual(len(other), 1)
            self.assertNotEqual(other, seen)

    def test_a_mention_opens_the_circle(self):
        self.reviewed()
        self.assertEqual(self.mention(self.lem, self.thm)["open_proof_cycles"], [])
        self.assertEqual(self.units()[self.lem]["dependency_ids"], [])
        for u in (self.lem, self.thm):
            self.assertEqual(self.ok("finalize-result", "--unit-id", u)["verdict"], "AUDIT_PASS")

    def test_a_mention_counts_only_for_the_proof_it_was_made_for(self):
        self.reviewed()
        self.mention(self.lem, self.thm)
        self.edit("with $x$ replaced by $x+1$", "with $x$ replaced by $x+2$")
        self.assertEqual(self.units()[self.lem]["dependency_ids"], [self.thm])
        self.assertIn("rest on one another", " ".join(self.ok("validate")["warnings"]))

    def test_what_a_mention_needs(self):
        self.reviewed()
        self.mention(self.lem, self.thm, 2, note=" ")
        self.record("edge", **{"from": self.lem, "to": self.thm, "type": "semantic_dependency"})
        self.assertIn("already", self.mention(self.lem, self.thm, 1)["error"])

    def test_a_dependency_overrules_a_mention(self):
        self.reviewed()
        self.mention(self.lem, self.thm)
        out = self.record("edge", **{"from": self.lem, "to": self.thm, "type": "semantic_dependency"})
        self.assertEqual(out["open_proof_cycles"], [[self.lem, self.thm]])

    def test_a_dependency_found_after_the_verdict_reopens_it(self):
        self.start(tex(LEMMA, LEMMA_PROOF, THEOREM, proof("By Lemma~\\ref{lem:id}.")))
        lem, thm = self.uid("lem:id"), self.uid("thm:main")
        self.drive(lem)
        self.drive(thm)
        out = self.record("edge", **{"from": lem, "to": thm, "type": "semantic_dependency", "note": "used in step 1"})
        self.assertEqual(out["open_proof_cycles"], [[lem, thm]])
        self.assertEqual((self.state(lem), self.state(thm)), ("STALE", "FINALIZED"))
        self.assertIn("not finalized", json.dumps(self.fail("finalize-audit")))


# ------------------------------------------------------------------------------------------- gaps, severities, waivers
class GapVerdictTests(Base):
    def setUp(self):
        super().setUp()
        self.start(tex(LEMMA, LEMMA_PROOF, THEOREM, proof("The square $(x-1)^2$ is nonnegative.")))
        self.lem = self.uid("lem:id")

    def test_a_layout_remark_does_not_state_a_gap(self):
        iid = self.issue(self.lem, "COSMETIC")
        self.gate(self.lem)
        self.assertIn("COSMETIC", self.refused_check(self.lem, "GAP_FOUND", steps=gap(iid)))
        self.assertIn("issue_id", self.refused_check(self.lem, "GAP_FOUND", steps=gap(None)))

    def test_a_gap_stays_recorded_whatever_becomes_of_the_other_issues(self):
        real = self.issue(self.lem)
        layout = self.issue(self.lem, "COSMETIC")
        self.checked(self.lem, "GAP_FOUND", steps=gap(real))
        self.review("unit-review", self.lem)
        self.record("issue-state", issue_id=layout, state="WAIVED", disposition="WONT_FIX")
        self.assertEqual(self.ok("finalize-result", "--unit-id", self.lem)["verdict"], "ISSUE_RECORDED")

    def test_a_waived_gap_is_conditional_not_a_pass(self):
        iid = self.issue(self.lem)
        self.checked(self.lem, "GAP_FOUND", steps=gap(iid))
        self.review("unit-review", self.lem)
        self.record("issue-state", issue_id=iid, state="WAIVED", disposition="ACCEPTED_BY_AUTHOR")
        fin = self.ok("finalize-result", "--unit-id", self.lem)
        self.assertEqual(fin["verdict"], "AUDIT_PASS_CONDITIONAL")
        self.assertIn("gap_waived_by_author", json.dumps(fin))

    def test_a_waiver_of_another_issue_does_not_waive_the_gap(self):
        iid, other = self.issue(self.lem), self.issue(self.lem, category="NOTATION")
        self.checked(self.lem, "GAP_FOUND", steps=gap(iid))
        self.review("unit-review", self.lem)
        self.record("issue-state", issue_id=other, state="WAIVED", disposition="ACCEPTED_BY_AUTHOR")
        self.assertEqual(self.ok("finalize-result", "--unit-id", self.lem)["verdict"], "ISSUE_RECORDED")

    def test_a_recorded_gap_fails_the_audit_under_its_own_name(self):
        iid = self.issue(self.lem)
        self.assertNotIn(self.issues()[iid]["severity"], ("S0", "S1"))
        self.checked(self.lem, "GAP_FOUND", steps=gap(iid))
        self.review("unit-review", self.lem)
        self.ok("finalize-result", "--unit-id", self.lem)
        self.drive(self.uid("thm:main"))
        out = self.fail("finalize-audit")
        self.assertEqual((out["global_verdict"], out["reason_code"]), ("FAIL", "issue_recorded"))

    def test_a_check_that_says_it_is_no_check(self):
        self.gate(self.lem)
        for status in (None, "NOT_CHECKED"):
            if status:
                self.local_check(self.lem, status, steps=[])
            self.assertIn(self.lem, self.ok("report-data")["counts"]["not_checked"])

    def test_a_decision_not_to_repair_is_no_waiver(self):
        iid = self.issue(self.lem)
        self.checked(self.lem, "GAP_FOUND", steps=gap(iid))
        self.review("unit-review", self.lem)
        self.record("issue-state", issue_id=iid, state="WAIVED", disposition="WONT_FIX")
        self.assertEqual(self.ok("finalize-result", "--unit-id", self.lem)["verdict"], "ISSUE_RECORDED")


class ReviewerSeverityTests(Base):
    def setUp(self):
        super().setUp()
        self.start(common.CLEAN_TEX)
        self.lem = self.uid("lem:id")
        self.checked(self.lem)

    def reviewed(self, axis):
        return self.review("unit-review", self.lem, "REJECT", findings=[self.finding("step 2 is false", axis)])

    def dispose(self, cid, axis, expect=0):
        return self.record("issue", expect, **issue_sub(self.lem, axis, finding_refs=[cid + "#1"]))

    def reply(self, cid, resolution, declared=False):
        rid = self.ok("review-reply", "--parent-call", cid, "--finding-id", cid + "#1")["call_id"]
        th = self.calls()[cid]["thread_id"]
        if not self.calls()[rid]["thread_id"]:
            self.ok("review-bind", "--call-id", rid, "--thread-id", th)
        self.complete(rid, th, "ACCEPT", declared=declared, extra={"resolution_of_finding": {
            "finding_id": cid + "#1", "resolution": resolution, "explanation": "read again"}})

    def test_a_refutation_cannot_be_filed_as_a_remark(self):
        cid = self.reviewed("INVALID")
        for axis in ("COSMETIC", "UNCLEAR", "OVERSTATED"):
            self.assertIn("INVALID", self.dispose(cid, axis, 1)["error"])
        self.dispose(cid, "INVALID")

    def test_the_middle_classes_may_be_exchanged_but_not_made_cosmetic(self):
        cid = self.reviewed("UNCLEAR")
        self.dispose(cid, "COSMETIC", 1)
        self.dispose(cid, "UNJUSTIFIED")

    def test_the_reviewers_own_answer_lowers_it(self):
        cid = self.reviewed("INVALID")
        self.reply(cid, "STILL_HOLDS")
        self.dispose(cid, "UNCLEAR", 1)
        self.reply(cid, "NARROWED")
        self.dispose(cid, "COSMETIC", 1)
        self.reply(cid, "WITHDRAWN")
        self.dispose(cid, "COSMETIC")

    def test_an_unbound_answer_does_not_lower_it(self):
        cid = self.reviewed("INVALID")
        self.reply(cid, "WITHDRAWN", declared=True)
        self.dispose(cid, "COSMETIC", 1)

    def test_a_finding_added_after_the_verdict_stops_the_draft_audit(self):
        cid = self.review("unit-review", self.lem, "ACCEPT", findings=[self.finding("a comma", "COSMETIC")])
        self.dispose(cid, "COSMETIC")
        self.ok("finalize-result", "--unit-id", self.lem)
        self.drive(self.uid("thm:main"))
        rid = self.ok("review-reply", "--parent-call", cid, "--finding-id", cid + "#1")["call_id"]
        th = self.calls()[cid]["thread_id"]
        if not self.calls()[rid]["thread_id"]:
            self.ok("review-bind", "--call-id", rid, "--thread-id", th)
        self.complete(rid, th, "REJECT", findings=[self.finding("step 2 is false", "INVALID")], extra={
            "resolution_of_finding": {"finding_id": cid + "#1", "resolution": "STILL_HOLDS", "explanation": "read again"}})
        out = self.fail("finalize-audit")
        self.assertIn(rid + "#1", json.dumps(out))
        self.record("issue", **issue_sub(self.lem, "INVALID", finding_refs=[rid + "#1"]))
        self.assertIn(self.lem, json.dumps(self.fail("finalize-audit")))     # the verdict no longer follows

    def test_an_older_cosmetic_issue_does_not_cover_the_finding(self):
        """a workspace written before the rule: the issue is there, the finding is still open"""
        cid = self.reviewed("INVALID")
        iid = self.dispose(cid, "INVALID")["issue_id"]
        from proofaudit.reviews import undisposed_findings
        calls = {"calls": self.calls()}
        doc = {"issues": [dict(self.issues()[iid], axis_a="COSMETIC")]}
        self.assertEqual(undisposed_findings(calls, doc, self.lem), [cid + "#1"])
        self.assertEqual(undisposed_findings(calls, {"issues": [self.issues()[iid]]}, self.lem), [])


class WaivedInSummaryTests(Base):
    def finish(self, waive):
        self.start(common.CLEAN_TEX)
        lem = self.uid("lem:id")
        if waive:
            iid = self.issue(lem, "INVALID")
            self.ok("issue-waive", "--issue-id", iid, "--user-receipt", self.receipt(iid))
        self.drive(lem)
        self.drive(self.uid("thm:main"))
        self.ok("finalize-audit")
        out = self.ws / "PROOF_AUDIT.json"
        self.ok("export", "--output", str(out))
        return json.loads(out.read_text(encoding="utf-8"))

    def test_the_summary_names_a_waived_s0(self):
        doc = self.finish(True)
        self.assertIn("waived 1 S0/S1 issue", doc["summary"])
        self.assertEqual(doc["details"]["s0_s1_waived_by_author"], ["I-0001"])

    def test_without_a_waiver_it_says_nothing(self):
        doc = self.finish(False)
        self.assertNotIn("waived", doc["summary"])


# ------------------------------------------------------------------------------------------- the reply is one object
class ReplyFormatTests(Base):
    def setUp(self):
        super().setUp()
        self.start(common.CLEAN_TEX)
        self.lem = self.uid("lem:id")
        self.checked(self.lem)

    def answer(self, shape, expect):
        cid = self.ok("review-begin", "--role", "unit-review", "--unit-id", self.lem)["call_id"]
        self.ok("review-bind", "--call-id", cid, "--thread-id", "t-" + cid)
        p = Path(self.response_for(cid))
        p.write_text(shape % p.read_text(encoding="utf-8"), encoding="utf-8")
        rcp, trace = self.receipt_for(cid, str(p), "t-" + cid)
        code, out = self.run_cli("review-complete", "--call-id", cid, "--response", str(p), "--receipt", rcp,
                                 "--trace", trace)
        self.assertEqual(code, expect, out)
        return out

    def test_text_after_the_object_is_not_ignored(self):
        out = self.answer("%s\n\nOn reflection the theorem is false.\n", 1)
        self.assertEqual(out["error_code"], "MALFORMED_RESPONSE")

    def test_text_before_the_object_is_not_ignored(self):
        self.answer("The theorem is false.\n%s", 1)

    def test_two_fences_are_refused(self):
        self.answer("```json\n%s\n```\n```json\n{}\n```", 1)

    def test_one_fence_is_fine(self):
        self.answer("\n```json\n%s\n```\n", 0)

    def test_values_of_the_wrong_type_are_named_not_raised(self):
        from proofaudit.reviews import validate_response
        call = {"role": "report-factcheck", "input_paths": {}, "finding_ref": None}
        base = {"verdict": "ACCEPT", "findings": [], "coverage": {"files_read": [], "steps_reviewed": "all"}}
        for claim in ({"claim_id": "C1", "status": "SUPPORTED", "refs": 1}, {"claim_id": "C1", "status": "SUPPORTED", "refs": [1]}, {"claim_id": ["C1"], "status": "SUPPORTED", "refs": ["U-0001"]},
                      {"claim_id": "C1", "status": ["SUPPORTED"], "refs": "U-0001"}, "C1", None):
            self.assertTrue(validate_response(dict(base, claims=[claim]), call, ["C1"]), claim)
        for finding in (1, None, {"location": 3, "category": [], "description": {}, "axis_a": ["INVALID"]}):
            self.assertTrue(validate_response(dict(base, claims=[], findings=[finding]), call, []), finding)


# ------------------------------------------------------------------------------------------- conditions in running text
class ProseConditionTests(Base):
    TEXT = tex("Throughout, the errors $\\varepsilon_i$ are independent with mean zero.\n\n", LEMMA, LEMMA_PROOF, THEOREM,
               proof("The square $(x-1)^2$ is nonnegative."), "\\section{Data}\nThe sample has 40 patients.\n")

    def setUp(self):
        super().setUp()
        self.start(self.TEXT)
        self.lem, self.thm = self.uid("lem:id"), self.uid("thm:main")
        self.drive(self.lem)
        self.drive(self.thm)

    def settle(self, ids, affects, expect=0):
        return self.record("prose-change", expect, change_ids=ids, affects=affects, reason="read against the proofs")

    def test_a_changed_assumption_stops_the_audit_until_somebody_decides(self):
        out = self.edit("are independent with", "are uncorrelated with")
        self.assertEqual([c["change_id"] for c in out["prose_changes"]], ["PC-0001"])
        self.assertIn("uncorrelated", out["prose_changes"][0]["new"])
        self.assertIn("PC-0001", json.dumps(self.fail("finalize-audit")))
        code, nxt = self.run_cli("resume")
        self.assertIn("prose-change", json.dumps(nxt))
        self.settle(["PC-0001"], [self.lem])
        self.assertEqual((self.state(self.lem), self.state(self.thm)), ("STALE", "FINALIZED"))
        self.fail("advance", "--unit-id", self.lem, "--to", "GATE_PASSED")        # the statement gate is not carried over
        self.drive_again(self.lem)
        self.ok("finalize-audit")

    def drive_again(self, unit):
        self.ok("advance", "--unit-id", unit, "--to", "STATEMENT_FROZEN")
        self.drive(unit)

    def test_a_change_that_affects_nothing_is_settled_with_its_reason(self):
        self.edit("are independent with", "are uncorrelated with")
        self.settle(["PC-0001"], [])
        self.ok("finalize-audit")

    def test_all_and_unknown_names(self):
        self.edit("are independent with", "are uncorrelated with")
        self.settle(["PC-0009"], [], 1)
        self.settle(["PC-0001"], ["U-9999"], 1)
        self.settle(["PC-0001"], "all")
        self.assertEqual({self.state(self.lem), self.state(self.thm)}, {"STALE"})

    def test_other_prose_does_not_disturb(self):
        out = self.edit("40 patients", "41 patients")
        self.assertEqual(out["prose_changes"], [])
        self.ok("finalize-audit")

    def test_a_sentence_put_back_settles_itself(self):
        self.edit("are independent with", "are uncorrelated with")
        self.edit("are uncorrelated with", "are independent with")
        self.ok("finalize-audit")

    def test_a_removed_and_a_new_assumption_are_both_reported(self):
        out = self.edit("Throughout, the errors $\\varepsilon_i$ are independent with mean zero.\n", "")
        self.assertIsNone(out["prose_changes"][0]["new"])
        out = self.edit("The sample has 40 patients.", "The sample has 40 patients. We assume no patient drops out.")
        self.assertIn("drops out", json.dumps(out["prose_changes"]))


class ProsePlaceTests(Base):
    """where a condition stands counts as much as what it says"""
    TEXT = tex("\\section{Linear case}\nThroughout, the errors are independent.\n\n", LEMMA, LEMMA_PROOF.rstrip("\n"),
               " Here the noise is Gaussian.\n", "\\section{General case}\nThroughout, the errors are exchangeable.\n\n",
               THEOREM, proof("The square $(x-1)^2$ is nonnegative."))

    def setUp(self):
        super().setUp()
        self.start(self.TEXT)
        self.gate(self.uid("lem:id"))

    def rewrite(self, *pairs):
        s = self.paper.read_text(encoding="utf-8")
        for old, new in pairs:
            assert s.count(old) == 1, old
            s = s.replace(old, new)
        self.paper.write_bytes(s.encode("utf-8"))
        return self.ok("freeze", "--new-revision")

    def test_a_sentence_on_the_last_line_of_a_proof_is_read(self):
        out = self.edit("the noise is Gaussian", "the noise is bounded")
        self.assertIn("bounded", json.dumps(out["prose_changes"]))

    def test_two_conditions_that_change_places_are_reported(self):
        out = self.rewrite(("errors are independent", "errors are @"), ("errors are exchangeable", "errors are independent"),
                           ("errors are @", "errors are exchangeable"))
        self.assertEqual([c["moved"]["to"] for c in out["prose_changes"]],
                         ["Linear case, before %s" % self.uid("lem:id"), "General case, between %s and %s" % (
                             self.uid("lem:id"), self.uid("thm:main"))])
        self.assertIn("prose-change", json.dumps(self.run_cli("resume")[1]))

    def test_two_conditions_that_change_places_around_a_result(self):
        """in one section: the words stay, the results that each condition is written for are exchanged"""
        first, second = "Assume that $n$ is even.\n\n", "Assume that $n$ is odd.\n\n"
        self.rewrite((LEMMA, first + LEMMA), (THEOREM, second + THEOREM))
        self.record("prose-change", change_ids=["PC-0001", "PC-0002"], affects=[], reason="read against the proofs")
        for old, new in ((first, "@"), (second, first), ("@", second)):
            s = self.paper.read_text(encoding="utf-8").replace(old, new)
            self.paper.write_bytes(s.encode("utf-8"))
        out = self.ok("freeze", "--new-revision")
        self.assertEqual([c["change_id"] for c in out["prose_changes"]], ["PC-0003", "PC-0004"])

    def test_a_new_section_title_moves_nothing(self):
        out = self.rewrite(("{Linear case}", "{The linear case}"))
        self.assertEqual(out["prose_changes"], [])

    def test_a_result_that_comes_or_goes_moves_nothing(self):
        more = LEMMA.replace("lem:id", "lem:new").replace("(x+1)^2", "(x+3)^2")
        out = self.rewrite((THEOREM, more + THEOREM))
        self.assertEqual(out["prose_changes"], [])
        out = self.rewrite((more, ""))
        self.assertEqual(out["prose_changes"], [])

    def test_a_sentence_moved_back_settles_itself(self):
        here, there = "Throughout, the errors are independent.\n\n", "\\section{General case}\n"
        self.rewrite((here, ""), (there, there + here))
        out = self.rewrite((there + here, there), ("\\section{Linear case}\n", "\\section{Linear case}\n" + here))
        self.assertEqual(out["prose_changes"], [])

    def test_a_heading_that_moves_past_a_result(self):
        """'throughout this section' covers other results, although the sentence and its neighbours stand as before"""
        head = "\\section{General case}\n"
        self.rewrite(("Throughout, the errors are exchangeable.\n\n", ""))
        self.record("prose-change", change_ids=["PC-0001"], affects=[], reason="the theorem does not need it")
        out = self.rewrite((head, ""))
        self.assertEqual([(c["old"].split()[0], c["moved"]["now_in_its_section"]) for c in out["prose_changes"]],
                         [("Throughout,", [self.uid("thm:main")]), ("Here", [self.uid("thm:main")])])
        self.assertEqual(self.rewrite((THEOREM, head + THEOREM))["prose_changes"], [])

    def test_a_new_section_above_the_subsections(self):
        """in a subsection, "this section" may mean the section that holds it: Estimation keeps its results, Model does not"""
        out = self.rewrite(("Throughout, the errors are exchangeable.\n\n", ""), ("\\section{General case}\n", ""),
                           ("\\section{Linear case}\n", "\\section{Model}\n\\subsection{Estimation}\nThroughout this section, "
                            "the noise is Gaussian.\n\n"), (THEOREM, "\\subsection{Testing}\n" + THEOREM))
        self.record("prose-change", change_ids=[c["change_id"] for c in out["prose_changes"]], affects=[],
                    reason="the first version with subsections")
        out = self.rewrite(("\\section{Model}", "\\section{The model}"), ("\\subsection{Estimation}", "\\subsection{The estimator}"))
        self.assertEqual(out["prose_changes"], [])
        out = self.rewrite(("\\subsection{Testing}", "\\section{Results}\n\\subsection{Testing}"))
        self.assertEqual([(c["old"].split()[1], c["moved"]["no_longer_in_it"]) for c in out["prose_changes"]],
                         [("this", [self.uid("thm:main")])])
        self.assertEqual(self.rewrite(("\\section{Results}\n", ""))["prose_changes"], [])

    def test_the_first_freeze_that_keeps_the_conditions_asks(self):
        """an audit begun with a version that kept none: whether one of them changed is for a person to say"""
        for change, ids in (((), []), ((("errors are independent", "errors are mixing"),), ["PC-0001"])):
            with self.subTest(change=change):
                self.setUp()
                read = Workspace.read_json
                with mock.patch.object(Workspace, "read_json", lambda ws, name, *a, **k: None if name == "prose_conditions" else
                                       read(ws, name, *a, **k)):
                    out = self.rewrite(*change)
                self.assertEqual([c["change_id"] for c in out["prose_changes"]], ids)
                self.assertIn("prose_conditions_not_compared", [w["code"] for w in out["warnings"]])
        self.record("prose-change", change_ids=ids, affects=[], reason="compared by hand with the version before")
        self.assertEqual(self.rewrite()["prose_changes"], [])

    def test_other_changed_sentences_are_listed_but_ask_nothing(self):
        self.rewrite(("\\end{document}", "The covariates come from two hospitals.\n\\end{document}"))
        out = self.rewrite(("two hospitals", "three hospitals"))
        self.assertEqual(out["prose_changes"], [])
        note = [w for w in out["warnings"] if w["code"] == "prose_text_changed"]
        self.assertEqual((note[0]["count"], "three hospitals" in json.dumps(note)), (1, True))

    def test_a_record_written_before_the_sections_were_kept(self):
        from proofaudit.prose import compare
        old = {"sentences": [{"path": "paper.tex", "line": 9, "text": "The errors are independent."}]}
        new = {"sentences": [{"path": "paper.tex", "line": 40, "text": "The errors are independent.", "section": "B"}],
               "sections": ["A", "B"]}
        self.assertEqual(compare(old, new), [])

    def test_many_changed_sentences_are_compared_in_a_moment(self):
        import time
        from proofaudit.prose import compare
        said = lambda word: {"sections": ["A"], "sentences": [
            {"path": "p.tex", "line": n, "section": "A", "text": "In group %d the errors are %s with mean zero." % (n, word)}
            for n in range(1500)]}
        start = time.time()
        pairs = compare(said("independent"), said("exchangeable"))
        self.assertLess(time.time() - start, 20)            # about half a second; the old comparison took minutes
        self.assertTrue(all(a and b and a["line"] == b["line"] for a, b in pairs))
        self.assertEqual(len(pairs), 1500)


class ProseBeforeWorkTests(Base):
    def test_nothing_is_recorded_before_a_statement_gate(self):
        self.start(ProseConditionTests.TEXT)
        self.assertEqual(self.edit("are independent with", "are uncorrelated with")["prose_changes"], [])


class ProseSentenceTests(unittest.TestCase):
    STATES = ["We assume that the kernel is bounded.", "Throughout, $n \\ge 3$.",
              "The errors are i.i.d.\\ with mean zero.", "Here $Z_i \\sim \\mathrm{Bern}(p)$ independently.",
              "Consider covariates $X_i \\simiid P$.", "Let $K$ be a bounded symmetric kernel.",
              "Let $\\{X_i; i \\le n\\}$ denote the independent predictors.", "The design is fixed.",
              "This holds under the following conditions.", "Unless stated otherwise, $p<n$.",
              "We impose the restriction $\\beta_1=0$.", "We work under the assumption that $n>p$.",
              "The errors have finite variance.", "The observations are bounded.", "The observations are Gaussian.",
              "The regression function is Lipschitz.", "The design matrix has full column rank.",
              "The noise follows a normal distribution.", "The censoring is ignorable."]
    MENTIONS = ["Under Assumption~\\ref{as:A}, the bound is sharp.", "The test rejects too often for dependent data.",
                "Look~1 uses independent draws.", "Figure~2 shows the result under i.i.d.\\ errors.",
                "The assumptions are mild.", "The sample has 40 patients.", "The estimator performs well.",
                "The data are described in Section~5.", "The covariates explain most of the variation."]

    def test_what_counts_as_a_condition(self):
        from proofaudit.prose import states_condition
        self.assertEqual([s for s in self.STATES if not states_condition(s)], [])
        self.assertEqual([s for s in self.MENTIONS if states_condition(s)], [])

    def test_a_list_and_a_display_stay_with_their_sentence(self):
        from proofaudit.prose import _sentences
        text = ("We assume:\n\\begin{enumerate}\n\\item It is bounded. It is even.\n\\item It is smooth.\n\\end{enumerate}\n"
                "We also suppose that\n\n\\[ a = b. \\]\nThen it follows. Next.")
        said = [text[a:b] for a, b in _sentences(text)]
        self.assertTrue(said[0].rstrip().endswith("\\end{enumerate}") or "It is smooth" in said[0], said)
        self.assertTrue(any("suppose" in s and "a = b" in s for s in said), said)


# ------------------------------------------------------------------------------------------- one label, another kind
class KindChangeTests(Base):
    TEXT = common.CLEAN_TEX.replace("\\newtheorem{lemma}{Lemma}", "\\newtheorem{lemma}{Lemma}\n"
                                    "\\newtheorem{definition}{Definition}").replace(
        END, "\\begin{definition}\\label{def:d}\nA real $x$ is big if $x^2 \\ge x$.\n\\end{definition}\n" + END)

    def test_a_definition_that_becomes_a_lemma_is_audited(self):
        self.start(self.TEXT)
        d = self.uid("def:d")
        self.assertFalse(self.units()[d]["auditable"])
        out = self.edit("\\begin{definition}\\label{def:d}\nA real $x$ is big if $x^2 \\ge x$.\n\\end{definition}",
                        "\\begin{lemma}\\label{def:d}\nEvery real $x$ has $x^2 \\ge x$.\n\\end{lemma}")
        self.assertEqual([(k["from"], k["to"]) for k in out["kind_changed"]], [("definition", "lemma")])
        self.assertTrue(self.units()[d]["auditable"])
        self.assertIn("def:d", [u["label"] for u in out["unproved"]])
        self.assertEqual(self.state(d), "STATEMENT_FROZEN")

    def test_the_same_kind_is_no_kind_change(self):
        self.start(self.TEXT)
        self.assertEqual(self.edit("$x^2 \\ge x$", "$x^2 > x$")["kind_changed"], [])


# ------------------------------------------------------------------------------------------- proofs in another file
class ProofInSupplementTests(Base):
    MAIN = tex(LEMMA, THEOREM)
    SUPP = ("\\documentclass{article}\n\\usepackage{amsthm}\n\\newtheorem{lemma}{Lemma}\n\\begin{document}\n"
            "\\begin{proof}[Proof of Lemma~\\ref{lem:id}]\nExpand the square.\n\\end{proof}\n"
            "\\begin{proof}[Proof of Theorem~\\ref{thm:main}]\nThe square $(x-1)^2$ is nonnegative.\n\\end{proof}\n"
            "\\end{document}\n")

    def setUp(self):
        super().setUp()
        self.paper.write_bytes(self.MAIN.encode("utf-8"))
        self.supp = self.ws / "supp.tex"
        self.supp.write_bytes(self.SUPP.encode("utf-8"))
        self.ok("init", "--main", str(self.paper), "--supplement", str(self.supp), "--supplement-mode",
                "separate-self-contained", "--assurance", "draft")
        self.ok("freeze")
        self.thm = self.uid("thm:main")

    def test_the_reviewer_receives_the_file_of_the_proof(self):
        self.checked(self.thm)
        cid = self.review("unit-review", self.thm)
        self.assertIn(str(self.supp.resolve()), [str(Path(p).resolve()) for p in self.calls()[cid]["input_paths"]])

    def test_the_statement_gate_does_not_need_it(self):
        self.ok("record", "--kind", "statement-gate", "--input",
                self.inbox("g.json", {"unit_id": self.thm, "canonical": common.CANONICAL}))
        cid = self.review("statement-gate", self.thm)
        self.assertNotIn(str(self.supp.resolve()), [str(Path(p).resolve()) for p in self.calls()[cid]["input_paths"]])

    def test_a_review_without_the_proof_is_noticed(self):
        from proofaudit.findings import files_unread
        from proofaudit.store import Workspace
        from proofaudit.tex_index import unit_files
        ws = Workspace(str(self.ws))
        files = unit_files(self.graph(), self.thm)
        self.assertEqual(files, ["paper.tex", "supp.tex"])
        self.assertEqual(files_unread(ws, files, {"input_paths": {str(self.paper): "x"}}), ["supp.tex"])
        self.assertEqual(files_unread(ws, files, {"input_paths": {str(self.paper): "x", str(self.supp): "y"}}), [])


# ------------------------------------------------------------------------------------------- a verdict that no longer follows
class FinalizeAgainTests(Helpers):
    def audit(self, extra=""):
        self.candidate_and_factcheck(extra=extra)
        self.ok("finalize-audit")
        self.ok("export", "--format", "proof-audit-v1", "--output", str(self.ws / "PROOF_AUDIT.json"))
        self.ok("snapshot", "--kind", "audit-baseline")
        self.assertEqual(self.ok("export", "--verify")["verdict"], "PASS")          # a snapshot changes nothing

    def test_a_second_report_replaces_the_first(self):
        self.init(assurance="submission")
        self.drive_all()
        self.audit()
        self.ok("freeze", "--new-revision")
        self.audit("%s was read again.\n" % self.uid("thm:main"))
        final = next(self.ws.rglob("FINAL_REPORT.md"))
        final.write_text(final.read_text(encoding="utf-8") + "One more line.\n", encoding="utf-8")
        self.assertIn("differs", json.dumps(self.run_cli("validate")[1]))            # and nobody edits it afterwards

    def test_nothing_is_finalized_before_a_freeze(self):
        self.init()
        self.assertIn("freeze", self.fail("finalize-audit")["error"])


class DriftTests(Base):
    def setUp(self):
        super().setUp()
        self.start(common.CLEAN_TEX)
        self.lem, self.thm = self.uid("lem:id"), self.uid("thm:main")
        self.iid = self.new_input(self.lem)
        cid = self.input_review(self.lem, self.iid)
        self.ok("input-check", "--input-id", self.iid, "--review-call", cid)
        self.drive(self.lem)
        self.drive(self.thm)

    def test_an_input_refuted_after_the_verdict_stops_the_draft_audit(self):
        self.record("input-state", input_id=self.iid, verification_status="REFUTED")
        out = self.fail("finalize-audit")
        self.assertIn(self.lem, json.dumps(out))
        self.assertIn("AUDIT_PASS", json.dumps(out))

    def test_untouched_records_pass(self):
        self.ok("finalize-audit")

    def test_a_later_review_that_rejects_the_input_takes_its_receipt_away(self):
        for declared in (False, True):                      # a rejection counts without a provider trace, too
            with self.subTest(declared=declared):
                self.setUp()
                first = next(i for i, c in self.calls().items() if c["role"] == "input-review")
                cid = self.input_review(self.lem, self.iid, accept=False, declared=declared)
                out = self.fail("finalize-audit")["error"]
                self.assertIn(cid + "#1", out)
                self.assertIn("unchecked_load_bearing_input:" + self.iid, out)
                self.assertEqual(self.run_cli("resume")[1]["findings"], [cid + "#1"])
                self.assertIn(cid, self.fail("input-check", "--input-id", self.iid, "--review-call", first)["error"])
                told = self.issue(self.lem, "UNCLEAR", finding_refs=[cid + "#1"])
                again = self.input_review(self.lem, self.iid)       # a new review that accepts the input settles it
                self.ok("input-check", "--input-id", self.iid, "--review-call", again)
                self.assertEqual(self.state(self.lem), "STALE")
                self.ok("advance", "--unit-id", self.lem, "--to", "STATEMENT_FROZEN")
                self.record("issue-state", issue_id=told, state="DISMISSED", disposition="CHECKER_MISREAD",
                            review_call_ids=[self.drive(self.lem, finalize=False)])
                self.assertEqual(self.ok("finalize-result", "--unit-id", self.lem)["verdict"], "AUDIT_PASS")
                self.ok("finalize-audit")


class NormalizationTests(unittest.TestCase):
    def test_a_comment_ends_a_command_word(self):
        from proofaudit.codec import semantic_normalize as norm
        self.assertNotEqual(norm("$\\sin%\nh$"), norm("$\\sinh$"))
        self.assertEqual(norm("$\\sin%\nh$"), norm("$\\sin h$"))
        self.assertEqual(norm("$\\sin% note\n  h$"), norm("$\\sin h$"))

    def test_a_comment_inside_a_word_joins_it(self):
        from proofaudit.codec import semantic_normalize as norm
        self.assertEqual(norm("bound%\ned"), norm("bounded"))
        self.assertEqual(norm("\\alpha%\n+1"), norm("\\alpha+1"))


if __name__ == "__main__":
    unittest.main()
