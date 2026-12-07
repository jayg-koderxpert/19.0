from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger

from .common import AdvanceControlCase


@tagged('post_install', '-at_install')
class TestAdvanceAllocation(AdvanceControlCase, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_advance_world()

    def _allocation(self, user=None, lines=None, **values):
        user = user or self.user_approver
        vals = {
            'purpose': 'Trade fair in Hanover',
            'settle_by_date': fields.Date.today() + timedelta(days=21),
            'line_ids': lines if lines is not None else [
                Command.create({'employee_id': self.emp_worker.id,
                                'description': 'Fair expenses', 'amount': 800.0}),
                Command.create({'employee_id': self.emp_peer.id,
                                'description': 'Fair expenses', 'amount': 650.0}),
            ],
        }
        vals.update(values)
        return self.env['hr.expense.advance.allocation'].with_user(user).create(vals)

    def test_confirm_creates_submitted_requests(self):
        allocation = self._allocation()
        self.assertEqual(allocation.amount_total, 1450.0)
        allocation.action_confirm()
        self.assertEqual(allocation.state, 'confirmed')
        self.assertTrue(allocation.name.startswith('ALLOC/'))
        advances = allocation.advance_ids
        self.assertEqual(len(advances), 2)
        self.assertEqual(set(advances.mapped('state')), {'submitted'})
        self.assertEqual(sorted(advances.mapped('amount_requested')), [650.0, 800.0])
        self.assertEqual(set(advances.mapped('settle_by_date')), {allocation.settle_by_date})
        self.assertTrue(all(a.name.startswith('ADV/') for a in advances))

    def test_approve_immediately_except_your_own(self):
        allocation = self._allocation(lines=[
            Command.create({'employee_id': self.emp_worker.id, 'description': 'Fair', 'amount': 300.0}),
            Command.create({'employee_id': self.emp_approver.id, 'description': 'Fair', 'amount': 300.0}),
        ], approve_immediately=True)
        allocation.action_confirm()
        by_employee = {a.employee_id: a for a in allocation.advance_ids}
        self.assertEqual(by_employee[self.emp_worker].state, 'approved')
        self.assertEqual(by_employee[self.emp_approver].state, 'submitted',
                         "an approver's own advance waits for somebody else")

    def test_allocation_passes_the_open_advance_rule_with_a_note(self):
        open_one = self._submitted_advance()
        allocation = self._allocation()
        allocation.action_confirm()
        created = allocation.advance_ids.filtered(lambda a: a.employee_id == self.emp_worker)
        self.assertEqual(created.state, 'submitted')
        self.assertTrue(any(open_one.name in (m.body or '') for m in created.message_ids))

    def test_confirm_only_once_and_needs_lines(self):
        allocation = self._allocation()
        allocation.action_confirm()
        with self.assertRaises(UserError):
            allocation.action_confirm()
        with self.assertRaises(UserError):
            allocation.write({'purpose': 'Changed'})
        empty = self._allocation(lines=[])
        with self.assertRaises(UserError):
            empty.action_confirm()

    def test_line_rules(self):
        with self.assertRaises(ValidationError):
            self._allocation(lines=[Command.create({
                'employee_id': self.emp_worker.id, 'description': 'x', 'amount': 0.0})])
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'):
            with self.cr.savepoint():
                self._allocation(lines=[
                    Command.create({'employee_id': self.emp_worker.id, 'description': 'x', 'amount': 10.0}),
                    Command.create({'employee_id': self.emp_worker.id, 'description': 'y', 'amount': 20.0}),
                ])
        other_company = self.env['res.company'].create({'name': 'Harbourline Logistics B.V.'})
        stranger = self.env['hr.employee'].create({'name': 'Joris Bakker', 'company_id': other_company.id})
        with self.assertRaises(ValidationError):
            self._allocation(lines=[Command.create({
                'employee_id': stranger.id, 'description': 'x', 'amount': 10.0})])

    def test_add_department(self):
        allocation = self._allocation(lines=[], department_id=self.department.id, default_amount=120.0)
        allocation.action_add_department()
        self.assertEqual(set(allocation.line_ids.employee_id.ids),
                         {self.emp_lead.id, self.emp_worker.id, self.emp_peer.id})
        self.assertEqual(set(allocation.line_ids.mapped('amount')), {120.0})
        allocation.action_add_department()
        self.assertEqual(len(allocation.line_ids), 3, "nobody is added twice")

    def test_cancel_refuses_open_requests_but_not_after_payment(self):
        allocation = self._allocation()
        allocation.action_confirm()
        allocation.action_cancel()
        self.assertEqual(allocation.state, 'cancelled')
        self.assertEqual(set(allocation.advance_ids.mapped('state')), {'refused'})

        paid_allocation = self._allocation(approve_immediately=True)
        paid_allocation.action_confirm()
        advance = paid_allocation.advance_ids[0]
        advance.with_user(self.user_accountant).write({
            'journal_id': self.bank_journal.id, 'account_id': self.holding_account.id})
        advance.with_user(self.user_accountant).action_pay()
        with self.assertRaisesRegex(UserError, advance.name):
            paid_allocation.action_cancel()

    def test_who_may_allocate(self):
        with self.assertRaises(AccessError):
            self._allocation(user=self.user_lead)
        with self.assertRaises(AccessError):
            self._allocation(user=self.user_worker)
        allocation = self._allocation()
        self.assertEqual(
            self.env['hr.expense.advance.allocation'].with_user(self.user_accountant).search(
                [('id', '=', allocation.id)]), allocation)
        with self.assertRaises(UserError):
            allocation.with_user(self.user_accountant).action_confirm()
