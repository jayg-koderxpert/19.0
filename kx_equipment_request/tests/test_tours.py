from odoo.tests import HttpCase, tagged

from .common import EquipmentPeopleMixin


@tagged('post_install', '-at_install')
class TestEquipmentTours(EquipmentPeopleMixin, HttpCase):
    # A desktop-width browser: with several HR apps installed, Odoo's
    # navbar moves sections such as Configuration into its "More" menu
    # at the default 1366 px, which these tours do not expect.
    browser_size = '1920x1080'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_equipment_world()

    def _submitted(self, user, lines):
        request = self.env['equipment.request'].with_user(user).create({
            'employee_id': user.employee_id.id,
            'date_needed': self.next_week,
            'reason': 'Moving to the payments squad next week.',
            'line_ids': [(0, 0, line) for line in lines],
        })
        request.action_submit()
        return request.sudo()

    def _approved(self, user, lines):
        request = self._submitted(user, lines)
        request.with_user(request.approver_id).action_approve()
        return request

    def test_employee_submits_request(self):
        self.start_tour('/odoo', 'equipment_employee_submits_request', login='eqt_dev')
        request = self.env['equipment.request'].search([('employee_id', '=', self.emp_dev.id)])
        self.assertEqual(request.state, 'to_approve')
        self.assertEqual(request.approver_id, self.user_manager)
        self.assertEqual(request.line_ids.mapped('kind'), ['equipment', 'access'])
        self.assertEqual(request.line_ids[0].category_id.name, 'Laptops')

    def test_manager_approves_request(self):
        request = self._submitted(self.user_dev, [{'kind': 'equipment', 'category_id': self.cat_laptop.id}])
        self.start_tour('/odoo', 'equipment_manager_approves_request', login='eqt_manager')
        self.assertEqual(request.state, 'approved')
        self.assertEqual(request.approved_by_id, self.user_manager)

    def test_manager_refuses_request(self):
        request = self._submitted(self.user_peer, [{'kind': 'equipment', 'category_id': self.cat_monitor.id}])
        self.start_tour('/odoo', 'equipment_manager_refuses_request', login='eqt_manager')
        self.assertEqual(request.state, 'refused')
        self.assertIn('spare monitor', request.refusal_reason)

    def test_it_hands_over(self):
        request = self._approved(self.user_dev, [
            {'kind': 'equipment', 'category_id': self.cat_laptop.id, 'description': '14-inch'},
            {'kind': 'access', 'description': 'Design tool seat'},
        ])
        self.start_tour('/odoo', 'equipment_it_hands_over', login='eqt_it')
        self.assertEqual(request.state, 'delivered')
        self.assertEqual(self.laptop_free.employee_id, self.emp_dev)
        self.assertEqual(request.line_ids[0].outcome_note, 'Charger and sleeve included.')

    def test_it_issues_stock(self):
        request = self._approved(self.user_peer, [
            {'kind': 'stock', 'product_id': self.headset.id, 'quantity': 1}])
        self.start_tour('/odoo', 'equipment_it_issues_stock', login='eqt_it')
        self.assertEqual(len(request.picking_ids), 1)
        self.assertEqual(request.picking_ids.state, 'assigned')

    def test_employee_confirms_receipt(self):
        request = self._approved(self.user_dev, [{'kind': 'access', 'description': 'VPN account'}])
        request.line_ids.with_user(self.user_it)._record_outcome('provided', False)
        self.assertEqual(request.state, 'delivered')
        self.start_tour('/odoo', 'equipment_employee_confirms_receipt', login='eqt_dev')
        self.assertEqual(request.received_by_id, self.user_dev)

    def test_admin_sets_policy(self):
        self.assertFalse(self.user_admin.has_group('base.group_system'))
        self.start_tour('/odoo', 'equipment_admin_sets_policy', login='eqt_admin')
        self.assertFalse(self.policy.approval_required)
        self.assertEqual(self.policy.default_it_user_id.name, 'Ivo Martins')

    def test_employee_logs_repair_expense(self):
        request = self._approved(self.user_dev, [{
            'kind': 'equipment', 'category_id': self.cat_laptop.id,
            'replaced_equipment_id': self.laptop_old.id, 'replacement_reason': 'damaged'}])
        request.line_ids.with_user(self.user_it)._assign_unit(self.laptop_free)
        repair = request.line_ids.maintenance_request_id
        self.start_tour(f'/odoo/action-maintenance.hr_equipment_request_action/{repair.id}',
                        'equipment_employee_logs_repair_expense', login='eqt_dev')
        expense = self.env['hr.expense'].search([('maintenance_request_id', '=', repair.id)])
        self.assertEqual(len(expense), 1)
        self.assertEqual(expense.employee_id, self.emp_dev)
        self.assertEqual(expense.equipment_id, self.laptop_old)
        self.assertEqual(expense.total_amount_currency, 85.0)
        self.assertEqual(repair.expense_count, 1)
