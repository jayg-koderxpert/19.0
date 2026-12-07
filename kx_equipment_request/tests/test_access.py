from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from .common import EquipmentCase


@tagged('post_install', '-at_install')
class TestAccess(EquipmentCase):

    def test_employees_see_only_their_own_requests(self):
        mine = self._request(self.user_dev)
        theirs = self._request(self.user_peer)
        Request = self.env['equipment.request']
        self.assertEqual(Request.with_user(self.user_dev).search([]), mine)
        with self.assertRaises(AccessError):
            theirs.with_user(self.user_dev).read(['name'])
        with self.assertRaises(AccessError):
            theirs.line_ids.with_user(self.user_dev).read(['description'])
        with self.assertRaises(AccessError):
            theirs.with_user(self.user_dev).write({'reason': 'Hijacked'})

    def test_approver_reads_the_team_but_cannot_edit(self):
        request = self._request(self.user_dev)
        request.action_submit()
        Request = self.env['equipment.request']
        self.assertIn(request, Request.with_user(self.user_manager).search([]))
        request.with_user(self.user_manager).read(['name', 'line_ids'])
        request.line_ids.with_user(self.user_manager).read(['availability'])
        with self.assertRaises(AccessError):
            request.with_user(self.user_manager).write({'date_needed': False})
        # Another manager sees nothing of it.
        self.assertNotIn(request, Request.with_user(self.user_other_manager).search([]))
        with self.assertRaises(AccessError):
            request.with_user(self.user_other_manager).read(['name'])

    def test_requests_raised_by_it_are_visible_to_the_employee(self):
        request = self._request(self.user_it, employee=self.emp_dev)
        self.assertIn(request, self.env['equipment.request'].with_user(self.user_dev).search([]))

    def test_officers_see_everything_and_only_admins_delete_others(self):
        draft = self._request(self.user_dev)
        submitted = self._request(self.user_peer)
        submitted.action_submit()
        self.assertTrue({draft, submitted} <= set(self.env['equipment.request'].with_user(self.user_it).search([])))
        with self.assertRaises(AccessError):
            draft.with_user(self.user_it).unlink()
        draft.with_user(self.user_admin).unlink()
        self.assertFalse(draft.exists())

    def test_policy_is_for_administrators_without_settings_rights(self):
        self.assertFalse(self.user_admin.has_group('base.group_system'))
        policy = self.policy.with_user(self.user_admin)
        policy.write({'approval_required': False, 'default_it_user_id': self.user_it.id})
        self.assertFalse(self.policy.approval_required)
        action = self.env['equipment.request.policy'].with_user(self.user_admin).action_open_current()
        self.assertEqual(action['res_id'], self.policy.id)
        self.policy.with_user(self.user_it).read(['approval_required'])
        with self.assertRaises(AccessError):
            self.policy.with_user(self.user_it).write({'approval_required': True})
        with self.assertRaises(AccessError):
            self.policy.with_user(self.user_dev).read(['approval_required'])

    def test_portal_user_has_no_access(self):
        portal = new_test_user(self.env, login='eqt_portal', groups='base.group_portal', name='Paula Grant')
        request = self._request(self.user_dev)
        with self.assertRaises(AccessError):
            self.env['equipment.request'].with_user(portal).search([])
        with self.assertRaises(AccessError):
            request.with_user(portal).read(['name'])
        with self.assertRaises(AccessError):
            self.env['equipment.request.line'].with_user(portal).search([])

    def test_officer_menu_items_are_hidden_from_employees(self):
        menus = self.env['ir.ui.menu'].with_user(self.user_dev)._visible_menu_ids()
        officer_menus = self.env['ir.ui.menu'].with_user(self.user_it)._visible_menu_ids()
        mine = self.env.ref('kx_equipment_request.menu_equipment_requests_mine').id
        fulfil = self.env.ref('kx_equipment_request.menu_equipment_requests_to_fulfil').id
        analysis = self.env.ref('kx_equipment_request.menu_equipment_requests_analysis').id
        policy = self.env.ref('kx_equipment_request.menu_equipment_request_policy').id
        self.assertIn(mine, menus)
        self.assertFalse({fulfil, analysis, policy} & set(menus))
        self.assertTrue({fulfil, analysis} <= set(officer_menus))
        self.assertNotIn(policy, officer_menus)
        self.assertIn(policy, self.env['ir.ui.menu'].with_user(self.user_admin)._visible_menu_ids())

    def test_other_company_requests_are_hidden(self):
        other_company = self.env['res.company'].create({'name': 'Northwind Labs'})
        stranger_user = new_test_user(
            self.env, login='eqt_stranger', groups='base.group_user,kx_equipment_request.group_equipment_request_officer',
            name='Stella Park', company_id=other_company.id, company_ids=[(6, 0, other_company.ids)])
        stranger = self.env['hr.employee'].create({
            'name': 'Stella Park', 'user_id': stranger_user.id, 'company_id': other_company.id})
        request = self.env['equipment.request'].with_user(stranger_user).with_company(other_company).create({
            'employee_id': stranger.id, 'reason': 'Field laptop',
            'line_ids': [(0, 0, {'kind': 'access', 'description': 'CRM seat'})]})
        self.assertEqual(request.company_id, other_company)
        self.assertNotIn(request, self.env['equipment.request'].with_user(self.user_it).search([]))
        with self.assertRaises(AccessError):
            request.with_user(self.user_it).read(['name'])
        policy = self.env['equipment.request.policy']._get_for_company(other_company)
        self.assertNotEqual(policy, self.policy)

    def test_availability_hint_does_not_open_the_register(self):
        request = self._request(self.user_dev)
        self.assertEqual(request.line_ids.with_user(self.user_dev).availability, '2 free')
        visible = self.env['maintenance.equipment'].with_user(self.user_dev).search([])
        self.assertNotIn(self.laptop_free, visible)
        self.assertNotIn(self.laptop_peer, visible)
