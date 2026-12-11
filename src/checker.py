#!/usr/bin/env python3
"""Rule-based static checker for student SQL submissions.

The checker tokenizes a query, splits it into SELECT scopes (the main query and
every sub-query), and applies heuristic rules that each correspond to a known
SQL misconception.  It needs only the Python standard library.

Design notes
------------
* Rules are *heuristics*, not a SQL parser.  They can miss errors and can raise
  false alarms; the evaluation script measures exactly that.
* Every rule belongs to one category of the error taxonomy (see docs/methodology.md)
  and has a severity: "error" (almost certainly wrong) or "warning" (often wrong).

Usage
-----
    python src/checker.py --sql "SELECT name FROM student WHERE email = NULL"
    python src/checker.py --list-rules
"""
from __future__ import annotations

import argparse
import difflib
import re
import sys
from dataclasses import dataclass, field

CATEGORIES = [
    "syntax",
    "join",
    "aggregation",
    "where_vs_having",
    "null_handling",
    "subquery",
    "logic",
    "semantic",
]

# rule_id -> (category, severity, description)
RULES = {
    "SYN_PAREN": ("syntax", "error", "Unbalanced parentheses"),
    "SYN_QUOTE": ("syntax", "error", "Unterminated string literal or quoted identifier"),
    "SYN_TRAILING_COMMA": ("syntax", "error", "Comma directly before a clause keyword or closing bracket"),
    "SYN_MISSING_COMMA": ("syntax", "error", "Two column references in a SELECT list without a comma"),
    "SYN_KEYWORD_TYPO": ("syntax", "error", "Misspelled SQL keyword"),
    "SYN_DOUBLE_QUOTED_STRING": ("syntax", "error", "Double quotes used for a string value"),
    "SYN_BETWEEN_NO_AND": ("syntax", "error", "BETWEEN without a matching AND"),
    "JOIN_NO_ON": ("join", "error", "JOIN without ON or USING"),
    "JOIN_CARTESIAN": ("join", "error", "Comma-separated tables with no join predicate"),
    "AGG_MIXED_NO_GROUP": ("aggregation", "error", "Aggregate and plain column in SELECT without GROUP BY"),
    "AGG_GROUPBY_MISSING": ("aggregation", "error", "Selected column is not in GROUP BY"),
    "WH_AGG_IN_WHERE": ("where_vs_having", "error", "Aggregate function used in WHERE"),
    "WH_HAVING_NO_AGG": ("where_vs_having", "warning", "HAVING condition without an aggregate"),
    "NULL_EQ_NULL": ("null_handling", "error", "Comparison to NULL with =, <> or !="),
    "NULL_NOT_IN_SUBQUERY": ("null_handling", "warning", "NOT IN (subquery) breaks when the subquery returns NULL"),
    "SUBQ_SCALAR_MULTIROW": ("subquery", "warning", "Scalar comparison with a sub-query that may return many rows"),
    "SUBQ_IN_MULTICOLUMN": ("subquery", "error", "IN (subquery) selects more than one column"),
    "SUBQ_DERIVED_NO_ALIAS": ("subquery", "error", "Derived table in FROM has no alias"),
    "LOGIC_AND_OR_PRECEDENCE": ("logic", "warning", "AND and OR mixed without parentheses"),
    "LOGIC_LIKE_NO_WILDCARD": ("logic", "warning", "LIKE pattern without % or _"),
    "LOGIC_EQ_WILDCARD": ("logic", "warning", "Equality comparison with a string containing %"),
    "LOGIC_BETWEEN_REVERSED": ("logic", "error", "BETWEEN bounds are in the wrong order"),
    "LOGIC_ALWAYS_TRUE": ("logic", "error", "x <> a OR x <> b is always true"),
    "LOGIC_ALWAYS_FALSE": ("logic", "error", "x = a AND x = b is never true"),
    "SEM_RESULT_MISMATCH": ("semantic", "error", "Query runs but returns a different result than the reference"),
    "SEM_EXEC_ERROR": ("semantic", "error", "Query fails to execute (no static rule explained it)"),
}

