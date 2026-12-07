import datetime
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from .common import ExpenseImportWorld


@tagged('post_install', '-at_install')
class TestImportChecks(ExpenseImportWorld, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_import_world()

    def _expenses(self, wizard_or_batches=None):
        return self.env['hr.expense'].search([('import_batch_id', '!=', False)])

    # ------------------------------------------------------------------
    # Happy paths
    # ------------------------------------------------------------------

    def test_trade_fair_file_creates_expenses_in_batches(self):
        content = self._xlsx([
            ['Date', 'Description', 'Category', 'Amount', 'Quantity', 'Currency', 'Employee', 'Notes', 'Group'],
            [datetime.datetime(2026, 9, 14), 'Hotel Lyon, 2 nights', 'TRANS & ACC', 318.40, None, 'EUR',
             'maya.lindqvist@calderfinch.example', 'Fair week', 'Lyon fair'],
            [datetime.datetime(2026, 9, 15), 'Client dinner', 'Meals', '86,50', None, 'EUR',
             'Jonas Weber', None, 'Lyon fair'],
            [datetime.datetime(2026, 9, 16), 'Drive to the fair', 'MIL', None, 412, None,
             'Jonas Weber', None, 'Lyon fair'],
            [datetime.datetime(2026, 9, 18), 'Taxi to the office', 'FOOD', 23, None, None,
             'Priya Nair', None, None],
        ])
        wizard = self._wizard(content, 'lyon_fair.xlsx', user=self.user_coordinator,
                              batch_title='September odds and ends')
        action = wizard.action_import()
        self.assertFalse(wizard.issue_ids, self._messages(wizard))
        batches = self.env['hr.expense.import.batch'].search([])
        self.assertEqual(sorted(batches.mapped('name')), ['Lyon fair', 'September odds and ends'])
        self.assertEqual(action['res_model'], 'hr.expense.import.batch')
        self.assertEqual(set(action['domain'][0][2]), set(batches.ids))

        lyon = batches.filtered(lambda b: b.name == 'Lyon fair')
        self.assertEqual(lyon.expense_count, 3)
        self.assertEqual(lyon.employee_count, 2)
        self.assertEqual(lyon.user_id, self.user_coordinator)
        self.assertEqual(lyon.state, 'draft')
        self.assertEqual(len(lyon.file_checksum), 64)
        hotel = lyon.expense_ids.filtered(lambda e: e.name == 'Hotel Lyon, 2 nights')
        self.assertEqual(hotel.employee_id, self.emp_employee)
        self.assertEqual(hotel.currency_id, self.eur)
        self.assertAlmostEqual(hotel.total_amount_currency, 318.40)
        self.assertEqual(hotel.description, 'Fair week')
        self.assertEqual(hotel.state, 'draft')
        self.assertEqual(hotel.create_uid, self.user_coordinator)
        dinner = lyon.expense_ids.filtered(lambda e: e.name == 'Client dinner')
        self.assertAlmostEqual(dinner.total_amount_currency, 86.50)
        mileage = lyon.expense_ids.filtered(lambda e: e.product_id == self.cat_mileage)
        self.assertEqual(mileage.quantity, 412)
        self.assertEqual(mileage.currency_id, self.usd)
        self.assertAlmostEqual(mileage.total_amount_currency, 123.60)
        self.assertIn('€', lyon.currency_totals)
        self.assertIn('$', lyon.currency_totals)
        self.assertTrue(lyon.message_ids.filtered(lambda m: 'lyon_fair.xlsx' in (m.body or '')))

    def test_check_only_creates_nothing_and_summarises(self):
        content = self._csv([self.HEADINGS, ['2026-09-14', 'Train to Leeds', 'TRANS & ACC', '64.20', 'USD', '', '']])
        wizard = self._wizard(content, user=self.user_employee)
        wizard.action_check()
        self.assertEqual(wizard.state, 'ready')
        self.assertIn('1 expenses for 1 employees', wizard.summary)
        self.assertFalse(self._expenses())
        self.assertFalse(self.env['hr.expense.import.batch'].search([]))

    def test_semicolon_csv_with_day_first_dates(self):
        content = self._csv([['Datum', 'Description', 'Category', 'Amount'],
                             ['03/04/2026', 'Parking', 'TRANS & ACC', '12,00']], delimiter=';', bom=True)
        wizard = self._wizard(content, user=self.user_employee, date_order='day_first')
        wizard.action_check()
        # 'Datum' is not a heading this module knows: reported, not silently ignored
        self.assertEqual(wizard.state, 'problems')
        self.assertIn('Required column missing: Date.', self._messages(wizard))
        content = content.replace('Datum'.encode(), b'date')
        wizard = self._wizard(content, user=self.user_employee, date_order='day_first')
        wizard.action_import()
        expense = self._expenses()
        self.assertEqual(expense.date, fields.Date.to_date('2026-04-03'))
        self.assertAlmostEqual(expense.total_amount_currency, 12.0)
        self.assertEqual(expense.employee_id, self.emp_employee)

    def test_submit_after_import_goes_through_core(self):
        content = self._csv([self.HEADINGS, ['2026-09-14', 'Train to Leeds', 'TRANS & ACC', '64.20', '', '', '']])
        wizard = self._wizard(content, user=self.user_employee, submit_after_import=True)
        wizard.action_import()
        expense = self._expenses()
        self.assertEqual(expense.state, 'submitted')
        self.assertEqual(expense.manager_id, self.user_lead)
        self.assertEqual(expense.import_batch_id.state, 'in_progress')

    def test_company_paid_row_with_vendor_analytic_and_account(self):
        self.env.ref('base.group_user').implied_ids = [Command.link(self.env.ref('analytic.group_analytic_accounting').id)]
        plan = self.env['account.analytic.plan'].create({'name': 'Projects'})
        project = self.env['account.analytic.account'].create({
            'name': 'Lyon Trade Fair', 'code': 'FAIR-LYO', 'plan_id': plan.id})
        account = self.env['account.account'].create({
            'name': 'Trade fair costs', 'code': '623100', 'account_type': 'expense'})
        content = self._csv([
            ['Date', 'Description', 'Category', 'Amount', 'Paid By', 'Vendor', 'Analytic', 'Account'],
            ['2026-09-14', 'Hotel block booking', 'TRANS & ACC', '1240.00', 'Company', 'Rhone Valley Hotels',
             'FAIR-LYO', '623100'],
        ])
        wizard = self._wizard(content, user=self.user_accounts)
        wizard.action_import()
        self.assertFalse(wizard.issue_ids, self._messages(wizard))
        expense = self._expenses()
        self.assertEqual(expense.payment_mode, 'company_account')
        self.assertEqual(expense.vendor_id, self.vendor)
        self.assertEqual(expense.analytic_distribution, {str(project.id): 100.0})
        self.assertEqual(expense.account_id, account)

    # ------------------------------------------------------------------
    # Problems
    # ------------------------------------------------------------------

    def test_every_problem_listed_at_once_and_nothing_created(self):
        future = fields.Date.to_string(fields.Date.context_today(self.env['hr.expense.import']) + datetime.timedelta(days=10))
        content = self._csv([
            ['Date', 'Description', 'Category', 'Amount', 'Quantity', 'Currency', 'Employee', 'Paid By', 'Vendor', 'Colour'],
            ['2026-09-14', 'Fine line', 'TRANS & ACC', '20', '', '', '', '', '', ''],
            ['14th of Sept', 'Bad date', 'TRANS & ACC', '20', '', '', '', '', '', ''],
            [future, 'Future', 'TRANS & ACC', '20', '', '', '', '', '', ''],
            ['2026-09-14', '', 'Gadgets', '20', '', '', '', '', '', ''],
            ['2026-09-14', 'No amount', 'TRANS & ACC', '', '', '', '', '', '', ''],
            ['2026-09-14', 'Negative', 'TRANS & ACC', '-5', '', '', '', '', '', ''],
            ['2026-09-14', 'Mileage with amount', 'MIL', '30', '100', 'EUR', '', '', '', ''],
            ['2026-09-14', 'Unknown person', 'TRANS & ACC', '20', '', '', 'Nobody Known', '', '', ''],
            ['2026-09-14', 'Twin', 'TRANS & ACC', '20', '', '', 'Alex Morgan', '', '', ''],
            ['2026-09-14', 'Vendor on own expense', 'TRANS & ACC', '20', '', '', '', 'Employee', 'Rhone Valley Hotels', ''],
            ['2026-09-14', 'Odd payer', 'TRANS & ACC', '20', '', 'XYZ', '', 'Friend', '', ''],
            ['2026-09-14', 'Ambiguous', 'TRANS & ACC', '1.250', '0', '', '', '', '', ''],
        ])
        wizard = self._wizard(content, user=self.user_coordinator)
        wizard.action_import()
        self.assertEqual(wizard.state, 'problems')
        self.assertFalse(self._expenses())
        found = {(issue.row_number, issue.column, issue.message) for issue in wizard.issue_ids}
        rows_with_problems = {issue.row_number for issue in wizard.issue_ids}
        self.assertNotIn(2, rows_with_problems)
        expected_rows = {1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13}
        self.assertEqual(rows_with_problems, expected_rows)
        messages = self._messages(wizard)
        self.assertTrue(any(m.startswith('Unknown column') for m in messages))
        self.assertIn((4, 'Date', 'The date is in the future.'), found)
        self.assertIn((5, 'Description', 'A description is required.'), found)
        self.assertTrue(any(r == 5 and c == 'Category' for r, c, _m in found))
        self.assertIn((6, 'Amount', 'An amount (total including taxes) is required.'), found)
        self.assertIn((7, 'Amount', 'The amount must be more than zero.'), found)
        self.assertIn((8, 'Amount', 'This category has a fixed cost; leave Amount empty and use Quantity.'), found)
        self.assertIn((8, 'Currency', 'This category has a fixed cost, which is always in USD.'), found)
        self.assertTrue(any(r == 9 and c == 'Employee' for r, c, _m in found))
        self.assertIn((10, 'Employee', 'Several employees have this name; use their work email.'), found)
        self.assertIn((11, 'Vendor', 'A vendor can only be given for an expense paid by the company.'), found)
        self.assertIn((12, 'Paid By', 'Use Employee or Company.'), found)
        self.assertIn((12, 'Currency', 'No active currency with this code.'), found)
        self.assertIn((13, 'Quantity', 'The quantity must be more than zero.'), found)
        # '1.250' is read with the English decimal point: 1.25, not a problem
        self.assertFalse(any(r == 13 and c == 'Amount' for r, c, _m in found))

    def test_twin_resolved_by_email(self):
        content = self._csv([self.HEADINGS, ['2026-09-14', 'Pallet straps', 'TRANS & ACC', '19.99', '',
                                             'ALEX.MORGAN2@calderfinch.example', '']])
        wizard = self._wizard(content, user=self.user_coordinator)
        wizard.action_import()
        self.assertEqual(self._expenses().employee_id, self.emp_twin_b)

    def test_missing_heading_is_the_only_problem(self):
        content = self._csv([['Date', 'Amount', 'Colour'], ['nonsense', '-1', 'red']])
        wizard = self._wizard(content, user=self.user_employee)
        wizard.action_check()
        self.assertEqual(self._messages(wizard), ['Required column missing: Description, Category.'])

    def test_headings_only_empty_and_wrong_files(self):
        cases = [
            (self._csv([self.HEADINGS]), 'expenses.csv', 'The file has headings but no expense rows.'),
            (b'', 'expenses.csv', 'The file is empty.'),
            (b'\n\n ,,\n', 'expenses.csv', 'The file is empty.'),
            (b'PK\x03\x04 broken', 'expenses.xlsx',
             'The file could not be read as a spreadsheet. It may be damaged, password-protected, '
             'or saved with the wrong extension.'),
            (b'Date', 'expenses.pdf', 'Only .xlsx, .xls and .csv files can be imported.'),
        ]
        for content, name, message in cases:
            with self.subTest(name=name, message=message):
                if not content:
                    wizard = self.env['hr.expense.import'].with_user(self.user_employee).create({
                        'data_file': False, 'file_name': name})
                    with self.assertRaises(UserError):
                        wizard.action_check()
                    continue
                wizard = self._wizard(content, name, user=self.user_employee)
                wizard.action_check()
                self.assertEqual(self._messages(wizard), [message])

    def test_duplicate_heading_and_heading_synonyms(self):
        content = self._csv([['date', 'DESCRIPTION', 'category', 'Total Amount', 'Amount'],
                             ['2026-09-14', 'Lunch', 'FOOD', '12', '12']])
        wizard = self._wizard(content, user=self.user_employee)
        wizard.action_check()
        self.assertEqual(self._messages(wizard), ['This column appears twice.'])
        self.assertEqual(wizard.issue_ids.column, 'Amount')

    def test_analytic_and_account_columns_need_rights(self):
        content = self._csv([['Date', 'Description', 'Category', 'Amount', 'Analytic', 'Account'],
                             ['2026-09-14', 'Lunch', 'FOOD', '12', 'Anything', '600000']])
        wizard = self._wizard(content, user=self.user_employee)
        wizard.action_check()
        messages = self._messages(wizard)
        self.assertIn('Analytic accounting is not enabled for you; remove the Analytic column.', messages)
        self.assertIn('Only users with accounting access can choose the expense account; remove the Account column.',
                      messages)
        self.assertEqual(len(messages), 2)

    def test_unknown_account_code_for_accountant(self):
        content = self._csv([['Date', 'Description', 'Category', 'Amount', 'Account'],
                             ['2026-09-14', 'Lunch', 'FOOD', '12', '0999999']])
        wizard = self._wizard(content, user=self.user_accounts)
        wizard.action_check()
        self.assertEqual(self._messages(wizard), ['No expense account with this code in Calder & Finch Trading.'])

    # ------------------------------------------------------------------
    # Duplicates
    # ------------------------------------------------------------------

    def test_duplicate_rows_inside_the_file(self):
        row = ['2026-09-14', 'Lunch', 'FOOD', '12.00', '', '', '']
        content = self._csv([self.HEADINGS, row, list(row)])
        wizard = self._wizard(content, user=self.user_employee, allow_duplicates=True)
        wizard.action_check()
        self.assertEqual(self._messages(wizard), ['Same employee, date, category and amount as row 2.'])
        self.assertEqual(wizard.issue_ids.row_number, 3)

    def test_existing_expense_and_same_file_refused_unless_allowed(self):
        self.env['hr.expense'].with_user(self.user_employee).create({
            'name': 'Lunch typed by hand', 'product_id': self.cat_meals.id, 'date': '2026-09-14',
            'total_amount_currency': 12.0, 'employee_id': self.emp_employee.id})
        content = self._csv([self.HEADINGS, ['2026-09-14', 'Lunch', 'FOOD', '12.00', '', '', ''],
                             ['2026-09-15', 'Lunch', 'FOOD', '14.00', '', '', '']])
        wizard = self._wizard(content, user=self.user_employee)
        wizard.action_import()
        self.assertEqual(len(wizard.issue_ids), 1)
        self.assertIn('Looks like an existing expense: Lunch typed by hand of 2026-09-14', wizard.issue_ids.message)

        wizard = self._wizard(content, user=self.user_employee, allow_duplicates=True)
        wizard.action_import()
        batch = self.env['hr.expense.import.batch'].search([])
        self.assertEqual(batch.expense_count, 2)

        # the very same file again: refused, naming the batch
        wizard = self._wizard(content, user=self.user_employee)
        wizard.action_check()
        self.assertTrue(any('This file was already imported as %s' % batch.name in m for m in self._messages(wizard)))

    def test_same_file_of_someone_else_is_refused_without_naming_it(self):
        content = self._csv([self.HEADINGS, ['2026-09-20', 'Stationery', 'FOOD', '9.90', '', '', '']])
        self._wizard(content, user=self.user_colleague).action_import()
        wizard = self._wizard(content, user=self.user_employee)
        wizard.action_check()
        messages = self._messages(wizard)
        self.assertEqual(messages, [
            "This file was already imported in this company by someone else. Tick 'Allow Likely "
            "Duplicates' to import it again."])

    # ------------------------------------------------------------------
    # Core refusals roll everything back
    # ------------------------------------------------------------------

    def test_core_refusal_rolls_back_the_whole_import(self):
        content = self._csv([self.HEADINGS, ['2026-09-14', 'Lunch', 'FOOD', '12', '', '', ''],
                             ['2026-09-15', 'Refused by core', 'FOOD', '14', '', '', '']])
        Expense = type(self.env['hr.expense'])
        original = Expense.create

        def create(records, vals_list):
            names = [vals.get('name') for vals in (vals_list if isinstance(vals_list, list) else [vals_list])]
            if 'Refused by core' in names:
                raise ValidationError("A rule this module does not know about.")
            return original(records, vals_list)

        wizard = self._wizard(content, user=self.user_employee)
        with patch.object(Expense, 'create', create), self.assertRaises(UserError) as caught:
            wizard.action_import()
        self.assertIn('Odoo refused row 3', caught.exception.args[0])
        self.assertIn('A rule this module does not know about.', caught.exception.args[0])
        self.assertFalse(self._expenses())
        self.assertFalse(self.env['hr.expense.import.batch'].search([]))

    def test_template_lists_the_company_categories(self):
        import base64
        import io
        import openpyxl
        wizard = self.env['hr.expense.import'].with_user(self.user_employee).create({})
        action = wizard.action_download_template()
        self.assertEqual(action['type'], 'ir.actions.act_url')
        self.assertIn('field=template_file', action['url'])
        book = openpyxl.load_workbook(io.BytesIO(base64.b64decode(wizard.template_file)), read_only=True)
        self.assertEqual(book.sheetnames, ['Expenses', 'Categories', 'Notes'])
        headings = next(book['Expenses'].iter_rows(values_only=True))
        self.assertEqual(headings[:4], ('Date', 'Description', 'Category', 'Amount'))
        codes = {row[0] for row in book['Categories'].iter_rows(min_row=2, values_only=True)}
        self.assertTrue({'FOOD', 'MIL', 'TRANS & ACC'} <= codes)
        mileage = [row for row in book['Categories'].iter_rows(min_row=2, values_only=True) if row[0] == 'MIL']
        self.assertAlmostEqual(mileage[0][2], 0.30)
        # the template itself imports cleanly once its example row is kept
        example = list(book['Expenses'].iter_rows(values_only=True))
        book.close()
        content = self._xlsx(example)
        new_wizard = self._wizard(content, 'template.xlsx', user=self.user_employee)
        new_wizard.action_check()
        self.assertEqual(new_wizard.state, 'ready', self._messages(new_wizard))
