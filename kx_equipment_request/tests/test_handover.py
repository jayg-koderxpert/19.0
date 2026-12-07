from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import EquipmentCase


@tagged('post_install', '-at_install')
class TestHandover(EquipmentCase):

    def test_unit_is_assigned_through_core_fields(self):
        request = self._approved()
        line = request.line_ids
        self.assertEqual(line.with_user(self.user_dev).availability, '2 free')
        action = line.with_user(self.user_it).action_open_assign()
        self.assertEqual(action['res_model'], 'equipment.request.unit.assign.wizard')
        wizard = self.env['equipment.request.unit.assign.wizard'].with_user(self.user_it).with_context(
            action['context']).create({'equipment_id': self.laptop_free.id, 'note': 'Charger included.'})
        self.assertEqual(wizard.free_count, 2)
        self.assertEqual(wizard.unit_serial, 'QA-LT-1001')
        wizard.action_assign()

        unit = self.laptop_free
        self.assertEqual(unit.employee_id, self.emp_dev)
        self.assertEqual(unit.equipment_assign_to, 'employee')
        self.assertEqual(unit.assign_date, fields.Date.context_today(unit))
        self.assertEqual(unit.assigned_request_id, request)
        self.assertEqual(line.state, 'fulfilled')
        self.assertEqual((line.handed_name, line.handed_model, line.handed_serial),
                         ('ThinkPad T14', 'T14 Gen 4', 'QA-LT-1001'))
        self.assertEqual(line.settled_by_id, self.user_it)
        # The only line is settled: the request is delivered and the
        # employee is asked to confirm receipt.
        self.assertEqual(request.state, 'delivered')
        self.assertTrue(request.delivered_on)
        receipt = self.env.ref('kx_equipment_request.mail_activity_type_request_receipt')
        self.assertEqual(request.activity_ids.filtered(lambda a: a.activity_type_id == receipt).user_id,
                         self.user_dev)
        # Core: the employee now sees the unit in their own equipment.
        self.assertIn(unit, self.env['maintenance.equipment'].with_user(self.user_dev).search([]))
        self.assertEqual(request.equipment_ids, unit)
        self.assertEqual(self.emp_dev.equipment_count, 2)

    def test_only_free_units_of_the_category(self):
        request = self._approved()
        line = request.line_ids
        with self.assertRaisesRegex(UserError, 'no longer free'):
            self._assign(line, self.laptop_peer)
        with self.assertRaisesRegex(UserError, 'no longer free'):
            self._assign(line, self.monitor_free)
        self.laptop_spare.scrap_date = fields.Date.today()
        with self.assertRaisesRegex(UserError, 'no longer free'):
            self._assign(line, self.laptop_spare)
        # Two requests race for the same unit: the second assignment is refused.
        other = self._approved(requester=self.user_peer)
        self._assign(line, self.laptop_free)
        with self.assertRaisesRegex(UserError, 'no longer free'):
            self._assign(other.line_ids, self.laptop_free)
        self.assertEqual(self.laptop_free.employee_id, self.emp_dev)

    def test_only_officers_hand_over_and_only_when_approved(self):
        request = self._request(self.user_dev)
        request.action_submit()
        with self.assertRaisesRegex(UserError, 'not possible now'):
            self._assign(request.line_ids, self.laptop_free)
        request.with_user(self.user_manager).action_approve()
        with self.assertRaises(AccessError):
            request.line_ids.with_user(self.user_manager)._assign_unit(self.laptop_free)
        with self.assertRaises(AccessError):
            request.line_ids.with_user(self.user_dev).action_open_assign()
        with self.assertRaises(AccessError):
            request.line_ids.with_user(self.user_dev).write({'resolution': 'provided'})
        self.assertFalse(request.with_user(self.user_manager).can_fulfil)
        self.assertTrue(request.with_user(self.user_it).can_fulfil)

    def test_replacing_a_damaged_unit_raises_a_repair(self):
        request = self._approved(lines=[{
            'kind': 'equipment', 'category_id': self.cat_laptop.id,
            'replaced_equipment_id': self.laptop_old.id, 'replacement_reason': 'damaged',
            'description': 'Screen cracked after a fall'}])
        line = request.line_ids
        self._assign(line, self.laptop_free, note='Screen cracked, hinge loose.')
        self.assertEqual(self.laptop_free.employee_id, self.emp_dev)
        self.assertFalse(self.laptop_old.employee_id)
        repair = line.maintenance_request_id
        self.assertTrue(repair)
        self.assertEqual(repair.equipment_id, self.laptop_old)
        self.assertEqual(repair.employee_id, self.emp_dev)
        self.assertEqual(repair.maintenance_type, 'corrective')
        self.assertIn('hinge loose', repair.description)
        self.assertEqual(line.returned_name, 'Latitude 5420/QA-LT-0900')
        self.assertTrue(self.laptop_old.active)

    def test_replacing_a_lost_unit_archives_it_after_confirmation(self):
        request = self._approved(lines=[{
            'kind': 'equipment', 'category_id': self.cat_laptop.id,
            'replaced_equipment_id': self.laptop_old.id, 'replacement_reason': 'lost'}])
        with self.assertRaisesRegex(UserError, 'Confirm that'):
            self._assign(request.line_ids, self.laptop_free)
        self.assertFalse(self.laptop_free.employee_id)
        self._assign(request.line_ids, self.laptop_free, confirm_loss=True)
        self.assertFalse(self.laptop_old.active)
        self.assertFalse(self.laptop_old.employee_id)
        self.assertFalse(request.line_ids.maintenance_request_id)

    def test_upgrade_returns_the_old_unit_to_the_pool(self):
        request = self._approved(lines=[{
            'kind': 'equipment', 'category_id': self.cat_laptop.id,
            'replaced_equipment_id': self.laptop_old.id, 'replacement_reason': 'upgrade'}])
        self._assign(request.line_ids, self.laptop_free)
        self.assertFalse(self.laptop_old.employee_id)
        self.assertTrue(self.laptop_old.active)
        free = self.env['maintenance.equipment'].search(request.line_ids._free_unit_domain(self.company))
        self.assertIn(self.laptop_old, free)

    def test_replaced_unit_must_be_held_by_the_employee(self):
        with self.assertRaisesRegex(ValidationError, 'not assigned to Daniel Brooks'):
            self._request(self.user_dev, lines=[{
                'kind': 'equipment', 'category_id': self.cat_laptop.id,
                'replaced_equipment_id': self.laptop_peer.id, 'replacement_reason': 'damaged'}])
        with self.assertRaisesRegex(ValidationError, 'Say why'):
            self._request(self.user_dev, lines=[{
                'kind': 'equipment', 'category_id': self.cat_laptop.id,
                'replaced_equipment_id': self.laptop_old.id}])
        with self.assertRaisesRegex(ValidationError, 'Only equipment items'):
            self._request(self.user_dev, lines=[{
                'kind': 'access', 'description': 'VPN',
                'replaced_equipment_id': self.laptop_old.id, 'replacement_reason': 'upgrade'}])
        # Unit moved to someone else between submission and handover.
        request = self._approved(lines=[{
            'kind': 'equipment', 'category_id': self.cat_laptop.id,
            'replaced_equipment_id': self.laptop_old.id, 'replacement_reason': 'upgrade'}])
        self.laptop_old.employee_id = self.emp_peer
        with self.assertRaisesRegex(ValidationError, 'not assigned to Daniel Brooks'):
            self._assign(request.line_ids, self.laptop_free)

    def test_line_details_are_checked(self):
        with self.assertRaisesRegex(ValidationError, 'equipment category'):
            self._request(self.user_dev, lines=[{'kind': 'equipment'}])
        with self.assertRaisesRegex(ValidationError, 'Describe the access'):
            self._request(self.user_dev, lines=[{'kind': 'access'}])

    def test_access_provided_not_provided_and_receipt(self):
        request = self._approved(lines=[
            {'kind': 'access', 'description': 'Design tool seat'},
            {'kind': 'equipment', 'category_id': self.cat_monitor.id, 'description': 'Second screen'},
        ])
        access, monitor = request.line_ids
        self.assertEqual(monitor.with_user(self.user_dev).availability, '1 free')
        self._record_outcome(access, 'provided', note='Seat on the work e-mail.')
        self.assertEqual(access.state, 'fulfilled')
        self.assertEqual(request.state, 'approved')
        self.assertEqual(request.progress_label, '1 of 2 settled')
        with self.assertRaisesRegex(UserError, 'Give the reason'):
            self._record_outcome(monitor, 'not_provided', note=' ')
        with self.assertRaisesRegex(UserError, 'Only access'):
            self._record_outcome(monitor, 'provided')
        self._record_outcome(monitor, 'not_provided', note='No 27-inch screens left this quarter.')
        self.assertEqual(monitor.state, 'not_provided')
        self.assertEqual(request.state, 'delivered')
        with self.assertRaises(AccessError):
            request.with_user(self.user_manager).action_confirm_receipt()
        with self.assertRaises(AccessError):
            request.with_user(self.user_it).action_confirm_receipt()
        request.with_user(self.user_dev).action_confirm_receipt()
        self.assertEqual(request.received_by_id, self.user_dev)
        self.assertFalse(request.received_on_behalf)
        with self.assertRaisesRegex(UserError, 'already confirmed'):
            request.with_user(self.user_dev).action_confirm_receipt()
        receipt = self.env.ref('kx_equipment_request.mail_activity_type_request_receipt')
        self.assertFalse(request.activity_ids.filtered(lambda a: a.activity_type_id == receipt))

    def test_receipt_on_behalf_of_an_employee_without_login(self):
        request = self._request(self.user_it, employee=self.emp_floor, lines=[
            {'kind': 'equipment', 'category_id': self.cat_monitor.id}])
        request.with_user(self.user_it).action_submit()
        request.with_user(self.user_admin).action_approve()
        self._assign(request.line_ids, self.monitor_free)
        self.assertEqual(request.state, 'delivered')
        self.assertTrue(request.with_user(self.user_it).can_confirm_receipt)
        request.with_user(self.user_it).action_confirm_receipt()
        self.assertTrue(request.received_on_behalf)
        html = str(self.env['ir.actions.report']._render_qweb_html(
            'kx_equipment_request.report_equipment_handover', request.ids)[0])
        self.assertIn('on behalf of', html)
        self.assertIn('QA-MN-2001', html)

    def test_handover_form_lists_given_and_returned_items(self):
        request = self._approved(lines=[
            {'kind': 'equipment', 'category_id': self.cat_laptop.id,
             'replaced_equipment_id': self.laptop_old.id, 'replacement_reason': 'upgrade'},
            {'kind': 'access', 'description': 'VPN account'},
            {'kind': 'equipment', 'category_id': self.cat_monitor.id},
        ])
        laptop, vpn, monitor = request.line_ids
        self._assign(laptop, self.laptop_free)
        self._record_outcome(vpn, 'provided')
        self._record_outcome(monitor, 'not_provided', note='Ordered; arrives next month.')
        with self.assertRaises(UserError):
            self._request(self.user_dev).action_print_handover()
        action = request.with_user(self.user_dev).action_print_handover()
        self.assertEqual(action['report_name'], 'kx_equipment_request.report_equipment_handover')
        html = str(self.env['ir.actions.report'].with_user(self.user_dev)._render_qweb_html(
            'kx_equipment_request.report_equipment_handover', request.ids)[0])
        for text in ('Equipment Handover Form', 'QA-LT-1001', 'VPN account', 'Latitude 5420/QA-LT-0900',
                     'Ordered; arrives next month.', 'Signature and date'):
            self.assertIn(text, html)
