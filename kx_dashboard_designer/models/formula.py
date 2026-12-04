"""Formula conditions: a small, closed expression language compiled to SQL.

A widget may narrow its records with a formula such as

    price_unit * product_uom_qty > 50000 and state == 'sale'
    product_id.product_tmpl_id.list_price - price_unit >= 10 or not is_downpayment

Nothing here is ever evaluated as Python: the text is read by a tokenizer and a
recursive-descent parser that know only the constructs listed below; anything
else is refused with the position it was found at. The tree is checked against
the model (every field exists, is stored, is readable by the user, and is used
with the type it has), then compiled to one SQL expression with
``odoo.tools.SQL`` - every value a parameter, every column through the model's
own ``_field_to_sql`` - and handed to the ORM as ``Domain.custom``. The ORM
then adds the user's access rights and record rules exactly as for any other
condition, and the records are filtered by PostgreSQL, never read into Python.

The language:

- numbers (``10``, ``2.5``), text in quotes (``'sale'``), ``true``/``false``;
- fields of the model, and of models reached through many-to-one fields
  (``product_id.categ_id.name``), at most MAX_HOPS steps;
- ``+ - * /`` on numbers (a division by zero gives "no value", so the row does
  not match), unary minus, parentheses;
- ``== != > < >= <=`` (``=`` and ``<>`` are accepted too): numbers with
  numbers, dates with dates or ``'2026-01-31'``, text and choices with text
  (``==``/``!=`` only), yes/no with ``true``/``false``, a record field with
  its id (``partner_id == 7``);
- ``and``, ``or``, ``not`` (also ``&&``, ``||``, ``!``), on conditions or
  yes/no fields.

Empty values: an unset number counts as 0 and an unset yes/no as no - as Odoo
shows them; an unset text, choice or date is "no value", which only ``!=``
matches.
"""

import re
from datetime import date, datetime

from odoo.exceptions import ValidationError
from odoo.orm.domains import Domain
from odoo.tools import SQL

MAX_LENGTH = 2000
MAX_NODES = 200
MAX_DEPTH = 40
#: Many-to-one steps a formula field may take from the widget's model.
MAX_HOPS = 3

NUMBER_TYPES = frozenset({'integer', 'float', 'monetary'})
TEXT_TYPES = frozenset({'char', 'text', 'selection'})
#: Field types a formula may read, and the formula type each one has.
FIELD_KINDS = {
    'integer': 'number', 'float': 'number', 'monetary': 'number',
    'char': 'text', 'text': 'text', 'selection': 'text',
    'boolean': 'bool', 'date': 'date', 'datetime': 'datetime',
    'many2one': 'record',
}
KIND_LABELS = {
    'number': 'a number', 'text': 'text', 'bool': 'a yes/no value',
    'date': 'a date', 'datetime': 'a date and time', 'record': 'a record',
}

_TOKEN = re.compile(r"""
    (?P<space>\s+)
  | (?P<number>\d+(?:\.\d+)?|\.\d+)
  | (?P<string>'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)
  | (?P<op>==|!=|<>|>=|<=|&&|\|\||[-+*/()<>=!])
""", re.VERBOSE)

_KEYWORDS = {'and': 'and', 'or': 'or', 'not': 'not', 'true': 'true', 'false': 'false'}
_SYMBOLS = {'&&': 'and', '||': 'or', '!': 'not', '=': '==', '<>': '!='}
_COMPARE = ('==', '!=', '>', '<', '>=', '<=')
_SQL_COMPARE = {'>': '>', '<': '<', '>=': '>=', '<=': '<='}


class FormulaError(ValidationError):
    """A formula that cannot be read or does not fit the model, in words."""


def tokenize(text, env):
    if not isinstance(text, str):
        raise FormulaError(env._("A formula is text."))
    if len(text) > MAX_LENGTH:
        raise FormulaError(env._("A formula is at most %(max)s characters long.", max=MAX_LENGTH))
    tokens, position = [], 0
    while position < len(text):
        match = _TOKEN.match(text, position)
        if not match:
            raise FormulaError(env._(
                "The formula cannot be read at character %(pos)s: %(text)s",
                pos=position + 1, text=text[position:position + 12]))
        kind = match.lastgroup
        value = match.group()
        if kind == 'name' and value.lower() in _KEYWORDS:
            kind, value = 'keyword', _KEYWORDS[value.lower()]
        elif kind == 'op' and value in _SYMBOLS:
            value = _SYMBOLS[value]
            kind = 'keyword' if value in ('and', 'or', 'not') else 'op'
        if kind != 'space':
            tokens.append((kind, value, position + 1))
        position = match.end()
    tokens.append(('end', '', len(text) + 1))
    return tokens


