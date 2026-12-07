from collections import defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang

# Expense states after which an expense has left the approval flow.
CLOSED_EXPENSE_STATES = {'posted', 'in_payment', 'paid', 'refused'}


class HrExpenseImportBatch(models.Model):
    """The set of expenses created from one spreadsheet (or one Group value).

    Odoo 19 has no expense reports any more; a batch is how an imported set
    stays findable as a set. It only groups: approval, posting and payment
    stay on each expense, with core.
    """
    _name = 'hr.expense.import.batch'
    _description = "Expense Import Batch"
    _inherit = ['mail.thread']
    _order = 'imported_on desc, id desc'
    _mail_post_access = 'read'
    _check_company_auto = True

    name = fields.Char(string="Title", required=True, tracking=True)
    company_id = fields.Many2one(
        'res.company', string="Company", required=True, readonly=True,
        default=lambda self: self.env.company, index=True)
    company_currency_id = fields.Many2one(related='company_id.currency_id', string="Company Currency")
    user_id = fields.Many2one(
        'res.users', string="Imported By", required=True, readonly=True,
        default=lambda self: self.env.user, index=True)
    imported_on = fields.Datetime(
        string="Imported On", required=True, readonly=True, default=fields.Datetime.now)
    file_name = fields.Char(string="File", readonly=True)
    file_checksum = fields.Char(
        string="File Fingerprint", readonly=True, index=True, copy=False,
        help="SHA-256 of the uploaded file, used to recognise the same file imported again. "
             "The file itself is not kept.")
    expense_ids = fields.One2many('hr.expense', 'import_batch_id', string="Expenses", readonly=True)
    expense_count = fields.Integer(string="Number of Expenses", compute='_compute_expense_figures')
    employee_count = fields.Integer(string="Employees", compute='_compute_expense_figures')
    total_amount = fields.Monetary(
        string="Total", currency_field='company_currency_id',
        compute='_compute_total_amount', store=True,
        help="Sum of the expenses' totals in the company currency.")
    currency_totals = fields.Char(
        string="Totals by Currency", compute='_compute_expense_figures',
        help="Total of the expenses in each currency they were entered in.")
    state = fields.Selection(
        [('draft', "Draft"), ('in_progress', "In Progress"), ('done', "Done")],
        string="Status", compute='_compute_state', store=True, index=True, tracking=True,
        help="Draft while every expense is still a draft, In Progress once one has been "
             "submitted, Done when every expense is posted, paid or refused.")
    can_undo = fields.Boolean(compute='_compute_can_undo')
    can_edit = fields.Boolean(compute='_compute_can_edit')

    @api.depends('expense_ids.total_amount')
    def _compute_total_amount(self):
        for batch in self:
            batch.total_amount = sum(batch.expense_ids.mapped('total_amount'))

    @api.depends('expense_ids.state')
    def _compute_state(self):
        for batch in self:
            states = set(batch.expense_ids.mapped('state'))
            if not states or states == {'draft'}:
                batch.state = 'draft'
            elif states <= CLOSED_EXPENSE_STATES:
                batch.state = 'done'
            else:
                batch.state = 'in_progress'

    @api.depends('expense_ids.total_amount_currency', 'expense_ids.currency_id', 'expense_ids.employee_id')
    def _compute_expense_figures(self):
        for batch in self:
            expenses = batch.expense_ids
            batch.expense_count = len(expenses)
            batch.employee_count = len(expenses.employee_id)
            per_currency = defaultdict(float)
            for expense in expenses:
                per_currency[expense.currency_id] += expense.total_amount_currency
            batch.currency_totals = " · ".join(
                formatLang(self.env, amount, currency_obj=currency)
                for currency, amount in sorted(per_currency.items(), key=lambda item: item[0].name)
            )

    @api.depends_context('uid')
    @api.depends('user_id', 'expense_ids.state')
    def _compute_can_undo(self):
        is_admin = self.env.user.has_group('hr_expense.group_hr_expense_manager')
        for batch in self:
            batch.can_undo = (
                (is_admin or batch.user_id == self.env.user)
                and all(state == 'draft' for state in batch.expense_ids.mapped('state'))
            )

    @api.depends_context('uid')
    @api.depends('user_id')
    def _compute_can_edit(self):
        is_admin = self.env.user.has_group('hr_expense.group_hr_expense_manager')
        for batch in self:
            batch.can_edit = is_admin or batch.user_id == self.env.user

    @api.ondelete(at_uninstall=False)
    def _unlink_only_when_empty(self):
        if self.expense_ids and not self.env.context.get('expense_import_undo'):
            raise UserError(_(
                "An import batch that still holds expenses can only be removed with "
                "Undo Import, which deletes its expenses too."))

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def action_open_expenses(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('hr_expense.hr_expense_actions_my_all')
        action.update({
            'name': self.name,
            'domain': [('import_batch_id', '=', self.id)],
            'context': {'default_import_batch_id': False, 'create': False},
            'views': [(self.env.ref('hr_expense.view_my_expenses_tree').id, 'list'), (False, 'form')],
            'view_mode': 'list,form',
        })
        action.pop('path', None)
        return action

    def action_submit_expenses(self):
        """Submit the batch's draft expenses through core, as the current user."""
        drafts = self.expense_ids.filtered(lambda expense: expense.state == 'draft')
        if not drafts:
            raise UserError(_("There is no draft expense left to submit in this batch."))
        drafts.action_submit()
        return True

    def action_undo_import(self):
        """Delete the batch and its expenses while all of them are still draft."""
        is_admin = self.env.user.has_group('hr_expense.group_hr_expense_manager')
        for batch in self:
            if not is_admin and batch.user_id != self.env.user:
                raise UserError(_(
                    "Only the person who imported %(batch)s or an expense administrator can undo it.",
                    batch=batch.name))
            moved_on = batch.expense_ids.filtered(lambda expense: expense.state != 'draft')
            if moved_on:
                raise UserError(_(
                    "%(batch)s cannot be undone: these expenses are no longer drafts:\n%(lines)s",
                    batch=batch.name,
                    lines="\n".join(
                        "- %s (%s, %s)" % (
                            expense.name, expense.employee_id.name,
                            dict(expense._fields['state']._description_selection(self.env))[expense.state])
                        for expense in moved_on),
                ))
        # Deleted as the current user: core's expense rules still apply.
        self.expense_ids.unlink()
        self.with_context(expense_import_undo=True).unlink()
        action = self.env['ir.actions.act_window']._for_xml_id('kx_expense_import.hr_expense_import_batch_action')
        action['target'] = 'main'
        return action
