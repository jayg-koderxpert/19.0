from datetime import timedelta

from odoo import fields
from odoo.tests import new_test_user
from odoo.tests.common import TransactionCase

OFFICER = 'kx_equipment_request.group_equipment_request_officer'
ADMIN = 'kx_equipment_request.group_equipment_request_admin'


class EquipmentPeopleMixin:
    """A small software company: a team lead with two developers, a sales
    team with its own manager, a warehouse hand without a login, two IT
    people (one with Inventory rights, one without) and an administrator."""

    @classmethod
    def _create_equipment_world(cls):
        env = cls.env
        cls.company = env.company
        user = 'base.group_user'
        cls.user_admin = new_test_user(env, login='eqt_admin', groups=f'{user},{ADMIN}', name='Harper Lane')
        cls.user_it = new_test_user(env, login='eqt_it', groups=f'{user},{OFFICER},stock.group_stock_user',
                                    name='Ivo Martins')
        cls.user_it_nostock = new_test_user(env, login='eqt_it_nostock', groups=f'{user},{OFFICER}',
                                            name='Nadia Costa')
        cls.user_manager = new_test_user(env, login='eqt_manager', groups=user, name='Maya Chen')
        cls.user_dev = new_test_user(env, login='eqt_dev', groups=user, name='Daniel Brooks')
        cls.user_peer = new_test_user(env, login='eqt_peer', groups=user, name='Priya Shah')
        cls.user_other_manager = new_test_user(env, login='eqt_other_manager', groups=user, name='Greta Holm')
        cls.user_other = new_test_user(env, login='eqt_other', groups=user, name='Oscar Lind')

        Employee = env['hr.employee']
        cls.emp_admin = Employee.create({'name': 'Harper Lane', 'user_id': cls.user_admin.id})
        cls.emp_it = Employee.create({'name': 'Ivo Martins', 'user_id': cls.user_it.id})
        cls.dept_dev = env['hr.department'].create({'name': 'Product Development'})
        cls.emp_manager = Employee.create({
            'name': 'Maya Chen', 'user_id': cls.user_manager.id, 'department_id': cls.dept_dev.id})
        cls.dept_dev.manager_id = cls.emp_manager
        cls.emp_dev = Employee.create({
            'name': 'Daniel Brooks', 'user_id': cls.user_dev.id,
            'department_id': cls.dept_dev.id, 'parent_id': cls.emp_manager.id})
        cls.emp_peer = Employee.create({
            'name': 'Priya Shah', 'user_id': cls.user_peer.id,
            'department_id': cls.dept_dev.id, 'parent_id': cls.emp_manager.id})
        cls.dept_sales = env['hr.department'].create({'name': 'Sales'})
        cls.emp_other_manager = Employee.create({
            'name': 'Greta Holm', 'user_id': cls.user_other_manager.id, 'department_id': cls.dept_sales.id})
        cls.dept_sales.manager_id = cls.emp_other_manager
        cls.emp_other = Employee.create({
            'name': 'Oscar Lind', 'user_id': cls.user_other.id,
            'department_id': cls.dept_sales.id, 'parent_id': cls.emp_other_manager.id})
        cls.dept_floor = env['hr.department'].create({'name': 'Warehouse Floor'})
        cls.emp_floor = Employee.create({'name': 'Sam Reyes', 'department_id': cls.dept_floor.id})

        Category = env['maintenance.equipment.category']
        cls.cat_laptop = Category.create({'name': 'Laptops', 'technician_user_id': cls.user_it.id})
        cls.cat_monitor = Category.create({'name': 'Monitors', 'technician_user_id': False})
        Equipment = env['maintenance.equipment']
        cls.laptop_free = Equipment.create({
            'name': 'ThinkPad T14', 'category_id': cls.cat_laptop.id, 'model': 'T14 Gen 4',
            'serial_no': 'QA-LT-1001', 'equipment_assign_to': 'employee'})
        cls.laptop_spare = Equipment.create({
            'name': 'ThinkPad T14', 'category_id': cls.cat_laptop.id, 'model': 'T14 Gen 4',
            'serial_no': 'QA-LT-1002', 'equipment_assign_to': 'employee'})
        cls.laptop_old = Equipment.create({
            'name': 'Latitude 5420', 'category_id': cls.cat_laptop.id, 'model': 'Latitude 5420',
            'serial_no': 'QA-LT-0900', 'equipment_assign_to': 'employee', 'employee_id': cls.emp_dev.id})
        cls.laptop_peer = Equipment.create({
            'name': 'Latitude 5420', 'category_id': cls.cat_laptop.id, 'serial_no': 'QA-LT-0901',
            'equipment_assign_to': 'employee', 'employee_id': cls.emp_peer.id})
        cls.monitor_free = Equipment.create({
            'name': 'Dell U2723QE', 'category_id': cls.cat_monitor.id, 'model': 'U2723QE',
            'serial_no': 'QA-MN-2001', 'equipment_assign_to': 'employee'})

        cls.warehouse = env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.stock_location = cls.warehouse.lot_stock_id
        cls.headset = env['product.product'].create({
            'name': 'USB Headset', 'type': 'consu', 'is_storable': True})
        cls.cable = env['product.product'].create({
            'name': 'USB-C Cable', 'type': 'consu', 'is_storable': True})
        cls.service = env['product.product'].create({'name': 'Onboarding Session', 'type': 'service'})
        env['stock.quant']._update_available_quantity(cls.headset, cls.stock_location, 10)
        env['stock.quant']._update_available_quantity(cls.cable, cls.stock_location, 3)

        cls.policy = env['equipment.request.policy']._get_for_company(cls.company)
        cls.policy.write({'approval_required': True, 'default_it_user_id': cls.user_it_nostock.id})
        cls.next_week = fields.Date.today() + timedelta(days=7)


class EquipmentCase(EquipmentPeopleMixin, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_equipment_world()

    def _request(self, user, employee=None, lines=None, **extra):
        vals = {
            'employee_id': (employee or user.employee_id).id,
            'date_needed': self.next_week,
            'reason': 'Starts on the payments project next week.',
            'line_ids': [(0, 0, line) for line in (lines or [
                {'kind': 'equipment', 'category_id': self.cat_laptop.id, 'description': '14-inch, Linux'},
            ])],
        }
        vals.update(extra)
        return self.env['equipment.request'].with_user(user).create(vals)

    def _approved(self, lines=None, employee=None, requester=None):
        requester = requester or self.user_dev
        request = self._request(requester, employee=employee, lines=lines)
        request.action_submit()
        approver = request.approver_id or self.user_admin
        request.with_user(approver).action_approve()
        self.assertEqual(request.state, 'approved')
        return request

    def _assign(self, line, unit, user=None, **kwargs):
        wizard = self.env['equipment.request.unit.assign.wizard'].with_user(user or self.user_it).create({
            'line_id': line.id, 'equipment_id': unit.id, **kwargs})
        return wizard.action_assign()

    def _record_outcome(self, line, outcome, note=False, user=None):
        wizard = self.env['equipment.request.line.outcome.wizard'].with_user(user or self.user_it).create({
            'line_id': line.id, 'outcome': outcome, 'note': note})
        return wizard.action_confirm()
