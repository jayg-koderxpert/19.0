from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from .common import AdvanceControlCase


@tagged('post_install', '-at_install')
class TestAdvanceSettlement(AdvanceControlCase, TransactionCase):
    """The riskiest part: the ledger must never pay an employee twice."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_advance_world()
        cls.partner_worker = cls.emp_worker.work_contact_id

    def _payable_balance(self):
        """What the company owes the employee on the payable account, posted only."""
        lines = self.env['account.move.line'].search([
            ('partner_id', '=', self.partner_worker.id),
            ('account_id.account_type', '=', 'liability_payable'),
            ('parent_state', '=', 'posted'),
        ])
        return -sum(lines.mapped('balance'))

    def _live_clearings(self, advance):
        moves = self.env['account.move'].search([
            ('expense_advance_id', '=', advance.id),
            ('advance_entry_type', '=', 'clearing'),
            ('state', '=', 'posted'),
        ])
        reversed_ids = set(moves.mapped('reversed_entry_id').ids)
        return moves.filtered(lambda m: not m.reversed_entry_id and m.id not in reversed_ids)

    def _refuse_expense(self, expense, reason='Receipt is for a personal dinner'):
        wizard = self.env['hr.expense.refuse.wizard'].with_user(self.user_approver).with_context(
            active_ids=expense.ids).create({'reason': reason})
        wizard.action_refuse()

    # ------------------------------------------------------------------
    def test_posting_clears_and_nobody_is_paid_twice(self):
        advance = self._paid_advance(amount=600.0)
        self.assertAlmostEqual(self._account_balance(self.holding_account, self.partner_worker), 600.0)
        expense = self._expense(advance, 250.0)
        receipt = self._approve_and_post(expense)

        clearing = expense.advance_clearing_move_id
        self.assertTrue(clearing)
        self.assertEqual(clearing.state, 'posted')
        self.assertEqual(clearing.journal_id, self.misc_journal)
        self.assertEqual(clearing.expense_advance_id, advance)
        self.assertAlmostEqual(sum(clearing.line_ids.mapped('debit')), 250.0)
        payable_line = clearing.line_ids.filtered(lambda l: l.account_id.account_type == 'liability_payable')
        self.assertTrue(payable_line.reconciled)

        self.assertAlmostEqual(receipt.amount_residual, 0.0)
        self.assertEqual(receipt.payment_state, 'paid')
        self.assertEqual(expense.state, 'paid')
        self.assertAlmostEqual(self._payable_balance(), 0.0)
        self.assertAlmostEqual(self._account_balance(self.holding_account, self.partner_worker), 350.0)
        self.assertAlmostEqual(advance.amount_remaining, 350.0)
        # nothing is left to reimburse: the payment dialog refuses to open
        with self.assertRaises(UserError):
            self.env['account.payment.register'].with_user(self.user_accountant).with_context(
                active_model='account.move', active_ids=receipt.ids).create({})
        # the holding account is matched line by line, not only netted
        payment_line = advance.move_id.line_ids.filtered(lambda l: l.account_id == self.holding_account)
        self.assertAlmostEqual(payment_line.amount_residual, 350.0)
        self.assertEqual(advance.settlement_move_count, 1)
        # the smart button lists those entries in core's Journal Entries list, not the invoice list
        action = advance.action_open_settlement_moves()
        self.assertEqual(action['views'][0], (self.env.ref('account.view_move_tree').id, 'list'))
        self.assertEqual(self.env['account.move'].search(action['domain']), advance.settlement_move_ids)

    def test_reset_refuse_resubmit_never_pays_twice(self):
        advance = self._paid_advance(amount=600.0)
        expense = self._expense(advance, 250.0)
        receipt = self._approve_and_post(expense)
        first = expense.advance_clearing_move_id

        # 1. accountant resets the expense's entry: the clearing goes first
        receipt.with_user(self.user_accountant).button_draft()
        self.assertEqual(receipt.state, 'draft')
        self.assertFalse(expense.advance_clearing_move_id)
        self.assertTrue(first.reversal_move_ids)
        self.assertEqual(first.reversal_move_ids.state, 'posted')
        self.assertFalse(self._live_clearings(advance))
        self.assertAlmostEqual(self._account_balance(self.holding_account, self.partner_worker), 600.0)
        self.assertAlmostEqual(self._payable_balance(), 0.0)

        # 2. the expense goes back to draft, is resubmitted and refused
        expense.with_user(self.user_approver).action_reset()
        self.assertEqual(expense.state, 'draft')
        expense.with_user(self.user_worker).action_submit()
        self._refuse_expense(expense)
        self.assertEqual(expense.state, 'refused')
        advance.invalidate_recordset()
        self.assertAlmostEqual(advance.amount_remaining, 600.0)

        # 3. corrected and submitted again, approved and posted: one clearing only
        expense.with_user(self.user_approver).action_reset()
        second_receipt = self._approve_and_post(expense)
        self.assertNotEqual(second_receipt, receipt)
        live = self._live_clearings(advance)
        self.assertEqual(live, expense.advance_clearing_move_id)
        self.assertEqual(len(live), 1)
        self.assertEqual(expense.state, 'paid')
        self.assertAlmostEqual(second_receipt.amount_residual, 0.0)
        self.assertAlmostEqual(self._payable_balance(), 0.0)
        self.assertAlmostEqual(self._account_balance(self.holding_account, self.partner_worker), 350.0)
        advance.invalidate_recordset()
        self.assertAlmostEqual(advance.amount_remaining, 350.0)
        self.assertEqual(advance.settlement_move_count, 3, "clearing, its reversal, the new clearing")

    def test_reversing_the_receipt_reverses_the_clearing(self):
        advance = self._paid_advance(amount=600.0)
        expense = self._expense(advance, 180.0)
        receipt = self._approve_and_post(expense)
        clearing = expense.advance_clearing_move_id
        receipt.with_user(self.user_accountant)._reverse_moves(
            [{'date': fields.Date.today(), 'invoice_date': fields.Date.today()}], cancel=True)
        self.assertTrue(clearing.reversal_move_ids)
        self.assertFalse(self._live_clearings(advance))
        self.assertEqual(expense.state, 'approved', "core unlinks the reversed entry")
        self.assertAlmostEqual(self._payable_balance(), 0.0)
        self.assertAlmostEqual(self._account_balance(self.holding_account, self.partner_worker), 600.0)
        self._refuse_expense(expense)
        advance.invalidate_recordset()
        self.assertAlmostEqual(advance.amount_remaining, 600.0)

    def test_receipt_with_an_expense_outside_the_advance(self):
        advance = self._paid_advance(amount=600.0)
        settles = self._expense(advance, 200.0, name='Train tickets')
        own = self._expense(advance, 80.0, name='Parking', advance_id=False)
        receipt = self._approve_and_post(settles | own)
        self.assertEqual(len(receipt), 1, "one receipt per employee")
        self.assertTrue(settles.advance_clearing_move_id)
        self.assertFalse(own.advance_clearing_move_id)
        self.assertAlmostEqual(receipt.amount_residual, 80.0)
        self.assertAlmostEqual(self._payable_balance(), 80.0, "the parking is still owed to her")
        self.assertAlmostEqual(self._account_balance(self.holding_account, self.partner_worker), 400.0)

    def test_company_paid_expense_cannot_settle(self):
        advance = self._paid_advance(amount=600.0)
        with self.assertRaises(ValidationError):
            self._expense(advance, 50.0, payment_mode='company_account')

    def test_clearing_can_be_switched_off(self):
        self.policy.clear_expenses = False
        advance = self._paid_advance(amount=600.0)
        expense = self._expense(advance, 120.0)
        receipt = self._approve_and_post(expense)
        self.assertFalse(expense.advance_clearing_move_id)
        self.assertAlmostEqual(receipt.amount_residual, 120.0)

    def test_clearing_entry_is_not_undone_by_hand(self):
        advance = self._paid_advance(amount=600.0)
        expense = self._expense(advance, 100.0)
        self._approve_and_post(expense)
        clearing = expense.advance_clearing_move_id
        with self.assertRaises(ValidationError):
            clearing.with_user(self.user_accountant).button_draft()
        with self.assertRaises(ValidationError):
            clearing.with_user(self.user_accountant)._reverse_moves(cancel=True)

    # -- closing --------------------------------------------------------
    def _close_wizard(self, advance, user, **values):
        action = advance.with_user(user).action_mark_settled()
        self.assertEqual(action['res_model'], 'hr.expense.advance.close')
        return self.env['hr.expense.advance.close'].with_user(user).with_context(
            action['context']).create(values)

    def test_close_with_cash_returned(self):
        advance = self._paid_advance(amount=600.0)
        self._approve_and_post(self._expense(advance, 250.0))
        wizard = self._close_wizard(advance, self.user_accountant, handling='returned')
        self.assertEqual(wizard.journal_id, self.bank_journal)
        wizard.action_confirm()
        self.assertEqual(advance.state, 'settled')
        self.assertEqual(advance.balance_handling, 'returned')
        self.assertAlmostEqual(advance.balance_amount, 350.0)
        self.assertEqual(advance.balance_move_id.state, 'posted')
        self.assertEqual(advance.balance_move_id.advance_entry_type, 'return')
        self.assertAlmostEqual(self._account_balance(self.holding_account, self.partner_worker), 0.0)
        payment_line = advance.move_id.line_ids.filtered(lambda l: l.account_id == self.holding_account)
        self.assertTrue(payment_line.reconciled, "paid out, spent and returned: fully matched")

    def test_close_recovered_from_salary(self):
        self.policy.payroll_user_id = self.user_hr
        advance = self._paid_advance(amount=600.0)
        self._approve_and_post(self._expense(advance, 250.0))
        returned = self._close_wizard(advance, self.user_approver, handling='returned',
                                      journal_id=self.bank_journal.id)
        with self.assertRaisesRegex(UserError, 'accounting rights'):
            returned.action_confirm()
        wizard = self._close_wizard(advance, self.user_approver, handling='salary',
                                    note='Deduct from the November payslip')
        wizard.action_confirm()
        self.assertEqual(advance.state, 'settled')
        self.assertEqual(advance.balance_handling, 'salary')
        self.assertFalse(advance.balance_move_id)
        salary = self.env.ref('kx_expense_advance_sign.mail_activity_advance_salary')
        self.assertEqual(advance.activity_ids.filtered(lambda a: a.activity_type_id == salary).user_id,
                         self.user_hr)
        self.assertAlmostEqual(self._account_balance(self.holding_account, self.partner_worker), 350.0)

    def test_close_with_nothing_left_needs_no_dialog(self):
        advance = self._paid_advance(amount=300.0)
        self._approve_and_post(self._expense(advance, 300.0))
        self.assertTrue(advance.with_user(self.user_accountant).action_mark_settled() is True)
        self.assertEqual(advance.state, 'settled')
        self.assertAlmostEqual(self._account_balance(self.holding_account, self.partner_worker), 0.0)

    def test_employee_cannot_close(self):
        advance = self._paid_advance(amount=300.0)
        with self.assertRaises(UserError):
            advance.with_user(self.user_worker).action_mark_settled()
