from datetime import timedelta

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from .common import TransferCase


@tagged('post_install', '-at_install')
class TestTransferSecurity(TransferCase):

    def _submitted(self, employee=None, **vals):
        transfer = self._transfer(employee or self.emp_tom, dest_department_id=self.dept_packing.id, **vals)
        transfer.action_submit()
        return transfer

    def test_employee_sees_no_transfer_not_even_their_own(self):
        transfer = self._submitted(self.emp_dana)
        Transfer = self.env['hr.employee.transfer']
        with self.assertRaises(AccessError):
            Transfer.with_user(self.user_person).search([])
        with self.assertRaises(AccessError):
            transfer.with_user(self.user_person).read(['name'])
        with self.assertRaises(AccessError):
            Transfer.with_user(self.user_plain).create({'employee_id': self.emp_tom.id})

    def test_officer_cannot_decide(self):
        transfer = self._submitted()
        officer = self._as(transfer, self.user_officer)
        with self.assertRaises(AccessError):
            officer.action_approve()
        with self.assertRaises(AccessError):
            officer.action_open_refusal()
        with self.assertRaises(AccessError):
            officer._refuse('No budget')
        with self.assertRaises(UserError):
            officer.write({'state': 'approved'})
        self.assertEqual(transfer.state, 'submitted')
        # Contract terms are administrator-only fields, even on a draft.
        draft = self._transfer(self.emp_ivy, dest_department_id=self.dept_packing.id)
        with self.assertRaises(AccessError):
            draft.write({'new_wage': 9999.0})

    def test_officer_cannot_carry_out_through_rpc(self):
        planned = self._submitted(self.emp_ivy, effective_date=self.today + timedelta(days=2))
        self._as(planned, self.user_admin).action_approve()
        with self.assertRaises(AccessError):
            self._as(planned, self.user_officer).action_apply_now()
        with self.assertRaises(AccessError):
            self._as(planned, self.user_officer)._carry_out()
        self.assertEqual(planned.state, 'approved')

    def test_no_self_approval(self):
        transfer = self._transfer(self.emp_henry, dest_department_id=self.dept_warehouse.id)
        # Henry is the approver by default, which is refused for his own move.
        with self.assertRaisesRegex(UserError, 'cannot approve this transfer'):
            transfer.action_submit()
        other_admin = new_test_user(
            self.env, login='tr_admin2', name='Alice Moore', groups='hr.group_hr_manager',
            company_id=self.leeds.id, company_ids=[(6, 0, (self.leeds | self.bristol).ids)])
        transfer.approver_id = other_admin
        transfer.action_submit()
        with self.assertRaisesRegex(AccessError, 'your own transfer'):
            self._as(transfer, self.user_admin).action_approve()
        self._as(transfer, other_admin).action_approve()
        self.assertEqual(transfer.state, 'done')

    def test_admin_must_be_allowed_in_destination(self):
        transfer = self._transfer(self.emp_tom, dest_company_id=self.bristol.id,
                                  dest_department_id=self.dept_bristol.id, approver_id=self.user_admin.id)
        transfer.action_submit()
        self.user_admin.company_ids = [(3, self.bristol.id)]
        with self.assertRaisesRegex(AccessError, 'not allowed in Bristol Branch'):
            transfer.with_user(self.user_admin).with_context(allowed_company_ids=self.leeds.ids).action_approve()

    def test_company_scope_of_transfers(self):
        transfer = self._submitted()
        # Rita works for Bristol only: an internal Leeds move is invisible to her.
        Transfer = self.env['hr.employee.transfer'].with_user(self.user_receiver).with_context(
            allowed_company_ids=self.bristol.ids)
        self.assertNotIn(transfer, Transfer.search([]))
        with self.assertRaises(AccessError):
            transfer.with_user(self.user_receiver).with_context(allowed_company_ids=self.bristol.ids).read(['name'])

    def test_cancel_rules(self):
        transfer = self._submitted()
        other_officer = new_test_user(
            self.env, login='tr_officer2', name='Oscar Lane', groups='hr.group_hr_user',
            company_id=self.leeds.id, company_ids=[(6, 0, self.leeds.ids)])
        with self.assertRaisesRegex(AccessError, 'prepared themselves'):
            self._as(transfer, other_officer).action_cancel()
        self._as(transfer, self.user_officer).action_cancel()
        self.assertEqual(transfer.state, 'cancelled')
        self.assertFalse(transfer.activity_ids)
        self._as(transfer, self.user_officer).action_reset_draft()
        self.assertEqual(transfer.state, 'draft')
        self.assertFalse(transfer.submitted_by_id)

        planned = self._submitted(self.emp_ivy, effective_date=self.today + timedelta(days=9))
        self._as(planned, self.user_admin).action_approve()
        with self.assertRaises(UserError):
            self._as(planned, self.user_officer).action_cancel()
        self._as(planned, self.user_admin).action_cancel()
        self.assertEqual(planned.state, 'cancelled')

    def test_done_transfer_is_frozen(self):
        transfer = self._submitted()
        self._as(transfer, self.user_admin).action_approve()
        self.assertEqual(transfer.state, 'done')
        admin = self._as(transfer, self.user_admin)
        with self.assertRaises(UserError):
            admin.action_cancel()
        with self.assertRaises(UserError):
            admin.write({'reason': 'Changed afterwards'})
        with self.assertRaises(UserError):
            admin.write({'note': '<p>late note</p>'})
        with self.assertRaises(UserError):
            admin.unlink()
        with self.assertRaises(UserError):
            admin.action_apply_now()

    def test_submitted_transfer_editable_by_administrator_only(self):
        transfer = self._submitted()
        with self.assertRaises(UserError):
            self._as(transfer, self.user_officer).write({'dest_job_title': 'Lead'})
        self._as(transfer, self.user_admin).write({'dest_job_title': 'Lead Packer'})
        self.assertEqual(transfer.dest_job_title, 'Lead Packer')
        with self.assertRaises(UserError):
            self._as(transfer, self.user_admin).write({'effective_date': self.today + timedelta(days=1)})

    def test_refusal_needs_a_reason_and_is_recorded(self):
        transfer = self._submitted()
        admin = self._as(transfer, self.user_admin)
        action = admin.action_open_refusal()
        self.assertEqual(action['res_model'], 'hr.employee.transfer.refusal')
        with self.assertRaises(UserError):
            admin._refuse('  ')
        wizard = self.env['hr.employee.transfer.refusal'].with_user(self.user_admin).create({
            'transfer_id': transfer.id, 'reason': 'Packing is fully staffed until spring.'})
        wizard.action_confirm()
        self.assertEqual(transfer.state, 'refused')
        self.assertEqual(transfer.decided_by_id, self.user_admin)
        self.assertIn('fully staffed', transfer.refusal_reason)
        self.assertFalse(transfer.activity_ids)

    def test_delete_only_draft_or_cancelled(self):
        draft = self._transfer(self.emp_tom, dest_department_id=self.dept_packing.id)
        draft.with_user(self.user_officer).unlink()
        self.assertFalse(draft.exists())
        submitted = self._submitted()
        with self.assertRaises(UserError):
            submitted.with_user(self.user_officer).unlink()

    def test_transfer_letter(self):
        transfer = self._submitted()
        report = self.env['ir.actions.report']
        with self.assertRaises(UserError):
            report.with_user(self.user_admin)._render_qweb_html(
                'kx_employee_reassignment.action_report_transfer_letter', transfer.ids)
        self._as(transfer, self.user_admin).action_approve()
        html, _type = report.with_user(self.user_officer).with_context(
            allowed_company_ids=self.leeds.ids)._render_qweb_html(
            'kx_employee_reassignment.action_report_transfer_letter', transfer.ids)
        html = html.decode()
        self.assertIn('Tom Reed', html)
        self.assertIn('Packing', html)
        self.assertIn('Warehouse', html)

    def test_transfer_departure_reason_is_country_free(self):
        reason = self.env.ref('kx_employee_reassignment.departure_reason_transfer')
        self.assertFalse(reason.country_id)
        found = self.env['hr.departure.reason'].with_user(self.user_officer).with_context(
            allowed_company_ids=self.bristol.ids).search([('id', '=', reason.id)])
        self.assertEqual(found, reason)