AGG_FUNCS = {"COUNT", "SUM", "AVG", "MIN", "MAX"}
COMPARISON_OPS = {"=", "<>", "!=", "<", ">", "<=", ">="}
SQL_KEYWORDS = {
    "SELECT", "FROM", "WHERE", "GROUP", "BY", "HAVING", "ORDER", "LIMIT", "OFFSET",
    "JOIN", "INNER", "LEFT", "RIGHT", "FULL", "OUTER", "CROSS", "NATURAL", "ON", "USING",
    "AS", "AND", "OR", "NOT", "IN", "IS", "NULL", "LIKE", "ILIKE", "BETWEEN", "EXISTS",
    "DISTINCT", "ALL", "ANY", "SOME", "UNION", "INTERSECT", "EXCEPT", "CASE", "WHEN",
    "THEN", "ELSE", "END", "ASC", "DESC", "TRUE", "FALSE", "WITH", "OVER", "PARTITION",
}
_CORE_KEYWORDS = ["SELECT", "FROM", "WHERE", "GROUP", "ORDER", "HAVING", "DISTINCT",
                  "INNER", "JOIN", "LIMIT", "BETWEEN"]
_TYPOS = {
    "selct": "SELECT", "slect": "SELECT", "sleect": "SELECT", "seelct": "SELECT", "selet": "SELECT",
    "form": "FROM", "frm": "FROM", "fro": "FROM", "fromm": "FROM",
    "wehre": "WHERE", "whre": "WHERE", "wher": "WHERE", "whera": "WHERE",
    "gruop": "GROUP", "grop": "GROUP", "gorup": "GROUP",
    "oder": "ORDER", "ordr": "ORDER", "ordre": "ORDER",
    "hvaing": "HAVING", "havng": "HAVING", "havin": "HAVING",
    "joni": "JOIN", "jion": "JOIN", "joinn": "JOIN",
    "iner": "INNER", "inenr": "INNER",
    "distint": "DISTINCT", "distict": "DISTINCT", "disctinct": "DISTINCT",
    "betwen": "BETWEEN", "beetween": "BETWEEN",
    "coutn": "COUNT", "cuont": "COUNT",
}

_TOKEN_RE = re.compile(
    r"""
    (?P<ws>\s+)
  | (?P<comment>--[^\n]*|/\*.*?(?:\*/|$))
  | (?P<string>'(?:[^']|'')*'?)
  | (?P<qident>"(?:[^"]|"")*"?)
  | (?P<number>\d+(?:\.\d+)?)
  | (?P<ident>[A-Za-z_][A-Za-z0-9_$]*)
  | (?P<op><>|!=|<=|>=|\|\||[=<>+\-*/%])
  | (?P<punct>[(),.;])
  | (?P<other>.)
    """,
    re.VERBOSE | re.DOTALL,
)


@dataclass
class Tok:
    kind: str   # ident, string, qident, number, op, punct, other
    text: str
    depth: int  # parenthesis depth; '(' and its matching ')' share the same depth

    @property
    def up(self) -> str:
        return self.text.upper()

    def kw(self, *words: str) -> bool:
        return self.kind == "ident" and self.text.upper() in words


@dataclass
class Hit:
    rule_id: str
    category: str
    severity: str
    message: str


def _hit(rule_id: str, message: str) -> Hit:
    category, severity, _ = RULES[rule_id]
    return Hit(rule_id, category, severity, message)


def tokenize(sql: str) -> list[Tok]:
    toks: list[Tok] = []
    depth = 0
    for m in _TOKEN_RE.finditer(sql):
        kind = m.lastgroup
        if kind in ("ws", "comment"):
            continue
        text = m.group()
        if kind == "punct" and text == "(":
            toks.append(Tok(kind, text, depth))
            depth += 1
        elif kind == "punct" and text == ")":
            depth -= 1
            toks.append(Tok(kind, text, depth))
        else:
            toks.append(Tok(kind, text, depth))
    return toks


