# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.


"""Renders a run folder as one self-contained HTML page, report.html.

The page is built from the run folder's files -- the research plan, the ranked
idea list, the report, the knowledge base and the idea reports, and from
`.metadata.json` the run's state and, for a goal started elsewhere, the goal's
own text -- with no API calls or separate prose. It is laid out like the
Co-Scientist web
app: a run header, tabs for the ideas, the knowledge base, the summary and the
run specification, and one view per idea. Views switch with CSS `:target`, so
the page needs no script. Markdown is converted by a small, escaping converter
(headings, paragraphs, lists, tables, quotes, code, emphasis, links and
images), so no script or remote resource ends up in the page. The run's full
research report, a page the service rendered, stays a file of its own that the
page links to. Standard library only.
"""

import csv
import errno
import html
import io
import json
import os
import re
import stat
import tempfile
import time
from typing import Any
import urllib.parse

TEMPLATE = os.path.join(os.path.dirname(__file__), "templates", "report.html")
# The page's name in the run folder.
PAGE = "report.html"
# The run's full research report as the service rendered it, which the page
# links to when the run folder holds it.
RESEARCH_REPORT = "research-report.html"

# Sections in the order `render_run` reports them: (anchor, heading, file).
SECTIONS = (
    ("plan", "Run Specification", "research-plan.md"),
    ("ideas", "Ideas", "ideas.csv"),
    ("report", "Summary", "summary.md"),
    ("knowledge", "Knowledge Base", "knowledge.md"),
    ("idea-reports", "Idea reports", None),
)
# The tabs, in the web app's order.
TABS = ("ideas", "knowledge", "report", "plan")
# The idea folders ideas.csv's `bucket` names, as the web app labels them.
BUCKETS = (
    ("high-potential", "High Potential"),
    ("non-viable", "Non Viable"),
    ("unscored", "No Verdict Yet"),
)

_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_ULIST_RE = re.compile(r"^(\s*)[-*+]\s+(.*)$")
_OLIST_RE = re.compile(r"^(\s*)(\d{1,9})[.)]\s+(.*)$")
_RULE_RE = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")
# Link text may hold brackets two levels deep, as titles with formulas do
# (`Na[sub 2/3][Ni[sub 1/3]Mn[sub 2/3]]O[sub 2]`).
_LINK_RE = re.compile(
    r"\[((?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])+)\]\(([^)\s]+)\)"
)
# A reference number has no leading zero, so `[001]` (a crystal direction) is
# never one.
_CITE_RE = re.compile(r"\[([1-9]\d{0,3})\](?!\()")
_REF_LINE_RE = re.compile(r"^\[([1-9]\d{0,3})\]\s")
_CITE_LINK_RE = re.compile(r'<a class="cite" href="#([^"]+)">(\[\d+\])</a>')
_ID_RE = re.compile(r' id="([^"]+)"')
# Character references with their semicolon; without one, `&para` in a URL's
# query would be read as one.
_ENTITY_RE = re.compile(
    r"&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});"
)
_CODE_RE = re.compile(r"`([^`]+)`")
_CODE_OR_ESCAPED_TICK_RE = re.compile(r"((?:\\\\)*)\\`|((?:\\\\)*)`([^`]+)`")
_MD_ESCAPE_HELD_RE = re.compile(r"\\(&lt;|&gt;|[\\!\[\]`*])")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_ITALIC_RE = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])")
_TAG_RE = re.compile(r"<[^>]*>")
# Stands for HTML already emitted, so later substitutions cannot reach into it.
_HELD_RE = re.compile("\x00(\\d+)\x00")
_FACT_RE = re.compile(r"^\*\*([^*]{1,40}):\*\*\s*(.*?)\s*$")
_SOURCES_RE = re.compile(
    r"^\*\*Sources cited:\*\*\s*(\d+)(?:\s*\((\d+)\s+in knowledge base\))?",
    re.M,
)
_ABANDONED_RE = re.compile(r"\b(\d+) abandoned ideas? (?:are|is) not listed")
# The `#` lines of ideas.csv the Ideas tab shows. The others (the header and
# the notes on parents and untitled ideas) are instructions to the agent that
# reads the file, and stay off the page.
_PAGE_NOTE_RES = (
    re.compile(r"^\d+ abandoned ideas? (?:are|is) not listed"),
    re.compile(r"^Abandoned because:"),
    re.compile(r"^\d+ ideas could not be read in full"),
)


# Inline math as the engine writes it: `$...$` whose content starts and ends
# with no space and is not followed by a digit, so a price ("$5 to $10",
# "$5-$10") is left alone. The content may hold `\$`, and cannot end in a
# character a formula does not end in, so in "costs $5 ($k=2$ kits)" the
# formula is `$k=2$`, not `$5 ($`. Neither reaches into a held fragment
# (`\x00n\x00`).
_MATH_RE = re.compile(
    r"(?<![\\$\w])\$(?=[^\s$\x00])"
    r"((?:[^$\\\n\x00]|\\[^\n\x00])*?"
    r"(?:[^\s$\\\x00(\[{/,;:\"_^–]|\\[^\s\x00]))"
    r"\$(?![\d$])"
)
# Display math written on one line, with or without spaces inside the `$$`;
# as above, a closing `$$` followed by a digit is a price ("$$5 to $$10").
_DISPLAY_MATH_RE = re.compile(
    r"\$\$[ \t]*([^$\s\x00](?:[^$\n\x00]*?[^\s$\x00])?)[ \t]*\$\$(?![\d$])"
)
_MATH_TOKEN_RE = re.compile(r"\\[A-Za-z]+|\\.|.", re.S)
# Commands written as one character, in math and in \text.
_MATH_SYMBOLS = {
    **{
        name: chr(code)
        for name, code in (
            ("alpha", 0x3B1),
            ("beta", 0x3B2),
            ("gamma", 0x3B3),
            ("delta", 0x3B4),
            ("epsilon", 0x3F5),
            ("varepsilon", 0x3B5),
            ("zeta", 0x3B6),
            ("eta", 0x3B7),
            ("theta", 0x3B8),
            ("vartheta", 0x3D1),
            ("iota", 0x3B9),
            ("kappa", 0x3BA),
            ("lambda", 0x3BB),
            ("mu", 0x3BC),
            ("nu", 0x3BD),
            ("xi", 0x3BE),
            ("pi", 0x3C0),
            ("rho", 0x3C1),
            ("varrho", 0x3F1),
            ("sigma", 0x3C3),
            ("varsigma", 0x3C2),
            ("tau", 0x3C4),
            ("upsilon", 0x3C5),
            ("phi", 0x3D5),
            ("varphi", 0x3C6),
            ("chi", 0x3C7),
            ("psi", 0x3C8),
            ("omega", 0x3C9),
            ("Gamma", 0x393),
            ("Delta", 0x394),
            ("Theta", 0x398),
            ("Lambda", 0x39B),
            ("Xi", 0x39E),
            ("Pi", 0x3A0),
            ("Sigma", 0x3A3),
            ("Upsilon", 0x3A5),
            ("Phi", 0x3A6),
            ("Psi", 0x3A8),
            ("Omega", 0x3A9),
        )
    },
    "le": "≤",
    "leq": "≤",
    "ge": "≥",
    "geq": "≥",
    "ne": "≠",
    "neq": "≠",
    "approx": "≈",
    "sim": "∼",
    "simeq": "≃",
    "equiv": "≡",
    "propto": "∝",
    "ll": "≪",
    "gg": "≫",
    "in": "∈",
    "notin": "∉",
    "subset": "⊂",
    "subseteq": "⊆",
    "cup": "∪",
    "cap": "∩",
    "pm": "±",
    "mp": "∓",
    "times": "×",
    "cdot": "·",
    "div": "÷",
    "circ": "∘",
    "ast": "∗",
    "to": "→",
    "rightarrow": "→",
    "leftarrow": "←",
    "leftrightarrow": "↔",
    "Rightarrow": "⇒",
    "Leftrightarrow": "⇔",
    "mapsto": "↦",
    "uparrow": "↑",
    "downarrow": "↓",
    "infty": "∞",
    "partial": "∂",
    "nabla": "∇",
    "emptyset": "∅",
    "varnothing": "∅",
    "forall": "∀",
    "exists": "∃",
    "neg": "¬",
    "land": "∧",
    "lor": "∨",
    "ell": "ℓ",
    "hbar": "ℏ",
    "prime": "′",
    "dots": "…",
    "ldots": "…",
    "cdots": "⋯",
    "angle": "∠",
    "perp": "⊥",
    "parallel": "∥",
    "mid": "|",
    "top": "⊤",
    "bot": "⊥",
    "odot": "⊙",
    "oplus": "⊕",
    "otimes": "⊗",
    "AA": "Å",
    "degree": "°",
    "langle": "⟨",
    "rangle": "⟩",
    "vert": "|",
    "Vert": "‖",
    "lbrace": "{",
    "rbrace": "}",
    "%": "%",
    "{": "{",
    "}": "}",
    "|": "‖",
    "#": "#",
    "&": "&",
    "_": "_",
    "$": "$",
    ",": " ",
    ";": " ",
    ":": " ",
    " ": " ",
    "!": "",
    "quad": " ",
    "qquad": "  ",
}
# Written upright, as LaTeX sets them.
_MATH_FUNCTIONS = frozenset(
    "log ln exp max min sin cos tan sinh cosh tanh arg det lim".split()
)
# Their argument is upright text.
_MATH_TEXT = frozenset(("text", "mathrm", "textrm"))


class _NotConvertibleError(Exception):
  """A formula holds a part the converter does not know."""


def _letter_like(token):
  """Whether a formula token is set as a letter: a Latin or Greek letter."""
  if token.startswith("\\"):
    name = token[1:]
    return name in _MATH_SYMBOLS and _MATH_SYMBOLS[name].isalpha()
  return token.isascii() and token.isalpha()


