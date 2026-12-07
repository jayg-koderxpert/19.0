from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare
from odoo.tools.misc import format_amount, format_date

from odoo.addons.kx_expense_advance.models.expense_advance import (
    ACCOUNTANT_GROUP,
    APPROVER_GROUP,
    HrExpenseAdvance as AdvanceRequest,
)


TEAM_APPROVER_GROUP = 'hr_expense.group_hr_expense_team_approver'
EXPENSE_ADMIN_GROUP = 'hr_expense.group_hr_expense_manager'
MONEY_OUT_STATES = ('submitted', 'approved', 'paid')

# Written only by this module's own code (always elevated).
MODULE_KEPT_FIELDS = {
    'last_reminder_date', 'approver_gone_noted', 'acknowledgement_request_id',
    'balance_handling', 'balance_amount', 'balance_move_id',
}
# Fields this module adds that may change after the request left draft; the
# base request freezes everything else once it is submitted.
# The base request lets the accounting tab be filled in until payment (its
# view), but its write lock refuses it once submitted; an advance created by an
# allocation is never a draft, so the accountant must be able to fill them in.
ACCOUNTING_FIELDS = {'journal_id', 'account_id', 'partner_id'}
AFTER_DRAFT_FIELDS = MODULE_KEPT_FIELDS | ACCOUNTING_FIELDS | {'settle_by_date', 'allocation_id'}

ACKNOWLEDGEMENT_FROM_SIGN = {
    'sent': 'waiting',
    'shared': 'waiting',
    'signed': 'signed',
    'canceled': 'cancelled',
    'expired': 'cancelled',
}


