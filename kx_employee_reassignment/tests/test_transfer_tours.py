from datetime import timedelta

from odoo.tests import HttpCase, tagged

from .common import TransferPeopleMixin


@tagged('post_install', '-at_install')
class TestTransferTours(TransferPeopleMixin, HttpCase):
    # A desktop-width browser: with several HR apps installed, Odoo's
    # navbar moves sections such as Configuration into its "More" menu
    # at the default 1366 px, which these tours do not expect.
    browser_size = '1920x1080'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_transfer_people()

    def _submitted(self, employee, user=None, **vals):
        user = user or self.user_officer
        values = {
            'employee_id': employee.id,
            'effective_date': self.today,
            'reason': 'Reorganisation of the outbound team.',
            'approver_id': self.user_admin.id,
            'dest_department_id': self.dept_packing.id,
        }
        values.update(vals)
        transfer = self.env['hr.employee.transfer'].with_user(user).with_context(
            allowed_company_ids=(self.leeds | self.bristol).ids).create(values)
        transfer.action_submit()
        return transfer

    def test_officer_requests_move(self):
        self.start_tour(f'/odoo/action-hr.open_view_employee_list_my/{self.emp_dana.id}',
                        'transfer_officer_requests_move', login='tr_officer')
        transfer = self.env['hr.employee.transfer'].search([('employee_id', '=', self.emp_dana.id)])
        self.assertEqual(transfer.state, 'submitted')
        self.assertEqual(transfer.dest_department_id, self.dept_packing)
        self.assertEqual(transfer.dest_job_title, 'Packing Supervisor')
        self.assertEqual(transfer.submitted_by_id, self.user_officer)

    def test_admin_approves_move(self):
        transfer = self._submitted(self.emp_tom)
        self.start_tour('/odoo', 'transfer_admin_approves_move', login='tr_admin')
        self.assertEqual(transfer.state, 'done')
        self.assertEqual(transfer.decided_by_id, self.user_admin)
        self.assertEqual(transfer.sudo().result_version_id.department_id, self.dept_packing)

    def test_admin_refuses_move(self):
        transfer = self._submitted(self.emp_ivy, effective_date=self.today + timedelta(days=14))
        self.start_tour('/odoo', 'transfer_admin_refuses_move', login='tr_admin')
        self.assertEqual(transfer.state, 'refused')
        self.assertIn('fully staffed', transfer.refusal_reason)

    def test_receiver_approves_company_transfer(self):
        transfer = self._submitted(
            self.emp_dana,
            dest_company_id=self.bristol.id,
            dest_department_id=self.dept_bristol.id,
            dest_job_id=self.job_site.id,
            dest_manager_id=self.emp_grace.id,
            approver_id=self.user_receiver.id,
        )
        self.start_tour('/odoo', 'transfer_receiver_approves_company_transfer', login='tr_receiver')
        self.assertEqual(transfer.state, 'done')
        new = transfer.new_employee_id
        self.assertEqual(new.company_id, self.bristol)
        self.assertEqual(new.user_id, self.user_person)
        self.assertFalse(self.emp_dana.active)

    def test_employee_has_no_access(self):
        self.start_tour('/odoo', 'transfer_employee_has_no_access', login='tr_plain')
