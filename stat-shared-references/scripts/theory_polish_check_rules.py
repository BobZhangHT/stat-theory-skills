"""
Rule data for theory_polish_check.py. Data only.

Policy source: stat-theory-polish (stat-writing-skills) and the "Mathematical
Register and Readability (Big Four)" section of stat-theory-writing.md; tiers
converged with Codex (threadId 01a23321-4021-7940-bfd4-6b8e46a13476): only
identity and proof-coverage losses are mechanical FAILs; statement and
dependency changes are REVIEW; style signals are CANDIDATE.

Bump RULES_VERSION on any change.
"""

RULES_VERSION = "1.6.0"

SUPPLEMENT_MODES = ["linked-appendix", "separate-self-contained"]

# proof_index attribution methods. Any of them gives a before-side proof; a FAIL
# for a lost proof additionally needs an unambiguous after side.
RELIABLE_HOWS = {"explicit-title", "nearest-unproved", "heading-title", "sole-unproved"}

# Units whose labels count as hypotheses when a statement references them.
HYPOTHESIS_KINDS = {"assumption", "condition", "hypothesis"}
# Fallback for assumptions written outside theorem-like environments.
HYPOTHESIS_LABEL_RE = r"^(?:(?:ass|asm|asmp|assum|assumption|cond|condition|hyp)[:\-_.][\w.:\-]+|[aA]\d+[a-z]?)$"

# Statement kinds checked for a hypothesis lead and for a display.
LEAD_KINDS = {"theorem", "proposition", "corollary", "lemma"}
DISPLAY_KINDS = {"theorem", "proposition"}

# The statement must OPEN with its hypotheses or its setting: the first words introduce one
# (case-insensitive), or the first clause (up to the first comma or colon) references a
# hypothesis label. "X holds under Assumption 1" opens with the conclusion and is flagged.
# "For", "in", "with", "on" and "as" also open conclusions ("With $95\\%$ probability", "In
# probability the model converges", "For the first time"), so each counts only in the forms listed
# here: before a quantifier, a choice of a quantity, a limit, or the noun of a setting that ends the
# phrase. The words were checked on the theorems, propositions, corollaries and lemmas of 29 papers
# accepted in 2026.
_S = r"(?:\s|~|\\[ ,])+"
_REF = r"\\(?:eqref|[cC]?ref|[cC]refrange|autoref|cite[a-z]*)(?![A-Za-z])"
_SETTING = (r"(?:models?|settings?|set-?\s?ups?|regimes?|frameworks?|situations?|scenarios?|cases?|problems?|designs?"
            r"|experiments?|trials?|class(?:es)?|contexts?|notations?|dimensions?|asymptotics)")
_CONDITION = r"(?:conditions?|assumptions?|definitions?|choices?|hypotheses|requirements?)"
_OBJECT = (r"(?:vectors?|matri(?:x|ces)|tensors?|arrays?|functions?|sequences?|series|sets?|subsets?|variables?"
           r"|distributions?|measures?|process(?:es)?|observations?|samples?|points?|values?|events?|graphs?|index|indices"
           r"|integers?|numbers?|constants?|pairs?|operators?|kernels?|densit(?:y|ies)|parameters?|weights?|scores?|estimators?"
           r"|estimands?|statistics?|tests?|norms?|polynomials?|intervals?|populations?|partitions?|trees?|networks?)")
# What may stand between the preposition and its noun: no determiner, no preposition and no word of
# probability, after which the noun would be the subject of the sentence.
_BETWEEN = (r"(?:(?!(?:the|an?|this|these|our|its|of|in|by|to|with|and|that|which|probability|confidence|expectation"
            r"|distribution|law|mean|variation|general|particular|fact|practice|principle|sake"
            r"|purposes?|reasons?|time(?!\s+(?:series|points?|steps?|horizon)\b))(?:\s|~))(?:[\w.-]+|(?:fixed|given),)" + _S + r")")
_ENDS = (r"(?=[\s~]*(?:[,:$(\d]|\\\(|" + _REF + r"|(?:of|with|where|when|as|in|on|from|for|above|below|described|defined|considered"
         r"|introduced|given|satisfying|whose|that|such|and|the|an?|we|it|there|this|these|every|each|any|no|both|all)\b))")