class _Parser:
    """Recursive descent over the tokens, building plain tuples:

    ('num', value) ('str', value) ('bool', value) ('field', path)
    ('neg', node) ('arith', op, left, right) ('cmp', op, left, right)
    ('not', node) ('and', left, right) ('or', left, right)
    """

    def __init__(self, tokens, env):
        self.tokens = tokens
        self.index = 0
        self.nodes = 0
        self.env = env

    @property
    def current(self):
        return self.tokens[self.index]

    def error(self, message, token=None):
        token = token or self.current
        where = self.env._("at the end") if token[0] == 'end' else self.env._(
            "at character %(pos)s (%(text)s)", pos=token[2], text=token[1])
        return FormulaError('%s %s' % (message, where))

    def take(self, kind, value=None):
        token = self.current
        if token[0] == kind and (value is None or token[1] == value):
            self.index += 1
            return token
        return None

    def node(self, *parts, depth=0):
        self.nodes += 1
        if self.nodes > MAX_NODES or depth > MAX_DEPTH:
            raise FormulaError(self.env._("The formula is too long or too deeply nested."))
        return parts

    def parse(self):
        if self.current[0] == 'end':
            raise FormulaError(self.env._("The formula is empty."))
        tree = self.or_expr(0)
        if self.current[0] != 'end':
            raise self.error(self.env._("Unexpected"))
        return tree

    def or_expr(self, depth):
        left = self.and_expr(depth + 1)
        while self.take('keyword', 'or'):
            left = self.node('or', left, self.and_expr(depth + 1), depth=depth)
        return left

    def and_expr(self, depth):
        left = self.not_expr(depth + 1)
        while self.take('keyword', 'and'):
            left = self.node('and', left, self.not_expr(depth + 1), depth=depth)
        return left

    def not_expr(self, depth):
        if self.take('keyword', 'not'):
            return self.node('not', self.not_expr(depth + 1), depth=depth)
        return self.compare(depth + 1)

    def compare(self, depth):
        left = self.additive(depth + 1)
        token = self.current
        if token[0] == 'op' and token[1] in _COMPARE:
            self.index += 1
            right = self.additive(depth + 1)
            nxt = self.current
            if nxt[0] == 'op' and nxt[1] in _COMPARE:
                raise self.error(self.env._(
                    "Comparisons cannot be chained; join them with and"), nxt)
            return self.node('cmp', token[1], left, right, depth=depth)
        return left

    def additive(self, depth):
        left = self.multiplicative(depth + 1)
        while self.current[0] == 'op' and self.current[1] in ('+', '-'):
            op = self.current[1]
            self.index += 1
            left = self.node('arith', op, left, self.multiplicative(depth + 1), depth=depth)
        return left

    def multiplicative(self, depth):
        left = self.unary(depth + 1)
        while self.current[0] == 'op' and self.current[1] in ('*', '/'):
            op = self.current[1]
            self.index += 1
            left = self.node('arith', op, left, self.unary(depth + 1), depth=depth)
        return left

    def unary(self, depth):
        if self.take('op', '-'):
            return self.node('neg', self.unary(depth + 1), depth=depth)
        if self.take('op', '+'):
            return self.unary(depth + 1)
        return self.primary(depth + 1)

    def primary(self, depth):
        token = self.current
        if self.take('number'):
            return self.node('num', float(token[1]) if '.' in token[1] else int(token[1]), depth=depth)
        if self.take('string'):
            raw = token[1][1:-1]
            return self.node('str', re.sub(r'\\(.)', r'\1', raw), depth=depth)
        if self.take('keyword', 'true'):
            return self.node('bool', True, depth=depth)
        if self.take('keyword', 'false'):
            return self.node('bool', False, depth=depth)
        if self.take('name'):
            if self.current[0] == 'op' and self.current[1] == '(':
                # A function: sum(field), count(), ... - only a measure
                # formula accepts them (measures.py); a filter refuses them.
                self.index += 1
                argument = None
                if self.current[0] == 'name':
                    argument = self.current[1]
                    self.index += 1
                if not self.take('op', ')'):
                    raise self.error(self.env._(
                        "%(name)s( takes one field and a closing parenthesis",
                        name=token[1]))
                return self.node('call', token[1].lower(), argument, depth=depth)
            return self.node('field', token[1], depth=depth)
        if self.take('op', '('):
            inner = self.or_expr(depth + 1)
            if not self.take('op', ')'):
                raise self.error(self.env._("A closing parenthesis is missing"))
            return inner
        raise self.error(self.env._("A value, a field or a parenthesis was expected"))