# --------------------------------------------------------------------------- scopes
@dataclass
class Scope:
    start: int
    end: int
    depth: int
    toks: list[Tok]
    clauses: dict = field(default_factory=dict)      # own tokens only (depth == scope depth)
    clauses_all: dict = field(default_factory=dict)  # includes nested tokens

    def select_items(self) -> list[list[Tok]]:
        sel = list(self.clauses.get("SELECT", []))
        if sel and sel[0].kw("DISTINCT", "ALL"):
            sel = sel[1:]
        items: list[list[Tok]] = [[]]
        for t in sel:
            if t.kind == "punct" and t.text == ",":
                items.append([])
            else:
                items[-1].append(t)
        return items


def _split_clauses(sc: Scope) -> None:
    cur = None
    skip_by = False
    for k, t in enumerate(sc.toks):
        if t.depth == sc.depth and t.kind == "ident":
            u = t.up
            if u in ("SELECT", "FROM", "WHERE", "HAVING", "LIMIT", "OFFSET"):
                cur = u
                sc.clauses.setdefault(u, [])
                sc.clauses_all.setdefault(u, [])
                continue
            if u in ("GROUP", "ORDER"):
                nxt = next((x for x in sc.toks[k + 1:] if x.depth == sc.depth), None)
                if nxt is not None and nxt.kw("BY"):
                    cur = u
                    sc.clauses.setdefault(u, [])
                    sc.clauses_all.setdefault(u, [])
                    skip_by = True
                    continue
            if u == "BY" and skip_by:
                skip_by = False
                continue
        if cur is None:
            continue
        sc.clauses_all[cur].append(t)
        if t.depth == sc.depth:
            sc.clauses[cur].append(t)


def build_scopes(toks: list[Tok]) -> list[Scope]:
    scopes = []
    n = len(toks)
    for i, t in enumerate(toks):
        if not t.kw("SELECT"):
            continue
        d = t.depth
        j = i + 1
        while j < n:
            tj = toks[j]
            if tj.depth < d:
                break
            if tj.kind == "punct" and tj.text == ";":
                break
            if tj.depth == d and tj.kw("UNION", "INTERSECT", "EXCEPT"):
                break
            j += 1
        sc = Scope(i, j, d, toks[i:j])
        _split_clauses(sc)
        scopes.append(sc)
    return scopes


# --------------------------------------------------------------------------- helpers
def has_agg(tokens: list[Tok]) -> bool:
    """True if the (own-depth) tokens call an aggregate function that is not a window function."""
    for i, t in enumerate(tokens):
        if t.kind == "ident" and t.up in AGG_FUNCS and i + 1 < len(tokens) and tokens[i + 1].text == "(":
            close = next((k for k in range(i + 2, len(tokens)) if tokens[k].text == ")"), None)
            if close is not None and close + 1 < len(tokens) and tokens[close + 1].kw("OVER"):
                continue
            return True
    return False


def _is_name(t: Tok) -> bool:
    return t.kind == "ident" and t.up not in SQL_KEYWORDS


def parse_bare(item: list[Tok]):
    """Return (column, alias) if the SELECT/GROUP item is a plain column reference, else None."""
    toks = list(item)
    alias = None
    if len(toks) >= 2 and toks[-2].kw("AS") and toks[-1].kind == "ident":
        alias = toks[-1].text.lower()
        toks = toks[:-2]
    elif len(toks) == 2 and _is_name(toks[0]) and _is_name(toks[1]):
        alias = toks[1].text.lower()
        toks = toks[:1]
    elif len(toks) == 4 and _is_name(toks[0]) and toks[1].text == "." and _is_name(toks[2]) and _is_name(toks[3]):
        alias = toks[3].text.lower()
        toks = toks[:3]
    if len(toks) == 1:
        if _is_name(toks[0]):
            return toks[0].text.lower(), alias
        if toks[0].text == "*":
            return "*", alias
    if len(toks) == 3 and toks[1].text == ".":
        if _is_name(toks[0]) and _is_name(toks[2]):
            return toks[2].text.lower(), alias
        if _is_name(toks[0]) and toks[2].text == "*":
            return "*", alias
    return None


