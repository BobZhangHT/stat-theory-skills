"""What the index reads from a paper: which text proves which result, which environments hold results, and which
proofs rest on one another. The layouts are those of accepted papers that the index misread before 2026-12-21."""
import json
import os
import re
import unittest

from . import common  # puts the scripts folder on the path
import proof_attribution  # noqa: E402

PRE = ("\\documentclass{article}\n\\usepackage{amsthm}\n\\newtheorem{theorem}{Theorem}\n\\newtheorem{lemma}{Lemma}\n"
       "\\newtheorem{corollary}{Corollary}\n%s\\begin{document}\n")
END = "\\end{document}\n"


def res(kind, label, text="It is true."):
    return "\\begin{%s}\\label{%s}\n%s\n\\end{%s}\n" % (kind, label, text, kind)


def prf(text, title=None):
    return "\\begin{proof}%s\n%s\n\\end{proof}\n" % ("[%s]" % title if title else "", text)


class IndexBase(common.WS):
    def read(self, main, supp=None, pre="", files=(), main_aux=None, supp_time=None, after="", supp_aux=None):
        """Freeze the paper; self.proof: label -> (evidence of each proof, files, text)."""
        self.paper.write_bytes((PRE % pre + main + END + after).encode("utf-8"))
        args = ["init", "--main", str(self.paper), "--assurance", "draft"]
        for name, text in files:
            (self.ws / name).write_bytes(text.encode("utf-8"))
        if supp is not None:
            (self.ws / "supp.tex").write_bytes((PRE % "" + supp + END).encode("utf-8"))
            if supp_time:
                os.utime(self.ws / "supp.tex", (supp_time, supp_time))
            args += ["--supplement", str(self.ws / "supp.tex"), "--supplement-mode", "separate-self-contained"]
        for of, opt, source, numbers in (("paper", "--main-aux", self.paper, main_aux),
                                         ("supp", "--supplement-aux", self.ws / "supp.tex", supp_aux)):
            if numbers is not None:
                aux = self.ws / "build" / (of + ".aux")
                aux.parent.mkdir(exist_ok=True)
                aux.write_text("".join("\\newlabel{%s}{{%s}{1}}\n" % kv for kv in numbers), encoding="utf-8")
                os.utime(source, (1_000_000, 1_000_000))
                args += [opt, str(aux)]
        self.ok(*args)
        self.out = self.ok("freeze", "--allow-ambiguous")
        g = json.loads(next((self.ws / "audit").rglob("graph.json")).read_text(encoding="utf-8"))
        name = {n["unit_id"]: n["label"] for n in g["nodes"]}
        self.nodes, lines = g["nodes"], {}
        for n in g["nodes"]:
            for s in n["proof_spans"]:
                lines.setdefault(s["path"], (self.ws / s["path"]).read_text(encoding="utf-8").split("\n"))
        self.proof = {n["label"]: (n["proof_via"], sorted({s["path"] for s in n["proof_spans"]}), "\n".join(
            "\n".join(lines[s["path"]][s["line_start"] - 1:s["line_end"]]) for s in n["proof_spans"])) for n in g["nodes"]}
        self.rings = [[name[u] for u in c] for c in g["proof_cycles"]]
        self.uses = {(name[e["from"]], name[e["to"]]) for e in g["edges"] if e["where"] == "proof" and e["uses"]}
        self.selfcites = [(name[c["unit_id"]], c["n"], c["text"]) for c in g["self_citations"]]
        self.unproved = [u["label"] for u in g["unproved"]]
        self.reasons = [a["code"].split(":")[-1] for a in g["ambiguous_proofs"]]
        self.asked = [dict(a, credits=[name[u] for u in a["credits"]]) for a in g["ambiguous_proofs"]]
        return self.out

    def credited(self, label, word, via=None):
        got_via, _paths, text = self.proof[label]
        self.assertEqual(len(got_via), 1, self.proof)
        self.assertIn(word, text)
        if via:
            self.assertEqual(got_via, [via])


