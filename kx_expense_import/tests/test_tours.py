from odoo.tests import HttpCase, tagged

from .common import ExpenseImportWorld


@tagged('post_install', '-at_install')
class TestExpenseImportTours(ExpenseImportWorld, HttpCase):
    # With several HR apps installed the navbar moves sections into "More"
    # at the default 1366 px; core hr_expense tours use this size too.
    browser_size = '1920x1080'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_import_world()

    def _imported(self, title):
        return self.env['hr.expense.import.batch'].search([('name', '=', title)])

    def test_coordinator_checks_imports_and_submits(self):
        self.start_tour('/odoo', 'expense_import_coordinator', login='imp_coordinator')
        batch = self._imported('Lyon trade fair')
        self.assertEqual(batch.expense_count, 3)
        self.assertEqual(batch.user_id, self.user_coordinator)
        self.assertEqual(batch.state, 'in_progress')
        mine = batch.expense_ids.filtered(lambda e: e.employee_id == self.emp_coordinator)
        # Priya has no expense approver: core validates her own expense at once
        self.assertEqual(mine.state, 'approved')
        self.assertEqual(set((batch.expense_ids - mine).mapped('state')), {'submitted'})
        hotel = batch.expense_ids.filtered(lambda e: e.employee_id == self.emp_employee)
        self.assertEqual(hotel.currency_id, self.eur)
        self.assertAlmostEqual(hotel.total_amount_currency, 318.40)

    def test_employee_imports_then_undoes(self):
        self.start_tour('/odoo', 'expense_import_employee', login='imp_employee')
        self.assertFalse(self.env['hr.expense.import.batch'].search([]))
        self.assertFalse(self.env['hr.expense'].search([('name', 'in', ('Train to Leeds', 'Trainee lunch'))]))

    def test_team_approver_refused_outside_the_team(self):
        self.start_tour('/odoo', 'expense_import_team_refused', login='imp_lead')
        self.assertFalse(self.env['hr.expense.import.batch'].search([]))
        self.assertFalse(self.env['hr.expense'].search([('name', 'like', 'Taxi to the')]))

    def test_user_without_employee_sees_the_reason(self):
        self.start_tour('/odoo', 'expense_import_no_employee', login='imp_noemployee')

    def test_admin_undoes_someone_elses_batch(self):
        for user, title, description in ((self.user_employee, 'Card statement September', 'Parking'),
                                         (self.user_colleague, 'Jonas receipts', 'Coffee with client')):
            content = self._csv([self.HEADINGS, ['2026-09-10', description, 'FOOD', '8.40', '', '', '']])
            self._wizard(content, user=user, batch_title=title).action_import()
        self.start_tour('/odoo', 'expense_import_admin_undo', login='imp_admin')
        self.assertFalse(self._imported('Card statement September'))
        self.assertTrue(self._imported('Jonas receipts'))
        self.assertFalse(self.env['hr.expense'].search([('name', '=', 'Parking')]))

    def test_employee_downloads_the_template(self):
        wizard = self.env['hr.expense.import'].with_user(self.user_employee).create({})
        action = wizard.action_download_template()
        self.authenticate('imp_employee', 'imp_employee#Imp26')
        response = self.url_open(action['url'])
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b'PK'))
        self.assertIn('expense_import_template.xlsx', response.headers.get('Content-Disposition', ''))
        # somebody else can fetch neither Maya's template nor her uploaded file
        wizard.data_file = 'RGF0ZSxEZXNjcmlwdGlvbgo='
        self.authenticate('imp_colleague', 'imp_colleague#Imp26')
        self.assertNotEqual(self.url_open(action['url']).status_code, 200)
        self.assertNotEqual(self.url_open(action['url'].replace('template_file', 'data_file')).status_code, 200)
