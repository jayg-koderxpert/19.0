import json
import logging
from datetime import datetime, time

import pytz
from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Domain
from odoo.tools.misc import format_date

from . import domain_tools

_logger = logging.getLogger(__name__)

#: Personal filters a reader may keep per dashboard, and conditions per filter
#: or per request (spec section 7).
MAX_PERSONAL_FILTERS = 20
MAX_CONDITIONS = 10
#: The designer's shared filters per dashboard.
MAX_SHARED_FILTERS = 30

#: How each operator reads in a condition's label.
OPERATOR_WORDS = {
    'contains': 'contains', 'is': 'is', 'is_not': 'is not', 'set': 'is set',
    '=': '=', '!=': '≠', '>': '>', '>=': '≥', '<': '<', '<=': '≤',
    'before': 'before', 'after': 'after', 'between': 'between',
}

#: The operators a reader may use, by field type. A reader never types domain
#: text: they pick a field, one of these operators and a value, and the server
#: builds the domain.
OPERATORS = {
    'char': ('contains', 'is'),
    'text': ('contains', 'is'),
    'selection': ('is', 'is_not', 'set'),
    'many2one': ('is', 'is_not', 'set'),
    'boolean': ('is',),
    'integer': ('=', '!=', '>', '>=', '<', '<='),
    'float': ('=', '!=', '>', '>=', '<', '<='),
    'monetary': ('=', '!=', '>', '>=', '<', '<='),
    'date': ('before', 'after', 'between'),
    'datetime': ('before', 'after', 'between'),
}


