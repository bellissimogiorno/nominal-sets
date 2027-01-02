"""A deliberately small SQL dialect for comparing local table aliases.

Each SELECT has one FROM table, at most one inner or left join, and an
optional WHERE. Projections are qualified columns or unsigned integers,
optionally labelled [AS] name. Use AS for MATCH, GLOB and REGEXP output labels.
Predicates are ANDs of equalities, with nested EXISTS also allowed in WHERE.
An optional schema supplies column names for SQLite-style lookup. The checker never executes SQL.

See ../../docs/ALIASES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/ALIASES.md
"""
from collections.abc import Mapping
import re

from .core import Binder, ExpectationError, Scope, Unsupported, Use, assert_terms


_WORD = re.compile(r"[a-zA-Z_][a-zA-Z_0-9]*")
_TOKEN = re.compile(r"[a-zA-Z_0-9]+|[^ \t\r\n\f]")
_RESERVED = set("""
    ADD ALL ALTER AND AS ASC AUTOINCREMENT BETWEEN BY CASE CAST CHECK COLLATE
    COMMIT CONSTRAINT CREATE CROSS CURRENT_DATE CURRENT_TIME CURRENT_TIMESTAMP
    DEFAULT DEFERRABLE DELETE DESC DISTINCT DROP ELSE END ESCAPE EXCEPT EXISTS
    FALSE FETCH FOREIGN FROM FULL GROUP HAVING IN INDEX INDEXED INNER INSERT
    INTERSECT INTO IS ISNULL JOIN LATERAL LEFT LIKE LIMIT NATURAL NOT NOTHING
    NOTNULL NULL OFFSET ON OR ORDER OUTER OVER PRIMARY RAISE RECURSIVE REFERENCES
    RETURNING RIGHT SELECT SET TABLE THEN TO TRANSACTION TRUE UNION UNIQUE UPDATE
    USING VALUES WHEN WHERE WINDOW WITH
""".split())


def _schema(schema):
    """Validate once so both sides see the same column sets."""
    if schema is None:
        return None
    if not isinstance(schema, Mapping) or not schema:
        raise Unsupported("Expected a nonempty mapping of tables to column lists")

    def key(name, seen):
        if not isinstance(name, str) or not _WORD.fullmatch(name):
            raise Unsupported(f"Invalid schema identifier {name!r}")
        if name.lower() in seen:
            raise Unsupported(f"Duplicate schema identifier {name!r}")
        return name.lower()

    tables = {}
    for table, columns in schema.items():
        if not isinstance(columns, (list, tuple, set, frozenset)) or not columns:
            raise Unsupported(f"Expected a nonempty list of columns for {table!r}")
        names = set()
        for column in columns:
            names.add(key(column, names))
        tables[key(table, tables)] = names
    return tables


