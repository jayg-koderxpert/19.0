from odoo import fields, models


class EquipmentRequestRefuseWizard(models.TransientModel):
    _name = 'equipment.request.refuse.wizard'
    _description = 'Refuse an Equipment Request'

    request_id = fields.Many2one('equipment.request', string='Request', required=True,
                                 ondelete='cascade')
    reason = fields.Text(string='Reason', required=True)

    def action_refuse(self):
        self.ensure_one()
        self.request_id._refuse(self.reason)
        return {'type': 'ir.actions.act_window_close'}
