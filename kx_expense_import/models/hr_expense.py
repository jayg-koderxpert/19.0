from odoo import fields, models


class HrExpense(models.Model):
    _inherit = 'hr.expense'

    import_batch_id = fields.Many2one(
        'hr.expense.import.batch', string="Import Batch",
        readonly=True, copy=False, index='btree_not_null', ondelete='set null',
        help="The spreadsheet import that created this expense.")
