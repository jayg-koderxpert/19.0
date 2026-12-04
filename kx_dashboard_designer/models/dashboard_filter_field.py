from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from . import domain_tools

#: The field types a designer may expose to readers, and what each offers.
#: Kept with the operators in dashboard_filter.OPERATORS.
FILTER_TYPES = frozenset({'char', 'selection', 'many2one', 'boolean', 'date',
                          'datetime', 'integer', 'float', 'monetary'})

#: Exposed fields per dashboard (spec section 7).
MAX_FILTER_FIELDS = 20
#: Models one exposed field may be mapped onto. A dashboard rarely reads more
#: than a handful of models; this only bounds a hand-made RPC call.
MAX_MAPPINGS = 10

#: Numbers are one family: a "Quantity" exposed as an integer on one model and
#: a float on another is still a number to the reader.
TYPE_FAMILY = {'integer': 'number', 'float': 'number', 'monetary': 'number',
               'date': 'date', 'datetime': 'date'}


def type_family(ttype):
    return TYPE_FAMILY.get(ttype, ttype)


class DashboardFilterField(models.Model):
    """A field the designer lets readers filter a dashboard on.

    One exposed field is one thing the reader picks ("Salesperson"), mapped
    onto a field of each model the dashboard reads: ``user_id`` on sales
    orders, ``user_id`` on leads, ``invoice_user_id`` on invoices. A condition
    on it applies to every widget whose model has a mapping; a widget whose
    model has none says the filter was not applied to it, rather than quietly
    showing unfiltered figures.

    Readers never name a field themselves: they pick one of these, by id, and
    the server builds the domain from the mapping (spec 5.1).
    """

    _name = 'dashboard.filter.field'
    _description = 'Dashboard Filterable Field'
    _order = 'board_id, sequence, id'

    board_id = fields.Many2one(
        'dashboard.board', string='Dashboard', required=True,
        ondelete='cascade', index=True)
    name = fields.Char(
        string='Shown As', required=True, translate=True,
        help="What readers pick in Add condition, such as Salesperson.")
    sequence = fields.Integer(default=10)
    mapping_ids = fields.One2many(
        'dashboard.filter.field.mapping', 'filter_field_id', string='On Models',
        copy=True,
        help="The field this means on each model. Widgets over a model that "
             "is not listed say the filter was not applied to them.")
    field_type = fields.Char(compute='_compute_field_info', string='Type')
    mapped_models = fields.Char(compute='_compute_field_info', string='Models')

    _name_uniq = models.Constraint(
        'unique(board_id, name)',
        "A filterable field with this name already exists on this dashboard.")

    @api.depends('mapping_ids.field_id', 'mapping_ids.model_name')
    def _compute_field_info(self):
        for record in self:
            mappings = record.sudo().mapping_ids
            record.field_type = mappings[:1].field_id.ttype or False
            record.mapped_models = ', '.join(mappings.mapped('model_name')) or False

    @api.constrains('board_id')
    def _check_count(self):
        for board in self.board_id:
            count = self.search_count([('board_id', '=', board.id)])
            if count > MAX_FILTER_FIELDS:
                raise ValidationError(_(
                    "A dashboard exposes at most %(max)s filterable fields.",
                    max=MAX_FILTER_FIELDS))

    # ------------------------------------------------------------------
    # Designing is the owner's, an editor's or an administrator's
    # ------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        Board = self.env['dashboard.board']
        Board._check_may_design()
        Board.browse({vals['board_id'] for vals in vals_list
                      if vals.get('board_id')})._check_can_edit()
        return super().create(vals_list)

    def write(self, vals):
        Board = self.env['dashboard.board']
        Board._check_may_design()
        self.board_id._check_can_edit()
        if vals.get('board_id'):
            Board.browse(vals['board_id'])._check_can_edit()
        return super().write(vals)

    def unlink(self):
        self.env['dashboard.board']._check_may_design()
        self.board_id._check_can_edit()
        return super().unlink()

    # ------------------------------------------------------------------
    # What readers and the filter code ask
    # ------------------------------------------------------------------

    def _mappings(self):
        """Mappings with a field still in place, in order - read as metadata."""
        self.ensure_one()
        return self.sudo().mapping_ids.filtered('field_id').sorted(
            lambda m: (m.sequence, m.id))

    def _primary(self):
        """The first mapping: it decides the type, the operators and, for a
        many2one or a selection, where the reader's choices come from."""
        return self._mappings()[:1]

    def _field_for(self, model_name):
        """The field name this exposed field means on ``model_name``, or None."""
        for mapping in self._mappings():
            if mapping.model_name == model_name:
                return mapping.field_id.name
        return None

    def _reader_entry(self):
        """What the dashboard's Add condition needs to know about this field.

        ``None`` when nothing is mapped any more (the fields were removed):
        such a field is not offered.
        """
        from .dashboard_filter import OPERATORS                # noqa: PLC0415
        self.ensure_one()
        primary = self._primary()
        if not primary or primary.model_name not in self.env:
            return None
        field = self.env[primary.model_name]._fields.get(primary.field_id.name)
        if field is None or field.type not in OPERATORS:
            return None
        entry = {
            'id': self.id,
            'name': self.name,
            'type': field.type,
            'operators': list(OPERATORS[field.type]),
            'relation': field.comodel_name if field.type == 'many2one' else False,
            'selection': False,
            'models': self._mappings().mapped('model_name'),
        }
        if field.type == 'selection':
            entry['selection'] = [[value, str(label)] for value, label
                                  in field._description_selection(self.env)]
        return entry


