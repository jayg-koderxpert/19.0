import logging
import re
import uuid
from contextlib import contextmanager
from datetime import datetime

import psycopg2
import pytz

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Command
from odoo.orm.utils import READ_GROUP_TIME_GRANULARITY
from odoo.tools import SQL
from odoo.tools.misc import format_date, format_datetime

from . import domain_tools
from . import formula as formula_tools
from . import measures as measure_tools
from .dashboard_board import REFRESH_SELECTION, WIDGET_LIMIT, GRID_COLUMNS, compact
from .dashboard_filter_field import FILTER_TYPES
from .date_periods import (
    PERIOD_KEYS, PERIOD_SELECTION, bounds, previous_bounds, range_bounds,
)

_logger = logging.getLogger(__name__)

#: What a widget can be. Every one of these is drawn either by this module's own
#: markup or by the Chart.js that Odoo already ships - see docs/spec.md 6.1 for
#: why there is no bundled charting library here.
KIND_SELECTION = [
    ('tile', 'Tile'),
    ('kpi', 'KPI'),
    ('list', 'List'),
    ('pivot', 'Pivot Table'),
    ('slicer', 'Slicer'),
    ('bar', 'Bar Chart'),
    ('stacked_bar', 'Stacked Column Chart'),
    ('combo', 'Combo Chart (Columns and Line)'),
    ('dot_column', 'Dot Column Chart'),
    ('range', 'Range Chart (Min, Max and Average)'),
    ('horizontal_bar', 'Horizontal Bar Chart'),
    ('line', 'Line Chart'),
    ('area', 'Area Chart'),
    ('pie', 'Pie Chart'),
    ('doughnut', 'Doughnut Chart'),
    ('polar', 'Polar Area Chart'),
    ('radar', 'Radar Chart'),
    ('scatter', 'Scatter Chart'),
]

CHART_KINDS = frozenset({'bar', 'stacked_bar', 'combo', 'dot_column', 'range',
                         'horizontal_bar', 'line', 'area', 'pie', 'doughnut', 'polar',
                         'radar', 'scatter'})
#: Charts that lead with one big figure above them (1.1.16): the dot columns'
#: total, the range chart's overall average.
HEADLINE_KINDS = frozenset({'dot_column', 'range'})
#: Charts with a value axis a reference line can cross.
REFERENCE_KINDS = frozenset({'bar', 'stacked_bar', 'combo', 'dot_column', 'range',
                             'horizontal_bar', 'line', 'area', 'scatter'})
#: A range chart's series side by side in one group: more is a fence.
RANGE_SERIES = 4
#: Kinds that group records by a field: the charts, the pivot table (rows, and
#: columns from Split By) and the slicer (the values a reader picks from).
GROUPED_KINDS = CHART_KINDS | {'pivot'}
AXIS_KINDS = GROUPED_KINDS | {'slicer'}
#: "Show values as" (1.1.15): the figure itself, its share of the total of
#: every record the widget counts, or the total so far along the axis.
SHOW_AS_SELECTION = [
    ('value', 'Value'),
    ('percent', '% of total'),
    ('running', 'Running total'),
]
#: A calculated measure cannot be sorted by SQL: its groups are read (at most
#: this many), worked out, sorted, then cut to Groups Shown.
FORMULA_GROUPS = 2000
#: A pivot table's columns (Split By values), and a slicer's values.
PIVOT_COLUMNS = 12
SLICER_VALUES = 50
#: Selections (cross-filtering): how many at once, and keys per selection.
MAX_SELECTIONS = 20
MAX_SELECTION_KEYS = 100
CHART_KIND_SELECTION = [(key, label) for key, label in KIND_SELECTION
                        if key in CHART_KINDS]

#: Drill-down levels below a chart's own axis (spec 5.2 and section 7).
MAX_DRILL_LEVELS = 4

#: Aggregations offered. Deliberately the five people ask for, spelt the way
#: PostgreSQL spells them, so what the interface says and what runs agree.
MEASURE_SELECTION = [
    ('count', 'Count of records'),
    ('sum', 'Sum'),
    ('avg', 'Average'),
    ('min', 'Minimum'),
    ('max', 'Maximum'),
    ('count_distinct', 'Distinct count'),
    ('formula', 'Calculated (formula)'),
]

#: Hour only makes sense on a date-and-time field; the constraint says so.
#: Coarsest first: a drill-down into the same date goes down this list.
INTERVAL_SELECTION = [
    ('hour', 'Hour'),
    ('day', 'Day'),
    ('week', 'Week'),
    ('month', 'Month'),
    ('quarter', 'Quarter'),
    ('year', 'Year'),
]
INTERVAL_ORDER = ('year', 'quarter', 'month', 'week', 'day', 'hour')

COLOUR_SELECTION = [
    ('slate', 'Slate'), ('indigo', 'Indigo'), ('teal', 'Teal'),
    ('amber', 'Amber'), ('rose', 'Rose'), ('emerald', 'Emerald'),
]

#: Which period a widget reads. "Follow" is 1.0.0's default; "Its own period"
#: is 1.0.0's pinned period; "Its own dates" and "Ignore" are new. A widget
#: with no date field ignores the period whatever this says.
PERIOD_MODE_SELECTION = [
    ('follow', 'Follow the dashboard'),
    ('preset', 'Its own period'),
    ('range', 'Its own dates'),
    ('ignore', 'Ignore the period'),
]

TARGET_DISPLAY_SELECTION = [
    ('none', 'No target'),
    ('number', 'As a number'),
    ('progress', 'As a progress bar'),
]

#: "Automatic" is 1.0.0's rule: whole numbers bare, anything else to two places.
DECIMALS_SELECTION = [
    ('auto', 'Automatic'),
    ('0', 'None'),
    ('1', 'One'),
    ('2', 'Two'),
    ('3', 'Three'),
    ('4', 'Four'),
]

UNIT_SELECTION = [
    ('none', 'None'),
    ('currency', 'Company currency'),
]

LEGEND_SELECTION = [
    ('auto', 'Automatic'),
    ('show', 'Always'),
    ('hide', 'Never'),
]

#: "Automatic" keeps 1.0.0's order: the largest groups first, or oldest first
#: when the axis is a date.
SORT_SELECTION = [
    ('auto', 'Automatic'),
    ('value_desc', 'Largest first'),
    ('value_asc', 'Smallest first'),
    ('label_asc', 'By label, ascending'),
    ('label_desc', 'By label, descending'),
]

WIDGET_REFRESH_SELECTION = [('inherit', 'As the dashboard')] + REFRESH_SELECTION

#: Field types that can be measured, and that can be grouped by.
NUMERIC_TYPES = frozenset({'integer', 'float', 'monetary'})
GROUPABLE_TYPES = frozenset({'many2one', 'selection', 'char', 'boolean',
                             'date', 'datetime', 'integer'})
SPLIT_TYPES = frozenset({'many2one', 'selection', 'boolean', 'char'})
#: How far "Split By Model" looks: models the widget's records reach through
#: at most this many stored many-to-one fields, one after another
#: (sale.order.line -> product.product -> product.template -> product.category).
MAX_SPLIT_DEPTH = 3
#: Routes offered to one model, when several lead there at the same distance.
MAX_SPLIT_ROUTES = 6
#: Fields that lead everywhere and rarely mean what a designer wants: offered
#: last, and never the route other models are reached through.
SPLIT_LAST = ('create_uid', 'write_uid')
#: Relational fields a *condition* may go through (a split: many-to-one only).
RELATION_TYPES = ('many2one', 'one2many', 'many2many')
SPLIT_PATH_PATTERN = re.compile(r'^[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*){0,%d}$' % (MAX_SPLIT_DEPTH - 1))
DATE_TYPES = frozenset({'date', 'datetime'})
SORTABLE_TYPES = frozenset({'char', 'integer', 'float', 'monetary', 'date',
                            'datetime', 'selection', 'many2one', 'boolean'})
#: Columns a list may show: anything stored that reads as one value.
COLUMN_TYPES = frozenset({'char', 'text', 'integer', 'float', 'monetary',
                          'date', 'datetime', 'selection', 'many2one',
                          'boolean', 'html'})

#: What each field pointer may point at: (field name, allowed types, role).
#: Enforced on the server by _check_field_pointers, not only by the form's
#: pickers, which an RPC call does not go through.
FIELD_POINTERS = (
    ('measure_field_id', NUMERIC_TYPES, 'measure'),
    ('line_measure_field_id', NUMERIC_TYPES, 'line measure'),
    ('group_field_id', GROUPABLE_TYPES, 'group by'),
    ('sub_group_field_id', SPLIT_TYPES, 'split by'),
    ('date_field_id', DATE_TYPES, 'date'),
    ('list_order_field_id', SORTABLE_TYPES, 'sort'),
)

#: What each picker role offers: (allowed types, needs a groupable field).
PICKER_ROLES = {
    'measure': (NUMERIC_TYPES, False),
    # A distinct count reads any field a group-by can (customers, products...).
    'distinct': (measure_tools.DISTINCT_TYPES, True),
    'group': (GROUPABLE_TYPES, True),
    'split': (SPLIT_TYPES, True),
    'date': (DATE_TYPES, False),
    'sort': (SORTABLE_TYPES, False),
    'column': (COLUMN_TYPES, False),
    'filter': (FILTER_TYPES, False),
}

#: A Font Awesome name and nothing else. The icon goes into a class attribute;
#: free text there lets a designer add any Bootstrap class to the card.
ICON_PATTERN = re.compile(r'^fa-[a-z0-9-]{1,40}$')

#: How many groups a chart shows before it stops being readable. A pie with
#: ninety slices is not a chart, it is a texture.
DEFAULT_LIMIT = 12
MAX_LIMIT = 366
#: A pie or doughnut shows its ten largest slices and folds the rest into
#: "Others"; a split-by chart shows ten series and folds the rest the same way.
PIE_KINDS = frozenset({'pie', 'doughnut'})
PIE_SLICES = 10
MAX_SERIES = 10
#: Rows a list widget reads per page, and the smallest page the form offers.
LIST_MAX_ROWS = 50
LIST_MIN_PAGE = 5
#: Each widget is computed in its own savepoint with this statement timeout,
#: so one slow or failing widget cannot hold up or break the others.
WIDGET_TIMEOUT_MS = 15000

#: Where a new widget lands: its width and height on the grid, by kind.
DEFAULT_SIZES = {'tile': (3, 3), 'kpi': (3, 4), 'list': (6, 7), 'slicer': (3, 6)}
CHART_SIZE = (6, 7)
# The smallest a widget of each kind can be and still show its content - the
# same limits the browser applies while resizing (SIZE_LIMITS, layout_engine.js).
MIN_SIZES = {'tile': (2, 2), 'kpi': (2, 2), 'list': (3, 4), 'slicer': (2, 3)}
CHART_MIN_SIZE = (4, 4)

#: The value of a key that stands for the folded "Others" group.
OTHERS_KEY = {'others': True}


class Axis:
    """What a chart groups by at one drill-down level.

    Level 0 is the widget's own axis (and its split-by); each drill level
    below it has its own field, interval, kind, order and size, and no
    split-by. Everything that reads a chart's grouping asks ``_axis()`` for
    this rather than the widget's fields, so one code path draws every level.
    """

    __slots__ = ('level', 'group_field', 'interval', 'kind', 'sort_order',
                 'limit', 'split_field', 'split_path')

    def __init__(self, **values):
        for key, value in values.items():
            setattr(self, key, value)

#: The fields the live preview accepts from the form, and nothing else.
PREVIEW_FIELDS = (
    'board_id', 'name', 'kind', 'model_id', 'domain', 'measure',
    'measure_field_id', 'group_field_id', 'group_interval',
    'sub_group_field_id', 'sub_group_model_id', 'sub_group_path', 'limit', 'formula',
    'measure_formula', 'show_as', 'line_measure', 'line_measure_field_id',
    'line_measure_formula', 'reference_line', 'reference_value',
    'date_field_id', 'period_mode', 'period',
    'date_from', 'date_to', 'compare', 'colour', 'icon', 'click_through',
    'target_value', 'target_display', 'higher_is_better', 'decimals', 'unit',
    'legend', 'sort_order', 'list_order_field_id', 'list_order_desc',
    'page_size', 'refresh_interval',
)


