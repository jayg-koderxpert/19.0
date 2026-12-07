import base64

from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged

from .common import AdvanceControlCase


@tagged('post_install', '-at_install')
class TestAdvanceAcknowledgement(AdvanceControlCase, HttpCase):
    """Enterprise Sign for real: shipped template, signed through Sign's own route."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_advance_world()
        cls.template = cls.env.ref('kx_expense_advance_sign.advance_acknowledgement_template')
        cls.role_employee = cls.env.ref('kx_expense_advance_sign.sign_role_advance_employee')
        cls.role_finance = cls.env.ref('kx_expense_advance_sign.sign_role_advance_finance')

    def _request(self, advance, user=None):
        advance.with_user(user or self.user_approver).action_request_acknowledgement()
        return advance.acknowledgement_request_id

    def _sign_through_sign(self, request):
        item = request.request_item_ids.filtered(lambda i: i.role_id == self.role_employee)
        token = item.sudo().access_token
        result = self._json_rpc('/sign/sign/%d/%s' % (request.id, token),
                                {'signature': self._sign_values(item)})
        self.assertTrue(result.get('result', {}).get('success'), result)
        self.env.invalidate_all()
        return item

    # ------------------------------------------------------------------
    def test_shipped_template_is_ready(self):
        self.assertTrue(self.template.active)
        roles = self.template.sign_item_ids.responsible_id
        self.assertEqual(roles, self.role_employee)
        self.assertEqual(self.template.model_id.model, 'hr.expense.advance')
        types = self.template.sign_item_ids.type_id.mapped('item_type')
        self.assertIn('signature', types)
        self.assertEqual(self.policy.acknowledgement_template_id, self.template)

    def test_request_sign_and_file_the_pdf(self):
        advance = self._approved_advance(amount=750.0)
        request = self._request(advance)
        # requested by an approver who has no Sign rights at all
        self.assertFalse(self.user_approver.has_group('sign.group_sign_user'))
        self.assertEqual(request.create_uid, self.user_approver)
        self.assertEqual(request.template_id, self.template)
        self.assertEqual(request.reference_doc, advance)
        self.assertEqual(request.state, 'sent')
        self.assertEqual(advance.acknowledgement_state, 'waiting')
        item = request.request_item_ids
        self.assertEqual(len(item), 1)
        self.assertEqual(item.role_id, self.role_employee)
        self.assertEqual(item.partner_id, self.emp_worker.work_contact_id)

        # the read-only fields were filled from the advance when it was sent
        values = {v.sign_item_id.type_id: v.value for v in item.sudo().sign_item_value_ids}
        ref = self.env.ref('kx_expense_advance_sign.sign_item_type_advance_reference')
        amount = self.env.ref('kx_expense_advance_sign.sign_item_type_advance_amount')
        employee = self.env.ref('kx_expense_advance_sign.sign_item_type_advance_employee')
        self.assertEqual(values[ref], advance.name)
        self.assertEqual(values[employee], 'Nadia Brennan')
        self.assertIn('750.00', values[amount])

        attachments_before = self.env['ir.attachment'].search_count([
            ('res_model', '=', 'hr.expense.advance'), ('res_id', '=', advance.id)])
        self._sign_through_sign(request)

        self.assertEqual(request.state, 'signed')
        self.assertEqual(advance.acknowledgement_state, 'signed')
        self.assertTrue(advance.acknowledgement_date)
        signed = self.env['ir.attachment'].search([
            ('res_model', '=', 'hr.expense.advance'), ('res_id', '=', advance.id)])
        self.assertGreater(len(signed), attachments_before)
        pdf = signed.filtered(lambda a: a.name == 'Expense Advance Acknowledgement.pdf')
        self.assertTrue(pdf)
        self.assertTrue(base64.b64decode(pdf[0].datas).startswith(b'%PDF'))
        self.assertTrue(any('fully signed' in (m.body or '') for m in advance.message_ids))

    def test_opening_the_sign_request_respects_sign(self):
        advance = self._approved_advance()
        self._request(advance, user=self.user_sign)
        self.assertEqual(advance.acknowledgement_reference, 'Advance Acknowledgement %s' % advance.name)
        action = advance.with_user(self.user_sign).action_open_acknowledgement()
        self.assertEqual(action['res_id'], advance.acknowledgement_request_id.id)
        other = self._approved_advance(employee=self.emp_peer)
        self._request(other)  # sent by an approver: not Lena's request
        with self.assertRaisesRegex(UserError, 'attached to this advance'):
            other.with_user(self.user_sign).action_open_acknowledgement()

    def test_payment_waits_for_the_signature(self):
        self.policy.require_signature_before_payment = True
        advance = self._approved_advance(amount=500.0)
        with self.assertRaisesRegex(UserError, 'signed the advance acknowledgement'):
            advance.with_user(self.user_accountant).action_pay()
        request = self._request(advance, user=self.user_accountant)
        with self.assertRaisesRegex(UserError, 'waiting for the employee'):
            advance.with_user(self.user_accountant).action_pay()
        self.assertEqual(advance.state, 'approved')
        self.assertFalse(advance.move_id)
        self._sign_through_sign(request)
        advance.with_user(self.user_accountant).action_pay()
        self.assertEqual(advance.state, 'paid')

    def test_missing_template_blocks_with_guidance(self):
        self.policy.require_signature_before_payment = True
        self.template.active = False
        advance = self._approved_advance()
        with self.assertRaisesRegex(UserError, 'turn the rule off'):
            advance.with_user(self.user_accountant).action_pay()
        with self.assertRaisesRegex(UserError, 'No acknowledgement template'):
            self._request(advance)

    def test_declined_request_can_be_sent_again(self):
        advance = self._approved_advance()
        request = self._request(advance)
        with self.assertRaisesRegex(UserError, 'already waiting'):
            self._request(advance)
        item = request.request_item_ids
        result = self._json_rpc('/sign/refuse/%d/%s' % (request.id, item.sudo().access_token),
                                {'refusal_reason': 'The amount is wrong'})
        self.assertTrue(result.get('result'), result)
        self.env.invalidate_all()
        self.assertEqual(request.state, 'canceled')
        self.assertEqual(advance.acknowledgement_state, 'cancelled')
        second = self._request(advance)
        self.assertNotEqual(second, request)
        self.assertEqual(advance.acknowledgement_state, 'waiting')

    def test_refusing_the_advance_cancels_the_waiting_request(self):
        advance = self._approved_advance()
        request = self._request(advance)
        advance.with_user(self.user_lead).refuse('Trip postponed to next quarter')
        self.assertEqual(request.state, 'canceled')
        self.assertEqual(advance.acknowledgement_state, 'cancelled')

    def test_who_may_request(self):
        advance = self._approved_advance()
        with self.assertRaises(UserError):
            advance.with_user(self.user_worker).action_request_acknowledgement()
        outsider = self._approved_advance(employee=self.emp_outsider)
        with self.assertRaises(UserError):
            outsider.with_user(self.user_lead).action_request_acknowledgement()
        draft = self._make_advance(employee=self.emp_peer)
        with self.assertRaisesRegex(UserError, 'once the advance is approved'):
            draft.with_user(self.user_approver).action_request_acknowledgement()
        # a team approver may ask their own people
        self.assertTrue(self._request(advance, user=self.user_lead))

    def test_employee_without_a_user_still_signs(self):
        floor = self.env['hr.employee'].create({
            'name': 'Ravi Shankar', 'company_id': self.company.id,
            'private_email': 'ravi.shankar@home.example',
        })
        floor.work_contact_id.email = 'ravi.shankar@harbourline.example'
        advance = self._make_advance(employee=floor, amount=200.0, user=self.user_approver)
        advance.with_user(self.user_accountant).write({
            'journal_id': self.bank_journal.id, 'account_id': self.holding_account.id})
        advance.with_user(self.user_approver).action_submit()
        advance.with_user(self.user_expense_admin).action_approve()
        request = self._request(advance)
        self.assertEqual(request.request_item_ids.partner_id, floor.work_contact_id)
        self._sign_through_sign(request)
        self.assertEqual(advance.acknowledgement_state, 'signed')
        self.assertTrue(any(floor.work_contact_id in m.partner_ids for m in advance.message_ids),
                        "notifications go to the work contact")

    def test_employee_without_email_is_refused(self):
        advance = self._approved_advance(employee=self.emp_outsider)
        self.emp_outsider.work_contact_id.email = False
        with self.assertRaisesRegex(UserError, 'no work e-mail'):
            self._request(advance)

    def test_template_roles_are_checked(self):
        stranger = self.env['sign.item.role'].create({'name': 'Witness'})
        document = self.template.document_ids[0]
        bad = self.env['sign.template'].create({'name': 'Wrong roles'})
        bad_doc = self.env['sign.document'].create({
            'attachment_id': document.attachment_id.copy().id, 'template_id': bad.id})
        self.env['sign.item'].create({
            'document_id': bad_doc.id, 'type_id': self.env.ref('sign.sign_item_type_signature').id,
            'responsible_id': stranger.id, 'page': 1, 'posX': 0.1, 'posY': 0.7,
            'width': 0.3, 'height': 0.07})
        with self.assertRaisesRegex(UserError, 'Employee'):
            self.policy.acknowledgement_template_id = bad
        # a template that also wants the finance signature is fine
        both = self.template.copy({'name': 'With finance'})
        self.env['sign.item'].create({
            'document_id': both.document_ids[0].id,
            'type_id': self.env.ref('sign.sign_item_type_signature').id,
            'responsible_id': self.role_finance.id, 'page': 1, 'posX': 0.55, 'posY': 0.80,
            'width': 0.3, 'height': 0.07})
        self.policy.acknowledgement_template_id = both
        advance = self._approved_advance()
        request = self._request(advance, user=self.user_sign)
        self.assertEqual(request.request_item_ids.role_id, self.role_employee | self.role_finance)
        self.assertEqual(request.request_item_ids.filtered(
            lambda i: i.role_id == self.role_finance).partner_id, self.user_sign.partner_id)

    # -- printed request -------------------------------------------------
    def test_printed_request_signatures(self):
        report = self.env.ref('kx_expense_advance.action_report_expense_advance')
        advance = self._paid_advance()
        html = report.with_user(self.user_worker)._render_qweb_html(report.report_name, advance.ids)[0]
        self.assertNotIn(b'Approved by', html, "off by default")

        self.policy.print_saved_signatures = True
        self.user_approver.sudo().sign_signature = base64.b64encode(
            base64.b64decode(self._signature_png().split(',', 1)[1]))
        # an employee prints it: the approver's signature is read for this
        # rendering only, and the employee still cannot read it directly
        html = report.with_user(self.user_worker)._render_qweb_html(report.report_name, advance.ids)[0]
        self.assertIn(b'Approved by', html)
        self.assertIn(b'Priya Raman', html)
        self.assertIn(b'data:image/png;base64', html)
        with self.assertRaises(Exception):
            self.user_approver.with_user(self.user_worker).read(['sign_signature'])

    def test_printed_request_mentions_the_signed_acknowledgement(self):
        report = self.env.ref('kx_expense_advance.action_report_expense_advance')
        advance = self._approved_advance()
        self._sign_through_sign(self._request(advance))
        html = report._render_qweb_html(report.report_name, advance.ids)[0]
        self.assertIn(b'Acknowledged by the employee', html)