_LIMIT = r"\\(?:to|rightarrow|longrightarrow|downarrow|uparrow|nearrow|searrow)(?![A-Za-z])"
HYPOTHESIS_LEAD_RE = (
    r"(?i)^(?:(?:now|also|further|furthermore|additionally|moreover|next|again|then|finally)\b,?\s+)?"
    r"(?:we\s+(?:(?:also|further|now)\s+)?)?(?:(?:"
    r"under|suppose|supposing|assume|assuming|let|letting|if|given|grant|granting|granted|provided"
    r"|consider|considering|fix|fixing|define|denote|denoting|choose|take|write|when|whenever"
    r"|conditional(?:ly)?\s+on)\b(?!-)|set" + _S + r"(?:\$|\\\()|recall" + _S + r"(?:that\b|the\b|from\b|our\b|\$|\\)"
    r"|on" + _S + r"(?:the\s+(?:same\s+)?event\b|\$|\\\()"
    r"|for" + _S + r"(?!all\s+(?:practical|intents)\b)(?:(?:any|every|each|all|almost\s+(?:all|every)|both|some|two|three|given|fixed"
    r"|specified|arbitrary|general|generic|sufficiently|large|small)\b(?!\s+(?:reasons?|purposes?|time)\b)|\$|\\\("
    r"|(?:(?:the|an?|this|these)" + _S + r")?" + _BETWEEN + r"{0,6}?(?:" + _SETTING + r"|" + _OBJECT + r")\b" + _ENDS + r")"
    r"|in" + _S + r"(?!this\s+case\b)(?:addition" + _S + r"to" + _S + r"(?:the" + _S + r")?" + _BETWEEN + r"{0,2}?" + _CONDITION + r"\b"
    r"|(?:(?:the|an?|this|our|any|each|every|such)" + _S + r")?" + _BETWEEN + r"{0,3}?" + _SETTING + r"\b" + _ENDS + r")"
    r"|with" + _S + r"(?:(?!\$[^$]*(?-i:\\Pr|\\PP|\\prob|\\mathbb\s*\{?P|\bP)(?![a-z]))"
    r"\$[^$]*(?:[=<>]|\\(?:in|to|le|leq|ge|geq|ll|gg|asymp|sim|simeq|propto|subset|subseteq|equiv|coloneqq|rightarrow|downarrow"
    r"|uparrow)(?![A-Za-z]))[^$]*\$(?!" + _S + r"(?:probability|confidence|error|accuracy)\b)"
    r"|\$[^$]*\$" + _S + r"(?:as|defined|given|denoting|fixed|being|chosen|from|in)\b"
    r"|(?:(?:the|an?|this|these|our|any|each)" + _S + r")?" + _BETWEEN + r"{0,2}?(?:" + _CONDITION + r"|" + _SETTING + r")\b" + _ENDS + r")"
    r"|as" + _S + r"(?:both" + _S + r")?(?:\$[^$]*" + _LIMIT + r"[^$]*\$|(?:the" + _S + r")?(?:\$[^$]*\$|sample\s+size|dimension"
    r"|number\s+of\s+\w+)(?:" + _S + r"\$[^$]*\$)?(?:" + _S + r"and" + _S + r"(?:the" + _S + r")?(?:\$[^$]*\$|[a-z]+(?:\s+[a-z]+)?))?"
    + _S + r"(?:tends?|goe?s?|grows?|diverges?|approach(?:es)?|increases?\s+to)\b))")
# What may stand before the first words and is not the opening of the statement: spacing, font
# and colour commands, and a run-in title. A title is a noun group from the words below
# ("\\textbf{Upper bound.}", "\\emph{Rate of convergence:}", "\\textbf{Part (i).}"); any other
# text in bold is the opening itself, for it may be a sentence ("\\textbf{The bias disappears.}").
# An attribution or a title in parentheses, an item label and a citation used as a title are
# skipped in theory_polish_check._skip_lead.
_TITLE_MOD = (r"(?:asymptotic|upper|lower|uniform|pointwise|simultaneous|oracle|finite-sample|large-sample|local|global|strong|weak"
              r"|minimax|optimal|sharp|exact|approximate|main|limiting|joint|marginal|conditional|type|i|ii|error|false|discovery"
              r"|family-?wise|convergence|rate|support|selection|estimation|prediction|risk|first|second|third|general)")
_TITLE_HEAD = (r"(?:consistency|normality|convergence|distribution|expansion|representation|decomposition|characteri[sz]ation"
               r"|equivalence|existence|uniqueness|identification|identifiability|efficiency|robustness|optimality|validity"
               r"|coverage|power|size|bounds?|rates?|inequalit(?:y|ies)|risk|regret|bias|variance|errors?|control|recovery|sparsity"
               r"|stability|approximation|limits?|theorem|cases?|parts?|steps?|regime|setting|property|selection|estimation"
               r"|prediction)(?:\s+(?:\d+|\([a-z\d]+\)|[ivx]+))?")