def parse_ref(toks: list[Tok], i: int):
    """Parse ident or ident.ident at i. Returns (text, qualifier, next_index) or None."""
    if i < len(toks) and _is_name(toks[i]):
        if i + 2 < len(toks) and toks[i + 1].text == "." and _is_name(toks[i + 2]):
            return f"{toks[i].text}.{toks[i + 2].text}".lower(), toks[i].text.lower(), i + 3
        return toks[i].text.lower(), None, i + 1
    return None


def has_join_predicate(tokens: list[Tok]) -> bool:
    for i in range(len(tokens)):
        a = parse_ref(tokens, i)
        if not a:
            continue
        j = a[2]
        if j < len(tokens) and tokens[j].text == "=":
            b = parse_ref(tokens, j + 1)
            if b and a[0] != b[0]:
                return True
    return False


def match_close(toks: list[Tok], i: int):
    d = toks[i].depth
    for j in range(i + 1, len(toks)):
        if toks[j].kind == "punct" and toks[j].text == ")" and toks[j].depth == d:
            return j
    return None


@dataclass
class Query:
    sql: str
    toks: list[Tok]
    scopes: list[Scope]
    scope_at: dict
    typos: dict  # token index -> suggested keyword


def keyword_typos(toks: list[Tok]) -> dict:
    found = {}
    for i, t in enumerate(toks):
        if t.kind != "ident":
            continue
        low, up = t.text.lower(), t.up
        if up in SQL_KEYWORDS or up in AGG_FUNCS:
            continue
        if i > 0 and toks[i - 1].text == ".":
            continue
        if i + 1 < len(toks) and toks[i + 1].text in ("(", "."):
            continue
        fix = _TYPOS.get(low)
        if not fix and len(low) >= 4:
            m = difflib.get_close_matches(up, _CORE_KEYWORDS, n=1, cutoff=0.85)
            if m and abs(len(m[0]) - len(up)) <= 1 and not up.startswith(m[0]) and not m[0].startswith(up):
                fix = m[0]
        if fix:
            found[i] = fix
    return found


def prepare(sql: str) -> Query:
    toks = tokenize(sql)
    scopes = build_scopes(toks)
    return Query(sql, toks, scopes, {s.start: s for s in scopes}, keyword_typos(toks))


# --------------------------------------------------------------------------- rules
def r_quote(q: Query):
    for t in q.toks:
        if t.kind in ("string", "qident"):
            qc = "'" if t.kind == "string" else '"'
            if not (len(t.text) >= 2 and t.text.endswith(qc) and t.text.count(qc) % 2 == 0):
                yield _hit("SYN_QUOTE", f"A quote ({qc}) is opened but never closed: {t.text[:25]}...")
                return


def r_paren(q: Query):
    if any(h for h in r_quote(q)):
        return  # an open quote swallows the rest of the query; paren count would be meaningless
    depth, negative = 0, False
    for t in q.toks:
        if t.kind == "punct" and t.text == "(":
            depth += 1
        elif t.kind == "punct" and t.text == ")":
            depth -= 1
            negative = negative or depth < 0
    if depth != 0 or negative:
        yield _hit("SYN_PAREN", "Parentheses do not match: every '(' needs a closing ')'.")


def r_trailing_comma(q: Query):
    stop = {"FROM", "WHERE", "GROUP", "ORDER", "HAVING", "LIMIT", "UNION"}
    for i, t in enumerate(q.toks):
        if t.kind == "punct" and t.text == ",":
            nxt = q.toks[i + 1] if i + 1 < len(q.toks) else None
            if nxt is None or nxt.text in (")", ";") or (nxt.kind == "ident" and nxt.up in stop):
                yield _hit("SYN_TRAILING_COMMA", "There is a comma with nothing after it; remove the extra comma before the next keyword.")
                return


def r_keyword_typo(q: Query):
    for i, fix in q.typos.items():
        yield _hit("SYN_KEYWORD_TYPO", f"'{q.toks[i].text}' looks like a misspelling of {fix}.")
        return