def _math_html(source):
  r"""Returns a formula as HTML, or None if any part of it is unknown.

  It converts symbols and Greek letters to characters, `^` and `_` to
  superscript and subscript, and `\text{...}` to upright text; a fraction,
  root, sum, accent or font command makes the whole formula unconvertible.

  Args:
    source: the formula, without its `$` signs.
  """
  # A tab or other control character is a damaged source (a JSON `\t` read
  # as a tab where `\text` was meant), not a space.
  if any(c < " " for c in source):
    return None
  tokens = _MATH_TOKEN_RE.findall(source)
  pos = 0

  def group():
    nonlocal pos
    if pos >= len(tokens) or tokens[pos] != "{":
      raise _NotConvertibleError
    pos += 1
    out = sequence(closing="}")
    pos += 1
    return out

  def text_group():
    nonlocal pos
    if pos >= len(tokens) or tokens[pos] != "{":
      raise _NotConvertibleError
    pos += 1
    out = []
    while pos < len(tokens) and tokens[pos] != "}":
      t = tokens[pos]
      pos += 1
      if t.startswith("\\"):
        if t[1:] not in _MATH_SYMBOLS:
          raise _NotConvertibleError
        out.append(_MATH_SYMBOLS[t[1:]])
      elif t in "{$^_":
        raise _NotConvertibleError
      else:
        out.append(t)
    if pos >= len(tokens):
      raise _NotConvertibleError
    pos += 1
    text = "".join(out).replace("---", "—").replace("--", "–")
    return html.escape(text)

  def script():
    # The argument of ^ or _: a group, or one token. Spaces before it do not
    # count, as in LaTeX.
    nonlocal pos
    while pos < len(tokens) and tokens[pos].isspace():
      pos += 1
    if pos >= len(tokens):
      raise _NotConvertibleError
    if tokens[pos] == "{":
      return group()
    return atom()

  def atom():
    nonlocal pos
    t = tokens[pos]
    pos += 1
    if t.startswith("\\") and len(t) > 1:
      name = t[1:]
      if name in _MATH_TEXT:
        return text_group()
      if name in _MATH_FUNCTIONS:
        # LaTeX spaces a function name from a letter or symbol after it.
        after = tokens[pos] if pos < len(tokens) else ""
        spaced = after.isalnum() or (after.startswith("\\") and len(after) > 2)
        return name + (" " if spaced else "")
      if name in _MATH_SYMBOLS:
        return html.escape(_MATH_SYMBOLS[name])
      raise _NotConvertibleError
    if t in "{}^_\\":
      raise _NotConvertibleError
    if t.isascii() and t.isalpha():
      return f"<i>{t}</i>"
    if t == "-":
      return "−"
    if t == "'":
      return "′"
    if t == "~":
      return "\xa0"
    return html.escape(t)

  def sequence(closing=None):
    nonlocal pos
    out = []
    while pos < len(tokens):
      t = tokens[pos]
      if t == closing:
        return "".join(out)
      if t == "}":
        raise _NotConvertibleError
      if t in "^_":
        pos += 1
        arg = script()
        if not out:
          raise _NotConvertibleError
        if t == "^" and arg == "∘":
          out.append("°")
        else:
          tag = "sup" if t == "^" else "sub"
          out.append(f"<{tag}>{arg}</{tag}>")
      elif t == "{":
        out.append(group())
      elif t.isspace():
        # Math ignores spaces; keep the writer's spaces around operators and
        # numbers, but not between two letters (`\Delta G` is ΔG).
        pos += 1
        before = tokens[pos - 2] if pos >= 2 else ""
        after = tokens[pos] if pos < len(tokens) else ""
        if not (_letter_like(before) and _letter_like(after)):
          out.append(" ")
      else:
        if (
            tokens[pos][1:] in _MATH_FUNCTIONS
            and out
            and out[-1].endswith("</i>")
        ):
          out.append(" ")
        out.append(atom())
    if closing:
      raise _NotConvertibleError
    return "".join(out)

  try:
    out = sequence()
  except (_NotConvertibleError, RecursionError):
    # RecursionError: braces nested too deep to convert.
    return None
  return out.replace("</i><i>", "")


# MathML, for the formulas `_math_html` cannot write as text. It is written
# from fixed elements and attributes only; the formula's text is escaped.
_MATHML_SYMBOLS = {
    **_MATH_SYMBOLS,
    "cdot": "⋅",
    "mid": "∣",
    "implies": "⟹",
    "iff": "⟺",
    "impliedby": "⟸",
    "setminus": "∖",
    "leqslant": "⩽",
    "geqslant": "⩾",
    "lesssim": "≲",
    "gtrsim": "≳",
    "star": "⋆",
    "bullet": "∙",
    "dagger": "†",
    "aleph": "ℵ",
    "colon": ":",
    "vdots": "⋮",
    "ddots": "⋱",
    "supset": "⊃",
    "supseteq": "⊇",
    "wedge": "∧",
    "vee": "∨",
    "longrightarrow": "⟶",
    "Longrightarrow": "⟹",
    "Leftarrow": "⇐",
    "triangleq": "≜",
    "coloneqq": "≔",
}
# Symbols set as letters (upright, as LaTeX sets them), not as operators.
_MATHML_ORD = frozenset(
    "infty partial nabla emptyset varnothing ell hbar forall exists neg angle"
    " top bot AA degree aleph prime % # & _ $".split()
)
# Spacing commands, as widths.
_MATHML_SPACES = {
    ",": "0.167em",
    ":": "0.222em",
    ";": "0.278em",
    " ": "0.333em",
    "quad": "1em",
    "qquad": "2em",
}
# Large operators: their limits go under and over in a display formula.
_MATHML_LARGE = {
    "sum": "∑",
    "prod": "∏",
    "coprod": "∐",
    "bigcup": "⋃",
    "bigcap": "⋂",
}
# Integrals: their limits are always scripts.
_MATHML_INTEGRALS = {"int": "∫", "iint": "∬", "iiint": "∭", "oint": "∮"}
# Function names whose subscript goes under them in a display formula.
_MATHML_LIMIT_FUNCTIONS = frozenset("max min lim sup inf det gcd Pr".split())
_MATHML_FUNCTIONS = (
    _MATH_FUNCTIONS
    | _MATHML_LIMIT_FUNCTIONS
    | frozenset("arcsin arccos arctan sec csc cot coth deg dim ker".split())
)
# Accents: the mark, and whether it stretches over its base.
_MATHML_ACCENTS = {
    "hat": ("^", False),
    "widehat": ("^", True),
    "check": ("ˇ", False),
    "tilde": ("~", False),
    "widetilde": ("~", True),
    "bar": ("¯", False),
    "overline": ("‾", True),
    "vec": ("→", False),
    "dot": ("˙", False),
    "ddot": ("¨", False),
    "breve": ("˘", False),
}
# Delimiters after \left, \right and \big, and what they are drawn as.
_MATHML_DELIMITERS = {
    "(": "(",
    ")": ")",
    "[": "[",
    "]": "]",
    "|": "|",
    "/": "/",
    "\\{": "{",
    "\\}": "}",
    "\\lbrace": "{",
    "\\rbrace": "}",
    "\\|": "‖",
    "\\vert": "|",
    "\\Vert": "‖",
    "\\lvert": "|",
    "\\rvert": "|",
    "\\lVert": "‖",
    "\\rVert": "‖",
    "\\langle": "⟨",
    "\\rangle": "⟩",
    "\\lfloor": "⌊",
    "\\rfloor": "⌋",
    "\\lceil": "⌈",
    "\\rceil": "⌉",
}
_MATHML_OPENING = frozenset("( [ { ⟨ ⌊ ⌈".split())
_MATHML_CLOSING = frozenset(") ] } ⟩ ⌋ ⌉".split())
# \big and its larger sizes, with an optional l, r or m.
_MATHML_BIG_RE = re.compile(r"\\(big|Big|bigg|Bigg)[lrm]?")
_MATHML_BIG = {
    "big": "1.2em",
    "Big": "1.623em",
    "bigg": "2.047em",
    "Bigg": "2.47em",
}
# \not before a relation.
_MATHML_NOT = {
    "=": "≠",
    "<": "≮",
    ">": "≯",
    "\\equiv": "≢",
    "\\in": "∉",
    "\\sim": "≁",
    "\\approx": "≉",
    "\\subset": "⊄",
    "\\subseteq": "⊈",
    "\\le": "≰",
    "\\leq": "≰",
    "\\ge": "≱",
    "\\geq": "≱",
    "\\mid": "∤",
    "\\parallel": "∦",
}
_MATHML_THIN = '<mspace width="0.167em"></mspace>'
# A lowercase word between spaces, outside a text command: prose, as when a
# price is read as the start of a formula ("$5 or \frac{1}{2}$"), which MathML
# would set as a product of letters.
_MATHML_PROSE_RE = re.compile(r"(?:^|(?<=\s))[a-z]{2,}(?=\s|$)")
_MATHML_TEXT_GROUP_RE = re.compile(
    r"\\(?:text|textrm|mbox|mathrm|operatorname)\s*\{[^{}]*\}"
)
# A MathML formula, for the plain text of an image's alt text or a heading:
# its source, which the annotation holds.
_MATHML_RE = re.compile(
    r"<math\b[^>]*>.*?<annotation"
    r' encoding="application/x-tex">([^<]*)</annotation></semantics></math>',
    re.S,
)


def _styled(c, font):
  """A letter or digit in a font command's alphabet, or None."""
  offsets = {
      # (capitals, small letters, digits) in Mathematical Alphanumeric Symbols.
      "mathbf": (0x1D400, 0x1D41A, 0x1D7CE),
      "boldsymbol": (0x1D468, 0x1D482, 0x1D7CE),
      "mathcal": (0x1D49C, None, None),
      "mathscr": (0x1D49C, None, None),
      "mathbb": (0x1D538, None, 0x1D7D8),
  }[font]
  # Letters Unicode encoded before the block, which it leaves out.
  earlier = {
      "mathcal": dict(zip("BEFHILMR", "ℬℰℱℋℐℒℳℛ")),
      "mathscr": dict(zip("BEFHILMR", "ℬℰℱℋℐℒℳℛ")),
      "mathbb": dict(zip("CHNPQRZ", "ℂℍℕℙℚℝℤ")),
  }.get(font, {})
  if c in earlier:
    return earlier[c]
  # Bold Greek: capitals, small letters, then the variant forms.
  greek = {"mathbf": 0x1D6A8, "boldsymbol": 0x1D71C}.get(font)
  if greek is not None:
    if "Α" <= c <= "Ω" and c != "\u03a2":
      return chr(greek + ord(c) - ord("Α"))
    variants = "∂ϵϑϰϕϱϖ"
    if font == "mathbf" and ("α" <= c <= "ω" or c in variants):
      # \mathbf leaves small Greek letters as they are; \boldsymbol does not.
      return c
    if "α" <= c <= "ω":
      return chr(greek + 26 + ord(c) - ord("α"))
    if c in variants:
      return chr(greek + 51 + variants.index(c))
  for first, start in zip(("A", "a", "0"), offsets):
    size = 10 if first == "0" else 26
    if start is not None and c.isascii() and 0 <= ord(c) - ord(first) < size:
      return chr(start + ord(c) - ord(first))
  return None


