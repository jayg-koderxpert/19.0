from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from .common import AdvanceControlCase


@tagged('post_install', '-at_install')
class TestAdvanceRouting(AdvanceControlCase, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_advance_world()

    # -- who decides ----------------------------------------------------
    def test_team_approver_decides_for_their_people(self):
        advance = self._submitted_advance()
        advance.with_user(self.user_lead).action_approve()
        self.assertEqual(advance.state, 'approved')
        self.assertEqual(advance.user_approve_id, self.user_lead)

    def test_team_approver_refuses_with_the_wizard(self):
        advance = self._submitted_advance(employee=self.emp_peer)
        action = advance.with_user(self.user_lead).action_refuse_wizard()
        wizard = self.env[action['res_model']].with_user(self.user_lead).with_context(
            action['context']).create({'reason': 'Book the trip through the travel desk'})
        wizard.action_confirm()
        self.assertEqual(advance.state, 'refused')

    def test_team_approver_cannot_decide_outside_the_team(self):
        advance = self._submitted_advance(employee=self.emp_outsider)
        # the record rule hides it from the team approver altogether
        with self.assertRaises(AccessError):
            advance.with_user(self.user_lead).action_approve()
        self.assertEqual(advance.state, 'submitted')

    def test_team_approver_sees_team_but_not_others(self):
        team = self._make_advance()
        other = self._make_advance(employee=self.emp_outsider)
        visible = self.env['hr.expense.advance'].with_user(self.user_lead).search([])
        self.assertIn(team, visible)
        self.assertNotIn(other, visible)

    def test_nobody_below_admin_decides_their_own(self):
        own = self._submitted_advance(employee=self.emp_approver)
        with self.assertRaisesRegex(UserError, 'your own advance'):
            own.with_user(self.user_approver).action_approve()
        with self.assertRaisesRegex(UserError, 'your own advance'):
            own.with_user(self.user_approver).refuse('no')
        lead_own = self._submitted_advance(employee=self.emp_lead)
        with self.assertRaises(UserError):
            lead_own.with_user(self.user_lead).action_approve()

    def test_expense_admin_may_decide_their_own(self):
        own = self._submitted_advance(employee=self.emp_expense_admin)
        own.with_user(self.user_expense_admin).action_approve()
        self.assertEqual(own.state, 'approved')

    def test_plain_employee_cannot_decide(self):
        advance = self._submitted_advance(employee=self.emp_peer)
        with self.assertRaises(AccessError):
            advance.with_user(self.user_worker).action_approve()
        own = self._submitted_advance()
        with self.assertRaises(UserError):
            own.with_user(self.user_worker).action_approve()

    def test_reopening_keeps_the_base_rule(self):
        advance = self._submitted_advance()
        advance.with_user(self.user_lead).refuse('Wrong cost centre')
        # a team approver may refuse but reopening stays with expense approvers
        with self.assertRaises(UserError):
            advance.with_user(self.user_lead).with_context(
                advance_decision_checked=True).action_reset_to_draft()
        advance.with_user(self.user_approver).action_reset_to_draft()
        self.assertEqual(advance.state, 'draft')

    # -- activities and notifications ------------------------------------
    def test_submit_asks_the_expense_approver(self):
        advance = self._submitted_advance()
        activity = advance.activity_ids.filtered(
            lambda a: a.activity_type_id == self.env.ref(
                'kx_expense_advance_sign.mail_activity_advance_approve'))
        self.assertEqual(activity.user_id, self.user_lead)
        advance.with_user(self.user_lead).action_approve()
        self.assertFalse(advance.activity_ids.filtered(
            lambda a: a.activity_type_id == activity.activity_type_id))

    def test_no_approver_leaves_a_note(self):
        advance = self._submitted_advance(employee=self.emp_outsider)
        self.assertFalse(advance.activity_ids)
        self.assertTrue(any('Nobody is set' in (m.body or '') for m in advance.message_ids))

    def test_employee_is_told_the_outcome_and_the_reason(self):
        advance = self._submitted_advance()
        advance.with_user(self.user_lead).refuse('Over the quarterly travel budget')
        partner = self.user_worker.partner_id
        refused = advance.message_ids.filtered(
            lambda m: partner in m.partner_ids and 'travel budget' in (m.body or ''))
        self.assertTrue(refused, "the refusal reaches the employee with its own reason")

    def test_accountant_gets_a_pay_todo_when_named(self):
        self.policy.accountant_user_id = self.user_accountant
        advance = self._approved_advance()
        pay = self.env.ref('kx_expense_advance_sign.mail_activity_advance_pay')
        self.assertEqual(advance.activity_ids.filtered(lambda a: a.activity_type_id == pay).user_id,
                         self.user_accountant)
        advance.with_user(self.user_accountant).action_pay()
        self.assertFalse(advance.activity_ids.filtered(lambda a: a.activity_type_id == pay))

    # -- one open advance --------------------------------------------------
    def test_second_open_advance_is_refused(self):
        first = self._submitted_advance()
        second = self._make_advance(amount=90.0)
        with self.assertRaisesRegex(UserError, first.name):
            second.with_user(self.user_worker).action_submit()

    def test_drafts_and_refusals_do_not_count(self):
        self._make_advance(amount=50.0)  # a draft
        refused = self._submitted_advance()
        refused.with_user(self.user_lead).refuse('No')
        second = self._make_advance(amount=90.0)
        second.with_user(self.user_worker).action_submit()
        self.assertEqual(second.state, 'submitted')

    def test_exemption_and_switching_the_rule_off(self):
        self._submitted_advance()
        second = self._make_advance(amount=90.0)
        self.policy.exempt_employee_ids = [(4, self.emp_worker.id)]
        second.with_user(self.user_worker).action_submit()
        self.assertEqual(second.state, 'submitted')
        self.policy.write({'exempt_employee_ids': [(5,)], 'single_open_advance': False})
        third = self._make_advance(amount=40.0)
        third.with_user(self.user_worker).action_submit()
        self.assertEqual(third.state, 'submitted')

    def test_hr_officer_flips_the_exemption_on_the_employee(self):
        employee = self.emp_worker.with_user(self.user_hr)
        employee.several_open_advances = True
        self.assertIn(self.emp_worker, self.policy.exempt_employee_ids)
        employee.several_open_advances = False
        self.assertNotIn(self.emp_worker, self.policy.exempt_employee_ids)

    def test_expense_manager_keeps_the_exemption_list(self):
        policy = self.policy.with_user(self.user_expense_admin)
        policy.exempt_employee_ids = [(4, self.emp_peer.id)]
        self.assertIn(self.emp_peer, self.policy.exempt_employee_ids)
        with self.assertRaises(AccessError):
            self.policy.with_user(self.user_approver).write({'settle_days': 5})
        with self.assertRaises(AccessError):
            self.policy.with_user(self.user_worker).read(['settle_days'])

    # -- settle-by date ---------------------------------------------------
    def test_settle_by_is_proposed_at_payment(self):
        advance = self._paid_advance()
        self.assertEqual(advance.settle_by_date, advance.date_paid + timedelta(days=30))
        self.assertTrue(any(self.user_worker.partner_id in m.partner_ids and 'by ' in (m.body or '')
                            for m in advance.message_ids))

    def test_settle_by_belongs_to_approvers_and_accountants(self):
        advance = self._paid_advance()
        later = advance.settle_by_date + timedelta(days=10)
        with self.assertRaises(UserError):
            advance.with_user(self.user_worker).write({'settle_by_date': later})
        advance.with_user(self.user_accountant).write({'settle_by_date': later})
        self.assertEqual(advance.settle_by_date, later)
        with self.assertRaises(ValidationError):
            advance.with_user(self.user_accountant).write(
                {'settle_by_date': advance.date_paid - timedelta(days=1)})

    def test_workflow_fields_cannot_be_forged(self):
        advance = self._paid_advance()
        with self.assertRaises(UserError):
            advance.with_user(self.user_accountant).write({'balance_handling': 'salary'})
        with self.assertRaises(UserError):
            self._make_advance(amount=10.0, last_reminder_date=fields.Date.today())

    def test_overdue_filter(self):
        advance = self._paid_advance()
        advance.sudo().settle_by_date = advance.date_paid
        Advance = self.env['hr.expense.advance']
        self.assertNotIn(advance, Advance.search([('is_overdue', '=', True)]))
        advance.sudo().write({'settle_by_date': fields.Date.today() - timedelta(days=1),
                              'date_paid': fields.Date.today() - timedelta(days=40)})
        self.assertTrue(advance.is_overdue)
        self.assertIn(advance, Advance.search([('is_overdue', '=', True)]))
        self.assertNotIn(advance, Advance.search([('is_overdue', '=', False)]))
