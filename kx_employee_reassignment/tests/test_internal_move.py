from datetime import timedelta

from freezegun import freeze_time

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import TransferCase


@tagged('post_install', '-at_install')
class TestInternalMove(TransferCase):

    def test_internal_move_creates_dated_version(self):
        old_version = self.emp_dana.version_id
        transfer = self._transfer(
            self.emp_dana,
            dest_department_id=self.dept_packing.id,
            dest_job_title='Senior Packing Supervisor',
            dest_manager_id=self.emp_nina.id,
        )
        self.assertEqual(transfer.transfer_type, 'internal')
        self.assertTrue(transfer.name.startswith('TRF/'))
        self.assertEqual(transfer.from_department, 'Warehouse')
        transfer.action_submit()
        self.assertEqual(transfer.state, 'submitted')
        self.assertEqual(transfer.submitted_by_id, self.user_officer)
        self.assertTrue(transfer.activity_ids.filtered(lambda a: a.user_id == self.user_admin))

        self._as(transfer, self.user_admin).action_approve()
        self.assertEqual(transfer.state, 'done', "Due today: approval carries it out at once")
        self.assertFalse(transfer.activity_ids)

        version = transfer.sudo().result_version_id
        self.assertTrue(version)
        self.assertEqual(version.date_version, self.today)
        self.assertEqual(version.name, transfer.name)
        self.assertEqual(version.department_id, self.dept_packing)
        self.assertEqual(version.job_title, 'Senior Packing Supervisor')
        self.assertEqual(version.employee_id, self.emp_dana)
        self.assertEqual(self.emp_dana.parent_id, self.emp_nina)
        # History is untouched: the earlier version still says Warehouse.
        self.assertEqual(old_version.department_id, self.dept_warehouse)
        self.assertEqual(old_version.date_version, self.hired_on)
        self.assertEqual(self.emp_dana.current_version_id, version)
        # Same contract carries on.
        self.assertEqual(version.contract_date_start, self.hired_on)
        self.assertFalse(version.contract_date_end)
        # The snapshot stays as it was at submission.
        self.assertEqual(transfer.from_department, 'Warehouse')
        self.assertEqual(transfer.from_manager, 'Mark Ellis')

    def test_future_internal_move_carried_out_by_daily_job(self):
        planned = self.today + timedelta(days=10)
        transfer = self._transfer(self.emp_tom, effective_date=planned, dest_department_id=self.dept_packing.id)
        transfer.action_submit()
        self._as(transfer, self.user_admin).action_approve()
        self.assertEqual(transfer.state, 'approved')
        self.assertFalse(transfer.is_due)

        Transfer = self.env['hr.employee.transfer']
        Transfer._cron_carry_out_due_transfers()
        self.assertEqual(transfer.state, 'approved', "Not due yet")

        with freeze_time(planned):
            Transfer._cron_carry_out_due_transfers()
        self.assertEqual(transfer.state, 'done')
        self.assertEqual(transfer.result_version_id.date_version, planned)
        self.assertEqual(transfer.result_version_id.department_id, self.dept_packing)
        self.assertEqual(len(self.emp_tom.version_ids), 2)

    def test_change_written_onto_version_of_same_date(self):
        planned = self.today + timedelta(days=5)
        existing = self.emp_tom.create_version({'date_version': planned})
        count = len(self.emp_tom.version_ids)
        transfer = self._transfer(self.emp_tom, effective_date=planned, dest_department_id=self.dept_packing.id)
        transfer.action_submit()
        approve = self._as(transfer, self.user_admin)
        approve.action_approve()
        with freeze_time(planned):
            approve.action_apply_now()
        self.assertEqual(transfer.state, 'done')
        self.assertEqual(transfer.result_version_id, existing)
        self.assertEqual(existing.department_id, self.dept_packing)
        self.assertEqual(len(self.emp_tom.version_ids), count)

    def test_new_contract_on_internal_move(self):
        planned = self.today + timedelta(days=3)
        transfer = self._transfer(self.emp_ivy, effective_date=planned, dest_department_id=self.dept_packing.id)
        transfer.action_submit()
        admin_view = self._as(transfer, self.user_admin)
        admin_view.write({'new_contract': True, 'new_wage': 2900.0})
        admin_view.action_approve()
        with freeze_time(planned):
            self.env['hr.employee.transfer']._cron_carry_out_due_transfers()
        self.assertEqual(transfer.state, 'done')
        first = self.emp_ivy.version_ids.filtered(lambda v: v.date_version == self.hired_on)
        new = transfer.sudo().result_version_id
        self.assertEqual(first.contract_date_end, planned - timedelta(days=1))
        self.assertEqual(first.wage, 2500.0)
        self.assertEqual(new.contract_date_start, planned)
        self.assertFalse(new.contract_date_end)
        self.assertEqual(new.wage, 2900.0)

    def test_nothing_to_change_is_refused(self):
        transfer = self._transfer(self.emp_tom, dest_department_id=self.dept_warehouse.id)
        with self.assertRaisesRegex(ValidationError, 'Nothing to change'):
            transfer.action_submit()
        self.assertEqual(transfer.state, 'draft')

    def test_effective_date_before_latest_version_is_refused(self):
        self.emp_tom.create_version({'date_version': self.today - timedelta(days=30)})
        transfer = self._transfer(self.emp_tom, effective_date=self.today - timedelta(days=60),
                                  dest_department_id=self.dept_packing.id)
        with self.assertRaisesRegex(ValidationError, 'cannot rewrite history'):
            transfer.action_submit()

    def test_second_open_transfer_is_refused(self):
        first = self._transfer(self.emp_tom, dest_department_id=self.dept_packing.id)
        first.action_submit()
        second = self._transfer(self.emp_tom, dest_job_title='Team Lead')
        with self.assertRaisesRegex(ValidationError, first.name):
            second.action_submit()

    def test_reason_is_required_to_submit(self):
        transfer = self._transfer(self.emp_tom, dest_department_id=self.dept_packing.id, reason=False)
        with self.assertRaisesRegex(ValidationError, 'reason'):
            transfer.action_submit()

    def test_department_of_another_company_is_refused(self):
        transfer = self._transfer(self.emp_tom, dest_department_id=self.dept_bristol.id,
                                  dest_company_id=self.leeds.id)
        with self.assertRaisesRegex(ValidationError, 'does not belong'):
            transfer.action_submit()