def _mathml(source, display=False):
  r"""Returns a formula as a MathML element, or None if any part is unknown.

  It covers what `_math_html` does not: fractions, roots, binomials, sums,
  products and integrals with limits, accents, the font commands \mathbf,
  \boldsymbol, \mathcal, \mathscr and \mathbb, \left and \right, \big,
  \operatorname and spacing. Any other command, an environment, or an
  unbalanced brace makes the whole formula unconvertible. The element keeps
  the source, escaped, as its annotation.

  Args:
    source: the formula, without its `$` signs.
    display: whether it is a display formula (`$$...$$`).
  """
  if any(c < " " for c in source):
    return None
  if _MATHML_PROSE_RE.search(_MATHML_TEXT_GROUP_RE.sub(" ", source)):
    return None
  tokens = _MATH_TOKEN_RE.findall(source)
  pos = 0
  esc = html.escape

  def skip():
    nonlocal pos
    while pos < len(tokens) and tokens[pos].isspace():
      pos += 1

  def take():
    """The next token that is not a space."""
    nonlocal pos
    skip()
    if pos >= len(tokens):
      raise _NotConvertibleError
    pos += 1
    return tokens[pos - 1]

  def row(nodes):
    out = []
    for i, (kind, xml) in enumerate(nodes):
      # LaTeX spaces a function name from what it applies to, and from a
      # symbol before it.
      before = nodes[i - 1][0] if i else ""
      if (
          before in ("func", "limit")
          and kind in ("ord", "func", "limit", "large")
      ) or (before in ("ord", "close") and kind in ("func", "limit")):
        out.append(_MATHML_THIN)
      out.append(xml)
    return "<mrow>" + "".join(out) + "</mrow>"

  def arg():
    """The argument of a command or script: a group, or one token."""
    nonlocal pos
    skip()
    if pos < len(tokens) and tokens[pos] == "{":
      pos += 1
      nodes = sequence("}")
      pos += 1
      if not nodes:
        raise _NotConvertibleError
      return row(nodes)
    if pos >= len(tokens) or tokens[pos] in ("}", "^", "_", "[", "]", "'"):
      raise _NotConvertibleError
    # One token: `\frac12` is 1 over 2. A command that takes arguments is not
    # one token.
    name = tokens[pos][1:] if tokens[pos].startswith("\\") else None
    if name is not None and not (
        name in _MATHML_SYMBOLS
        or name in _MATHML_FUNCTIONS
        or name in _MATHML_LARGE
        or name in _MATHML_INTEGRALS
    ):
      raise _NotConvertibleError
    kind, xml = atom(single=True)
    if kind == "space":
      raise _NotConvertibleError
    return xml

  def text_arg():
    r"""The upright text of a \text group, escaped."""
    nonlocal pos
    if take() != "{":
      raise _NotConvertibleError
    out = []
    while True:
      if pos >= len(tokens):
        raise _NotConvertibleError
      t = tokens[pos]
      pos += 1
      if t == "}":
        break
      if t.startswith("\\"):
        if t[1:] not in _MATH_SYMBOLS:
          raise _NotConvertibleError
        out.append(_MATH_SYMBOLS[t[1:]])
      elif t in "{$^_":
        raise _NotConvertibleError
      else:
        out.append(t)
    text = "".join(out).replace("---", "—").replace("--", "–")
    # Kept as written: MathML would drop spaces at the ends.
    return esc(text.replace(" ", "\xa0"))

  def font_arg(font):
    nonlocal pos
    skip()
    if pos < len(tokens) and tokens[pos] == "{":
      pos += 1
      chars = []
      while take() != "}":
        chars.append(tokens[pos - 1])
    else:
      chars = [take()]
    chars = [
        _MATH_SYMBOLS.get(c[1:], "") if c.startswith("\\") else c for c in chars
    ]
    styled = [_styled(c, font) if len(c) == 1 else None for c in chars]
    if not styled or None in styled:
      raise _NotConvertibleError
    out = "".join(f"<mi>{c}</mi>" for c in styled)
    return out if len(styled) == 1 else f"<mrow>{out}</mrow>"

  def delimiter(t, size=None):
    if t not in _MATHML_DELIMITERS:
      raise _NotConvertibleError
    c = _MATHML_DELIMITERS[t]
    kind = "ord"
    if c in _MATHML_OPENING:
      kind = "open"
    elif c in _MATHML_CLOSING:
      kind = "close"
    if size is None:
      # A bar is a letter-like symbol in LaTeX, not a spaced operator.
      space = ' lspace="0" rspace="0"' if kind == "ord" else ""
      return kind, f'<mo stretchy="false"{space}>{esc(c)}</mo>'
    return kind, (
        f'<mo stretchy="true" symmetric="true" minsize="{size}"'
        f' maxsize="{size}">{esc(c)}</mo>'
    )

  def command(name):
    nonlocal pos
    if name in ("text", "textrm", "mbox"):
      return "ord", f"<mtext>{text_arg()}</mtext>"
    if name in ("mathrm", "operatorname"):
      text = text_arg()
      # Letters and digits only: LaTeX sets anything else in them as math.
      if not (text.isascii() and text.isalnum()):
        raise _NotConvertibleError
      kind = "func" if name == "operatorname" else "ord"
      if len(text) == 1:
        return kind, f'<mi mathvariant="normal">{text}</mi>'
      return kind, f"<mi>{text}</mi>"
    if name in ("mathbf", "boldsymbol", "mathcal", "mathscr", "mathbb"):
      return "ord", font_arg(name)
    if name in _MATHML_ACCENTS:
      mark, wide = _MATHML_ACCENTS[name]
      base = arg()
      stretchy = "true" if wide else "false"
      return "ord", (
          f'<mover accent="true">{base}'
          f'<mo stretchy="{stretchy}">{esc(mark)}</mo></mover>'
      )
    style = {"d": ' displaystyle="true"', "t": ' displaystyle="false"'}
    if name in ("frac", "dfrac", "tfrac"):
      frac = f"<mfrac>{arg()}{arg()}</mfrac>"
      if name != "frac":
        frac = f"<mstyle{style[name[0]]}>{frac}</mstyle>"
      return "ord", frac
    if name in ("binom", "dbinom", "tbinom"):
      binom = (
          '<mrow><mo>(</mo><mfrac linethickness="0">'
          f"{arg()}{arg()}</mfrac><mo>)</mo></mrow>"
      )
      if name != "binom":
        binom = f"<mstyle{style[name[0]]}>{binom}</mstyle>"
      return "ord", binom
    if name == "sqrt":
      skip()
      if pos < len(tokens) and tokens[pos] == "[":
        pos += 1
        index = sequence("]")
        pos += 1
        if not index:
          raise _NotConvertibleError
        index = row(index)
        return "ord", f"<mroot>{arg()}{index}</mroot>"
      return "ord", f"<msqrt>{arg()}</msqrt>"
    if name == "left":
      opening = take()
      inner = sequence("\\right")
      pos += 1
      closing = take()
      out = []
      for t in (opening, closing):
        if t != ".":
          c = delimiter(t)[1].replace('"false"', '"true"')
          out.append(c)
        else:
          out.append("")
      return "ord", f"<mrow>{out[0]}{inner}{out[1]}</mrow>"
    big = _MATHML_BIG_RE.fullmatch("\\" + name)
    if big:
      return delimiter(take(), _MATHML_BIG[big.group(1)])
    if name == "not":
      t = take()
      if t not in _MATHML_NOT:
        raise _NotConvertibleError
      return "op", f"<mo>{_MATHML_NOT[t]}</mo>"
    if name == "pmod":
      return "ord", (
          '<mrow><mspace width="0.444em"></mspace><mo stretchy="false">(</mo>'
          f'<mi>mod</mi>{_MATHML_THIN}{arg()}<mo stretchy="false">)</mo></mrow>'
      )
    if name in _MATHML_LARGE:
      return "large", f"<mo>{_MATHML_LARGE[name]}</mo>"
    if name in _MATHML_INTEGRALS:
      return "int", f"<mo>{_MATHML_INTEGRALS[name]}</mo>"
    if name in _MATHML_LIMIT_FUNCTIONS:
      return "limit", (
          f'<mo lspace="0" rspace="0" movablelimits="true">{name}</mo>'
      )
    if name in _MATHML_FUNCTIONS:
      return "func", f"<mi>{name}</mi>"
    if name in _MATHML_SPACES:
      return "space", f'<mspace width="{_MATHML_SPACES[name]}"></mspace>'
    if name == "!":
      return "space", ""
    if "\\" + name in _MATHML_DELIMITERS:
      return delimiter("\\" + name)
    if name in _MATHML_SYMBOLS:
      c = _MATHML_SYMBOLS[name]
      if "\u0391" <= c <= "\u03a9":
        # Capital Greek letters are upright.
        return "ord", f'<mi mathvariant="normal">{c}</mi>'
      if c.isalpha() or name in _MATHML_ORD:
        return "ord", f"<mi>{esc(c)}</mi>"
      return "op", f"<mo>{esc(c)}</mo>"
    raise _NotConvertibleError

  def atom(single=False):
    nonlocal pos
    t = tokens[pos]
    pos += 1
    if t.startswith("\\") and len(t) > 1:
      return command(t[1:])
    if t in "0123456789":
      while (
          not single
          and pos < len(tokens)
          and (
              tokens[pos] in "0123456789"
              or tokens[pos] == "."
              and pos + 1 < len(tokens)
              and tokens[pos + 1] in "0123456789"
          )
      ):
        t += tokens[pos]
        pos += 1
      return "ord", f"<mn>{t}</mn>"
    if t.isalpha():
      return "ord", f"<mi>{esc(t)}</mi>"
    if t in "()[]|/":
      return delimiter(t)
    if t == "~":
      return "space", f'<mspace width="{_MATHML_SPACES[" "]}"></mspace>'
    if t in "{}^_&#%$\\":
      raise _NotConvertibleError
    c = {"-": "−", "*": "∗"}.get(t, t)
    return "op", f"<mo>{esc(c)}</mo>"

  def sequence(closing=None):
    nonlocal pos
    out = []
    while True:
      skip()
      if pos >= len(tokens):
        if closing:
          raise _NotConvertibleError
        return out
      t = tokens[pos]
      if t == closing:
        return out if closing != "\\right" else row(out)
      if t in ("}", "\\right") or (closing == "]" and t == "["):
        raise _NotConvertibleError
      if t in ("^", "_"):
        if not out or out[-1][0] == "space":
          raise _NotConvertibleError
        base_kind, base = out.pop()
        scripts = {}
        skip()
        while pos < len(tokens) and tokens[pos] in ("^", "_"):
          if tokens[pos] in scripts:
            raise _NotConvertibleError
          c = tokens[pos]
          pos += 1
          scripts[c] = arg()
          skip()
        under = base_kind in ("large", "limit")
        tag = {
            ("_",): "munder" if under else "msub",
            ("^",): "mover" if under else "msup",
            ("^", "_"): "munderover" if under else "msubsup",
        }[tuple(sorted(scripts))]
        parts = [scripts[c] for c in ("_", "^") if c in scripts]
        kind = "func" if base_kind in ("func", "limit") else "ord"
        if base_kind in ("large", "int"):
          kind = "large"
        out.append((kind, f"<{tag}>{base}{''.join(parts)}</{tag}>"))
      elif t == "'":
        # Primes are a superscript on what they follow.
        if not out or out[-1][0] == "space":
          raise _NotConvertibleError
        primes = ""
        while pos < len(tokens) and tokens[pos] == "'":
          primes += "′"
          pos += 1
        skip()
        if pos < len(tokens) and tokens[pos] == "^":
          raise _NotConvertibleError
        base = out.pop()[1]
        out.append(("ord", f"<msup>{base}<mo>{primes}</mo></msup>"))
      elif t == "{":
        pos += 1
        nodes = sequence("}")
        pos += 1
        out.append(("ord", row(nodes)))
      else:
        out.append(atom())

  try:
    nodes = sequence()
  except (_NotConvertibleError, RecursionError):
    # RecursionError: braces nested too deep to convert.
    return None
  if not nodes:
    return None
  block = ' display="block"' if display else ""
  return (
      f"<math{block}><semantics>{row(nodes)}"
      f'<annotation encoding="application/x-tex">{esc(source)}</annotation>'
      "</semantics></math>"
  )