class WhoIsProvedTests(IndexBase):
    def test_proofs_collected_in_the_supplement(self):
        self.read(res("theorem", "t") + res("lemma", "l"),
                  prf("Apple.", "Proof of Lemma~\\ref{l}") + prf("Pear.", "Proof of Theorem~\\ref{t}"))
        self.credited("t", "Pear", "title")
        self.credited("l", "Apple", "title")
        self.assertEqual(self.proof["t"][1], ["supp.tex"])
        self.assertEqual(self.unproved, [])

    def test_a_proof_under_a_heading_without_an_environment(self):
        self.read(res("theorem", "t") + "\\section{Proof of Theorem~\\ref{t}}\nApple.\n\\subsection{Step 2}\nPear.\n"
                  "\\section{Data}\nPlum.\n")
        self.credited("t", "Apple", "heading")
        self.assertIn("Pear", self.proof["t"][2])
        self.assertNotIn("Plum", self.proof["t"][2])

    def test_an_untitled_proof_under_its_heading(self):
        self.read(res("theorem", "t") + res("theorem", "s") + "\\section{Proof of Theorem~\\ref{s}}\n" + prf("Apple."))
        self.credited("s", "Apple", "heading")
        self.assertEqual(self.unproved, ["t"])

    def test_a_lemma_inside_the_section_of_a_proof_keeps_its_own_proof(self):
        self.read(res("theorem", "t") + "\\section{Proof of Theorem~\\ref{t}}\nWe start.\n" + res("lemma", "l")
                  + prf("Apple.") + "Pear closes it.\n")
        self.credited("l", "Apple", "adjacent")
        self.credited("t", "Pear", "heading")
        self.assertNotIn("Apple", self.proof["t"][2])

    def shares(self, proof, after, head="Proof of Theorem~\\ref{t}"):
        """Theorem t with its section in the supplement; theorem u, which comes later, rests on t."""
        self.read(res("theorem", "t") + res("theorem", "u"),
                  "\\section{%s}\n%s\n%s\n" % (head, proof, after) + "\\section{Proof of Theorem~\\ref{u}}\n"
                  + prf("By Theorem~\\ref{t}.", "Proof of Theorem~\\ref{u}"))

    def test_text_after_the_proof_in_its_section_is_no_proof(self):
        after = ("The shares have this error, so Theorem~\\ref{u} holds for them.\n\n" + res("lemma", "l", "Small.")
                 + prf("Plum.") + "With this choice Theorems~\\ref{t} and~\\ref{u} hold.")
        for title, via in (("Proof of Theorem~\\ref{t}", "title"), (None, "heading")):
            with self.subTest(title=title):
                self.setUp()
                self.shares("\n\\label{s}\n" + prf("Apple.", title), after)
                self.credited("t", "Apple", via)
                self.assertNotIn("shares", self.proof["t"][2])
                self.credited("l", "Plum", "adjacent")
                self.assertEqual((self.rings, self.selfcites, self.unproved), ([], [], []))

    def test_text_after_the_proofs_of_two_results(self):
        self.read(res("theorem", "t") + res("theorem", "u") + res("theorem", "v"),
                  "\\section{Proofs of Theorems~\\ref{t} and~\\ref{u}}\n" + prf("Apple.", "Proof of Theorem~\\ref{t}")
                  + prf("Pear.", "Proof of Theorem~\\ref{u}") + "The bound also gives Theorem~\\ref{v}.\n"
                  + prf("By Theorems~\\ref{t} and~\\ref{u}.", "Proof of Theorem~\\ref{v}"))
        self.credited("t", "Apple", "title")
        self.credited("u", "Pear", "title")
        self.assertEqual(self.rings, [])

    def test_the_answer_settles_it(self):
        self.shares(prf("Apple."), "By Theorem~\\ref{u}, the second bound holds.")
        first = (self.ws / "supp.tex").read_text(encoding="utf-8").split("\n").index("\\begin{proof}") + 1
        for last, rings in ((first + 4, [["t", "u"]]), (first + 2, [])):
            self.ok("freeze", "--new-revision", "--allow-ambiguous", "--proof-at", "t=supp.tex:%d-%d" % (first, last))
            g = json.loads(max((self.ws / "audit").rglob("graph.json"), key=os.path.getmtime).read_text(encoding="utf-8"))
            name = {n["unit_id"]: n["label"] for n in g["nodes"]}
            self.assertEqual([[name[u] for u in c] for c in g["proof_cycles"]], rings)
            self.assertEqual(g["ambiguous_proofs"], [])

    def test_a_title_that_names_nothing_credits_nobody(self):
        self.read(res("theorem", "t") + "Some words.\n" + prf("Apple.", "Proof of Theorem~\\ref{gone}"))
        self.assertEqual(self.unproved, ["t"])
        self.assertEqual(self.reasons, ["proof_title_unresolved"])

    def test_two_candidates_credit_nobody(self):
        self.read(res("theorem", "t") + "Words.\n" + res("lemma", "l") + "More words.\n" + prf("Apple."))
        self.assertEqual((self.unproved, self.reasons), (["t", "l"], ["proof_unattributed"]))

    def test_a_restated_theorem_is_proved_after_its_repetition(self):
        pre = "\\usepackage{thm-restate}\n"
        self.read("\\begin{restatable}[Main]{theorem}{again}\\label{t}\nTrue.\n\\end{restatable}\n" + res("lemma", "l")
                  + prf("Pear.") + "\\section{Appendix}\n\\again*\n" + prf("Apple."), pre=pre)
        self.credited("t", "Apple", "adjacent")
        self.credited("l", "Pear", "adjacent")

    def test_a_statement_printed_again_shares_the_proof(self):
        again = "\\newtheorem*{again}{Theorem 1 of the main text}\n\\begin{again}\nIt is true.\n\\end{again}\nWords.\n"
        self.read(res("theorem", "t") + res("theorem", "s"), again + prf("Apple.", "Proof of Theorem~1"),
                  main_aux=[("t", "1"), ("s", "2")])
        self.credited("t", "Apple", "title")
        self.assertEqual((self.unproved, self.reasons), (["s"], []))

    def test_a_repetition_named_by_its_reference(self):
        self.read("\\newtheorem*{theorem*}{Theorem}\n" + res("theorem", "t") + res("lemma", "l") + prf("Pear.")
                  + "\\section{Proofs}\n\\begin{theorem*}[Theorem~\\ref{t}]\nIt is true.\n\\end{theorem*}\n" + prf("Apple."))
        self.credited("t", "Apple", "adjacent")
        self.assertEqual(self.unproved, [])

    def test_printed_numbers_go_through_the_aux(self):
        body = res("theorem", "t") + res("theorem", "s") + "\\section{Proofs}\n" + prf("Apple.", "Proof of Theorem 2")
        self.read(body, main_aux=[("t", "1"), ("s", "2")])
        self.credited("s", "Apple", "title")

    def test_printed_numbers_without_an_aux_credit_nobody(self):
        self.read(res("theorem", "t") + res("theorem", "s") + "\\section{Proofs}\n" + prf("Apple.", "Proof of Theorem 2"))
        self.assertEqual(self.unproved, ["t", "s"])
        self.assertEqual(self.reasons, ["proof_title_unresolved"])

    def under_an_unresolved_heading(self, text):
        self.read(res("theorem", "t") + res("theorem", "s") + "\\section{Proof of Theorem 2}\nBelow.\n" + text)
        return self.reasons, self.unproved

    def test_an_unresolved_heading_over_a_proof_with_its_own_title(self):
        self.assertEqual(self.under_an_unresolved_heading(prf("Apple.", "Proof of Theorem~\\ref{s}")), ([], ["t"]))

    def test_an_unresolved_heading_over_an_untitled_proof(self):
        self.assertEqual(self.under_an_unresolved_heading(prf("Apple.")), (["proof_title_unresolved"], ["t", "s"]))

    def test_an_unresolved_heading_over_text(self):
        self.assertEqual(self.under_an_unresolved_heading("Apple and pear " * 5 + "\n"),
                         (["proof_title_unresolved"], ["t", "s"]))

    def test_an_unresolved_heading_and_title_are_one_report(self):
        self.assertEqual(self.under_an_unresolved_heading(prf("Apple.", "Proof of Theorem 2")),
                         (["proof_title_unresolved"], ["t", "s"]))

    def test_a_number_that_both_documents_print_for_one_theorem(self):
        again = ("\\newtheorem{main}{Theorem}\n\\begin{main}[Theorem~1 of the main text]\\label{m}\nIt is true.\n"
                 "\\end{main}\nWords.\n")
        aux = self.ws / "supp.aux"
        aux.write_text("\\newlabel{m}{{1}{1}}\n", encoding="utf-8")
        self.read(res("theorem", "t") + res("theorem", "s"), again + prf("Apple.", "Proof of Theorem~1"),
                  main_aux=[("t", "1"), ("s", "2")], supp_time=1_000_000)
        self.credited("t", "Apple", "title")
        self.credited("m", "Apple", "title")
        self.assertEqual((self.unproved, self.reasons), (["s"], []))

    def test_a_sketch_leaves_the_result_unproved(self):
        self.read(res("theorem", "t") + prf("Apple.", "Proof sketch"))
        self.assertEqual(self.unproved, ["t"])
        self.assertTrue(self.out["unproved"][0]["sketch_only"])