def r_missing_comma(q: Query):
    typo_pos = set(q.typos)
    for sc in q.scopes:
        base = sc.start
        # map own select tokens back to indexes to skip typo tokens
        sel_start = None
        for k, t in enumerate(sc.toks):
            if t.depth == sc.depth and t.kw("SELECT"):
                sel_start = k
                break
        if sel_start is None:
            continue
        for item in sc.select_items():
            if not item or any(t.kind == "ident" and t.up in SQL_KEYWORDS for t in item):
                continue
            if any(t.kind not in ("ident",) and t.text != "." for t in item):
                continue
            if any(t.kind == "ident" and any(q.toks[ix] is t for ix in typo_pos) for t in item):
                continue
            units, qualified_after_first, i = 0, False, 0
            while i < len(item):
                if not _is_name(item[i]):
                    break
                units += 1
                qualified = False
                if i + 2 < len(item) and item[i + 1].text == "." and _is_name(item[i + 2]):
                    qualified = True
                    i += 3
                else:
                    i += 1
                if units > 1 and qualified:
                    qualified_after_first = True
            if i == len(item) and (units >= 3 or (units >= 2 and qualified_after_first)):
                yield _hit("SYN_MISSING_COMMA", "Two column names sit next to each other in the SELECT list; separate them with a comma.")
                return


def r_double_quote(q: Query):
    for i, t in enumerate(q.toks):
        if t.kind == "qident" and i > 0:
            p = q.toks[i - 1]
            if (p.kind == "op" and p.text in COMPARISON_OPS) or p.kw("LIKE", "ILIKE"):
                yield _hit("SYN_DOUBLE_QUOTED_STRING", f"{t.text} uses double quotes, which name a column in standard SQL; use single quotes for text values.")
                return


def r_between(q: Query):
    toks = q.toks
    for i, t in enumerate(toks):
        if not t.kw("BETWEEN"):
            continue
        d = t.depth
        ok = False
        for j in range(i + 1, len(toks)):
            tj = toks[j]
            if tj.depth < d:
                break
            if tj.depth == d and tj.kw("AND"):
                ok = True
                break
            if tj.depth == d and tj.kw("OR", "WHERE", "GROUP", "ORDER", "HAVING", "LIMIT"):
                break
        if not ok:
            yield _hit("SYN_BETWEEN_NO_AND", "BETWEEN needs the form: x BETWEEN low AND high.")
            return
        if (i + 3 < len(toks) and toks[i + 1].kind == "number" and toks[i + 2].kw("AND")
                and toks[i + 3].kind == "number" and float(toks[i + 1].text) > float(toks[i + 3].text)):
            yield _hit("LOGIC_BETWEEN_REVERSED", f"BETWEEN {toks[i + 1].text} AND {toks[i + 3].text} is empty; the lower bound must come first.")
            return


def r_join_no_on(q: Query):
    for sc in q.scopes:
        frm = sc.clauses.get("FROM", [])
        for k, t in enumerate(frm):
            if not t.kw("JOIN"):
                continue
            if any(x.kw("CROSS", "NATURAL") for x in frm[max(0, k - 2):k]):
                continue
            found = False
            for m in range(k + 1, len(frm)):
                if frm[m].kw("JOIN"):
                    break
                if frm[m].kw("ON", "USING"):
                    found = True
                    break
            if not found:
                yield _hit("JOIN_NO_ON", "A JOIN has no ON condition, so every row is paired with every row (Cartesian product).")
                return


def r_cartesian(q: Query):
    for sc in q.scopes:
        frm = sc.clauses.get("FROM", [])
        if any(t.kind == "punct" and t.text == "," for t in frm):
            where_all = sc.clauses_all.get("WHERE", [])
            if not has_join_predicate(where_all):
                yield _hit("JOIN_CARTESIAN", "Several tables are listed in FROM but WHERE does not connect them (e.g. a.id = b.a_id).")
                return