class _Parser:
    def __init__(self, source, schema):
        if not isinstance(source, str) or not source.isascii() or len(source) > 8192:
            raise Unsupported("Expected at most 8192 characters of ASCII SQL")
        self.schema = schema
        self.aliases = []
        self.tokens = _TOKEN.findall(source)
        # The final empty token marks end of input. Lexing only accepts
        # ASCII, so the keyword comparison needs no further character check.
        self.tokens.append("")
        self.index = 0

    def parse(self):
        term = self.select({}, 0)
        self.take(";")
        if self.token:
            raise Unsupported(f"Unexpected SQL token {self.token!r}")
        return term

    @property
    def token(self):
        return self.tokens[self.index]

    def take(self, word):
        if self.token.upper() == word:
            self.index += 1
            return True
        return False

    def expect(self, word):
        if not self.take(word):
            raise Unsupported(f"Expected {word} at token {self.index + 1}")

    def is_name(self):
        return _WORD.fullmatch(self.token) and self.token.upper() not in _RESERVED

    def name(self):
        if not self.is_name():
            raise Unsupported(f"Expected an unquoted identifier at token {self.index + 1}")
        value = self.token
        self.index += 1
        return value

    def value(self):
        if re.fullmatch("[0-9]{1,9}", self.token):
            number = self.token
            self.index += 1
            return ("integer", number)
        pos = self.index + 1
        alias = self.name()
        if not self.take("."):
            raise Unsupported(f"Expected a qualified column such as a.id at token {pos}, got {alias!r}")
        return ("column", alias, self.name(), pos)

    def resolve(self, value, environment):
        if value[0] == "integer":
            return value
        _, qualifier, field, pos = value
        if field.lower() in {"rowid", "_rowid_", "oid"}:
            raise Unsupported(f"SQLite row identifiers are outside this check: {field!r}")
        sources = environment.get(qualifier.lower())
        if not sources:
            raise Unsupported(f"Unknown table or alias {qualifier!r}")
        # In SQLite a matching inner alias lacking this column can leave
        # the use bound to an outer table. A spelling alone is insufficient.
        if self.schema is None and len({table for table, _ in sources}) > 1:
            raise Unsupported(f"Supply a schema to resolve shadowed {qualifier}.{field}")
        for table, target in sources:
            if self.schema is None or field.lower() in self.schema[table]:
                return ("column", Use(target, f"{qualifier}.{field} at token {pos}"), field)
        raise Unsupported(f"Unknown qualified column {qualifier}.{field}")

    def predicates(self, env, depth, allow_exists, groups=0):
        if groups > 16:
            raise Unsupported("Predicate grouping exceeds sixteen levels")
        parts = []
        while True:
            if self.take("("):
                # AND is the only connective. Redundant grouping is immaterial.
                parts.extend(self.predicates(env, depth, allow_exists, groups + 1))
                self.expect(")")
            elif allow_exists and self.take("EXISTS"):
                self.expect("(")
                parts.append(("exists", self.select(env, depth + 1)))
                self.expect(")")
            else:
                left = self.resolve(self.value(), env)
                self.expect("=")
                right = self.resolve(self.value(), env)
                parts.append(("=", left, right))
            if not self.take("AND"):
                return tuple(parts)

    def table(self, local, outer):
        table = self.name()
        if self.schema is not None and table.lower() not in self.schema:
            raise Unsupported(f"Missing table {table!r} in schema")
        alias = table
        if self.take("AS") or self.is_name():
            alias = self.name()
            self.aliases.append(alias)
        if alias.lower() in local:
            raise Unsupported(f"Duplicate alias {alias!r} in the same SELECT")
        binder = Binder(f"table {table} as", alias)
        local[alias.lower()] = ((table.lower(), binder),) + outer.get(alias.lower(), ())
        return table

    def select(self, outer, depth):
        if depth > 8:
            raise Unsupported("EXISTS nesting exceeds eight levels")
        self.expect("SELECT")
        # Projection precedes FROM in the text. Resolve it only once all
        # the binders of this SELECT are known.
        projection = []
        while True:
            value = self.value()
            # SQLite parses these bare words as infix operators. They can
            # still be legal labels after AS, or table aliases in FROM.
            explicit = self.take("AS")
            if not explicit and self.token.upper() in {"GLOB", "MATCH", "REGEXP"}:
                raise Unsupported(f"Use AS before the output label {self.token!r}")
            label = self.name() if explicit or self.is_name() else ""
            projection.append((value, label))
            if not self.take(","):
                break
        self.expect("FROM")
        local = {}
        table = self.table(local, outer)
        if self.take("LEFT"):
            self.take("OUTER")
            kind = "left"
        elif self.take("INNER") or self.token.upper() == "JOIN":
            kind = "inner"
        else:
            kind = None
        if kind:
            self.expect("JOIN")
            second = self.table(local, outer)
            self.expect("ON")
        # The join, projections and WHERE see the same declarations.
        env = outer | local
        join = ("join", kind, second, self.predicates(env, depth, False)) if kind else ()
        columns = tuple((self.resolve(v, env), label) for v, label in projection)
        where = self.predicates(env, depth, True) if self.take("WHERE") else ()
        body = ("select", columns, ("from", table), join, ("where", where))
        # Ordered occurrences distinguish two roles of the same base table.
        for sources in reversed(local.values()):
            body = Scope(sources[0][1], body)
        return body


def parse_sql(source: str, *, schema=None):
    """Resolve a small SELECT using optional SQLite-style table and column lookup."""
    return _Parser(source, _schema(schema)).parse()


def assert_sql_bindings(before, after, *, expected=None, engine="nominal",
                        schema=None, require_unaliased=False):
    """Compare table occurrences in two SELECTs, preserving explicit output labels.

    Use explicit labels for stable result names. The database chooses the
    names of unlabelled expressions. Validate both queries separately.
    Supply a complete mapping of table names to column lists for SQLite-style
    resolution of a qualifier shared by nested tables. Without a schema these
    ambiguous reads are unsupported. 'expected' checks effective qualifiers in
    order. 'require_unaliased' forbids any explicit table alias in the result.
    """
    if not isinstance(require_unaliased, bool):
        raise TypeError("require_unaliased must be a Boolean")
    tables = _schema(schema)
    left = _Parser(before, tables).parse()
    right = _Parser(after, tables)
    assert_terms(left, right.parse(), expected=expected, engine=engine)
    if require_unaliased and right.aliases:
        raise ExpectationError(f"Expected no table aliases, found {right.aliases!r}")