class AfterTheProofTests(IndexBase):
    """The text after the proof environment under "Proof of Theorem t". @ stands for the number of the case."""
    P, B = prf("By symmetry, $A$ holds."), "By Theorem~\\ref{u@}, $B$ holds as well.\n"
    TITLED, CASE = prf("By symmetry.", "Proof of Theorem~\\ref{t@}"), prf("By symmetry.", "Case 1")
    LEMMA, END = "\\begin{lemma}\nSmall.\n\\end{lemma}\n" + prf("Clear."), "This completes the proof."

    def read_as(self, want, *texts):
        """All the cases in one paper. want: "proof" (it counts: the proof of Theorem t rests on Theorem u), "ask" (Theorem t
        waits for an answer), "note" (the text is listed, and nothing waits). Each case is read twice. The second time
        Theorem u rests on Theorem t: then no wording makes the text count, and what counted before is asked."""
        pairs = [(n, x, end) for n, x in enumerate(texts) for end in ("", "9")]
        main = "".join(res("theorem", "t%d%s" % (n, end)) + res("theorem", "u%d%s" % (n, end)) + prf(
            "By Theorem~\\ref{t%d%s}." % (n, end) if end else "It is clear.") for n, _x, end in pairs)
        self.read(main + "".join("\\section{Proof of Theorem~\\ref{t@}}\n%s\n".replace("@", "%d%s" % (n, end)) % x.replace(
            "@", "%d%s" % (n, end)) for n, x, end in pairs))
        waits = {x for a in self.asked for x in a["credits"]}
        listed = {n["label"] for a in self.asked for n in self.nodes if n["unit_id"] in a["candidates"]}
        for n, x, end in pairs:
            t, u = "t%d%s" % (n, end), "u%d%s" % (n, end)
            got = (["proof"] if (t, u) in self.uses else []) + (["ask"] if t in waits else ["note"] if t in listed else [])
            with self.subTest(text=x, circle=bool(end)):
                self.assertEqual("+".join(got), "ask" if end and "proof" in want else want)
        self.assertEqual(self.rings, [])
        self.assertLessEqual(set(self.reasons), {"proof_end_unclear"})

    def test_it_says_that_the_proof_goes_on(self):
        P, B = self.P, self.B
        self.read_as("proof", *(P + x for x in (
            "It remains to show $B$. " + B, "It remains to show $B$.\n\n" + B, "What remains is to bound it. " + B,
            "It remains to apply Theorem~\\ref{u@}.", "To complete the proof, we need one more fact.\n\n" + B,
            "We turn to the second case. " + B, "The remaining bound is similar. " + B, "We now prove (ii). " + B,
            "\\paragraph{Step 2.} " + B, "\\textbf{Part (ii).} " + B, "\\subsection{The converse}\n" + B,
            "\\subsection{Proof of the second bound}\n" + B, "\\subsection{Step 2: apply Theorem~\\ref{u@}}\nThen $B$ holds.",
            "This completes the proof of (i).\n\nIt remains to show (ii). " + B)),
            self.CASE + "The other case is similar. " + B, self.TITLED + "It remains to show $B$. " + B)
        self.setUp()                                                        # what stands before the heading is no part of it
        self.read_as("proof+note", P + "The constant is sharp.\n\n\\paragraph{Step 2.} " + B)

    def test_it_goes_on_after_something_else(self):
        """With what does it go on? "It remains to" counts only where it comes next after the environment."""
        P, B = self.P, self.B
        self.read_as("ask", *(P + "The constant is sharp." + x for x in (
            " It remains to show $B$. " + B, "\n\nIt remains to use Theorem~\\ref{u@}.", "\n\n(ii) " + B, " We turn to the second case. " + B)),
            P + "\\subsection{Details}\nIt remains to show $B$. " + B, P + B + "\nIt remains to check that it is measurable.",
            P + self.END + " It remains to show $B$. " + B, P + "Remark. The rate is known.\n\nIt remains to show $B$. " + B)

    def test_the_end_of_the_proof_comes_later(self):
        P, B, END = self.P, self.B, self.END
        self.read_as("ask", P + B + "\n" + END, P + B + "\\qed", P + "We turn to $B$. " + B + "\\qed",
                     P + "Note that Theorem~\\ref{u@} implies $B$. " + END, P + "\\subsection{Additional details}\n" + B + END,
                     P + B + "\nThe proof of Theorem~\\ref{t@} is now complete.", P + "The proof is complete once we use Theorem~\\ref{u@}.",
                     P + "This completes the proof of (i).\n\n" + B + "\n" + END, self.TITLED + B + END, P + self.LEMMA + B + END,
                     self.TITLED + "The remaining term vanishes, which completes the proof.")
        self.setUp()                                                        # said of the environment
        self.read_as("", *(P + x for x in (END, "This completes the proof of Theorem~\\ref{t@}.", "\\hfill$\\square$", "\\qed",
                                           "This proves the theorem.", "The proof of the upper bound is complete.")))

    def test_it_argues_and_does_not_say_what_it_belongs_to(self):
        P, B, END = self.P, self.B, self.END
        self.read_as("ask", P + B, P + P + B, P + self.LEMMA + B, "\\subsection{Bias}\n" + P + "\\subsection{Variance}\n" + B,
                     P + "\\subsection{Additional details}\n" + B, P + "\\subsection{Application of Theorem~\\ref{u@}}\nThen $B$ holds.",
                     P + "We turn to $B$. " + B, P + "Next we discuss $B$. " + B, P + "Note: " + B, P + "$$ B = A^2 > 0. $$",
                     P + "We show how Theorem~\\ref{u@} compares with earlier work.", P + "It remains to prove Theorem~\\ref{u@}.",
                     P + "We have $A$, as desired.\n\n" + B, P + "This completes the proof of the first claim.\n\n" + B,
                     P + B + "This completes the proof of Theorem~\\ref{u@}.", P + B + "This almost completes the proof.",
                     P + "Next we introduce Theorem~\\ref{u@}, which gives $B$.", P + "We now prove Theorem~\\ref{u@}, which implies $B$.",
                     P + "The following lemma and Theorem~\\ref{u@} give $B$.\n" + self.LEMMA,
                     P + "The following lemma extends Theorem~\\ref{u@}.\n" + self.LEMMA + B, self.CASE + B, self.CASE + "The other case is "
                     "Theorem~\\ref{u@}.", prf("By symmetry.", "Proof of (i)") + B, P + "(ii) " + B)

    def test_a_heading_argues_like_a_sentence(self):
        self.read_as("ask", *(self.P + x for x in (
            "\\subsection{Derivation of $B$ from Theorem~\\ref{u@}}\nThe hypotheses are immediate.",
            "\\paragraph{Derivation of $B$ from Theorem~\\ref{u@}.}\nThe hypotheses are immediate.",
            "\\paragraph{The bound for $B$ follows from Theorem~\\ref{u@}.}", "\\paragraph{Reduction to the case $B=A^2$.}\nTry it.",
            "\\subsection{Why $\\alpha\\le\\beta$}", "\\subsection{A lower bound that matches Theorem~\\ref{u@}}\nLet $S$ be the sum.",
            "\\subsection{Lower bound matching Theorem~\\ref{u@}}\nLet $S$ be the sum.",
            "\\subsection{Proving that Theorem~\\ref{u@} is sharp}\nIt remains to construct a prior.")))

    def test_what_names_another_result_is_asked(self):
        """The two may only be compared. Whatever the words are, the paragraph is left to a person, and so is all that follows
        it, up to the next heading: it may prove just that."""
        says, risk = "Theorem~\\ref{u@}", " Under a normal prior the risk is at least $1/n$.\n\n"
        self.read_as("ask", *(self.P + x.replace("@", says) + risk + self.END for x in (
            "We next show that the minimax risk agrees exactly with the bound in @.", "It remains to show that the risk coincides with the bound in @.",
            "We next derive a lower bound to go with the upper bound in @.", "It remains to show that the bound in @ is sharp.",
            "It remains to show that the lower bound needs the same sample size as @.", "The second bound is that of @.",
            "We next bound the second term with the help of @.", "We now derive the bound from @.", "The rate in @ is optimal.",
            "We now verify the assumptions stated in @.", "We now prove @ in the same way.", "To complete the picture, the bound in @ is attained.")))
        self.setUp()
        self.read_as("ask", *(self.P + "The rate in Theorem~\\ref{u@} is optimal." + x for x in (
            risk + "This completes the proof of optimality.", "\n\nIt remains to bound the bias. " + self.END,
            "\n\n\\paragraph{Step 2.} We prove the matching lower bound.")),
            self.P + "\\subsection{Sharpness of Theorem~\\ref{u@}}\nIt remains to construct a matching lower bound.")

    def test_no_sentence_that_names_another_result_goes_on_by_itself(self):
        reader = proof_attribution._Reader(lambda name: "other", [], "")
        says = {t: reader.speaks(t.replace("@", "\x010\x02"), [["u"]], "par", 0) for t in (
            "We next prove a lower bound that is in agreement with @.", "It remains to show that the risk is bounded below by the rate in @.",
            "It remains to establish a lower bound with the rate of @.", "What remains is to match the upper bound of @.",
            "To complete the comparison with @, take a normal prior.", "The second bound equals that of @.", "(ii) The bound in @ is attained.",
            "We turn to the second bound, which agrees with @.", "For the reverse inequality, see the discussion of @.",
            "It remains to verify that the bound in @ is attained.", "By @, the bias is small.", "The other case is @.",
            "It remains to check whether the constant in @ is the best one.", "Next, the remaining bound follows from @.")}
        self.assertEqual({t for t in says if says[t] in ("still", "on")}, set())
        for t in ("It remains to apply @.", "It remains to combine the two displays with @.", "It remains to use the bound in @."):
            self.assertEqual(reader.speaks(t.replace("@", "\x010\x02"), [["u"]], "par", 0), "still", t)

    def test_the_proof_of_another_result(self):
        self.read_as("note", *(self.P + "We now prove Theorem~\\ref{u@}" + x for x in (
            " in the same way.", ".\n\nBy symmetry, $B$ is small. This completes the proof of Theorem~\\ref{u@}.",
            ".\n\n(i) By symmetry, $B$ is small.\n\n(ii) Hence $A$ is small.")))
        self.setUp()                                                        # its proof ends, and this one goes on
        self.read_as("proof+note", self.P + "We now prove Theorem~\\ref{u@}.\n\nBy symmetry, small. This completes the proof of "
                     "Theorem~\\ref{u@}.\n\nIt remains to show $B$. " + self.B)
        self.setUp()                                                        # but which one ends here?
        self.read_as("ask", self.P + "We now prove Theorem~\\ref{u@} in the same way.\n\nBy symmetry, $B$ is small.\n\n" + self.END)

    def test_a_circle_is_asked_about_and_an_answer_brings_it_back(self):
        """Counted, the text makes the proofs of two theorems rest on one another. That is said, and not called a circle
        before a person has said that the text is part of the proof."""
        rest = "It remains to show $B$. By Theorem~\\ref{u}, it holds."
        for cited in ("\\ref{t}", "\\ref{t} and the remark", "\\ref{v}"):
            with self.subTest(cited=cited):
                self.setUp()
                self.read(res("theorem", "t") + res("theorem", "u") + prf("By Theorem~%s." % cited) + res("theorem", "v") + prf(
                    "By Theorem~\\ref{t}."), "\\section{Proof of Theorem~\\ref{t}}\n" + self.P + rest + "\n")
                self.assertEqual((self.rings, [a["credits"] for a in self.asked]), ([], [["t"]]))
                self.assertIn("with it, this proof and that of a result it names would rest on one another", self.asked[0]["reason"])
        lines = (self.ws / "supp.tex").read_text(encoding="utf-8").split("\n")
        first = next(n for n, x in enumerate(lines, 1) if x.startswith("\\section"))
        self.ok("freeze", "--new-revision", "--proof-at", "t=supp.tex:%d-%d" % (first, lines.index(rest) + 1))
        g = json.loads(max((self.ws / "audit").rglob("graph.json"), key=os.path.getmtime).read_text(encoding="utf-8"))
        self.assertEqual((len(g["proof_cycles"]), g["ambiguous_proofs"]), (1, []))

    def test_a_circle_through_a_range_or_a_number_typed_by_hand(self):
        three = "".join(res("lemma", x) for x in "abc")
        for text, more in (("It remains to show $B$. Use \\crefrange{a}{c}.", {}), ("It remains to show $B$. Use Lemmas~\\ref{a}--\\ref{c}.", {}),
                           ("It remains to show $B$. Use Lemma~2.", dict(main_aux=[("t", "1"), ("a", "1"), ("b", "2"), ("c", "3")]))):
            with self.subTest(text=text):
                self.setUp()
                self.read(res("theorem", "t") + three + "".join("\\begin{proof}[Proof of Lemma~\\ref{%s}]\n%s\n\\end{proof}\n" % x for x in (
                    ("a", "Clear."), ("b", "By Theorem~\\ref{t}."), ("c", "Clear."))) + "\\section{Proof of Theorem~\\ref{t}}\n" + self.P + text
                    + "\n", **more)
                self.assertEqual((self.rings, [a["credits"] for a in self.asked]), ([], [["t"]]))

    def test_a_circle_in_the_proof_itself_stays_one(self):
        """In the environments, or in running text without one."""
        for proof in (prf("By Theorem~\\ref{u}."), "By Theorem~\\ref{u}, it holds.\n", self.P.replace("symmetry", "Theorem~\\ref{u}") + self.END):
            with self.subTest(proof=proof):
                self.setUp()
                self.read(res("theorem", "t") + res("theorem", "u") + prf("By Theorem~\\ref{t}."), "\\section{Proof of Theorem~\\ref{t}}\n" + proof)
                self.assertEqual((self.rings, self.asked), ([["t", "u"]], []))

    def test_a_length_is_not_the_text_after_it(self):
        P, B = self.P, self.B
        self.read_as("ask", *(P + x + " " + B for x in ("\\vskip 3pt", "\\vskip3pt plus 1fil", "\\vskip-.5\\baselineskip", "\\vskip\\bigskipamount",
                                                         "\\hskip 1em minus 2 true pt")), P + "\\vskip 3pt Hence $B=A^2$.")
        self.setUp()
        self.read_as("proof", P + "\\vskip 3pt It remains to show $B$. " + B)
        self.setUp()
        self.read_as("", P + "\\vskip 3pt plus 1pt minus .5\\baselineskip", P + "\\vskip\\baselineskip \\hskip-1em\\relax")
        self.setUp()                                                        # not a length that TeX has: listed, not dropped
        self.read_as("note", P + "\\vskip\\mygap")

    def left_out(self, after):
        """The lines of the supplement that the note on Theorem t names, its text, and the results that wait."""
        self.read(res("theorem", "t") + res("theorem", "u") + prf("By Theorem~\\ref{t}."), "\\section{Proof of Theorem~\\ref{t}}\n"
                  + after + "\n")
        note, = [a for a in self.asked if a["code"].endswith("proof_end_unclear")]
        text = (self.ws / "supp.tex").read_text(encoding="utf-8").split("\n")
        named = [text[int(a) - 1:int(b or a)] for a, b in re.findall(r"supp\.tex:(\d+)(?:-(\d+))?", note["reason"])]
        return ["\n".join(x).strip() for x in named], note["reason"], note["credits"]

    def test_every_line_that_is_left_out_is_named(self):
        four = ("Let $S$ denote the sum.\nBy independence its variance is one.\nSince the terms are bounded, the condition holds.\n"
                "Theorem~\\ref{u} now gives $B$.")
        self.assertEqual(self.left_out(prf("By symmetry, $A$ holds.", "Proof of Theorem~\\ref{t}") + four)[::2], ([four], []))

    def test_every_line_of_a_lower_rank_is_named_too(self):
        rest = ("\\subsection{Remarks on Theorem~\\ref{t}}\nThe rate is known.\n\\subsection{Scope}\n"
                "\\begin{equation}\\alpha\\le\\beta\\end{equation}")
        named, reason, waits = self.left_out(self.P + "The constant is sharp.\n\n" + self.LEMMA + rest)
        self.assertEqual((named, waits), (["The constant is sharp.", rest], ["t"]))
        self.assertIn("('The constant is sharp.'; 'Remarks on Theorem (ref)'; ... '\\begin{equation}\\alpha", reason)  # why it waits

    def test_the_excerpt_begins_where_the_text_begins(self):
        _named, reason, _waits = self.left_out(self.P + "We condition on the design.\nThe summands are then independent.\n"
                                               "Hence $B=A^2$.\nTheorem~\\ref{u} gives the rate.")
        self.assertIn("('We condition on the design.'; 'The summands are then independent.'; 'Hence B=A^2.' ...)", reason)

    def test_what_is_recorded_for_another_result_is_not_left_out(self):
        rest = "Theorem~\\ref{u} gives the rate."
        self.left_out(self.P + "\nBy symmetry $C$ holds.\n\n" + rest)
        text = (self.ws / "supp.tex").read_text(encoding="utf-8").split("\n")
        self.ok("freeze", "--new-revision", "--allow-ambiguous", "--proof-at",
                "u=supp.tex:%d-%d" % ((text.index("By symmetry $C$ holds.") + 1,) * 2))
        g = json.loads(max((self.ws / "audit").rglob("graph.json"), key=os.path.getmtime).read_text(encoding="utf-8"))
        self.assertEqual([re.findall(r"supp\.tex:[\d-]+", a["reason"]) for a in g["ambiguous_proofs"]],
                         [["supp.tex:%d" % (text.index(rest) + 1)]])

    def test_it_turns_elsewhere_and_yet_the_proof_goes_on(self):
        P, B, END = self.P, self.B, self.END
        self.read_as("ask", P + "Next we discuss the scope of Theorem~\\ref{u@}. " + END, P + "\\subsection{Remarks}\n" + B + END,
                     P + "Next we introduce Theorem~\\ref{u@}.\n\nIt remains to apply it.", P + END + "\n\n" + B + "\n" + END,
                     self.TITLED + "Next we introduce Theorem~\\ref{u@}. " + END, P + "Next we discuss Theorem~\\ref{u@}.\n\n" + B)

    def test_it_is_something_else(self):
        P, B, END = self.P, self.B, self.END
        self.read_as("note", *(P + x for x in (
            "Next we discuss the scope of Theorem~\\ref{u@}.",
            "We conclude this section with a comment on Theorem~\\ref{u@}.", "Remark. " + B, "\\subsection{Remarks}\n" + B,
            "\\subsection{Remarks}\n(i) " + B, "\\subsection{Remarks}\n(i) " + B + "\n(ii) So is the constant.", "Remark. " + B + "\n\n"
            "Remark. (i) The rate is known.", "It remains an open question whether Theorem~\\ref{u@} is sharp.", END + " " + B,
            "The following lemma is a consequence of Theorem~\\ref{u@}.\n" + self.LEMMA, "The constant may not be sharp.")),
            "We use symmetry.\n" + P + "Next we discuss Theorem~\\ref{u@}.",
            P + "Step 2. We obtain $B$ directly. Next we discuss Theorem~\\ref{u@}.", self.TITLED + B)

    def test_the_title_of_the_environment_does_not_prolong_the_proof(self):
        """"Proof of the claim" may prove a step of a proof in running text or the result itself, and a title does not say
        which. The text after it is asked about in both cases; it counts when it says that the proof goes on."""
        split, compare = "We split the sum by the size of its terms.\n", "The risk agrees with the upper bound in Theorem~\\ref{u@}."
        titles = ("Proof of the claim", "Proof of (12)", "Proof of $a=b$", "Proof of the risk identity", "Proof using the variance identity")
        self.read_as("ask", *(split + prf("By symmetry, $A$ holds.", x) + "The small ones are those of Theorem~\\ref{u@}." for x in titles),
                     *("We give a direct proof for completeness.\n" + prf("By symmetry, $A$ holds.", x) + compare for x in titles),
                     split + prf("By symmetry, $A$ holds.", titles[0]) + "\\subsection{The small ones}\n" + self.B,
                     split + self.P + "We used a claim.\n" + prf("Clear.", "Proof of the claim") + self.B)
        self.setUp()
        self.read_as("ask", *(words + "\n" + self.P + compare for words in (
            "We give a direct proof for completeness.", "Write $\\bar X$ for the sample mean.", "Recall that the variance is one.", split)),
            split + self.CASE + self.B)
        self.setUp()
        self.read_as("proof", *(split + prf("By symmetry, $A$ holds.", x) + more + self.B for x in titles[:2] for more in (
            "It remains to bound the small ones. ", "\\subsection{Step 2}\n")))

    def test_a_formula_in_what_goes_on_with_the_proof_is_part_of_it(self):
        for formula, was, now in (("$B=A^2>0$.", b"A^2", b"A^3"), ("\\begin{equation}\\alpha \\le \\beta.\\end{equation}", b"\\le ", b"\\ge "),
                                  ("\\[\\Theta \\subseteq \\Omega.\\]", b"subseteq", b"supseteq")):
            with self.subTest(formula=formula):
                self.setUp()
                self.read(res("theorem", "t") + "\\section{Proof of Theorem~\\ref{t}}\n" + self.P + "It remains to show that " + formula + "\n")
                self.assertEqual((self.unproved, self.reasons), ([], []))
                self.paper.write_bytes(self.paper.read_bytes().replace(was, now))
                self.assertEqual(self.ok("freeze", "--new-revision")["stale"], ["U-0001"])