def _plain(fragment):
  """A fragment's text, with each MathML formula as its source."""
  return _TAG_RE.sub("", _MATHML_RE.sub(r"\1", fragment))


def _math(m):
  """The HTML for one formula: as text, else MathML, else its source as code."""
  converted = _math_html(m.group(1))
  if converted is None:
    mathml = _mathml(m.group(1), display=m.group(0).startswith("$$"))
    if mathml is not None:
      return mathml
    return f'<code class="math-src">{html.escape(m.group(1))}</code>'
  return f'<span class="math">{converted}</span>'


def _inside_folder(rel):
  """Whether rel is a relative path that cannot leave the folder it is in."""
  path = urllib.parse.unquote(rel).replace("\\", "/")
  # Browsers drop control characters from a URL, so "\x01//host" is "//host".
  if any(c < " " or c == "\x7f" for c in path):
    return False
  if not path or ":" in path or path.startswith("/"):
    return False
  return not {".", ".."} & set(path.split("/"))


def _safe_url(url, image=False):
  """Returns url if it is safe to put in the page, else None.

  Links may be http(s) or in-page; images only relative paths inside the run
  folder, as the run's own figures are.

  Args:
    url: the URL as written in the markdown (already HTML-escaped).
    image: whether it is an image source.
  """
  raw = html.unescape(url).strip()
  # A held fragment (inline code) inside the URL would be restored into it.
  if "\x00" in raw:
    return None
  if image:
    return url if _inside_folder(raw) else None
  if raw.lower().startswith(("http://", "https://", "#")):
    return url
  return None


def _inline(text, cite=None):
  """Converts inline markdown in one line of text to HTML, escaping the rest.

  Args:
    text: one line of markdown.
    cite: when set, each [n] becomes a link to `#{cite}-ref-{n}`.

  Returns:
    The HTML.
  """
  held = []
  codes = {}

  def hold(fragment):
    held.append(fragment)
    return f"\x00{len(held) - 1}\x00"

  def keep_code(code):
    codes[len(held)] = code
    return hold(f"<code>{html.escape(code)}</code>")

  def code_or_escaped_tick(m):
    if m.group(3) is not None:
      return m.group(2) + keep_code(m.group(3))
    codes[len(held)] = "`"
    return m.group(1) + hold("`")

  def keep_escape(m):
    char = m.group(1)
    codes[len(held)] = html.unescape(char)
    return hold(char)

  def keep_math(m):
    fragment = _math(m)
    # The formula as plain text, for image alt text.
    codes[len(held)] = html.unescape(_plain(fragment))
    return hold(fragment)

  def emphasis(s):
    s = _BOLD_RE.sub(r"<strong>\1</strong>", s)
    return _ITALIC_RE.sub(r"<em>\1</em>", s)

  def image(m):
    src = _safe_url(m.group(2), image=True)
    if src is None:
      return m.group(1)
    alt = _HELD_RE.sub(
        lambda c: html.escape(codes.get(int(c.group(1)), "")), m.group(1)
    )
    return hold(f'<img alt="{alt}" src="{src}">')

  def link(m):
    href = _safe_url(m.group(2))
    if href is None:
      return m.group(1)
    external = href.lower().startswith("http")
    rel = ' rel="noopener noreferrer" target="_blank"' if external else ""
    return hold(f'<a href="{href}"{rel}>{emphasis(m.group(1))}</a>')

  def citation(m):
    n = m.group(1)
    return hold(f'<a class="cite" href="#{cite}-ref-{n}">[{n}]</a>')

  def restore(s):
    return _HELD_RE.sub(lambda m: restore(held[int(m.group(1))]), s)

  text = _CODE_OR_ESCAPED_TICK_RE.sub(
      code_or_escaped_tick, text.replace("\x00", "")
  )
  def math_outside_urls(regex, s):
    # A `$` in a link or image target is part of the URL.
    urls = [u.span(2) for u in _LINK_RE.finditer(s)]
    urls += [u.span(2) for u in _IMAGE_RE.finditer(s)]
    return regex.sub(
        lambda m: m.group(0)
        if any(a < m.end() and m.start() < b for a, b in urls)
        else keep_math(m),
        s,
    )

  text = math_outside_urls(_DISPLAY_MATH_RE, text)
  text = math_outside_urls(_MATH_RE, text)
  # A character reference in the source (`&#x2212;`) is the character, as in
  # markdown; it is escaped again with the rest. Code keeps it as written.
  text = _ENTITY_RE.sub(
      lambda m: html.unescape(m.group(0)).replace("\x00", ""), text
  )
  text = html.escape(text, quote=True)
  text = _MD_ESCAPE_HELD_RE.sub(keep_escape, text)
  text = _IMAGE_RE.sub(image, text)
  text = _LINK_RE.sub(link, text)
  if cite:
    text = _CITE_RE.sub(citation, text)
  return restore(emphasis(text))


def _cells(line):
  r"""Splits one markdown table row into its cells.

  Args:
    line: the row.

  Returns:
    The cells' text, with `\|` read as `|`; a `|` inside a code span or a
    formula (`$...$`, `$$...$$`, `\(...\)`, closed on the same line) belongs
    to its cell.
  """
  line = line.strip()
  if line.startswith("|"):
    line = line[1:]
  if line.endswith("|") and not line.endswith("\\|"):
    line = line[:-1]
  # Mask code spans first (matching `_inline`), so a `$` or `\(` outside code
  # cannot pair across a column separator with one inside a code span.
  held = []

  def keep_code(match):
    held.append(match.group(0))
    return f"\x00{len(held) - 1}\x00"

  line = _CODE_RE.sub(keep_code, line.replace("\x00", ""))
  cells, cell, i = [], [], 0
  paren_close, next_held = -2, -2  # -2: unsearched; -1: none ahead
  while i < len(line):
    formula = None
    if line[i] == "$":
      formula = _DISPLAY_MATH_RE.match(line, i) or _MATH_RE.match(line, i)
    if formula:
      cell.append(formula.group(0).replace("\\|", "|"))
      i = formula.end()
    elif paren_close != -1 and line.startswith("\\(", i):
      if paren_close < i + 2:
        paren_close = line.find("\\)", i + 2)
      if paren_close > i + 2:
        if next_held != -1 and next_held < i + 2:
          next_held = line.find("\x00", i + 2)
        if next_held == -1 or next_held > paren_close:
          cell.append(line[i : paren_close + 2].replace("\\|", "|"))
          i = paren_close + 2
          continue
      cell.append(line[i])
      i += 1
    elif line.startswith("\\|", i):
      cell.append("|")
      i += 2
    elif line[i] == "|":
      cells.append("".join(cell).strip())
      cell, i = [], i + 1
    else:
      cell.append(line[i])
      i += 1
  cells.append("".join(cell).strip())
  if held:
    cells = [_HELD_RE.sub(lambda m: held[int(m.group(1))], c) for c in cells]
  return cells


def _list_item(line):
  """Returns (tag, indent, start, text) for a list item line, else None."""
  m = _ULIST_RE.match(line)
  if m:
    return "ul", len(m.group(1).expandtabs(4)), 1, m.group(2)
  m = _OLIST_RE.match(line)
  if m:
    return "ol", len(m.group(1).expandtabs(4)), int(m.group(2)), m.group(3)
  return None