def r_aggregation(q: Query):
    for sc in q.scopes:
        items = sc.select_items()
        if not items or not any(items):
            continue
        agg = [has_agg(it) for it in items]
        bare = [parse_bare(it) if not a else None for it, a in zip(items, agg)]
        group = sc.clauses.get("GROUP")
        if group is None:
            if any(agg) and any(b is not None for b in bare):
                yield _hit("AGG_MIXED_NO_GROUP", "SELECT mixes an aggregate with a plain column but there is no GROUP BY.")
                return
            continue
        group_items: list[list[Tok]] = [[]]
        for t in group:
            if t.kind == "punct" and t.text == ",":
                group_items.append([])
            else:
                group_items[-1].append(t)
        grouped: set[str] = set()
        for gi in group_items:
            if len(gi) == 1 and gi[0].kind == "number" and gi[0].text.isdigit():
                pos = int(gi[0].text) - 1
                if 0 <= pos < len(items):
                    b = parse_bare(items[pos])
                    if b:
                        grouped.update(x for x in b if x)
                continue
            b = parse_bare(gi)
            if b:
                grouped.update(x for x in b if x)
        for b in bare:
            if b is None:
                continue
            col, alias = b
            if col == "*" or (col not in grouped and (alias is None or alias not in grouped)):
                yield _hit("AGG_GROUPBY_MISSING", f"'{col}' is selected but is neither aggregated nor listed in GROUP BY.")
                return


def r_where_having(q: Query):
    for sc in q.scopes:
        if has_agg(sc.clauses.get("WHERE", [])):
            yield _hit("WH_AGG_IN_WHERE", "WHERE filters rows before grouping, so it cannot use an aggregate; use HAVING.")
            return
    for sc in q.scopes:
        hv = sc.clauses.get("HAVING")
        if hv and not has_agg(hv):
            yield _hit("WH_HAVING_NO_AGG", "HAVING without an aggregate is usually a WHERE condition.")
            return


def r_null(q: Query):
    toks = q.toks
    for i, t in enumerate(toks):
        if t.kind == "op" and t.text in ("=", "<>", "!="):
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            prv = toks[i - 1] if i > 0 else None
            if (nxt is not None and nxt.kw("NULL")) or (prv is not None and prv.kw("NULL")):
                yield _hit("NULL_EQ_NULL", "Nothing equals NULL, not even NULL; use IS NULL or IS NOT NULL.")
                break
    for i in range(len(toks) - 3):
        if toks[i].kw("NOT") and toks[i + 1].kw("IN") and toks[i + 2].text == "(" and toks[i + 3].kw("SELECT"):
            yield _hit("NULL_NOT_IN_SUBQUERY", "If the sub-query returns a NULL, NOT IN returns no rows; prefer NOT EXISTS.")
            break


def r_subqueries(q: Query):
    toks = q.toks
    seen = set()
    for i, t in enumerate(toks):
        if not (t.kind == "punct" and t.text == "(" and i + 1 < len(toks) and toks[i + 1].kw("SELECT")):
            continue
        sub = q.scope_at.get(i + 1)
        prev = toks[i - 1] if i > 0 else None
        prev2 = toks[i - 2] if i > 1 else None
        if sub is not None and prev is not None:
            if prev.kind == "op" and prev.text in COMPARISON_OPS and "SUBQ_SCALAR_MULTIROW" not in seen:
                if not (has_agg(sub.clauses.get("SELECT", [])) or "LIMIT" in sub.clauses):
                    seen.add("SUBQ_SCALAR_MULTIROW")
                    yield _hit("SUBQ_SCALAR_MULTIROW", "A sub-query used with a comparison operator must return one row (use an aggregate, LIMIT 1, or IN).")
            if prev.kw("IN") and not (prev2 is not None and prev2.text == ")") and "SUBQ_IN_MULTICOLUMN" not in seen:
                if len([it for it in sub.select_items() if it]) > 1:
                    seen.add("SUBQ_IN_MULTICOLUMN")
                    yield _hit("SUBQ_IN_MULTICOLUMN", "The sub-query after IN must return exactly one column.")
            if prev.kw("FROM", "JOIN") and "SUBQ_DERIVED_NO_ALIAS" not in seen:
                j = match_close(toks, i)
                nxt = toks[j + 1] if j is not None and j + 1 < len(toks) else None
                if nxt is None or not (nxt.kw("AS") or _is_name(nxt)):
                    seen.add("SUBQ_DERIVED_NO_ALIAS")
                    yield _hit("SUBQ_DERIVED_NO_ALIAS", "A sub-query in FROM needs an alias, e.g. (SELECT ...) AS t.")


