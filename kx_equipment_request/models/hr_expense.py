from odoo import fields, models


class HrExpense(models.Model):
    _inherit = 'hr.expense'

    maintenance_request_id = fields.Many2one(
        'maintenance.request', string='Maintenance Request', index='btree_not_null',
        tracking=True,
        help='The repair this expense pays for. Its equipment is filled in for reporting.')
    equipment_id = fields.Many2one(
        'maintenance.equipment', string='Repaired Equipment',
        related='maintenance_request_id.equipment_id', store=True, index='btree_not_null')
