from odoo.tests import HttpCase, tagged

from .common import AdvanceControlCase


@tagged('post_install', '-at_install')
class TestAdvanceControlTours(AdvanceControlCase, HttpCase):
    # A desktop-width browser: with several HR apps installed, Odoo's
    # navbar moves sections such as Configuration into its "More" menu
    # at the default 1366 px, which these tours do not expect.
    browser_size = '1920x1080'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_advance_world()
        cls.company.name = 'Harbourline Trading Ltd'

    def test_lead_approves_and_requests_signature(self):
        advance = self._submitted_advance(amount=640.0)
        self.start_tour('/odoo', 'advance_sign_lead_approves_and_requests', login='adv_lead')
        self.assertEqual(advance.state, 'approved')
        self.assertEqual(advance.user_approve_id, self.user_lead)
        self.assertEqual(advance.acknowledgement_state, 'waiting')
        self.assertEqual(advance.acknowledgement_request_id.create_uid, self.user_lead)

    def test_accountant_waits_for_the_signature_then_pays(self):
        self.policy.require_signature_before_payment = True
        advance = self._approved_advance(amount=480.0)
        advance.with_user(self.user_approver).action_request_acknowledgement()
        self.start_tour('/odoo', 'advance_sign_accountant_blocked', login='adv_accountant')
        self.assertEqual(advance.state, 'approved')
        self.assertFalse(advance.move_id)

        # Nadia signs through Sign's own signing route, as her e-mail link does
        request = advance.acknowledgement_request_id
        item = request.request_item_ids
        result = self._json_rpc('/sign/sign/%d/%s' % (request.id, item.sudo().access_token),
                                {'signature': self._sign_values(item)})
        self.assertTrue(result['result']['success'])
        self.env.invalidate_all()
        self.assertEqual(advance.acknowledgement_state, 'signed')

        self.start_tour('/odoo', 'advance_sign_accountant_pays_signed', login='adv_accountant')
        self.assertEqual(advance.state, 'paid')
        self.assertTrue(advance.settle_by_date)

    def test_approver_allocates_to_a_team(self):
        self.start_tour('/odoo', 'advance_sign_allocation', login='adv_approver')
        allocation = self.env['hr.expense.advance.allocation'].search(
            [('purpose', '=', 'Retail Expo Birmingham')])
        self.assertEqual(allocation.state, 'confirmed')
        self.assertEqual(len(allocation.advance_ids), 2)
        self.assertEqual(set(allocation.advance_ids.mapped('state')), {'approved'})

    def test_sign_user_who_did_not_send_it_pays(self):
        self.policy.require_signature_before_payment = True
        advance = self._approved_advance(amount=520.0)
        advance.with_user(self.user_approver).action_request_acknowledgement()
        request = advance.acknowledgement_request_id
        item = request.request_item_ids
        self._json_rpc('/sign/sign/%d/%s' % (request.id, item.sudo().access_token),
                       {'signature': self._sign_values(item)})
        self.env.invalidate_all()
        self.assertFalse(request.with_user(self.user_sign).has_access('read'))
        self.start_tour('/odoo', 'advance_sign_sign_user_pays', login='adv_sign_accountant')
        self.assertEqual(advance.state, 'paid')

    def test_expense_manager_sets_the_policy(self):
        self.policy.exempt_employee_ids = [(4, self.emp_peer.id)]
        self.assertFalse(self.user_expense_admin.has_group('base.group_system'))
        self.start_tour('/odoo', 'advance_sign_policy', login='adv_expense_admin')
        self.assertEqual(self.policy.settle_days, 21)
        self.assertTrue(self.policy.require_signature_before_payment)

    def test_accountant_closes_with_cash_returned(self):
        advance = self._paid_advance(amount=600.0)
        self._approve_and_post(self._expense(advance, 250.0))
        self.start_tour('/odoo', 'advance_sign_close_with_return', login='adv_accountant')
        self.assertEqual(advance.state, 'settled')
        self.assertEqual(advance.balance_handling, 'returned')
        self.assertEqual(advance.balance_move_id.state, 'posted')

    def test_employee_cannot_open_a_second_advance(self):
        paid = self._approved_advance(amount=300.0)
        paid.with_user(self.user_approver).action_request_acknowledgement()
        request = paid.acknowledgement_request_id
        item = request.request_item_ids
        self._json_rpc('/sign/sign/%d/%s' % (request.id, item.sudo().access_token),
                       {'signature': self._sign_values(item)})
        self.env.invalidate_all()
        paid.with_user(self.user_accountant).action_pay()
        self.start_tour('/odoo', 'advance_sign_employee_one_open', login='adv_worker')
        drafts = self.env['hr.expense.advance'].search([
            ('employee_id', '=', self.emp_worker.id), ('state', '=', 'draft')])
        self.assertEqual(len(drafts), 1)