class DashboardFilter(models.Model):
    """A named filter offered on a dashboard's filter bar.

    Two kinds, one model. A filter with no user is the designer's: everybody
    who can open the dashboard sees it, and only the dashboard's owner, editors
    or an administrator may change it. A filter with a user is that person's
    own, saved from the dashboard, and nobody else ever sees it.

    A filter is either domain text (designers only, about one model or about
    every model whose fields it names) or a list of *conditions* on the
    dashboard's exposed fields (``dashboard.filter.field``): field, operator,
    value, from which the server builds the domain for each widget's model
    through the field's mapping. The least privileged role in the module never
    supplies domain text.

    Active filters that share a group label are combined with OR; groups, and
    filters without a group, are combined with AND (spec 5.1).
    """

    _name = 'dashboard.filter'
    _description = 'Dashboard Filter'
    _order = 'board_id, sequence, name'

    board_id = fields.Many2one(
        'dashboard.board', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)

    model_name = fields.Char(
        string='Applies To',
        help="The model this filter is about. It is offered to widgets over "
             "that model and ignored by the rest. Leave it empty and the "
             "filter applies to every widget on the dashboard whose model has "
             "the fields it names.",
    )
    domain = fields.Char(required=True, default='[]')
    conditions = fields.Text(
        string='Stored Conditions',
        help="Conditions on the dashboard's filterable fields, as JSON. The "
             "domain is built from them on the server, for each widget's "
             "model.")
    conditions_summary = fields.Char(
        string='Conditions', compute='_compute_conditions_summary')
    filter_group = fields.Char(
        string='Group',
        help="Filters that are switched on together and share a group are "
             "combined with OR - Belgium or France. Different groups, and "
             "filters without one, are combined with AND.")
    default_active = fields.Boolean(
        string='On By Default',
        help="Switched on when somebody opens the dashboard. Each reader can "
             "switch it off for themselves.")

    user_id = fields.Many2one(
        'res.users', string='Private To', ondelete='cascade', index=True,
        help="Set when somebody saves a filter of their own. Nobody else sees "
             "it, and it is removed with their user account.",
    )

    _name_uniq = models.Constraint(
        'unique(board_id, name, user_id)',
        "A filter with this name already exists on this dashboard.")

    # ------------------------------------------------------------------
    # Who may write what
    # ------------------------------------------------------------------

    def _may_write_domain(self):
        return self.env['dashboard.board']._is_designer()

    @api.model_create_multi
    def create(self, vals_list):
        Board = self.env['dashboard.board']
        for vals in vals_list:
            if vals.get('domain') not in (None, False, '', '[]') \
                    and not self._may_write_domain():
                raise AccessError(_(
                    "Personal filters are saved as conditions, not as domain "
                    "text."))
            if not vals.get('user_id'):
                # A shared filter is part of the dashboard's design.
                Board.browse(vals.get('board_id'))._check_can_edit()
            if vals.get('conditions') and not self.env.su:
                # Checked as the user: a record they cannot see is refused as
                # a value, whatever the constraint (run as sudo) would accept.
                self._normalise_conditions(
                    Board.browse(vals.get('board_id'))._readable(),
                    self._load_conditions(vals['conditions']),
                    vals.get('model_name'))
        return super().create(vals_list)

    def write(self, vals):
        if 'domain' in vals and not self._may_write_domain():
            raise AccessError(_(
                "Personal filters are saved as conditions, not as domain "
                "text."))
        if self.filtered(lambda record: not record.user_id) or (
                'user_id' in vals and not vals['user_id']):
            self.board_id._check_can_edit()
        if vals.get('conditions') and not self.env.su:
            conditions = self._load_conditions(vals['conditions'])
            for record in self:
                self._normalise_conditions(
                    record.board_id._readable(), conditions,
                    vals.get('model_name', record.model_name))
        return super().write(vals)

    def unlink(self):
        self.filtered(lambda record: not record.user_id).board_id._check_can_edit()
        return super().unlink()

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    @api.constrains('domain', 'model_name')
    def _check_domain(self):
        for record in self:
            if record.conditions:
                continue
            domain = domain_tools.eval_domain(
                self.env, record.domain, record.name or '?')
            if record.model_name:
                domain_tools.validate_domain(
                    self.env, domain, record.model_name, record.name or '?')

    @api.constrains('conditions', 'model_name')
    def _check_conditions(self):
        for record in self:
            if not record.conditions:
                continue
            conditions = record._load_conditions(record.conditions)
            if record._uses_exposed_fields(conditions):
                self._normalise_conditions(record.board_id, conditions)
            else:
                # The shape saved before filterable fields existed: field
                # names of one model.
                self.build_domain(record.model_name, conditions)

    @api.constrains('board_id', 'user_id')
    def _check_shared_count(self):
        for board in self.filtered(lambda record: not record.user_id).board_id:
            count = self.search_count([('board_id', '=', board.id),
                                       ('user_id', '=', False)])
            if count > MAX_SHARED_FILTERS:
                raise ValidationError(_(
                    "A dashboard offers at most %(max)s filters.",
                    max=MAX_SHARED_FILTERS))

    @api.model
    def _load_conditions(self, text):
        if isinstance(text, list):
            return text
        try:
            conditions = json.loads(text or '[]')
        except (TypeError, ValueError) as error:
            raise ValidationError(_("The conditions could not be read.")) from error
        if not isinstance(conditions, list):
            raise ValidationError(_("Conditions must be a list."))
        return conditions

    @staticmethod
    def _uses_exposed_fields(conditions):
        return all(isinstance(condition, dict) and 'field_ref' in condition
                   for condition in conditions)

    # ------------------------------------------------------------------
    # Conditions: checked, coerced, and turned into domains on the server
    # ------------------------------------------------------------------

    @api.model
    def build_domain(self, model_name, conditions):
        """A domain from structured conditions, every part checked.

        ``conditions`` is a list of ``{'field', 'operator', 'value'}``. The
        field must be a stored field of ``model_name`` of a supported type, the
        operator one that type allows, and the value is coerced to the field's
        type; anything else is refused. Nothing from the client becomes domain
        text.
        """
        if not isinstance(conditions, list):
            raise ValidationError(_("Conditions must be a list."))
        if len(conditions) > MAX_CONDITIONS:
            raise ValidationError(_("A filter has at most %(max)s conditions.",
                                    max=MAX_CONDITIONS))
        if conditions and (not model_name or model_name not in self.env):
            raise ValidationError(_("Conditions need the model they apply to."))
        domain = []
        for condition in conditions:
            domain += self._condition_domain(model_name, condition)
        return domain

    @api.model
    def _check_condition(self, model_name, condition):
        """``(field, operator, value)`` with the value coerced, or a refusal."""
        if not isinstance(condition, dict):
            raise ValidationError(_("A condition is not valid."))
        name = condition.get('field')
        operator = condition.get('operator')
        value = condition.get('value')
        field = self.env[model_name]._fields.get(name) if isinstance(name, str) else None
        if field is None or not field.store or field.type not in OPERATORS:
            raise ValidationError(_("%(field)s cannot be filtered on.",
                                    field=str(name)[:64]))
        if not isinstance(operator, str) or operator not in OPERATORS[field.type]:
            raise ValidationError(_(
                "%(operator)s cannot be used on %(field)s.",
                operator=str(operator)[:20], field=name))
        if operator == 'set':
            return field, operator, None
        if field.type in ('date', 'datetime'):
            if operator == 'between':
                if not isinstance(value, (list, tuple)) or len(value) != 2:
                    raise ValidationError(_("Between needs two dates."))
                start, end = (self._coerce_date(field, part) for part in value)
                if start > end:
                    raise ValidationError(_("The first date is after the second."))
                return field, operator, [start, end]
            return field, operator, self._coerce_date(field, value)
        return field, operator, self._coerce(model_name, field, value)

    @api.model
    def _condition_domain(self, model_name, condition):
        field, operator, value = self._check_condition(model_name, condition)
        return self._domain_of(field, operator, value)

    @api.model
    def _domain_of(self, field, operator, value):
        name = field.name
        if operator == 'set':
            return [(name, '!=', False)]
        if field.type == 'date':
            if operator == 'between':
                return [(name, '>=', value[0]), (name, '<=', value[1])]
            return [(name, '<' if operator == 'before' else '>', value)]
        if field.type == 'datetime':
            return self._datetime_domain(name, operator, value)
        if operator == 'contains':
            return [(name, 'ilike', value)]
        if operator in ('is', '='):
            return [(name, '=', value)]
        if operator in ('is_not', '!='):
            return [(name, '!=', value)]
        return [(name, operator, value)]

    @api.model
    def _datetime_domain(self, name, operator, value):
        """Whole days, in the reader's time zone, on a date-and-time field.

        "Between 1 and 31 December" means up to the end of the 31st where the
        reader is - not until midnight UTC at its start, which is what
        comparing a datetime with a bare date would do.
        """
        def start_of(day):
            return self._local_midnight(fields.Date.to_date(day))

        def after(day):
            return self._local_midnight(
                fields.Date.to_date(day) + relativedelta(days=1))

        if operator == 'between':
            return [(name, '>=', start_of(value[0])), (name, '<', after(value[1]))]
        if operator == 'before':
            return [(name, '<', start_of(value))]
        return [(name, '>=', after(value))]

    @api.model
    def _local_midnight(self, day):
        zone_name = self.env.context.get('tz') or self.env.user.tz or 'UTC'
        zone = pytz.timezone(zone_name) if zone_name in pytz.all_timezones_set \
            else pytz.utc
        local = zone.localize(datetime.combine(day, time.min))
        return fields.Datetime.to_string(local.astimezone(pytz.utc).replace(tzinfo=None))

    @api.model
    def _coerce(self, model_name, field, value):
        if field.type in ('char', 'text'):
            if not isinstance(value, str) or len(value) > 256:
                raise ValidationError(_("%(field)s needs a short text.",
                                        field=field.name))
            return value
        if field.type == 'boolean':
            if not isinstance(value, bool):
                raise ValidationError(_("%(field)s needs yes or no.",
                                        field=field.name))
            return value
        if field.type == 'selection':
            allowed = dict(field._description_selection(self.env))
            if not isinstance(value, str) or value not in allowed:
                raise ValidationError(_("%(value)s is not a choice of %(field)s.",
                                        value=str(value)[:40], field=field.name))
            return value
        if field.type == 'many2one':
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValidationError(_("%(field)s needs a record.",
                                        field=field.name))
            return value
        if field.type == 'integer':
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValidationError(_("%(field)s needs a whole number.",
                                        field=field.name))
            return value
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValidationError(_("%(field)s needs a number.", field=field.name))
        return float(value)

    @api.model
    def _coerce_date(self, field, value):
        if not isinstance(value, str):
            raise ValidationError(_("%(field)s needs a date.", field=field.name))
        try:
            day = fields.Date.to_date(value[:10])
        except ValueError as error:
            raise ValidationError(_("%(value)s is not a date.",
                                    value=value[:20])) from error
        if not day:
            raise ValidationError(_("%(field)s needs a date.", field=field.name))
        return fields.Date.to_string(day)

    @api.model
    def _normalise_conditions(self, board, conditions, model_name=None):
        """The conditions, checked against ``board``'s filterable fields.

        Each condition names an exposed field by id (``field_ref``) - or, for
        callers that name a field of a model, a field the dashboard exposes on
        that model. The operator must be one the field's type allows and the
        value is coerced to it; a record picked as a value must be one the
        user can see. Anything else is refused. Returns the conditions as
        stored: ``{'field_ref', 'operator', 'value'}``.
        """
        if not isinstance(conditions, list):
            raise ValidationError(_("Conditions must be a list."))
        if len(conditions) > MAX_CONDITIONS:
            raise ValidationError(_("At most %(max)s conditions apply at once.",
                                    max=MAX_CONDITIONS))
        exposed = {record.id: record for record in board.sudo().filter_field_ids}
        refused = UserError(_("That field is not offered as a filter on this "
                              "dashboard."))
        result = []
        for condition in conditions:
            if not isinstance(condition, dict) or set(condition) - {
                    'field_ref', 'field', 'operator', 'value', 'label'}:
                raise ValidationError(_("A condition is not valid."))
            ref = condition.get('field_ref')
            if ref is None and isinstance(condition.get('field'), str) and model_name:
                ref = next((record.id for record in exposed.values()
                            if record._field_for(model_name) == condition['field']),
                           None)
                if ref is None:
                    raise UserError(_(
                        "A filter must use a field this dashboard offers as a "
                        "filter on a model it shows."))
            if isinstance(ref, bool) or not isinstance(ref, int) or ref not in exposed:
                raise refused
            primary = exposed[ref]._primary()
            if not primary or primary.model_name not in self.env:
                raise refused
            field, operator, value = self._check_condition(primary.model_name, {
                'field': primary.field_id.name,
                'operator': condition.get('operator'),
                'value': condition.get('value'),
            })
            if field.type == 'many2one' and operator != 'set' \
                    and not self.env[field.comodel_name].search_count(
                        [('id', '=', value)], limit=1):
                raise UserError(_("You can only filter on records you can see."))
            result.append({'field_ref': ref, 'operator': operator, 'value': value})
        return result

    @api.model
    def _condition_label(self, board, condition):
        """A condition in words, such as "Salesperson is Mitchell Admin"."""
        exposed = board.sudo().filter_field_ids.filtered(
            lambda record: record.id == condition.get('field_ref'))
        primary = exposed._primary() if exposed else None
        if not primary or primary.model_name not in self.env:
            return _("A filter field that was removed")
        field = self.env[primary.model_name]._fields.get(primary.field_id.name)
        operator = condition.get('operator')
        value = condition.get('value')
        words = OPERATOR_WORDS.get(operator, operator)
        if operator == 'set' or field is None:
            return '%s %s' % (exposed.name, words)
        if field.type == 'many2one':
            record = self.env[field.comodel_name].browse(value)
            try:
                shown = record.display_name or str(value)
            except AccessError:
                shown = str(value)
        elif field.type == 'selection':
            shown = str(dict(field._description_selection(self.env)).get(value, value))
        elif field.type == 'boolean':
            shown = str(_("yes") if value else _("no"))
        elif field.type in ('date', 'datetime'):
            def day(text):
                return format_date(self.env, fields.Date.to_date(text))
            shown = (_("%(start)s and %(end)s", start=day(value[0]), end=day(value[1]))
                     if operator == 'between' else day(value))
        else:
            shown = str(value)
        return '%s %s %s' % (exposed.name, words, shown)

    @api.model
    def _conditions_for(self, board, conditions, model_name):
        """``(domain, labels not applied)`` of normalised ``conditions`` on
        ``model_name``. A condition whose exposed field has no field on that
        model, or whose value is not one that model takes, is not applied -
        and is named, so the widget can say so."""
        exposed = {record.id: record for record in board.sudo().filter_field_ids}
        domain, not_applied = [], []
        for condition in conditions:
            record = exposed.get(condition['field_ref'])
            name = record._field_for(model_name) if record else None
            if name is None:
                not_applied.append(self._condition_label(board, condition))
                continue
            try:
                domain += self._condition_domain(model_name, {
                    'field': name, 'operator': condition['operator'],
                    'value': condition['value']})
            except ValidationError:
                not_applied.append(self._condition_label(board, condition))
        return domain, not_applied

    # ------------------------------------------------------------------
    # What one filter means on one model
    # ------------------------------------------------------------------

    def _stored_conditions(self):
        self.ensure_one()
        try:
            return self._load_conditions(self.conditions)
        except ValidationError:
            return None

    def _refers_to_fields(self):
        """Whether this filter's conditions name filterable fields by id."""
        self.ensure_one()
        if not self.conditions:
            return False
        conditions = self._stored_conditions()
        return bool(conditions) and self._uses_exposed_fields(conditions)

    def _export_definition(self):
        """This shared filter for a dashboard file (schema 2). Conditions name
        their filterable field by its name, which the file also carries."""
        self.ensure_one()
        entry = {
            'name': self.name,
            'model': self.model_name or '',
            'domain': self.domain or '[]',
            'sequence': self.sequence,
            'group': self.filter_group or '',
            'default_active': self.default_active,
        }
        if self._refers_to_fields():
            names = {record.id: record.name
                     for record in self.board_id.sudo().filter_field_ids}
            entry['conditions'] = [
                {'filter_field': names.get(condition['field_ref'], ''),
                 'operator': condition['operator'], 'value': condition['value']}
                for condition in self._stored_conditions()]
        return entry

    def _broken(self):
        """A condition filter whose filterable field the designer removed:
        skipped, and the bar says so (spec 5.1, edge case 1)."""
        self.ensure_one()
        if not self.conditions:
            return False
        conditions = self._stored_conditions()
        if conditions is None:
            return True
        if not self._uses_exposed_fields(conditions):
            return False
        exposed = self.board_id.sudo().filter_field_ids
        return any(not exposed.filtered(lambda r, c=condition: r.id == c['field_ref'])
                   or not exposed.filtered(
                       lambda r, c=condition: r.id == c['field_ref'])._primary()
                   for condition in conditions)

    def _domain_for(self, model_name):
        """The domain this filter means on ``model_name``; None when it does
        not apply to a widget over that model.

        * Conditions on filterable fields: each through the field's mapping
          for that model - no mapping, not applied.
        * Domain text about one model: that model only.
        * Domain text about no model in particular: every model that has the
          fields it names; a model that lacks one is skipped (logged at debug).
        """
        self.ensure_one()
        if self.conditions:
            conditions = self._stored_conditions()
            if conditions is None:
                return None
            if self._uses_exposed_fields(conditions):
                if self._broken():
                    return None
                domain, not_applied = self._conditions_for(
                    self.board_id, conditions, model_name)
                return None if not_applied else domain
            # Field names of one model (saved before filterable fields).
            if self.model_name and self.model_name != model_name:
                return None
            return self.build_domain(self.model_name or model_name, conditions)
        if self.model_name and self.model_name != model_name:
            return None
        domain = domain_tools.eval_domain(self.env, self.domain, self.name or '?')
        if not self.model_name and model_name in self.env:
            try:
                Domain(domain).validate(self.env[model_name])
            except (ValueError, TypeError, KeyError) as error:
                _logger.debug("Dashboard filter %s skipped for %s: %s",
                              self.id, model_name, error)
                return None
        return domain

    @api.model
    def _combine(self, records, model_name):
        """``(domain, names not applied)`` of the active filters ``records``
        on ``model_name``: OR inside a group, AND across groups.

        A group with one member that does not apply to the model is not
        applied at all: applying only the others would narrow the figure to
        less than the reader asked for (Belgium or France must not become
        Belgium only).
        """
        clusters = {}
        for record in records.sorted(lambda r: (r.sequence, r.id)):
            if record.filter_group and not record.user_id:
                key = ('group', record.filter_group)
            else:
                key = ('filter', record.id)
            clusters.setdefault(key, []).append(record)
        domain, not_applied = [], []
        for (kind, label), members in clusters.items():
            parts = [member._domain_for(model_name) for member in members]
            if any(part is None for part in parts):
                not_applied.append(label if kind == 'group' else members[0].name)
                continue
            if len(parts) == 1:
                domain += parts[0]
            else:
                domain += list(Domain.OR([Domain(part) for part in parts]))
        return domain, not_applied

    @api.depends('conditions', 'domain')
    def _compute_conditions_summary(self):
        for record in self:
            conditions = record._stored_conditions() if record.conditions else None
            if conditions and record._uses_exposed_fields(conditions):
                record.conditions_summary = ', '.join(
                    self._condition_label(record.board_id, condition)
                    for condition in conditions)
            elif record.conditions:
                record.conditions_summary = record.conditions
            else:
                record.conditions_summary = record.domain

    # ------------------------------------------------------------------
    # The reader's entry points
    # ------------------------------------------------------------------

    @api.model
    def save_personal(self, board_id, name, conditions, model_name=None):
        """Save the reader's own filter on a dashboard they can open.

        A method rather than a plain create from the browser: the user is set
        here, from the session, so a personal filter cannot be saved as
        somebody else's or as the designer's shared one. ``conditions`` is a
        list of ``{'field_ref', 'operator', 'value'}`` on the dashboard's
        filterable fields; domain text is refused, and so is a field the
        dashboard does not offer as a filter.
        """
        board = self.env['dashboard.board'].browse(board_id)._readable()
        if not isinstance(conditions, list):
            raise UserError(_(
                "Personal filters are saved as conditions, not as domain "
                "text."))
        normalised = self._normalise_conditions(board, conditions, model_name)
        mine = self.search_count([('board_id', '=', board.id),
                                  ('user_id', '=', self.env.uid)])
        if mine >= MAX_PERSONAL_FILTERS:
            raise UserError(_(
                "You already keep %(max)s filters on this dashboard. Delete "
                "one first.", max=MAX_PERSONAL_FILTERS))
        return self.create({
            'board_id': board.id,
            'name': self._clean_name(name),
            'conditions': json.dumps(normalised),
            'model_name': False,
            'user_id': self.env.user.id,
        }).id

    @api.model
    def save_shared(self, board_id, name, conditions, filter_group=False,
                    default_active=False):
        """Save conditions as one of the dashboard's own filters, for everyone
        who opens it - the owner's, an editor's or an administrator's act."""
        board = self.env['dashboard.board'].browse(board_id)._readable()
        board._check_can_edit()
        if not isinstance(conditions, list) or not conditions:
            raise UserError(_("Add at least one condition first."))
        normalised = self._normalise_conditions(board, conditions)
        group = filter_group.strip()[:64] if isinstance(filter_group, str) else ''
        return self.create({
            'board_id': board.id,
            'name': self._clean_name(name),
            'conditions': json.dumps(normalised),
            'model_name': False,
            'filter_group': group or False,
            'default_active': bool(default_active),
        }).id

    @api.model
    def _clean_name(self, name):
        if not isinstance(name, str) or not name.strip():
            raise UserError(_("Give the filter a name."))
        return name.strip()[:200]
