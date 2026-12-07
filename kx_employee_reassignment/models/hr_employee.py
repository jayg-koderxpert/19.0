from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    transfer_ids = fields.One2many(
        'hr.employee.transfer', 'employee_id', string='Transfers', groups='hr.group_hr_user')
    transfer_count = fields.Integer(compute='_compute_transfer_count', groups='hr.group_hr_user')
    transferred_from_id = fields.Many2one(
        'hr.employee', 'Transferred From', readonly=True, copy=False, index='btree_not_null',
        groups='hr.group_hr_user',
        help="The employee record of this person in the company they came from.")
    transferred_to_id = fields.Many2one(
        'hr.employee', 'Transferred To', readonly=True, copy=False, index='btree_not_null',
        groups='hr.group_hr_user',
        help="The employee record of this person in the company they moved to.")

    def _transfer_domain(self):
        return ['|', ('employee_id', 'in', self.ids), ('new_employee_id', 'in', self.ids)]

    def _compute_transfer_count(self):
        Transfer = self.env['hr.employee.transfer']
        for employee in self:
            if not employee.id:
                employee.transfer_count = 0
                continue
            employee.transfer_count = Transfer.search_count(employee._transfer_domain())

    def action_open_transfers(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('kx_employee_reassignment.action_employee_transfer')
        action['domain'] = self._transfer_domain()
        action['context'] = {'default_employee_id': self.id, 'search_default_group_state': 0}
        return action

    def action_new_transfer(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('New Transfer'),
            'res_model': 'hr.employee.transfer',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'current',
            'context': {'default_employee_id': self.id},
        }

    def action_open_transfer_link(self):
        """Open the other record of a transferred person (may live in another company)."""
        self.ensure_one()
        target = self.env.context.get('transfer_side') == 'from' and self.transferred_from_id or self.transferred_to_id
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'res_id': target.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
            'context': {'active_test': False},
        }