def markdown_to_html(
    text: str | None,
    heading_offset: int = 0,
    anchor: str | None = None,
    toc: list[tuple[int, str, str]] | None = None,
    cite: str | None = None,
    refs: bool = False,
) -> str:
  """Converts the markdown the run folder holds into HTML.

  Args:
    text: markdown.
    heading_offset: levels to add to every heading, so a file's `#` title sits
      under the page's section heading.
    anchor: when set, a prefix for the ids given to headings.
    toc: when set, a list that (level, text, id) is appended to for each heading
      given an id.
    cite: a prefix for the ids given to numbered references, which [n] citations
      link to; `anchor` when None.
    refs: whether all of `text` is a references section. Otherwise only the
      entries under a "References" heading are numbered references, so prose
      that starts with `[100]` is not one.

  Returns:
    The HTML.
  """
  text = _COMMENT_RE.sub("", text or "")
  out, para, lists, quote = [], [], [], []
  fence = None
  code = []
  lines = text.split("\n")
  cite = cite or anchor
  in_refs = [refs]

  def inline(s):
    return _inline(s, cite=cite)

  def flush_para():
    if not para:
      return
    ref = _REF_LINE_RE.match(para[0].strip()) if cite and in_refs[0] else None
    if ref:
      # A reference's title may wrap onto the next line, inside its link.
      text = " ".join(line.strip() for line in para)
      out.append(
          f'<p id="{cite}-ref-{ref.group(1)}" class="ref">{_inline(text)}</p>'
      )
      para.clear()
      return
    parts = []
    for i, line in enumerate(para):
      parts.append(_inline(line.strip(), cite=cite))
      if i < len(para) - 1:
        # Two trailing spaces are a markdown line break.
        parts.append("<br>" if line.endswith("  ") else " ")
    out.append("<p>" + "".join(parts) + "</p>")
    para.clear()

  def close_lists():
    while lists:
      out.append(f"</li></{lists.pop()[1]}>")

  def flush_quote():
    if quote:
      out.append(
          "<blockquote>" + markdown_to_html("\n".join(quote)) + "</blockquote>"
      )
      quote.clear()

  def flush_all():
    flush_para()
    close_lists()
    flush_quote()

  i = 0
  while i < len(lines):
    line = lines[i]
    i += 1
    m = _FENCE_RE.match(line)
    if fence is not None:
      if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
        out.append(
            "<pre><code>" + html.escape("\n".join(code)) + "</code></pre>"
        )
        fence, code = None, []
      else:
        code.append(line)
      continue
    if m:
      flush_all()
      fence = m.group(1)
      continue
    if line.lstrip().startswith(">"):
      flush_para()
      close_lists()
      quote.append(re.sub(r"^\s*>\s?", "", line))
      continue
    flush_quote()
    if not line.strip():
      flush_para()
      while i < len(lines) and not lines[i].strip():
        i += 1
      if lists and (i == len(lines) or _list_item(lines[i]) is None):
        close_lists()
      continue
    if (
        "|" in line
        and not para
        and i < len(lines)
        and _TABLE_SEP_RE.match(lines[i])
    ):
      close_lists()
      head = _cells(line)
      i += 1
      rows = []
      while i < len(lines) and "|" in lines[i] and lines[i].strip():
        rows.append(_cells(lines[i]))
        i += 1
      cols = len(head)
      # A row with more cells than the heading keeps them all, in its last.
      rows = [
          r[: cols - 1] + [" | ".join(r[cols - 1 :])] if len(r) > cols else r
          for r in rows
      ]
      out.append(
          '<div class="table"><table><thead><tr>'
          + "".join(f"<th>{inline(c)}</th>" for c in head)
          + "</tr></thead><tbody>"
          + "".join(
              "<tr>"
              + "".join(
                  f"<td>{inline(c)}</td>" for c in (r + [""] * cols)[:cols]
              )
              + "</tr>"
              for r in rows
          )
          + "</tbody></table></div>"
      )
      continue
    h = _HEADING_RE.match(line)
    if h:
      flush_para()
      close_lists()
      level = max(1, min(len(h.group(1)) + heading_offset, 6))
      body = inline(h.group(2))
      in_refs[0] = h.group(2).strip().lower() == "references"
      attrs = ""
      if anchor:
        hid = f"{anchor}-h{len(toc) if toc is not None else len(out)}"
        attrs = f' id="{hid}"'
        if toc is not None:
          toc.append((level, _plain(body), hid))
      out.append(f"<h{level}{attrs}>{body}</h{level}>")
      continue
    if _RULE_RE.match(line):
      flush_para()
      close_lists()
      out.append("<hr>")
      continue
    item = _list_item(line)
    if item:
      flush_para()
      tag, indent, start, item_text = item
      while lists and lists[-1][0] > indent:
        out.append(f"</li></{lists.pop()[1]}>")
      if lists and indent < lists[-1][0] + 2 and lists[-1][1] != tag:
        out.append(f"</li></{lists.pop()[1]}>")
      if not lists or indent >= lists[-1][0] + 2:
        open_tag = f'ol start="{start}"' if tag == "ol" and start != 1 else tag
        out.append(f"<{open_tag}><li>")
        lists.append((indent, tag))
      else:
        out.append("</li><li>")
      out.append(inline(item_text))
      continue
    if lists:
      out.append(" " + inline(line.strip()))
      continue
    para.append(line.rstrip("\r"))
  if fence is not None:
    out.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>")
  flush_all()
  return "\n".join(out)


def split_sections(text: str) -> tuple[str, list[tuple[str, str]]]:
  """Splits markdown at its `## ` headings, outside code.

  Args:
    text: markdown.

  Returns:
    (preamble, [(heading, body), ...]): the text before the first `## `
    heading, then each such heading's text and the markdown under it.
  """
  preamble, sections = [], []
  fence = None
  for line in _COMMENT_RE.sub("", text or "").split("\n"):
    m = _FENCE_RE.match(line)
    if m and (fence is None or m.group(1)[0] == fence[0]):
      fence = None if fence else m.group(1)
    if fence is None and line.startswith("## "):
      sections.append((line[3:].strip(), []))
      continue
    (sections[-1][1] if sections else preamble).append(line)
  return "\n".join(preamble), [(h, "\n".join(b)) for h, b in sections]


def write_file(path: str, data: bytes) -> None:
  """Writes data to path, replacing a symlink there rather than its target."""
  if os.path.islink(path):
    os.remove(path)
  flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
  flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
  with os.fdopen(os.open(path, flags, 0o666), "wb") as f:
    f.write(data)


def _read(path):
  try:
    with open(path, encoding="utf-8") as f:
      return f.read()
  except (OSError, UnicodeDecodeError):
    return None


def read_ideas_csv(text: str | None) -> tuple[list[dict[str, str]], list[str]]:
  """Returns (rows, notes) from ideas.csv: its rows and its `#` comment lines."""
  lines = (text or "").splitlines()
  notes = [l.lstrip("#").strip() for l in lines if l.startswith("#")]
  body = "\n".join(l for l in lines if not l.startswith("#"))
  rows = list(csv.DictReader(io.StringIO(body))) if body.strip() else []
  return rows, notes


def _anchor(idea_id):
  return "idea-" + re.sub(r"[^A-Za-z0-9_-]", "-", idea_id or "")


def _bucket(row):
  return re.sub(r"[^a-z-]", "", (row.get("bucket") or "").lower())


def _field(row, key):
  return (row.get(key) or "").strip()


def _id_note(row):
  """The idea's id and, from an ideas.csv that has one, its tag."""
  text = _field(row, "idea_id")
  if _field(row, "tag"):
    text += " \u00b7 " + _field(row, "tag")
  return f'<span class="notes">{html.escape(text)}</span>'


def _number(value):
  try:
    return float(value)
  except (TypeError, ValueError):
    return None


def _rebase_images(text, folder):
  """Points the relative image links of a file in folder at the run folder."""
  if not folder:
    return text

  def rebase(m):
    src = m.group(2)
    if ":" in src or src.startswith(("/", "\\")):
      return m.group(0)
    return f"![{m.group(1)}]({folder}/{src})"

  return _IMAGE_RE.sub(rebase, text)


def _read_idea_reports(run_dir, rows):
  """Returns {idea id: report markdown} for the reports ideas.csv lists."""
  reports = {}
  root = os.path.join(os.path.realpath(run_dir), "")
  for row in rows:
    rel = _field(row, "report").replace("\\", "/")
    path = os.path.realpath(os.path.join(run_dir, rel))
    if not _inside_folder(rel) or not path.startswith(root):
      continue
    text = _read(path)
    if text is not None:
      reports[_field(row, "idea_id")] = _rebase_images(
          text, os.path.dirname(rel)
      )
  return reports


def _label(bucket):
  """The web app's classification chip for an idea folder."""
  text = dict(BUCKETS).get(bucket) or bucket.replace("-", " ").title()
  return f'<span class="label b-{bucket}">{html.escape(text)}</span>'


def _toc(entries):
  """The "On this page" list for (level, text, id) entries."""
  if not entries:
    return ""
  top = min(level for level, _, _ in entries)
  items = "".join(
      f'<a class="l{min(level - top, 2)}" href="#{hid}">{text}</a>'
      for level, text, hid in entries
      if level - top <= 1
  )
  return (
      '<nav class="toc" aria-label="On this page"><div class="toc-title">'
      f"{_ICON_TOC}On this page</div>{items}</nav>"
  )


def _doc_view(text, anchor, drop_title=False):
  """A file's markdown with its "On this page" list beside it.

  Args:
    text: the file's markdown.
    anchor: the prefix for the ids of its headings and references.
    drop_title: whether to leave out its `# ` title, which the tab names.

  Returns:
    The HTML.
  """
  if drop_title:
    text = re.sub(r"\A(\s*<!--.*?-->)*\s*# [^\n]*\n", "", text, flags=re.S)
  toc = []
  body = markdown_to_html(text, anchor=anchor, toc=toc)
  return f'<div class="doc"><div class="prose">{body}</div>{_toc(toc)}</div>'


def _title(row):
  title = html.escape(_field(row, "title"))
  return title or "<em>(untitled)</em>"


def _stat(label, value, note=""):
  note = f'<span class="stat-note">{html.escape(note)}</span>' if note else ""
  return (
      f'<div class="stat"><span class="stat-label">{html.escape(label)}'
      f'</span><span class="stat-value">{html.escape(str(value))}</span>'
      f"{note}</div>"
  )


def _record(row):
  """The idea's tournament record from ideas.csv, in words."""
  matches = _field(row, "matches")
  rate = _number(_field(row, "win_rate"))
  if not matches or matches == "0":
    return ""
  if rate is None:
    return f"{matches} matches"
  return f"{rate:.0%} won of {matches} matches"


def _idea_facts(row):
  """The chips under an idea's title: rank, review score, tournament."""
  facts = []
  if _field(row, "rank"):
    # A rank is a result only for an idea that played matches. The service
    # also gives one to an idea that played none, as a place after the rest.
    if (_number(_field(row, "matches")) or 0) > 0:
      facts.append(
          f'<span class="fact rank">#{html.escape(row["rank"])}</span>'
      )
    else:
      facts.append('<span class="fact muted">not compared yet</span>')
  score = _field(row, "review_score")
  if score:
    facts.append(
        '<span class="fact">Review score'
        f' <span class="n">{html.escape(score)}</span>/5</span>'
    )
  record = _record(row)
  if record:
    facts.append(f'<span class="fact">{html.escape(record)}</span>')
  say = _field(row, "review_say")
  if say:
    facts.append(f'<span class="fact muted">{html.escape(say)}</span>')
  if _field(row, "parents"):
    facts.append('<span class="fact muted">evolved from earlier ideas</span>')
  return '<div class="facts">' + "".join(facts) + "</div>"


def _idea_card(row, sections, has_report):
  """One idea in the ranked list, as the web app's idea card."""
  bucket = _bucket(row)
  anchor = _anchor(_field(row, "idea_id"))
  title = _title(row)
  if has_report:
    title = f'<a href="#{anchor}">{title}</a>'
  parts = [
      f'<article class="card b-{bucket}">',
      _label(bucket),
      f'<h3 class="card-title">{title}</h3>',
      _id_note(row),
      _idea_facts(row),
  ]
  summary = sections.get("Summary")
  if summary:
    parts.append(f'<div class="card-text">{markdown_to_html(summary)}</div>')
  attributes = sections.get("Attributes")
  if attributes:
    parts.append(
        '<details class="panel"><summary>'
        f"{_ICON_GRID}Attributes</summary>"
        f"{markdown_to_html(attributes)}</details>"
    )
  if has_report:
    parts.append(
        f'<a class="button" href="#{anchor}">{_ICON_OPEN}View details</a>'
    )
  parts.append("</article>")
  return "".join(parts)