class WhatCountsAsAProofTests(IndexBase):
    def unproved_with(self, text, **more):
        self.read(res("theorem", "t") + text, **more)
        return self.unproved, self.reasons

    def test_an_empty_proof(self):
        for text in (prf("% TODO"), prf("Proof omitted."), "\\begin{proof}Proof omitted.\\end{proof}\n", prf("See Appendix~B."), prf("\\input{missing}"), prf("\\qed"),
                     "\\section{Proof of Theorem~\\ref{t}}\nProof omitted.\n", prf("", "Proof of Theorem~\\ref{t}")):
            with self.subTest(text=text):
                self.setUp()
                self.assertEqual(self.unproved_with(text), (["t"], ["proof_without_argument"]))

    def test_a_proof_in_one_word_is_a_proof(self):
        for text in (prf("Immediate."), prf("$1=1$"), "\\section{Proof of Theorem~\\ref{t}}\nBy symmetry.\n"):
            with self.subTest(text=text):
                self.setUp()
                self.assertEqual(self.unproved_with(text), ([], []))

    def test_text_that_is_not_printed(self):
        old = prf("The old argument.")
        for text in ("\\iffalse\n" + old + "\\fi\n", "\\begin{comment}\n" + old + "\\end{comment}\n",
                     "\\begin{comment}\n\\section{Proof of Theorem~\\ref{t}}\nThe old argument.\n\\end{comment}\n",
                     "\\newif\\ifold\\oldfalse\n\\ifold\n" + old + "\\fi\n", "\\newcommand{\\old}{\\input{old}}\n",
                     "\\iffalse\n\\end{document}\n" + old + "\\fi\n"):
            with self.subTest(text=text):
                self.setUp()
                self.assertEqual(self.unproved_with(text, files=[("old.tex", old)]), (["t"], []))
        self.setUp()
        self.assertEqual(self.unproved_with("", after=prf("The old argument.", "Proof of Theorem~\\ref{t}")), (["t"], []))

    def test_text_that_is_printed(self):
        self.assertEqual(self.unproved_with("\\newif\\iflong\\longtrue\n\\iflong\n" + prf("The argument.") + "\\fi\n"), ([], []))

    def test_a_switch_that_the_paper_sets_twice_is_named(self):
        said = lambda: [w["name"] for w in self.out["warnings"] if w["code"] == "conditional_unsettled"]
        for again, names in (("", []), ("\\longfalse\n", ["\\iflong"])):
            with self.subTest(again=again):
                self.setUp()
                self.unproved_with(again + "\\iflong\n" + prf("The argument.") + "\\fi\n", pre="\\newif\\iflong\\longtrue\n")
                self.assertEqual((said(), self.unproved), (names, []))

    def test_a_missing_file_stops_the_freeze(self):
        self.paper.write_bytes((PRE % "" + res("theorem", "t") + prf("x=1") + "\\input{more}\n" + END).encode("utf-8"))
        self.init()
        self.assertIn("input_not_found", json.dumps(self.fail("freeze")))
        self.ok("freeze", "--allow-ambiguous")

    def test_a_file_loaded_in_another_way_stops_the_freeze(self):
        for command in ("\\input more ", "\\import{./}{more}", "\\subfile{more}", "\\newcommand{\\more}{\\input{more}}\\more",
                        "\\newcommand{\\load}[1]{\\input{#1}}\\load{more}"):
            with self.subTest(command=command):
                self.setUp()
                (self.ws / "more.tex").write_text(res("lemma", "l"), encoding="utf-8")
                self.paper.write_bytes((PRE % "" + res("theorem", "t") + prf("x=1") + command + "\n" + END).encode("utf-8"))
                self.init()
                self.assertIn("input_not_followed", json.dumps(self.fail("freeze")))

    def test_both_indexes_leave_an_unused_command_unread(self):
        (self.ws / "old.tex").write_text(res("lemma", "l"), encoding="utf-8")
        self.paper.write_bytes((PRE % "\\newcommand{\\old}{\\input{old}}\n" + res("theorem", "t") + prf("x=1") + END).encode("utf-8"))
        self.init(assurance="submission")                        # both indexers have to agree at this level
        self.ok("freeze")
        self.assertEqual([u["label"] for u in self.units().values()], ["t"])

    def test_a_part_that_includeonly_leaves_out(self):
        for only, want in (("", ["l", "t"]), ("\\includeonly{more, part}\n", ["l", "t"]), ("\\includeonly{more}\n", ["t"])):
            with self.subTest(only=only):
                self.setUp()
                (self.ws / "part.tex").write_text(res("lemma", "l") + prf("x=1"), encoding="utf-8")
                self.paper.write_bytes((PRE % only + res("theorem", "t") + prf("x=1") + "\\include{part}\n" + END).encode("utf-8"))
                self.init(assurance="submission")                # both indexers have to agree at this level
                self.ok("freeze")
                self.assertEqual(sorted(u["label"] for u in self.units().values()), want)

    def test_a_statement_in_another_file_stops_the_freeze(self):
        (self.ws / "claim.tex").write_text("False.\n", encoding="utf-8")
        self.paper.write_bytes((PRE % "" + "\\begin{theorem}\\label{t}\n\\input{claim}\n\\end{theorem}\n" + prf("x=1")
                                + END).encode("utf-8"))
        self.init()
        self.assertIn("statement_in_other_file", json.dumps(self.fail("freeze")))