_TITLE_GROUP = r"(?:(?:the|an?)\s+)?(?:" + _TITLE_MOD + r"\s+(?:and\s+)?)*" + _TITLE_HEAD
_TITLE = r"\s*" + _TITLE_GROUP + r"(?:\s+(?:of|for|in|and|under)\s+" + _TITLE_GROUP + r")*\s*"
LEAD_LAYOUT_RE = (
    r"[\s~{}]+|\\[\s,;:!/\\]"
    r"|\\(?:it|rm|sl|em|bf|sc|sf|tt|normalfont|itshape|slshape|upshape|scshape|bfseries|mdseries|rmfamily"
    r"|sffamily|noindent|leavevmode|indent|par|ignorespaces|smallskip|medskip|bigskip|quad|qquad|newline"
    r"|hfill|phantomsection|sloppy|small|normalsize)(?![A-Za-z@])"
    r"|\\(?:vspace|hspace|vskip|hskip|color|index)\*?\s*(?:\[[^\]]*\])?\{[^{}]*\}"
    r"|\\emergencystretch\s*=?\s*[\d.]+\s*[a-z]{2}"
    r"|\\(?:textbf|textit|emph|textsc|textsf|underline)\s*\{(?i:" + _TITLE + r")(?:[.:]\s*\}|\}\s*[.:])")
# A macro whose braces hold the text itself (\red{Assume that ...}, \textcolor{blue}{Let ...}).
LEAD_WRAPPER_RE = (r"\\textcolor\s*(?:\[[^\]]*\])?\{[^{}]*\}\s*\{"
                   r"|\\(?!(?:[A-Za-z]*cite|[A-Za-z]*ref|begin|end|item|label)[A-Za-z]*)[A-Za-z@]+\s*\{(?=\s*[A-Za-z(\\])")
LEAD_CITATION_RE = r"\\[cC]ite[A-Za-z]*\*?\s*(?:\[[^\]]*\]\s*){0,2}\{[^{}]*\}[\s.,:;}]*(?=[A-Z])"

# Display math inside a statement.
DISPLAY_RE = r"\\\[|\$\$|\\begin\{(?:equation|align|gather|multline|eqnarray|flalign|alignat)\*?\}"

# Lists inside a proof body.
LIST_RE = r"\\begin\{(?:itemize|enumerate|description)\}"

# A stage label with no semantic title: "Step 2." / \emph{Step 2} / \paragraph{Step 2.}
GENERIC_STEP_RE = (r"(?:\\(?:emph|textit|textbf|paragraph|subparagraph)\{\s*Step~?\s*\d+\s*[.:]?\s*\})"
                   r"|(?m:^\s*Step~?\s*\d+\s*[.:]\s*$)")

# A Location value that is a TeX label (checked for existence); anything else is free text.
LABEL_SHAPED_RE = r"^[A-Za-z][\w\-]*:[\w:\-.]+$"