def parse(text, env):
    """The formula's tree, or FormulaError saying where it went wrong."""
    return _Parser(tokenize(text, env), env).parse()


# --------------------------------------------------------------- checking

def resolve_field(env, model_name, path):
    """``(models, fields)`` along ``path``: every step a stored many-to-one,
    the last a stored field of a type a formula reads."""
    names = path.split('.')
    if len(names) > MAX_HOPS + 1:
        raise FormulaError(env._(
            "%(path)s goes more than %(hops)s steps away.", path=path, hops=MAX_HOPS))
    model = env[model_name]
    chain = []
    for position, name in enumerate(names):
        field = model._fields.get(name)
        if field is None:
            raise FormulaError(env._(
                "%(model)s has no field %(field)s (in %(path)s).",
                model=model._name, field=name, path=path))
        if not field.store:
            raise FormulaError(env._(
                "%(field)s on %(model)s is not stored, so a formula cannot use it.",
                field=name, model=model._name))
        last = position == len(names) - 1
        if not last:
            if field.type != 'many2one':
                raise FormulaError(env._(
                    "%(field)s on %(model)s is not a many-to-one field; a formula can "
                    "only go through those (%(path)s).", field=name, model=model._name, path=path))
            chain.append((model, field))
            model = env[field.comodel_name]
            continue
        if field.type not in FIELD_KINDS:
            raise FormulaError(env._(
                "%(field)s is a %(type)s field; a formula reads numbers, text, choices, "
                "dates, yes/no and record fields.", field=path, type=field.type))
        chain.append((model, field))
    return chain


def check(tree, env, model_name):
    """The type of ``tree`` on ``model_name``; FormulaError if it does not fit.
    Also the gate for what the compiler accepts: it compiles only checked trees."""
    kind = tree[0]
    if kind == 'num':
        return 'number'
    if kind == 'str':
        return 'literal'
    if kind == 'bool':
        return 'bool'
    if kind == 'field':
        field = resolve_field(env, model_name, tree[1])[-1][1]
        return FIELD_KINDS[field.type]
    if kind == 'neg':
        if check(tree[1], env, model_name) != 'number':
            raise FormulaError(env._("Only a number can be negative."))
        return 'number'
    if kind == 'arith':
        for side in tree[2:]:
            if check(side, env, model_name) != 'number':
                raise FormulaError(env._(
                    "%(op)s works on numbers only: %(side)s is not one.",
                    op=tree[1], side=describe(side)))
        return 'number'
    if kind in ('and', 'or', 'not'):
        for side in tree[1:]:
            if check(side, env, model_name) != 'bool':
                raise FormulaError(env._(
                    "%(op)s joins conditions (or yes/no fields): %(side)s is not one.",
                    op=kind, side=describe(side)))
        return 'bool'
    if kind == 'cmp':
        _check_comparison(tree, env, model_name)
        return 'bool'
    if kind == 'call':
        raise FormulaError(env._(
            "%(name)s() adds records up, which a filter formula does not: write it in "
            "a calculated measure.", name=tree[1]))
    raise FormulaError(env._("The formula cannot be read."))