class WhatATitleSaysTests(IndexBase):
    def test_a_title_half_resolved_is_reported_with_whom_it_credits(self):
        self.read(res("theorem", "t") + prf("Apple.", "Proof of \\cref{t,gone}"))
        a = self.out["ambiguous_proofs"][0]
        self.assertEqual((self.reasons, a["credits"]), (["proof_title_unresolved"], [self.uid("t")]))

    def test_a_number_without_an_aux_names_nobody(self):
        self.read(res("theorem", "t") + prf("Apple.", "Proof of Theorem 99"))
        self.assertEqual((self.unproved, self.reasons), (["t"], ["proof_title_unresolved"]))

    def test_a_short_argument_under_an_unresolved_heading(self):
        self.read(res("theorem", "t") + res("theorem", "s") + "\\section{Proof of Theorem 3}\nBy symmetry.\n")
        self.assertEqual(self.reasons, ["proof_title_unresolved"])

    def test_what_a_title_uses_is_a_dependency(self):
        self.read(res("theorem", "t") + prf("By \\ref{s}.") + res("theorem", "s")
                  + prf("Immediate.", "Proof of Theorem~\\ref{s} using Theorem~\\ref{t}"))
        self.assertEqual([sorted(r) for r in self.rings], [["s", "t"]])

    def test_what_a_title_uses_is_not_what_it_proves(self):
        self.read(res("lemma", "l") + "Words.\n" + res("theorem", "t") + "More words.\n"
                  + prf("Apple.", "Proof using Lemma~\\ref{l}"))
        self.assertEqual((self.unproved, self.reasons), (["l", "t"], ["proof_unattributed"]))

    def test_a_repetition_with_other_words_needs_its_own_proof(self):
        again = "\\newtheorem*{again}{Theorem 1 of the main text}\n\\begin{again}\nIt is %s.\n\\end{again}\nWords.\n"
        for word, unproved, reasons in (("true", [], []), ("false", ["t"], ["restatement_differs"])):
            with self.subTest(word=word):
                self.setUp()
                self.read(res("theorem", "t"), again % word + prf("Apple."), main_aux=[("t", "1")])
                self.assertEqual((self.unproved, self.reasons), (unproved, reasons))

    def test_a_number_that_a_repetition_shares_names_the_result_it_repeats(self):
        head, tail = "\\section{Proof of Theorem 1}\n", "Pear remains.\n\\section{Data}\n"
        for word, unproved, reasons in (("true", [], []), ("false", ["t", "r"], ["restatement_differs"])):
            with self.subTest(word=word):               # two theorems 1 that differ: the number says nothing
                self.setUp()
                self.read(res("theorem", "t"), head + "\\begin{theorem}[Theorem 1 of the main text]\\label{r}\nIt is "
                          + word + ".\n\\end{theorem}\nApple. " + tail, main_aux=[("t", "1")], supp_aux=[("r", "1")])
                self.assertEqual((self.unproved, self.reasons), (unproved, reasons))
                if not unproved:
                    self.credited("t", "Pear", "heading")

    def test_a_sketch_under_a_heading(self):
        for head in ("Proof sketch of Theorem~\\ref{t}", "Proof of Theorem~\\ref{t} (sketch)"):
            with self.subTest(head=head):
                self.setUp()
                self.read(res("theorem", "t") + "\\section{%s}\nApple.\n" % head)
                self.assertEqual([(u["label"], u["sketch_only"]) for u in self.out["unproved"]], [("t", True)])

    def test_a_sketch_beside_the_full_proof(self):
        self.read(res("theorem", "t") + prf("By Theorem~\\ref{t}.", "Proof sketch"), prf("Pear.", "Proof of Theorem~\\ref{t}"))
        self.assertEqual((self.unproved, self.selfcites), ([], []))         # what the sketch cites does not count
        self.assertIn("Pear", self.proof["t"][2])