# What a filter with no ideas says.
_EMPTY_FILTER = {
    "high-potential": "No idea in this run was rated high potential.",
    "non-viable": "No listed idea was found to have critical flaws.",
}


def _has_verdicts(rows):
  return any(_bucket(r) in ("high-potential", "non-viable") for r in rows)


def _ranking_in_progress(rows, run):
  """Whether a ranking step is currently running for the page's header."""
  if _text(run, "state") != "RUNNING" or _text(run, "activity") != "running":
    return False
  step = _text(run, "step")
  if step:
    return step == "rank_ideas"
  # Older run folders lack `step` and `steps_done`: infer an active ranking
  # step when ideas already show matches or partial reviews without verdicts.
  if isinstance(run.get("steps_done"), list) or _has_verdicts(rows):
    return False
  return any(
      (_number(_field(r, "matches")) or 0) > 0
      or _field(r, "review_say") == "reviewed, no verdict yet"
      for r in rows
  )


def _verdicts(rows, ranking):
  """A plain account of the reviews' verdicts when none is high potential."""
  if not rows or any(_bucket(r) == "high-potential" for r in rows):
    return ""
  flawed = sum(
      _field(r, "review_say") == "reviews found critical flaws" for r in rows
  )
  has_verdicts = _has_verdicts(rows)
  unreviewed = sum(_field(r, "review_say") == "not reviewed yet" for r in rows)
  if ranking:
    if has_verdicts:
      text = (
          "Reviews and matches are still running; verdicts are not final yet."
      )
    else:
      text = "Reviews and matches are still running; no idea has a verdict yet."
    return f'<p class="verdicts pending">{html.escape(text)}</p>'
  if not has_verdicts:
    text = (
        "No idea has been reviewed yet."
        if unreviewed == len(rows)
        else "No idea has a review verdict yet."
    )
    return f'<p class="verdicts pending">{html.escape(text)}</p>'
  text = "No idea was rated high potential."
  if flawed:
    text += (
        f" Reviews found critical flaws in {flawed} of the {len(rows)} listed"
        " ideas."
    )
  if unreviewed:
    text += f" {unreviewed} not reviewed yet."
  return f'<p class="verdicts">{html.escape(text)}</p>'


def _ideas_view(rows, notes, sections, reports, ranking):
  """The Ideas tab: filter chips and the ranked idea cards."""
  counts = {}
  for row in rows:
    counts[_bucket(row)] = counts.get(_bucket(row), 0) + 1
  radios = ['<input type="radio" name="f" id="f-all" checked>']
  chips = [
      f'<label for="f-all">{_ICON_CHECK}All'
      f' <span class="n">{len(rows)}</span></label>'
  ]
  has_verdicts = _has_verdicts(rows)
  empty = []
  for bucket, text in BUCKETS:
    # As on the web app, the two verdicts always have a chip, even when no
    # idea has that verdict.
    if counts.get(bucket) or bucket in _EMPTY_FILTER:
      radios.append(f'<input type="radio" name="f" id="f-{bucket}">')
      chips.append(
          f'<label for="f-{bucket}">{_ICON_CHECK}{html.escape(text)}'
          f' <span class="n">{counts.get(bucket, 0)}</span></label>'
      )
    if not counts.get(bucket) and bucket in _EMPTY_FILTER:
      msg = _EMPTY_FILTER[bucket]
      if bucket == "high-potential":
        if ranking:
          msg = (
              "Reviews and matches are still running; no idea has been rated"
              " high potential yet."
          )
        elif not has_verdicts:
          msg = "No idea has a review verdict yet."
      empty.append(f'<p class="no-match nm-{bucket}">{html.escape(msg)}</p>')
  cards = "".join(
      _idea_card(
          row,
          sections.get(_field(row, "idea_id"), {}),
          _field(row, "idea_id") in reports,
      )
      for row in rows
  )
  notes_html = "".join(
      f'<p class="notes">{html.escape(n)}</p>'
      for n in notes
      if any(r.match(n) for r in _PAGE_NOTE_RES)
  )
  return (
      '<div class="filters">'
      + "".join(radios)
      + '<div class="chips">'
      + "".join(chips)
      + f'</div><div class="cards">{cards}</div>{"".join(empty)}</div>'
      + notes_html
  )


def _review_blocks(body, anchor, cite):
  """The Reviews section with each `### ` review folded, as on the web app."""
  head, reviews = [], []
  for line in body.split("\n"):
    if line.startswith("### "):
      reviews.append((line[4:].strip(), []))
    elif reviews:
      reviews[-1][1].append(line)
    else:
      head.append(line)
  out = [markdown_to_html("\n".join(head), anchor=anchor + "-rh", cite=cite)]
  for i, (title, text) in enumerate(reviews):
    out.append(
        f'<details class="panel review"><summary>{_inline(title)}</summary>'
        + markdown_to_html(
            "\n".join(text),
            heading_offset=-1,
            anchor=f"{anchor}-r{i}",
            cite=cite,
        )
        + "</details>"
    )
  return "".join(out)


def _idea_view(row, text, linked=frozenset()):
  """One idea's own view: its report, laid out as the web app's idea page."""
  bucket = _bucket(row)
  idea_id = _field(row, "idea_id")
  anchor = _anchor(idea_id)
  preamble, sections = split_sections(text)
  facts = []
  rest = []
  for line in preamble.split("\n"):
    m = _FACT_RE.match(line)
    if line.startswith("# "):
      continue
    if m:
      name, value = m.group(1), _inline(m.group(2))
      if name in ("Goal", "Idea", "Tag"):
        continue
      if name == "Rank" and (_number(_field(row, "matches")) or 0) <= 0:
        value = "not compared yet"
      if name == "Derived from":
        value = re.sub(
            r"\b\d+\b",
            lambda d: f'<a href="#{_anchor(d.group(0))}">{d.group(0)}</a>'
            if d.group(0) in linked
            else d.group(0),
            value,
        )
      cls = " verdict" if name in ("Review verdict", "Review score") else ""
      facts.append(
          f'<div class="kv{cls}"><span>{html.escape(name)}</span>'
          f'<span class="n">{value}</span></div>'
      )
    else:
      rest.append(line)
  toc, body = [], []
  for n, (heading, md) in enumerate(sections):
    hid = f"{anchor}-s{n}"
    toc.append((2, _plain(_inline(heading)), hid))
    if heading == "Reviews":
      inner = _review_blocks(md, hid, anchor)
    else:
      # References are numbered per report, so citations share one prefix.
      inner = markdown_to_html(
          md, anchor=hid, cite=anchor, refs=heading == "References"
      )
    cls = "section-references" if heading == "References" else ""
    body.append(
        f'<section class="{cls}"><h2 id="{hid}">{_inline(heading)}</h2>'
        f"{inner}</section>"
    )
  extra = markdown_to_html("\n".join(rest)).strip()
  return (
      f'<article class="view idea-view b-{bucket}" id="{anchor}">'
      f'<a class="back" href="#ideas">{_ICON_BACK}All ideas</a>'
      f"{_label(bucket)}"
      f'<h1 class="idea-title">{_title(row)}</h1>'
      + _id_note(row)
      + f'<div class="insights"><div class="insights-head">{_ICON_SPARK}'
      'At a glance</div><div class="kvs">'
      + "".join(facts)
      + f"</div>{extra}</div>"
      f'<div class="doc"><div class="prose">{"".join(body)}</div>'
      f"{_toc(toc)}</div></article>"
  )


def _steps(rows, plan, knowledge, summary, run, ranking):
  """What the run folder shows the run has done, as the web app's steps."""
  state = _text(run, "state")
  activity = _text(run, "activity")
  running_step = (
      _text(run, "step") if state == "RUNNING" and activity == "running" else ""
  )
  failed = _failed_step_info(run)
  failed_step = failed[0] if failed else ""
  raw_done = run.get("steps_done")
  steps_done = set(_strings(raw_done)) if isinstance(raw_done, list) else None
  if steps_done is not None:
    ranked = "rank_ideas" in steps_done
  else:
    ranked = any((_number(_field(r, "matches")) or 0) > 0 for r in rows)
  improved = any(_field(r, "parents") for r in rows)
  stale = bool(summary) and "**Out of date**" in summary
  steps = (
      ("Research plan", (), bool(plan), ""),
      (
          "Knowledge base",
          ("create_knowledge_base", "update_knowledge_base"),
          bool(knowledge),
          "",
      ),
      (
          "Ideas",
          ("create_ideas",),
          bool(rows),
          f"{len(rows)} listed" if rows else "",
      ),
      ("Ranked", ("rank_ideas",), ranked, ""),
      ("Improved", ("improve_ideas",), improved, ""),
      (
          "Summary",
          ("create_summary",),
          bool(summary),
          "out of date" if stale else "",
      ),
  )
  out = []
  for name, keys, done, note in steps:
    is_running = (bool(running_step) and running_step in keys) or (
        name == "Ranked" and ranking
    )
    is_failed = bool(failed_step) and failed_step in keys
    if is_running:
      cls, icon = "running", _ICON_TODO
      note = (
          f"{note}, in progress"
          if note and note != "out of date"
          else "in progress"
      )
    elif is_failed:
      cls, icon = "failed", _ICON_FAIL
      note = f"{note}, failed" if note and note != "out of date" else "failed"
    elif done:
      cls = "stale" if note == "out of date" else "done"
      icon = _ICON_DONE
    else:
      cls, icon = "todo", _ICON_TODO
    note_html = f" <small>{html.escape(note)}</small>" if note else ""
    out.append(f'<li class="{cls}">{icon}{html.escape(name)}{note_html}</li>')
  return '<ol class="steps">' + "".join(out) + "</ol>"


def _abstract(summary, meta=None):
  """The summary's abstract, for the run header, or ""."""
  if not summary:
    return ""
  text = ""
  if isinstance(meta, dict) and isinstance(meta.get("summary_abstract"), str):
    text = meta["summary_abstract"].strip()
  if not text:
    _, sections = split_sections(summary)
    text = dict(sections).get("Abstract", "").strip()
  text = re.sub(r"^\*\*Abstract\*\*\s*", "", text)
  # Figures stay in the Summary tab; the card shows a few lines of text.
  return re.sub(r"<img [^>]*>", "", markdown_to_html(text)) if text else ""


def _unlink_dead_citations(page):
  """Leaves [n] as text where the page has no reference n for it to link to."""
  ids = set(_ID_RE.findall(page))
  return _CITE_LINK_RE.sub(
      lambda m: m.group(0) if m.group(1) in ids else m.group(2), page
  )


