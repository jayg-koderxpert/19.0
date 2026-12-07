import logging
from datetime import timedelta

import psycopg2
from markupsafe import Markup

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import format_date

_logger = logging.getLogger(__name__)

# Fields a person who prepares the move may set while it is a draft.
DRAFT_FIELDS = {
    'employee_id', 'dest_company_id', 'effective_date', 'reason', 'note',
    'dest_department_id', 'dest_job_id', 'dest_job_title', 'dest_manager_id',
    'dest_address_id', 'dest_work_location_id', 'dest_calendar_id',
    'new_contract', 'contract_type_id', 'new_wage',
    'move_badge_pin', 'link_user', 'replacement_manager_id', 'approver_id',
}
# Fields an HR Administrator may still complete while the move waits for a decision.
REVIEW_FIELDS = {
    'note', 'dest_department_id', 'dest_job_id', 'dest_job_title', 'dest_manager_id',
    'dest_address_id', 'dest_work_location_id', 'dest_calendar_id',
    'new_contract', 'contract_type_id', 'new_wage',
    'move_badge_pin', 'link_user', 'replacement_manager_id', 'approver_id',
}
# Fields only the workflow itself writes.
WORKFLOW_FIELDS = {
    'state', 'submitted_by_id', 'submitted_on', 'decided_by_id', 'decided_on',
    'refusal_reason', 'applied_on', 'result_version_id', 'new_employee_id',
}

# Pay decisions on a transfer, and the version field whose edit right each one needs.
PAY_FIELDS = {'new_wage': 'wage', 'contract_type_id': 'contract_type_id'}
# Contract terms written on a version when a transfer is carried out.
CONTRACT_FIELDS = ('contract_date_start', 'contract_date_end', 'contract_type_id', 'wage')

# Personal data carried from the old employee record to the new one on a company transfer.
PERSON_FIELDS = (
    'name', 'legal_name', 'image_1920', 'private_phone', 'private_email', 'lang',
    'place_of_birth', 'country_of_birth', 'birthday', 'birthday_public_display',
    'emergency_contact', 'emergency_phone', 'work_phone', 'mobile_phone', 'work_email',
    'permit_no', 'visa_no', 'visa_expire', 'work_permit_expiration_date', 'has_work_permit',
    'certificate', 'study_field', 'study_school', 'private_car_plate', 'tz', 'color',
    'id_card', 'driving_license',
    # stored on the employee's version
    'country_id', 'identification_id', 'ssnid', 'passport_id', 'passport_expiration_date',
    'sex', 'private_street', 'private_street2', 'private_city', 'private_state_id',
    'private_zip', 'private_country_id', 'distance_home_work', 'distance_home_work_unit',
    'marital', 'spouse_complete_name', 'spouse_birthdate', 'children', 'employee_type',
)