# --- Concision and main-line rules (Codex threadId 01a23d3b-d98c-7971-9e79-6dfc36a13a87) ---
# A hedge phrase is "new" when its surrounding text (this many characters each side,
# whitespace-collapsed, lower-cased) does not occur anywhere in the before manuscript.
HEDGE_CONTEXT_CHARS = 25
# POLISH_MAP.json "replacements" may remove only auxiliary units, never a main result.
REPLACEABLE_KINDS = {"lemma", "proposition", "corollary", "claim", "fact", "property"}
REPLACEMENT_BY = ["label", "citation", "schema"]
# Lock purposes that may stand in for a removed re-proof.
REPLACEMENT_LOCK_PURPOSES = {"standard_tool", "load_bearing"}
# --- Replacement evidence (rules 1.3.0; Codex threadId 01a276d7-e820-7733-8f76-74a6920b7cfd) ---
# A "schema" replacement names one of the graduate-core citation-exempt schemas of
# proof-strategy.md ("Graduate-core citation-exempt schemas"); that file owns their scope and
# applicability limits, this constant only the accepted names. Matching is exact after
# normalization (case, accents, dashes, apostrophes, spaces): no substring or fuzzy match, so
# "Bernstein inequality for beta-mixing sequences" is not "Bernstein". "anchor" is the text the
# proof-strategy.md bullet contains (a test keeps the two in sync).
SCHEMA_WHITELIST = {
    "Borel-Cantelli": {"anchor": "Borel-Cantelli",
                       "aliases": ["Borel-Cantelli", "Borel-Cantelli lemma", "Borel-Cantelli lemmas"]},
    "Weak law of large numbers": {"anchor": "Weak law of large numbers",
                                  "aliases": ["weak law of large numbers", "WLLN"]},
    "Classical CLT": {"anchor": "classical CLT",
                      "aliases": ["classical CLT", "classical central limit theorem",
                                  "Lindeberg-Levy CLT", "Lindeberg-Levy central limit theorem"]},
    "Continuous mapping theorem": {"anchor": "Continuous mapping theorem",
                                   "aliases": ["continuous mapping theorem", "continuous mapping"]},
    "Slutsky": {"anchor": "Slutsky",
                "aliases": ["Slutsky", "Slutsky's theorem", "Slutsky's lemma"]},
    "Portmanteau": {"anchor": "Portmanteau",
                    "aliases": ["Portmanteau", "Portmanteau theorem", "Portmanteau lemma"]},
    "Delta method": {"anchor": "delta method",
                     "aliases": ["delta method", "finite-dimensional delta method"]},
    "Glivenko-Cantelli": {"anchor": "Glivenko-Cantelli",
                          "aliases": ["Glivenko-Cantelli theorem"]},
    "Hoeffding": {"anchor": "Hoeffding",
                  "aliases": ["Hoeffding", "Hoeffding's inequality", "Hoeffding inequality"]},
    "Bernstein": {"anchor": "Bernstein",
                  "aliases": ["Bernstein", "Bernstein's inequality", "Bernstein inequality"]},
    "Doob": {"anchor": "Doob's $L^p$ inequality",
             "aliases": ["Doob's inequality", "Doob's Lp inequality", "Doob's L^p inequality"]},
}
# The proof-package obligation behind a schema or citation replacement must keep the local
# derivation (stat-theory-polish: "the proof package keeps the derivation").
REPLACEMENT_RETAINED_STATE = "CLOSED-LOCAL"
# Citation commands that count as citing a lock row's bibkey in a consumer's proof. An explicit
# list: \nocite cites nothing in the argument, author- or year-only commands do not identify the
# result, and an unknown macro is left for a person to confirm (REVIEW).
CITE_COMMANDS = ["cite", "Cite", "citet", "Citet", "citep", "Citep", "citealt", "Citealt", "citealp",
                 "Citealp", "parencite", "Parencite", "textcite", "Textcite", "autocite", "Autocite",
                 "footcite", "smartcite", "Smartcite"]
CITE_CMD_RE = (r"\\(?:" + "|".join(CITE_COMMANDS) + r")\*?(?![A-Za-z])"
               r"(?:\s*\[[^\]]*\]){0,2}\s*\{([^}]*)\}")
# A schema name counts as invoked in a consumer only when what follows does not make it a different
# object ("Hoeffding decomposition" is not Hoeffding's inequality): the name must be followed by
# punctuation, the end of the text, or one of these words.
SCHEMA_FOLLOW_WORDS = ["inequality", "inequalities", "bound", "bounds", "theorem", "lemma", "lemmas",
                       "method", "and", "with", "to", "for", "gives", "yields", "implies", "applied",
                       "applies", "shows", "we", "the", "it", "on", "in"]
# A relocation must point at a restatement of the same claim.
RELOCATION_MIN_SIMILARITY = 0.85

# --- Draft mode and shared writing rules (Codex threadId 01a23d73-1cdb-7ee2-b424-45c209b894ef) ---
# Proof opening that announces a plan instead of making the first move (CANDIDATE).
# "It suffices to ..." and "We first outline the construction ..." are not flagged.
ROADMAP_OPENER_RE = (r"(?i)^\s*(?:the\s+proof\s+(?:proceeds\s+in|is\s+divided\s+into|consists\s+of)\b"
                     r"|we\s+(?:first\s+)?(?:outline|sketch)\s+the\s+(?:proof|argument|main\s+idea)\b"
                     r"|we\s+proceed\s+in\s+(?:two|three|four|five|six|several|\d+)\s+steps\b)")
# Proof closing that recaps instead of ending at the target display (CANDIDATE).
RECAP_CLOSE_RE = r"(?i)^\s*(?:in\s+summary|to\s+summari[sz]e|summari[sz]ing)\b"
# A main-text sentence is a global pointer for a zone when it names the zone and speaks of
# the proofs as a whole ("All proofs are in the Appendix"); a sentence that gives a section
# number or a \ref to a zone section is a specific pointer instead. A sentence that names the
# zone, says "proof" and \refs main results points at those results' proofs only.
# Matched case-insensitively. The proofs words and the zone word must share a clause.
ZONE_WORDS = {"appendix": r"\b(?:appendix|appendices)\b",
              "supplement": r"\b(?:supplement|supplementary|supplemental)\b"}