class WhatIsAResultTests(IndexBase):
    def codes(self):
        return [a["code"].split(":")[-1] for a in self.out["ambiguities"]]

    def test_an_environment_declared_in_the_supplement_or_an_input_file(self):
        self.read(res("theorem", "t") + prf("x") + "\\input{part}\n",
                  files=[("part.tex", "\\newtheorem{keyfact}{Key Proposition}\n" + res("keyfact", "k") + prf("Apple."))])
        self.credited("k", "Apple")
        self.assertEqual({r["label"]: r["kind"] for r in self.units().values()}["k"], "proposition")

    def test_a_kind_the_index_does_not_know_stops_the_freeze(self):
        self.paper.write_bytes((PRE % "\\newtheorem{satz}{Satz}\n" + res("theorem", "t") + prf("x")
                                + res("satz", "o") + END).encode("utf-8"))
        self.init()
        self.assertIn("theorem_env_unindexed", json.dumps(self.fail("freeze")))
        self.ok("freeze", "--allow-ambiguous")

    def test_an_environment_that_states_no_result_does_not(self):
        self.read(res("theorem", "t") + prf("x") + res("ques", "q"), pre="\\newtheorem{ques}{Question}\n")
        self.assertEqual(self.codes(), [])

    def test_an_unknown_kind_inside_restatable_stops_the_freeze(self):
        for env in ("restatable", "restatable*"):
            with self.subTest(env=env):
                self.setUp()
                self.paper.write_bytes((PRE % "\\usepackage{thm-restate}\n\\newtheorem{xyz}{Novelty}\n" + res("theorem", "t")
                                        + prf("x=1") + "\\begin{%s}{xyz}{again}\\label{o}\nFalse.\n\\end{%s}\n" % (env, env)
                                        + END).encode("utf-8"))
                self.init()
                self.assertIn("theorem_env_unindexed", json.dumps(self.fail("freeze")))

    def test_a_declaration_in_a_local_class_or_package(self):
        for name, use in (("mine.cls", "\\documentclass{mine}\n"), ("mine.sty", "\\documentclass{article}\n\\usepackage{mine}\n")):
            with self.subTest(name=name):
                self.setUp()
                (self.ws / name).write_text("\\newtheorem{zzresult}{Theorem}\n", encoding="utf-8")
                self.paper.write_bytes((use + "\\begin{document}\n" + res("zzresult", "t") + prf("x=1") + END).encode("utf-8"))
                self.init(assurance="submission")                # both indexers have to agree at this level
                self.assertEqual(self.ok("freeze")["units"], 1)

    def test_a_theorem_behind_a_command_stops_the_freeze(self):
        self.paper.write_bytes((PRE % "\\newcommand{\\bt}{\\begin{theorem}}\\newcommand{\\et}{\\end{theorem}}\n"
                                + "\\bt\\label{t} True.\\et\n" + prf("x") + END).encode("utf-8"))
        self.init()
        self.assertIn("theorem_env_in_macro", json.dumps(self.fail("freeze")))