class DashboardWidget(models.Model):
    """One thing on a dashboard: a number, a chart or a short list."""

    _name = 'dashboard.widget'
    _description = 'Dashboard Widget'
    _order = 'board_id, row, column, id'

    board_id = fields.Many2one(
        'dashboard.board', string='Dashboard', required=True,
        ondelete='cascade', index=True)
    name = fields.Char(required=True, translate=True)
    active = fields.Boolean(default=True)
    kind = fields.Selection(
        KIND_SELECTION, string='Shown As', default='tile', required=True)

    # --- Where it sits ----------------------------------------------------
    column = fields.Integer(default=0)
    row = fields.Integer(default=0)
    width = fields.Integer(default=3)
    height = fields.Integer(default=4)

    # --- What it counts ---------------------------------------------------
    model_id = fields.Many2one(
        'ir.model', string='Model', required=True, ondelete='cascade',
        domain="model_domain",
    )
    # A domain rather than a list of ir.model records: ordinary employees -
    # designers who are not administrators among them - cannot read ir.model,
    # and a many2many would make the form fetch every model's name as them.
    # The form itself picks through picker_models(); this domain is for any
    # other client of the field.
    model_domain = fields.Binary(
        compute='_compute_model_domain',
        help="The models the dashboard model policy allows and the current "
             "user may read.")
    model_name = fields.Char(
        related='model_id.model', store=True, index=True,
        string='Technical Model Name')
    domain = fields.Char(default='[]')
    formula = fields.Text(
        string='Formula',
        help="Keep only the records for which this is true, on top of the rules. "
             "Fields of the model (or of a related one, through many-to-one "
             "fields: product_id.categ_id.name), numbers, 'text' and dates "
             "('2026-01-31'), + - * /, == != > < >= <=, and / or / not. For "
             "example: price_unit * product_uom_qty > 50000 and state == 'sale'")
    # The rules and the formula as the form shows them, with how many records
    # they keep (before the dashboard's period and filters).
    conditions_preview = fields.Text(compute='_compute_conditions_preview')

    measure = fields.Selection(
        MEASURE_SELECTION, string='Measure', default='count', required=True)
    # ondelete='set null' on the field pointers, not 'cascade'.
    #
    # A widget without a model is meaningless, so model_id cascades. A widget
    # whose *measured field* has gone is not meaningless - it is broken, and it
    # should say so on its own tile where somebody can fix it. Cascading here
    # would delete the widget instead: rename one column of a generated report
    # and half a dashboard silently disappears, with nothing to tell anybody it
    # ever existed.
    measure_field_id = fields.Many2one(
        'ir.model.fields', string='Measure Field', ondelete='set null',
        domain="[('model_id', '=', model_id), ('store', '=', True),"
               " ('ttype', 'in', ['integer', 'float', 'monetary'])]",
    )
    measure_formula = fields.Text(
        string='Measure Formula',
        help="A calculated measure: aggregates of the model's fields with + - * /. "
             "sum(field), avg(field), min(field), max(field), count(), "
             "count_distinct(field). For example: sum(margin) / sum(price_subtotal) * 100, "
             "or sum(price_subtotal) / count_distinct(order_id).")
    show_as = fields.Selection(
        SHOW_AS_SELECTION, string='Show Values As', default='value', required=True,
        help="% of total: each figure as a share of the total of every record the "
             "widget counts. Running total: each figure plus every one before it "
             "along the axis. For counts and sums.")
    # A combo chart's line: a second measure over the same groups, on its own axis.
    line_measure = fields.Selection(
        MEASURE_SELECTION, string='Line Measure', default='count')
    line_measure_field_id = fields.Many2one(
        'ir.model.fields', string='Line Measure Field', ondelete='set null',
        domain="[('model_id', '=', model_id), ('store', '=', True)]")
    line_measure_formula = fields.Text(string='Line Measure Formula')
    # A dashed line across a chart at a value - a target, a limit (1.1.16).
    reference_line = fields.Boolean(
        string='Reference Line',
        help="Draw a dashed line across the chart at this value: a target, a limit.")
    reference_value = fields.Float(string='At')

    group_field_id = fields.Many2one(
        'ir.model.fields', string='Group By', ondelete='set null',
        domain="[('model_id', '=', model_id), ('store', '=', True),"
               " ('ttype', 'in', ['many2one', 'selection', 'char', 'boolean',"
               " 'date', 'datetime', 'integer'])]",
    )
    group_interval = fields.Selection(
        INTERVAL_SELECTION, string='Interval', default='month')
    # The form shows Interval only for a date or datetime group-by.
    group_field_type = fields.Char(compute='_compute_group_field_type')
    sub_group_model_id = fields.Many2one(
        'ir.model', string='Split By Model', ondelete='set null',
        help="The model whose field splits the chart into series: this "
             "widget's own model, or one its records lead to through "
             "many-to-one fields (a sale order line's product, that product's "
             "category...).")
    sub_group_path = fields.Char(
        string='Split By Path',
        help="How the widget's records reach the Split By Model: many-to-one "
             "fields one after another, such as product_id.product_tmpl_id."
             "categ_id. Empty for the widget's own model.")
    # The split model's technical name, for the form's Split By picker
    # (employees cannot read ir.model themselves).
    sub_group_model_name = fields.Char(compute='_compute_sub_group_model_name')
    sub_group_field_id = fields.Many2one(
        'ir.model.fields', string='Split By', ondelete='set null',
        domain="[('model_id', '=', sub_group_model_id or model_id), ('store', '=', True),"
               " ('ttype', 'in', ['many2one', 'selection', 'boolean', 'char'])]",
        help="An optional second dimension, drawn as separate series: a field "
             "of the Split By Model.",
    )
    limit = fields.Integer(string='Groups Shown', default=DEFAULT_LIMIT)
    sort_order = fields.Selection(
        SORT_SELECTION, string='Order', default='auto', required=True,
        help="Automatic shows the largest groups first, or the oldest first "
             "when grouping by a date.")

    # --- When ------------------------------------------------------------
    date_field_id = fields.Many2one(
        'ir.model.fields', string='Date Field', ondelete='set null',
        domain="[('model_id', '=', model_id), ('store', '=', True),"
               " ('ttype', 'in', ['date', 'datetime'])]",
        help="Which date the dashboard's period applies to. Without one, this "
             "widget ignores the period entirely.",
    )
    period_mode = fields.Selection(
        PERIOD_MODE_SELECTION, string='Period', default='follow', required=True,
        help="Follow the dashboard's period, keep one of its own, read between "
             "two dates of its own, or ignore the period altogether.")
    period = fields.Selection(
        PERIOD_SELECTION, string='Pinned Period',
        help="The period this widget keeps whatever the dashboard is showing.",
    )
    date_from = fields.Date(
        string='From', help="Empty means no lower bound.")
    date_to = fields.Date(
        string='To', help="Included to the end of the day. Empty means no "
                          "upper bound.")
    compare = fields.Boolean(
        string='Compare With Previous',
        help="Show the same figure for the period before, and the change.",
    )

    # --- KPI ---------------------------------------------------------------
    target_value = fields.Float(string='Target')
    target_display = fields.Selection(
        TARGET_DISPLAY_SELECTION, string='Show Target', default='none',
        required=True)
    higher_is_better = fields.Boolean(
        string='Higher Is Better', default=True,
        help="Whether a rise is good news (green) or bad news (red).")

    # --- How it looks -----------------------------------------------------
    colour = fields.Selection(COLOUR_SELECTION, default='indigo', required=True)
    icon = fields.Char(
        help="A Font Awesome name such as fa-shopping-cart. Tiles only.")
    click_through = fields.Boolean(
        string='Open Records On Click', default=True,
        help="Clicking the widget opens the records behind it - on a chart, "
             "the records of the bar or slice that was clicked.")
    decimals = fields.Selection(
        DECIMALS_SELECTION, string='Decimals', default='auto', required=True,
        help="Automatic shows whole numbers without decimals and anything "
             "else with two.")
    unit = fields.Selection(
        UNIT_SELECTION, string='Unit', default='none', required=True,
        help="Show the figure with its currency: the records' own currency "
             "when they all share one, otherwise the current company's. Only "
             "for a measure over a monetary field.")
    legend = fields.Selection(
        LEGEND_SELECTION, string='Legend', default='auto', required=True,
        help="Automatic shows a legend when the chart has more than one "
             "series, or slices.")
    refresh_interval = fields.Selection(
        WIDGET_REFRESH_SELECTION, string='Refresh', default='inherit',
        required=True,
        help="How often this widget re-reads its figures while the dashboard "
             "is open.")

    # --- Lists -------------------------------------------------------------
    list_order_field_id = fields.Many2one(
        'ir.model.fields', string='Sort Rows By', ondelete='set null',
        domain="[('model_id', '=', model_id), ('store', '=', True)]")
    list_order_desc = fields.Boolean(string='Descending')
    page_size = fields.Integer(
        string='Rows Per Page', default=10,
        help="Between %(min)s and %(max)s." % {
            'min': LIST_MIN_PAGE, 'max': LIST_MAX_ROWS})

    column_ids = fields.One2many(
        'dashboard.widget.column', 'widget_id', string='Columns', copy=True,
        help="Which columns a List widget shows.")

    # --- Drill-down -----------------------------------------------------
    drill_ids = fields.One2many(
        'dashboard.widget.drill', 'widget_id', string='Drill-Down Levels',
        copy=True,
        help="Clicking a bar or slice shows the next level for that bar only "
             "- year, then quarter, then month; or stage, then salesperson. "
             "The last level opens the records.")
    open_action_id = fields.Many2one(
        'ir.actions.act_window', string='Open With', ondelete='set null',
        help="Open the records with this window action - its views, its "
             "default filters - instead of a plain list. It must be an "
             "action on this widget's model.")

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    @api.depends_context('uid')
    def _compute_model_domain(self):
        IrModel = self.env['ir.model']
        ids = [IrModel._get_id(name)
               for name in domain_tools.readable_model_names(self.env)]
        domain = [('id', 'in', sorted(model_id for model_id in ids if model_id))]
        for widget in self:
            widget.model_domain = domain

    @api.constrains('domain', 'formula', 'model_id')
    def _check_domain(self):
        for widget in self:
            widget._formula_domain()
            domain = widget._parsed_domain()
            domain_tools.validate_domain(
                self.env, domain, widget._meta().model_name, widget.name or '?')

    def _check_model_policy(self, model_ids):
        """The model policy, on the server, for every create and write.

        Not an ``@api.constrains``: constraints run as sudo, and the point is
        to refuse a *designer's* request. Code running as the superuser (data
        files, migrations, tests building fixtures) is not refused here; a
        widget made that way on a refused model still renders the policy's
        refusal instead of figures.

        Whether the designer may read the model is not checked here: the
        form's picker only offers models they can read, but a widget built
        over RPC for an audience with wider rights is legitimate - its figures
        are read as each reader, and the designer's own preview says "no
        access".
        """
        if self.env.su:
            return
        IrModel = self.env['ir.model']
        for model_id in model_ids:
            if model_id:
                domain_tools.check_model_allowed(
                    self.env, IrModel.browse(model_id).sudo().model)

    @api.depends('sub_group_model_id')
    def _compute_sub_group_model_name(self):
        for widget in self:
            widget.sub_group_model_name = widget._meta().sub_group_model_id.model or False

    # --- Split By on a related model --------------------------------------

    def _split_model_name(self):
        """The model the Split By field belongs to: where ``sub_group_path``
        leads from the widget's model, or the widget's model itself."""
        self.ensure_one()
        meta = self._meta()
        return self._follow_split_path(meta.model_name, meta.sub_group_path, meta.name)

    @api.model
    def _follow_split_path(self, model_name, path, label='?'):
        """The model at the end of ``path`` from ``model_name``, every step
        checked: a stored many-to-one, at most MAX_SPLIT_DEPTH of them - the
        only paths Odoo can group by, and the only ones offered."""
        if not path:
            return model_name
        if not isinstance(path, str) or not SPLIT_PATH_PATTERN.match(path):
            raise ValidationError(_(
                "%(widget)s: %(path)s is not a path of at most %(depth)s "
                "many-to-one fields.", widget=label, path=str(path)[:200],
                depth=MAX_SPLIT_DEPTH))
        current = model_name
        for name in path.split('.'):
            model = self.env.get(current)
            field = model._fields.get(name) if model is not None else None
            if field is None or field.type != 'many2one' or not field.store:
                raise ValidationError(_(
                    "%(widget)s: %(field)s on %(model)s is not a stored "
                    "many-to-one field, so the chart cannot be split through "
                    "it.", widget=label, field=name, model=current))
            current = field.comodel_name
        return current

    @api.constrains('model_id', 'sub_group_model_id', 'sub_group_path')
    def _check_split_model(self):
        """The Split By Model is where the path leads, and the path is one
        Odoo can group by."""
        for widget in self:
            meta = widget._meta()
            if not meta.model_name:
                continue
            if meta.sub_group_path and not meta.sub_group_model_id:
                raise ValidationError(_(
                    "%(widget)s: a split path needs its Split By Model.",
                    widget=meta.name))
            target = widget._split_model_name()
            if meta.sub_group_model_id and meta.sub_group_model_id.model != target:
                raise ValidationError(_(
                    "%(widget)s: the path %(path)s leads to %(target)s, not to "
                    "%(model)s.", widget=meta.name, path=meta.sub_group_path or '-',
                    target=target, model=meta.sub_group_model_id.model))

    @api.constrains('model_id', 'measure', 'measure_field_id', 'group_field_id',
                    'sub_group_field_id', 'sub_group_model_id', 'sub_group_path',
                    'date_field_id', 'list_order_field_id', 'line_measure',
                    'line_measure_field_id')
    def _check_field_pointers(self):
        """Every field pointer: this widget's model (the Split By field: the
        Split By Model), stored, the right type."""
        for widget in self:
            meta = widget._meta()
            for name, types, role in FIELD_POINTERS:
                field = meta[name]
                if not field:
                    continue
                owner = meta.model_name
                if name == 'sub_group_field_id' and meta.model_name:
                    owner = widget._split_model_name()
                # A distinct count reads any field it can group by.
                measure = {'measure_field_id': meta.measure,
                           'line_measure_field_id': meta.line_measure}.get(name)
                if measure == 'count_distinct':
                    types = measure_tools.DISTINCT_TYPES
                if field.model != owner:
                    raise ValidationError(_(
                        "%(widget)s: the %(role)s field %(field)s belongs to "
                        "%(other)s, not to %(model)s.", widget=meta.name,
                        role=role, field=field.name, other=field.model,
                        model=owner))
                if not field.store:
                    raise ValidationError(_(
                        "%(widget)s: the %(role)s field %(field)s is not "
                        "stored, so it cannot be counted or grouped.",
                        widget=meta.name, role=role, field=field.name))
                if field.ttype not in types:
                    raise ValidationError(_(
                        "%(widget)s: %(field)s is a %(type)s field and cannot "
                        "be the %(role)s field.", widget=meta.name,
                        field=field.name, type=field.ttype, role=role))

    @api.constrains('icon')
    def _check_icon(self):
        for widget in self:
            if widget.icon and not ICON_PATTERN.match(widget.icon):
                raise ValidationError(_(
                    "The icon must be a Font Awesome name such as "
                    "fa-shopping-cart, and nothing else."))

    @api.constrains('board_id')
    def _check_widget_count(self):
        for board in self.board_id:
            count = self.with_context(active_test=False).search_count(
                [('board_id', '=', board.id)])
            if count > WIDGET_LIMIT:
                raise ValidationError(_(
                    "A dashboard holds at most %(max)s widgets. Split %(board)s "
                    "into two dashboards.", max=WIDGET_LIMIT, board=board.name))

    @api.constrains('kind', 'measure', 'measure_field_id', 'group_field_id', 'model_id',
                    'measure_formula', 'show_as', 'line_measure', 'line_measure_field_id',
                    'line_measure_formula')
    def _check_definition(self):
        for widget in self:
            meta = widget._meta()
            if widget.measure not in ('count', 'formula') and not widget.measure_field_id \
                    and widget.kind != 'range':
                raise ValidationError(_(
                    "%(widget)s measures a %(measure)s, so it needs a field to "
                    "measure.", widget=widget.name, measure=widget.measure))
            if widget.kind in CHART_KINDS and not widget.group_field_id:
                raise ValidationError(_(
                    "%(widget)s is a chart, so it needs a field to group by - "
                    "that is what the chart's axis is.", widget=widget.name))
            if widget.kind in ('pivot', 'slicer') and not widget.group_field_id:
                raise ValidationError(_(
                    "%(widget)s needs a field to group by: the rows of a pivot table, "
                    "the values of a slicer.", widget=widget.name))
            if meta.model_name and meta.model_name in self.env:
                if widget.measure == 'formula' and widget.kind not in ('list', 'slicer'):
                    widget._measure()
                if widget.kind == 'combo':
                    if widget.line_measure not in ('count', 'formula') \
                            and not widget.line_measure_field_id:
                        raise ValidationError(_(
                            "%(widget)s draws a line of a %(measure)s, so it needs a "
                            "Line Measure Field.", widget=widget.name,
                            measure=widget.line_measure))
                    widget._line_measure()
            if widget.kind == 'range':
                field = widget._meta().measure_field_id
                if not field or field.ttype not in NUMERIC_TYPES:
                    raise ValidationError(_(
                        "%(widget)s is a range chart: it needs a number field, whose "
                        "lowest, highest and average value it draws for each group.",
                        widget=widget.name))
            if widget.show_as != 'value':
                if widget.kind == 'range':
                    raise ValidationError(_(
                        "%(widget)s: a range chart draws lowest, highest and average "
                        "values, which are not shares or running totals.", widget=widget.name))
                if widget.kind not in GROUPED_KINDS:
                    raise ValidationError(_(
                        "%(widget)s: %% of total and running totals are for charts and "
                        "pivot tables.", widget=widget.name))
                if widget.measure not in measure_tools.ADDITIVE:
                    raise ValidationError(_(
                        "%(widget)s: %% of total and running totals add figures up, so "
                        "they are for counts and sums - an average or a distinct count "
                        "does not add up.", widget=widget.name))
                if widget.show_as == 'running' and widget.kind in PIE_KINDS | {'polar', 'radar'}:
                    raise ValidationError(_(
                        "%(widget)s: a running total needs an axis to run along; a pie, "
                        "polar or radar chart has none.", widget=widget.name))

    @api.constrains('limit')
    def _check_limit(self):
        for widget in self:
            if not 1 <= widget.limit <= MAX_LIMIT:
                raise ValidationError(_(
                    "Groups Shown must be between 1 and %(max)s.",
                    max=MAX_LIMIT))

    @api.constrains('page_size')
    def _check_page_size(self):
        for widget in self:
            if not LIST_MIN_PAGE <= widget.page_size <= LIST_MAX_ROWS:
                raise ValidationError(_(
                    "Rows Per Page must be between %(min)s and %(max)s.",
                    min=LIST_MIN_PAGE, max=LIST_MAX_ROWS))

    @api.depends('group_field_id')
    def _compute_group_field_type(self):
        # Metadata, through sudo: employees cannot read ir.model.fields (as
        # the drill-down level's field_type).
        for widget in self:
            widget.group_field_type = widget.sudo().group_field_id.ttype or False

    @api.constrains('group_interval', 'group_field_id')
    def _check_interval(self):
        for widget in self:
            field = widget._meta().group_field_id
            if widget.group_interval == 'hour' and field \
                    and field.ttype != 'datetime':
                raise ValidationError(_(
                    "%(widget)s groups %(field)s by the hour, and %(field)s "
                    "is a date without a time. Choose Day or longer.",
                    widget=widget.name, field=field.field_description))

    @api.constrains('period_mode', 'period', 'date_from', 'date_to')
    def _check_period(self):
        for widget in self:
            if widget.period_mode == 'preset' and not widget.period:
                raise ValidationError(_(
                    "%(widget)s keeps its own period, so it needs one.",
                    widget=widget.name))
            if widget.date_from and widget.date_to \
                    and widget.date_from > widget.date_to:
                raise ValidationError(_(
                    "%(widget)s: the first date is after the second.",
                    widget=widget.name))

    @api.constrains('group_field_id', 'group_interval', 'drill_ids')
    def _check_drill_chain(self):
        """No drill level groups by what the level above it already does.

        The same date field is allowed one level down only with a finer
        interval - year, then quarter, then month - because that is the point
        of drilling into a date; any other repeat would show one bar.
        """
        for widget in self:
            meta = widget._meta()
            field, interval = meta.group_field_id, meta.group_interval or 'month'
            for number, line in enumerate(
                    meta.drill_ids.sorted(lambda l: (l.sequence, l.id)), start=1):
                if not line.group_field_id:
                    continue
                if line.group_field_id == field and (
                        field.ttype not in DATE_TYPES
                        or INTERVAL_ORDER.index(line.group_interval or 'month')
                        <= INTERVAL_ORDER.index(interval)):
                    raise ValidationError(_(
                        "%(widget)s: drill-down level %(level)s groups by "
                        "%(field)s, like the level above it. Choose another "
                        "field, or a finer interval of the same date.",
                        widget=meta.name, level=number,
                        field=field.field_description or field.name))
                field, interval = line.group_field_id, line.group_interval or 'month'

    @api.constrains('open_action_id', 'model_id')
    def _check_open_action(self):
        for widget in self:
            meta = widget._meta()
            action = meta.open_action_id.sudo()
            if action and action.res_model != meta.model_name:
                raise ValidationError(_(
                    "%(widget)s reads %(model)s, so it can only open its records "
                    "with an action on %(model)s - %(action)s is about "
                    "%(other)s.", widget=meta.name, model=meta.model_name,
                    action=action.name, other=action.res_model))

    def _may_use_action(self, action):
        """Whether the current user may open records with ``action``: a
        window action on this widget's model, and - when the action is
        restricted to groups - the user is in one of them."""
        action = action.sudo()
        if not action or action._name != 'ir.actions.act_window' \
                or action.res_model != self._meta().model_name:
            return False
        return not action.group_ids or bool(
            action.group_ids & self.env.user.all_group_ids)

    def _check_action_rights(self, action_id):
        """A designer may only choose an action they may use themselves."""
        if self.env.su or not action_id:
            return
        action = self.env['ir.actions.act_window'].browse(action_id).sudo()
        if not action.exists() or (action.group_ids and not (
                action.group_ids & self.env.user.all_group_ids)):
            raise AccessError(_("You cannot use that action yourself, so you "
                                "cannot choose it for a widget."))

    @api.constrains('unit', 'measure', 'measure_field_id', 'kind')
    def _check_unit(self):
        for widget in self:
            if widget.unit != 'currency' or widget.kind == 'list':
                continue
            field = widget._meta().measure_field_id
            if widget.measure == 'count' or not field \
                    or field.ttype != 'monetary':
                raise ValidationError(_(
                    "%(widget)s: a currency only fits a measure over a "
                    "monetary field, such as an amount.", widget=widget.name))

    def _formula_domain(self):
        """The widget's formula as an ORM condition (``[]`` when there is none),
        checked against its model; ValidationError, in words, when it does not
        read or does not fit. See formula.py: nothing is evaluated in Python."""
        self.ensure_one()
        meta = self._meta()
        if not meta.formula or not meta.model_name or meta.model_name not in self.env:
            return []
        return formula_tools.formula_domain(self.env, meta.model_name, meta.formula)

    def _conditions_domain(self):
        """Every condition of the widget itself: its rules and its formula.
        What each figure, list, series, comparison and click starts from."""
        return self._parsed_domain() + self._formula_domain()

    @api.depends('model_id', 'domain', 'formula')
    def _compute_conditions_preview(self):
        for widget in self:
            widget.conditions_preview = widget._conditions_preview()

    def _conditions_preview(self):
        meta = self._meta()
        if not meta.model_name or meta.model_name not in self.env:
            return False
        lines = []
        try:
            rules = self._parsed_domain()
            formula = self._formula_domain()
            model = self.env[meta.model_name]
            total = model.search_count(rules)
            if formula:
                tree = formula_tools.parse(meta.formula, self.env)
                lines.append(str(_("Formula: %(formula)s", formula=formula_tools.describe(tree))))
                kept = model.search_count(rules + formula)
                lines.append(str(_(
                    "%(kept)s of the %(total)s records the rules keep also match the formula.",
                    kept=kept, total=total)))
            else:
                lines.append(str(_("%(total)s records match the rules.", total=total)))
            lines.append(str(_("Before the dashboard's period and filters.")))
        except (UserError, ValidationError, AccessError, ValueError) as error:
            lines.append(str(error.args[0] if getattr(error, 'args', None) else error))
        return '\n'.join(lines)

    def _parsed_domain(self):
        """The widget's own domain, as a list, through the module's one helper."""
        self.ensure_one()
        meta = self._meta()
        return domain_tools.eval_domain(self.env, meta.domain, meta.name or '?')

    @api.onchange('model_id')
    def _onchange_model_id(self):
        """A field of the old model means nothing on the new one."""
        self.measure_field_id = False
        self.group_field_id = False
        self.sub_group_field_id = False
        self.sub_group_model_id = False
        self.sub_group_path = False
        self.formula = False
        self.date_field_id = False
        self.list_order_field_id = False
        self.column_ids = [(5, 0, 0)]
        self.domain = '[]'

    @api.onchange('measure', 'line_measure')
    def _onchange_measure(self):
        """A field picked for a distinct count (a customer) is no number to
        sum, and a number picked for a sum is fine to count - so only the
        first is cleared."""
        for measure, name in (('measure', 'measure_field_id'),
                              ('line_measure', 'line_measure_field_id')):
            field = self[name].sudo()
            if field and self[measure] != 'count_distinct' and field.ttype not in NUMERIC_TYPES:
                self[name] = False

    @api.onchange('kind')
    def _onchange_kind(self):
        if self.kind in ('tile', 'kpi'):
            self.group_field_id = False
            self.sub_group_field_id = False
            self.sub_group_model_id = False
            self.sub_group_path = False
        if self.kind != 'kpi':
            self.target_display = 'none'

    @api.onchange('period_mode')
    def _onchange_period_mode(self):
        if self.period_mode != 'preset':
            self.period = False
        if self.period_mode != 'range':
            self.date_from = False
            self.date_to = False

    # ------------------------------------------------------------------
    # Pickers: what the form offers a designer to choose from
    # ------------------------------------------------------------------

    @api.model
    def picker_models(self):
        """The models a designer may build a widget on, for the form's picker.

        Only models the model policy allows **and** the current user may read
        (Odoo's own access rights, as that user). The labels come from
        ``ir.model``, read with sudo: ordinary employees - designers who are
        not administrators among them - cannot read ``ir.model`` at all, and a
        model's *name* is not data. No record of any listed model is read.
        """
        self.env['dashboard.board']._check_may_design()
        names = domain_tools.readable_model_names(self.env)
        labels = {row['model']: row['name'] for row in self.env['ir.model'].sudo(
            ).search_read([('model', 'in', names)], ['model', 'name'])}
        IrModel = self.env['ir.model']
        entries = [{'id': IrModel._get_id(name), 'model': name,
                    'label': '%s (%s)' % (labels.get(name) or name, name)}
                   for name in names]
        return sorted((entry for entry in entries if entry['id']),
                      key=lambda entry: entry['label'].lower())

    @api.model
    def picker_fields(self, model_name, role):
        """The fields of ``model_name`` a designer may pick for ``role``.

        Read with ``fields_get`` **as the user**, so a field restricted to a
        group the user is not in is not offered. Only stored fields of the
        types the role takes (and, for an axis, groupable ones). The ids are
        looked up from ``ir.model.fields`` by name - metadata, not data.
        """
        self.env['dashboard.board']._check_may_design()
        if role not in PICKER_ROLES:
            raise UserError(_("%(role)s is not a kind of field a widget uses.",
                              role=str(role)[:20]))
        if not isinstance(model_name, str) or not model_name:
            return []
        domain_tools.check_model_allowed(self.env, model_name)
        domain_tools.check_model_readable(self.env, model_name)
        types, groupable = PICKER_ROLES[role]
        described = self.env[model_name].fields_get(
            attributes=['string', 'type', 'store', 'groupable'])
        ids = self.env['ir.model.fields']._get_ids(model_name)
        entries = []
        for name, info in described.items():
            if not info.get('store') or info.get('type') not in types:
                continue
            if groupable and not info.get('groupable', True):
                continue
            if name not in ids:
                continue
            entries.append({
                'id': ids[name], 'name': name, 'type': info['type'],
                'label': '%s (%s)' % (info.get('string') or name, name),
            })
        return sorted(entries, key=lambda entry: entry['label'].lower())

    @api.model
    def picker_split_models(self, model_name):
        """The models a chart on ``model_name`` can be split by, for the form's
        Split By Model picker: the model itself, then every model its records
        reach through stored many-to-one fields, nearest first, at most
        MAX_SPLIT_DEPTH steps away - each with the route there.

        Only models the model policy allows and the user may read, and only
        fields ``fields_get`` shows the user. Where several routes lead to the
        same model at the same distance (an order's customer, invoice address
        and delivery address), each is offered: they are different splits.
        """
        self.env['dashboard.board']._check_may_design()
        if not isinstance(model_name, str) or not model_name:
            return []
        domain_tools.check_model_allowed(self.env, model_name)
        domain_tools.check_model_readable(self.env, model_name)
        allowed = set(domain_tools.readable_model_names(self.env))
        routes = self._split_routes(model_name, allowed)
        labels = {row['model']: row['name'] for row in self.env['ir.model'].sudo(
            ).search_read([('model', 'in', list(routes))], ['model', 'name'])}
        IrModel = self.env['ir.model']
        entries = []
        for depth, _label, model in sorted(
                (len(found[0][0].split('.')) if found[0][0] else 0,
                 (labels.get(model) or model).lower(), model)
                for model, found in routes.items()):
            for path, via in routes[model]:
                model_id = IrModel._get_id(model)
                if not model_id:
                    continue
                label = '%s (%s)' % (labels.get(model) or model, model)
                entries.append({
                    'id': model_id, 'model': model, 'path': path, 'depth': depth,
                    'via': ' › '.join(via),
                    'label': label if not path else '%s · via %s' % (label, ' › '.join(via)),
                })
        return entries

    @api.model
    def picker_condition_models(self, model_name):
        """The models a widget on ``model_name`` can put a condition on, for the
        form's "Add a condition on" picker: the model itself, then every model
        its records reach - through many-to-one, one-to-many and many-to-many
        fields, at most MAX_SPLIT_DEPTH steps away - each with its route and
        the rule a pick adds. Through a "many" field a condition reads "any
        of them matches" (a line whose product has an attribute named Color),
        which is what Odoo's domains do.

        Only models the model policy allows and the user may read; the rule
        starts on the model's name field ("contains", nothing typed yet - it
        keeps everything until a value is written), or "is set".
        """
        self.env['dashboard.board']._check_may_design()
        if not isinstance(model_name, str) or not model_name:
            return []
        domain_tools.check_model_allowed(self.env, model_name)
        domain_tools.check_model_readable(self.env, model_name)
        allowed = set(domain_tools.readable_model_names(self.env))
        # Through stored relations only: a computed one may be searchable by a
        # method of its own that cannot follow a path further ("any").
        routes = self._split_routes(model_name, allowed, relations=RELATION_TYPES)
        labels = {row['model']: row['name'] for row in self.env['ir.model'].sudo(
            ).search_read([('model', 'in', list(routes))], ['model', 'name'])}
        entries = []
        for depth, _label, model in sorted(
                (len(found[0][0].split('.')) if found[0][0] else 0,
                 (labels.get(model) or model).lower(), model)
                for model, found in routes.items()):
            Model = self.env[model]
            name_field = Model._fields.get(Model._rec_name or '')
            for path, via in routes[model]:
                if name_field is not None and name_field.store and name_field.type == 'char':
                    target = '%s.%s' % (path, name_field.name) if path else name_field.name
                    rule = [target, 'ilike', '']
                elif path:
                    rule = [path, '!=', False]
                else:
                    rule = ['id', '!=', False]
                label = '%s (%s)' % (labels.get(model) or model, model)
                entries.append({
                    'model': model, 'path': path, 'depth': depth, 'rule': rule,
                    'via': ' › '.join(via),
                    'label': label if not path else '%s · via %s' % (label, ' › '.join(via)),
                })
        return entries

    @api.model
    def _search_is_custom_view(self, model_name):
        """A model with no table of its own and a search of its own (such as
        account.code.mapping, which refuses any plain search): it cannot be
        filtered or grouped through a path, so it is never offered as a step.
        Ordinary SQL views (sale.report) search the usual way and stay."""
        model = self.env[model_name]
        return not model._auto and type(model)._search is not models.BaseModel._search

    @api.model
    def _split_routes(self, model_name, allowed, relations=('many2one',), attribute='store'):
        """``{model: [(path, [field labels]), ...]}`` for every model reached
        from ``model_name``, breadth first. A model keeps the routes of the
        distance it is first reached at; models further on are reached through
        its first route only, so the list stays a list and not every path."""
        found = {model_name: [('', [])]}
        frontier = [(model_name, '', [])]
        for _depth in range(MAX_SPLIT_DEPTH):
            reached = {}
            for model, path, via in frontier:
                described = self.env[model].fields_get(
                    attributes=['string', 'type', 'store', 'searchable', 'relation'])
                for name in sorted(described, key=lambda key: (key in SPLIT_LAST, key)):
                    info = described[name]
                    comodel = info.get('relation')
                    if info.get('type') not in relations or not info.get(attribute) \
                            or comodel not in allowed or comodel in found \
                            or self._search_is_custom_view(comodel):
                        continue
                    routes = reached.setdefault(comodel, [])
                    if len(routes) < MAX_SPLIT_ROUTES:
                        routes.append(('%s.%s' % (path, name) if path else name,
                                       via + [info.get('string') or name]))
            found.update(reached)
            frontier = [(model, routes[0][0], routes[0][1])
                        for model, routes in reached.items()
                        if routes[0][0].split('.')[-1] not in SPLIT_LAST]
        return found

    @api.model
    def picker_actions(self, model_name):
        """The window actions on ``model_name`` a designer may choose for
        "Open with": the ones they may use themselves (no groups, or a group
        they are in). Names only, read with sudo: employees cannot read
        ``ir.actions.act_window``, and an action's name is not data."""
        self.env['dashboard.board']._check_may_design()
        if not isinstance(model_name, str) or not model_name:
            return []
        domain_tools.check_model_allowed(self.env, model_name)
        user_groups = self.env.user.all_group_ids
        actions = self.env['ir.actions.act_window'].sudo().search(
            [('res_model', '=', model_name)])
        entries = [{'id': action.id,
                    'label': '%s (%s)' % (action.name, action.xml_id or action.id)}
                   for action in actions
                   if not action.group_ids or action.group_ids & user_groups]
        return sorted(entries, key=lambda entry: entry['label'].lower())

    # ------------------------------------------------------------------
    # Reading the figures
    # ------------------------------------------------------------------

    def _meta(self):
        """This widget, for reading *metadata* only.

        Odoo grants ordinary employees no access whatsoever to
        ir.model.fields - `base.group_user` is 0,0,0,0 on it in core's own
        access file. Working out that a widget groups by `state`, that `state`
        is a selection, and that its label is "Status" therefore needs sudo, or
        a dashboard works for administrators and for nobody else.

        The product this replaces met the same wall and solved it by granting
        every internal user read on ir.model.fields and ir.model - widening two
        of Odoo's own rules to avoid typing sudo(). A field's name, type and
        label are not sensitive; the records they describe are, and those are
        read by ``_target`` below, as the user, with every rule applying. That
        is the line, and this is the only place in the module that crosses it.
        """
        return self.sudo()

    def _drill_levels(self):
        """The drill levels in force: a chart's levels that still have a
        field, in order, at most four."""
        meta = self._meta()
        if meta.kind not in CHART_KINDS:
            return meta.drill_ids.browse()
        return meta.drill_ids.filtered('group_field_id').sorted(
            lambda line: (line.sequence, line.id))[:MAX_DRILL_LEVELS]

    def _axis(self):
        """What the chart groups by at the drill level in force.

        The level comes from the context (``dashboard_designer_level``), which only this
        module's own read paths set, after checking the drill path; any other
        value reads as the widget's own axis.
        """
        meta = self._meta()
        level = self.env.context.get('dashboard_designer_level') or 0
        if level and isinstance(level, int) and not isinstance(level, bool):
            levels = self._drill_levels()
            if 0 < level <= len(levels):
                line = levels[level - 1]
                return Axis(level=level, group_field=line.group_field_id,
                            interval=line.group_interval or 'month',
                            kind=line.kind or meta.kind,
                            sort_order=line.sort_order or 'auto',
                            limit=line.limit or DEFAULT_LIMIT,
                            split_field=meta.sub_group_field_id.browse(),
                            split_path='')
        return Axis(level=0, group_field=meta.group_field_id,
                    interval=meta.group_interval or 'month', kind=meta.kind,
                    sort_order=meta.sort_order, limit=meta.limit,
                    split_field=meta.sub_group_field_id,
                    split_path=meta.sub_group_path or '' if meta.sub_group_field_id else '')

    @staticmethod
    def _on_path(condition, path):
        """``condition`` - a domain on the Split By Model's field - as a domain
        on the widget's model, through ``path`` (product_id.product_tmpl_id.
        categ_id + name -> product_id.product_tmpl_id.categ_id.name)."""
        if not path:
            return condition
        result = []
        for term in condition:
            if not isinstance(term, (list, tuple)):
                result.append(term)
                continue
            name = '%s.%s' % (path, term[0])
            if len(term) == 3 and term[1] == '=' and term[2] is False:
                # "No value" is what the group-by counts as none: an empty
                # field at the end, *or an empty step on the way* (a contact
                # with no country has no country currency either). Odoo reads
                # a.b = False as "a is set and its b is empty", so each step
                # is asked for separately.
                hops = path.split('.')
                terms = [('.'.join(hops[:count]), '=', False)
                         for count in range(1, len(hops) + 1)] + [(name, '=', False)]
                result += ['|'] * (len(terms) - 1) + terms
            else:
                result.append((name,) + tuple(term[1:]))
        return result

    def _tz_name(self):
        """The time zone dates are bucketed and bounded in: the request's,
        else the user's, else UTC - one answer for grouping, periods and
        click-through, so a bar and the records it opens always agree."""
        name = self.env.context.get('tz')
        if name in pytz.all_timezones_set:
            return name
        name = self.env.user.tz
        return name if name in pytz.all_timezones_set else 'UTC'

    def _target(self):
        """The model this widget reads, as the reader.

        Deliberately not sudo. A dashboard widget is an aggregate the ORM is
        perfectly happy to run, so record rules, access rights and multi-company
        all apply exactly as they do on the model's own screens.
        """
        self.ensure_one()
        model = self.env.get(self.sudo().model_name)
        if model is None:
            raise UserError(_(
                "%(model)s is not installed in this database.",
                model=self.sudo().model_name))
        return model.with_context(tz=self._tz_name())

    def _board_range(self):
        """The dashboard's "Between Two Dates", as ``(date, date)``.

        The reader's own dates come through the context (``load_board`` puts
        them there); without them, the dashboard's stored dates. Either may be
        empty, which leaves that side open.
        """
        dates = self.env.context.get('dashboard_designer_range')
        if dates is None:
            board = self._meta().board_id
            return board.date_from or None, board.date_to or None
        return tuple(fields.Date.to_date(value) if value else None
                     for value in dates)

    def _period_choice(self, period):
        """``(key, date_from, date_to)``: the period this widget reads.

        ``key`` is a period key; for "Between Two Dates" it is ``custom`` and
        the two dates say which. A widget with no date field, or set to ignore
        the period, never gets here.
        """
        self.ensure_one()
        meta = self._meta()
        mode = meta.period_mode
        if mode == 'range' or (meta.period == 'custom' and mode != 'ignore'):
            # An own range; a 1.0.0 widget pinned to "Between Two Dates" with
            # no dates reads as unbounded, as it always did (M6).
            return 'custom', meta.date_from or None, meta.date_to or None
        if meta.period and mode in ('preset', 'follow'):
            # 'follow' with a period is a definition written before period
            # modes existed: the pinned period wins, as in 1.0.0.
            return meta.period, None, None
        key = period or 'all'
        if key == 'custom':
            return ('custom',) + self._board_range()
        return key, None, None

    def _reads_period(self):
        meta = self._meta()
        return bool(meta.date_field_id) and meta.period_mode != 'ignore'

    def _period_domain(self, period):
        """The date part of the domain, for the period in force.

        Returns ``(domain, resolved)``; ``resolved`` is what the previous-period
        comparison needs, or None when there is no natural previous period.
        """
        self.ensure_one()
        if not self._reads_period():
            return [], None
        key, date_from, date_to = self._period_choice(period)
        if key == 'custom':
            if date_from and date_to and date_from > date_to:
                raise UserError(_("The first date is after the second."))
            return self._between(*range_bounds(date_from, date_to)), None
        if key not in PERIOD_KEYS:
            raise UserError(_("%(period)s is not a period this dashboard knows.",
                              period=str(key)[:40]))
        today = fields.Date.context_today(self.with_context(tz=self._tz_name()))
        now = fields.Datetime.context_timestamp(
            self.with_context(tz=self._tz_name()),
            fields.Datetime.now()).replace(tzinfo=None)
        week_start = int(self.env['res.lang']._get_data(
            code=self.env.user.lang or 'en_US').week_start or 1) - 1

        start, end = bounds(key, today, now, week_start)
        return self._between(start, end), (key, today, now, week_start)

    def _between(self, start, end):
        """A half-open range on the widget's date field.

        ``>=`` and ``<``, never ``<=``: consecutive periods then tile without
        overlapping, and a record written at midnight is counted once.
        """
        self.ensure_one()
        meta = self._meta()
        return self._range_on(meta.date_field_id, start, end)

    def _range_on(self, field, start, end):
        name = field.name
        is_date = field.ttype == 'date'
        domain = []
        for operator, value in (('>=', start), ('<', end)):
            if value is None:
                continue
            if is_date:
                day = value.date() if isinstance(value, datetime) else value
                domain.append((name, operator, fields.Date.to_string(day)))
            else:
                domain.append((name, operator, fields.Datetime.to_string(
                    self._to_utc(value))))
        return domain

    def _to_utc(self, naive_local):
        """A wall-clock time in the user's zone, as the naive UTC Odoo stores."""
        zone = pytz.timezone(self._tz_name())
        return zone.localize(naive_local).astimezone(pytz.utc).replace(tzinfo=None)

    def _filter_domain(self, filter_ids):
        """The domain of the dashboard filters the reader has switched on."""
        return self._filter_part(filter_ids)[0]

    def _filter_part(self, filter_ids):
        """``(domain, names not applied)`` of the switched-on filters.

        Only filters of this widget's dashboard that the reader may see count:
        they are searched as the reader, so an id of another dashboard's
        filter, or of somebody else's personal filter, is ignored rather than
        applied. Inside a group they are combined with OR, across groups with
        AND; a filter that means nothing on this widget's model is named
        instead of being applied (``dashboard.filter._combine``).
        """
        self.ensure_one()
        ids = [value for value in filter_ids or ()
               if isinstance(value, int) and not isinstance(value, bool)]
        board = self._meta().board_id
        if not ids or not board:
            return [], []
        Filter = self.env['dashboard.filter']
        records = Filter.search([('id', 'in', ids), ('board_id', '=', board.id)])
        records = records.filtered(
            lambda record: not record.user_id or record.user_id == self.env.user)
        return Filter._combine(records, self._meta().model_name)

    def _condition_part(self):
        """``(domain, conditions not applied)`` of the reader's ad-hoc
        conditions on the dashboard's filterable fields.

        They come from the context (``dashboard_designer_conditions``, set by the read
        paths from their ``conditions`` argument) and are checked again here,
        against this dashboard's filterable fields, as the reader - whatever
        put them in the context.
        """
        self.ensure_one()
        conditions = self.env.context.get('dashboard_designer_conditions')
        board = self.board_id
        if not conditions or not board:
            return [], []
        Filter = self.env['dashboard.filter']
        normalised = Filter._normalise_conditions(board, conditions)
        return Filter._conditions_for(board, normalised, self._meta().model_name)

    def _extra_domain(self, filter_ids):
        """``(domain, names not applied)``: switched-on filters and ad-hoc
        conditions together - everything the reader narrowed the dashboard
        by, besides the period."""
        domain, not_applied = self._filter_part(filter_ids)
        more, missed = self._condition_part()
        selected, unselected = self._selection_part()
        return domain + more + selected, not_applied + missed + unselected

    def _aggregate_spec(self):
        self.ensure_one()
        meta = self._meta()
        if meta.measure == 'count':
            return '__count'
        return '%s:%s' % (meta.measure_field_id.name, meta.measure)

    def _groupby_spec(self, field):
        self.ensure_one()
        field = field.sudo()
        if field.ttype in ('date', 'datetime'):
            interval = self._axis().interval
            if interval == 'hour' and field.ttype == 'date':
                interval = 'day'
            return '%s:%s' % (field.name, interval)
        return field.name

    def _currency_spec(self):
        """An aggregate listing the currencies of a monetary measure.

        Added to the *same* ``_read_group`` as the figure, so a sum that adds
        euros to dollars can say so (edge case 5) at no extra query. None when
        the measure is not monetary or its currency field is not stored.
        """
        meta = self._meta()
        field = meta.measure_field_id
        if meta.measure in ('count', 'count_distinct', 'formula') or not field \
                or field.ttype != 'monetary':
            return None
        model = self.env.get(meta.model_name)
        model_field = model._fields.get(field.name) if model is not None else None
        if model_field is None or model_field.type != 'monetary':
            return None
        currency_name = model_field.get_currency_field(model)
        currency_field = model._fields.get(currency_name) if currency_name else None
        if currency_field is None or not currency_field.store:
            return None
        return '%s:array_agg_distinct' % currency_name

    def _render(self, period=None, filter_ids=(), *, pages=None, drills=None):
        """Every widget in ``self``. ``pages`` and ``drills`` map a widget id
        to the list page and the drill-down path the reader is on."""
        restore = self._statement_timeout() if self else None
        pages = pages or {}
        drills = drills or {}
        return [widget.with_context(dashboard_designer_drill=drills.get(widget.id))._render_one(
                    period, filter_ids, timeout_restore=restore,
                    page=pages.get(widget.id, 0))
                for widget in self]

    def _statement_timeout(self):
        """The statement timeout in force, to put back after each widget."""
        self.env.cr.execute(SQL("SHOW statement_timeout"))
        return self.env.cr.fetchone()[0]

    @contextmanager
    def _isolated(self, restore=None):
        """One widget's queries, in their own savepoint and time limit.

        A widget whose query fails at the database (a bad date literal in a
        domain, a cancelled statement) aborts the transaction it runs in; in a
        savepoint, it rolls back to the savepoint and the next widget starts
        clean. ``SET LOCAL`` survives the release of a savepoint until the end
        of the transaction, so the previous timeout is put back explicitly
        after every widget, not left to the savepoint.
        """
        cr = self.env.cr
        if restore is None:
            restore = self._statement_timeout()
        try:
            with cr.savepoint():
                cr.execute(SQL("SET LOCAL statement_timeout = %s",
                               '%dms' % WIDGET_TIMEOUT_MS))
                yield
        finally:
            cr.execute(SQL("SET LOCAL statement_timeout = %s", restore))

    def _display_options(self):
        """How the client should draw the figures: decimals, unit, legend,
        refresh. Every key is new in 1.1.0 and optional for the client."""
        meta = self._meta()
        group = self._axis().group_field
        options = {
            'decimals': None if meta.decimals == 'auto' else int(meta.decimals),
            'legend': meta.legend,
            'refresh': (None if meta.refresh_interval == 'inherit'
                        else int(meta.refresh_interval)),
            'key_interval': (self._groupby_spec(group).split(':')[1]
                             if group and group.ttype in DATE_TYPES else False),
            'higher_is_better': meta.higher_is_better,
            'measure': meta.measure,
            'currency': False,
            'reference': (meta.reference_value
                          if meta.reference_line and meta.kind in REFERENCE_KINDS else None),
        }
        if meta.unit == 'currency':
            options['currency'] = self._currency_option(self.env.company.currency_id)
        return options

    @staticmethod
    def _currency_option(currency):
        return {
            'symbol': currency.symbol or currency.name,
            'position': currency.position or 'after',
            'digits': currency.decimal_places,
        }

    def _currency_unit(self, currencies):
        """What the figures say about their currency, from the currencies of
        the records that were read (ids, from ``_currency_spec``).

        More than one: the sum adds them as plain numbers, and the card warns
        (the label stays the company's). Exactly one: with the unit set, the
        figures are labelled with *that* currency - a sum of dollar orders is
        dollars, whatever the company's currency. None (no records, or not
        monetary): nothing to add, the company's currency from
        ``_display_options`` stands.
        """
        if len(currencies) > 1:
            return {'currency_mixed': True}
        if len(currencies) == 1 and self._meta().unit == 'currency':
            currency = self.env['res.currency'].browse(next(iter(currencies)))
            return {'currency': self._currency_option(currency)}
        return {}

    def _render_one(self, period=None, filter_ids=(), *, timeout_restore=None,
                    page=0):
        """One widget's figures, or the reason there are none.

        Every failure is caught and returned on the widget's own card, and the
        other widgets carry on. Access, validation and user errors say what is
        wrong in their own words. Anything else is logged with a short
        reference and the card shows only the reference: a database error's
        text is for the log, not for every reader of the dashboard.
        """
        self.ensure_one()
        meta = self._meta()
        rendered = {
            'id': self.id,
            'name': meta.name,
            'kind': meta.kind,
            'colour': meta.colour,
            'icon': meta.icon if meta.icon and ICON_PATTERN.match(meta.icon) else '',
            'column': meta.column,
            'row': meta.row,
            'width': meta.width,
            'height': meta.height,
            'click_through': meta.click_through,
            'model': meta.model_name,
            'subtitle': self._subtitle(period),
            'error': False,
        }
        widget = self.with_context(dashboard_designer_page=page) if page else self
        try:
            rendered.update(self._display_options())
            with self._isolated(timeout_restore):
                rendered.update(widget._figures(period, filter_ids))
        except AccessError:
            rendered['error'] = _("You do not have access to %(model)s.",
                                  model=meta.model_id.name or meta.model_name)
        except (UserError, ValidationError) as error:
            rendered['error'] = str(error.args[0] if error.args else error)
        except psycopg2.errors.QueryCanceled:
            _logger.info("Dashboard widget %s stopped by its time limit", self.id)
            rendered['error'] = _(
                "This widget took longer than %(seconds)s seconds and was "
                "stopped. Narrow its period or filter.",
                seconds=max(1, WIDGET_TIMEOUT_MS // 1000))
        except Exception as error:                      # noqa: BLE001
            reference = uuid.uuid4().hex[:8]
            _logger.info("Dashboard widget %s failed (error reference %s): "
                         "%s: %s", self.id, reference,
                         type(error).__name__, error)
            _logger.debug("Dashboard widget %s traceback", self.id, exc_info=True)
            rendered['error'] = _(
                "This widget could not be read (error reference %(reference)s).",
                reference=reference)
        return rendered

    def _subtitle(self, period):
        """What the number is, said on the widget.

        Every dashboard shows numbers; almost none say what they are. This is
        eight lines and it is the difference between a screenshot that still
        means something next month and one that does not.
        """
        self.ensure_one()
        meta = self._meta()
        if meta.kind == 'range' and meta.measure_field_id:
            field = meta.measure_field_id
            what = _("Average of %(field)s, lowest to highest",
                     field=field.field_description or field.name)
        elif meta.measure == 'count':
            what = _("Number of records")
        elif meta.measure == 'formula' and meta.kind != 'range':
            try:
                what = self._measure().label
            except ValidationError:
                what = meta.measure_formula or ''
        else:
            what = '%s of %s' % (
                dict(self._fields['measure']._description_selection(self.env))
                [meta.measure],
                meta.measure_field_id.field_description
                or meta.measure_field_id.name)
        when = self._period_label(period)
        if when:
            return '%s, %s' % (what, when)
        return str(what)

    def _period_label(self, period):
        """The period in force, in words, or '' when there is none."""
        if not self._reads_period():
            return ''
        try:
            key, date_from, date_to = self._period_choice(period)
        except (UserError, ValueError):
            return ''
        if key == 'all':
            return ''
        if key == 'custom':
            if not date_from and not date_to:
                return str(_("custom range not set"))

            def day(value):
                return format_date(self.env, value)
            if date_from and date_to:
                return str(_("%(start)s to %(end)s", start=day(date_from),
                             end=day(date_to)))
            if date_from:
                return str(_("from %(start)s", start=day(date_from)))
            return str(_("until %(end)s", end=day(date_to)))
        return str(dict(self._fields['period']._description_selection(
            self.env)).get(key, key))

    def _figures(self, period, filter_ids):
        self.ensure_one()
        target = self._target()
        target.check_access('read')
        reason = domain_tools.policy_refusal(self.env, self._meta().model_name)
        if reason:
            raise UserError(reason)

        date_domain, resolved = self._period_domain(period)
        extra, not_applied = self._extra_domain(filter_ids)
        domain = self._conditions_domain() + date_domain + extra

        kind = self._meta().kind
        if kind == 'list':
            figures = self._list_figures(target, domain)
        elif kind == 'pivot':
            figures = self._pivot_figures(target, domain)
        elif kind == 'slicer':
            figures = self._slicer_figures(target, domain)
        elif kind in ('tile', 'kpi'):
            figures = self._single_figure(target, domain, resolved, filter_ids)
        else:
            level, condition, drill = self._drill_state(
                self.env.context.get('dashboard_designer_drill'), domain, target)
            widget = self.with_context(dashboard_designer_level=level)
            figures = widget._chart_figures(target, domain + condition)
            if drill:
                axis = widget._axis()
                group = axis.group_field
                figures.update(
                    drill=drill, kind=axis.kind,
                    key_interval=(widget._groupby_spec(group).split(':')[1]
                                  if group.ttype in DATE_TYPES else False))
        if not_applied:
            # Said on the card: these filters mean nothing on this model, so
            # its figure is not narrowed by them.
            figures['not_filtered'] = not_applied
        if any(isinstance(term, formula_tools.Domain) for term in figures.get('domain') or ()):
            # A formula is SQL, which does not travel as JSON; nothing in the
            # browser reads the figures' domain (clicks ask the server).
            figures.pop('domain')
        return figures

    # ------------------------------------------------------------------
    # Drill-down
    # ------------------------------------------------------------------

    def _drill_state(self, path, domain, target, strict=False):
        """``(level, condition, info)`` for the drill-down path the reader is on.

        ``path`` is a list of the segments clicked, one per level, each the
        raw ``key`` (and on the first level of a split chart ``series_key``)
        the figures returned. Every key is checked against its level's field
        as for a click-through (spec 4.6). A path that does not fit, or whose
        segment no longer holds anything (the period or filters changed), goes
        back to the top level and says so - unless ``strict``, where a path
        that does not fit is refused.

        ``info`` is what the card draws (levels, breadcrumbs, whether a click
        drills further), or None for a widget without drill-down.
        """
        self.ensure_one()
        meta = self._meta()
        levels = self._drill_levels()
        info = None
        if meta.kind in CHART_KINDS and meta.drill_ids:
            info = {
                'levels': len(levels) + 1,
                'level': 0,
                'path': [],
                'crumbs': [str(_("All"))],
                'can_drill': bool(levels),
                'reset': False,
                'notice': False,
            }
            if len(levels) < min(len(meta.drill_ids), MAX_DRILL_LEVELS):
                info['notice'] = str(_(
                    "A drill-down level of this widget lost its field and is "
                    "skipped."))
        if not path:
            return 0, [], info
        refused = UserError(_("That drill-down path is not one of this widget's."))
        if info is None or not isinstance(path, list) or len(path) > len(levels):
            if strict:
                raise refused
            if info:
                info['reset'] = True
            return 0, [], info
        condition, crumbs, clean = [], [], []
        try:
            for index, segment in enumerate(path):
                part, label, kept = self.with_context(
                    dashboard_designer_level=index)._drill_segment(segment, index)
                condition += part
                crumbs.append(label)
                clean.append(kept)
        except UserError:
            if strict:
                raise
            info['reset'] = True
            return 0, [], info
        if not strict and not target.search(domain + condition, limit=1):
            # The segment is gone - another period, another filter.
            info['reset'] = True
            return 0, [], info
        info.update(level=len(clean), path=clean, crumbs=info['crumbs'] + crumbs,
                    can_drill=len(clean) < len(levels))
        return len(clean), condition, info

    def _drill_segment(self, segment, level):
        """``(condition, label, segment)`` of one clicked segment at the level
        in the context. "Others" cannot be drilled into: it opens records."""
        axis = self._axis()
        refused = UserError(_("That segment is not one of this widget's."))
        if not isinstance(segment, dict) or 'key' not in segment \
                or set(segment) - {'key', 'series_key'}:
            raise refused
        if 'series_key' in segment and (level or not axis.split_field):
            raise refused
        condition, labels = [], []
        for name, field in (('key', axis.group_field),
                            ('series_key', axis.split_field)):
            if name not in segment:
                continue
            key = segment[name]
            if isinstance(key, dict):
                raise UserError(_("The Others group cannot be drilled into; "
                                  "click it to open its records."))
            path = axis.split_path if name == 'series_key' else ''
            condition += self._on_path(self._key_condition(field, key), path)
            labels.append(self._key_label(field, key))
        kept = {name: segment[name] for name in ('key', 'series_key')
                if name in segment}
        return condition, ' / '.join(labels), kept

    def _one_figure(self, target, domain):
        """``(value, currency ids)`` of one ungrouped read.

        An average, minimum or maximum over no records at all is not zero; it
        is nothing, and comes back as None (the card shows a dash).
        """
        meta = self._meta()
        if meta.measure == 'formula':
            return self._grouped(target, domain, [], self._measure())[0][1], set()
        aggregate = self._aggregate_spec()
        specs = [aggregate] if aggregate == '__count' else [aggregate, '__count']
        currency = self._currency_spec()
        if currency:
            specs.append(currency)
        row = target._read_group(domain, [], specs)[0]
        value = row[0]
        if aggregate != '__count' and meta.measure in ('avg', 'min', 'max') \
                and not row[1]:
            value = None
        else:
            value = value or 0
        return value, (self._currencies(row[-1]) if currency else set())

    def _one_number(self, target, domain):
        return self._one_figure(target, domain)[0]

    def _single_figure(self, target, domain, resolved, filter_ids):
        meta = self._meta()
        value, currencies = self._one_figure(target, domain)
        values = {'value': value, 'domain': domain}
        values.update(self._currency_unit(currencies))
        if meta.kind == 'kpi' and meta.target_display != 'none':
            values['target'] = meta.target_value
            values['target_display'] = meta.target_display
            if meta.target_display == 'progress' and meta.target_value \
                    and value is not None:
                values['progress'] = value / meta.target_value * 100
        if meta.compare and resolved:
            effective, today, now, week_start = resolved
            previous = previous_bounds(effective, today, now, week_start)
            if previous:
                before = (self._conditions_domain()
                          + self._between(*previous)
                          + self._extra_domain(filter_ids)[0])
                earlier = self._one_figure(target, before)[0]
                values['previous'] = earlier
                values['change'] = (
                    ((value - earlier) / abs(earlier) * 100)
                    if earlier and value is not None else None)
                values.update(self._trend(value, earlier))
        return values

    def _trend(self, value, earlier):
        """Which way the figure went, and whether that is good news.

        ``new`` when there was nothing before and is something now; ``same``
        when both are zero or equal. Whether a rise is good is the designer's
        call (higher or lower is better), and only colours the change.
        """
        if value is None or earlier is None:
            return {'trend': False, 'trend_good': None}
        if not earlier and not value:
            trend = 'same'
        elif not earlier:
            trend = 'new'
        elif value > earlier:
            trend = 'up'
        elif value < earlier:
            trend = 'down'
        else:
            trend = 'same'
        good = None
        if trend in ('up', 'down'):
            good = (trend == 'up') == self._meta().higher_is_better
        return {'trend': trend, 'trend_good': good}

    def _fold_specs(self):
        """Extra aggregates that let groups be folded into "Others" exactly.

        Counts and sums add up; an average is a sum over a count; a minimum of
        minimums and a maximum of maximums are exact too.
        """
        meta = self._meta()
        if meta.measure == 'avg':
            return ['%s:sum' % meta.measure_field_id.name, '__count']
        return []

    def _fold(self, parts):
        """Combine (value, extras) of disjoint groups into one value."""
        measure = self._meta().measure
        if not parts:
            return 0
        if measure == 'avg':
            total = sum(extra[0] or 0 for _value, extra in parts)
            count = sum(extra[1] or 0 for _value, extra in parts)
            return total / count if count else 0
        values = [value or 0 for value, _extra in parts]
        if measure == 'min':
            return min(values)
        if measure == 'max':
            return max(values)
        return sum(values)

    def _chart_order(self, aggregate, groupby):
        """The ORDER BY of a chart's read, from its sort option."""
        sort = self._axis().sort_order
        if sort == 'value_asc':
            return '%s ASC' % aggregate
        if sort == 'label_asc':
            return '%s ASC' % groupby
        if sort == 'label_desc':
            return '%s DESC' % groupby
        if sort == 'value_desc' or not self._is_ordered_by_time():
            return '%s DESC' % aggregate
        return None

    @staticmethod
    def _currencies(values):
        return {value.id if hasattr(value, 'id') else value
                for value in values or () if value}

    def _chart_figures(self, target, domain):
        """A chart's figures: its groups (and series), then - for a combo
        chart - the line, and the values shown as the designer chose."""
        meta = self._meta()
        axis = self._axis()
        if axis.kind == 'range':
            figures = self._range_figures(target, domain)
        elif meta.measure == 'formula':
            figures = (self._formula_split_figures(target, domain) if axis.split_field
                       else self._formula_chart_figures(target, domain))
        else:
            figures = self._plain_chart_figures(target, domain)
        if axis.kind in HEADLINE_KINDS and not figures.get('empty'):
            figures['headline'] = self._headline(target, domain, axis.kind)
        if axis.kind == 'combo' and not axis.split_field and not figures.get('empty'):
            self._add_line(figures, target, domain)
        self._show_values_as(figures, target, domain)
        return figures

    def _plain_chart_figures(self, target, domain):
        meta = self._meta()
        axis = self._axis()
        if axis.split_field:
            return self._split_figures(target, domain)
        aggregate = self._aggregate_spec()
        extras = self._fold_specs()
        currency = self._currency_spec()
        specs = [aggregate] + extras + ([currency] if currency else [])
        is_pie = axis.kind in PIE_KINDS
        shown = min(axis.limit, PIE_SLICES) if is_pie else min(axis.limit, MAX_LIMIT)
        groupby = self._groupby_spec(axis.group_field)

        rows = target._read_group(
            domain, [groupby], specs,
            order=self._chart_order(aggregate, groupby),
            limit=shown + 1,
        )
        truncated = len(rows) > shown
        rows = rows[:shown]
        currencies = set()
        buckets = []
        for row in rows:
            buckets.append((self._key(axis.group_field, row[0]),
                            self._label(axis.group_field, row[0]),
                            row[1] or 0, row[2:2 + len(extras)]))
            if currency:
                currencies |= self._currencies(row[-1])
        if self._sorts_by_time():
            buckets.sort(key=lambda bucket: (bucket[0] is None, bucket[0] or ''))

        keys, labels, data = [], [], []
        for key, label, value, _extra in buckets:
            keys.append(key)
            labels.append(self._unique(label, labels))
            data.append(value)

        others = False
        if truncated and is_pie and meta.measure != 'min' and meta.measure != 'max':
            # The rest of the pie, from one ungrouped read: the total less what
            # is shown. Bounded, unlike reading every remaining slice.
            total = target._read_group(domain, [], [aggregate] + extras)[0]
            shown_parts = [(value, extra) for _k, _l, value, extra in buckets]
            rest = self._remainder(total, shown_parts)
            if rest is not None:
                others = str(_("Others"))
                labels.append(others)
                keys.append(dict(OTHERS_KEY))
                data.append(rest)
                truncated = False

        figures = {
            'labels': labels,
            'keys': keys,
            'series': [{'label': str(meta.name), 'data': data}],
            'domain': domain,
            'others': bool(others),
            'truncated': truncated,
            'shown': shown,
            'empty': not buckets,
        }
        figures.update(self._currency_unit(currencies))
        return figures

    @staticmethod
    def _unique(label, taken):
        """``label``, or ``label (2)`` when two groups read the same - two
        customers both called "Martin" are two bars, not one."""
        if label not in taken:
            return label
        number = 2
        while '%s (%s)' % (label, number) in taken:
            number += 1
        return '%s (%s)' % (label, number)

    def _remainder(self, total, shown_parts):
        """``total`` less the groups shown, or None when it cannot be exact."""
        measure = self._meta().measure
        if measure in ('count', 'sum'):
            return (total[0] or 0) - sum(value or 0 for value, _extra in shown_parts)
        if measure == 'avg':
            rest_sum = (total[1] or 0) - sum(extra[0] or 0 for _v, extra in shown_parts)
            rest_count = (total[2] or 0) - sum(extra[1] or 0 for _v, extra in shown_parts)
            return rest_sum / rest_count if rest_count else None
        return None

    def _split_figures(self, target, domain):
        """A chart with a second dimension, drawn as series.

        The read is bounded: at most ``limit`` axis groups times eleven series
        (ten plus "Others") rows, where 1.0.0 read ``limit * limit``. Series
        past the ten largest are folded into one "Others" series, exactly.
        """
        axis_def = self._axis()
        aggregate = self._aggregate_spec()
        extras = self._fold_specs()
        currency = self._currency_spec()
        specs = [aggregate] + extras + ([currency] if currency else [])
        limit = min(axis_def.limit, MAX_LIMIT)
        axis_spec = self._groupby_spec(axis_def.group_field)
        rows = target._read_group(
            domain,
            [axis_spec, self._on_path([(self._groupby_spec(axis_def.split_field),)],
                                      axis_def.split_path)[0][0]],
            specs,
            order=self._chart_order(aggregate, axis_spec),
            limit=limit * (MAX_SERIES + 1),
        )

        axis = {}           # key -> label, in first-seen order
        series = {}         # series key -> {'label', 'points': {axis key: ...}}
        currencies = set()
        for row in rows:
            key = self._key(axis_def.group_field, row[0])
            if key not in axis:
                axis[key] = self._unique(
                    self._label(axis_def.group_field, row[0]), axis.values())
            series_key = self._key(axis_def.split_field, row[1])
            entry = series.setdefault(series_key, {
                'label': self._label(axis_def.split_field, row[1]),
                'points': {}})
            entry['points'][key] = (row[2], row[3:3 + len(extras)])
            if currency:
                currencies |= self._currencies(row[-1])

        axis_keys = list(axis)
        if self._sorts_by_time():
            axis_keys.sort(key=lambda key: (key is None, key or ''))
        truncated = len(axis_keys) > limit
        axis_keys = axis_keys[:limit]

        def weight(series_key):
            return abs(self._fold(list(series[series_key]['points'].values())))

        # The ten largest series are kept, in the order they first appear
        # (1.0.0's order); the rest are folded.
        largest = set(sorted(series, key=weight, reverse=True)[:MAX_SERIES])
        kept = [key for key in series if key in largest]
        folded = [key for key in series if key not in largest]
        datasets = [{'label': series[key]['label'],
                     'data': [(series[key]['points'].get(axis_key) or (0,))[0] or 0
                              for axis_key in axis_keys]}
                    for key in kept]
        series_keys = list(kept)
        if folded and self._meta().measure == 'count_distinct':
            # Distinct values of several series do not add up (a customer in
            # two of them would count twice): the rest is left out, and said.
            truncated, folded = True, []
        if folded:
            datasets.append({
                'label': str(_("Others")),
                'data': [self._fold([series[key]['points'][axis_key]
                                     for key in folded
                                     if axis_key in series[key]['points']])
                         for axis_key in axis_keys],
            })
            series_keys.append(dict(OTHERS_KEY))
        figures = {
            'labels': [axis[key] for key in axis_keys],
            'keys': axis_keys,
            'series': datasets,
            'series_keys': series_keys,
            'domain': domain,
            'others': bool(folded),
            'truncated': truncated,
            'shown': limit,
            'empty': not axis_keys,
        }
        figures.update(self._currency_unit(currencies))
        return figures

    # ------------------------------------------------------------------
    # Measures (1.1.15): distinct counts, calculated measures, combo lines,
    # values shown as a share or a running total, pivot tables and slicers
    # ------------------------------------------------------------------

    def _measure_label(self, aggregate, field):
        if aggregate == 'count':
            return str(_("Number of records"))
        name = dict(self._fields['measure']._description_selection(self.env)).get(aggregate, aggregate)
        if field:
            return '%s of %s' % (name, field.field_description or field.name)
        return str(name)

    def _measure(self):
        """The widget's measure (measures.py): a plain aggregate or a formula."""
        meta = self._meta()
        measure = measure_tools.Measure(
            self.env, meta.model_name, meta.measure, meta.measure_field_id,
            meta.measure_formula, label=self._measure_label(meta.measure, meta.measure_field_id))
        if meta.measure == 'formula':
            measure.label = measure.describe()
        return measure

    def _line_measure(self):
        """A combo chart's line: a second measure over the same groups."""
        meta = self._meta()
        aggregate = meta.line_measure or 'count'
        measure = measure_tools.Measure(
            self.env, meta.model_name, aggregate, meta.line_measure_field_id,
            meta.line_measure_formula,
            label=self._measure_label(aggregate, meta.line_measure_field_id))
        if aggregate == 'formula':
            measure.label = measure.describe()
        return measure

    def _grouped(self, target, domain, groupbys, measure, limit=None):
        """``[(group values, measure, {aggregate: value})]`` - one ``_read_group``
        as the reader, whatever the measure; ``groupbys`` empty gives one row."""
        specs = measure.specs
        rows = target._read_group(domain, groupbys, specs, limit=limit)
        width = len(groupbys)
        result = []
        for row in rows:
            values = dict(zip(specs, row[width:]))
            result.append((row[:width], measure.value(values), values))
        return result

    def _order_items(self, items):
        """Groups ({key, label, value}) in the chart's order, sorted here
        rather than by SQL (a calculated measure is only known once read).
        Groups with no value go last."""
        sort = self._axis().sort_order

        def by_value(item):
            return (item['value'] is None, -(item['value'] or 0))
        if sort == 'value_asc':
            return sorted(items, key=lambda item: (item['value'] is None, item['value'] or 0))
        if sort in ('label_asc', 'label_desc'):
            ordered = sorted(items, key=lambda item: str(item['label']).lower(),
                             reverse=sort == 'label_desc')
            return ordered
        if sort == 'auto' and self._is_ordered_by_time():
            return sorted(items, key=lambda item: (item['key'] is None, item['key'] or ''))
        return sorted(items, key=by_value)

    def _headline(self, target, domain, kind):
        """The big figure above a dot column or range chart: every record the
        chart counts - its total (or average, as the measure says), or for a
        range chart the overall average of its field."""
        if kind == 'range':
            field = self._meta().measure_field_id.name
            value = target._read_group(domain, [], ['%s:avg' % field])[0][0]
        else:
            value = self._one_figure(target, domain)[0]
        return {'value': value}

    def _range_figures(self, target, domain):
        """A range chart: for each group (and each Split By series, the four
        largest), the lowest, the highest and the average value of the field,
        in one query. ``data`` carries the averages, so ordering, clicks and
        selections work as on every chart; ``low`` and ``high`` the ends."""
        meta = self._meta()
        axis = self._axis()
        name = meta.measure_field_id.name
        specs = ['%s:min' % name, '%s:max' % name, '%s:avg' % name, '__count']
        axis_spec = self._groupby_spec(axis.group_field)
        groupbys = [axis_spec]
        if axis.split_field:
            groupbys.append(self._on_path([(self._groupby_spec(axis.split_field),)],
                                          axis.split_path)[0][0])
        sort = axis.sort_order
        if sort in ('value_desc', 'value_asc'):
            order = '%s:avg %s' % (name, 'DESC' if sort == 'value_desc' else 'ASC')
        elif sort in ('label_asc', 'label_desc'):
            order = '%s %s' % (axis_spec, 'DESC' if sort == 'label_desc' else 'ASC')
        elif self._is_ordered_by_time():
            order = '%s ASC' % axis_spec
        else:
            order = '%s:avg DESC' % name
        limit = min(axis.limit, MAX_LIMIT)
        rows = target._read_group(domain, groupbys, specs, order=order,
                                  limit=(limit + 1) * (RANGE_SERIES + 1 if axis.split_field else 1))
        groups, series = {}, {}
        for row in rows:
            key = self._key(axis.group_field, row[0])
            if key not in groups:
                groups[key] = self._unique(self._label(axis.group_field, row[0]), groups.values())
            series_key = self._key(axis.split_field, row[1]) if axis.split_field else False
            entry = series.setdefault(series_key, {
                'label': (self._label(axis.split_field, row[1]) if axis.split_field
                          else str(meta.name)),
                'points': {}, 'count': 0})
            low, high, avg, count = row[-4:]
            entry['points'][key] = (low, high, avg)
            entry['count'] += count
        keys = list(groups)
        truncated = len(keys) > limit
        keys = keys[:limit]
        kept = sorted(series, key=lambda key: series[key]['count'], reverse=True)[:RANGE_SERIES]
        kept = [key for key in series if key in kept]
        truncated = truncated or len(kept) < len(series)
        datasets = []
        for series_key in kept:
            points = series[series_key]['points']
            datasets.append({
                'label': series[series_key]['label'],
                'data': [(points.get(key) or (None, None, None))[2] for key in keys],
                'low': [(points.get(key) or (None, None, None))[0] for key in keys],
                'high': [(points.get(key) or (None, None, None))[1] for key in keys],
            })
        figures = {
            'labels': [groups[key] for key in keys], 'keys': keys, 'series': datasets,
            'domain': domain, 'others': False, 'truncated': truncated, 'shown': limit,
            'empty': not keys,
        }
        if axis.split_field:
            figures['series_keys'] = kept
        figures.update(self._currency_unit(set()))
        return figures

    def _formula_chart_figures(self, target, domain):
        """A chart of a calculated measure: every group read in one query,
        worked out, sorted, cut to Groups Shown. "Others" (a pie) is exact
        when the formula's parts add up."""
        meta = self._meta()
        axis = self._axis()
        measure = self._measure()
        field = axis.group_field
        rows = self._grouped(target, domain, [self._groupby_spec(field)], measure,
                             limit=FORMULA_GROUPS + 1)
        capped = len(rows) > FORMULA_GROUPS
        items = self._order_items([
            {'key': self._key(field, keys[0]), 'label': self._label(field, keys[0]),
             'value': value, 'parts': parts}
            for keys, value, parts in rows[:FORMULA_GROUPS]])
        is_pie = axis.kind in PIE_KINDS
        shown = min(axis.limit, PIE_SLICES) if is_pie else min(axis.limit, MAX_LIMIT)
        truncated = capped or len(items) > shown
        rest, items = items[shown:], items[:shown]
        keys, labels, data = [], [], []
        for item in items:
            keys.append(item['key'])
            labels.append(self._unique(item['label'], labels))
            data.append(item['value'])
        others = False
        if truncated and is_pie and not capped:
            folded = measure.fold([item['parts'] for item in rest])
            if folded is not None:
                keys.append(dict(OTHERS_KEY))
                labels.append(str(_("Others")))
                data.append(measure.value(folded))
                others, truncated = True, False
        figures = {
            'labels': labels, 'keys': keys,
            'series': [{'label': str(meta.name), 'data': data}],
            'domain': domain, 'others': others, 'truncated': truncated,
            'shown': shown, 'empty': not items,
        }
        figures.update(self._currency_unit(set()))
        return figures

    def _formula_split_figures(self, target, domain):
        """A split chart of a calculated measure: one query for every (group,
        series) pair; groups ordered by their total when the parts add up."""
        meta = self._meta()
        axis = self._axis()
        measure = self._measure()
        axis_spec = self._groupby_spec(axis.group_field)
        split_spec = self._on_path([(self._groupby_spec(axis.split_field),)],
                                   axis.split_path)[0][0]
        rows = self._grouped(target, domain, [axis_spec, split_spec], measure,
                             limit=FORMULA_GROUPS * (MAX_SERIES + 1))
        groups, series = {}, {}
        for (raw_key, raw_series), value, parts in rows:
            key = self._key(axis.group_field, raw_key)
            if key not in groups:
                groups[key] = {'key': key, 'parts': [], 'label': self._unique(
                    self._label(axis.group_field, raw_key),
                    [group['label'] for group in groups.values()])}
            groups[key]['parts'].append(parts)
            series_key = self._key(axis.split_field, raw_series)
            entry = series.setdefault(series_key, {
                'label': self._label(axis.split_field, raw_series), 'points': {}})
            entry['points'][key] = (value, parts)
        items = list(groups.values())
        for item in items:
            folded = measure.fold(item['parts'])
            item['value'] = measure.value(folded) if folded is not None else None
        items = self._order_items(items)
        limit = min(axis.limit, MAX_LIMIT)
        truncated = len(items) > limit
        items = items[:limit]
        axis_keys = [item['key'] for item in items]

        def weight(series_key):
            return sum(abs(value or 0) for value, _parts in series[series_key]['points'].values())
        largest = set(sorted(series, key=weight, reverse=True)[:MAX_SERIES])
        kept = [key for key in series if key in largest]
        folded = [key for key in series if key not in largest]
        datasets = [{'label': series[key]['label'],
                     'data': [(series[key]['points'].get(axis_key) or (None,))[0]
                              for axis_key in axis_keys]}
                    for key in kept]
        series_keys = list(kept)
        if folded and not measure.additive:
            truncated, folded = True, []
        if folded:
            data = []
            for axis_key in axis_keys:
                parts = [series[key]['points'][axis_key][1] for key in folded
                         if axis_key in series[key]['points']]
                data.append(measure.value(measure.fold(parts)) if parts else None)
            datasets.append({'label': str(_("Others")), 'data': data})
            series_keys.append(dict(OTHERS_KEY))
        figures = {
            'labels': [item['label'] for item in items], 'keys': axis_keys,
            'series': datasets, 'series_keys': series_keys, 'domain': domain,
            'others': bool(folded), 'truncated': truncated, 'shown': limit,
            'empty': not axis_keys,
        }
        figures.update(self._currency_unit(set()))
        return figures

    def _add_line(self, figures, target, domain):
        """A combo chart: the line measure over the same groups as the columns,
        drawn on its own axis."""
        axis = self._axis()
        field = axis.group_field
        line = self._line_measure()
        rows = self._grouped(target, domain, [self._groupby_spec(field)], line,
                             limit=FORMULA_GROUPS)
        values = {self._key(field, keys[0]): value for keys, value, _parts in rows}
        figures['series'][0]['type'] = 'bar'
        # Two measures side by side: each says what it is.
        figures['series'][0]['label'] = self._measure().label
        figures['series'].append({
            'label': line.label,
            'data': [None if isinstance(key, dict) else values.get(key)
                     for key in figures['keys']],
            'type': 'line', 'axis': 'line',
        })
        figures['line_measure'] = line.aggregate

    def _show_values_as(self, figures, target, domain):
        """% of total (of every record the widget counts, groups not shown
        included) or a running total along the axis, for counts and sums."""
        meta = self._meta()
        how = meta.show_as
        if how == 'value' or figures.get('empty') or meta.measure not in measure_tools.ADDITIVE:
            return
        bars = [entry for entry in figures.get('series', []) if entry.get('type') != 'line']
        if how == 'percent':
            total = self._one_figure(target, domain)[0] or 0
            for entry in bars:
                entry['data'] = [value / total * 100 if total and value is not None else None
                                 for value in entry['data']]
        else:
            for entry in bars:
                running, values = 0, []
                for value in entry['data']:
                    running += value or 0
                    values.append(running)
                entry['data'] = values
        figures['show_as'] = how

    def _pivot_figures(self, target, domain):
        """A pivot table: rows from Group By, columns from Split By (its own
        model or a related one), the measure in every cell, and totals read
        for what they are - a row's, a column's and the grand total are each
        their own query, so an average or a distinct count is right there too."""
        meta = self._meta()
        axis = self._axis()
        measure = self._measure()
        row_field = axis.group_field
        row_spec = self._groupby_spec(row_field)
        rows = self._grouped(target, domain, [row_spec], measure, limit=FORMULA_GROUPS + 1)
        capped = len(rows) > FORMULA_GROUPS
        items = self._order_items([
            {'key': self._key(row_field, keys[0]), 'label': self._label(row_field, keys[0]),
             'value': value}
            for keys, value, _parts in rows[:FORMULA_GROUPS]])
        limit = min(axis.limit, MAX_LIMIT)
        truncated = capped or len(items) > limit
        items = items[:limit]
        grand = self._grouped(target, domain, [], measure)[0][1]
        columns, cells, columns_truncated = [], {}, False
        if axis.split_field:
            column_spec = self._on_path([(self._groupby_spec(axis.split_field),)],
                                        axis.split_path)[0][0]
            columns = [{'key': self._key(axis.split_field, keys[0]),
                        'label': self._label(axis.split_field, keys[0]), 'total': value}
                       for keys, value, _parts in self._grouped(
                           target, domain, [column_spec], measure, limit=FORMULA_GROUPS)]
            columns.sort(key=lambda column: (column['key'] is None, str(column['label']).lower()))
            if len(columns) > PIVOT_COLUMNS:
                columns, columns_truncated = columns[:PIVOT_COLUMNS], True
            for (raw_row, raw_column), value, _parts in self._grouped(
                    target, domain, [row_spec, column_spec], measure,
                    limit=FORMULA_GROUPS * PIVOT_COLUMNS):
                cells[(self._key(row_field, raw_row),
                       self._key(axis.split_field, raw_column))] = value
        labels, table = [], []
        for item in items:
            labels.append(self._unique(item['label'], labels))
            table.append({'key': item['key'], 'label': labels[-1], 'total': item['value'],
                          'cells': [cells.get((item['key'], column['key'])) for column in columns]})
        if meta.show_as != 'value' and meta.measure in measure_tools.ADDITIVE and table:
            if meta.show_as == 'percent':
                def share(value):
                    return value / grand * 100 if grand and value is not None else None
                for row in table:
                    row['total'] = share(row['total'])
                    row['cells'] = [share(value) for value in row['cells']]
                for column in columns:
                    column['total'] = share(column['total'])
                grand = 100.0 if grand else None
            else:
                running_total, running = 0, [0] * len(columns)
                for row in table:
                    running_total += row['total'] or 0
                    row['total'] = running_total
                    for index, value in enumerate(row['cells']):
                        running[index] += value or 0
                        row['cells'][index] = running[index]
        figures = {
            'pivot': {
                'rows': table, 'columns': columns, 'total': grand,
                'row_heading': row_field.field_description or row_field.name,
                # A related model's field: the model says more ("Product
                # Category") than its field does ("Name").
                'column_heading': ((meta.sub_group_model_id.name if meta.sub_group_path
                                    else axis.split_field.field_description or axis.split_field.name)
                                   if axis.split_field else ''),
                'measure': measure.label,
            },
            'keys': [row['key'] for row in table], 'labels': labels,
            'series_keys': [column['key'] for column in columns],
            'truncated': truncated, 'columns_truncated': columns_truncated,
            'empty': not table, 'domain': domain,
        }
        if meta.show_as != 'value':
            figures['show_as'] = meta.show_as
        figures.update(self._currency_unit(set()))
        return figures

    def _slicer_figures(self, target, domain):
        """A slicer: the values of its field the reader can pick, each with
        how many records have it - the most common first (dates in order)."""
        field = self._axis().group_field
        spec = self._groupby_spec(field)
        order = '%s ASC' % spec if field.ttype in DATE_TYPES else '__count DESC'
        rows = target._read_group(domain, [spec], ['__count'], order=order,
                                  limit=SLICER_VALUES + 1)
        values = [{'key': self._key(field, row[0]), 'label': self._label(field, row[0]),
                   'count': row[1]} for row in rows[:SLICER_VALUES]]
        return {'values': values, 'truncated': len(rows) > SLICER_VALUES,
                'empty': not values, 'domain': domain,
                'field': field.field_description or field.name}

    # ------------------------------------------------------------------
    # Selections: clicking a chart or picking in a slicer filters the rest
    # ------------------------------------------------------------------

    @api.model
    def _clean_selections(self, board, selections):
        if not selections:
            return []
        if not isinstance(selections, list):
            raise UserError(_("The selections must be a list."))
        ids = set(board.widget_ids.ids)

        def plain(value):
            return value is None or isinstance(value, (bool, int, str)) and not isinstance(value, float)
        clean = []
        for entry in selections[:MAX_SELECTIONS]:
            if not isinstance(entry, dict):
                continue
            widget_id = entry.get('widget_id')
            keys = entry.get('keys') or []
            if isinstance(widget_id, bool) or not isinstance(widget_id, int) \
                    or widget_id not in ids or not isinstance(keys, list) \
                    or len(keys) > MAX_SELECTION_KEYS or not all(plain(key) for key in keys):
                continue
            item = {'widget_id': widget_id, 'keys': keys}
            level = entry.get('level') or 0
            if isinstance(level, int) and not isinstance(level, bool) \
                    and 0 <= level <= MAX_DRILL_LEVELS:
                item['level'] = level
            if 'series_key' in entry:
                if not plain(entry['series_key']):
                    continue
                item['series_key'] = entry['series_key']
            if item['keys'] or 'series_key' in item:
                clean.append(item)
        return clean

    @staticmethod
    def _all_of(terms):
        return ['&'] * (len(terms) - 1) + list(terms) if len(terms) > 1 else list(terms)

    @staticmethod
    def _any_of(expressions):
        flat = []
        for expression in expressions:
            flat += expression
        return ['|'] * (len(expressions) - 1) + flat

    def _selection_condition(self, entry):
        """``(domain, label)`` of a selection made on this widget: the groups a
        reader clicked on a chart or a pivot table, or picked in a slicer -
        every key checked against its field, as a click-through checks it."""
        meta = self._meta()
        refused = UserError(_("That selection is not one of this widget's."))
        if meta.kind not in AXIS_KINDS or not isinstance(entry, dict):
            raise refused
        level = entry.get('level') or 0
        if level and (meta.kind not in CHART_KINDS
                      or not 0 < level <= len(self._drill_levels())):
            raise refused
        widget = self.with_context(dashboard_designer_level=level)
        axis = widget._axis()
        keys = entry.get('keys') or []
        if not keys and 'series_key' not in entry:
            raise refused
        parts, labels = [], []
        for key in keys:
            if isinstance(key, dict):
                raise refused
            parts.append(self._all_of(widget._key_condition(axis.group_field, key)))
            labels.append(widget._key_label(axis.group_field, key))
        domain = self._any_of(parts) if parts else []
        if 'series_key' in entry:
            key = entry['series_key']
            if not axis.split_field or isinstance(key, dict):
                raise refused
            series = self._all_of(self._on_path(
                widget._key_condition(axis.split_field, key), axis.split_path))
            domain = ['&'] + domain + series if domain else series
            labels.append(widget._key_label(axis.split_field, key))
        return domain, '%s: %s' % (meta.name, ', '.join(str(label) for label in labels))

    def _translate_condition(self, condition, source_model):
        """``condition``, written on ``source_model``, as a condition on this
        widget's model - or None when a field it uses has no counterpart here
        (same name, same type, the same related model)."""
        target = self._meta().model_name
        if target == source_model:
            return list(condition)
        Source, Target = self.env[source_model], self.env[target]
        for term in condition:
            if not isinstance(term, (list, tuple)):
                continue
            name = term[0].split('.')[0]
            mine, theirs = Target._fields.get(name), Source._fields.get(name)
            # Stored, or the database cannot filter on it here.
            if mine is None or theirs is None or not mine.store or mine.type != theirs.type \
                    or getattr(mine, 'comodel_name', None) != getattr(theirs, 'comodel_name', None):
                return None
        return list(condition)

    def _selection_part(self):
        """``(domain, selections not applied)``: what the reader selected on
        the dashboard's other widgets, each translated to this widget's model.
        A widget is never narrowed by its own selection (it shows it instead);
        a selection that cannot be read any more is left out."""
        self.ensure_one()
        raw = self.env.context.get('dashboard_designer_selections')
        board = self.board_id
        if not raw or not board:
            return [], []
        widgets = {widget.id: widget for widget in board.widget_ids if widget.active}
        domain, missed = [], []
        for entry in raw:
            source = widgets.get(entry.get('widget_id')) if isinstance(entry, dict) else None
            if not source or source.id == self.id:
                continue
            try:
                condition, label = source.with_context(
                    dashboard_designer_selections=None)._selection_condition(entry)
            except (UserError, ValidationError):
                continue
            translated = self._translate_condition(condition, source._meta().model_name)
            if translated is None:
                missed.append(label)
            else:
                domain += translated
        return domain, missed

    def _is_ordered_by_time(self):
        self.ensure_one()
        return self._axis().group_field.ttype in ('date', 'datetime')

    def _sorts_by_time(self):
        return self._axis().sort_order == 'auto' and self._is_ordered_by_time()

    def _sort_key(self, label):
        return label

    def _key(self, field, value):
        """A group's raw value, as the client sends it back on a click.

        A many2one's id, a selection's stored value, a boolean, a char, an
        integer, the ISO start of a date bucket (local wall-clock time for a
        date-and-time field), or None for "no value".
        """
        field = field.sudo()
        if field.ttype == 'many2one':
            return value.id if value else None
        if field.ttype == 'boolean':
            return bool(value)
        if value is False or value is None:
            return None
        if field.ttype == 'date':
            return fields.Date.to_string(value)
        if field.ttype == 'datetime':
            return fields.Datetime.to_string(value)
        return value

    def _label(self, field, value):
        """A group's value, as a person would read it.

        A many2one groups to a record and must show its name; a selection groups
        to its stored value and must show its label; a date groups to a date and
        must show the period. Odoo knows all three - the point is to ask it
        rather than to rebuild each one by hand.
        """
        self.ensure_one()
        field = field.sudo()
        if field.ttype == 'many2one':
            # A null many2one comes back as an *empty recordset*, not as False,
            # and an empty recordset's display_name is False - so the obvious
            # `value is False` test misses it and the chart gets a legend entry
            # labelled "false". Ask the recordset whether it has anything in it.
            return value.display_name if value else str(_("None"))
        if field.ttype == 'boolean':
            # Before the "no value" test: a boolean grouped to False is "No".
            return str(_("Yes") if value else _("No"))
        if value is False or value is None:
            return str(_("None"))
        if field.ttype == 'selection':
            labels = dict(self.env[field.model]._fields[field.name]
                          ._description_selection(self.env))
            return str(labels.get(value, value))
        if field.ttype in ('date', 'datetime'):
            return self._format_period(value)  # noqa: RET504
        return str(value)

    def _format_period(self, value):
        self.ensure_one()
        interval = self._axis().interval
        if interval == 'year':
            return value.strftime('%Y')
        if interval == 'quarter':
            return '%s Q%s' % (value.year, (value.month - 1) // 3 + 1)
        if interval == 'month':
            return value.strftime('%Y-%m')
        if interval == 'week':
            iso = value.isocalendar()
            return '%s W%02d' % (iso[0], iso[1])
        # A day or an hour is a date a person reads: in their language's
        # format (the bucket is already in their zone, read_group grouped it
        # there). Months, quarters, weeks and years keep their period labels.
        if interval == 'hour' and isinstance(value, datetime):
            return self._date_text(value.replace(minute=0, second=0,
                                                 microsecond=0, tzinfo=None))
        if isinstance(value, datetime):
            value = value.date()
        return self._date_text(value)

    def _list_order(self):
        meta = self._meta()
        if meta.list_order_field_id:
            return '%s %s, id' % (meta.list_order_field_id.name,
                                  'DESC' if meta.list_order_desc else 'ASC')
        if meta.group_field_id:
            # 1.0.0 sorted a list by its group-by field: kept for lists that
            # were set up that way.
            return '%s %s' % (meta.group_field_id.name,
                              'DESC' if meta.measure != 'count' else 'ASC')
        return None

    def _list_figures(self, target, domain):
        meta = self._meta()
        columns = meta.column_ids.sorted(lambda c: (c.sequence, c.id))
        if not columns:
            raise UserError(_(
                "%(widget)s is a list, so it needs at least one column.",
                widget=meta.name))
        names = [column.field_id.name for column in columns]
        size = min(LIST_MAX_ROWS, max(1, meta.page_size or LIST_MAX_ROWS))
        total = target.search_count(domain)
        page = self.env.context.get('dashboard_designer_page') or 0
        if isinstance(page, bool) or not isinstance(page, int) or page < 0:
            page = 0
        if page and page * size >= total:
            page = max(0, (total - 1) // size)
        records = target.search(domain, limit=size, offset=page * size,
                                order=self._list_order())
        # read() rather than a raw query: it applies the reader's rights, and
        # it resolves a many2one to its display name.
        rows = records.read(names, load='_classic_read')
        figures = {
            'columns': [{'name': column.field_id.name,
                         'label': column.label
                         or column.field_id.field_description,
                         'numeric': column.field_id.ttype in NUMERIC_TYPES,
                         'monetary': column.field_id.ttype == 'monetary'}
                        for column in columns],
            'rows': [[self._cell(column.field_id, row.get(column.field_id.name))
                      for column in columns]
                     for row in rows],
            'record_ids': records.ids,
            'domain': domain,
            'page': page,
            'page_size': size,
            'total': total,
        }
        if self.env.context.get('dashboard_designer_typed_cells'):
            # Spreadsheet downloads only (never sent to the browser): the same
            # rows with dates as dates, so an XLSX cell is a real date.
            figures['typed_rows'] = [
                [self._cell(column.field_id, row.get(column.field_id.name),
                            typed=True)
                 for column in columns]
                for row in rows]
        return figures

    def _cell(self, field, value, typed=False):
        """One cell, as a person would read it.

        read() resolves a many2one and leaves everything else as it is stored -
        so a status column comes back as `sale` where every other screen in Odoo
        says "Sales Order". The chart path already asked Odoo for the labels;
        this one did not, which is the same defect living in two places and
        fixed in only one.

        Dates are stored in UTC and read() hands them over that way; a person
        reads them in their own time zone and their language's date format,
        as on every other Odoo list. ``typed`` keeps a date a ``date`` and a
        date-and-time a ``datetime`` in the reader's zone (spreadsheet cells).
        """
        if isinstance(value, (list, tuple)) and len(value) == 2:
            return value[1]          # a many2one read as (id, display_name)
        if value is False or value is None:
            return '' if field.ttype != 'boolean' else str(_("No"))
        if field.ttype == 'selection':
            labels = dict(self.env[field.model]._fields[field.name]
                          ._description_selection(self.env))
            return str(labels.get(value, value))
        if field.ttype == 'boolean':
            return str(_("Yes"))
        if field.ttype == 'datetime':
            value = self._local_datetime(value)
            return value if typed else self._date_text(value)
        if field.ttype == 'date':
            value = fields.Date.to_date(value)
            return value if typed else self._date_text(value)
        return value

    def _local_datetime(self, value):
        """A stored (UTC) date-and-time as wall-clock time in the reader's
        zone, without a zone attached - the zone of ``_tz_name``, the same one
        charts group by and click-through bounds are built in."""
        value = fields.Datetime.to_datetime(value)
        zone = pytz.timezone(self._tz_name())
        return pytz.utc.localize(value).astimezone(zone).replace(tzinfo=None)

    def _date_text(self, value):
        """A date, or a date and time already in the reader's zone, written
        the way the reader's language writes it (Settings > Languages: Date
        Format and Time Format, without seconds - as Odoo's own lists show a
        date and time)."""
        if isinstance(value, datetime):
            # Already wall-clock time: formatting it "in UTC" leaves the
            # clock as it is.
            return format_datetime(self.env, value, tz='UTC', dt_format='short')
        return format_date(self.env, value)

    # ------------------------------------------------------------------
    # Live preview
    # ------------------------------------------------------------------

    @api.model
    def preview_widget(self, values, period=None, *, date_from=None,
                       date_to=None):
        """The figures the form's current values would show. Nothing is written.

        The values build an unsaved ``new()`` record, as the user. It goes
        through the same checks a save would - model policy, field pointers,
        domain - and its figures are read as the user, in a savepoint that is
        rolled back. Errors come back on the card, in words.
        """
        Board = self.env['dashboard.board']
        Board._check_may_design()
        if not isinstance(values, dict):
            raise UserError(_("Nothing to preview."))
        clean = {key: values[key] for key in PREVIEW_FIELDS if key in values}
        columns = values.get('columns') or []
        if not isinstance(columns, list):
            columns = []
        clean['column_ids'] = [Command.create({
            'field_id': column.get('field_id'),
            'label': column.get('label') or False,
            'sequence': number_of(column.get('sequence'), 10),
        }) for column in columns[:30]
            if isinstance(column, dict) and isinstance(column.get('field_id'), int)
            and not isinstance(column.get('field_id'), bool)]
        board_id = clean.get('board_id')
        if board_id and not (isinstance(board_id, int)
                             and Board.browse(board_id).exists()):
            clean.pop('board_id')
        board = Board.browse(clean.get('board_id') or [])
        if board:
            board._readable()
        empty = {'id': False, 'name': str(clean.get('name') or ''),
                 'kind': clean.get('kind') or 'tile', 'colour': 'indigo',
                 'icon': '', 'column': 0, 'row': 0, 'width': 3, 'height': 4,
                 'click_through': False, 'model': False, 'subtitle': '',
                 'preview': True}
        if not clean.get('model_id'):
            return dict(empty, error=str(_("Choose a model to see a preview.")))
        try:
            model_id = clean['model_id']
            if isinstance(model_id, bool) or not isinstance(model_id, int):
                raise UserError(_("Choose a model to see a preview."))
            split_model_id = clean.get('sub_group_model_id')
            self._check_model_policy([model_id] + (
                [split_model_id] if isinstance(split_model_id, int)
                and not isinstance(split_model_id, bool) else []))
            with self.env.cr.savepoint(flush=False) as savepoint:
                widget = self.new(clean)
                widget._check_preview()
                if widget.kind == 'list' and not widget.column_ids:
                    # The dashboard says a list needs a column; the form can
                    # say where to add one.
                    raise UserError(_(
                        "This list has no columns yet. Add at least one "
                        "column on the Columns tab below."))
                range_dates = board._resolve_range(date_from, date_to) \
                    if board else None
                if range_dates:
                    widget = widget.with_context(dashboard_designer_range=range_dates)
                rendered = widget._render_one(period or (board.period if board
                                                          else None))
                savepoint.rollback()
        except (UserError, ValidationError, AccessError) as error:
            return dict(empty, error=str(error.args[0] if error.args else error))
        rendered.update(id=False, preview=True, click_through=False)
        rendered.pop('domain', None)
        return rendered

    def _check_preview(self):
        """The constraints a save would run, on an unsaved record."""
        self._check_split_model()
        self._check_field_pointers()
        self._check_definition()
        self._check_icon()
        self._check_limit()
        self._check_interval()
        self._check_period()
        self._check_unit()
        if self.kind == 'list':
            self._check_page_size()
        self._check_domain()

    # ------------------------------------------------------------------
    # Click-through
    # ------------------------------------------------------------------

    def action_open_records(self, period=None, filter_ids=None, *, segment=None,
                            date_from=None, date_to=None, conditions=None,
                            drill=None, selections=None):
        """The action behind clicking a widget - or one bar, point or slice.

        ``segment`` carries the raw ``key`` of the group clicked (and
        ``series_key`` for a split chart), exactly as ``keys``/``series_keys``
        returned them. Each key is checked against its field's type before it
        becomes a condition; the "Others" key opens everything the chart does
        not show by name. When exactly one record matches, its form opens.

        ``conditions`` and ``drill`` are the reader's ad-hoc conditions and the
        drill-down path of the card: the records are those of the clicked
        segment *at that level*, with every filter applied. When the widget
        names an "Open with" action the reader may use, its id is returned
        alongside (``dashboard_designer_open_with``); the browser loads it through the action
        service, so its context is evaluated by Odoo the usual way - never
        here.
        """
        self.ensure_one()
        board = self.board_id._readable()
        meta = self._meta()
        if not meta.click_through:
            raise UserError(_("This widget does not open its records."))
        widget = self.with_context(
            dashboard_designer_range=board._resolve_range(date_from, date_to),
            dashboard_designer_conditions=board._clean_conditions(conditions)[0],
            dashboard_designer_selections=board._clean_selections(selections),
            dashboard_designer_drill=None, dashboard_designer_level=0)
        date_domain, _resolved = widget._period_domain(period)
        domain = (widget._conditions_domain() + date_domain
                  + widget._extra_domain(filter_ids or [])[0])
        target = widget._target()
        labels = []
        level = 0
        if drill:
            level, condition, info = widget._drill_state(drill, domain, target,
                                                         strict=True)
            domain = domain + condition
            labels += info['crumbs'][1:] if info else []
        if segment is not None:
            condition, label = widget.with_context(
                dashboard_designer_level=level)._segment_domain(target, domain, segment)
            domain = domain + condition
            labels.append(label)
        name = '%s - %s' % (meta.name, ' / '.join(labels)) if labels else meta.name
        if meta.formula:
            # The formula is SQL, and an action's domain goes to the browser:
            # it is replaced by the records it keeps, read here as the reader.
            matching = target.search(domain).ids
            domain = [term for term in domain
                      if not isinstance(term, formula_tools.Domain)] + [('id', 'in', matching)]
        action = {
            'type': 'ir.actions.act_window',
            'name': name,
            'res_model': meta.model_name,
            'domain': domain,
            # Both `views` and `view_mode`. 19.0's action service maps over
            # action.views without checking it exists, so a dictionary carrying
            # only view_mode - which every older Odoo accepted - fails in the
            # browser with "Cannot read properties of undefined (reading
            # 'map')" and nothing at all appears.
            'views': [[False, 'list'], [False, 'form']],
            'view_mode': 'list,form',
            'target': 'current',
        }
        if meta.open_action_id and widget._may_use_action(meta.open_action_id):
            action['dashboard_designer_open_with'] = meta.open_action_id.id
            return action
        records = target.search(domain, limit=2)
        if len(records) == 1:
            action.update({'res_id': records.id, 'views': [[False, 'form']],
                           'view_mode': 'form'})
        return action

    def _export_table(self, period, filter_ids, *, dates=None, page=0,
                      conditions=None, drill=None, selections=None):
        """(headings, rows) for whatever kind of widget this is - at the
        drill-down level the reader is on, with their conditions and
        selections. The data behind a download and behind a scheduled email."""
        self.ensure_one()
        widget = self
        if dates is not None:
            widget = widget.with_context(dashboard_designer_range=dates)
        # Rows come back with dates as dates (in the reader's zone): the XLSX
        # writes them as date cells, the CSV as the text the screen shows.
        widget = widget.with_context(dashboard_designer_conditions=conditions or [],
                                     dashboard_designer_drill=drill or None,
                                     dashboard_designer_selections=selections or [],
                                     dashboard_designer_typed_cells=True)
        figures = widget._render_one(period, filter_ids, page=page)
        if figures.get('error'):
            raise UserError(figures['error'])

        # The widget's definition is metadata (field labels live in
        # ir.model.fields, which ordinary employees cannot read); the figures
        # above were read as the caller.
        meta = widget._meta()
        if meta.kind == 'list':
            return ([column['label'] for column in figures['columns']],
                    figures['typed_rows'])
        if meta.kind in ('tile', 'kpi'):
            headings = [_("Measure"), _("Value")]
            rows = [[widget._subtitle(period), figures.get('value', 0)]]
            if 'previous' in figures:
                rows.append([_("Previous period"), figures['previous']])
            return headings, rows
        if meta.kind == 'slicer':
            return ([figures.get('field') or _("Value"), _("Records")],
                    [[value['label'], value['count']] for value in figures.get('values', [])])
        if meta.kind == 'pivot':
            pivot = figures['pivot']
            columns = pivot['columns']
            if not columns:
                headings = [pivot['row_heading'], pivot['measure']]
                rows = [[row['label'], row['total']] for row in pivot['rows']]
                rows.append([_("Total"), pivot['total']])
                return headings, rows
            headings = [pivot['row_heading']] + [column['label'] for column in columns] \
                + [_("Total")]
            rows = [[row['label']] + list(row['cells']) + [row['total']] for row in pivot['rows']]
            rows.append([_("Total")] + [column['total'] for column in columns] + [pivot['total']])
            return headings, rows

        if meta.kind == 'range':
            series = figures.get('series', [])
            group = widget._axis().group_field
            headings = [group.field_description or group.name]
            for entry in series:
                headings += [_("%(series)s: lowest", series=entry['label']),
                             _("%(series)s: average", series=entry['label']),
                             _("%(series)s: highest", series=entry['label'])]
            rows = []
            for index, cell in enumerate(widget._axis_cells(figures)):
                row = [cell]
                for entry in series:
                    row += [entry['low'][index], entry['data'][index], entry['high'][index]]
                rows.append(row)
            return headings, rows

        # A chart: one column for the group, one per series.
        series = figures.get('series', [])
        level = (figures.get('drill') or {}).get('level') or 0
        at_level = widget.with_context(dashboard_designer_level=level)
        group = at_level._axis().group_field
        headings = [group.field_description or group.name]
        headings += [entry['label'] for entry in series]
        rows = []
        for index, cell in enumerate(at_level._axis_cells(figures)):
            rows.append([cell] + [entry['data'][index] for entry in series])
        return headings, rows

    def _segment_domain(self, target, domain, segment):
        """``(condition, label)`` for the clicked segment, every key checked."""
        meta = self._meta()
        if not isinstance(segment, dict) or meta.kind not in GROUPED_KINDS:
            raise UserError(_("Only a chart opens the records of one segment."))
        unknown = set(segment) - {'key', 'series_key'}
        if unknown or not segment:
            raise UserError(_("That segment is not one of this widget's."))
        condition, labels = [], []
        axis = self._axis()
        for name, field, keys_name in (
                ('key', axis.group_field, 'keys'),
                ('series_key', axis.split_field, 'series_keys')):
            if name not in segment:
                continue
            if not field:
                raise UserError(_("That segment is not one of this widget's."))
            path = axis.split_path if name == 'series_key' else ''
            key = segment[name]
            if isinstance(key, dict):
                if key != OTHERS_KEY:
                    raise UserError(_("That segment is not one of this widget's."))
                shown = [shown_key for shown_key
                         in self._chart_figures(target, domain).get(keys_name, [])
                         if not isinstance(shown_key, dict)]
                condition += self._on_path(self._others_condition(field, shown), path)
                labels.append(str(_("Others")))
            else:
                condition += self._on_path(self._key_condition(field, key), path)
                labels.append(self._key_label(field, key))
        return condition, ' / '.join(labels)

    def _bucket(self, field, key):
        """``(start, end)`` of the date bucket starting at ``key``."""
        interval = self._groupby_spec(field).split(':')[1]
        try:
            if field.ttype == 'date':
                if not isinstance(key, str) or len(key) != 10:
                    raise ValueError(key)
                start = fields.Date.to_date(key)
            else:
                if not isinstance(key, str) or len(key) != 19:
                    raise ValueError(key)
                start = datetime.strptime(key, '%Y-%m-%d %H:%M:%S')
        except (ValueError, TypeError):
            raise UserError(_("That segment is not one of this widget's.")) from None
        return start, start + READ_GROUP_TIME_GRANULARITY[interval]

    def _key_condition(self, field, key):
        """The domain of one group, after checking ``key`` fits ``field``."""
        name, ttype = field.name, field.ttype
        refused = UserError(_("That segment is not one of this widget's."))
        if key is None:
            return [(name, '=', False)]
        if ttype in ('many2one', 'integer'):
            if isinstance(key, bool) or not isinstance(key, int):
                raise refused
        elif ttype == 'selection':
            selection = dict(self.env[field.model]._fields[name]
                             ._description_selection(self.env))
            if not isinstance(key, str) or key not in selection:
                raise refused
        elif ttype == 'boolean':
            if not isinstance(key, bool):
                raise refused
        elif ttype == 'char':
            if not isinstance(key, str) or len(key) > 4096:
                raise refused
        elif ttype in DATE_TYPES:
            start, end = self._bucket(field, key)
            return self._range_on(field, start, end)
        else:
            raise refused
        return [(name, '=', key)]

    def _others_condition(self, field, shown):
        """Everything not in one of the ``shown`` groups, nulls included."""
        name = field.name
        condition = []
        if None in shown:
            condition.append((name, '!=', False))
        values = [key for key in shown if key is not None]
        if field.ttype in DATE_TYPES:
            for key in values:
                start, end = self._bucket(field, key)
                inside = self._range_on(field, start, end)
                condition += ['|', '|', (inside[0][0], '<', inside[0][2]),
                              (inside[1][0], '>=', inside[1][2]),
                              (name, '=', False)]
        elif values:
            for key in values:
                self._key_condition(field, key)
            condition.append((name, 'not in', values))
        return condition

    def _key_label(self, field, key):
        if key is None:
            return str(_("None"))
        if field.ttype == 'many2one':
            record = self.env[field.sudo().relation].browse(key)
            try:
                return record.display_name or str(key)
            except AccessError:
                return str(key)
        if field.ttype in DATE_TYPES:
            return self._format_period(self._bucket(field, key)[0])
        return self._label(field, key)

    def _axis_cells(self, figures):
        """The first column of a chart's spreadsheet: one cell per group.

        A day is a ``date`` and an hour a ``datetime`` (both in the reader's
        zone, as the chart grouped them), so a spreadsheet gets real date
        cells; every other group - a month, a quarter, a name, "None",
        "Others" - is its label, as on the chart.
        """
        self.ensure_one()
        labels = figures.get('labels', [])
        field = self._axis().group_field
        if not field or field.sudo().ttype not in DATE_TYPES:
            return list(labels)
        interval = self._groupby_spec(field).split(':')[1]
        if interval not in ('day', 'hour'):
            return list(labels)
        keys = figures.get('keys') or []
        cells = []
        for index, label in enumerate(labels):
            key = keys[index] if index < len(keys) else None
            if not isinstance(key, str):
                cells.append(label)
                continue
            start = self._bucket(field.sudo(), key)[0]
            if interval == 'day' and isinstance(start, datetime):
                start = start.date()
            cells.append(start)
        return cells

    # ------------------------------------------------------------------
    # Import and export
    # ------------------------------------------------------------------

    def _export_definition(self):
        """Models and fields by name, never by id - see the board's export."""
        self.ensure_one()
        # Field names are metadata, read through _meta(): a designer who is
        # not an administrator cannot read ir.model.fields directly.
        meta = self._meta()

        def named(field):
            return field.name if field else False

        return {
            'name': meta.name,
            'kind': meta.kind,
            'model': meta.model_name,
            'domain': meta.domain or '[]',
            'measure': meta.measure,
            'measure_field': named(meta.measure_field_id),
            'group_field': named(meta.group_field_id),
            'group_interval': meta.group_interval,
            'sub_group_field': named(meta.sub_group_field_id),
            'sub_group_model': meta.sub_group_model_id.model or False,
            'formula': meta.formula or False,
            'sub_group_path': meta.sub_group_path or False,
            'date_field': named(meta.date_field_id),
            'period_mode': meta.period_mode,
            'period': meta.period or '',
            'date_from': fields.Date.to_string(meta.date_from) or '',
            'date_to': fields.Date.to_string(meta.date_to) or '',
            'compare': meta.compare,
            'limit': meta.limit,
            'sort_order': meta.sort_order,
            'colour': meta.colour,
            'icon': meta.icon or '',
            'click_through': meta.click_through,
            'target_value': meta.target_value,
            'target_display': meta.target_display,
            'higher_is_better': meta.higher_is_better,
            'decimals': meta.decimals,
            'unit': meta.unit,
            'legend': meta.legend,
            'refresh_interval': meta.refresh_interval,
            'list_order_field': named(meta.list_order_field_id),
            'list_order_desc': meta.list_order_desc,
            'page_size': meta.page_size,
            'column': meta.column, 'row': meta.row,
            'width': meta.width, 'height': meta.height,
            'columns': [{'field': column.field_id.name,
                         'label': column.label or '',
                         'sequence': column.sequence}
                        for column in meta.column_ids],
            'drill_levels': [{'field': named(line.group_field_id),
                              'interval': line.group_interval or 'month',
                              'kind': line.kind or '',
                              'sort_order': line.sort_order,
                              'limit': line.limit,
                              'sequence': line.sequence}
                             for line in meta.drill_ids.sorted(
                                 lambda l: (l.sequence, l.id))
                             if line.group_field_id],
            # By external id: a database id means nothing elsewhere. An
            # action without one stays behind.
            'open_action': meta.open_action_id.sudo().xml_id or '',
        }

    @api.model
    def _import_values(self, entry, board, warnings=None):
        """Turn an exported widget back into values for ``create``.

        Only known keys are read. Every selection value is checked against its
        list, the model against the model policy, and every field by name
        against the model's own stored fields. Anything wrong raises a
        UserError naming the problem, and the importer skips this widget and
        says why - one bad widget never stops the rest of the file.
        """
        model_name = entry.get('model')
        if not isinstance(model_name, str) or model_name not in self.env:
            raise UserError(self.env._("%(model)s is not installed here.",
                              model=str(model_name)[:128]))
        reason = domain_tools.policy_refusal(self.env, model_name)
        if reason:
            raise UserError(reason)
        IrFields = self.env['ir.model.fields']

        def field_id(field_name, on_model=None):
            if not field_name:
                return False
            owner = on_model or model_name
            owner_fields = self.env[owner]._fields
            if not isinstance(field_name, str) or field_name not in owner_fields:
                raise UserError(self.env._(
                    "%(model)s has no field called %(field)s.",
                    model=owner, field=str(field_name)[:64]))
            if not owner_fields[field_name].store:
                raise UserError(self.env._(
                    "%(field)s on %(model)s is not stored.",
                    model=owner, field=field_name))
            found = IrFields._get(owner, field_name)
            if not found:
                raise UserError(self.env._(
                    "%(model)s has no field called %(field)s.",
                    model=owner, field=field_name))
            return found.id

        # Split By on a related model (1.1.10): the path is followed here, so
        # the split field is looked up on the model it belongs to; a file from
        # an older version has neither and splits on the widget's own model.
        split_path = entry.get('sub_group_path') or False
        try:
            split_model = self._follow_split_path(model_name, split_path)
        except ValidationError as error:
            raise UserError(error.args[0]) from None
        if entry.get('sub_group_model') not in (None, False, '', split_model):
            raise UserError(self.env._(
                "The split path %(path)s leads to %(target)s, not to %(model)s.",
                path=split_path or '-', target=split_model,
                model=str(entry.get('sub_group_model'))[:128]))
        split_reason = domain_tools.policy_refusal(self.env, split_model)
        if split_reason:
            raise UserError(split_reason)

        def choice(key, selection, default, allow_empty=False):
            value = entry.get(key)
            if value in (None, '', False):
                return False if allow_empty else default
            if value not in dict(selection):
                raise UserError(self.env._("%(value)s is not a valid %(key)s.",
                                  value=str(value)[:40], key=key))
            return value

        def number(key, default, low, high):
            value = entry.get(key, default)
            if value in (None, False, ''):
                value = default
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise UserError(self.env._("%(key)s must be a number.", key=key))
            return min(high, max(low, int(value)))

        def text(key, default=''):
            value = entry.get(key)
            if value in (None, False):
                return default
            if not isinstance(value, str):
                raise UserError(self.env._("%(key)s must be text.", key=key))
            return value

        def day(key):
            value = entry.get(key)
            if value in (None, False, ''):
                return False
            if not isinstance(value, str):
                raise UserError(self.env._("%(key)s must be a date.", key=key))
            try:
                return fields.Date.to_date(value[:10])
            except ValueError:
                raise UserError(self.env._("%(key)s must be a date.",
                                           key=key)) from None

        def flag(key, default):
            value = entry.get(key, default)
            return bool(default if value is None else value)

        columns = entry.get('columns') or []
        if not isinstance(columns, list):
            raise UserError(self.env._("columns must be a list."))
        column_values = []
        for column in columns:
            if not isinstance(column, dict):
                raise UserError(self.env._("a column is not valid."))
            label = column.get('label') or ''
            column_values.append(Command.create({
                'field_id': field_id(column.get('field')),
                'label': label if isinstance(label, str) else '',
                'sequence': number_of(column.get('sequence'), 10),
            }))

        levels = entry.get('drill_levels') or []
        if not isinstance(levels, list) or len(levels) > MAX_DRILL_LEVELS:
            raise UserError(self.env._(
                "drill_levels must be a list of at most %(max)s levels.",
                max=MAX_DRILL_LEVELS))
        drill_values = []
        for level in levels:
            if not isinstance(level, dict):
                raise UserError(self.env._("a drill-down level is not valid."))
            level_limit = level.get('limit') or DEFAULT_LIMIT
            if isinstance(level_limit, bool) or not isinstance(level_limit, int) \
                    or not 1 <= level_limit <= MAX_LIMIT:
                raise UserError(self.env._(
                    "Groups Shown must be between 1 and %(max)s.", max=MAX_LIMIT))
            interval = level.get('interval') or 'month'
            kind = level.get('kind') or False
            sort = level.get('sort_order') or 'auto'
            if interval not in dict(INTERVAL_SELECTION) \
                    or (kind and kind not in CHART_KINDS) \
                    or sort not in dict(SORT_SELECTION):
                raise UserError(self.env._("a drill-down level is not valid."))
            drill_values.append(Command.create({
                'group_field_id': field_id(level.get('field')) or False,
                'group_interval': interval,
                'kind': kind,
                'sort_order': sort,
                'limit': level_limit,
                'sequence': number_of(level.get('sequence'), 10),
            }))
        open_action = False
        reference = entry.get('open_action')
        if reference:
            action = self.env.ref(str(reference)[:200], raise_if_not_found=False) \
                if isinstance(reference, str) and '.' in reference else None
            action = action.sudo() if action is not None else None
            if action is not None and action._name == 'ir.actions.act_window' \
                    and action.res_model == model_name and (
                        not action.group_ids
                        or action.group_ids & self.env.user.all_group_ids):
                open_action = action.id
            elif warnings is not None:
                warnings.append(self.env._(
                    "%(widget)s: the Open with action %(action)s is not "
                    "available here and was left out.",
                    widget=str(entry.get('name') or '?')[:200],
                    action=str(reference)[:200]))

        limit = entry.get('limit') or DEFAULT_LIMIT
        if isinstance(limit, bool) or not isinstance(limit, int) \
                or not 1 <= limit <= MAX_LIMIT:
            raise UserError(self.env._("Groups Shown must be between 1 and %(max)s.",
                              max=MAX_LIMIT))
        period = choice('period', PERIOD_SELECTION, False, allow_empty=True)
        # A 1.0.0 file has a pinned period and no mode: the period wins.
        default_mode = 'follow'
        if period == 'custom':
            default_mode = 'range'
        elif period:
            default_mode = 'preset'
        target = entry.get('target_value') or 0
        if isinstance(target, bool) or not isinstance(target, (int, float)):
            raise UserError(self.env._("target_value must be a number."))

        return {
            'board_id': board.id,
            'name': text('name')[:200] or self.env._("Widget"),
            'kind': choice('kind', KIND_SELECTION, 'tile'),
            'model_id': self.env['ir.model']._get_id(model_name),
            'domain': text('domain', '[]') or '[]',
            'formula': text('formula')[:formula_tools.MAX_LENGTH] or False,
            'measure': choice('measure', MEASURE_SELECTION, 'count'),
            'measure_field_id': field_id(entry.get('measure_field')),
            'group_field_id': field_id(entry.get('group_field')),
            'group_interval': choice('group_interval', INTERVAL_SELECTION, 'month'),
            'sub_group_field_id': field_id(entry.get('sub_group_field'), split_model),
            'sub_group_model_id': self.env['ir.model']._get_id(split_model)
            if entry.get('sub_group_field') else False,
            'sub_group_path': split_path if entry.get('sub_group_field') else False,
            'date_field_id': field_id(entry.get('date_field')),
            'period_mode': choice('period_mode', PERIOD_MODE_SELECTION, default_mode),
            'period': period,
            'date_from': day('date_from'),
            'date_to': day('date_to'),
            'compare': bool(entry.get('compare')),
            'limit': limit,
            'sort_order': choice('sort_order', SORT_SELECTION, 'auto'),
            'colour': choice('colour', COLOUR_SELECTION, 'indigo'),
            'icon': text('icon')[:50],
            'click_through': flag('click_through', True),
            'target_value': float(target),
            'target_display': choice('target_display', TARGET_DISPLAY_SELECTION,
                                     'none'),
            'higher_is_better': flag('higher_is_better', True),
            'decimals': choice('decimals', DECIMALS_SELECTION, 'auto'),
            'unit': choice('unit', UNIT_SELECTION, 'none'),
            'legend': choice('legend', LEGEND_SELECTION, 'auto'),
            'refresh_interval': choice('refresh_interval',
                                       WIDGET_REFRESH_SELECTION, 'inherit'),
            'list_order_field_id': field_id(entry.get('list_order_field')),
            'list_order_desc': bool(entry.get('list_order_desc')),
            'page_size': number('page_size', min(LIST_MAX_ROWS, max(
                LIST_MIN_PAGE, limit)), LIST_MIN_PAGE, LIST_MAX_ROWS),
            'column': number('column', 0, 0, 11),
            'row': number('row', 0, 0, 10000),
            'width': number('width', 3, 1, 12),
            'height': number('height', 4, 1, 100),
            'column_ids': column_values,
            'drill_ids': drill_values,
            'open_action_id': open_action,
        }

    # ------------------------------------------------------------------
    # Placing a widget on the grid
    # ------------------------------------------------------------------

    @api.model
    def _default_size(self, kind):
        return DEFAULT_SIZES.get(kind, CHART_SIZE)

    @api.model
    def _min_size(self, kind):
        return MIN_SIZES.get(kind, CHART_MIN_SIZE)

    def _size_for_kind(self, kind):
        """The cell this widget needs once it is shown as ``kind``.

        Still at its old kind's default size - nobody has sized it - it takes
        the new kind's default: a KPI turned into a bar chart becomes a
        chart-sized card, not a chart squeezed into a KPI's corner, and back.
        Sized by hand, it keeps that size, grown only as far as the new kind's
        minimum. It stays where it is, moved left only if it would run off the
        grid.
        """
        self.ensure_one()
        width, height = self.width, self.height
        if (width, height) == tuple(self._default_size(self.kind)):
            width, height = self._default_size(kind)
        else:
            min_width, min_height = self._min_size(kind)
            width, height = max(width, min_width), max(height, min_height)
        width = min(GRID_COLUMNS, width)
        return {
            'column': max(0, min(self.column, GRID_COLUMNS - width)),
            'row': self.row,
            'width': width,
            'height': height,
        }

    def _apply_cells(self, cells):
        """Give widgets new cells (id -> column/row/width/height) and push
        whatever they now cover down, as the arrange mode would; the
        dashboard's layout revision moves on, so a layout being arranged
        elsewhere at the same time is not saved over this one."""
        for board in self.browse(list(cells)).board_id:
            widgets = board.sudo().widget_ids.filtered('active')
            positions = {
                widget.id: cells.get(widget.id) or {
                    'column': widget.column, 'row': widget.row,
                    'width': widget.width, 'height': widget.height}
                for widget in widgets
            }
            # Top to bottom, left to right: a widget that now covers another
            # pushes it down; one above it stays and pushes it instead.
            settled = compact(positions)
            for widget in widgets:
                values = settled[widget.id]
                if any(widget[name] != values[name] for name in ('column', 'row', 'width', 'height')):
                    super(DashboardWidget, widget).write(dict(values))
            board.sudo().layout_revision += 1

    @api.model
    def _first_free_slot(self, board, width, height, ignore=()):
        """The first cell, reading row by row, where a ``width`` x ``height``
        widget overlaps nothing already on ``board``."""
        taken = [(w.column, w.row, w.width, w.height)
                 for w in board.sudo().widget_ids if w.active and w.id not in ignore]
        width = min(GRID_COLUMNS, max(1, width))
        bottom = max([row + h for _c, row, _w, h in taken], default=0)
        for row in range(0, bottom + 1):
            for column in range(0, GRID_COLUMNS - width + 1):
                if not any(column < c + w and c < column + width
                           and row < r + h and r < row + height
                           for c, r, w, h in taken):
                    return column, row
        return 0, bottom

    def action_duplicate_on_board(self):
        """Duplicate this widget on its own dashboard, in the first free slot."""
        self.ensure_one()
        self.board_id._check_can_edit()
        meta = self._meta()
        column, row = self._first_free_slot(meta.board_id, meta.width, meta.height)
        copy = self.copy({'name': _("%s (copy)", meta.name), 'column': column,
                          'row': row})
        return copy.id

    # ------------------------------------------------------------------
    # Designing is a right: the owner's, an editor's or an administrator's
    # ------------------------------------------------------------------

    @api.model
    def _normalise_period_vals(self, vals):
        """Keep ``period`` and ``period_mode`` in step for callers that set
        only one of them (1.0.0 code, imports, RPC)."""
        if 'period' in vals and 'period_mode' not in vals:
            if vals['period'] == 'custom':
                vals['period_mode'] = 'range'
            elif vals['period']:
                vals['period_mode'] = 'preset'
        elif vals.get('period_mode') and vals['period_mode'] != 'preset' \
                and 'period' not in vals:
            vals['period'] = False
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        Board = self.env['dashboard.board']
        Board._check_may_design()
        Board.browse({vals['board_id'] for vals in vals_list
                      if vals.get('board_id')})._check_can_edit()
        self._check_model_policy([vals.get(name) for vals in vals_list
                                  for name in ('model_id', 'sub_group_model_id')])
        for vals in vals_list:
            self._check_action_rights(vals.get('open_action_id'))
        place = self.env.context.get('dashboard_designer_place')
        for vals in vals_list:
            self._normalise_period_vals(vals)
            if 'page_size' not in vals:
                # 1.0.0 callers size a list with `limit`; keep that meaning.
                vals['page_size'] = min(LIST_MAX_ROWS, max(
                    LIST_MIN_PAGE, vals.get('limit') or DEFAULT_LIMIT))
            if place and vals.get('board_id'):
                # Added from the dashboard: the first free slot, at the
                # default size of its kind, whatever the form sent.
                width, height = self._default_size(vals.get('kind') or 'tile')
                column, row = self._first_free_slot(
                    Board.browse(vals['board_id']), width, height)
                vals.update(width=width, height=height, column=column, row=row)
        return super().create(vals_list)

    def write(self, vals):
        # save_layout writes geometry with sudo() after checking the caller may
        # change the dashboard, so a plain write here is always somebody
        # editing a definition.
        Board = self.env['dashboard.board']
        Board._check_may_design()
        self.board_id._check_can_edit()
        if vals.get('board_id'):
            Board.browse(vals['board_id'])._check_can_edit()
        if vals.get('model_id'):
            self._check_model_policy([vals['model_id']])
        if vals.get('sub_group_model_id'):
            self._check_model_policy([vals['sub_group_model_id']])
        self._check_action_rights(vals.get('open_action_id'))
        self._normalise_period_vals(vals)
        # Shown as another kind: the card grows (or returns) to fit it, unless
        # the same write says where it goes.
        cells = {}
        if vals.get('kind') and not {'column', 'row', 'width', 'height'} & set(vals):
            cells = {widget.id: widget._size_for_kind(vals['kind'])
                     for widget in self if widget.kind != vals['kind'] and widget.board_id}
        result = super().write(vals)
        if cells:
            self._apply_cells(cells)
        return result

    def unlink(self):
        self.env['dashboard.board']._check_may_design()
        self.board_id._check_can_edit()
        return super().unlink()


def number_of(value, default):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return int(value)


class DashboardWidgetColumn(models.Model):
    """One column of a List widget."""

    _name = 'dashboard.widget.column'
    _description = 'Dashboard List Column'
    _order = 'widget_id, sequence, id'

    widget_id = fields.Many2one(
        'dashboard.widget', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    field_id = fields.Many2one(
        'ir.model.fields', string='Field', required=True, ondelete='cascade',
        domain="[('model_id', '=', parent.model_id), ('store', '=', True)]",
    )
    label = fields.Char(string='Shown As')

    _field_uniq = models.Constraint(
        'unique(widget_id, field_id)',
        "That field is already a column of this widget.")

    @api.constrains('field_id', 'widget_id')
    def _check_field(self):
        """Same model as the widget, and stored - on the server, not only in
        the form's dropdown."""
        for column in self.sudo():
            field, widget = column.field_id, column.widget_id
            if field.model != widget.model_name:
                raise ValidationError(_(
                    "%(field)s belongs to %(other)s, not to %(model)s.",
                    field=field.name, other=field.model, model=widget.model_name))
            if not field.store:
                raise ValidationError(_(
                    "%(field)s is not stored, so a list cannot show it.",
                    field=field.name))

    @api.model_create_multi
    def create(self, vals_list):
        Board = self.env['dashboard.board']
        Board._check_may_design()
        self.env['dashboard.widget'].browse(
            {vals['widget_id'] for vals in vals_list if vals.get('widget_id')}
        ).board_id._check_can_edit()
        return super().create(vals_list)

    def write(self, vals):
        self.env['dashboard.board']._check_may_design()
        self.widget_id.board_id._check_can_edit()
        return super().write(vals)

    def unlink(self):
        self.env['dashboard.board']._check_may_design()
        self.widget_id.board_id._check_can_edit()
        return super().unlink()


class DashboardWidgetDrill(models.Model):
    """One drill-down level of a chart widget.

    Clicking a bar or slice of the chart shows this level for that segment
    only: the same measure, grouped by this level's field. Up to four levels
    below the chart's own axis; the last one's click opens the records.
    """

    _name = 'dashboard.widget.drill'
    _description = 'Dashboard Drill-Down Level'
    _order = 'widget_id, sequence, id'

    widget_id = fields.Many2one(
        'dashboard.widget', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    # ondelete='set null', like the widget's own pointers: a level whose field
    # was removed is skipped with a notice on the card, not deleted unseen.
    group_field_id = fields.Many2one(
        'ir.model.fields', string='Group By', ondelete='set null',
        domain="[('model_id', '=', parent.model_id), ('store', '=', True)]")
    group_interval = fields.Selection(
        INTERVAL_SELECTION, string='Interval', default='month')
    kind = fields.Selection(
        CHART_KIND_SELECTION, string='Shown As',
        help="Leave empty to draw this level like the widget itself.")
    sort_order = fields.Selection(
        SORT_SELECTION, string='Order', default='auto', required=True)
    limit = fields.Integer(string='Groups Shown', default=DEFAULT_LIMIT)
    field_type = fields.Char(compute='_compute_field_type')

    @api.depends('group_field_id')
    def _compute_field_type(self):
        # Metadata, through sudo: employees cannot read ir.model.fields.
        for line in self:
            line.field_type = line.sudo().group_field_id.ttype or False

    @api.constrains('group_field_id', 'group_interval', 'limit', 'widget_id',
                    'sequence', 'kind')
    def _check_level(self):
        """The same checks as the widget's own axis (S10), on the server."""
        for line in self.sudo():
            widget, field = line.widget_id, line.group_field_id
            if widget.kind not in CHART_KINDS:
                raise ValidationError(_(
                    "%(widget)s is not a chart, so it cannot drill down.",
                    widget=widget.name))
            if not field:
                raise ValidationError(_(
                    "%(widget)s: each drill-down level needs a field to group "
                    "by.", widget=widget.name))
            if field.model != widget.model_name or not field.store \
                    or field.ttype not in GROUPABLE_TYPES:
                raise ValidationError(_(
                    "%(widget)s: %(field)s cannot be a drill-down level - it "
                    "must be a stored field of %(model)s that can be grouped "
                    "by.", widget=widget.name, field=field.name,
                    model=widget.model_name))
            if line.group_interval == 'hour' and field.ttype != 'datetime':
                raise ValidationError(_(
                    "%(widget)s groups %(field)s by the hour, and %(field)s is "
                    "a date without a time. Choose Day or longer.",
                    widget=widget.name, field=field.field_description))
            if not 1 <= line.limit <= MAX_LIMIT:
                raise ValidationError(_(
                    "Groups Shown must be between 1 and %(max)s.", max=MAX_LIMIT))
            if len(widget.drill_ids) > MAX_DRILL_LEVELS:
                raise ValidationError(_(
                    "%(widget)s: a chart drills down at most %(max)s levels.",
                    widget=widget.name, max=MAX_DRILL_LEVELS))
        self.widget_id._check_drill_chain()

    def _boards(self, vals_list=()):
        Widget = self.env['dashboard.widget']
        return (self.widget_id | Widget.browse(
            {vals['widget_id'] for vals in vals_list if vals.get('widget_id')})
        ).board_id

    @api.model_create_multi
    def create(self, vals_list):
        self.env['dashboard.board']._check_may_design()
        self._boards(vals_list)._check_can_edit()
        return super().create(vals_list)

    def write(self, vals):
        self.env['dashboard.board']._check_may_design()
        self._boards([vals])._check_can_edit()
        return super().write(vals)

    def unlink(self):
        self.env['dashboard.board']._check_may_design()
        self._boards()._check_can_edit()
        return super().unlink()
