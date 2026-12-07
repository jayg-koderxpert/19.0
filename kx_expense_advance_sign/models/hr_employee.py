from odoo import fields, models
from odoo.exceptions import UserError


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    # The exemption is kept on the company's advance policy, so an expense
    # manager (who cannot edit employees in 19.0) manages it there; HR officers
    # see and flip the same value here.
    several_open_advances = fields.Boolean(
        string='May Hold Several Open Advances',
        compute='_compute_several_open_advances',
        inverse='_inverse_several_open_advances',
        groups='hr.group_hr_user',
        help="Exempts this employee from the one-open-advance rule of the "
             "company's advance policy.",
    )

    def _compute_several_open_advances(self):
        policies = self.env['hr.expense.advance.policy'].sudo().search(
            [('company_id', 'in', self.company_id.ids)])
        exempt = set(policies.exempt_employee_ids.ids)
        for employee in self:
            employee.several_open_advances = employee.id in exempt

    def _inverse_several_open_advances(self):
        Policy = self.env['hr.expense.advance.policy']
        for employee in self:
            policy = Policy._for_company(employee.company_id)
            if not policy:
                if not employee.several_open_advances:
                    continue
                raise UserError(self.env._(
                    "%(company)s has no advance policy yet. Create it under "
                    "Expenses > Configuration > Advance Policy first.",
                    company=employee.company_id.name))
            # elevated: an HR officer may not edit the expense policy, but may
            # change this one employee's membership of its exemption list
            command = 4 if employee.several_open_advances else 3
            policy.write({'exempt_employee_ids': [(command, employee.id)]})
