from odoo import api, fields, models


class EquipmentRequestLineOutcomeWizard(models.TransientModel):
    _name = 'equipment.request.line.outcome.wizard'
    _description = 'Record the Outcome of a Requested Item'

    line_id = fields.Many2one('equipment.request.line', string='Item', required=True,
                              ondelete='cascade')
    outcome = fields.Selection(
        [('provided', 'Provided'), ('not_provided', 'Not Provided')],
        string='Outcome', required=True, readonly=True)
    kind = fields.Selection(related='line_id.kind')
    issued_qty = fields.Float(related='line_id.issued_qty')
    note = fields.Text(string='Note')

    @api.depends('line_id', 'outcome')
    def _compute_display_name(self):
        for wizard in self:
            wizard.display_name = wizard.line_id.display_name

    def action_confirm(self):
        self.ensure_one()
        self.line_id._record_outcome(self.outcome, self.note)
        return {'type': 'ir.actions.act_window_close'}