def _check_comparison(tree, env, model_name):
    op, left, right = tree[1:]
    types = [check(left, env, model_name), check(right, env, model_name)]
    if 'literal' in types and types.count('literal') == 1:
        other = types[1] if types[0] == 'literal' else types[0]
        literal = left if types[0] == 'literal' else right
        field_side = right if literal is left else left
        if other == 'text':
            if op not in ('==', '!='):
                raise FormulaError(env._(
                    "Text is compared with == or != only (%(expr)s).", expr=describe(tree)))
            if field_side[0] == 'field':
                field = resolve_field(env, model_name, field_side[1])[-1][1]
                if field.type == 'selection':
                    allowed = [key for key, _label in field._description_selection(env)]
                    if allowed and literal[1] not in allowed:
                        raise FormulaError(env._(
                            "%(value)s is not one of %(field)s's choices: %(allowed)s.",
                            value=repr(literal[1]), field=field_side[1],
                            allowed=', '.join(repr(key) for key in allowed)))
            return
        if other in ('date', 'datetime'):
            _parse_when(literal[1], other, env)
            return
        raise FormulaError(env._(
            "%(value)s is text, and cannot be compared with %(other)s (%(expr)s).",
            value=repr(literal[1]), other=KIND_LABELS.get(other, other), expr=describe(tree)))
    if types == ['literal', 'literal']:
        raise FormulaError(env._("Compare a field with a value, not two values (%(expr)s).",
                                 expr=describe(tree)))
    a, b = types
    if a == b == 'number':
        return
    if a == b and a in ('date', 'datetime'):
        return
    if {a, b} <= {'date', 'datetime'}:
        return
    if a == b and a in ('text', 'bool', 'record') and op in ('==', '!='):
        return
    if {a, b} == {'record', 'number'} and op in ('==', '!='):
        number = right if a == 'record' else left
        if number[0] != 'num' or not isinstance(number[1], int):
            raise FormulaError(env._(
                "A record field is compared with a record id, such as 7 (%(expr)s).",
                expr=describe(tree)))
        return
    raise FormulaError(env._(
        "%(expr)s compares %(a)s with %(b)s%(how)s.", expr=describe(tree),
        a=KIND_LABELS.get(a, a), b=KIND_LABELS.get(b, b),
        how='' if a != b else env._(" using %(op)s", op=op)))


def _parse_when(value, kind, env):
    try:
        if kind == 'date':
            return date.fromisoformat(value)
        return datetime.fromisoformat(value)
    except ValueError:
        raise FormulaError(env._(
            "%(value)s is not a date; write it as '2026-01-31'%(time)s.", value=repr(value),
            time=env._(" or '2026-01-31 14:30'") if kind == 'datetime' else '')) from None


_PRECEDENCE = {'or': 1, 'and': 2, 'not': 3, 'cmp': 4, '+': 5, '-': 5, '*': 6, '/': 6, 'neg': 7}


def _level(tree):
    if tree[0] == 'arith':
        return _PRECEDENCE[tree[1]]
    return _PRECEDENCE.get(tree[0], 9)


def describe(tree):
    """The formula, written back tidily (for messages and the preview), with
    parentheses only where the order of operations needs them."""
    kind = tree[0]
    if kind in ('num', 'str'):
        return repr(tree[1])
    if kind == 'bool':
        return 'true' if tree[1] else 'false'
    if kind == 'field':
        return tree[1]
    if kind == 'call':
        return '%s(%s)' % (tree[1], tree[2] or '')
    level = _level(tree)
    if kind == 'neg':
        return '-%s' % _side(tree[1], level, strict=True)
    if kind == 'not':
        return 'not %s' % _side(tree[1], level, strict=True)
    if kind in ('arith', 'cmp'):
        op, left, right = tree[1], tree[2], tree[3]
        # a - (b - c) and a / (b * c) keep theirs; a comparison never chains.
        strict = kind == 'cmp' or op in ('-', '/')
        return '%s %s %s' % (_side(left, level, strict=kind == 'cmp'), op,
                             _side(right, level, strict=strict))
    return '%s %s %s' % (_side(tree[1], level), kind, _side(tree[2], level))


def _side(tree, level, strict=False):
    text = describe(tree)
    inner = _level(tree)
    return '(%s)' % text if inner < level or (strict and inner == level) else text


# -------------------------------------------------------------- compiling