class HrEmployeeTransfer(models.Model):
    _name = 'hr.employee.transfer'
    _description = 'Employee Transfer'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'effective_date desc, id desc'

    def _approver_domain(self):
        group = self.env.ref('hr.group_hr_manager')
        return ("[('share', '=', False), ('company_ids', 'in', dest_company_id), "
                "('all_group_ids', 'in', %s)]" % group.id)

    name = fields.Char('Reference', readonly=True, copy=False, default=lambda self: self.env._('New'))
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('done', 'Done'),
        ('refused', 'Refused'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', required=True, readonly=True, copy=False, tracking=True, index=True,
        group_expand='_expand_states')
    employee_id = fields.Many2one(
        'hr.employee', 'Employee', required=True, index=True, tracking=True,
        domain="[('company_id', 'in', allowed_company_ids)]")
    employee_name = fields.Char(related='employee_id.name', string='Employee Name', store=True)
    company_id = fields.Many2one(
        'res.company', 'From Company', compute='_compute_company_id', store=True, index=True, precompute=True,
        help="Company the employee works for when the transfer is prepared.")
    dest_company_id = fields.Many2one(
        'res.company', 'To Company', compute='_compute_dest_company_id', store=True, precompute=True,
        readonly=False, required=True, tracking=True, index=True,
        help="Leave the employee's own company for a move inside the company. "
             "Pick another company or branch to transfer the person there.")
    dest_currency_id = fields.Many2one(related='dest_company_id.currency_id', string='Destination Currency')
    transfer_type = fields.Selection([
        ('internal', 'Internal move'),
        ('company', 'Company transfer'),
    ], string='Kind', compute='_compute_transfer_type', store=True, index=True, precompute=True)
    effective_date = fields.Date(
        'Effective Date', required=True, tracking=True, copy=False,
        default=lambda self: fields.Date.context_today(self),
        help="First day in the new post. The change is carried out on this day.")
    reason = fields.Text('Reason', help="Why the move is made. Needed before submitting.")
    note = fields.Html('Internal Notes')

    # From side: frozen picture of the post the person leaves.
    from_department = fields.Char('From Department', compute='_compute_snapshot', store=True)
    from_job = fields.Char('From Job Position', compute='_compute_snapshot', store=True)
    from_job_title = fields.Char('From Job Title', compute='_compute_snapshot', store=True)
    from_manager = fields.Char('From Manager', compute='_compute_snapshot', store=True)
    from_address = fields.Char('From Work Address', compute='_compute_snapshot', store=True)
    from_location = fields.Char('From Work Location', compute='_compute_snapshot', store=True)
    from_schedule = fields.Char('From Working Hours', compute='_compute_snapshot', store=True)
    source_department_id = fields.Many2one(
        'hr.department', 'Department Left', compute='_compute_snapshot', store=True)
    employee_user_id = fields.Many2one(
        'res.users', 'User Account', compute='_compute_snapshot', store=True,
        help="The login linked to the employee when the transfer was prepared.")

    # To side.
    dest_department_id = fields.Many2one(
        'hr.department', 'To Department', tracking=True,
        domain="[('company_id', 'in', [dest_company_id, False])]")
    dest_job_id = fields.Many2one(
        'hr.job', 'To Job Position', tracking=True,
        domain="[('company_id', 'in', [dest_company_id, False])]")
    dest_job_title = fields.Char('To Job Title', tracking=True)
    dest_manager_id = fields.Many2one(
        'hr.employee', 'To Manager', tracking=True,
        domain="[('company_id', '=', dest_company_id), ('id', '!=', employee_id)]")
    dest_address_id = fields.Many2one(
        'res.partner', 'To Work Address', tracking=True,
        domain="[('company_id', 'in', [dest_company_id, False])]")
    dest_work_location_id = fields.Many2one(
        'hr.work.location', 'To Work Location', tracking=True,
        domain="[('company_id', '=', dest_company_id)]")
    dest_calendar_id = fields.Many2one(
        'resource.calendar', 'To Working Hours', tracking=True,
        domain="[('company_id', 'in', [dest_company_id, False])]")

    # Contract terms: Odoo keeps contract data for HR Administrators only.
    new_contract = fields.Boolean(
        'Start a New Contract', compute='_compute_new_contract', store=True, readonly=False,
        groups='hr.group_hr_manager',
        help="End the running contract the day before the effective date and start a new "
             "one on the effective date.")
    contract_type_id = fields.Many2one(
        'hr.contract.type', 'New Contract Type', groups='hr.group_hr_manager',
        help="Leave empty to keep the current contract type.")
    new_wage = fields.Monetary(
        'New Wage', currency_field='dest_currency_id', groups='hr.group_hr_manager',
        help="Monthly gross wage in the destination company's currency. "
             "Leave at zero to keep the current wage.")
    had_contract = fields.Boolean(
        'Under Contract', compute='_compute_had_contract', compute_sudo=True,
        groups='hr.group_hr_manager',
        help="The employee is under contract on the day before the effective date.")

    # Carry-over options for a company transfer.
    move_badge_pin = fields.Boolean(
        'Move Badge ID and PIN', default=True,
        help="Give the badge ID and PIN to the new employee record and clear them on the old one.")
    link_user = fields.Boolean(
        'Link the User Account', compute='_compute_link_user', store=True, readonly=False,
        help="Link the employee's login to the new employee record. The user must already "
             "be allowed in the destination company.")
    replacement_manager_id = fields.Many2one(
        'hr.employee', 'New Manager for Direct Reports',
        domain="[('company_id', '=', company_id), ('id', '!=', employee_id)]",
        help="The employee's direct reports get this manager when the transfer is carried "
             "out. Leave empty and they are left without a manager.")
    direct_report_count = fields.Integer(
        'Direct Reports', compute='_compute_direct_report_count', compute_sudo=True)

    # Decision trail.
    approver_id = fields.Many2one(
        'res.users', 'Approver', tracking=True, compute='_compute_approver_id', store=True,
        readonly=False, domain=_approver_domain,
        help="HR Administrator of the destination company asked to decide.")
    submitted_by_id = fields.Many2one('res.users', 'Submitted By', readonly=True, copy=False)
    submitted_on = fields.Datetime('Submitted On', readonly=True, copy=False)
    decided_by_id = fields.Many2one('res.users', 'Decided By', readonly=True, copy=False)
    decided_on = fields.Datetime('Decided On', readonly=True, copy=False)
    refusal_reason = fields.Text('Refusal Reason', readonly=True, copy=False)
    applied_on = fields.Datetime('Carried Out On', readonly=True, copy=False)

    # Results.
    result_version_id = fields.Many2one('hr.version', 'Resulting Version', readonly=True, copy=False)
    new_employee_id = fields.Many2one('hr.employee', 'New Employee Record', readonly=True, copy=False)

    is_due = fields.Boolean('Due', compute='_compute_is_due')
    can_edit_destination = fields.Boolean(compute='_compute_can_edit_destination')
    can_set_pay = fields.Boolean(compute='_compute_can_set_pay')

    def _expand_states(self, states, domain):
        # Kanban columns in workflow order, also when empty.
        return [key for key, _label in self._fields['state'].selection]

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------

    @api.depends('employee_id')
    def _compute_company_id(self):
        for transfer in self:
            transfer.company_id = transfer.employee_id.company_id

    @api.depends('employee_id')
    def _compute_dest_company_id(self):
        # Choosing (another) employee starts from a move inside their own company.
        for transfer in self:
            transfer.dest_company_id = transfer.employee_id.company_id

    @api.depends('company_id', 'dest_company_id')
    def _compute_transfer_type(self):
        for transfer in self:
            if transfer.dest_company_id and transfer.company_id and transfer.dest_company_id != transfer.company_id:
                transfer.transfer_type = 'company'
            else:
                transfer.transfer_type = 'internal'

    @api.depends('employee_id')
    def _compute_snapshot(self):
        for transfer in self:
            transfer.update(transfer._snapshot_values())

    def _snapshot_values(self):
        employee = self.employee_id.sudo()
        version = employee.version_id
        return {
            'from_department': version.department_id.display_name or False,
            'from_job': version.job_id.display_name or False,
            'from_job_title': version.job_title or False,
            'from_manager': employee.parent_id.name or False,
            'from_address': version.address_id.display_name or False,
            'from_location': version.work_location_id.display_name or False,
            'from_schedule': version.resource_calendar_id.display_name or False,
            'source_department_id': version.department_id.id,
            'employee_user_id': employee.user_id.id,
        }

    @api.depends('employee_id', 'effective_date', 'transfer_type')
    def _compute_new_contract(self):
        for transfer in self:
            transfer.new_contract = transfer.transfer_type == 'company' and transfer._contract_before()[0]

    @api.depends('employee_id', 'effective_date')
    def _compute_had_contract(self):
        for transfer in self:
            transfer.had_contract = bool(transfer._contract_before()[0])

    @api.depends('employee_id', 'transfer_type')
    def _compute_link_user(self):
        for transfer in self:
            transfer.link_user = transfer.transfer_type == 'company' and bool(transfer.employee_id.sudo().user_id)

    @api.depends('employee_id')
    def _compute_direct_report_count(self):
        for transfer in self:
            transfer.direct_report_count = len(transfer.employee_id.sudo().child_ids)

    @api.depends('dest_company_id', 'employee_id')
    def _compute_approver_id(self):
        group = self.env.ref('hr.group_hr_manager')
        for transfer in self:
            company = transfer.dest_company_id
            person = transfer.employee_id.sudo().user_id
            if not company:
                continue
            if transfer.approver_id and transfer._is_valid_approver(transfer.approver_id):
                continue
            candidates = self.env['res.users'].sudo().search([
                ('share', '=', False),
                ('company_ids', 'in', company.id),
                ('all_group_ids', 'in', group.id),
                ('id', '!=', SUPERUSER_ID),
            ], order='id')
            candidates -= person
            me = self.env.user
            transfer.approver_id = me if me in candidates else candidates[:1]

    def _is_valid_approver(self, user):
        self.ensure_one()
        return (
            user.has_group('hr.group_hr_manager')
            and self.dest_company_id in user.sudo().company_ids
            and user != self.employee_id.sudo().user_id
        )

    @api.depends('state', 'effective_date')
    def _compute_is_due(self):
        today = fields.Date.context_today(self)
        for transfer in self:
            transfer.is_due = transfer.state == 'approved' and transfer.effective_date <= today

    @api.depends('state')
    @api.depends_context('uid')
    def _compute_can_edit_destination(self):
        is_admin = self.env.user.has_group('hr.group_hr_manager')
        for transfer in self:
            transfer.can_edit_destination = transfer.state == 'draft' or (
                transfer.state == 'submitted' and is_admin)

    @api.depends_context('uid')
    def _compute_can_set_pay(self):
        allowed = self._may_set_pay()
        for transfer in self:
            transfer.can_set_pay = allowed

    @api.onchange('dest_company_id')
    def _onchange_dest_company_id(self):
        company = self.dest_company_id
        for fname in ('dest_department_id', 'dest_job_id', 'dest_address_id', 'dest_calendar_id'):
            record = self[fname]
            if record and record.company_id and record.company_id != company:
                self[fname] = False
        if self.dest_manager_id and self.dest_manager_id.company_id != company:
            self.dest_manager_id = False
        if self.dest_work_location_id and self.dest_work_location_id.company_id != company:
            self.dest_work_location_id = False

    @api.onchange('dest_job_id')
    def _onchange_dest_job_id(self):
        if self.dest_job_id:
            self.dest_job_title = self.dest_job_id.name

    # ------------------------------------------------------------------
    # Contract helpers (read with elevated rights: contract dates are
    # administrator-only fields and the requester may be an HR Officer)
    # ------------------------------------------------------------------

    def _contract_before(self):
        """(start, end) of the contract running the day before the effective date."""
        self.ensure_one()
        if not self.employee_id or not self.effective_date:
            return False, False
        return self.employee_id.sudo()._get_contract_dates(self.effective_date - timedelta(days=1))

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._check_pay_values(vals)
            if not self.env.context.get('transfer_workflow'):
                for fname in WORKFLOW_FIELDS:
                    vals.pop(fname, None)
            if not vals.get('name') or vals['name'] == self.env._('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.employee.transfer') or self.env._('New')
        return super().create(vals_list)

    def write(self, vals):
        self._check_pay_values(vals)
        if not self.env.context.get('transfer_workflow'):
            blocked = set(vals) & WORKFLOW_FIELDS
            if blocked:
                raise UserError(self.env._(
                    "The status and decision of a transfer change only through its buttons."))
            changed = set(vals) & DRAFT_FIELDS
            if changed:
                is_admin = self.env.user.has_group('hr.group_hr_manager')
                for transfer in self:
                    if transfer.state == 'draft':
                        continue
                    if transfer.state == 'submitted' and is_admin and changed <= REVIEW_FIELDS:
                        continue
                    if changed == {'note'} and transfer.state != 'done':
                        continue
                    raise UserError(self.env._(
                        "Transfer %(name)s can no longer be changed (status: %(state)s).",
                        name=transfer.name, state=transfer._state_label()))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft_or_cancelled(self):
        for transfer in self:
            if transfer.state not in ('draft', 'cancelled'):
                raise UserError(self.env._(
                    "Only draft or cancelled transfers can be deleted. %(name)s is %(state)s.",
                    name=transfer.name, state=transfer._state_label()))

    def _state_label(self):
        return dict(self._fields['state']._description_selection(self.env)).get(self.state)

    def _workflow_write(self, vals):
        return self.with_context(transfer_workflow=True).write(vals)

    # ------------------------------------------------------------------
    # Rights (checked on every transition, never only in the views)
    # ------------------------------------------------------------------

    def _check_officer(self):
        if self.env.su:
            return
        if not self.env.user.has_group('hr.group_hr_user'):
            raise AccessError(self.env._("Only HR Officers can prepare transfers."))

    def _check_decider(self):
        """HR Administrator of the destination company (and of the source company for an
        internal move), never the person being moved."""
        if self.env.su:
            return
        user = self.env.user
        if not user.has_group('hr.group_hr_manager'):
            raise AccessError(self.env._("Only HR Administrators can decide or carry out transfers."))
        allowed = user.sudo().company_ids
        for transfer in self:
            if transfer.dest_company_id not in allowed:
                raise AccessError(self.env._(
                    "You are not allowed in %(company)s, the destination of %(name)s.",
                    company=transfer.dest_company_id.name, name=transfer.name))
            if transfer.transfer_type == 'internal' and transfer.company_id not in allowed:
                raise AccessError(self.env._(
                    "You are not allowed in %(company)s, where %(name)s takes place.",
                    company=transfer.company_id.name, name=transfer.name))
            if transfer.employee_id.sudo().user_id == user:
                raise AccessError(self.env._(
                    "You cannot decide or carry out your own transfer (%(name)s).", name=transfer.name))

    def _may_set_pay(self):
        """Whether the current user may set wages and contract types, as Odoo defines it in
        this database: HR Administrators in core, Payroll Officers once Payroll is installed."""
        Version = self.env['hr.version']
        return all(Version._has_field_access(Version._fields[fname], 'write')
                   for fname in PAY_FIELDS.values())

    def _check_pay_values(self, vals):
        """A new wage or contract type on a transfer is a pay decision: it needs the right to
        edit that data on the employee. Carrying the current terms over does not."""
        if self.env.su or not any(vals.get(fname) for fname in PAY_FIELDS):
            return
        if not self._may_set_pay():
            raise AccessError(self.env._(
                "You are not allowed to change wages or contract types, so you cannot set the "
                "new wage or contract type of a transfer. Ask someone who manages contracts."))

    def _check_own_or_admin(self):
        if self.env.su or self.env.user.has_group('hr.group_hr_manager'):
            return
        for transfer in self:
            if transfer.create_uid != self.env.user:
                raise AccessError(self.env._(
                    "HR Officers can only withdraw or reopen transfers they prepared themselves. "
                    "%(name)s was prepared by %(user)s.",
                    name=transfer.name, user=transfer.create_uid.name))

    # ------------------------------------------------------------------
    # Checks
    # ------------------------------------------------------------------

    def _belongs_to(self, record, company, allow_shared=True):
        if not record:
            return True
        owner = record.company_id
        return owner == company or (allow_shared and not owner)

    def _find_problems(self, stage):
        """Return the list of reasons why the transfer cannot pass ``stage``
        ('submit', 'approve' or 'apply')."""
        self.ensure_one()
        problems = []
        _ = self.env._
        employee = self.employee_id.sudo()
        sudo_self = self.sudo()
        eff = self.effective_date
        target = self.dest_company_id

        if not (self.reason or '').strip():
            problems.append(_("Give the reason for the transfer."))
        if not employee.active:
            problems.append(_("%(employee)s is archived.", employee=employee.name))
        if not target.sudo().active:
            problems.append(_("The destination company %(company)s is archived.", company=target.sudo().name))
        if stage == 'submit' and not self.approver_id:
            problems.append(_("Choose the HR Administrator who approves the transfer."))
        elif self.approver_id and stage == 'submit' and not self._is_valid_approver(self.approver_id):
            problems.append(_(
                "%(user)s cannot approve this transfer: the approver must be an HR Administrator "
                "allowed in %(company)s and not the person being transferred.",
                user=self.approver_id.name, company=target.name))

        versions = employee.with_context(active_test=False).version_ids.filtered('active')
        latest = max(versions.mapped('date_version')) if versions else False
        if latest and eff < latest:
            problems.append(_(
                "The effective date %(date)s is before the employee's latest version (%(latest)s). "
                "A transfer cannot rewrite history: choose %(latest)s or later.",
                date=format_date(self.env, eff), latest=format_date(self.env, latest)))

        duplicate = self.sudo().search([
            ('id', '!=', self.id),
            ('employee_id', '=', employee.id),
            ('state', 'in', ('submitted', 'approved')),
        ], limit=1)
        if duplicate:
            problems.append(_(
                "%(employee)s already has an open transfer: %(other)s.",
                employee=employee.name, other=duplicate.name))

        if sudo_self.new_contract or self.transfer_type == 'company':
            later_contract = versions.filtered(
                lambda v: v.sudo().contract_date_start and v.sudo().contract_date_start >= eff)
            if later_contract:
                problems.append(_(
                    "A contract of %(employee)s starts on or after the effective date; it cannot be "
                    "ended the day before. Change the effective date or that contract first.",
                    employee=employee.name))

        if self.transfer_type == 'internal':
            company = self.company_id
            for record in (self.dest_department_id, self.dest_job_id, self.dest_address_id,
                           self.dest_calendar_id):
                if not self._belongs_to(record, company):
                    problems.append(_("%(record)s does not belong to %(company)s.",
                                      record=record.display_name, company=company.name))
            for record in (self.dest_manager_id, self.dest_work_location_id):
                if not self._belongs_to(record, company, allow_shared=False):
                    problems.append(_("%(record)s does not belong to %(company)s.",
                                      record=record.display_name, company=company.name))
            if self.dest_manager_id == employee:
                problems.append(_("An employee cannot be their own manager."))
            if sudo_self.new_contract and versions.filtered(lambda v: v.date_version > eff):
                problems.append(_(
                    "%(employee)s has versions planned after the effective date; a new contract "
                    "cannot start before them.", employee=employee.name))
            if not self._internal_changes():
                problems.append(_(
                    "Nothing to change: pick at least one new value (department, job, manager, "
                    "work address, location, working hours or contract terms)."))
        else:
            for record in (self.dest_department_id, self.dest_job_id, self.dest_address_id,
                           self.dest_calendar_id):
                if not self._belongs_to(record, target):
                    problems.append(_("%(record)s does not belong to %(company)s.",
                                      record=record.display_name, company=target.name))
            for record in (self.dest_manager_id, self.dest_work_location_id):
                if not self._belongs_to(record, target, allow_shared=False):
                    problems.append(_("%(record)s does not belong to %(company)s.",
                                      record=record.display_name, company=target.name))
            user = employee.user_id
            if self.link_user and user and target not in user.sudo().company_ids:
                problems.append(_(
                    "The user %(user)s is not allowed in %(company)s. Ask an administrator to add "
                    "%(company)s to the user's allowed companies (Settings > Users), or untick "
                    "\"Link the User Account\". This module never changes user rights.",
                    user=user.name, company=target.name))
            if self.move_badge_pin:
                Employee = self.env['hr.employee'].sudo().with_context(active_test=False)
                if employee.barcode:
                    clash = Employee.search([('barcode', '=', employee.barcode), ('id', '!=', employee.id)], limit=1)
                    if clash:
                        problems.append(_("Badge ID %(badge)s is already used by %(other)s.",
                                          badge=employee.barcode, other=clash.name))
                if employee.pin:
                    clash = Employee.with_context(active_test=True).search([
                        ('pin', '=', employee.pin), ('company_id', '=', target.id),
                        ('id', '!=', employee.id)], limit=1)
                    if clash:
                        problems.append(_("The PIN of %(employee)s is already used by %(other)s in %(company)s.",
                                          employee=employee.name, other=clash.name, company=target.name))
            replacement = self.replacement_manager_id.sudo()
            if replacement and (replacement == employee or replacement.company_id != self.company_id
                                or not replacement.active):
                problems.append(_(
                    "The new manager for direct reports must be another active employee of %(company)s.",
                    company=self.company_id.name))
            if stage in ('approve', 'apply') and sudo_self.new_contract and not sudo_self.new_wage:
                current = employee._get_version(eff - timedelta(days=1))
                if (current.wage and current.currency_id != target.currency_id):
                    problem = _(
                        "%(company)s pays in %(currency)s: enter the new wage before approving.",
                        company=target.name, currency=target.currency_id.name)
                    if not self._may_set_pay():
                        problem += " " + _("Only someone who manages contracts can enter it.")
                    problems.append(problem)
        return problems

    def _check_ready(self, stage):
        for transfer in self:
            problems = transfer._find_problems(stage)
            if problems:
                raise ValidationError(
                    self.env._("%(name)s cannot go ahead:", name=transfer.name) + "\n- " + "\n- ".join(problems))

    def _target_version(self):
        self.ensure_one()
        return self.employee_id.sudo()._get_version(self.effective_date)

    def _internal_changes(self):
        """Values to write on the employee's version for an internal move."""
        self.ensure_one()
        current = self._target_version()
        sudo_self = self.sudo()
        changes = {}
        pairs = (
            ('department_id', self.dest_department_id),
            ('job_id', self.dest_job_id),
            ('address_id', self.dest_address_id),
            ('work_location_id', self.dest_work_location_id),
            ('resource_calendar_id', self.dest_calendar_id),
        )
        for fname, value in pairs:
            if value and current[fname] != value:
                changes[fname] = value.id
        if self.dest_job_title and self.dest_job_title != current.job_title:
            changes['job_title'] = self.dest_job_title
        if sudo_self.contract_type_id and sudo_self.contract_type_id != current.sudo().contract_type_id:
            changes['contract_type_id'] = sudo_self.contract_type_id.id
        if sudo_self.new_wage and sudo_self.new_wage != current.sudo().wage:
            changes['wage'] = sudo_self.new_wage
        manager_change = self.dest_manager_id and self.dest_manager_id != self.employee_id.sudo().parent_id
        if changes or manager_change or sudo_self.new_contract:
            changes.setdefault('_any', True)
        return changes

    def _warnings(self):
        """Things HR should know when approving; they do not block."""
        self.ensure_one()
        _ = self.env._
        warnings = []
        employee = self.employee_id.sudo()
        if self.transfer_type == 'company':
            led = self.env['hr.department'].sudo().search([('manager_id', '=', employee.id)])
            if led:
                warnings.append(_(
                    "%(employee)s manages %(departments)s. Those departments keep this manager "
                    "until you change them.",
                    employee=employee.name, departments=", ".join(led.mapped('display_name'))))
            if employee.child_ids and not self.replacement_manager_id:
                warnings.append(_(
                    "%(count)s direct report(s) of %(employee)s will be left without a manager.",
                    count=len(employee.child_ids), employee=employee.name))
        return warnings

    # ------------------------------------------------------------------
    # Workflow buttons
    # ------------------------------------------------------------------

    def action_submit(self):
        self._check_officer()
        for transfer in self:
            if transfer.state != 'draft':
                raise UserError(self.env._("Only draft transfers can be submitted."))
            # Refresh the frozen picture of the post being left. Written with elevated
            # rights because the snapshot fields are computed (not user-editable).
            snapshot = transfer._snapshot_values()
            stale = {k: v for k, v in snapshot.items()
                     if (transfer[k].id if isinstance(transfer[k], models.BaseModel) else transfer[k]) != v}
            if stale:
                transfer.sudo().write(stale)
            transfer._check_ready('submit')
            transfer._workflow_write({
                'state': 'submitted',
                'submitted_by_id': self.env.user.id,
                'submitted_on': fields.Datetime.now(),
            })
            transfer.activity_schedule(
                'mail.mail_activity_data_todo',
                user_id=transfer.approver_id.id,
                summary=self.env._("Decide transfer %(name)s", name=transfer.name),
                note=self.env._("%(employee)s, effective %(date)s.",
                                employee=transfer.employee_name,
                                date=format_date(self.env, transfer.effective_date)),
            )
        return True

    def action_approve(self):
        self._check_decider()
        messages = []
        failed = False
        for transfer in self:
            if transfer.state != 'submitted':
                raise UserError(self.env._("Only submitted transfers can be approved."))
            transfer._check_ready('approve')
            warnings = transfer._warnings()
            transfer._workflow_write({
                'state': 'approved',
                'decided_by_id': self.env.user.id,
                'decided_on': fields.Datetime.now(),
            })
            transfer.activity_feedback(['mail.mail_activity_data_todo'],
                                       feedback=self.env._("Approved"))
            if warnings:
                transfer.message_post(body=Markup("<br/>").join(warnings))
                messages += warnings
            if transfer.is_due:
                error = transfer._carry_out_safely()
                if error:
                    failed = True
                    messages.append(error)
        return self._notify(messages, failed)

    def action_apply_now(self):
        self._check_decider()
        self.invalidate_recordset(['is_due'])
        messages = []
        for transfer in self:
            if not transfer.is_due:
                raise UserError(self.env._(
                    "%(name)s can be carried out from %(date)s, once approved.",
                    name=transfer.name, date=format_date(self.env, transfer.effective_date)))
            error = transfer._carry_out_safely()
            if error:
                messages.append(error)
        return self._notify(messages, bool(messages))

    def action_open_refusal(self):
        self._check_decider()
        if any(t.state != 'submitted' for t in self):
            raise UserError(self.env._("Only submitted transfers can be refused."))
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Refuse Transfer'),
            'res_model': 'hr.employee.transfer.refusal',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_transfer_id': self.id},
        }

    def _refuse(self, reason):
        self._check_decider()
        if not (reason or '').strip():
            raise UserError(self.env._("Give the reason for the refusal."))
        for transfer in self:
            if transfer.state != 'submitted':
                raise UserError(self.env._("Only submitted transfers can be refused."))
            transfer._workflow_write({
                'state': 'refused',
                'decided_by_id': self.env.user.id,
                'decided_on': fields.Datetime.now(),
                'refusal_reason': reason,
            })
            transfer.activity_feedback(['mail.mail_activity_data_todo'],
                                       feedback=self.env._("Refused"))
            transfer.message_post(body=self.env._("Refused: %(reason)s", reason=reason))
        return True

    def action_cancel(self):
        self._check_officer()
        self._check_own_or_admin()
        is_admin = self.env.su or self.env.user.has_group('hr.group_hr_manager')
        allowed = ('draft', 'submitted', 'approved') if is_admin else ('draft', 'submitted')
        for transfer in self:
            if transfer.state not in allowed:
                raise UserError(self.env._(
                    "Transfer %(name)s cannot be cancelled (status: %(state)s).",
                    name=transfer.name, state=transfer._state_label()))
        self._workflow_write({'state': 'cancelled'})
        self.activity_unlink(['mail.mail_activity_data_todo'])
        return True

    def action_reset_draft(self):
        self._check_officer()
        self._check_own_or_admin()
        for transfer in self:
            if transfer.state not in ('refused', 'cancelled'):
                raise UserError(self.env._("Only refused or cancelled transfers go back to draft."))
        self._workflow_write({
            'state': 'draft',
            'submitted_by_id': False,
            'submitted_on': False,
            'decided_by_id': False,
            'decided_on': False,
            'refusal_reason': False,
        })
        return True

    def action_print_letter(self):
        if any(t.state not in ('approved', 'done') for t in self):
            raise UserError(self.env._("The transfer letter is available once the transfer is approved."))
        return self.env.ref('kx_employee_reassignment.action_report_transfer_letter').report_action(self)

    def action_open_new_employee(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'res_id': self.new_employee_id.id,
            'view_mode': 'form',
        }

    def _notify(self, messages, failed):
        if not messages:
            return True
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': self.env._("Transfer not carried out") if failed else self.env._("Please note"),
                'message': "\n".join(messages),
                'type': 'danger' if failed else 'warning',
                'sticky': failed,
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }

    # ------------------------------------------------------------------
    # Carrying out the transfer
    # ------------------------------------------------------------------

    def _carry_out_safely(self):
        """Carry out in a savepoint: on failure everything done so far is undone, the
        transfer stays Approved and the reason is posted on it. Returns the error text."""
        self.ensure_one()
        try:
            with self.env.cr.savepoint():
                self._carry_out()
        except (UserError, psycopg2.Error) as error:
            text = error.args[0] if isinstance(error, UserError) else str(error).strip()
            message = self.env._("%(name)s could not be carried out: %(error)s", name=self.name, error=text)
            self.message_post(body=message)
            _logger.info("Transfer %s not carried out: %s", self.name, text)
            return message
        return False

    def _carry_out(self):
        self.ensure_one()
        self._check_decider()
        if self.state != 'approved':
            raise UserError(self.env._("Only approved transfers can be carried out."))
        self._check_ready('apply')
        if self.transfer_type == 'internal':
            values = self._carry_out_internal()
        else:
            values = self._carry_out_company()
        values.update(state='done', applied_on=fields.Datetime.now())
        self._workflow_write(values)
        self.message_post(body=self.env._("Transfer carried out."))

    def _carry_out_internal(self):
        """One dated version of the employee, through Odoo's own version mechanism."""
        employee = self.employee_id
        eff = self.effective_date
        changes = self._internal_changes()
        changes.pop('_any', None)
        sudo_self = self.sudo()
        # Contract terms were decided on the transfer by people allowed to (see
        # _check_pay_values); they are written with elevated rights on this employee's versions
        # only, because Payroll keeps contract fields for Payroll Officers.
        contract_vals = {fname: changes.pop(fname) for fname in CONTRACT_FIELDS if fname in changes}
        version_vals = dict(changes, name=self.name)
        same_day = employee.version_ids.filtered(lambda v: v.date_version == eff)
        if sudo_self.new_contract:
            start, end = self._contract_before()
            if start and (not end or end >= eff):
                employee.sudo()._get_version(eff - timedelta(days=1)).write(
                    {'contract_date_end': eff - timedelta(days=1)})
            dates = {'contract_date_start': eff, 'contract_date_end': False}
            if same_day:
                same_day.sudo().with_context(sync_contract_dates=True).write(dates)
            else:
                # Core's version creation sets these two dates itself, whatever the user's rights.
                version_vals.update(dates)
        if same_day:
            same_day.write(version_vals)
            version = same_day
        else:
            version = employee.create_version(dict(version_vals, date_version=eff))
        if contract_vals:
            version.sudo().write(contract_vals)
        if self.dest_manager_id and self.dest_manager_id != employee.parent_id:
            employee.parent_id = self.dest_manager_id
        employee.message_post(body=self.env._(
            "Moved by transfer %(name)s, effective %(date)s.",
            name=self.name, date=format_date(self.env, eff)))
        return {'result_version_id': version.id}

    def _carry_out_company(self):
        """Close the old employee the day before and open a new one in the destination.

        The caller passed ``_check_decider`` (or is the scheduled action), the transfer is
        Approved and ``_check_ready('apply')`` succeeded. The receiving administrator may not
        be allowed in the source company, so the writes on the old employee (contract end,
        departure, badge/PIN, user link, direct reports, archive) and the read of the
        person's private data use elevated rights, limited to this transfer's employee and
        their direct reports. The new employee is created as the calling user, who must be
        allowed in the destination company; its contract terms are then written with elevated
        rights too, since Payroll keeps contract fields for Payroll Officers (the pay values
        themselves were set on the transfer by someone allowed to, see ``_check_pay_values``).
        """
        _ = self.env._
        sudo_self = self.sudo()
        old = self.employee_id.sudo()
        target = self.dest_company_id
        eff = self.effective_date
        day_before = eff - timedelta(days=1)
        current = old._get_version(day_before)

        values = {}
        for fname in PERSON_FIELDS:
            if fname in old._fields:
                values[fname] = old[fname]
        person = old._convert_to_write(values)

        badge, pin = old.barcode, old.pin
        user = old.user_id if self.link_user else self.env['res.users']
        bank_accounts = old.bank_account_ids
        work_contact = user.partner_id or old.work_contact_id
        if work_contact.company_id and work_contact.company_id != target:
            # The same person now works in two companies: their contact and bank accounts
            # are shared instead of duplicated.
            work_contact.sudo().company_id = False

        # 1. Old employee: contract ends and departure is recorded the day before.
        start, end = self._contract_before()
        if start and (not end or end > day_before):
            current.write({'contract_date_end': day_before})
        old.write({
            'departure_reason_id': self._departure_reason().id,
            'departure_date': day_before,
            'departure_description': Markup("<p>%s</p>") % _(
                "Transferred to %(company)s from %(date)s (%(name)s).",
                company=target.name, date=format_date(self.env, eff), name=self.name),
        })
        clear = {}
        if self.move_badge_pin:
            clear.update(barcode=False, pin=False)
        if user:
            clear['user_id'] = False
        if clear:
            old.write(clear)
            # Badge IDs are unique across companies: free it in the database before reuse.
            old.flush_recordset()

        # 2. New employee in the destination company, created as the calling user.
        def keep(record, allow_shared=True):
            if not record:
                return False
            if record.company_id == target or (allow_shared and not record.company_id):
                return record.id
            return False

        work = {
            'department_id': self.dest_department_id.id or keep(current.department_id),
            'job_id': self.dest_job_id.id or keep(current.job_id),
            'address_id': self.dest_address_id.id or keep(current.address_id),
            'work_location_id': self.dest_work_location_id.id or keep(current.work_location_id, False),
            'resource_calendar_id': (self.dest_calendar_id.id or keep(current.resource_calendar_id)
                                     or target.resource_calendar_id.id),
            'parent_id': self.dest_manager_id.id or False,
        }
        job_title = self.dest_job_title or self.dest_job_id.name or current.job_title
        if not self.dest_address_id and work['address_id']:
            # A shared address that is another company's own address stays behind.
            owners = self.env['res.company'].sudo().search([('partner_id', '=', work['address_id'])])
            if owners - target:
                work['address_id'] = False
        if not work['address_id']:
            work['address_id'] = target.partner_id.id
        new_vals = dict(person, **work)
        new_vals.update({
            'company_id': target.id,
            'job_title': job_title,
            'date_version': eff,
            'name': old.name,
            'work_contact_id': work_contact.id,
            'category_ids': [(6, 0, old.category_ids.ids)],
            'bank_account_ids': [(6, 0, bank_accounts.ids)],
        })
        if self.move_badge_pin:
            new_vals.update(barcode=badge, pin=pin)
        if user:
            new_vals['user_id'] = user.id
        new_employee = self.env['hr.employee'].with_company(target).create(new_vals)
        if sudo_self.new_contract:
            # Same reasoning as for the old contract: the terms were decided on the transfer,
            # so they are written with elevated rights on the new record's only version.
            same_currency = current.currency_id == target.currency_id
            new_employee.sudo().version_id.write({
                'contract_date_start': eff,
                'contract_type_id': (sudo_self.contract_type_id or current.contract_type_id).id,
                'wage': sudo_self.new_wage or (current.wage if same_currency else 0.0),
            })

        # 3. Direct reports and the old record.
        if self.replacement_manager_id and old.child_ids:
            old.child_ids.write({'parent_id': self.replacement_manager_id.id})
        old.with_context(no_wizard=True).action_archive()
        old.transferred_to_id = new_employee
        new_employee.sudo().transferred_from_id = old

        old.message_post(body=_(
            "Transferred to %(company)s by %(name)s; continues as a new employee record from %(date)s.",
            company=target.name, name=self.name, date=format_date(self.env, eff)))
        new_employee.message_post(body=_(
            "Transferred from %(company)s by %(name)s, effective %(date)s.",
            company=self.company_id.name, name=self.name, date=format_date(self.env, eff)))
        return {'new_employee_id': new_employee.id}

    def _departure_reason(self):
        reason = self.env.ref('kx_employee_reassignment.departure_reason_transfer', raise_if_not_found=False)
        if not reason:
            reason = self.env['hr.departure.reason'].sudo().create({
                'name': self.env._('Transfer'), 'country_id': False})
        return reason

    # ------------------------------------------------------------------
    # Scheduled action
    # ------------------------------------------------------------------

    @api.model
    def _cron_carry_out_due_transfers(self):
        today = fields.Date.context_today(self)
        due = self.sudo().search([('state', '=', 'approved'), ('effective_date', '<=', today)],
                                 order='effective_date, id')
        for transfer in due:
            transfer._carry_out_safely()
        return True