class DashboardFilterFieldMapping(models.Model):
    """Which field an exposed filter field means on one model."""

    _name = 'dashboard.filter.field.mapping'
    _description = 'Dashboard Filterable Field Mapping'
    _order = 'filter_field_id, sequence, id'

    filter_field_id = fields.Many2one(
        'dashboard.filter.field', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    model_id = fields.Many2one(
        'ir.model', string='Model', required=True, ondelete='cascade')
    model_name = fields.Char(
        related='model_id.model', store=True, string='Technical Model Name')
    # ondelete='set null': a field removed from its model leaves the mapping
    # in place and empty, so the exposed field is skipped with a notice
    # instead of disappearing without a word.
    field_id = fields.Many2one(
        'ir.model.fields', string='Field', ondelete='set null',
        domain="[('model_id', '=', model_id), ('store', '=', True)]")

    _model_uniq = models.Constraint(
        'unique(filter_field_id, model_id)',
        "This filterable field already has a field on that model.")

    @api.constrains('model_id', 'field_id', 'filter_field_id')
    def _check_mapping(self):
        """Same checks as every other field pointer (S10), on the server: the
        field belongs to the model, is stored, and is of a type a reader can
        filter on; every mapping of one exposed field is the same kind of
        thing, so one operator list and one value fit all of them."""
        for mapping in self.sudo():
            field = mapping.field_id
            if not field:
                raise ValidationError(_("Choose the field on %(model)s.",
                                        model=mapping.model_name))
            if field.model != mapping.model_name:
                raise ValidationError(_(
                    "%(field)s belongs to %(other)s, not to %(model)s.",
                    field=field.name, other=field.model, model=mapping.model_name))
            if not field.store or field.ttype not in FILTER_TYPES:
                raise ValidationError(_(
                    "%(field)s cannot be offered as a filter: only stored text, "
                    "choice, record, yes/no, date and number fields can.",
                    field=field.name))
            siblings = mapping.filter_field_id.mapping_ids.filtered('field_id')
            if len(siblings) > MAX_MAPPINGS:
                raise ValidationError(_(
                    "A filterable field is mapped onto at most %(max)s models.",
                    max=MAX_MAPPINGS))
            families = {type_family(other.field_id.ttype) for other in siblings}
            relations = {other.field_id.relation for other in siblings
                         if other.field_id.ttype == 'many2one'}
            if len(families) > 1 or len(relations) > 1:
                raise ValidationError(_(
                    "%(name)s must mean the same kind of thing on every model: "
                    "%(fields)s do not match.",
                    name=mapping.filter_field_id.name,
                    fields=', '.join('%s.%s' % (other.model_name, other.field_id.name)
                                     for other in siblings)))

    def _check_policy(self, vals_list):
        if self.env.su:
            return
        IrModel = self.env['ir.model']
        for vals in vals_list:
            if vals.get('model_id'):
                domain_tools.check_model_allowed(
                    self.env, IrModel.browse(vals['model_id']).sudo().model)

    def _boards(self, vals_list=()):
        Field = self.env['dashboard.filter.field']
        return (self.filter_field_id | Field.browse(
            {vals['filter_field_id'] for vals in vals_list
             if vals.get('filter_field_id')})).board_id

    @api.model_create_multi
    def create(self, vals_list):
        self.env['dashboard.board']._check_may_design()
        self._boards(vals_list)._check_can_edit()
        self._check_policy(vals_list)
        return super().create(vals_list)

    def write(self, vals):
        self.env['dashboard.board']._check_may_design()
        self._boards([vals])._check_can_edit()
        self._check_policy([vals])
        return super().write(vals)

    def unlink(self):
        self.env['dashboard.board']._check_may_design()
        self._boards()._check_can_edit()
        return super().unlink()
