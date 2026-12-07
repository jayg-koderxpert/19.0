from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class EquipmentRequestPolicy(models.Model):
    """How one company runs equipment requests. Editable by the module's
    administrators, who do not need the system Settings right."""
    _name = 'equipment.request.policy'
    _description = 'Equipment Request Policy'
    _rec_name = 'company_id'

    company_id = fields.Many2one(
        'res.company', string='Company', required=True, index=True,
        ondelete='cascade', default=lambda self: self.env.company)
    approval_required = fields.Boolean(
        string='Manager Approval', default=True,
        help='When on, a submitted request waits for the reporting manager. '
             'When off, it is approved as soon as it is submitted and goes '
             'straight to IT.')
    picking_type_id = fields.Many2one(
        'stock.picking.type', string='Operation Type for Stock Issues',
        check_company=True,
        domain="[('code', '=', 'internal'), ('company_id', '=', company_id)]",
        context={'active_test': False},
        help="Internal transfer type used when stock items are issued to an "
             "employee. Empty: the internal transfer type of the company's "
             "first warehouse.")
    source_location_id = fields.Many2one(
        'stock.location', string='Take Items From', check_company=True,
        domain="[('usage', '=', 'internal'), ('company_id', '=', company_id)]",
        help="Where issued stock items are taken from. Empty: the operation "
             "type's default source location.")
    issue_location_id = fields.Many2one(
        'stock.location', string='Issued Items Location', check_company=True,
        domain="[('usage', '=', 'internal'), ('company_id', '=', company_id)]",
        help="Where issued stock items are moved to, so they no longer count "
             "as free stock. Empty: an 'Issued to employees' location is "
             "created in the warehouse the first time stock is issued.")
    default_it_user_id = fields.Many2one(
        'res.users', string='Default IT Contact',
        domain="[('share', '=', False), ('company_ids', 'in', company_id)]",
        help='Receives the handover to-do for lines whose equipment category '
             'has no responsible person, and for stock and access lines. '
             'Empty: officers work from the To Fulfil menu.')

    _company_unique = models.Constraint(
        'UNIQUE (company_id)', 'Each company has a single equipment request policy.')

    @api.constrains('picking_type_id')
    def _check_picking_type(self):
        for policy in self:
            if policy.picking_type_id and policy.picking_type_id.code != 'internal':
                raise ValidationError(_('Stock issues must use an internal transfer type.'))

    @api.model
    def _get_for_company(self, company):
        """The company's policy, created with the defaults when missing.
        Configuration only: read and created as superuser so that any
        workflow step can consult it."""
        policy = self.sudo().search([('company_id', '=', company.id)], limit=1)
        if not policy:
            policy = self.sudo().create({'company_id': company.id})
        return policy

    @api.model
    def action_open_current(self):
        policy = self._get_for_company(self.env.company)
        return {
            'name': _('Equipment Request Policy'),
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': policy.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'current',
        }

    # ------------------------------------------------------------------
    # Stock issue settings, resolved with their defaults
    # ------------------------------------------------------------------
    def _first_warehouse(self):
        self.ensure_one()
        return self.env['stock.warehouse'].sudo().search(
            [('company_id', '=', self.company_id.id)], order='sequence, id', limit=1)

    def _resolve_source_only(self):
        """Return (operation type, source, warehouse) without creating anything."""
        self.ensure_one()
        policy = self.sudo()
        warehouse = policy._first_warehouse()
        picking_type = policy.picking_type_id
        if not picking_type and warehouse:
            # Odoo archives the internal type until storage locations are
            # switched on; it still works for transfers created here.
            picking_type = warehouse.with_context(active_test=False).int_type_id
        if not picking_type:
            raise UserError(_(
                'Stock items cannot be issued yet: %(company)s has no warehouse. '
                'Set "Operation Type for Stock Issues" in Maintenance > '
                'Configuration > Equipment Request Policy.',
                company=policy.company_id.name))
        source = (policy.source_location_id
                  or picking_type.default_location_src_id
                  or warehouse.lot_stock_id)
        if not source:
            raise UserError(_(
                'Set "Take Items From" in the Equipment Request Policy of %(company)s.',
                company=policy.company_id.name))
        return picking_type, source, warehouse

    def _resolve_stock_settings(self):
        """Return (operation type, source, destination) for a stock issue.
        Missing defaults come from the company's first warehouse; the
        destination location is created once and stored on the policy."""
        self.ensure_one()
        policy = self.sudo()
        picking_type, source, warehouse = policy._resolve_source_only()
        destination = policy.issue_location_id
        if not destination:
            parent = (picking_type.warehouse_id or warehouse).view_location_id
            if not parent:
                raise UserError(_(
                    'Set "Issued Items Location" in the Equipment Request Policy '
                    'of %(company)s.', company=policy.company_id.name))
            destination = self.env['stock.location'].sudo().create({
                'name': _('Issued to employees'),
                'usage': 'internal',
                'location_id': parent.id,
                'company_id': policy.company_id.id,
            })
            policy.issue_location_id = destination
        return picking_type, source, destination
