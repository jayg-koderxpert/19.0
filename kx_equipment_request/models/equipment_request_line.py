from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .equipment_request import OFFICER_GROUP

# Filled in by the fulfilment steps only.
OUTCOME_FIELDS = frozenset({
    'resolution', 'outcome_note', 'assigned_equipment_id', 'handed_name', 'handed_model',
    'handed_serial', 'returned_name', 'maintenance_request_id', 'settled_by_id', 'settled_on',
    'state', 'issued_qty', 'employee_id', 'department_id', 'company_id', 'request_state',
    'submitted_on', 'delivery_days',
})


class EquipmentRequestLine(models.Model):
    _name = 'equipment.request.line'
    _description = 'Equipment Request Item'
    _order = 'request_id, sequence, id'

    request_id = fields.Many2one(
        'equipment.request', string='Request', required=True, index=True,
        ondelete='cascade')
    sequence = fields.Integer(default=10)
    kind = fields.Selection(
        [
            ('equipment', 'Equipment'),
            ('stock', 'Stock Item'),
            ('access', 'Access / Software'),
        ],
        string='Type', required=True, default='equipment',
        help='Equipment: a unit from the equipment register (laptop, monitor, '
             'phone), one unit per line. Stock Item: a product kept in '
             'inventory (mouse, headset, cables). Access / Software: an '
             'account, licence seat or permission.')
    category_id = fields.Many2one(
        'maintenance.equipment.category', string='Equipment Category',
        help='The kind of register unit wanted. IT picks a free unit of this category.')
    description = fields.Char(
        string='Details', help='What exactly is needed, e.g. "15-inch laptop, Linux".')
    product_id = fields.Many2one(
        'product.product', string='Product',
        domain="[('is_storable', '=', True), ('company_id', 'in', [company_id, False])]")
    quantity = fields.Float(string='Quantity', digits='Product Unit', default=1.0)
    uom_id = fields.Many2one(
        'uom.uom', string='Unit', compute='_compute_uom_id', store=True, readonly=False,
        precompute=True)
    replaced_equipment_id = fields.Many2one(
        'maintenance.equipment', string='Replaces',
        help='A unit the employee holds now and gives back when the new one is handed over.')
    replacement_reason = fields.Selection(
        [
            ('damaged', 'Damaged'),
            ('lost', 'Lost or Stolen'),
            ('upgrade', 'Upgrade'),
        ],
        string='Why Replace',
        help='Damaged: a corrective maintenance request is raised for the old unit. '
             'Lost or Stolen: the old unit is archived. Upgrade: the old unit '
             'simply returns to the pool.')

    state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('fulfilled', 'Fulfilled'),
            ('not_provided', 'Not Provided'),
        ],
        string='Item Status', compute='_compute_state', store=True, index=True)
    resolution = fields.Selection(
        [('provided', 'Provided'), ('not_provided', 'Not Provided')],
        string='Outcome', readonly=True, copy=False)
    outcome_note = fields.Text(string='Outcome Note', readonly=True, copy=False)
    settled_by_id = fields.Many2one('res.users', string='Handled By', readonly=True, copy=False)
    settled_on = fields.Datetime(string='Handled On', readonly=True, copy=False)
    assigned_equipment_id = fields.Many2one(
        'maintenance.equipment', string='Unit Handed Over', readonly=True, copy=False,
        index='btree_not_null')
    handed_name = fields.Char(string='Unit at Handover', readonly=True, copy=False)
    handed_model = fields.Char(string='Model at Handover', readonly=True, copy=False)
    handed_serial = fields.Char(string='Serial at Handover', readonly=True, copy=False)
    returned_name = fields.Char(string='Unit Taken Back', readonly=True, copy=False)
    maintenance_request_id = fields.Many2one(
        'maintenance.request', string='Repair Request', readonly=True, copy=False,
        help='Corrective maintenance request raised for the damaged unit this line replaced.')

    move_ids = fields.One2many(
        'stock.move', 'equipment_request_line_id', string='Stock Moves', readonly=True,
        groups='stock.group_stock_user')
    issued_qty = fields.Float(
        string='Issued', digits='Product Unit', compute='_compute_issued', store=True,
        help='Quantity actually moved on validated transfers.')
    open_move_count = fields.Integer(
        compute='_compute_open_moves', compute_sudo=True, string='Transfers in Progress')
    remaining_qty = fields.Float(
        string='Still to Issue', digits='Product Unit', compute='_compute_open_moves',
        compute_sudo=True)
    availability = fields.Char(
        string='Available', compute='_compute_availability',
        help='Free register units of this category, or the quantity on hand '
             'where stock items are taken from.')

    # Reporting
    employee_id = fields.Many2one(related='request_id.employee_id', store=True, string='Employee')
    department_id = fields.Many2one(related='request_id.department_id', store=True, string='Department')
    company_id = fields.Many2one(related='request_id.company_id', store=True, index=True, string='Company')
    request_state = fields.Selection(related='request_id.state', store=True, string='Request Status')
    submitted_on = fields.Datetime(related='request_id.submitted_on', store=True, string='Submitted On')
    delivery_days = fields.Float(
        related='request_id.delivery_days', store=True, aggregator='avg', string='Days to Deliver')

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------
    @api.depends('product_id')
    def _compute_uom_id(self):
        for line in self:
            if line.product_id and (not line.uom_id or line.uom_id != line.product_id.uom_id):
                line.uom_id = line.product_id.uom_id

    @api.depends('move_ids.state', 'move_ids.quantity', 'move_ids.product_uom', 'quantity', 'uom_id')
    def _compute_issued(self):
        for line in self:
            done = line.move_ids.filtered(lambda m: m.state == 'done')
            issued = sum(
                move.product_uom._compute_quantity(move.quantity, line.uom_id or move.product_uom)
                for move in done)
            line.issued_qty = issued

    @api.depends('move_ids.state', 'issued_qty', 'quantity', 'uom_id')
    def _compute_open_moves(self):
        for line in self:
            line.open_move_count = len(line.move_ids.filtered(
                lambda m: m.state not in ('done', 'cancel')))
            rounding = line.uom_id.rounding if line.uom_id else 0.01
            remaining = line.quantity - line.issued_qty
            line.remaining_qty = remaining if remaining > rounding / 2 else 0.0

    @api.depends('kind', 'resolution', 'assigned_equipment_id', 'issued_qty', 'quantity',
                 'move_ids.state')
    def _compute_state(self):
        for line in self:
            if line.resolution == 'not_provided':
                line.state = 'not_provided'
            elif line.kind == 'equipment':
                line.state = 'fulfilled' if line.assigned_equipment_id else 'pending'
            elif line.kind == 'access':
                line.state = 'fulfilled' if line.resolution == 'provided' else 'pending'
            else:
                open_moves = line.move_ids.filtered(lambda m: m.state not in ('done', 'cancel'))
                rounding = line.uom_id.rounding if line.uom_id else 0.01
                complete = line.issued_qty > 0 and line.quantity - line.issued_qty <= rounding / 2
                closed_short = line.resolution == 'provided' and line.issued_qty > 0
                line.state = 'fulfilled' if not open_moves and (complete or closed_short) else 'pending'

    @api.depends_context('uid')
    @api.depends('kind', 'category_id', 'product_id', 'uom_id', 'state', 'request_id.company_id')
    def _compute_availability(self):
        # Read-only figures for the employee and the approver, who may not
        # read the whole register or the stock levels: one number per line.
        units = self.env['maintenance.equipment'].sudo()
        for line in self:
            text = False
            company = line.request_id.company_id or self.env.company
            if line.state == 'pending' and line.kind == 'equipment' and line.category_id:
                count = units.search_count(line._free_unit_domain(company))
                text = _('%s free', count)
            elif line.state == 'pending' and line.kind == 'stock' and line.product_id:
                try:
                    _type, source, _dest = self.env['equipment.request.policy']._get_for_company(
                        company)._resolve_source_only()
                except UserError:
                    source = False
                if source:
                    on_hand = line.product_id.sudo().with_context(location=source.id).qty_available
                    if line.uom_id and line.uom_id != line.product_id.uom_id:
                        on_hand = line.product_id.uom_id._compute_quantity(on_hand, line.uom_id)
                    text = _('%(qty)s %(unit)s on hand',
                             qty=f'{on_hand:g}', unit=(line.uom_id or line.product_id.uom_id).name)
            line.availability = text

    def _free_unit_domain(self, company):
        self.ensure_one()
        return [
            ('category_id', '=', self.category_id.id),
            ('active', '=', True),
            ('scrap_date', '=', False),
            ('employee_id', '=', False),
            ('department_id', '=', False),
            ('company_id', 'in', [company.id, False]),
        ]

    @api.depends('kind', 'category_id', 'product_id', 'description')
    def _compute_display_name(self):
        for line in self:
            if line.kind == 'equipment':
                parts = [line.category_id.name, line.description]
            elif line.kind == 'stock':
                parts = [line.product_id.name, line.description]
            else:
                parts = [line.description or _('Access')]
            line.display_name = ' - '.join(part for part in parts if part) or _('New item')

    # ------------------------------------------------------------------
    # Checks
    # ------------------------------------------------------------------
    @api.constrains('kind', 'category_id', 'product_id', 'description', 'quantity',
                    'replaced_equipment_id', 'replacement_reason')
    def _check_kind_details(self):
        for line in self:
            if line.quantity <= 0:
                raise ValidationError(_('The quantity of an item must be greater than zero.'))
            if line.kind == 'equipment' and not line.category_id:
                raise ValidationError(_('Choose an equipment category for each equipment item.'))
            if line.kind == 'stock':
                if not line.product_id:
                    raise ValidationError(_('Choose the product for each stock item.'))
                if not line.product_id.is_storable:
                    raise ValidationError(_(
                        '%(product)s is not tracked in inventory, so it cannot be issued '
                        'from stock. Ask for it as equipment or access instead.',
                        product=line.product_id.display_name))
            if line.kind == 'access' and not (line.description or '').strip():
                raise ValidationError(_('Describe the access or software that is needed.'))
            if line.replaced_equipment_id:
                if line.kind != 'equipment':
                    raise ValidationError(_('Only equipment items can replace a unit.'))
                if not line.replacement_reason:
                    raise ValidationError(_('Say why %(unit)s is being replaced.',
                                            unit=line.replaced_equipment_id.display_name))
                line._check_replaced_unit_held()

    def _check_replaced_unit_held(self):
        self.ensure_one()
        # sudo: only the holder of one unit is compared, nothing is disclosed.
        unit = self.replaced_equipment_id.sudo()
        if unit.employee_id != self.request_id.employee_id:
            raise ValidationError(_(
                '%(unit)s is not assigned to %(employee)s, so it cannot be replaced '
                'on this request.', unit=unit.display_name,
                employee=self.request_id.employee_id.name))

    # ------------------------------------------------------------------
    # ORM guards
    # ------------------------------------------------------------------
    def _check_editable(self, requests):
        if self.env.su:
            return
        locked = requests.filtered(lambda r: r.state != 'draft')
        if locked:
            raise UserError(_(
                'The items of %(request)s cannot be changed once it has been submitted.',
                request=locked[0].display_name))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:
                if OUTCOME_FIELDS & vals.keys():
                    raise AccessError(_('Handover details are recorded by the fulfilment buttons.'))
            request_ids = {vals.get('request_id') for vals in vals_list if vals.get('request_id')}
            self._check_editable(self.env['equipment.request'].browse(list(request_ids)))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            if OUTCOME_FIELDS & vals.keys():
                raise AccessError(_('Handover details are recorded by the fulfilment buttons.'))
            if 'request_id' in vals and any(line.request_id.id != vals['request_id'] for line in self):
                raise AccessError(_('An item cannot be moved to another request.'))
            self._check_editable(self.request_id)
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_in_draft(self):
        self._check_editable(self.request_id)

    # ------------------------------------------------------------------
    # Fulfilment
    # ------------------------------------------------------------------
    def _check_can_fulfil(self, kinds=None):
        if not self.env.user.has_group(OFFICER_GROUP):
            raise AccessError(_('Only an equipment request officer can hand items over.'))
        for line in self:
            line.request_id._check_state('approved')
            if line.state != 'pending':
                raise UserError(_('%(item)s has already been handled.', item=line.display_name))
            if kinds and line.kind not in kinds:
                raise UserError(_('This step does not apply to %(item)s.', item=line.display_name))

    def _stock_lines_to_issue(self):
        return self.filtered(
            lambda line: line.kind == 'stock' and line.state == 'pending'
            and not line.resolution and line.open_move_count == 0 and line.remaining_qty > 0)

    def _settle(self, vals):
        self.sudo().write(dict(vals, settled_by_id=self.env.user.id, settled_on=fields.Datetime.now()))
        self.request_id._sync_delivery()

    def action_open_assign(self):
        self.ensure_one()
        self._check_can_fulfil(kinds=('equipment',))
        return {
            'name': _('Hand Over a Unit'),
            'type': 'ir.actions.act_window',
            'res_model': 'equipment.request.unit.assign.wizard',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'new',
            'context': {'default_line_id': self.id},
        }

    def _open_outcome(self, outcome, title):
        self.ensure_one()
        return {
            'name': title,
            'type': 'ir.actions.act_window',
            'res_model': 'equipment.request.line.outcome.wizard',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'new',
            'context': {'default_line_id': self.id, 'default_outcome': outcome},
        }

    def action_open_provided(self):
        self.ensure_one()
        self._check_can_fulfil(kinds=('access',))
        return self._open_outcome('provided', _('Access Provided'))

    def action_open_not_provided(self):
        self.ensure_one()
        self._check_can_fulfil()
        if self.open_move_count:
            raise UserError(_('%(item)s is on a transfer that is still open. Validate or '
                              'cancel the transfer first.', item=self.display_name))
        return self._open_outcome('not_provided', _('Item Not Provided'))

    def _record_outcome(self, outcome, note):
        self.ensure_one()
        self._check_can_fulfil()
        note = (note or '').strip()
        if outcome == 'not_provided':
            if not note:
                raise UserError(_('Give the reason why the item is not provided.'))
            if self.open_move_count:
                raise UserError(_('Validate or cancel the open transfer first.'))
            if self.kind == 'stock' and self.issued_qty > 0:
                # Part of the quantity left the warehouse: the line closes
                # with what was really handed over.
                self._settle({'resolution': 'provided', 'outcome_note': note})
                self.request_id.message_post(body=_(
                    '%(item)s closed at %(issued)s of %(asked)s: %(note)s',
                    item=self.display_name, issued=f'{self.issued_qty:g}',
                    asked=f'{self.quantity:g}', note=note))
                return
            self._settle({'resolution': 'not_provided', 'outcome_note': note})
            self.request_id.message_post(body=_('%(item)s not provided: %(note)s',
                                                item=self.display_name, note=note))
        elif outcome == 'provided':
            if self.kind != 'access':
                raise UserError(_('Only access and software items are marked as provided.'))
            self._settle({'resolution': 'provided', 'outcome_note': note or False})
            self.request_id.message_post(body=_('%s provided.', self.display_name))

    def _assign_unit(self, unit, note=False, confirm_loss=False):
        """Hand ``unit`` over to the request's employee through the core
        assignment fields, and give back the unit this line replaces."""
        self.ensure_one()
        self._check_can_fulfil(kinds=('equipment',))
        request = self.request_id
        employee = request.employee_id
        unit = unit.exists()
        if not unit:
            raise UserError(_('Choose the unit to hand over.'))
        # Checked against the live register, not only the picker's filter.
        free = unit.search_count([('id', '=', unit.id)] + self._free_unit_domain(request.company_id))
        if not free:
            raise UserError(_(
                '%(unit)s is no longer free (assigned, archived, scrapped, of another '
                'category or company). Choose another unit.', unit=unit.display_name))
        old_unit = self.replaced_equipment_id
        if old_unit:
            self._check_replaced_unit_held()
            if self.replacement_reason == 'lost' and not confirm_loss:
                raise UserError(_('Confirm that %(unit)s is lost or stolen; it will be archived.',
                                  unit=old_unit.display_name))
        unit.write({
            'equipment_assign_to': 'employee',
            'employee_id': employee.id,
            'department_id': False,
            'assign_date': fields.Date.context_today(self),
            'assigned_request_id': request.id,
        })
        unit.message_post(body=_('Handed over to %(employee)s on %(request)s.',
                                 employee=employee.name, request=request._get_html_link()))
        vals = {
            'assigned_equipment_id': unit.id,
            'handed_name': unit.name,
            'handed_model': unit.model or False,
            'handed_serial': unit.serial_no or False,
            'outcome_note': (note or '').strip() or False,
        }
        if old_unit:
            vals['returned_name'] = old_unit.sudo().display_name
            vals['maintenance_request_id'] = self._take_back(old_unit, note).id or False
        self._settle(vals)

    def _take_back(self, old_unit, note):
        """Free the replaced unit; raise a repair request or archive it."""
        self.ensure_one()
        request = self.request_id
        reason_label = dict(self._fields['replacement_reason']._description_selection(self.env))[
            self.replacement_reason]
        # The officer is an Equipment Manager; sudo only because the unit's
        # maintenance team may sit outside the officer's own record rules.
        old_unit = old_unit.sudo()
        old_unit.write({'employee_id': False, 'assign_date': False})
        repair = self.env['maintenance.request']
        if self.replacement_reason == 'damaged':
            repair = self.env['maintenance.request'].sudo().create({
                'name': _('Damaged: %s', old_unit.name),
                'equipment_id': old_unit.id,
                'employee_id': request.employee_id.id,
                'maintenance_type': 'corrective',
                'company_id': (old_unit.company_id or request.company_id).id,
                'description': (note or self.description or '').strip() or False,
            })
            old_unit.message_post(body=_('Returned as damaged on %(request)s; repair %(repair)s raised.',
                                         request=request._get_html_link(),
                                         repair=repair._get_html_link()))
        elif self.replacement_reason == 'lost':
            old_unit.message_post(body=_('Reported lost or stolen on %(request)s and archived.',
                                         request=request._get_html_link()))
            old_unit.active = False
        else:
            old_unit.message_post(body=_('Returned to the pool (%(reason)s) on %(request)s.',
                                         reason=reason_label, request=request._get_html_link()))
        request.message_post(body=_('%(unit)s taken back from %(employee)s (%(reason)s).',
                                    unit=old_unit.display_name, employee=request.employee_id.name,
                                    reason=reason_label))
        return repair