class WhoRestsOnWhomTests(IndexBase):
    def test_a_citation_in_a_statement_is_no_circle(self):
        self.read(res("theorem", "t") + prf("By Corollary~\\ref{c}.")
                  + res("corollary", "c", "Under the conditions of Theorem~\\ref{t}, it holds.") + prf("Direct."))
        self.assertEqual(self.rings, [])

    def test_two_proofs_that_cite_each_other(self):
        self.read(res("theorem", "t") + prf("By Lemma~\\ref{l}.") + res("lemma", "l") + prf("By Theorem~\\ref{t}."))
        self.assertEqual([sorted(r) for r in self.rings], [["l", "t"]])

    def test_a_longer_circle_through_the_supplement(self):
        self.read(res("theorem", "t") + res("lemma", "l") + prf("By Corollary~\\ref{c}.")
                  + res("corollary", "c") + prf("By Theorem~\\ref{t}."),
                  prf("By Lemma~\\ref{l}.", "Proof of Theorem~\\ref{t}"))
        self.assertEqual([sorted(r) for r in self.rings], [["c", "l", "t"]])

    def test_a_display_established_before_the_other_result_came_in(self):
        eq = "\\begin{equation}\\label{e}x=1\\end{equation}"
        self.read(res("theorem", "t") + prf("First " + eq + " Then Lemma~\\ref{l} gives the claim.")
                  + res("lemma", "l") + prf("By \\eqref{e}."))
        self.assertEqual(self.rings, [])

    def test_a_display_established_with_it_is_a_circle(self):
        eq = "\\begin{equation}\\label{e}x=1\\end{equation}"
        self.read(res("theorem", "t") + prf("Lemma~\\ref{l} gives " + eq) + res("lemma", "l") + prf("By \\eqref{e}."))
        self.assertEqual([sorted(r) for r in self.rings], [["l", "t"]])

    def cited(self, body, statement="It is true.", **more):
        self.setUp()
        self.read(res("theorem", "t", statement) + prf(body), **more)
        return len(self.selfcites)

    def test_every_way_to_cite_the_own_result(self):
        shown = "\\begin{equation}\\label{e}x=1\\end{equation}"
        for body, more in (("By \\eqref{e}.", {"statement": shown}), ("By this theorem.", {}), ("From our theorem, $x=1$.", {}),
                           ("By Theorem 1.", {"main_aux": [("t", "1")]}), ("By Theorem 1.", {}),
                           ("Recall \\cref{t}. The claim follows.", {}), ("As stated in \\cref{t}, $x=1$.", {}),
                           ("By \\ref{two}.", {"statement": "\\label{two} It is true."}), ("\\input{c}", {"files": [
                               ("c.tex", "A longer text than the command that reads it in, which ends here.\n"
                                         "This follows directly from Theorem~\\ref{t}.\n")]})):
            with self.subTest(body=body, more=more):
                self.assertEqual(self.cited(body, **more), 1)

    def test_what_only_names_the_own_result(self):
        for body in ("This completes the proof of Theorem~\\ref{t}, for $x=1$.", "To prove \\cref{t}, let $x=1$.",
                     "Under the conditions of Theorem~\\ref{t}, $x=1$.", "Theorem~\\ref{t} now follows from $x=1$."):
            with self.subTest(body=body):
                self.assertEqual(self.cited(body), 0)

    def test_a_number_of_another_paper_is_not_the_own_result(self):
        for body in ("By Theorem 1 of \\citet{a}.", "By \\citet[Theorem 1]{a}.", "By Theorem 1 in \\emph{Billingsley}."):
            with self.subTest(body=body):
                self.assertEqual(self.cited(body, main_aux=[("t", "1")]), 0)

    def test_several_citations_on_one_line_are_one_question(self):
        self.assertEqual(self.cited("By Theorem~\\ref{t} and again Theorem~\\ref{t}.\nBy Theorem~\\ref{t}, $x=1$."), 2)

    def test_both_ends_of_a_range_are_read(self):
        for ref in ("\\crefrange{a}{t}", "\\crefrange{a} {t}", "\\Crefrange*{a}\n{t}", "\\crefrange{a}% note\n{t}"):
            with self.subTest(ref=ref):
                self.assertEqual(self.cited("By %s." % ref), 1)

    def test_what_stands_between_the_ends_is_cited_too(self):
        for body, title in (("By \\crefrange{a}{c}.", None), ("By Lemmas~\\ref{a}--\\ref{c}.", None), ("By Lemma~\\ref{a} through~\\ref{c}.", None),
                            ("Immediate.", "Proof of Theorem~\\ref{t} using \\crefrange{a}{c}"),
                            ("Immediate.", "Proof of Theorem~\\ref{t} via Lemmas~\\ref{a}--\\ref{c}")):
            with self.subTest(body=body, title=title):
                self.setUp()
                self.read(res("lemma", "a") + prf("$x=1$") + res("lemma", "b") + prf("By Theorem~\\ref{t}.") + res("lemma", "c")
                          + prf("$x=1$") + res("theorem", "t") + prf(body, title))
                self.assertEqual([sorted(r) for r in self.rings], [["b", "t"]])

    def test_the_places_that_carry_a_circle(self):
        self.read(res("theorem", "t") + prf("First $x=1$.\nBy Lemma~\\ref{l}.") + res("lemma", "l") + prf("By Theorem~\\ref{t}.")
                  + res("corollary", "c") + prf("By Theorem~\\ref{t}."))
        name = {u: x["label"] for u, x in self.units().items()}
        self.assertEqual([(name[c["from"]], name[c["to"]], c["text"]) for c in self.out["cycle_citations"]],
                         [("t", "l", "By Lemma~\\ref{l}."), ("l", "t", "By Theorem~\\ref{t}.")])

    def test_a_number_that_nothing_explains_is_listed(self):
        self.read(res("theorem", "t") + prf("By Lemma 7, $x=1$.") + res("lemma", "l") + prf("$x=1$"))
        note = [w for w in self.out["warnings"] if w["code"] == "typed_number_unread"]
        self.assertEqual([(w["count"], w["examples"][0]["text"]) for w in note], [(1, "Lemma 7")])
        self.setUp()
        self.read(res("theorem", "t") + prf("By Lemma 1, $x=1$.") + res("lemma", "l") + prf("By Theorem 1."),
                  main_aux=[("t", "1"), ("l", "1")])
        self.assertEqual([w for w in self.out["warnings"] if w["code"] == "typed_number_unread"], [])
        self.assertEqual([sorted(r) for r in self.rings], [["l", "t"]])

    def test_a_proof_that_cites_its_own_result(self):
        self.read(res("theorem", "t") + prf("By Theorem~\\ref{t}, $x=1$.\nThen Theorem~\\ref{t} gives $y=1$.")
                  + res("lemma", "l") + prf("To prove Lemma~\\ref{l}, expand.\nThis proves Lemma~\\ref{l}."))
        self.assertEqual([x[:2] for x in self.selfcites], [("t", 1), ("t", 2)])
        self.assertIn("gives $y=1$", self.selfcites[1][2])


