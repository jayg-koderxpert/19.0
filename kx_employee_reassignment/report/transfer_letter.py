from odoo import api, models
from odoo.exceptions import UserError


class TransferLetterReport(models.AbstractModel):
    _name = 'report.kx_employee_reassignment.transfer_letter'
    _description = 'Transfer Letter'

    @api.model
    def _get_report_values(self, docids, data=None):
        transfers = self.env['hr.employee.transfer'].browse(docids)
        if any(t.state not in ('approved', 'done') for t in transfers):
            raise UserError(self.env._("The transfer letter is available once the transfer is approved."))
        return {
            'doc_ids': docids,
            'doc_model': 'hr.employee.transfer',
            'docs': transfers,
        }
