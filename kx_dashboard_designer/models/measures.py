"""Measures: what a widget adds up, including calculated ones.

A widget measures records with one of Odoo's aggregates (count, sum, average,
minimum, maximum, distinct count) - or with a **calculated measure**, a
formula over aggregates:

    sum(margin) / sum(price_subtotal) * 100
    sum(price_subtotal) / count_distinct(order_id)
    (sum(amount_total) - sum(amount_untaxed)) / count()

The formula is read by the same parser as a filter formula (formula.py; never
``eval``). Each aggregate in it becomes one aggregate of a single
``_read_group`` - so a group's measure is one query however many aggregates
the formula names - and the arithmetic is then done on those numbers by
walking the checked tree. A division by zero gives "no value".

Aggregates: ``count()``, ``count_distinct(field)``, and ``sum``, ``avg``,
``min``, ``max`` of a stored number field of the widget's model.
"""

from odoo.exceptions import ValidationError

from . import formula as formula_tools

AGGREGATES = ('count', 'count_distinct', 'sum', 'avg', 'min', 'max')
NUMBER_TYPES = frozenset({'integer', 'float', 'monetary'})
#: A distinct count reads any field a group-by can read.
DISTINCT_TYPES = frozenset({'many2one', 'selection', 'char', 'boolean', 'date',
                            'datetime', 'integer', 'float', 'monetary'})
#: Measures whose values for disjoint groups add up to the value of their union.
ADDITIVE = frozenset({'count', 'sum'})


def spec_of(aggregate, field_name):
    """The ``_read_group`` aggregate for one measure."""
    if aggregate == 'count':
        return '__count'
    return '%s:%s' % (field_name, aggregate)


class Measure:
    """One measure of a widget: a plain aggregate, or a calculated one.

    ``specs``      the ``_read_group`` aggregates it needs, without duplicates
    ``value(row)`` the measure for one group, from {spec: value}
    ``additive``   True when values of disjoint groups add up (count, sum, and a
                   formula of counts and sums only - its parts add up, and the
                   formula is worked out again on the totals of its parts)
    ``orderable``  the one spec SQL can sort groups by, or None (a formula is
                   sorted after reading)
    """

    def __init__(self, env, model_name, aggregate, field=None, text=None, label=''):
        self.env = env
        self.model_name = model_name
        self.aggregate = aggregate
        self.label = label
        if aggregate == 'formula':
            self.tree = parse_measure(env, model_name, text)
            self.atoms = []
            _collect(self.tree, self.atoms)
            self.specs = list(dict.fromkeys(spec for _agg, spec in self.atoms))
            self.additive = all(agg in ADDITIVE for agg, _spec in self.atoms)
            self.orderable = None
        else:
            if aggregate != 'count' and not field:
                raise ValidationError(env._("A %(measure)s needs a field to measure.",
                                            measure=aggregate))
            spec = spec_of(aggregate, field and field.name)
            self.tree = None
            self.atoms = [(aggregate, spec)]
            self.specs = [spec]
            self.additive = aggregate in ADDITIVE
            self.orderable = spec

    def value(self, values):
        """The measure from ``values`` ({spec: aggregate}); None = no value."""
        if self.tree is None:
            value = values.get(self.specs[0])
            if self.aggregate in ADDITIVE or self.aggregate == 'count_distinct':
                return value or 0
            return value
        return _evaluate(self.tree, values)

    def fold(self, parts):
        """{spec: total} of disjoint groups' parts, when they add up; else None."""
        if not self.additive:
            return None
        total = {}
        for part in parts:
            for spec in self.specs:
                total[spec] = (total.get(spec) or 0) + (part.get(spec) or 0)
        return total

    def subtract(self, whole, shown):
        """The parts of everything but ``shown`` (an exact "Others"), or None."""
        if not self.additive:
            return None
        rest = dict(whole)
        for part in shown:
            for spec in self.specs:
                rest[spec] = (rest.get(spec) or 0) - (part.get(spec) or 0)
        return rest

    def describe(self):
        if self.tree is not None:
            return formula_tools.describe(self.tree)
        return self.label


def parse_measure(env, model_name, text):
    """The checked tree of a calculated measure on ``model_name``."""
    if not text or not text.strip():
        raise formula_tools.FormulaError(env._(
            "A calculated measure needs its formula, such as "
            "sum(price_subtotal) / count_distinct(order_id)."))
    tree = formula_tools.parse(text, env)
    _check(tree, env, model_name)
    return tree


def _check(tree, env, model_name):
    kind = tree[0]
    if kind == 'num':
        return
    if kind == 'neg':
        return _check(tree[1], env, model_name)
    if kind == 'arith':
        _check(tree[2], env, model_name)
        _check(tree[3], env, model_name)
        return
    if kind == 'call':
        name, argument = tree[1], tree[2]
        if name not in AGGREGATES:
            raise formula_tools.FormulaError(env._(
                "%(name)s() is not an aggregate; use %(known)s.",
                name=name, known=', '.join('%s()' % agg for agg in AGGREGATES)))
        if name == 'count':
            if argument:
                raise formula_tools.FormulaError(env._(
                    "count() counts records and takes no field; for distinct values "
                    "use count_distinct(%(field)s).", field=argument))
            return
        if not argument:
            raise formula_tools.FormulaError(env._(
                "%(name)s() needs a field, such as %(name)s(price_subtotal).", name=name))
        if '.' in argument:
            raise formula_tools.FormulaError(env._(
                "%(name)s(%(field)s): a measure adds up fields of the widget's own "
                "model; for a related model, build the widget on that model.",
                name=name, field=argument))
        field = env[model_name]._fields.get(argument)
        if field is None or not field.store:
            raise formula_tools.FormulaError(env._(
                "%(model)s has no stored field %(field)s.", model=model_name, field=argument))
        allowed = DISTINCT_TYPES if name == 'count_distinct' else NUMBER_TYPES
        if field.type not in allowed:
            raise formula_tools.FormulaError(env._(
                "%(name)s(%(field)s): %(field)s is a %(type)s field; %(name)s reads %(what)s.",
                name=name, field=argument, type=field.type,
                what=env._("numbers") if name != 'count_distinct' else env._("a field it can group by")))
        return
    raise formula_tools.FormulaError(env._(
        "A calculated measure is made of aggregates - sum(), avg(), min(), max(), "
        "count(), count_distinct() - numbers and + - * /; %(part)s is not one of them.",
        part=formula_tools.describe(tree)))


def _collect(tree, atoms):
    kind = tree[0]
    if kind == 'call':
        atoms.append((tree[1], spec_of(tree[1], tree[2])))
    elif kind == 'neg':
        _collect(tree[1], atoms)
    elif kind == 'arith':
        _collect(tree[2], atoms)
        _collect(tree[3], atoms)


def _evaluate(tree, values):
    kind = tree[0]
    if kind == 'num':
        return tree[1]
    if kind == 'call':
        value = values.get(spec_of(tree[1], tree[2]))
        if tree[1] in ('count', 'count_distinct', 'sum'):
            return value or 0
        return value
    if kind == 'neg':
        value = _evaluate(tree[1], values)
        return None if value is None else -value
    left = _evaluate(tree[2], values)
    right = _evaluate(tree[3], values)
    if left is None or right is None:
        return None
    op = tree[1]
    if op == '+':
        return left + right
    if op == '-':
        return left - right
    if op == '*':
        return left * right
    if not right:
        return None
    return left / right
