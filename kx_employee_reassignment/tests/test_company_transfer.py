from contextlib import ExitStack
from datetime import timedelta
from unittest.mock import patch

from freezegun import freeze_time

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged

from .common import TransferCase


@tagged('post_install', '-at_install')
class TestCompanyTransfer(TransferCase):

    def _bristol_transfer(self, employee=None, user=None, **vals):
        values = {
            'dest_company_id': self.bristol.id,
            'dest_department_id': self.dept_bristol.id,
            'dest_job_id': self.job_site.id,
            'dest_manager_id': self.emp_grace.id,
            'approver_id': self.user_receiver.id,
        }
        values.update(vals)
        return self._transfer(employee or self.emp_dana, user=user, **values)

    def test_company_transfer_moves_the_person_and_keeps_history(self):
        old = self.emp_dana
        old_versions = old.version_ids
        self.assertEqual(old_versions.company_id, self.leeds)
        transfer = self._bristol_transfer(replacement_manager_id=self.emp_mark.id)
        self.assertEqual(transfer.transfer_type, 'company')
        self.assertEqual(transfer.company_id, self.leeds)
        self.assertTrue(transfer.sudo().new_contract, "Under contract the day before: new contract by default")
        self.assertTrue(transfer.link_user)
        self.assertTrue(transfer.move_badge_pin)
        transfer.action_submit()

        receiver = self._as(transfer, self.user_receiver)
        receiver.action_approve()
        self.assertEqual(transfer.state, 'done')
        new = transfer.sudo().new_employee_id
        self.assertTrue(new)
        day_before = self.today - timedelta(days=1)

        # New employee in Bristol, starting on the effective date.
        self.assertEqual(new.company_id, self.bristol)
        self.assertEqual(new.department_id, self.dept_bristol)
        self.assertEqual(new.job_id, self.job_site)
        self.assertEqual(new.job_title, 'Site Supervisor')
        self.assertEqual(new.address_id, self.bristol.partner_id, "Leeds' own address stays in Leeds")
        self.assertEqual(new.parent_id, self.emp_grace)
        self.assertEqual(len(new.version_ids), 1)
        self.assertEqual(new.version_ids.date_version, self.today)
        self.assertEqual(new.version_ids.company_id, self.bristol)
        self.assertEqual(new.contract_date_start, self.today)
        self.assertEqual(new.wage, 3200.0, "Same currency: wage carried over")

        # Identity and private data carried.
        self.assertEqual(new.name, 'Dana Whitfield')
        self.assertEqual(new.legal_name, 'Dana Louise Whitfield')
        self.assertEqual(new.private_email, 'dana.whitfield@example.com')
        self.assertEqual(new.birthday, old.birthday)
        self.assertEqual(new.identification_id, 'QQ123456C')
        self.assertEqual(new.passport_id, 'P5550123')
        self.assertEqual(new.sex, 'female')
        self.assertEqual(new.marital, 'married')
        self.assertEqual(new.children, 2)
        self.assertEqual(new.private_street, '14 Kirkstall Road')
        self.assertEqual(new.emergency_contact, 'Sam Whitfield')
        self.assertEqual(new.image_1920, old.image_1920)
        self.assertEqual(new.category_ids, self.tag_forklift | self.tag_first_aid)

        # Bank account linked, not duplicated; holder and trust untouched.
        self.assertEqual(new.bank_account_ids, self.bank_dana)
        self.assertEqual(old.bank_account_ids, self.bank_dana)
        self.assertEqual(self.bank_dana.partner_id, new.work_contact_id)
        self.assertTrue(self.bank_dana.allow_out_payment)
        self.assertEqual(self.env['res.partner.bank'].search_count([('acc_number', '=', 'GB29NWBK60161331926819')]), 1)

        # User, badge and PIN moved.
        self.assertEqual(new.user_id, self.user_person)
        self.assertFalse(old.user_id)
        self.assertEqual(new.barcode, '041000777123')
        self.assertEqual(new.pin, '4711')
        self.assertFalse(old.barcode)
        self.assertFalse(old.pin)
        self.assertEqual(self.user_person.with_company(self.bristol).employee_id, new)

        # Old employee closed the day before with a Transfer departure.
        self.assertFalse(old.active)
        self.assertEqual(old.departure_reason_id, self.env.ref('kx_employee_reassignment.departure_reason_transfer'))
        self.assertEqual(old.departure_date, day_before)
        self.assertIn('Bristol Branch', old.departure_description)
        self.assertEqual(old.contract_date_end, day_before)

        # History stays in Leeds: past versions are not relabelled.
        self.assertEqual(old.version_ids, old_versions)
        self.assertEqual(old_versions.company_id, self.leeds)
        self.assertEqual(old.company_id, self.leeds)
        self.assertEqual(old_versions.department_id, self.dept_warehouse)

        # Records linked both ways, direct report reassigned.
        self.assertEqual(old.transferred_to_id, new)
        self.assertEqual(new.transferred_from_id, old)
        self.assertEqual(self.emp_tom.parent_id, self.emp_mark)
        self.assertEqual(old.transfer_count, 1)
        self.assertEqual(new.transfer_count, 1)
        self.assertEqual(transfer.from_department, 'Warehouse')

    def test_receiving_administrator_without_source_company(self):
        self.assertNotIn(self.leeds, self.user_receiver.company_ids)
        transfer = self._bristol_transfer()
        transfer.action_submit()
        receiver = self._as(transfer, self.user_receiver)
        # The form opens: frozen snapshot and the employee's name are readable.
        data = receiver.web_read({
            'name': {}, 'employee_id': {'fields': {'display_name': {}}}, 'company_id': {'fields': {'display_name': {}}},
            'from_department': {}, 'from_job': {}, 'from_manager': {}, 'state': {}, 'new_contract': {},
            'link_user': {}, 'employee_user_id': {'fields': {'display_name': {}}}, 'direct_report_count': {},
            'had_contract': {}, 'can_edit_destination': {}, 'is_due': {},
        })[0]
        self.assertEqual(data['employee_id']['display_name'], 'Dana Whitfield')
        self.assertEqual(data['from_department'], 'Warehouse')
        self.assertEqual(data['from_manager'], 'Mark Ellis')
        self.assertTrue(data['can_edit_destination'])
        receiver.action_approve()
        self.assertEqual(transfer.state, 'done')
        self.assertEqual(transfer.new_employee_id.with_user(self.user_receiver).company_id, self.bristol)
        self.assertFalse(self.emp_dana.active)

    def test_user_not_allowed_in_destination(self):
        self.user_person.company_ids = [(6, 0, self.leeds.ids)]
        transfer = self._bristol_transfer()
        with self.assertRaisesRegex(ValidationError, 'Settings'):
            transfer.action_submit()
        transfer.link_user = False
        transfer.action_submit()
        self._as(transfer, self.user_receiver).action_approve()
        self.assertEqual(transfer.state, 'done')
        self.assertFalse(transfer.new_employee_id.user_id)
        self.assertEqual(self.emp_dana.user_id, self.user_person, "Login stays with the old record")

    def test_pin_clash_in_destination(self):
        self.emp_grace.pin = '4711'
        transfer = self._bristol_transfer()
        with self.assertRaisesRegex(ValidationError, 'PIN'):
            transfer.action_submit()
        transfer.move_badge_pin = False
        transfer.action_submit()
        self.assertEqual(transfer.state, 'submitted')

    def test_future_company_transfer_by_daily_job(self):
        planned = self.today + timedelta(days=20)
        transfer = self._bristol_transfer(effective_date=planned)
        transfer.action_submit()
        self._as(transfer, self.user_receiver).action_approve()
        self.assertEqual(transfer.state, 'approved')
        self.assertTrue(self.emp_dana.active)
        with freeze_time(planned):
            self.env['hr.employee.transfer']._cron_carry_out_due_transfers()
        self.assertEqual(transfer.state, 'done')
        self.assertFalse(self.emp_dana.active)
        self.assertEqual(self.emp_dana.departure_date, planned - timedelta(days=1))
        self.assertEqual(self.emp_dana.contract_date_end, planned - timedelta(days=1))
        self.assertEqual(transfer.new_employee_id.version_ids.date_version, planned)

    def test_daily_job_isolates_failures(self):
        planned = self.today + timedelta(days=7)
        failing = self._bristol_transfer(effective_date=planned)
        failing.action_submit()
        self._as(failing, self.user_receiver).action_approve()
        working = self._transfer(self.emp_tom, effective_date=planned, dest_department_id=self.dept_packing.id)
        working.action_submit()
        self._as(working, self.user_admin).action_approve()
        # Meanwhile Dana is archived by hand: her transfer can no longer be carried out.
        self.emp_dana.with_context(no_wizard=True).action_archive()
        with freeze_time(planned):
            self.env['hr.employee.transfer']._cron_carry_out_due_transfers()
        self.assertEqual(working.state, 'done')
        self.assertEqual(failing.state, 'approved')
        self.assertFalse(failing.new_employee_id)
        self.assertTrue(any('could not be carried out' in (m.body or '') for m in failing.message_ids))
        self.assertFalse(self.env['hr.employee'].search([
            ('company_id', '=', self.bristol.id), ('name', '=', 'Dana Whitfield')]))

    def test_other_currency_requires_a_wage(self):
        transfer = self._transfer(self.emp_ivy, dest_company_id=self.rotterdam.id,
                                  dest_department_id=self.dept_rotterdam.id, approver_id=self.user_admin.id,
                                  user=self.user_admin)
        transfer = self._as(transfer, self.user_admin)
        self.assertTrue(transfer.new_contract)
        transfer.action_submit()
        with self.assertRaisesRegex(ValidationError, 'enter the new wage'):
            transfer.action_approve()
        transfer.new_wage = 2700.0
        transfer.action_approve()
        self.assertEqual(transfer.state, 'done')
        new = transfer.sudo().new_employee_id
        self.assertEqual(new.company_id, self.rotterdam)
        self.assertEqual(new.wage, 2700.0)
        self.assertEqual(new.currency_id, self.rotterdam.currency_id)

    def test_approval_warnings_for_department_manager_and_reports(self):
        self.dept_warehouse.manager_id = self.emp_dana
        transfer = self._bristol_transfer(effective_date=self.today + timedelta(days=4))
        transfer.action_submit()
        result = self._as(transfer, self.user_receiver).action_approve()
        self.assertEqual(result['tag'], 'display_notification')
        message = result['params']['message']
        self.assertIn('Warehouse', message)
        self.assertIn('without a manager', message)

    def test_employee_without_contract(self):
        # Tom has no login: his work contact belongs to Leeds only, with a bank account on it.
        contact = self.emp_tom.work_contact_id
        self.assertEqual(contact.company_id, self.leeds)
        bank = self.env['res.partner.bank'].create({
            'acc_number': 'GB94BARC10201530093459', 'partner_id': contact.id, 'allow_out_payment': False})
        self.emp_tom.bank_account_ids = [(6, 0, bank.ids)]
        transfer = self._bristol_transfer(employee=self.emp_tom, dest_manager_id=False)
        self.assertFalse(transfer.sudo().new_contract)
        self.assertFalse(transfer.sudo().had_contract)
        transfer.action_submit()
        self._as(transfer, self.user_receiver).action_approve()
        new = transfer.sudo().new_employee_id
        self.assertEqual(transfer.state, 'done')
        self.assertFalse(new.contract_date_start)
        self.assertEqual(new.company_id, self.bristol)
        self.assertFalse(new.user_id)
        # The contact is shared between both companies, so the account is linked, not copied.
        self.assertEqual(new.work_contact_id, contact)
        self.assertFalse(contact.company_id)
        self.assertEqual(new.bank_account_ids, bank)
        self.assertEqual(bank.partner_id, contact)
        self.assertFalse(bank.allow_out_payment)
        self.assertEqual(new.with_user(self.user_receiver).with_context(
            allowed_company_ids=self.bristol.ids).bank_account_ids, bank)

    def test_department_of_source_company_is_refused(self):
        transfer = self._bristol_transfer(dest_department_id=self.dept_packing.id)
        with self.assertRaisesRegex(ValidationError, 'does not belong'):
            transfer.action_submit()

    def test_archived_destination_company_fails_cleanly(self):
        planned = self.today + timedelta(days=6)
        transfer = self._transfer(self.emp_ivy, dest_company_id=self.rotterdam.id, user=self.user_admin,
                                  dest_department_id=self.dept_rotterdam.id, new_wage=2700.0,
                                  effective_date=planned)
        transfer = self._as(transfer, self.user_admin)
        transfer.action_submit()
        transfer.action_approve()
        self.assertEqual(transfer.state, 'approved')
        self.rotterdam.sudo().active = False
        with freeze_time(planned):
            self.env['hr.employee.transfer']._cron_carry_out_due_transfers()
        self.assertEqual(transfer.state, 'approved')
        self.assertTrue(self.emp_ivy.active)
        self.assertTrue(any('archived' in (m.body or '') for m in transfer.message_ids))

    def test_contract_starting_after_effective_date_is_refused(self):
        planned = self.today + timedelta(days=30)
        self.emp_mark.write({'contract_date_start': self.today + timedelta(days=40)})
        transfer = self._bristol_transfer(employee=self.emp_mark, effective_date=planned, dest_manager_id=False)
        with self.assertRaisesRegex(ValidationError, 'starts on or after the effective date'):
            transfer.action_submit()

    def _pay_restricted_to_payroll(self):
        """Contract fields restricted to a group HR Administrators lack, as Payroll does.
        With Payroll installed this is already true; otherwise it is simulated."""
        stack = ExitStack()
        Version = self.env['hr.version']
        if self.user_receiver.has_groups(Version._fields['wage'].groups or 'base.group_user'):
            for fname in ('contract_date_start', 'contract_date_end', 'contract_type_id', 'wage'):
                stack.enter_context(patch.object(Version._fields[fname], 'groups', 'base.group_system'))
        return stack

    def test_administrator_without_payroll_rights_carries_contract_over(self):
        """With Payroll, an HR Administrator who is no Payroll Officer still carries out a
        company transfer: the running contract continues in the new company unchanged."""
        transfer = self._bristol_transfer()
        transfer.action_submit()
        receiver = self._as(transfer, self.user_receiver)
        with self._pay_restricted_to_payroll():
            self.assertFalse(receiver.can_set_pay)
            receiver.action_approve()
        self.assertEqual(transfer.state, 'done')
        new = transfer.sudo().new_employee_id
        self.assertEqual(new.company_id, self.bristol)
        self.assertEqual(new.contract_date_start, self.today)
        self.assertEqual(new.wage, 3200.0)
        self.assertEqual(self.emp_dana.contract_date_end, self.today - timedelta(days=1))

    def test_new_wage_needs_payroll_rights(self):
        """A new wage or contract type is a pay decision: whoever may not edit wages on the
        employee cannot set one through a transfer either."""
        transfer = self._bristol_transfer()
        transfer.action_submit()
        receiver = self._as(transfer, self.user_receiver)
        contract_type = self.env['hr.contract.type'].search([], limit=1) or \
            self.env['hr.contract.type'].create({'name': 'Permanent'})
        with self._pay_restricted_to_payroll():
            with self.assertRaisesRegex(AccessError, 'not allowed to change wages'):
                receiver.write({'new_wage': 3900.0})
            with self.assertRaisesRegex(AccessError, 'not allowed to change wages'):
                receiver.write({'contract_type_id': contract_type.id})
            receiver.write({'new_wage': 0.0})  # leaving it unchanged is fine
        self._as(transfer, self.user_admin).write({'new_wage': 3900.0})
        self._as(transfer, self.user_receiver).action_approve()
        self.assertEqual(transfer.sudo().new_employee_id.wage, 3900.0)
