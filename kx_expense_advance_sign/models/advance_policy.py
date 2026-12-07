from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class HrExpenseAdvancePolicy(models.Model):
    """How advances are controlled in one company.

    A record rather than a Settings page: Settings needs the system right in
    19.0, and the people who own this policy are expense managers.
    """
    _name = 'hr.expense.advance.policy'
    # expense managers maintain the exemption list without HR rights; core's
    # mixin lets them relate employees they can see only publicly
    _inherit = ['hr.mixin']
    _description = 'Expense Advance Policy'
    _rec_name = 'company_id'

    company_id = fields.Many2one(
        'res.company', string='Company', required=True, index=True,
        default=lambda self: self.env.company, ondelete='cascade',
    )
    settle_days = fields.Integer(
        string='Days to Account for an Advance', default=30,
        help="When an advance is paid, its settle-by date is proposed this "
             "many days after the payment date.",
    )
    reminder_interval = fields.Integer(
        string='Remind Every (Days)', default=7,
        help="How often an overdue advance is chased again.",
    )
    remind_approver = fields.Boolean(
        string='Remind the Approver Too', default=True,
        help="Overdue reminders also give the person who approved the advance "
             "a to-do.",
    )
    single_open_advance = fields.Boolean(
        string='One Open Advance per Employee', default=True,
        help="An employee cannot submit a new advance while another one is "
             "submitted, approved or paid and not yet settled.",
    )
    exempt_employee_ids = fields.Many2many(
        'hr.employee', 'hr_expense_advance_policy_exempt_rel',
        'policy_id', 'employee_id',
        string='May Hold Several Open Advances',
        domain="[('company_id', 'in', [company_id, False])]",
        help="Employees the one-open-advance rule does not apply to.",
    )
    require_signature_before_payment = fields.Boolean(
        string='Signed Acknowledgement Before Payment', default=False,
        help="Paying an advance is refused until the employee has signed the "
             "acknowledgement.",
    )
    acknowledgement_template_id = fields.Many2one(
        'sign.template', string='Acknowledgement Template',
        default=lambda self: self.env.ref(
            'kx_expense_advance_sign.advance_acknowledgement_template',
            raise_if_not_found=False),
        help="The Sign template sent to the employee. It must have the "
             "Employee role and may have the Finance role.",
    )
    acknowledgement_template_name = fields.Char(
        string='Acknowledgement Document', compute='_compute_template_name',
        compute_sudo=True,
    )
    print_saved_signatures = fields.Boolean(
        string='Print Saved Signatures', default=False,
        help="The advance PDF shows the saved Sign signature of whoever "
             "submitted, approved and paid it. Off by default: a picture of a "
             "signature on a page nobody signed proves little.",
    )
    clear_expenses = fields.Boolean(
        string='Clear Expenses Against the Advance', default=True,
        help="When an employee-paid expense that settles an advance is "
             "posted, a second entry moves the amount from what the company "
             "owes the employee to the advance's holding account, so the "
             "employee is not reimbursed twice.",
    )
    clearing_journal_id = fields.Many2one(
        'account.journal', string='Clearing Journal',
        domain="[('type', '=', 'general'), ('company_id', 'in', [company_id, False])]",
        help="Miscellaneous journal for clearing entries.",
    )
    accountant_user_id = fields.Many2one(
        'res.users', string='Responsible Accountant',
        domain="[('share', '=', False), ('company_ids', 'in', [company_id])]",
        help="Gets a to-do to pay each approved advance. Leave empty to work "
             "from the Advances to Pay list instead.",
    )
    payroll_user_id = fields.Many2one(
        'res.users', string='Payroll Responsible',
        domain="[('share', '=', False), ('company_ids', 'in', [company_id])]",
        help="Gets a to-do when an unspent balance is to be recovered from "
             "salary.",
    )

    _company_unique = models.Constraint(
        'UNIQUE(company_id)',
        'A company has one advance policy.',
    )

    @api.depends('acknowledgement_template_id')
    def _compute_template_name(self):
        for policy in self:
            policy.acknowledgement_template_name = policy.acknowledgement_template_id.name or False

    @api.constrains('settle_days', 'reminder_interval')
    def _check_days(self):
        for policy in self:
            if policy.settle_days < 1 or policy.reminder_interval < 1:
                raise ValidationError(self.env._(
                    "The days to account for an advance and the reminder "
                    "interval must both be at least one day."))

    @api.constrains('acknowledgement_template_id')
    def _check_template_roles(self):
        for policy in self.filtered('acknowledgement_template_id'):
            policy._acknowledgement_roles(policy.acknowledgement_template_id)

    @api.constrains('clear_expenses', 'clearing_journal_id', 'company_id')
    def _check_clearing_journal(self):
        for policy in self:
            journal = policy.clearing_journal_id
            if journal and journal.company_id and journal.company_id != policy.company_id:
                raise ValidationError(self.env._(
                    "The clearing journal belongs to another company."))

    @api.model
    def _acknowledgement_roles(self, template):
        """(employee role, finance role or empty) for a template, or raise."""
        employee_role = self.env.ref('kx_expense_advance_sign.sign_role_advance_employee')
        finance_role = self.env.ref('kx_expense_advance_sign.sign_role_advance_finance')
        roles = template.sudo().sign_item_ids.responsible_id
        if employee_role not in roles:
            raise UserError(self.env._(
                "The acknowledgement template \"%(template)s\" has no field "
                "for the \"%(role)s\" role. Give at least the signature field "
                "that role in the Sign app.",
                template=template.sudo().name, role=employee_role.name))
        others = roles - employee_role - finance_role
        if others:
            raise UserError(self.env._(
                "The acknowledgement template \"%(template)s\" has fields for "
                "%(roles)s. Only the \"%(employee)s\" and \"%(finance)s\" roles "
                "can be filled from an advance.",
                template=template.sudo().name,
                roles=', '.join(others.mapped('name')),
                employee=employee_role.name, finance=finance_role.name))
        return employee_role, roles & finance_role

    @api.model
    def _for_company(self, company):
        """The company's policy, read for internal decisions (empty if none)."""
        return self.sudo().search([('company_id', '=', company.id)], limit=1)