# Why a run failed, from the instance's failure reason, in plain words. A
# reason not listed (an internal error, or one added later) shows no words.
_FAILURE_SAY = {
    "FAILURE_REASON_INPUT_TOO_LONG": "the research goal is too long.",
    "FAILURE_REASON_PARSE_GOAL_FAILED": (
        "Co-Scientist could not read the research goal."
    ),
    "FAILURE_REASON_DATASET_UNAVAILABLE": (
        "a dataset it needs could not be read."
    ),
    "FAILURE_REASON_KB_GROUNDING_FAILED": (
        "its knowledge base could not be grounded in sources."
    ),
    "FAILURE_REASON_DATA_STORE_ACCESS_DENIED": (
        "access to the data stores it searches was refused."
    ),
    "FAILURE_REASON_MODEL_SAFETY_FILTER": (
        "a model's safety filter declined the research goal."
    ),
    "FAILURE_REASON_LITERATURE_GROUNDING_UNAVAILABLE": (
        "every literature search it tried failed."
    ),
    "FAILURE_REASON_MODEL_CAPACITY_UNAVAILABLE": (
        "a model it needs was out of capacity for a while."
    ),
    "FAILURE_REASON_NO_IDEAS": (
        "no idea passed the reviews and checks needed to be shown."
    ),
}
# Failure reasons whose output the CLI withdraws; coscientist_test checks that
# they are the CLI's.
_WITHDRAWN = frozenset({
    "FAILURE_REASON_OFFENSIVE",
    "FAILURE_REASON_UNSAFE",
    "FAILURE_REASON_POLICY_VIOLATION",
})
_PAUSE_SAY = {
    "PAUSE_REASON_USER": ("Paused by the user", ""),
    "PAUSE_REASON_IDLE": ("Paused", "waiting for the next step."),
    "PAUSE_REASON_NEWLY_FORKED": (
        "Paused",
        "a new fork, waiting for its first step.",
    ),
}
# User-facing step names; coscientist_test checks this matches _SAY_STEP.
_STEP_SAY = {
    "create_knowledge_base": "Building the knowledge base",
    "update_knowledge_base": "Adding literature",
    "create_ideas": "Generating ideas",
    "rank_ideas": "Ranking the ideas",
    "improve_ideas": "Evolving ideas",
    "create_summary": "Writing the report",
}
_STEP_TAB = {
    "create_knowledge_base": "knowledge",
    "update_knowledge_base": "knowledge",
    "create_ideas": "ideas",
    "create_summary": "report",
}


def _run_meta(meta):
  run = meta.get("run_state")
  return run if isinstance(run, dict) else {}


def _failed_step_info(run):
  """Returns (step, phrase, error) for a failed step on an open run."""
  if _text(run, "state") not in ("RUNNING", "PAUSED"):
    return None
  raw = run.get("failed_step")
  if not isinstance(raw, dict):
    return None
  step = _text(raw, "step")
  if not step:
    return None
  label = _STEP_SAY.get(step)
  phrase = f"{label} failed" if label else "The last step failed"
  error = " ".join(_text(raw, "error").split())
  return step, phrase, error


def _run_state(meta):
  """The run's state at the last refresh, from `.metadata.json`.

  Args:
    meta: the run folder's metadata; `run_state` holds the instance's `state`,
      `pause_reason`, `failure_reason`, `activity` (whether a step is `running`,
      `queued` or neither), active `step`, `failed_step`, and `steps_done` as
      the last refresh read them.

  Returns:
    (line, missing, tab_missing): the state line for the run header ("" when
    unknown), the default empty-tab message, and per-tab empty messages when a
    step for that tab failed.
  """
  run = _run_meta(meta)
  state, pause, failure, activity, step = (
      _text(run, k)
      for k in ("state", "pause_reason", "failure_reason", "activity", "step")
  )
  failed = _failed_step_info(run)
  missing = "The run has not produced this yet."
  tab_missing = {}
  kind, head, say, note_prefix = "", "", "", ""
  if state == "FAILED" and failure in _WITHDRAWN:
    kind, head = "failed", "Run withdrawn"
    say = "its output failed a safety check."
    missing = "Withdrawn after a safety check."
  elif state == "FAILED":
    kind, head = "failed", "Run failed"
    say = _FAILURE_SAY.get(failure, "")
    missing = "The run failed before producing this."
  elif state == "PAUSED":
    if failed:
      fstep, phrase, error = failed
      kind = "failed"
      head = _PAUSE_SAY.get(pause, ("Paused", ""))[0]
      say = f"{phrase}: {error}" if error else f"{phrase}."
      if fstep in _STEP_TAB:
        tab_missing[_STEP_TAB[fstep]] = (
            f'<p class="missing">{html.escape(say)}</p>'
        )
    else:
      kind = "paused"
      head, say = _PAUSE_SAY.get(pause, ("Paused", ""))
  elif state == "RUNNING":
    step_label = _STEP_SAY.get(step, "")
    if activity == "running":
      kind, head = "running", "Running"
      say = f"{step_label.lower()}." if step_label else "a step is in progress."
    elif activity == "queued":
      kind, head = "running", "Running"
      say = (
          f"{step_label.lower()} is queued."
          if step_label
          else "a step is queued."
      )
    elif activity == "idle":
      if failed:
        fstep, phrase, error = failed
        kind, head = "failed", phrase
        if error:
          say = error
          note_prefix = "Run is still open. "
        else:
          say = "no step is running or queued; open for the next."
        if fstep in _STEP_TAB:
          tab_text = f"{phrase}: {error}" if error else f"{phrase}."
          tab_missing[_STEP_TAB[fstep]] = (
              f'<p class="missing">{html.escape(tab_text)}</p>'
          )
      else:
        kind, head = "idle", "Idle"
        say = "no step is running or queued; open for the next."
    else:
      # No activity: a run that takes no steps (started in the web app) or
      # recorded before steps were read.
      kind, head, say = "running", "Running", ""
  elif state == "COMPLETED":
    kind, head = "done", "Finished"
    missing = "The run did not produce this."
  elif state == "DELETED":
    kind, head = "failed", "Deleted"
    missing = "The run did not produce this."
  if not head:
    return "", f'<p class="missing">{missing}</p>', {}
  line = f'<span class="n">{html.escape(head)}</span>'
  if say:
    line += f": {html.escape(say)}"
  return (
      (
          f'<p class="run-state st-{kind}">{line} <small>{note_prefix}At the'
          " last refresh of the run folder.</small></p>"
      ),
      f'<p class="missing">{html.escape(missing)}</p>',
      tab_missing,
  )


def _text(record, key):
  """record[key] stripped when it is a string, else ""."""
  value = record.get(key)
  return value.strip() if isinstance(value, str) else ""


def _strings(value):
  """The non-empty strings in a list from `.metadata.json`."""
  if not isinstance(value, list):
    return []
  return [v.strip() for v in value if isinstance(v, str) and v.strip()]


_FRONTMATTER_RE = re.compile(
    r"\A\ufeff?---[ \t]*\r?\n(?:(.*?)\r?\n)?---[ \t]*(?:\r?\n|\Z)", re.S
)
_GROUNDING_LABELS = {
    "web_search": "Web search",
    "pubmed": "PubMed",
    "arxiv": "arXiv",
    "biorxiv": "bioRxiv",
}


def split_frontmatter(text: str) -> tuple[str | None, str]:
  """Splits leading YAML `---` front matter from markdown.

  Args:
    text: markdown, optionally prefixed with a UTF-8 BOM and a `---` block.

  Returns:
    (frontmatter, body): `frontmatter` is the raw text inside the `---` block
    (or None when absent), and `body` is `text` without the front matter and
    any leading UTF-8 BOM.
  """
  m = _FRONTMATTER_RE.match(text)
  if m:
    return m.group(1) or "", text[m.end() :]
  return None, text.lstrip("\ufeff")


def _tier_label(meta):
  """Returns the run's tier from `.metadata.json` as a label, or empty."""
  spec = meta.get("goal_spec")
  raw = spec.get("tier_say") if isinstance(spec, dict) else None
  if not isinstance(raw, str) or not raw.strip():
    return ""
  tier = re.sub(r"^an? ", "", raw.strip())
  return tier[0].upper() + tier[1:] if tier else ""


def _grounding_labels(meta):
  """Returns human-readable grounding source names from `.metadata.json`."""
  return [_GROUNDING_LABELS.get(s, s) for s in _strings(meta.get("grounding"))]


def _plan_settings(meta):
  """Compact Run tier / Literature sources strip for the Run Specification."""
  items = []
  tier = _tier_label(meta)
  if tier:
    items.append(("Run tier", tier))
  sources = _grounding_labels(meta)
  if sources:
    items.append(("Literature sources", ", ".join(sources)))
  if not items:
    return ""
  cells = "".join(
      f'<div class="kv"><span>{html.escape(label)}</span>'
      f'<span class="n">{html.escape(value)}</span></div>'
      for label, value in items
  )
  return f'<div class="kvs">{cells}</div>'


def _plan_view(text, meta):
  """The Run Specification tab from research-plan.md plus saved run settings."""
  _, body_md = split_frontmatter(text)
  toc = []
  body = markdown_to_html(body_md, anchor="plan", toc=toc)
  if not body.strip():
    return None
  settings = _plan_settings(meta)
  if settings:
    m = re.search(r"\A\s*(<h1\b[^>]*>.*?</h1>\s*)", body, flags=re.S)
    if m:
      body = m.group(1) + settings + body[m.end() :]
    else:
      body = settings + body
  return f'<div class="doc"><div class="prose">{body}</div>{_toc(toc)}</div>'