class HrExpenseAdvance(models.Model):
    _inherit = 'hr.expense.advance'

    # ------------------------------------------------------------------
    # Fields
    # ------------------------------------------------------------------
    settle_by_date = fields.Date(
        string='Settle By',
        copy=False,
        tracking=True,
        help="Expenses should be recorded against the advance by this date. "
             "Proposed from the advance policy when it is paid.",
    )
    can_edit_settle_by = fields.Boolean(compute='_compute_can_edit_settle_by')
    last_reminder_date = fields.Date(string='Last Reminder', readonly=True, copy=False)
    approver_gone_noted = fields.Boolean(readonly=True, copy=False)
    is_overdue = fields.Boolean(
        string='Overdue',
        compute='_compute_is_overdue',
        search='_search_is_overdue',
        help="Paid, not settled, and the settle-by date has passed.",
    )
    allocation_id = fields.Many2one(
        'hr.expense.advance.allocation',
        string='Allocation',
        readonly=True,
        copy=False,
        index='btree_not_null',
        ondelete='restrict',
    )

    acknowledgement_request_id = fields.Many2one(
        'sign.request',
        string='Acknowledgement Request',
        readonly=True,
        copy=False,
        ondelete='set null',
    )
    acknowledgement_state = fields.Selection(
        selection=[
            ('none', 'Not Requested'),
            ('waiting', 'Waiting for Signature'),
            ('signed', 'Signed'),
            ('cancelled', 'Cancelled or Declined'),
        ],
        string='Acknowledgement',
        compute='_compute_acknowledgement',
        store=True,
        index=True,
    )
    acknowledgement_date = fields.Date(
        string='Acknowledged On', compute='_compute_acknowledgement', store=True)
    # shown instead of the Sign request itself: Sign lets only its sender,
    # signers, followers and managers read a request, and a form that names a
    # record its reader may not read does not open at all
    acknowledgement_reference = fields.Char(
        string='Sign Request', compute='_compute_acknowledgement_reference', compute_sudo=True)

    # values Sign reads to pre-fill the acknowledgement document
    acknowledgement_amount_text = fields.Char(
        string='Advance Amount (Text)', compute='_compute_acknowledgement_texts', compute_sudo=True)
    acknowledgement_settle_by_text = fields.Char(
        string='Settle By (Text)', compute='_compute_acknowledgement_texts', compute_sudo=True)
    acknowledgement_purpose_text = fields.Char(
        string='Purpose (Text)', compute='_compute_acknowledgement_texts', compute_sudo=True)

    balance_handling = fields.Selection(
        selection=[
            ('returned', 'Returned in Cash or Bank'),
            ('salary', 'Recovered from Salary'),
        ],
        string='Unspent Balance',
        readonly=True,
        copy=False,
        tracking=True,
    )
    balance_amount = fields.Monetary(
        string='Unspent Amount', readonly=True, copy=False, currency_field='currency_id')
    balance_move_id = fields.Many2one(
        'account.move', string='Return Entry', readonly=True, copy=False)
    settlement_move_ids = fields.One2many(
        'account.move', 'expense_advance_id', string='Clearing and Return Entries', readonly=True)
    settlement_move_count = fields.Integer(
        string='Settlement Entries', compute='_compute_settlement_move_count', compute_sudo=True)

    # ------------------------------------------------------------------
    # Constraints
    # ------------------------------------------------------------------
    @api.constrains('settle_by_date', 'date_paid')
    def _check_settle_by_date(self):
        for advance in self:
            if advance.settle_by_date and advance.date_paid and advance.settle_by_date < advance.date_paid:
                raise ValidationError(self.env._(
                    "%(name)s was paid on %(paid)s, so it cannot be due to be "
                    "settled before that.",
                    name=advance.display_name,
                    paid=format_date(self.env, advance.date_paid)))

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------
    @api.depends_context('uid')
    @api.depends('state')
    def _compute_can_edit_settle_by(self):
        may_edit = (self.env.user.has_group(TEAM_APPROVER_GROUP)
                    or self.env.user.has_group(ACCOUNTANT_GROUP))
        for advance in self:
            advance.can_edit_settle_by = may_edit and advance.state not in ('settled', 'refused', 'cancelled')

    @api.depends('state', 'settle_by_date')
    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for advance in self:
            advance.is_overdue = bool(
                advance.state == 'paid' and advance.settle_by_date and advance.settle_by_date < today)

    def _search_is_overdue(self, operator, value):
        if operator != 'in':
            return NotImplemented
        overdue = [('state', '=', 'paid'), ('settle_by_date', '<', fields.Date.context_today(self))]
        if True in value:
            return overdue
        return [('id', 'not in', self._search(overdue))]

    @api.depends('acknowledgement_request_id.state', 'acknowledgement_request_id.completion_date')
    def _compute_acknowledgement(self):
        for advance in self:
            request = advance.acknowledgement_request_id
            state = ACKNOWLEDGEMENT_FROM_SIGN.get(request.state, 'none') if request else 'none'
            advance.acknowledgement_state = state
            advance.acknowledgement_date = request.completion_date if state == 'signed' else False

    @api.depends('acknowledgement_request_id')
    def _compute_acknowledgement_reference(self):
        for advance in self:
            advance.acknowledgement_reference = advance.acknowledgement_request_id.reference or False

    @api.depends('amount_requested', 'currency_id', 'settle_by_date', 'reason',
                 'line_ids.description', 'company_id')
    def _compute_acknowledgement_texts(self):
        Policy = self.env['hr.expense.advance.policy']
        for advance in self:
            advance.acknowledgement_amount_text = format_amount(
                self.env, advance.amount_requested, advance.currency_id)
            if advance.settle_by_date:
                advance.acknowledgement_settle_by_text = format_date(self.env, advance.settle_by_date)
            else:
                policy = Policy._for_company(advance.company_id)
                advance.acknowledgement_settle_by_text = policy and self.env._(
                    "Within %(days)s days of payment", days=policy.settle_days) or ''
            purpose = advance.reason or ', '.join(advance.line_ids.mapped('description'))
            purpose = ' '.join((purpose or '').split())
            advance.acknowledgement_purpose_text = purpose[:110] + ('...' if len(purpose) > 110 else '')

    def _compute_settlement_move_count(self):
        groups = self.env['account.move']._read_group(
            [('expense_advance_id', 'in', self.ids)], ['expense_advance_id'], ['__count'])
        counts = {advance.id: count for advance, count in groups}
        for advance in self:
            advance.settlement_move_count = counts.get(advance.id, 0)

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:
                self._check_field_rights({key for key, value in vals.items() if value})
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            self._check_field_rights(set(vals))
            if 'settle_by_date' in vals and any(
                    advance.state in ('settled', 'refused', 'cancelled') for advance in self):
                raise UserError(self.env._(
                    "The settle-by date of a settled, refused or cancelled "
                    "advance cannot be changed."))
            self._check_accounting_fields(set(vals))
        late = {key: vals[key] for key in vals if key in AFTER_DRAFT_FIELDS}
        rest = {key: value for key, value in vals.items() if key not in AFTER_DRAFT_FIELDS}
        result = True
        if rest or not late:
            result = super().write(rest)
        if late:
            # past the base request's draft-only lock on purpose: these are the
            # fields that exist to change after submission, and the rights to
            # each were checked just above
            result = super(AdvanceRequest, self).write(late)
        return result

    def _check_accounting_fields(self, keys):
        if not keys & ACCOUNTING_FIELDS:
            return
        past_draft = self.filtered(lambda advance: advance.state != 'draft')
        if not past_draft:
            return
        if not self.env.user.has_group(ACCOUNTANT_GROUP):
            raise UserError(self.env._(
                "%(name)s has already been submitted; only an accountant can "
                "change its accounting details.", name=past_draft[0].display_name))
        if past_draft.filtered(lambda advance: advance.state not in ('submitted', 'approved')):
            raise UserError(self.env._(
                "The accounting details of a paid, settled, refused or "
                "cancelled advance cannot be changed."))

    @api.model
    def _check_field_rights(self, keys):
        user = self.env.user
        kept = keys & MODULE_KEPT_FIELDS
        if kept:
            raise UserError(self.env._(
                "%(fields)s are kept up to date by the advance workflow and "
                "cannot be set by hand.",
                fields=', '.join(self._fields[key].string for key in sorted(kept))))
        if 'allocation_id' in keys and not user.has_group(APPROVER_GROUP):
            raise UserError(self.env._("Only an expense approver can link an advance to an allocation."))
        if 'settle_by_date' in keys and not (user.has_group(TEAM_APPROVER_GROUP)
                                             or user.has_group(ACCOUNTANT_GROUP)):
            raise UserError(self.env._(
                "The settle-by date is set by approvers and accountants."))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _advance_policy(self):
        self.ensure_one()
        return self.env['hr.expense.advance.policy']._for_company(self.company_id)

    def _employee_partner(self):
        """Who the employee is reached through: their user, else their work contact."""
        self.ensure_one()
        employee = self.employee_id.sudo()
        return employee.user_id.partner_id or employee.work_contact_id

    def _notify_employee(self, body):
        for advance in self:
            partner = advance._employee_partner()
            if not partner:
                advance.message_post(body=body)
                continue
            # a comment addressed to the employee: inbox or e-mail, as they chose
            advance.message_post(
                body=body,
                partner_ids=partner.ids,
                message_type='comment',
                subtype_xmlid='mail.mt_comment',
            )

    def _is_in_team_of(self, user):
        """Same reach as Odoo's own team approver for expenses."""
        self.ensure_one()
        employee = self.employee_id.sudo()
        if employee.expense_manager_id == user:
            return True
        if employee.department_id.manager_id.user_id == user:
            return True
        own = user.employee_ids
        if not own:
            return False
        return bool(self.env['hr.employee'].sudo().search_count([
            ('id', '=', employee.id),
            ('id', 'child_of', own.ids),
            ('id', 'not in', own.ids),
        ]))

    def _decision_block_reason(self):
        """Why the current user may not approve or refuse this advance, or False."""
        self.ensure_one()
        if self.env.su:
            return False
        user = self.env.user
        if self.company_id not in self.env.companies:
            return self.env._(
                "%(name)s belongs to %(company)s, which you are not working in.",
                name=self.display_name, company=self.company_id.name)
        if self.employee_id.sudo().user_id == user and not user.has_group(EXPENSE_ADMIN_GROUP):
            return self.env._(
                "%(name)s is your own advance. Somebody else has to decide it.",
                name=self.display_name)
        if user.has_group(APPROVER_GROUP):
            return False
        if user.has_group(TEAM_APPROVER_GROUP) and self._is_in_team_of(user):
            return False
        return self.env._(
            "You can only decide the advances of the people whose expenses you "
            "approve. %(name)s is not one of them.",
            name=self.display_name)

    def _check_can_decide(self):
        for advance in self:
            reason = advance._decision_block_reason()
            if reason:
                raise UserError(reason)

    def _approval_responsible(self):
        """The one person to ask: expense approver, else department manager."""
        self.ensure_one()
        employee = self.employee_id.sudo()
        for user in (employee.expense_manager_id, employee.department_id.manager_id.user_id):
            if user and user.active and user != employee.user_id and user.has_group(TEAM_APPROVER_GROUP):
                return user
        return self.env['res.users']

    def _open_advance_in_the_way(self):
        """Another advance of this employee that is asked for or paid out."""
        self.ensure_one()
        policy = self._advance_policy()
        if not policy or not policy.single_open_advance:
            return self.browse()
        if self.employee_id in policy.exempt_employee_ids:
            return self.browse()
        return self.sudo().search([
            ('employee_id', '=', self.employee_id.id),
            ('state', 'in', MONEY_OUT_STATES),
            ('id', '!=', self.id),
        ], order='date_request, id', limit=1)

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_submit(self):
        self.ensure_one()
        in_the_way = self._open_advance_in_the_way()
        if in_the_way and not self.allocation_id:
            raise UserError(self.env._(
                "%(employee)s already has an open advance, %(open)s (%(state)s). "
                "Settle it before asking for another one.",
                employee=self.employee_id.name,
                open=in_the_way.name,
                state=dict(in_the_way._fields['state']._description_selection(self.env))[in_the_way.state]))
        result = super().action_submit()
        if in_the_way:
            self.message_post(body=self.env._(
                "Created by an allocation while %(open)s is still open for this employee.",
                open=in_the_way.name))
        self._schedule_approval_activity()
        return result

    def _schedule_approval_activity(self):
        for advance in self:
            approver = advance._approval_responsible()
            if not approver:
                advance.message_post(body=self.env._(
                    "Nobody is set as this employee's expense approver or "
                    "department manager, so no one was asked personally. "
                    "Approvers find it under Advances > To Approve."))
                continue
            # the employee schedules a to-do for someone else on their own
            # request; scoped to this record and the approver worked out above
            advance.sudo().activity_schedule(
                'kx_expense_advance_sign.mail_activity_advance_approve',
                user_id=approver.id,
                summary=self.env._("Approve %(amount)s for %(employee)s",
                                   amount=format_amount(self.env, advance.amount_requested, advance.currency_id),
                                   employee=advance.employee_id.name),
            )

    def action_approve(self):
        self.ensure_one()
        self._check_can_decide()
        result = super(HrExpenseAdvance, self.with_context(advance_decision_checked=True)).action_approve()
        self.sudo().activity_feedback(['kx_expense_advance_sign.mail_activity_advance_approve'])
        self._notify_employee(self.env._(
            "Your advance %(name)s of %(amount)s has been approved.",
            name=self.name,
            amount=format_amount(self.env, self.amount_requested, self.currency_id)))
        policy = self._advance_policy()
        if policy.accountant_user_id:
            self.sudo().activity_schedule(
                'kx_expense_advance_sign.mail_activity_advance_pay',
                user_id=policy.accountant_user_id.id,
                summary=self.env._("Pay %(amount)s to %(employee)s",
                                   amount=format_amount(self.env, self.amount_requested, self.currency_id),
                                   employee=self.employee_id.name),
            )
        return result

    def action_refuse_wizard(self):
        self.ensure_one()
        self._check_can_decide()
        return super(HrExpenseAdvance, self.with_context(advance_decision_checked=True)).action_refuse_wizard()

    def refuse(self, reason):
        self._check_can_decide()
        result = super(HrExpenseAdvance, self.with_context(advance_decision_checked=True)).refuse(reason)
        self.sudo().activity_unlink([
            'kx_expense_advance_sign.mail_activity_advance_approve',
            'kx_expense_advance_sign.mail_activity_advance_pay',
        ])
        self._cancel_waiting_acknowledgement()
        # the reason is the one given with this refusal, never looked up
        self._notify_employee(self.env._(
            "Your advance %(name)s has been refused. Reason: %(reason)s",
            name=self.name, reason=reason.strip()))
        return result

    def action_reset_to_draft(self):
        # reopening keeps the base rule (expense approvers); the approve/refuse
        # relaxation must never leak into it
        return super(HrExpenseAdvance, self.with_context(advance_decision_checked=False)).action_reset_to_draft()

    def _ensure(self, group, what, from_states):
        if group == APPROVER_GROUP and self.env.context.get('advance_decision_checked'):
            # _check_can_decide() has just applied the team-approver rules
            group = False
        return super()._ensure(group, what, from_states)

    def action_pay(self):
        self.ensure_one()
        if self.env.user.has_group(ACCOUNTANT_GROUP) and self.state == 'approved':
            self._check_signature_before_payment()
        result = super().action_pay()
        policy = self._advance_policy()
        if not self.settle_by_date and policy:
            self.sudo().settle_by_date = self.date_paid + timedelta(days=policy.settle_days)
        self.sudo().activity_feedback(['kx_expense_advance_sign.mail_activity_advance_pay'])
        if self.settle_by_date:
            body = self.env._(
                "Your advance %(name)s of %(amount)s has been paid. Please record "
                "your expenses against it by %(date)s.",
                name=self.name,
                amount=format_amount(self.env, self.amount_requested, self.currency_id),
                date=format_date(self.env, self.settle_by_date))
        else:
            body = self.env._(
                "Your advance %(name)s of %(amount)s has been paid.",
                name=self.name,
                amount=format_amount(self.env, self.amount_requested, self.currency_id))
        self._notify_employee(body)
        return result

    def _check_signature_before_payment(self):
        policy = self._advance_policy()
        if not policy.require_signature_before_payment or self.acknowledgement_state == 'signed':
            return
        template = policy.acknowledgement_template_id
        if not template or not template.active:
            raise UserError(self.env._(
                "The advance policy requires a signed acknowledgement before "
                "payment, but its acknowledgement template is missing or "
                "archived. Fix the template on the advance policy, or turn the "
                "rule off."))
        waiting = self.env._("It was sent and is waiting for the employee.") \
            if self.acknowledgement_state == 'waiting' else \
            self.env._("Use Request Signature to send it.")
        raise UserError(self.env._(
            "%(name)s cannot be paid until %(employee)s has signed the advance "
            "acknowledgement. %(waiting)s",
            name=self.display_name, employee=self.employee_id.name, waiting=waiting))

    def action_mark_settled(self):
        self.ensure_one()
        may_close = (self.env.user.has_group(APPROVER_GROUP)
                     or self.env.user.has_group(ACCOUNTANT_GROUP))
        if (may_close and self.state == 'paid' and not self.balance_handling
                and float_compare(self.amount_remaining, 0.0,
                                  precision_rounding=self.currency_id.rounding) > 0):
            return self.action_open_close_wizard()
        result = super().action_mark_settled()
        self.sudo().activity_unlink(['kx_expense_advance_sign.mail_activity_advance_overdue'])
        return result

    def action_open_close_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Close %(name)s", name=self.name),
            'res_model': 'hr.expense.advance.close',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_advance_id': self.id},
        }

    # ------------------------------------------------------------------
    # Signed acknowledgement (Enterprise Sign)
    # ------------------------------------------------------------------
    def _check_can_request_acknowledgement(self):
        self.ensure_one()
        if not self.env.user.has_group(ACCOUNTANT_GROUP):
            if not self.env.user.has_group(TEAM_APPROVER_GROUP):
                raise UserError(self.env._(
                    "Only approvers and accountants can ask for an advance acknowledgement."))
            reason = self._decision_block_reason()
            if reason:
                raise UserError(reason)
        if self.state not in ('approved', 'paid'):
            raise UserError(self.env._(
                "An acknowledgement can be requested once the advance is "
                "approved, and until it is settled."))
        if self.acknowledgement_state == 'waiting':
            raise UserError(self.env._(
                "An acknowledgement for %(name)s is already waiting for the "
                "employee's signature.", name=self.display_name))
        if self.acknowledgement_state == 'signed':
            raise UserError(self.env._(
                "%(name)s has already been acknowledged.", name=self.display_name))

    def action_request_acknowledgement(self):
        self.ensure_one()
        self._check_can_request_acknowledgement()
        policy = self._advance_policy()
        template = policy.acknowledgement_template_id.sudo()
        if not template or not template.active:
            raise UserError(self.env._(
                "No acknowledgement template is set on the advance policy of "
                "%(company)s (Expenses > Configuration > Advance Policy).",
                company=self.company_id.name))
        employee_role, finance_role = policy._acknowledgement_roles(template)
        partner = self.employee_id.sudo().work_contact_id
        if not partner or not partner.email:
            raise UserError(self.env._(
                "%(employee)s has no work e-mail address, so the acknowledgement "
                "cannot be sent for signature. Add one on the employee.",
                employee=self.employee_id.name))
        if not self.env.user.email:
            raise UserError(self.env._(
                "Signature requests are sent from your e-mail address. Set one "
                "in your preferences first."))
        signers = [Command.create({'role_id': employee_role.id, 'partner_id': partner.id})]
        if finance_role:
            signers.append(Command.create({
                'role_id': finance_role.id, 'partner_id': self.env.user.partner_id.id}))
        # elevated: approvers and accountants need not have Sign rights. Only
        # this advance, only the policy's template, only these signers - none
        # of it comes from the caller.
        request = self.env['sign.request'].sudo().with_company(self.company_id).create({
            'template_id': template.id,
            'reference': self.env._("Advance Acknowledgement %(name)s", name=self.name),
            'subject': self.env._("Please sign the acknowledgement of advance %(name)s", name=self.name),
            'reference_doc': '%s,%s' % (self._name, self.id),
            'communication_company_id': self.company_id.id,
            'request_item_ids': signers,
        })
        self.sudo().acknowledgement_request_id = request
        self.message_post(body=self.env._(
            "Acknowledgement sent to %(partner)s for signature.", partner=partner.name))
        return True

    def _cancel_waiting_acknowledgement(self):
        for advance in self:
            request = advance.sudo().acknowledgement_request_id
            if request and request.state in ('sent', 'shared'):
                request.cancel()
                advance.message_post(body=self.env._(
                    "The acknowledgement waiting for signature was cancelled."))

    def action_open_acknowledgement(self):
        self.ensure_one()
        request = self.sudo().acknowledgement_request_id.sudo(False)
        if not request or not request.has_access('read'):
            raise UserError(self.env._(
                "Odoo Sign shows a signature request only to its sender, its "
                "signers and followers, and Sign managers. The signed document "
                "and its certificate are attached to this advance."))
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Acknowledgement"),
            'res_model': 'sign.request',
            'view_mode': 'form',
            'res_id': request.id,
        }

    # ------------------------------------------------------------------
    # Settlement entries
    # ------------------------------------------------------------------
    def action_open_settlement_moves(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Settlement Entries of %(name)s", name=self.name),
            'res_model': 'account.move',
            'view_mode': 'list,form',
            # Settlement entries are journal entries, not invoices: use core's
            # Journal Entries list instead of the default invoice list.
            'views': [(self.env.ref('account.view_move_tree').id, 'list'), (False, 'form')],
            'search_view_id': self.env.ref('account.view_account_move_filter').id,
            'domain': [('expense_advance_id', '=', self.id)],
            'context': {'create': False, 'default_move_type': 'entry', 'view_no_maturity': True},
        }

    def action_open_allocation(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Allocation"),
            'res_model': 'hr.expense.advance.allocation',
            'view_mode': 'form',
            'res_id': self.allocation_id.id,
        }

    # ------------------------------------------------------------------
    # Reminders
    # ------------------------------------------------------------------
    @api.model
    def _cron_remind_overdue_advances(self):
        today = fields.Date.context_today(self)
        for policy in self.env['hr.expense.advance.policy'].sudo().search([]):
            overdue = self.sudo().search([
                ('company_id', '=', policy.company_id.id),
                ('state', '=', 'paid'),
                ('settle_by_date', '<', today),
            ])
            cadence = timedelta(days=policy.reminder_interval)
            due = overdue.filtered(
                lambda advance: not advance.last_reminder_date
                or advance.last_reminder_date + cadence <= today)
            for advance in due:
                advance._send_overdue_reminder(policy, today)
        return True

    def _send_overdue_reminder(self, policy, today):
        self.ensure_one()
        remaining = format_amount(self.env, self.amount_remaining, self.currency_id)
        self._notify_employee(self.env._(
            "Reminder: advance %(name)s was due to be settled by %(date)s and "
            "%(remaining)s of it is not yet accounted for. Please record your "
            "expenses against it, or return what is left.",
            name=self.name, date=format_date(self.env, self.settle_by_date), remaining=remaining))
        approver = self.user_approve_id
        if policy.remind_approver and approver:
            if approver.active:
                already = self.activity_ids.filtered(
                    lambda activity: activity.user_id == approver
                    and activity.activity_type_id == self.env.ref(
                        'kx_expense_advance_sign.mail_activity_advance_overdue'))
                if not already:
                    self.activity_schedule(
                        'kx_expense_advance_sign.mail_activity_advance_overdue',
                        user_id=approver.id,
                        summary=self.env._("%(employee)s has not settled %(name)s",
                                           employee=self.employee_id.name, name=self.name),
                    )
            elif not self.approver_gone_noted:
                self.message_post(body=self.env._(
                    "%(approver)s, who approved this advance, is no longer an "
                    "active user, so only the employee is being reminded.",
                    approver=approver.name))
                self.approver_gone_noted = True
        self.last_reminder_date = today

    # ------------------------------------------------------------------
    # Printed request
    # ------------------------------------------------------------------
    def _report_signature_rows(self):
        """Signature block of the printed request (empty when the policy is off).

        Saved Sign signatures are readable by system administrators only in
        19.0. They are read elevated here, for the three users who acted on
        this advance and nobody else, and only while rendering it.
        """
        self.ensure_one()
        policy = self._advance_policy()
        if not policy.print_saved_signatures:
            return []
        rows = []
        for label, user, date in (
                (self.env._("Submitted by"), self.user_submit_id, self.date_submit),
                (self.env._("Approved by"), self.user_approve_id, self.date_approve),
                (self.env._("Paid by"), self.user_paid_id, self.date_paid)):
            user_sudo = user.sudo()
            rows.append({
                'label': label,
                'name': user_sudo.name or '',
                'job': (user_sudo.employee_id.job_title or '') if user else '',
                'date': format_date(self.env, date) if date else '',
                'image': user_sudo.sign_signature if user else False,
            })
        return rows
