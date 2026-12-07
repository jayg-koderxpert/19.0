from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare, float_is_zero
from odoo.tools.misc import format_amount


def _accounting_env(records):
    """Run with the caller's own rights when they have accounting rights.

    Core posts and reverses expense entries elevated (the expense wizard only
    checks that the caller may create entries). The clearing entry follows that
    posting, so it is booked with the caller's rights whenever they have them,
    and only falls back to core's elevation for flows core itself elevates.
    """
    plain = records.sudo(False)
    if plain.env['account.move'].has_access('create'):
        return plain
    return records.sudo()


class HrExpense(models.Model):
    _inherit = 'hr.expense'

    advance_clearing_move_id = fields.Many2one(
        'account.move',
        string='Advance Clearing Entry',
        readonly=True,
        copy=False,
        index='btree_not_null',
        help="The entry that set this expense against the advance instead of "
             "reimbursing it.",
    )

    @api.constrains('advance_id', 'payment_mode')
    def _check_advance_paid_by_employee(self):
        for expense in self:
            if expense.advance_id and expense.payment_mode == 'company_account':
                raise ValidationError(self.env._(
                    "\"%(expense)s\" was paid by the company, so it cannot be "
                    "set against %(advance)s - the employee did not spend the "
                    "advance on it.",
                    expense=expense.name, advance=expense.advance_id.display_name))

    # ------------------------------------------------------------------
    # Clearing an expense against its advance
    # ------------------------------------------------------------------
    def _clear_against_advances(self):
        Policy = self.env['hr.expense.advance.policy']
        for expense in self:
            if (expense.advance_clearing_move_id or not expense.advance_id
                    or expense.payment_mode != 'own_account'):
                continue
            receipt = expense.account_move_id
            if receipt.state != 'posted':
                continue
            policy = Policy._for_company(expense.company_id)
            if not policy.clear_expenses or not policy.clearing_journal_id:
                continue
            advance = expense.advance_id.sudo()
            if not advance.account_id:
                continue
            currency = expense.company_id.currency_id
            payable = receipt.line_ids.filtered(
                lambda line: line.display_type == 'payment_term' and not line.reconciled)
            if not payable:
                continue
            owed = -sum(payable.mapped('amount_residual'))
            # what core posted for this expense, in company currency
            amount = min(expense.total_amount, owed)
            if float_compare(amount, 0.0, precision_rounding=currency.rounding) <= 0:
                continue
            payable_account = payable[0].account_id
            label = self.env._("%(expense)s set against %(advance)s",
                               expense=expense.name, advance=advance.name)
            clearing = self.env['account.move'].create({
                'move_type': 'entry',
                'journal_id': policy.clearing_journal_id.id,
                'company_id': expense.company_id.id,
                'date': receipt.date,
                'ref': label,
                'expense_advance_id': advance.id,
                'advance_entry_type': 'clearing',
                'advance_cleared_expense_id': expense.id,
                'line_ids': [
                    (0, 0, {
                        'name': label,
                        'account_id': payable_account.id,
                        'partner_id': payable[0].partner_id.id,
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
            clearing.action_post()
            (clearing.line_ids.filtered(lambda line: line.account_id == payable_account) | payable).reconcile()
            advance.with_env(self.env)._reconcile_holding_account(clearing)
            expense.advance_clearing_move_id = clearing
            advance.message_post(body=self.env._(
                "%(amount)s of expense \"%(expense)s\" set against this advance "
                "(entry %(move)s); it will not be reimbursed again.",
                amount=format_amount(self.env, amount, currency),
                expense=expense.name, move=clearing.name))

    def _undo_advance_clearing(self):
        """Take a clearing back before the expense's own entry is reset or reversed."""
        for expense in self:
            clearing = expense.advance_clearing_move_id
            if not clearing:
                continue
            if clearing.state == 'posted':
                clearing.line_ids.remove_move_reconcile()
                clearing.with_context(advance_entry_undo=True)._reverse_moves([{
                    'date': fields.Date.context_today(expense),
                    'ref': self.env._("Undo: %(ref)s", ref=clearing.ref or clearing.name),
                    'expense_advance_id': clearing.expense_advance_id.id,
                    'advance_entry_type': 'clearing',
                    'advance_cleared_expense_id': expense.id,
                }], cancel=True)
            expense.advance_clearing_move_id = False
            clearing.expense_advance_id.message_post(body=self.env._(
                "The entry of expense \"%(expense)s\" was reset or reversed, so "
                "its clearing %(move)s was reversed too and the amount is owed "
                "to the advance again.",
                expense=expense.name, move=clearing.name))


class HrExpenseAdvanceAccounting(models.Model):
    _inherit = 'hr.expense.advance'

    def _reconcile_holding_account(self, move):
        """Match a clearing or return line with the payment on the holding account.

        Only when the holding account is reconcilable; otherwise the balance
        alone tells the story.
        """
        self.ensure_one()
        account = self.account_id
        if not account.reconcile or not self.move_id:
            return
        lines = (move.line_ids | self.move_id.line_ids).filtered(
            lambda line: line.account_id == account and not line.reconciled)
        if len(lines) > 1 and not float_is_zero(
                sum(lines.mapped('debit')), precision_rounding=self.company_id.currency_id.rounding):
            lines.reconcile()


class AccountMove(models.Model):
    _inherit = 'account.move'

    expense_advance_id = fields.Many2one(
        'hr.expense.advance',
        string='Expense Advance',
        readonly=True,
        copy=False,
        index='btree_not_null',
        ondelete='restrict',
    )
    advance_entry_type = fields.Selection(
        selection=[
            ('clearing', 'Expense Clearing'),
            ('return', 'Unspent Balance Return'),
        ],
        string='Advance Entry',
        readonly=True,
        copy=False,
    )
    advance_cleared_expense_id = fields.Many2one(
        'hr.expense', string='Cleared Expense', readonly=True, copy=False,
        index='btree_not_null')

    def _post(self, soft=True):
        posted = super()._post(soft=soft)
        expenses = posted.sudo().expense_ids.filtered(
            lambda expense: expense.advance_id and expense.payment_mode == 'own_account'
            and not expense.advance_clearing_move_id)
        if expenses:
            _accounting_env(expenses)._clear_against_advances()
        return posted

    def _check_clearing_left_alone(self):
        if self.env.context.get('advance_entry_undo'):
            return
        clearing = self.filtered(
            lambda move: move.advance_entry_type == 'clearing'
            and move.state == 'posted' and not move.reversed_entry_id)
        if clearing:
            raise ValidationError(self.env._(
                "%(move)s sets an expense against an advance. Reset or reverse "
                "the expense's own journal entry instead - its clearing follows "
                "automatically.", move=clearing[0].name))

    def _undo_advance_clearings(self):
        expenses = self.sudo().expense_ids.filtered('advance_clearing_move_id')
        if expenses:
            _accounting_env(expenses)._undo_advance_clearing()

    def button_draft(self):
        self._check_clearing_left_alone()
        self._undo_advance_clearings()
        return super().button_draft()

    def _reverse_moves(self, default_values_list=None, cancel=False):
        self._check_clearing_left_alone()
        self._undo_advance_clearings()
        return super()._reverse_moves(default_values_list=default_values_list, cancel=cancel)
