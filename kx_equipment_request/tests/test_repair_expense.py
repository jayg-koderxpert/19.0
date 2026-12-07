from odoo.tests import Form, tagged

from .common import EquipmentCase


@tagged('post_install', '-at_install')
class TestRepairExpense(EquipmentCase):

    def _damaged_repair(self):
        request = self._approved(lines=[{
            'kind': 'equipment', 'category_id': self.cat_laptop.id,
            'replaced_equipment_id': self.laptop_old.id, 'replacement_reason': 'damaged'}])
        self._assign(request.line_ids, self.laptop_free, note='Keyboard spill.')
        return request.line_ids.maintenance_request_id

    def test_log_repair_expense_prefills_a_normal_expense(self):
        repair = self._damaged_repair()
        self.assertEqual(repair.expense_count, 0, 'nothing is created automatically')
        action = repair.with_user(self.user_dev).action_log_repair_expense()
        self.assertEqual(action['res_model'], 'hr.expense')
        self.assertEqual(action['context']['default_maintenance_request_id'], repair.id)
        self.assertEqual(action['context']['default_employee_id'], self.emp_dev.id)
        self.assertIn('Latitude 5420', action['context']['default_name'])

        product = self.env.ref('hr_expense.product_product_no_cost')
        form = Form(self.env['hr.expense'].with_user(self.user_dev).with_context(action['context']))
        form.product_id = product
        form.total_amount_currency = 85.0
        expense = form.save()
        self.assertEqual(expense.maintenance_request_id, repair)
        self.assertEqual(expense.equipment_id, self.laptop_old)
        self.assertEqual(expense.employee_id, self.emp_dev)
        self.assertEqual(expense.state, 'draft', 'core expense approval decides the rest')

        repair.invalidate_recordset()
        self.assertEqual(repair.expense_count, 1)
        self.assertEqual(repair.expense_total, 85.0)
        self.laptop_old.invalidate_recordset()
        self.assertEqual(self.laptop_old.repair_expense_count, 1)
        self.assertEqual(self.laptop_old.repair_expense_total, 85.0)
        action = self.laptop_old.action_view_repair_expenses()
        self.assertEqual(action['domain'], [('equipment_id', '=', self.laptop_old.id)])

    def test_totals_follow_expense_access_rules(self):
        repair = self._damaged_repair()
        product = self.env.ref('hr_expense.product_product_no_cost')
        self.env['hr.expense'].create({
            'name': 'Courier to repair shop', 'employee_id': self.emp_dev.id, 'product_id': product.id,
            'total_amount_currency': 20.0, 'maintenance_request_id': repair.id})
        self.assertEqual(repair.with_user(self.user_dev).expense_count, 1)
        # Another employee who can open the repair does not see a colleague's expense.
        repair.message_subscribe(partner_ids=self.user_peer.partner_id.ids)
        self.assertEqual(repair.with_user(self.user_peer).expense_count, 0)