def _field_sql(model, alias, query, path):
    """The column at the end of ``path``, joining the many-to-one steps.

    Each step is a LEFT JOIN under an alias of its own (``kxf_``), so it never
    meets the joins Odoo adds for grouping. A step onto a model with record
    rules joins the rows the user may read only, as Odoo's own group-by does:
    a formula cannot read a value of a record the user cannot see."""
    names = path.split('.')
    for name in names[:-1]:
        field = model._fields[name]
        comodel = model.env[field.comodel_name]
        coquery = comodel.with_context(active_test=False)._search([])
        coalias = query.make_alias(alias, 'kxf_%s' % name)
        condition = SQL('%s = %s', model._field_to_sql(alias, name, query),
                        SQL.identifier(coalias, 'id'))
        if coquery.where_clause:
            query.add_join('LEFT JOIN', coalias,
                           coquery.subselect(SQL('%s.*', SQL.identifier(comodel._table))),
                           condition)
        else:
            query.add_join('LEFT JOIN', coalias, comodel._table, condition)
        model, alias = comodel, coalias
    field = model._fields[names[-1]]
    sql = model._field_to_sql(alias, names[-1], query)
    if field.type in NUMBER_TYPES:
        return SQL('COALESCE(%s, 0)', sql), field
    if field.type == 'boolean':
        return SQL('COALESCE(%s, FALSE)', sql), field
    return sql, field


def _compile(tree, model, alias, query):
    kind = tree[0]
    if kind == 'num':
        return SQL('%s', tree[1])
    if kind == 'bool':
        return SQL('TRUE') if tree[1] else SQL('FALSE')
    if kind == 'field':
        return _field_sql(model, alias, query, tree[1])[0]
    if kind == 'neg':
        return SQL('(-%s)', _compile(tree[1], model, alias, query))
    if kind == 'arith':
        left = _compile(tree[2], model, alias, query)
        right = _compile(tree[3], model, alias, query)
        if tree[1] == '/':
            return SQL('((%s)::numeric / NULLIF((%s)::numeric, 0))', left, right)
        return SQL('(%s %s %s)', left, SQL(tree[1]), right)
    if kind == 'not':
        return SQL('(NOT COALESCE(%s, FALSE))', _compile(tree[1], model, alias, query))
    if kind in ('and', 'or'):
        return SQL('(%s %s %s)', _compile(tree[1], model, alias, query), SQL(kind.upper()),
                   _compile(tree[2], model, alias, query))
    if kind == 'cmp':
        return _compile_comparison(tree, model, alias, query)
    raise ValueError(kind)


def _literal(value, field):
    if field is not None and field.type == 'date':
        return SQL('%s::date', value)
    if field is not None and field.type == 'datetime':
        return SQL('%s::timestamp', value)
    return SQL('%s', value)


def _compile_comparison(tree, model, alias, query):
    op, left, right = tree[1:]
    sides, fields_ = [], []
    for side in (left, right):
        if side[0] == 'field':
            sql, field = _field_sql(model, alias, query, side[1])
            sides.append(sql)
            fields_.append(field)
        else:
            sides.append(None)
            fields_.append(None)
    known = next((field for field in fields_ if field is not None), None)
    for index, side in enumerate((left, right)):
        if sides[index] is None:
            sides[index] = _literal(side[1], known) if side[0] == 'str' \
                else _compile(side, model, alias, query)
    if op == '==':
        return SQL('(%s IS NOT DISTINCT FROM %s)', *sides)
    if op == '!=':
        return SQL('(%s IS DISTINCT FROM %s)', *sides)
    return SQL('COALESCE(%s %s %s, FALSE)', sides[0], SQL(_SQL_COMPARE[op]), sides[1])


def formula_domain(env, model_name, text):
    """``[]`` for no formula, else ``[Domain.custom(...)]`` for ``text`` on
    ``model_name`` - checked now, compiled when the ORM builds its query (on
    the model it searches, as that model's user)."""
    if not text or not text.strip():
        return []
    tree = parse(text, env)
    if check(tree, env, model_name) != 'bool':
        raise FormulaError(env._(
            "A formula must say which records to keep, such as price_subtotal > 1000; "
            "%(expr)s is %(kind)s.", expr=describe(tree),
            kind=KIND_LABELS.get(check(tree, env, model_name), 'a value')))

    def to_sql(model, alias, query):
        return SQL('COALESCE(%s, FALSE)', _compile(tree, model, alias, query))

    return [Domain.custom(to_sql=to_sql)]
