from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import format_amount


class HrExpenseAdvanceAllocation(models.Model):
    """One decision, several advances: a trade fair team, a site crew."""
    _name = 'hr.expense.advance.allocation'
    _inherit = ['mail.thread']
    _description = 'Expense Advance Allocation'
    _order = 'date desc, id desc'

    name = fields.Char(string='Reference', default='/', readonly=True, copy=False, index=True)
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today)
    purpose = fields.Char(string='Purpose', required=True, tracking=True)
    user_id = fields.Many2one(
        'res.users', string='Allocated By', default=lambda self: self.env.user, readonly=True)
    company_id = fields.Many2one(
        'res.company', string='Company', required=True, index=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        'res.currency', string='Currency', required=True,
        default=lambda self: self.env.company.currency_id)
    settle_by_date = fields.Date(
        string='Settle By',
        help="Given to every advance created. Leave empty to have it proposed "
             "from the policy when each advance is paid.")
    approve_immediately = fields.Boolean(
        string='Approve Immediately',
        help="Approve each advance as it is created, where you are allowed to "
             "approve it. The others wait in To Approve.")
    department_id = fields.Many2one(
        'hr.department', string='Department',
        help="Used by Add Department to fill a line for each of its employees.")
    default_amount = fields.Monetary(
        string='Amount per Employee', currency_field='currency_id',
        help="Amount Add Department puts on each new line.")
    line_ids = fields.One2many(
        'hr.expense.advance.allocation.line', 'allocation_id', string='Employees', copy=True)
    advance_ids = fields.One2many(
        'hr.expense.advance', 'allocation_id', string='Advances', readonly=True)
    advance_count = fields.Integer(string='Number of Advances', compute='_compute_advance_count')
    amount_total = fields.Monetary(
        string='Total', currency_field='currency_id', compute='_compute_amount_total', store=True)
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('confirmed', 'Confirmed'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status', default='draft', required=True, readonly=True, copy=False,
        tracking=True, index=True,
    )

    @api.depends('name', 'purpose')
    def _compute_display_name(self):
        for allocation in self:
            if allocation.name and allocation.name != '/':
                allocation.display_name = allocation.name
            else:
                allocation.display_name = self.env._(
                    "Draft allocation: %(purpose)s", purpose=allocation.purpose or '')

    @api.depends('line_ids.amount')
    def _compute_amount_total(self):
        for allocation in self:
            allocation.amount_total = sum(allocation.line_ids.mapped('amount'))

    @api.depends('advance_ids')
    def _compute_advance_count(self):
        for allocation in self:
            allocation.advance_count = len(allocation.advance_ids)

    def write(self, vals):
        if set(vals) - {'state', 'name', 'message_follower_ids', 'message_ids', 'activity_ids'}:
            if self.filtered(lambda allocation: allocation.state != 'draft'):
                raise UserError(self.env._(
                    "A confirmed or cancelled allocation can no longer be changed."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_drafts(self):
        if self.filtered(lambda allocation: allocation.state != 'draft'):
            raise UserError(self.env._(
                "Only a draft allocation can be deleted. Cancel a confirmed one instead."))

    def action_add_department(self):
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(self.env._("Employees can only be added to a draft allocation."))
        if not self.department_id:
            raise UserError(self.env._("Choose the department to add first."))
        present = self.line_ids.employee_id
        employees = self.env['hr.employee'].search([
            ('department_id', 'child_of', self.department_id.id),
            ('company_id', '=', self.company_id.id),
            ('id', 'not in', present.ids),
        ])
        self.write({'line_ids': [Command.create({
            'employee_id': employee.id,
            'description': self.purpose,
            'amount': self.default_amount,
        }) for employee in employees]})
        return True

    def action_confirm(self):
        self.ensure_one()
        if not self.env.user.has_group('hr_expense.group_hr_expense_user'):
            raise UserError(self.env._("Only expense approvers can allocate advances."))
        if self.state != 'draft':
            raise UserError(self.env._("%(name)s has already been confirmed or cancelled.",
                                       name=self.display_name))
        if not self.line_ids:
            raise UserError(self.env._("Add at least one employee before confirming."))
        if self.name in (False, '/'):
            name = self.env['ir.sequence'].next_by_code('hr.expense.advance.allocation') or '/'
        else:
            name = self.name
        Advance = self.env['hr.expense.advance']
        created = Advance
        for line in self.line_ids:
            reason = self.purpose if not line.note else '%s - %s' % (self.purpose, line.note)
            advance = Advance.create({
                'employee_id': line.employee_id.id,
                'company_id': self.company_id.id,
                'currency_id': self.currency_id.id,
                'reason': reason,
                'settle_by_date': self.settle_by_date,
                'allocation_id': self.id,
                'line_ids': [Command.create({
                    'description': line.description,
                    'product_id': line.product_id.id,
                    'quantity': 1.0,
                    'price_unit': line.amount,
                })],
            })
            advance.action_submit()
            created |= advance
        self.write({'state': 'confirmed', 'name': name})
        approved = Advance
        if self.approve_immediately:
            for advance in created:
                if not advance._decision_block_reason():
                    advance.action_approve()
                    approved |= advance
        self.message_post(body=self.env._(
            "%(count)s advance(s) created for %(amount)s, %(approved)s approved now.",
            count=len(created),
            amount=format_amount(self.env, self.amount_total, self.currency_id),
            approved=len(approved)))
        return True

    def action_cancel(self):
        self.ensure_one()
        if self.state == 'cancelled':
            return True
        paid = self.advance_ids.filtered(lambda advance: advance.state in ('paid', 'settled'))
        if paid:
            raise UserError(self.env._(
                "%(name)s cannot be cancelled: %(advances)s already paid out.",
                name=self.display_name, advances=', '.join(paid.mapped('name'))))
        reason = self.env._("Allocation %(name)s was cancelled.", name=self.name)
        for advance in self.advance_ids.filtered(lambda advance: advance.state in ('submitted', 'approved')):
            advance.refuse(reason)
        self.write({'state': 'cancelled'})
        return True

    def action_open_advances(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Advances of %(name)s", name=self.name),
            'res_model': 'hr.expense.advance',
            'view_mode': 'list,form',
            'domain': [('allocation_id', '=', self.id)],
            'context': {'create': False},
        }


class HrExpenseAdvanceAllocationLine(models.Model):
    _name = 'hr.expense.advance.allocation.line'
    _description = 'Expense Advance Allocation Line'
    _order = 'allocation_id, sequence, id'

    allocation_id = fields.Many2one(
        'hr.expense.advance.allocation', string='Allocation', required=True,
        ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    description = fields.Char(string='Description', required=True)
    product_id = fields.Many2one(
        'product.product', string='Category', domain="[('can_be_expensed', '=', True)]")
    amount = fields.Monetary(string='Amount', currency_field='currency_id', required=True)
    note = fields.Char(string='Note')
    currency_id = fields.Many2one(related='allocation_id.currency_id', store=True)
    company_id = fields.Many2one(related='allocation_id.company_id', store=True)

    _employee_once = models.Constraint(
        'UNIQUE(allocation_id, employee_id)',
        'An employee appears only once in an allocation.',
    )

    @api.constrains('amount')
    def _check_amount(self):
        for line in self:
            if line.amount <= 0:
                raise ValidationError(self.env._(
                    "The amount for %(employee)s must be above zero.",
                    employee=line.employee_id.name))

    @api.constrains('employee_id', 'company_id')
    def _check_employee_company(self):
        for line in self:
            employee_company = line.employee_id.sudo().company_id
            if employee_company and employee_company != line.company_id:
                raise ValidationError(self.env._(
                    "%(employee)s works for %(company)s, not for the company of "
                    "this allocation.",
                    employee=line.employee_id.name, company=employee_company.name))

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id and not self.description:
            self.description = self.allocation_id.purpose