def r_precedence(q: Query):
    for sc in q.scopes:
        has_and = has_or = pending = False
        for t in sc.clauses.get("WHERE", []):
            if t.kw("BETWEEN"):
                pending = True
            elif t.kw("AND"):
                if pending:
                    pending = False
                else:
                    has_and = True
            elif t.kw("OR"):
                has_or = True
        if has_and and has_or:
            yield _hit("LOGIC_AND_OR_PRECEDENCE", "AND binds tighter than OR; add parentheses to make the intended grouping explicit.")
            return


def r_like(q: Query):
    toks = q.toks
    for i, t in enumerate(toks):
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if t.kw("LIKE", "ILIKE") and nxt is not None and nxt.kind == "string" and "%" not in nxt.text and "_" not in nxt.text:
            yield _hit("LOGIC_LIKE_NO_WILDCARD", f"LIKE {nxt.text} has no % or _, so it behaves like =; add a wildcard such as 'A%'.")
            break
    for i, t in enumerate(toks):
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if t.kind == "op" and t.text == "=" and nxt is not None and nxt.kind == "string" and "%" in nxt.text:
            yield _hit("LOGIC_EQ_WILDCARD", "= does not expand %; use LIKE for pattern matching.")
            break


def r_contradiction(q: Query):
    toks = q.toks
    lit = ("string", "number")
    for i in range(len(toks)):
        a = parse_ref(toks, i)
        if not a:
            continue
        j = a[2]
        if j + 3 >= len(toks):
            continue
        op, v1, joiner = toks[j], toks[j + 1], toks[j + 2]
        if v1.kind not in lit or op.kind != "op":
            continue
        b = parse_ref(toks, j + 3)
        if not b or b[0] != a[0]:
            continue
        k = b[2]
        if k + 1 >= len(toks):
            continue
        op2, v2 = toks[k], toks[k + 1]
        if v2.kind not in lit or v2.text == v1.text:
            continue
        if op.text in ("<>", "!=") and op2.text in ("<>", "!=") and joiner.kw("OR"):
            yield _hit("LOGIC_ALWAYS_TRUE", f"'{a[0]} <> {v1.text} OR {a[0]} <> {v2.text}' is true for every row; you probably need AND.")
            return
        if op.text == "=" and op2.text == "=" and joiner.kw("AND"):
            yield _hit("LOGIC_ALWAYS_FALSE", f"'{a[0]} = {v1.text} AND {a[0]} = {v2.text}' can never be true; you probably need OR or IN.")
            return


ALL_RULES = [r_quote, r_paren, r_trailing_comma, r_keyword_typo, r_missing_comma, r_double_quote,
             r_between, r_join_no_on, r_cartesian, r_aggregation, r_where_having, r_null,
             r_subqueries, r_precedence, r_like, r_contradiction]


def check(sql: str) -> list[Hit]:
    """Run every rule on one query; returns hits (at most one per rule_id)."""
    q = prepare(sql)
    hits: dict[str, Hit] = {}
    for rule in ALL_RULES:
        for h in rule(q):
            hits.setdefault(h.rule_id, h)
    return list(hits.values())


def categories_of(hits: list[Hit]) -> list[str]:
    return [c for c in CATEGORIES if any(h.category == c for h in hits)]


def rules_markdown() -> str:
    lines = ["| Rule | Category | Severity | What it detects |", "|---|---|---|---|"]
    for rid, (cat, sev, desc) in RULES.items():
        lines.append(f"| `{rid}` | {cat} | {sev} | {desc} |")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sql", help="SQL text to check (reads stdin if omitted)")
    ap.add_argument("--list-rules", action="store_true", help="print the rule table as Markdown")
    args = ap.parse_args(argv)
    if args.list_rules:
        print(rules_markdown())
        return 0
    sql = args.sql if args.sql is not None else sys.stdin.read()
    hits = check(sql)
    if not hits:
        print("No problems found by the static rules.")
        return 0
    for h in hits:
        print(f"[{h.severity.upper():7}] {h.category:15} {h.rule_id}: {h.message}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
