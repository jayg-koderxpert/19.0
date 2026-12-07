import base64
import io
import json

from odoo import Command, fields


class AdvanceControlCase:
    """People, accounts and a policy shared by the unit tests and the tours.

    Mixed into TransactionCase or HttpCase; call _create_advance_world() from
    setUpClass.
    """

    @classmethod
    def _create_advance_world(cls):
        env = cls.env
        cls.company = env.company
        cls.company.email = cls.company.email or 'office@harbourline.example'

        def user(login, name, groups):
            return env['res.users'].with_context(no_reset_password=True).create({
                'name': name,
                'login': login,
                'password': login + '#Adv26',
                'email': '%s@harbourline.example' % login,
                'company_id': cls.company.id,
                'company_ids': [Command.set(cls.company.ids)],
                'tz': 'Europe/London',
                'group_ids': [Command.set([env.ref(group).id for group in groups])],
            })

        internal = 'base.group_user'
        cls.user_worker = user('adv_worker', 'Nadia Brennan', [internal])
        cls.user_peer = user('adv_peer', 'Tomas Okafor', [internal])
        cls.user_outsider = user('adv_outsider', 'Greta Lund', [internal])
        cls.user_lead = user('adv_lead', 'Owen Hartley',
                             [internal, 'hr_expense.group_hr_expense_team_approver'])
        cls.user_approver = user('adv_approver', 'Priya Raman',
                                 [internal, 'hr_expense.group_hr_expense_user'])
        cls.user_expense_admin = user('adv_expense_admin', 'Daniel Moreau',
                                      [internal, 'hr_expense.group_hr_expense_manager'])
        cls.user_accountant = user('adv_accountant', 'Lena Fischer',
                                   [internal, 'account.group_account_user'])
        cls.user_hr = user('adv_hr', 'Sofia Marquez', [internal, 'hr.group_hr_user'])
        cls.user_sign = user('adv_sign_accountant', 'Marco Bellini',
                             [internal, 'account.group_account_user', 'sign.group_sign_user'])

        Employee = env['hr.employee']
        cls.department = env['hr.department'].create({
            'name': 'Field Sales', 'company_id': cls.company.id})
        cls.emp_lead = Employee.create({
            'name': 'Owen Hartley', 'user_id': cls.user_lead.id,
            'company_id': cls.company.id, 'department_id': cls.department.id,
            'job_title': 'Sales Team Lead',
        })
        cls.department.manager_id = cls.emp_lead
        cls.emp_worker = Employee.create({
            'name': 'Nadia Brennan', 'user_id': cls.user_worker.id,
            'company_id': cls.company.id, 'department_id': cls.department.id,
            'parent_id': cls.emp_lead.id, 'expense_manager_id': cls.user_lead.id,
            'job_title': 'Account Executive',
        })
        cls.emp_peer = Employee.create({
            'name': 'Tomas Okafor', 'user_id': cls.user_peer.id,
            'company_id': cls.company.id, 'department_id': cls.department.id,
            'parent_id': cls.emp_lead.id, 'expense_manager_id': cls.user_lead.id,
            'job_title': 'Account Executive',
        })
        cls.emp_outsider = Employee.create({
            'name': 'Greta Lund', 'user_id': cls.user_outsider.id,
            'company_id': cls.company.id,
        })
        cls.emp_approver = Employee.create({
            'name': 'Priya Raman', 'user_id': cls.user_approver.id,
            'company_id': cls.company.id, 'job_title': 'Finance Controller',
        })
        cls.emp_expense_admin = Employee.create({
            'name': 'Daniel Moreau', 'user_id': cls.user_expense_admin.id,
            'company_id': cls.company.id,
        })
        cls.emp_accountant = Employee.create({
            'name': 'Lena Fischer', 'user_id': cls.user_accountant.id,
            'company_id': cls.company.id, 'job_title': 'Accountant',
        })

        cls.bank_journal = env['account.journal'].search([
            *env['account.journal']._check_company_domain(cls.company),
            ('type', '=', 'bank')], limit=1)
        cls.misc_journal = env['account.journal'].search([
            *env['account.journal']._check_company_domain(cls.company),
            ('type', '=', 'general')], limit=1)
        cls.holding_account = env['account.account'].create({
            'name': 'Employee Advances (test)',
            'code': '141987',
            'account_type': 'asset_current',
            'reconcile': True,
            'company_ids': [Command.link(cls.company.id)],
        })
        cls.expense_product = env['product.product'].create({
            'name': 'Client Travel',
            'can_be_expensed': True,
            'standard_price': 0.0,
            'list_price': 0.0,
            'supplier_taxes_id': [Command.clear()],
        })

        Policy = env['hr.expense.advance.policy']
        cls.policy = Policy.search([('company_id', '=', cls.company.id)], limit=1) \
            or Policy.create({'company_id': cls.company.id})
        cls.policy.write({
            'settle_days': 30,
            'reminder_interval': 7,
            'remind_approver': True,
            'single_open_advance': True,
            'exempt_employee_ids': [Command.clear()],
            'require_signature_before_payment': False,
            'acknowledgement_template_id': env.ref(
                'kx_expense_advance_sign.advance_acknowledgement_template').id,
            'print_saved_signatures': False,
            'clear_expenses': True,
            'clearing_journal_id': cls.misc_journal.id,
            'accountant_user_id': False,
            'payroll_user_id': False,
        })

    # ------------------------------------------------------------------
    @classmethod
    def _make_advance(cls, employee=None, amount=600.0, user=None, **values):
        employee = employee or cls.emp_worker
        user = user or employee.user_id
        vals = {
            'employee_id': employee.id,
            'company_id': cls.company.id,
            'currency_id': cls.company.currency_id.id,
            'reason': 'Client visits in Leeds and Manchester',
            'line_ids': [Command.create({
                'description': 'Travel and hotel', 'quantity': 1.0, 'price_unit': amount})],
        }
        vals.update(values)
        return cls.env['hr.expense.advance'].with_user(user).create(vals).with_user(cls.env.user)

    def _submitted_advance(self, employee=None, amount=600.0):
        employee = employee or self.emp_worker
        advance = self._make_advance(employee=employee, amount=amount)
        advance.with_user(self.user_accountant).write({
            'journal_id': self.bank_journal.id, 'account_id': self.holding_account.id})
        advance.with_user(employee.user_id).action_submit()
        return advance

    def _approved_advance(self, employee=None, amount=600.0, approver=None):
        advance = self._submitted_advance(employee=employee, amount=amount)
        advance.with_user(approver or self.user_approver).action_approve()
        return advance

    def _paid_advance(self, employee=None, amount=600.0, approver=None):
        advance = self._approved_advance(employee=employee, amount=amount, approver=approver)
        advance.with_user(self.user_accountant).action_pay()
        return advance

    def _expense(self, advance, amount, name='Hotel Leeds', employee=None, **values):
        vals = {
            'name': name,
            'employee_id': (employee or advance.employee_id).id,
            'product_id': self.expense_product.id,
            'total_amount_currency': amount,
            'payment_mode': 'own_account',
            'company_id': self.company.id,
            'advance_id': advance.id,
        }
        vals.update(values)
        return self.env['hr.expense'].create(vals)

    def _approve_and_post(self, expenses):
        expenses.with_user(expenses.employee_id.user_id).action_submit()
        expenses.with_user(self.user_approver).action_approve()
        action = expenses.with_user(self.user_accountant).action_post()
        wizard = self.env['hr.expense.post.wizard'].with_user(self.user_accountant).browse(
            action['res_id']).with_context(action['context'])
        wizard.action_post_entry()
        return expenses.account_move_id

    def _account_balance(self, account, partner=None):
        domain = [('account_id', '=', account.id), ('parent_state', '=', 'posted')]
        if partner:
            domain.append(('partner_id', '=', partner.id))
        lines = self.env['account.move.line'].search(domain)
        return sum(lines.mapped('balance'))

    # ------------------------------------------------------------------
    @staticmethod
    def _signature_png():
        from PIL import Image, ImageDraw
        picture = Image.new('RGB', (300, 90), 'white')
        pen = ImageDraw.Draw(picture)
        pen.line([(10, 70), (80, 20), (150, 60), (220, 15), (290, 55)], fill='black', width=4)
        buffer = io.BytesIO()
        picture.save(buffer, format='PNG')
        return 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode()

    def _sign_values(self, request_item):
        """What the signer's browser posts: the signature and the date."""
        template = request_item.sign_request_id.template_id
        values = {}
        for item in template.sign_item_ids.filtered(lambda i: i.responsible_id == request_item.role_id):
            if item.constant:
                continue
            if item.type_id.item_type == 'signature':
                values[str(item.id)] = self._signature_png()
            else:
                values[str(item.id)] = fields.Date.today().strftime('%m/%d/%Y')
        return values

    def _json_rpc(self, url, params):
        payload = {'id': 0, 'jsonrpc': '2.0', 'method': 'call', 'params': params}
        response = self.url_open(url, data=json.dumps(payload).encode(),
                                 headers={'Content-Type': 'application/json'})
        return response.json()
