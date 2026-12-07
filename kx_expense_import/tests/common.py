import base64
import csv
import io

from odoo import Command

PASSWORD_SUFFIX = '#Imp26'


class ExpenseImportWorld:
    """People, categories and file builders shared by the unit tests and the tours.

    Mixed into TransactionCase or HttpCase; call _create_import_world() from
    setUpClass. Every name is fictional.
    """

    @classmethod
    def _create_import_world(cls):
        env = cls.env
        cls.company = env.company
        cls.company.name = 'Calder & Finch Trading'
        cls.usd = cls.company.currency_id
        cls.eur = env.ref('base.EUR')
        cls.eur.active = True

        def user(login, name, groups):
            return env['res.users'].with_context(no_reset_password=True).create({
                'name': name,
                'login': login,
                'password': login + PASSWORD_SUFFIX,
                'email': '%s@calderfinch.example' % login,
                'company_id': cls.company.id,
                'company_ids': [Command.set(cls.company.ids)],
                'tz': 'Europe/London',
                'group_ids': [Command.set([env.ref(group).id for group in groups])],
            })

        internal = 'base.group_user'
        cls.user_employee = user('imp_employee', 'Maya Lindqvist', [internal])
        cls.user_colleague = user('imp_colleague', 'Jonas Weber', [internal])
        cls.user_outsider = user('imp_outsider', 'Greta Holm', [internal])
        cls.user_lead = user('imp_lead', 'Owen Achterberg',
                             [internal, 'hr_expense.group_hr_expense_team_approver'])
        cls.user_coordinator = user('imp_coordinator', 'Priya Nair',
                                    [internal, 'hr_expense.group_hr_expense_user'])
        cls.user_expense_admin = user('imp_admin', 'Daniel Rocha',
                                      [internal, 'hr_expense.group_hr_expense_manager'])
        cls.user_accounts = user('imp_accounts', 'Lena Fischer',
                                 [internal, 'hr_expense.group_hr_expense_user', 'account.group_account_readonly'])
        cls.user_no_employee = user('imp_noemployee', 'Sam Porter', [internal])
        # Some databases create an employee for every new user (an auto-employee
        # add-on); this person must have none.
        cls.user_no_employee.employee_ids.unlink()
        cls.user_portal = env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Riley Customer', 'login': 'imp_portal', 'password': 'imp_portal' + PASSWORD_SUFFIX,
            'email': 'imp_portal@customer.example',
            'group_ids': [Command.set([env.ref('base.group_portal').id])],
        })

        Employee = env['hr.employee']
        cls.dept_sales = env['hr.department'].create({'name': 'Field Sales', 'company_id': cls.company.id})
        cls.dept_warehouse = env['hr.department'].create({'name': 'Warehouse', 'company_id': cls.company.id})

        def employee(name, user=None, **values):
            return Employee.create({
                'name': name,
                'user_id': user.id if user else False,
                'company_id': cls.company.id,
                'work_email': '%s@calderfinch.example' % name.lower().replace(' ', '.'),
                **values,
            })

        cls.emp_lead = employee('Owen Achterberg', cls.user_lead, department_id=cls.dept_sales.id,
                                job_title='Sales Team Lead')
        cls.dept_sales.manager_id = cls.emp_lead
        cls.emp_employee = employee('Maya Lindqvist', cls.user_employee, department_id=cls.dept_sales.id,
                                    parent_id=cls.emp_lead.id, expense_manager_id=cls.user_lead.id,
                                    job_title='Account Executive')
        cls.emp_colleague = employee('Jonas Weber', cls.user_colleague, department_id=cls.dept_sales.id,
                                     parent_id=cls.emp_lead.id, expense_manager_id=cls.user_lead.id,
                                     job_title='Account Executive')
        # Maya approves the expenses of the sales trainee (no user of his own).
        cls.emp_trainee = employee('Leo Brandt', department_id=cls.dept_sales.id,
                                   expense_manager_id=cls.user_employee.id, job_title='Sales Trainee')
        cls.emp_outsider = employee('Greta Holm', cls.user_outsider, department_id=cls.dept_warehouse.id,
                                    job_title='Warehouse Supervisor')
        cls.emp_coordinator = employee('Priya Nair', cls.user_coordinator, job_title='Office Manager')
        cls.emp_expense_admin = employee('Daniel Rocha', cls.user_expense_admin, job_title='Finance Manager')
        cls.emp_accounts = employee('Lena Fischer', cls.user_accounts, job_title='Accountant')
        # Two people with the same name, to prove name matching asks for the email.
        cls.emp_twin_a = employee('Alex Morgan', department_id=cls.dept_warehouse.id)
        cls.emp_twin_b = Employee.create({'name': 'Alex Morgan', 'company_id': cls.company.id,
                                          'work_email': 'alex.morgan2@calderfinch.example'})

        cls.cat_meals = env.ref('hr_expense.expense_product_meal')
        cls.cat_travel = env.ref('hr_expense.expense_product_travel_accommodation')
        cls.cat_mileage = env.ref('hr_expense.expense_product_mileage')
        cls.cat_mileage.with_company(cls.company).standard_price = 0.30
        (cls.cat_meals | cls.cat_travel | cls.cat_mileage).write({'supplier_taxes_id': [Command.clear()]})
        cls.vendor = env['res.partner'].create({'name': 'Rhone Valley Hotels', 'is_company': True})

    # ------------------------------------------------------------------
    # Files
    # ------------------------------------------------------------------

    HEADINGS = ['Date', 'Description', 'Category', 'Amount', 'Currency', 'Employee', 'Notes']

    @staticmethod
    def _csv(rows, delimiter=',', bom=False):
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=delimiter)
        for row in rows:
            writer.writerow(row)
        text = buffer.getvalue()
        return (('﻿' if bom else '') + text).encode('utf-8')

    @staticmethod
    def _xlsx(rows):
        import openpyxl
        book = openpyxl.Workbook()
        sheet = book.active
        for row in rows:
            sheet.append(list(row))
        buffer = io.BytesIO()
        book.save(buffer)
        return buffer.getvalue()

    @staticmethod
    def _xls(rows):
        import xlwt  # only used by the tests to write a legacy file
        book = xlwt.Workbook()
        sheet = book.add_sheet('Expenses')
        date_style = xlwt.easyxf(num_format_str='YYYY-MM-DD')
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                if hasattr(value, 'year'):
                    sheet.write(r, c, value, date_style)
                else:
                    sheet.write(r, c, value)
        buffer = io.BytesIO()
        book.save(buffer)
        return buffer.getvalue()

    def _wizard(self, content, file_name='expenses.csv', user=None, **values):
        Wizard = self.env['hr.expense.import']
        if user:
            Wizard = Wizard.with_user(user)
        return Wizard.create({
            'data_file': base64.b64encode(content),
            'file_name': file_name,
            **values,
        })

    def _messages(self, wizard):
        return [issue.message for issue in wizard.issue_ids]
