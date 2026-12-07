from odoo import api, fields, models


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'
    # Lets IT find a unit by its serial number in the handover dialog.
    _rec_names_search = ['name', 'serial_no']

    assigned_request_id = fields.Many2one(
        'equipment.request', string='Assigned Through', readonly=True, copy=False,
        index='btree_not_null',
        help='The equipment request on which this unit was last handed over.')
    repair_expense_ids = fields.One2many(
        'hr.expense', 'equipment_id', string='Repair Expenses')
    repair_expense_count = fields.Integer(
        string='Repair Expenses Count', compute='_compute_repair_expenses')
    repair_expense_total = fields.Monetary(
        string='Repair Costs', compute='_compute_repair_expenses',
        currency_field='repair_currency_id',
        help='Total of the repair expenses you can see that were logged on '
             'maintenance requests of this unit.')
    repair_currency_id = fields.Many2one(
        'res.currency', compute='_compute_repair_expenses')

    @api.depends_context('uid')
    @api.depends('repair_expense_ids.total_amount')
    def _compute_repair_expenses(self):
        # Runs with the reader's rights: expense rules decide what is counted.
        data = {
            equipment: (count, total)
            for equipment, count, total in self.env['hr.expense']._read_group(
                [('equipment_id', 'in', self.ids)], ['equipment_id'],
                ['__count', 'total_amount:sum'])
        }
        for equipment in self:
            count, total = data.get(equipment, (0, 0.0))
            equipment.repair_expense_count = count
            equipment.repair_expense_total = total
            equipment.repair_currency_id = (equipment.company_id or self.env.company).currency_id

    def action_view_repair_expenses(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('hr_expense.hr_expense_actions_all')
        action['domain'] = [('equipment_id', '=', self.id)]
        action['context'] = {'create': False}
        return action
