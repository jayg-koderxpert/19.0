from odoo import fields, models


class HrEmployeeTransferRefusal(models.TransientModel):
    _name = 'hr.employee.transfer.refusal'
    _description = 'Refuse an Employee Transfer'

    transfer_id = fields.Many2one('hr.employee.transfer', 'Transfer', required=True, ondelete='cascade')
    reason = fields.Text('Reason for Refusal', required=True)

    def action_confirm(self):
        self.ensure_one()
        self.transfer_id._refuse(self.reason)
        return {'type': 'ir.actions.act_window_close'}
