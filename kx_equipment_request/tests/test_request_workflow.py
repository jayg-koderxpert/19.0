from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import EquipmentCase


@tagged('post_install', '-at_install')
class TestRequestWorkflow(EquipmentCase):

    def test_submit_goes_to_the_reporting_manager(self):
        request = self._request(self.user_dev)
        self.assertTrue(request.name.startswith('EQR/'))
        self.assertEqual(request.department_id, self.dept_dev)
        self.assertEqual(request.approver_id, self.user_manager)
        self.assertEqual(request.requested_by_id, self.user_dev)
        request.action_submit()
        self.assertEqual(request.state, 'to_approve')
        self.assertTrue(request.submitted_on)
        activity = request.activity_ids.filtered(
            lambda a: a.activity_type_id == self.env.ref('kx_equipment_request.mail_activity_type_request_decision'))
        self.assertEqual(activity.user_id, self.user_manager)
        self.assertIn(self.user_manager.partner_id, request.message_partner_ids)

    def test_department_manager_when_no_direct_manager(self):
        self.emp_peer.parent_id = False
        request = self._request(self.user_peer)
        self.assertEqual(request.approver_id, self.user_manager)

    def test_submit_checks(self):
        empty = self._request(self.user_dev, lines=[])
        empty.line_ids = False
        with self.assertRaisesRegex(UserError, 'at least one item'):
            empty.action_submit()
        no_reason = self._request(self.user_dev, reason='  ')
        with self.assertRaisesRegex(UserError, 'Explain why'):
            no_reason.action_submit()
        past = self._request(self.user_dev, date_needed=fields.Date.today() - timedelta(days=1))
        with self.assertRaisesRegex(UserError, 'in the past'):
            past.action_submit()
        self.assertEqual({empty.state, no_reason.state, past.state}, {'draft'})

    def test_manager_approves_and_handover_todos_are_routed(self):
        request = self._request(self.user_dev, lines=[
            {'kind': 'equipment', 'category_id': self.cat_laptop.id},
            {'kind': 'equipment', 'category_id': self.cat_monitor.id},
            {'kind': 'access', 'description': 'Design tool seat'},
        ])
        request.action_submit()
        request.with_user(self.user_manager).action_approve()
        self.assertEqual(request.state, 'approved')
        self.assertEqual(request.approved_by_id, self.user_manager)
        handover = self.env.ref('kx_equipment_request.mail_activity_type_request_fulfilment')
        decision = self.env.ref('kx_equipment_request.mail_activity_type_request_decision')
        todos = request.activity_ids.filtered(lambda a: a.activity_type_id == handover)
        # Laptops -> the category's technician; monitor and access -> policy default.
        self.assertEqual(todos.user_id, self.user_it | self.user_it_nostock)
        self.assertFalse(request.activity_ids.filtered(lambda a: a.activity_type_id == decision))

    def test_inactive_category_responsible_falls_back_to_policy(self):
        self.user_it.active = False
        request = self._approved()
        handover = self.env.ref('kx_equipment_request.mail_activity_type_request_fulfilment')
        todos = request.activity_ids.filtered(lambda a: a.activity_type_id == handover)
        self.assertEqual(todos.user_id, self.user_it_nostock)

    def test_nobody_approves_their_own_request(self):
        request = self._request(self.user_dev)
        request.action_submit()
        with self.assertRaisesRegex(AccessError, 'you raised or that is for yourself'):
            request.with_user(self.user_dev).action_approve()
        with self.assertRaises(AccessError):
            request.with_user(self.user_dev).action_open_refuse()
        # The manager raises a request for herself: her own manager is
        # nobody, so officers decide - but never she.
        own = self._request(self.user_manager)
        own.action_submit()
        self.assertFalse(own.approver_id)
        with self.assertRaises(AccessError):
            own.with_user(self.user_manager).action_approve()
        # An officer cannot approve a request that is for themself either.
        it_request = self._request(self.user_it)
        it_request.action_submit()
        with self.assertRaises(AccessError):
            it_request.with_user(self.user_it).action_approve()
        it_request.with_user(self.user_admin).action_approve()
        self.assertEqual(it_request.approved_by_id, self.user_admin)

    def test_other_manager_cannot_decide(self):
        request = self._request(self.user_dev)
        request.action_submit()
        with self.assertRaises(AccessError):
            request.with_user(self.user_other_manager).action_approve()
        with self.assertRaises(AccessError):
            request.with_user(self.user_peer).action_approve()
        self.assertEqual(request.state, 'to_approve')

    def test_can_decide_search(self):
        request = self._request(self.user_dev)
        request.action_submit()
        Request = self.env['equipment.request']
        self.assertIn(request, Request.with_user(self.user_manager).search([('can_decide', '=', True)]))
        self.assertNotIn(request, Request.with_user(self.user_dev).search([('can_decide', '=', True)]))
        self.assertIn(request, Request.with_user(self.user_it).search([('can_decide', '=', True)]))
        self.assertNotIn(request, Request.with_user(self.user_manager).search([('can_decide', '!=', True)]))

    def test_refuse_needs_a_reason_and_reset_clears_the_trail(self):
        request = self._request(self.user_dev)
        request.action_submit()
        with self.assertRaisesRegex(UserError, 'reason'):
            request.with_user(self.user_manager)._refuse('   ')
        action = request.with_user(self.user_manager).action_open_refuse()
        wizard = self.env[action['res_model']].with_user(self.user_manager).with_context(
            action['context']).create({'reason': 'Use the spare from the meeting room.'})
        wizard.action_refuse()
        self.assertEqual(request.state, 'refused')
        self.assertEqual(request.refused_by_id, self.user_manager)
        self.assertIn('meeting room', request.message_ids[0].body)
        with self.assertRaises(AccessError):
            request.with_user(self.user_manager).action_reset_to_draft()
        request.with_user(self.user_dev).action_reset_to_draft()
        self.assertEqual(request.state, 'draft')
        self.assertFalse(request.refused_by_id or request.refusal_reason or request.submitted_on)

    def test_no_approver_means_an_officer_decides(self):
        request = self._request(self.user_it, employee=self.emp_floor)
        self.assertFalse(request.approver_id)
        request.with_user(self.user_it).action_submit()
        self.assertEqual(request.state, 'to_approve')
        self.assertIn('officer will decide', request.message_ids[0].body)
        with self.assertRaises(AccessError):
            request.with_user(self.user_it).action_approve()  # raised it
        request.with_user(self.user_it_nostock).action_approve()
        self.assertEqual(request.state, 'approved')

    def test_policy_without_manager_approval(self):
        self.policy.approval_required = False
        request = self._request(self.user_dev)
        request.action_submit()
        self.assertEqual(request.state, 'approved')
        self.assertIn('switched off', request.message_ids[0].body)

    def test_cancel_rules(self):
        draft = self._request(self.user_dev)
        draft.with_user(self.user_dev).action_cancel()
        self.assertEqual(draft.state, 'cancelled')
        waiting = self._request(self.user_dev)
        waiting.action_submit()
        with self.assertRaises(AccessError):
            waiting.with_user(self.user_other_manager).action_cancel()
        waiting.with_user(self.user_manager).action_cancel()
        self.assertEqual(waiting.cancelled_by_id, self.user_manager)
        approved = self._approved()
        with self.assertRaises(AccessError):
            approved.with_user(self.user_dev).action_cancel()
        self._assign(approved.line_ids, self.laptop_free)
        approved_two = self._approved(lines=[
            {'kind': 'equipment', 'category_id': self.cat_laptop.id},
            {'kind': 'access', 'description': 'VPN account'},
        ])
        self._assign(approved_two.line_ids[0], self.laptop_spare)
        with self.assertRaisesRegex(UserError, 'already been handed'):
            approved_two.with_user(self.user_it).action_cancel()
        untouched = self._approved(lines=[{'kind': 'access', 'description': 'VPN account'}])
        untouched.with_user(self.user_it).action_cancel()
        self.assertEqual(untouched.state, 'cancelled')

    def test_delete_only_drafts_and_cancelled(self):
        request = self._request(self.user_dev)
        request.action_submit()
        with self.assertRaisesRegex(UserError, 'only draft or cancelled'):
            request.with_user(self.user_admin).unlink()
        draft = self._request(self.user_dev)
        draft.with_user(self.user_dev).unlink()
        self.assertFalse(draft.exists())

    def test_workflow_fields_are_not_editable(self):
        request = self._request(self.user_dev)
        with self.assertRaises(AccessError):
            request.with_user(self.user_dev).write({'state': 'approved'})
        with self.assertRaises(AccessError):
            request.with_user(self.user_it).write({'approved_by_id': self.user_it.id})
        with self.assertRaises(AccessError):
            self._request(self.user_dev, state='approved')
        with self.assertRaises(AccessError):
            request.with_user(self.user_dev).write({'approver_id': self.user_peer.id})
        with self.assertRaises(AccessError):
            request.line_ids.with_user(self.user_dev).write({'state': 'fulfilled'})
        other = self._request(self.user_dev)
        other.action_submit()
        with self.assertRaisesRegex(AccessError, 'moved to another request'):
            request.line_ids.with_user(self.user_dev).write({'request_id': other.id})
        request.action_submit()
        with self.assertRaisesRegex(UserError, 'no longer be changed'):
            request.with_user(self.user_dev).write({'reason': 'Changed my mind'})
        with self.assertRaisesRegex(UserError, 'cannot be changed once'):
            request.line_ids.with_user(self.user_dev).write({'description': 'Bigger one'})

    def test_employee_cannot_raise_for_a_colleague(self):
        with self.assertRaisesRegex(AccessError, 'only request equipment for yourself'):
            self._request(self.user_dev, employee=self.emp_peer)
        with self.assertRaisesRegex(AccessError, 'only request equipment for yourself'):
            self._request(self.user_manager, employee=self.emp_dev)
        request = self._request(self.user_it, employee=self.emp_dev)
        self.assertEqual(request.requested_by_id, self.user_it)
        self.assertEqual(request.user_id, self.user_dev)

    def test_duplicate_keeps_items_not_history(self):
        request = self._approved()
        self._assign(request.line_ids, self.laptop_free)
        copy = request.with_user(self.user_dev).copy()
        self.assertEqual(copy.state, 'draft')
        self.assertNotEqual(copy.name, request.name)
        self.assertEqual(copy.line_ids.category_id, self.cat_laptop)
        self.assertFalse(copy.line_ids.assigned_equipment_id or copy.approved_by_id)
        self.assertEqual(copy.line_ids.state, 'pending')
