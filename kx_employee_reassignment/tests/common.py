import base64
import io
from datetime import timedelta

from PIL import Image

from odoo import fields
from odoo.tests import new_test_user
from odoo.tests.common import TransactionCase


def _png(color):
    buffer = io.BytesIO()
    Image.new('RGB', (64, 64), color).save(buffer, format='PNG')
    return base64.b64encode(buffer.getvalue())


class TransferPeopleMixin:
    """Leeds Distribution with its Bristol branch, a Rotterdam sister company paying in
    euros, and the HR people who prepare and decide moves between them."""

    @classmethod
    def _create_transfer_people(cls):
        env = cls.env
        cls.today = fields.Date.today()
        cls.hired_on = cls.today - timedelta(days=700)
        Company = env['res.company']
        cls.leeds = Company.create({'name': 'Leeds Distribution Ltd'})
        cls.bristol = Company.create({'name': 'Bristol Branch', 'parent_id': cls.leeds.id})
        euro = env.ref('base.EUR')
        euro.active = True
        cls.rotterdam = Company.create({
            'name': 'Rotterdam Logistics B.V.',
            'currency_id': euro.id if cls.leeds.currency_id != euro else env.ref('base.USD').id,
        })
        env.ref('base.USD').active = True
        all_companies = (cls.leeds | cls.bristol | cls.rotterdam).ids

        cls.user_officer = new_test_user(
            env, login='tr_officer', name='Olivia Hart', groups='hr.group_hr_user',
            company_id=cls.leeds.id, company_ids=[(6, 0, [cls.leeds.id, cls.bristol.id])])
        cls.user_admin = new_test_user(
            env, login='tr_admin', name='Henry Cole', groups='hr.group_hr_manager',
            company_id=cls.leeds.id, company_ids=[(6, 0, all_companies)])
        # Henry also sets wages. In core every HR Administrator may; once Payroll is
        # installed only Payroll Officers may, so he gets whatever this database requires.
        # Rita (the receiver) deliberately does not.
        cls.user_admin.group_ids = [(4, env.ref(xmlid).id) for xmlid in cls._pay_groups(env)]
        cls.user_receiver = new_test_user(
            env, login='tr_receiver', name='Rita Banks', groups='hr.group_hr_manager',
            company_id=cls.bristol.id, company_ids=[(6, 0, [cls.bristol.id])])
        cls.user_person = new_test_user(
            env, login='tr_person', name='Dana Whitfield', groups='base.group_user',
            company_id=cls.leeds.id, company_ids=[(6, 0, [cls.leeds.id, cls.bristol.id])])
        cls.user_plain = new_test_user(
            env, login='tr_plain', name='Paul Grant', groups='base.group_user',
            company_id=cls.leeds.id, company_ids=[(6, 0, [cls.leeds.id])])

        Department = env['hr.department']
        Job = env['hr.job']
        cls.dept_warehouse = Department.create({'name': 'Warehouse', 'company_id': cls.leeds.id})
        cls.dept_packing = Department.create({'name': 'Packing', 'company_id': cls.leeds.id})
        cls.dept_bristol = Department.create({'name': 'Bristol Operations', 'company_id': cls.bristol.id})
        cls.dept_rotterdam = Department.create({'name': 'Port Operations', 'company_id': cls.rotterdam.id})
        cls.job_supervisor = Job.create({'name': 'Warehouse Supervisor', 'company_id': cls.leeds.id})
        cls.job_site = Job.create({'name': 'Site Supervisor', 'company_id': cls.bristol.id})
        cls.tag_forklift = env['hr.employee.category'].create({'name': 'Forklift Licence'})
        cls.tag_first_aid = env['hr.employee.category'].create({'name': 'First Aider'})

        Employee = env['hr.employee']
        cls.emp_mark = Employee.create({
            'name': 'Mark Ellis', 'company_id': cls.leeds.id, 'department_id': cls.dept_warehouse.id,
            'date_version': cls.hired_on})
        cls.emp_nina = Employee.create({
            'name': 'Nina Patel', 'company_id': cls.leeds.id, 'department_id': cls.dept_packing.id,
            'date_version': cls.hired_on})
        cls.emp_grace = Employee.create({
            'name': 'Grace Hall', 'company_id': cls.bristol.id, 'department_id': cls.dept_bristol.id,
            'date_version': cls.hired_on})
        cls.emp_dana = Employee.create({
            'name': 'Dana Whitfield',
            'company_id': cls.leeds.id,
            'user_id': cls.user_person.id,
            'department_id': cls.dept_warehouse.id,
            'job_id': cls.job_supervisor.id,
            'parent_id': cls.emp_mark.id,
            'date_version': cls.hired_on,
            'contract_date_start': cls.hired_on,
            'wage': 3200.0,
            'image_1920': _png('#2a7f62'),
            'legal_name': 'Dana Louise Whitfield',
            'private_email': 'dana.whitfield@example.com',
            'private_phone': '+44 7700 900123',
            'birthday': fields.Date.to_date('1990-05-17'),
            'place_of_birth': 'York',
            'identification_id': 'QQ123456C',
            'passport_id': 'P5550123',
            'sex': 'female',
            'marital': 'married',
            'children': 2,
            'private_street': '14 Kirkstall Road',
            'private_city': 'Leeds',
            'private_zip': 'LS3 1LH',
            'emergency_contact': 'Sam Whitfield',
            'emergency_phone': '+44 7700 900456',
            'barcode': '041000777123',
            'pin': '4711',
            'category_ids': [(6, 0, [cls.tag_forklift.id, cls.tag_first_aid.id])],
        })
        cls.bank_dana = env['res.partner.bank'].create({
            'acc_number': 'GB29NWBK60161331926819',
            'partner_id': cls.emp_dana.work_contact_id.id,
            'allow_out_payment': True,
        })
        cls.emp_dana.bank_account_ids = [(6, 0, cls.bank_dana.ids)]
        cls.emp_tom = Employee.create({
            'name': 'Tom Reed', 'company_id': cls.leeds.id, 'department_id': cls.dept_warehouse.id,
            'parent_id': cls.emp_dana.id, 'date_version': cls.hired_on})
        cls.emp_ivy = Employee.create({
            'name': 'Ivy Brooks', 'company_id': cls.leeds.id, 'department_id': cls.dept_warehouse.id,
            'date_version': cls.hired_on, 'contract_date_start': cls.hired_on, 'wage': 2500.0})
        # The HR administrator is an employee too (self-approval checks).
        cls.emp_henry = Employee.create({
            'name': 'Henry Cole', 'company_id': cls.leeds.id, 'user_id': cls.user_admin.id,
            'department_id': cls.dept_packing.id, 'date_version': cls.hired_on})


    @staticmethod
    def _pay_groups(env):
        """Groups that may write wages and contract types on a version in this database."""
        Version = env['hr.version']
        return {
            xmlid for fname in ('wage', 'contract_type_id')
            for xmlid in (Version._fields[fname].groups or '').split(',') if xmlid
        }


class TransferCase(TransferPeopleMixin, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_transfer_people()

    def _transfer(self, employee, user=None, **vals):
        values = {
            'employee_id': employee.id,
            'effective_date': self.today,
            'reason': 'Reorganisation of the outbound team.',
            'approver_id': self.user_admin.id,
        }
        values.update(vals)
        return self.env['hr.employee.transfer'].with_user(user or self.user_officer).with_context(
            allowed_company_ids=(self.leeds | self.bristol).ids).create(values)

    def _as(self, transfer, user, companies=None):
        companies = companies or user.company_ids
        return transfer.with_user(user).with_context(allowed_company_ids=companies.ids)