def _spec_view(spec, grounding=None):
  """The Run Specification tab from the goal as Co-Scientist holds it.

  For a goal started elsewhere, the run folder has no research-plan.md; the
  refresh records the goal's own text in `.metadata.json` as `goal_spec`.

  Args:
    spec: `goal_spec`: `text`, `requirements` (strings), `focus_areas` ({title,
      description}) and `tier_say` (the tier in words).
    grounding: `grounding` source names from `.metadata.json`, if recorded.

  Returns:
    The HTML, or None when it holds no goal text.
  """
  if not isinstance(spec, dict):
    return None
  text = spec.get("text")
  if not isinstance(text, str) or not text.strip():
    return None
  toc, parts = [], []

  def section(heading, body):
    hid = f"plan-h{len(toc)}"
    toc.append((2, heading, hid))
    parts.append(f'<h2 id="{hid}">{heading}</h2>{body}')

  section("Research goal", markdown_to_html(text))
  requirements = _strings(spec.get("requirements"))
  if requirements:
    section(
        "Requirements",
        "<ul>"
        + "".join(f"<li>{_inline(r)}</li>" for r in requirements)
        + "</ul>",
    )
  areas = []
  focus_areas = spec.get("focus_areas")
  for area in focus_areas if isinstance(focus_areas, list) else []:
    if isinstance(area, str):
      area = {"title": area}
    if not isinstance(area, dict):
      continue
    title, desc = _text(area, "title"), _text(area, "description")
    if title or desc:
      item = f'<span class="n">{_inline(title)}</span>' if title else ""
      if desc:
        item += (": " if title else "") + _inline(desc)
      areas.append(f"<li>{item}</li>")
  if areas:
    section("Focus areas", "<ul>" + "".join(areas) + "</ul>")
  tier = _tier_label({"goal_spec": spec})
  if tier:
    section("Run tier", f"<p>{html.escape(tier)}</p>")
  sources = _grounding_labels({"grounding": grounding})
  if sources:
    section("Literature sources", f"<p>{html.escape(', '.join(sources))}</p>")
  note = (
      '<p class="notes">The goal as Co-Scientist holds it. This folder has no'
      " research plan file: that is written only when the run is started from"
      " this folder.</p>"
  )
  return (
      f'<div class="doc"><div class="prose">{note}{"".join(parts)}</div>'
      f"{_toc(toc)}</div>"
  )


# Icons are SVG symbols defined once in the template, so nothing is fetched.
def _icon(name, cls="icon"):
  return f'<svg class="{cls}" aria-hidden="true"><use href="#i-{name}"/></svg>'


_ICON_FLASK = _icon("flask", "logo")
_ICON_BACK = _icon("back")
_ICON_OPEN = _icon("open")
_ICON_CHECK = _icon("check")
_ICON_GRID = _icon("grid")
_ICON_SPARK = _icon("spark")
_ICON_TOC = _icon("toc")
_ICON_DONE = _icon("done")
_ICON_TODO = _icon("todo")
_ICON_FAIL = _icon("fail")


def render_run(
    run_dir: str, out_path: str | None = None, now: float | None = None
) -> dict[str, Any]:
  """Writes the run folder's report.html and returns what it holds.

  Args:
    run_dir: the run folder.
    out_path: where to write the page; `run_dir/report.html` when None.
    now: the time to stamp, seconds since the epoch; the current time when None.

  Returns:
    {"report_html": path, "sections": [...], "missing": [...]}: the sections
    the page shows, and those whose file the run has not produced yet; with
    "research_report": path when the page links the run's research report.

  Raises:
    OSError: the template could not be read or the page written.
  """
  with open(TEMPLATE, encoding="utf-8") as f:
    template = f.read()
  meta = {}
  raw_meta = _read(os.path.join(run_dir, ".metadata.json"))
  if raw_meta:
    try:
      meta = json.loads(raw_meta)
    except ValueError:
      meta = {}
  if not isinstance(meta, dict):
    meta = {}
  texts = {
      anchor: _read(os.path.join(run_dir, name))
      for anchor, _, name in SECTIONS
      if name and name.endswith(".md")
  }
  plan = texts["plan"]
  title = meta.get("title")
  title = title.strip() if isinstance(title, str) else ""
  if not title and plan:
    h = next(
        (
            l
            for l in split_frontmatter(plan)[1].splitlines()
            if l.startswith("# ")
        ),
        "",
    )
    title = h[2:].strip()
  title = title or "Co-Scientist run"
  rows, notes = read_ideas_csv(_read(os.path.join(run_dir, "ideas.csv")))
  reports = _read_idea_reports(run_dir, rows)
  idea_sections = {
      iid: dict(split_sections(text)[1]) for iid, text in reports.items()
  }

  run = _run_meta(meta)
  ranking = _ranking_in_progress(rows, run)

  bodies = {}
  for anchor, _, _ in SECTIONS:
    if anchor == "ideas":
      bodies[anchor] = (
          _ideas_view(rows, notes, idea_sections, reports, ranking)
          if rows
          else None
      )
    elif anchor == "idea-reports":
      views = [
          _idea_view(row, reports[_field(row, "idea_id")], frozenset(reports))
          for row in rows
          if _field(row, "idea_id") in reports
      ]
      bodies[anchor] = "".join(views) or None
    elif anchor == "plan":
      text = texts[anchor]
      bodies[anchor] = _plan_view(text, meta) if text else None
    else:
      text = texts[anchor]
      bodies[anchor] = (
          _doc_view(text, anchor, drop_title=True) if text else None
      )
  if bodies["plan"] is None:
    bodies["plan"] = _spec_view(meta.get("goal_spec"), meta.get("grounding"))
  state_line, missing_note, tab_missing = _run_state(meta)
  shown = [a for a, _, _ in SECTIONS if bodies[a] is not None]
  missing = [a for a, _, _ in SECTIONS if bodies[a] is None]

  headings = {a: h for a, h, _ in SECTIONS}
  default = next((a for a in TABS if bodies[a] is not None), "ideas")
  tabs, views = [], []
  for anchor in TABS:
    count = ""
    if anchor == "ideas" and rows:
      count = f' <span class="n">{len(rows)}</span>'
    cls = ["tab"]
    if anchor == default:
      cls.append("default")
    if bodies[anchor] is None:
      cls.append("empty")
    tabs.append(
        f'<a class="{" ".join(cls)}" href="#{anchor}">'
        f"{html.escape(headings[anchor])}{count}</a>"
    )
    view_cls = "view tab-view" + (" default" if anchor == default else "")
    views.append(
        f'<section class="{view_cls}" id="{anchor}">'
        f'<h2 class="print-only">{html.escape(headings[anchor])}</h2>'
        f"{bodies[anchor] or tab_missing.get(anchor, missing_note)}</section>"
    )
  views.append(bodies["idea-reports"] or "")

  counts = {}
  for row in rows:
    counts[_bucket(row)] = counts.get(_bucket(row), 0) + 1
  found = [_ABANDONED_RE.search(n) for n in notes]
  abandoned = next((int(m.group(1)) for m in found if m), 0)
  stats = []
  if rows:
    stats.append(_stat("High potential ideas", counts.get("high-potential", 0)))
    stats.append(_stat("Non-viable ideas", counts.get("non-viable", 0)))
    stats.append(_stat("Ideas listed", len(rows)))
    if abandoned:
      stats.append(_stat("Abandoned ideas", abandoned, "not listed"))
  sources = _SOURCES_RE.search(split_sections(texts["knowledge"] or "")[0])
  if sources:
    total = sources.group(2)
    note = (
        f"{total} in knowledge base"
        if total and total != sources.group(1)
        else ""
    )
    stats.append(_stat("Sources cited", sources.group(1), note))
  abstract = _abstract(texts["report"], meta)
  research = os.path.join(run_dir, RESEARCH_REPORT)
  has_research = os.path.isfile(research)
  # Relative to where the page is written, which --out may move.
  href = os.path.relpath(
      research, os.path.dirname(os.path.abspath(out_path or research))
  ).replace(os.sep, "/")
  research_link = ""
  if has_research:
    research_link = (
        f'<a class="more" href="{html.escape(urllib.parse.quote(href))}">Open'
        " the full research report</a>"
    )
  if has_research and bodies["report"] is not None:
    views[TABS.index("report")] = views[TABS.index("report")].replace(
        "</h2>", f"</h2><p>{research_link}</p>", 1
    )
  insights = ""
  if abstract or stats or has_research:
    more = (
        '<a class="more" href="#report">Read the summary</a>'
        if abstract
        else ""
    ) + research_link
    insights = (
        f'<div class="insights"><div class="insights-head">{_ICON_SPARK}'
        "Run overview</div>"
        + _verdicts(rows, ranking)
        + (f'<div class="abstract">{abstract}</div>' if abstract else "")
        + more
        + f'<div class="stats">{"".join(stats)}</div></div>'
    )

  meta_bits = []
  goal = meta.get("goal")
  goal = goal if isinstance(goal, str) else ""
  if goal:
    meta_bits.append(f"Goal id: {goal.rsplit('/', 1)[-1]}")
  tier = _tier_label(meta)
  if tier:
    meta_bits.append(tier)
  if meta.get("kind") == "fork":
    meta_bits.append("Forked run")
  if meta.get("last_refresh"):
    meta_bits.append(f"Run files last changed: {meta['last_refresh']}")
  if rows:
    meta_bits.append(f"Ideas listed: {len(rows)}")
  stamp = time.strftime(
      "%Y-%m-%d %H:%M UTC", time.gmtime(time.time() if now is None else now)
  )
  run_abs = os.path.abspath(run_dir)
  run_name = os.path.basename(run_abs) or run_abs
  values = {
      "title": html.escape(title),
      "logo": _ICON_FLASK,
      "meta": "".join(f"<span>{html.escape(b)}</span>" for b in meta_bits),
      "state": state_line,
      "steps": _steps(
          rows,
          bodies["plan"],
          texts["knowledge"],
          texts["report"],
          run,
          ranking,
      ),
      "insights": insights,
      "nav": "".join(tabs),
      "content": _unlink_dead_citations("\n".join(views)),
      "run_dir": html.escape(run_name),
      "generated": stamp,
  }
  # One pass, so text from the run that looks like a placeholder stays as is.
  page = re.sub(
      r"\{\{(\w+)\}\}", lambda m: values.get(m.group(1), m.group(0)), template
  )
  path = out_path or os.path.join(run_dir, PAGE)
  _write_page(path, page)
  out = {
      "report_html": os.path.abspath(path),
      "sections": shown,
      "missing": missing,
  }
  if has_research:
    out["research_report"] = os.path.abspath(
        os.path.join(run_dir, RESEARCH_REPORT)
    )
  return out


def _write_page(path, page):
  """Writes page to path, replacing a symlink there rather than its target."""
  if os.path.isdir(path):
    raise IsADirectoryError(errno.EISDIR, os.strerror(errno.EISDIR), path)
  # Keep the mode of the file being replaced, else follow the umask.
  try:
    st = os.lstat(path)
    mode = stat.S_IMODE(st.st_mode) if stat.S_ISREG(st.st_mode) else None
  except FileNotFoundError:
    mode = None
  if mode is None:
    umask = os.umask(0)
    os.umask(umask)
    mode = 0o666 & ~umask
  folder = os.path.dirname(os.path.abspath(path))
  os.makedirs(folder, exist_ok=True)
  fd, tmp = tempfile.mkstemp(dir=folder, prefix=".report-", suffix=".tmp")
  try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
      f.write(page)
    os.chmod(tmp, mode)
    os.replace(tmp, path)
  except BaseException:
    if os.path.exists(tmp):
      os.unlink(tmp)
    raise