GLOBAL_POINTER_RE = r"\b(?:proofs|proved|proven|technical\s+(?:details|lemmas|results|arguments))\b"
PROOF_WORD_RE = r"(?i)\b(?:proofs?|proved|proven)\b"
# A printed number after a zone or section word: "Appendix B", "Section S.2", "Sec. S2", "§S.3".
SPECIFIC_LOCATOR_RE = (r"(?i)(?:\b(?:Appendix|Appendices|Supplement(?:a(?:ry|l)\s+(?:Material|Section))?|Section|Sections)"
                       r"|\bSec\.|§)[\s~]*(?:[A-Z](?:\.?\d+)*|S[.\-]?\d+(?:\.\d+)*|\d+(?:\.\d+)*)\b")
# Generic words that introduce a printed section number. Zone words ("Appendix B",
# "Supplement S.3") are matched separately, against the zone they name.
SECTION_WORDS = r"(?:\b(?:Section|Sections)\b|\bSec\.|§)"
# Words that, with a printed number, name a result of a given kind ("Lemma S.4" names a lemma only).
RESULT_KIND_WORDS = {"theorem": "Theorems?", "lemma": "Lemmas?", "proposition": "Propositions?",
                     "corollary": "Corollar(?:y|ies)", "condition": "Conditions?", "claim": "Claims?",
                     "fact": "Facts?", "property": "Propert(?:y|ies)", "remark": "Remarks?",
                     "assumption": "Assumptions?", "definition": "Definitions?", "example": "Examples?"}
# A negated clause ("The Supplement contains no proofs") is not a pointer.
NEGATION_RE = r"(?i)\b(?:no|not|none|neither|nor|without)\b|n't\b"
# A proof titled as a sketch or outline does not count as a proof (tex_theorems.SKETCH_TITLE_RE).
# An explicit zone locator in a per-result pointer: it must resolve to a section holding the proof.
ZONE_LOCATOR_RE = {
    "appendix": r"(?i)\b(?:Appendix|Appendices)[\s~]*(?:[A-Z](?:\.?\d+)*|\d+(?:\.\d+)*)\b",
    "supplement": (r"(?i)\bSupplement(?:a(?:ry|l)\s+(?:Material|Section))?[\s~]*(?:S[.\-]?\d+(?:\.\d+)*|[A-Z]"
                   r"(?:\.?\d+)*|\d+(?:\.\d+)*)\b|(?:\b(?:Section|Sections)|\bSec\.|§)[\s~]*S[.\-]?\d+(?:\.\d+)*\b"),
}
# A generic numeric locator ("Section 3") whose clause ties it to a zone: "Section 3 of the
# Supplement", "Section 3 in the Appendix". {num} and {zone} are filled in by the checker.
GENERIC_ZONE_LOCATOR = r"(?i)(?:\b(?:Section|Sections)|\bSec\.|§)[\s~]*{num}\s+(?:of|in)\s+(?:the\s+)?(?:{zone})"
# Earlier items of a printed list before the number being looked up: "Theorems 1 and 2",
# "Lemmas S.2, S.3 and S.4", "Appendices~\ref{a} and~\ref{b}".
NUMBER_LIST_PREFIX = (r"(?:(?:\\ref\{[^}]*\}|S?[.\-]?\d+(?:\.\d+)*|[A-Z](?:\.?\d+)*)"
                      r"[\s~]*(?:,\s*and|,|and|&)[\s~]*)*")
# A printed range between two list items: "Theorems 1--3", "Lemmas~\ref{a}--\ref{c}", "Lemmas S.2 to S.4".
RANGE_ITEM = r"(\\ref\{[^}]*\}|[A-Z]?[.\-]?\d+(?:\.\d+)*)"
RANGE_RE = RANGE_ITEM + r"[\s~]*(?:--|–|—|-|\bto\b|\bthrough\b)[\s~]*" + RANGE_ITEM
# POLISH_MAP.json keys; each value is an object.
MAP_KEYS = {"renames", "relocations", "replacements", "cuts", "splits", "folds", "unrestated"}
# The words that mark a textual pointer from a separate supplement as one into the main paper.
MAIN_PAPER_RE = r"(?i:(?:of|in|from)\s+the\s+(?:main\s+)?(?:paper|text|article|manuscript)\b)"
