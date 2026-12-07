from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged

from .common import AdvanceControlCase


@tagged('post_install', '-at_install')
class TestAdvanceReminders(AdvanceControlCase, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_advance_world()

    def _overdue(self, days_late=3):
        advance = self._paid_advance(approver=self.user_lead)
        today = fields.Date.today()
        advance.sudo().write({
            'date_paid': today - timedelta(days=40),
            'settle_by_date': today - timedelta(days=days_late),
        })
        return advance

    def _reminders(self, advance):
        return advance.message_ids.filtered(lambda m: 'Reminder:' in (m.body or ''))

    def test_overdue_advance_is_chased_on_a_cadence(self):
        advance = self._overdue()
        on_time = self._paid_advance(employee=self.emp_peer, approver=self.user_lead)
        Advance = self.env['hr.expense.advance']
        Advance._cron_remind_overdue_advances()
        self.assertEqual(len(self._reminders(advance)), 1)
        self.assertIn(self.user_worker.partner_id, self._reminders(advance).partner_ids)
        self.assertEqual(advance.last_reminder_date, fields.Date.today())
        self.assertFalse(self._reminders(on_time))
        overdue_type = self.env.ref('kx_expense_advance_sign.mail_activity_advance_overdue')
        todo = advance.activity_ids.filtered(lambda a: a.activity_type_id == overdue_type)
        self.assertEqual(todo.user_id, self.user_lead)

        # same day again: nothing new
        Advance._cron_remind_overdue_advances()
        self.assertEqual(len(self._reminders(advance)), 1)
        # a week later the cadence is due again, and no second to-do piles up
        advance.sudo().last_reminder_date = fields.Date.today() - timedelta(days=7)
        Advance._cron_remind_overdue_advances()
        self.assertEqual(len(self._reminders(advance)), 2)
        self.assertEqual(len(advance.activity_ids.filtered(lambda a: a.activity_type_id == overdue_type)), 1)

    def test_a_missed_day_does_not_lose_the_reminder(self):
        # due 20 days ago and never chased: the cron of today still catches it
        advance = self._overdue(days_late=20)
        self.env['hr.expense.advance']._cron_remind_overdue_advances()
        self.assertEqual(len(self._reminders(advance)), 1)

    def test_settling_stops_the_reminders(self):
        advance = self._overdue()
        self.env['hr.expense.advance']._cron_remind_overdue_advances()
        advance.sudo().write({'balance_handling': 'salary'})
        advance.with_user(self.user_accountant).action_mark_settled()
        self.assertFalse(advance.activity_ids)
        advance.sudo().last_reminder_date = fields.Date.today() - timedelta(days=30)
        self.env['hr.expense.advance']._cron_remind_overdue_advances()
        self.assertEqual(len(self._reminders(advance)), 1)

    def test_approver_reminders_can_be_turned_off(self):
        self.policy.remind_approver = False
        advance = self._overdue()
        self.env['hr.expense.advance']._cron_remind_overdue_advances()
        self.assertEqual(len(self._reminders(advance)), 1)
        self.assertFalse(advance.activity_ids)

    def test_archived_approver_is_noted_once(self):
        advance = self._overdue()
        self.user_lead.active = False
        Advance = self.env['hr.expense.advance']
        Advance._cron_remind_overdue_advances()
        advance.sudo().last_reminder_date = fields.Date.today() - timedelta(days=8)
        Advance._cron_remind_overdue_advances()
        self.assertEqual(len(self._reminders(advance)), 2, "the employee is still reminded")
        notes = advance.message_ids.filtered(lambda m: 'no longer an active user' in (m.body or ''))
        self.assertEqual(len(notes), 1)

    def test_no_policy_no_reminder_no_crash(self):
        advance = self._overdue()
        self.policy.unlink()
        self.env['hr.expense.advance']._cron_remind_overdue_advances()
        self.assertFalse(self._reminders(advance))
