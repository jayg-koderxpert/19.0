from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from .common import ExpenseImportWorld

NOT_ALLOWED = ("You may not record expenses for %s. You can import for yourself, for employees whose "
               "expense approver you are and, as a team approver, for your team.")


@tagged('post_install', '-at_install')
class TestImportRights(ExpenseImportWorld, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_import_world()

    def _file_for(self, *people):
        rows = [self.HEADINGS]
        for index, person in enumerate(people, start=1):
            rows.append(['2026-09-%02d' % (index + 1), 'Taxi %s' % index, 'TRANS & ACC', str(10 + index), '',
                         person, ''])
        return self._csv(rows)

    def _import(self, user, *people, **values):
        wizard = self._wizard(self._file_for(*people), user=user, **values)
        wizard.action_import()
        return wizard

    def _batch(self):
        return self.env['hr.expense.import.batch'].search([], order='id desc', limit=1)

    # ------------------------------------------------------------------
    # Who may import for whom
    # ------------------------------------------------------------------

    def test_employee_for_self_and_for_the_trainee_she_approves(self):
        wizard = self._import(self.user_employee, '', 'Leo Brandt')
        self.assertFalse(wizard.issue_ids, self._messages(wizard))
        batch = self._batch()
        self.assertEqual(batch.expense_ids.employee_id, self.emp_employee | self.emp_trainee)
        self.assertEqual(batch.user_id, self.user_employee)

    def test_employee_refused_for_a_colleague(self):
        wizard = self._import(self.user_employee, 'jonas.weber@calderfinch.example', '')
        self.assertEqual(self._messages(wizard), [NOT_ALLOWED % 'Jonas Weber'])
        self.assertEqual(wizard.issue_ids.row_number, 2)
        self.assertFalse(self.env['hr.expense'].search([('import_batch_id', '!=', False)]))

    def test_team_approver_for_the_team_not_for_others(self):
        wizard = self._import(self.user_lead, 'Maya Lindqvist', 'Jonas Weber', '')
        self.assertFalse(wizard.issue_ids, self._messages(wizard))
        self.assertEqual(self._batch().expense_count, 3)
        wizard = self._import(self.user_lead, 'Greta Holm')
        self.assertEqual(self._messages(wizard), [NOT_ALLOWED % 'Greta Holm'])

    def test_rights_reported_alongside_other_problems(self):
        content = self._csv([self.HEADINGS, ['yesterday', 'Taxi', 'TRANS & ACC', '10', '', 'Greta Holm', '']])
        wizard = self._wizard(content, user=self.user_employee)
        wizard.action_check()
        self.assertEqual(len(wizard.issue_ids), 2)
        self.assertIn(NOT_ALLOWED % 'Greta Holm', self._messages(wizard))

    def test_all_approver_for_anyone_of_the_company(self):
        wizard = self._import(self.user_coordinator, 'Greta Holm', 'Maya Lindqvist', 'Leo Brandt')
        self.assertFalse(wizard.issue_ids, self._messages(wizard))
        self.assertEqual(self._batch().employee_count, 3)

    def test_employee_of_another_company_is_not_found(self):
        other = self.env['res.company'].create({'name': 'Finch Logistics GmbH'})
        self.env['hr.employee'].create({'name': 'Karl Busch', 'company_id': other.id,
                                        'work_email': 'karl.busch@finch.example'})
        self.user_coordinator.company_ids |= other
        wizard = self._import(self.user_coordinator, 'karl.busch@finch.example')
        self.assertEqual(self._messages(wizard),
                         ['No employee of Calder & Finch Trading with this work email or name.'])

    def test_user_without_employee_is_told_why(self):
        wizard = self.env['hr.expense.import'].with_user(self.user_no_employee).create({})
        self.assertIn('You are not linked to an employee in Calder & Finch Trading', wizard.blocking_reason)
        wizard = self._wizard(self._file_for(''), user=self.user_no_employee)
        with self.assertRaises(UserError):
            wizard.action_check()
        # an employee user has no blocking reason
        self.assertFalse(self.env['hr.expense.import'].with_user(self.user_employee).create({}).blocking_reason)

    def test_import_window_is_private_to_its_creator(self):
        wizard = self._wizard(self._file_for('Greta Holm'), user=self.user_employee)
        wizard.action_check()
        self.assertEqual(len(wizard.issue_ids), 1)
        self.env.invalidate_all()
        for other in (self.user_colleague, self.user_coordinator):
            with self.assertRaises(AccessError):
                wizard.with_user(other).read(['data_file'])
            with self.assertRaises(AccessError):
                wizard.issue_ids.with_user(other).read(['message'])
        self.assertEqual(wizard.with_user(self.user_employee).issue_ids.message, NOT_ALLOWED % 'Greta Holm')

    def test_portal_user_has_no_access(self):
        with self.assertRaises(AccessError):
            self.env['hr.expense.import'].with_user(self.user_portal).create({})
        with self.assertRaises(AccessError):
            self.env['hr.expense.import.batch'].with_user(self.user_portal).search([])

    # ------------------------------------------------------------------
    # Batch visibility
    # ------------------------------------------------------------------

    def test_batch_visibility_per_role(self):
        self._import(self.user_employee, '')
        maya_batch = self._batch()
        self._import(self.user_colleague, 'Jonas Weber')
        jonas_batch = self._batch()
        self.assertNotEqual(jonas_batch, maya_batch)
        Batch = self.env['hr.expense.import.batch']
        self.assertEqual(Batch.with_user(self.user_employee).search([]), maya_batch)
        self.assertEqual(Batch.with_user(self.user_lead).search([]), Batch)
        self.assertEqual(Batch.with_user(self.user_coordinator).search([]), maya_batch | jonas_batch)
        self.assertEqual(Batch.with_user(self.user_expense_admin).search([]), maya_batch | jonas_batch)
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            jonas_batch.with_user(self.user_employee).read(['name'])
        # all approvers read every batch but cannot rename someone else's
        with self.assertRaises(AccessError):
            jonas_batch.with_user(self.user_coordinator).write({'name': 'Renamed'})
        maya_batch.with_user(self.user_employee).write({'name': 'My September taxis'})
        self.assertEqual(maya_batch.name, 'My September taxis')
        # expense list filter and group-by work on the new field
        groups = self.env['hr.expense'].with_user(self.user_coordinator)._read_group(
            [('import_batch_id', '!=', False)], ['import_batch_id'], ['__count'])
        self.assertEqual(len(groups), 2)

    def test_batches_stay_in_their_company(self):
        self._import(self.user_coordinator, '')
        batch = self._batch()
        other = self.env['res.company'].create({'name': 'Finch Logistics GmbH'})
        self.user_coordinator.company_ids |= other
        Batch = self.env['hr.expense.import.batch'].with_user(self.user_coordinator)
        self.assertEqual(Batch.with_company(other).with_context(allowed_company_ids=[other.id]).search([]),
                         Batch.browse())
        self.assertEqual(Batch.search([]), batch)

    # ------------------------------------------------------------------
    # Submit, status and undo
    # ------------------------------------------------------------------

    def test_submit_status_and_done(self):
        self._import(self.user_lead, 'Maya Lindqvist', 'Jonas Weber')
        batch = self._batch()
        self.assertEqual(batch.state, 'draft')
        batch.with_user(self.user_lead).action_submit_expenses()
        self.assertEqual(set(batch.expense_ids.mapped('state')), {'submitted'})
        self.assertEqual(batch.state, 'in_progress')
        with self.assertRaises(UserError):
            batch.with_user(self.user_lead).action_submit_expenses()
        batch.expense_ids.with_user(self.user_lead)._do_refuse('Not a business trip')
        self.assertEqual(batch.state, 'done')

    def test_undo_by_the_importer_while_draft(self):
        self._import(self.user_employee, '', 'Leo Brandt')
        batch = self._batch()
        expenses = batch.expense_ids
        self.assertTrue(batch.with_user(self.user_employee).can_undo)
        batch.with_user(self.user_employee).action_undo_import()
        self.assertFalse(batch.exists())
        self.assertFalse(expenses.exists())

    def test_undo_refused_once_an_expense_moved_on(self):
        self._import(self.user_employee, '', 'Leo Brandt')
        batch = self._batch()
        own = batch.expense_ids.filtered(lambda e: e.employee_id == self.emp_employee)
        own.with_user(self.user_employee).action_submit()
        self.assertFalse(batch.with_user(self.user_employee).can_undo)
        with self.assertRaises(UserError) as caught:
            batch.with_user(self.user_employee).action_undo_import()
        self.assertIn('Taxi 1 (Maya Lindqvist, Submitted)', caught.exception.args[0])
        self.assertTrue(batch.exists())
        self.assertEqual(len(batch.expense_ids), 2)

    def test_undo_by_someone_else_needs_the_administrator(self):
        self._import(self.user_employee, '')
        batch = self._batch()
        self.assertFalse(batch.with_user(self.user_coordinator).can_undo)
        with self.assertRaises(UserError):
            batch.with_user(self.user_coordinator).action_undo_import()
        self.assertTrue(batch.with_user(self.user_expense_admin).can_undo)
        batch.with_user(self.user_expense_admin).action_undo_import()
        self.assertFalse(batch.exists())

    def test_batch_with_expenses_is_not_deleted_directly(self):
        self._import(self.user_employee, '')
        batch = self._batch()
        with self.assertRaises(UserError):
            batch.with_user(self.user_expense_admin).unlink()
        self.assertTrue(batch.exists())

    def test_open_expenses_action(self):
        self._import(self.user_employee, '', 'Leo Brandt')
        batch = self._batch()
        action = batch.with_user(self.user_employee).action_open_expenses()
        self.assertEqual(action['domain'], [('import_batch_id', '=', batch.id)])
        self.assertEqual(self.env['hr.expense'].with_user(self.user_employee).search_count(action['domain']), 2)
