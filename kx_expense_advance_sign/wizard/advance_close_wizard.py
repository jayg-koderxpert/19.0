from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare
from odoo.tools.misc import format_amount

APPROVER_GROUP = 'hr_expense.group_hr_expense_user'
ACCOUNTANT_GROUP = 'account.group_account_user'


class HrExpenseAdvanceClose(models.TransientModel):
    """Closing an advance that still has money on it: say how it comes back."""
    _name = 'hr.expense.advance.close'
    _description = 'Close an Advance with an Unspent Balance'

    advance_id = fields.Many2one(
        'hr.expense.advance', string='Advance', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='advance_id.company_id')
    currency_id = fields.Many2one(related='advance_id.currency_id')
    amount_remaining = fields.Monetary(
        related='advance_id.amount_remaining', string='Unspent', currency_field='currency_id')
    handling = fields.Selection(
        selection=[
            ('returned', 'Returned in Cash or Bank'),
            ('salary', 'Recovered from Salary'),
        ],
        string='How It Comes Back', required=True, default='returned')
    journal_id = fields.Many2one(
        'account.journal', string='Received In',
        domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', company_id)]",
        help="Bank or cash journal the employee paid the balance back into.")
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today)
    note = fields.Char(string='Note')

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        advance = self.env['hr.expense.advance'].browse(values.get('advance_id'))
        if advance and 'journal_id' in fields_list and not values.get('journal_id'):
            values['journal_id'] = advance.journal_id.id
        return values

    def action_confirm(self):
        self.ensure_one()
        advance = self.advance_id
        user = self.env.user
        if not (user.has_group(APPROVER_GROUP) or user.has_group(ACCOUNTANT_GROUP)):
            raise UserError(self.env._("Only an expense approver or an accountant can close an advance."))
        if advance.state != 'paid':
            raise UserError(self.env._("Only a paid advance can be closed."))
        remaining = advance.amount_remaining
        if float_compare(remaining, 0.0, precision_rounding=advance.currency_id.rounding) <= 0:
            return advance.action_mark_settled()

        values = {'balance_handling': self.handling, 'balance_amount': remaining}
        if self.handling == 'returned':
            values['balance_move_id'] = self._post_return_entry(remaining).id
        # the handling fields are kept by the workflow only, hence elevated
        advance.sudo().write(values)
        if self.handling == 'returned':
            advance.message_post(body=self.env._(
                "%(amount)s returned by the employee (entry %(move)s).",
                amount=format_amount(self.env, remaining, advance.currency_id),
                move=advance.sudo().balance_move_id.name))
        else:
            self._ask_payroll(advance, remaining)
        return advance.action_mark_settled()

    def _post_return_entry(self, remaining):
        advance = self.advance_id
        if not self.env.user.has_group(ACCOUNTANT_GROUP):
            raise UserError(self.env._(
                "Booking money returned to the bank needs accounting rights. Ask "
                "an accountant to close this advance, or choose Recovered from "
                "Salary."))
        journal = self.journal_id
        if not journal or journal.type not in ('bank', 'cash'):
            raise UserError(self.env._("Choose the bank or cash journal the balance was paid back into."))
        if not journal.default_account_id:
            raise UserError(self.env._("%(journal)s has no default account.", journal=journal.display_name))
        if not advance.account_id or not advance.partner_id:
            raise UserError(self.env._(
                "%(name)s has no holding account or no employee address on its "
                "Accounting tab.", name=advance.display_name))
        company = advance.company_id
        amount = advance.currency_id._convert(remaining, company.currency_id, company, self.date)
        label = self.env._("Unspent balance of %(name)s returned", name=advance.name)
        move = self.env['account.move'].create({
            'move_type': 'entry',
            'journal_id': journal.id,
            'company_id': company.id,
            'date': self.date,
            'ref': label,
            'narration': self.note,
            'expense_advance_id': advance.id,
            'advance_entry_type': 'return',
            'line_ids': [
                (0, 0, {
                    'name': label,
                    'account_id': journal.default_account_id.id,
                    'partner_id': advance.partner_id.id,
                    'debit': amount,
                    'credit': 0.0,
                }),
                (0, 0, {
                    'name': label,
                    'account_id': advance.account_id.id,
                    'partner_id': advance.partner_id.id,
                    'debit': 0.0,
                    'credit': amount,
                }),
            ],
        })
        # posted before the advance changes state: if this raises, it stays Paid
        move.action_post()
        advance._reconcile_holding_account(move)
        return move

    def _ask_payroll(self, advance, remaining):
        policy = advance._advance_policy()
        amount = format_amount(self.env, remaining, advance.currency_id)
        if policy.payroll_user_id:
            advance.sudo().activity_schedule(
                'kx_expense_advance_sign.mail_activity_advance_salary',
                user_id=policy.payroll_user_id.id,
                summary=self.env._("Recover %(amount)s from %(employee)s's salary",
                                   amount=amount, employee=advance.employee_id.name),
                note=self.note or '',
            )
        advance.message_post(body=self.env._(
            "Closed with %(amount)s to be recovered from the employee's salary. "
            "The holding account keeps that balance until payroll clears it.%(who)s",
            amount=amount,
            who=self.env._(" %(user)s has a to-do for it.", user=policy.payroll_user_id.name)
            if policy.payroll_user_id else ''))
