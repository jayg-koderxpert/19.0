from odoo import _, api, fields, models


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'

    expense_ids = fields.One2many(
        'hr.expense', 'maintenance_request_id', string='Repair Expenses')
    expense_count = fields.Integer(
        string='Repair Expenses Count', compute='_compute_expense_totals')
    expense_total = fields.Monetary(
        string='Repair Costs', compute='_compute_expense_totals',
        currency_field='expense_currency_id')
    expense_currency_id = fields.Many2one(
        'res.currency', compute='_compute_expense_totals')

    @api.depends_context('uid')
    @api.depends('expense_ids.total_amount')
    def _compute_expense_totals(self):
        # Runs with the reader's rights: expense rules decide what is counted.
        data = {
            request: (count, total)
            for request, count, total in self.env['hr.expense']._read_group(
                [('maintenance_request_id', 'in', self.ids)], ['maintenance_request_id'],
                ['__count', 'total_amount:sum'])
        }
        for request in self:
            count, total = data.get(request, (0, 0.0))
            request.expense_count = count
            request.expense_total = total
            request.expense_currency_id = request.company_id.currency_id or self.env.company.currency_id

    def action_log_repair_expense(self):
        """Open a new expense pre-filled from this request. Nothing is saved
        here: the employee attaches the receipt and core expense approval
        takes over."""
        self.ensure_one()
        subject = self.name
        if self.equipment_id:
            subject = _('Repair of %(equipment)s: %(subject)s',
                        equipment=self.equipment_id.display_name, subject=self.name)
        context = {
            'default_name': subject,
            'default_maintenance_request_id': self.id,
            'default_description': _('Logged from maintenance request "%s".', self.name),
            'default_payment_mode': 'own_account',
        }
        if self.employee_id:
            context['default_employee_id'] = self.employee_id.id
        if self.company_id:
            context['default_company_id'] = self.company_id.id
        return {
            'name': _('Log Repair Expense'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.expense',
            'view_mode': 'form',
            'views': [(self.env.ref('hr_expense.hr_expense_view_form').id, 'form')],
            'target': 'current',
            'context': context,
        }

    def action_view_expenses(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('hr_expense.hr_expense_actions_all')
        action['domain'] = [('maintenance_request_id', '=', self.id)]
        action['context'] = {'create': False}
        return action