class HowThePaperWritesReferencesTests(IndexBase):
    def warned(self, code):
        return [w for w in self.out["warnings"] if w["code"] == code]

    def test_labels_imported_from_the_other_document(self):
        self.read("\\externaldocument[S-]{supp}\n" + res("theorem", "t") + res("theorem", "u") + prf("By Lemma~\\ref{S-l}."),
                  "\\externaldocument[M-]{paper}\n" + res("lemma", "l") + prf("By \\cref{M-u}.")
                  + prf("Apple.", "Proof of Theorem~\\ref{M-t}"))
        self.credited("t", "Apple", "title")
        self.assertEqual([sorted(r) for r in self.rings], [["l", "u"]])
        self.assertEqual((self.out["undefined_refs"], self.warned("cross_file_ref_leak")), ([], []))

    def test_labels_that_are_not_imported(self):
        for head, ref, found in (("", "t", 1), ("% \\externaldocument{paper}\n", "t", 1), ("\\externaldocument{paper}\n", "t", 0),
                                 ("\\externaldocument[M-]{paper}\n", "t", 1), ("\\externaldocument[M-]{paper}\n", "M-t", 0)):
            with self.subTest(head=head, ref=ref):
                self.setUp()
                self.read(res("theorem", "t") + prf("$x=1$"), head + res("lemma", "l") + prf("By \\ref{%s}." % ref))
                self.assertEqual([w["count"] for w in self.warned("cross_file_ref_leak")], [1] * found)

    def test_a_command_of_the_paper_that_sets_or_cites_a_label(self):
        self.read(res("theorem", "t", "\\condition{one} $x=1$.") + prf("$x=1$") + res("lemma", "l") + prf("By \\lemmaref{one}."),
                  pre="\\newcommand{\\condition}[1]{(\\alph{c})\\label{#1}}\n\\newcommand{\\lemmaref}[1]{Condition~\\ref{#1}}\n")
        g = json.loads(next((self.ws / "audit").rglob("graph.json")).read_text(encoding="utf-8"))
        name = {n["unit_id"]: n["label"] for n in g["nodes"]}
        self.assertEqual([(name[e["from"]], name[e["to"]]) for e in g["edges"]], [("l", "t")])
        self.assertEqual((self.out["undefined_refs"], self.warned("reference_command_unread")), ([], []))

    def test_a_command_that_the_index_cannot_read_is_named(self):
        for args, body, names in (("[2]", "Theorem~\\ref{thm:#1}", ["\\both"]), ("[2]", "\\ref{#1} and \\ref{x}\\ref{#2}", ["\\both"]),
                                  ("", "Section~\\ref{s}", None)):
            with self.subTest(body=body):
                self.setUp()
                self.read("\\section{A}\\label{s}\n" + res("theorem", "t") + prf("By \\both{a}{b}."), pre="\\newcommand{\\both}%s{%s}\n" % (args, body))
                self.assertEqual([w["names"] for w in self.warned("reference_command_unread")], [names] if names else [])

    def test_an_alias_and_a_command_that_hands_its_label_on(self):
        for pre in ("\\let\\myref\\ref\n", "\\newcommand{\\first}[1]{Theorem~\\ref{#1}}\\newcommand{\\myref}[1]{\\first{#1}}\n"):
            with self.subTest(pre=pre):
                self.setUp()
                self.read(res("theorem", "t") + prf("By \\myref{t}."), pre=pre)
                self.assertEqual(len(self.selfcites), 1)

    def test_a_command_that_cites_a_result_itself(self):
        """a proof of Theorem t that rests on "By \\mainthm." cites its own result, however the command is written"""
        one = "\\newcommand{\\mainthm}{Theorem~\\ref{t}}\n"
        for pre, use, found in ((one, "By \\mainthm.", 1), (one, "This follows from \\emph{\\mainthm}.", 1), (one, "By (\\mainthm).", 1),
                                ("\\newcommand{\\both}[1]{part~(#1) of Theorem~\\ref{t}}\n", "By \\both{i}.", 1),
                                (one + "\\newcommand{\\again}{see \\mainthm}\n", "The bound holds (\\again).", 1),
                                (one, "This proves \\mainthm.", 0), (one, "By \\mainthms and \\newcommand{\\x}{\\mainthm}algebra.", 0)):
            with self.subTest(use=use):
                self.setUp()
                self.read(res("theorem", "t") + prf(use), pre=pre)
                self.assertEqual((len(self.selfcites), self.warned("reference_command_unread")), (found, []))
        self.setUp()
        self.read(res("theorem", "t") + res("lemma", "l") + prf("Apple.", "Proof of \\mainthm") + prf("By \\mainthm.", "Proof of \\cref{l}"), pre=one)
        self.credited("t", "Apple", "title")
        g = json.loads(next((self.ws / "audit").rglob("graph.json")).read_text(encoding="utf-8"))
        name = {n["unit_id"]: n["label"] for n in g["nodes"]}
        self.assertEqual([(name[e["from"]], name[e["to"]], e["where"]) for e in g["edges"]], [("l", "t", "proof")])


if __name__ == "__main__":
    unittest.main()
