from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain

OFFICER_GROUP = 'kx_equipment_request.group_equipment_request_officer'
ADMIN_GROUP = 'kx_equipment_request.group_equipment_request_admin'
STOCK_USER_GROUP = 'stock.group_stock_user'

DECISION_ACTIVITY = 'kx_equipment_request.mail_activity_type_request_decision'
HANDOVER_ACTIVITY = 'kx_equipment_request.mail_activity_type_request_fulfilment'
RECEIPT_ACTIVITY = 'kx_equipment_request.mail_activity_type_request_receipt'

# Set only by the workflow buttons, never by a direct edit.
WORKFLOW_FIELDS = frozenset({
    'state', 'submitted_on',
    'approved_by_id', 'approved_on',
    'refused_by_id', 'refused_on', 'refusal_reason',
    'cancelled_by_id', 'cancelled_on',
    'delivered_on',
    'received_by_id', 'received_on', 'received_on_behalf',
    'requested_by_id', 'approver_id', 'delivery_days',
    'user_id', 'department_id', 'company_id',
})

# What was asked for; editable while the request is a draft.
CONTENT_FIELDS = frozenset({'employee_id', 'date_needed', 'reason', 'line_ids'})


class EquipmentRequest(models.Model):
    _name = 'equipment.request'
    _description = 'Equipment Request'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'hr.mixin']
    _order = 'id desc'
    _mail_post_access = 'read'

    name = fields.Char(
        string='Reference', readonly=True, copy=False, default=lambda self: _('New'))
    employee_id = fields.Many2one(
        'hr.employee', string='Employee', required=True, index=True, tracking=True,
        default=lambda self: self.env.user.employee_id,
        domain="[('company_id', 'in', allowed_company_ids)]")
    department_id = fields.Many2one(
        related='employee_id.department_id', store=True, string='Department')
    company_id = fields.Many2one(
        related='employee_id.company_id', store=True, index=True, string='Company')
    user_id = fields.Many2one(
        related='employee_id.user_id', store=True, index=True, string='Employee User')
    requested_by_id = fields.Many2one(
        'res.users', string='Requested By', readonly=True, index=True, copy=False,
        default=lambda self: self.env.user)
    approver_id = fields.Many2one(
        'res.users', string='Approver', compute='_compute_approver_id', store=True,
        index=True, tracking=True,
        help="Decides the request: the user of the employee's manager, or else "
             "of the department manager. Empty when nobody in the reporting "
             "line can decide; an equipment request officer decides then.")
    date_needed = fields.Date(string='Needed By', tracking=True)
    reason = fields.Text(string='Reason')
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('to_approve', 'To Approve'),
            ('approved', 'Approved'),
            ('delivered', 'Delivered'),
            ('refused', 'Refused'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status', required=True, default='draft', copy=False, index=True,
        tracking=True, readonly=True, group_expand=True)

    line_ids = fields.One2many(
        'equipment.request.line', 'request_id', string='Items', copy=True)
    line_count = fields.Integer(compute='_compute_progress', string='Items Requested')
    settled_count = fields.Integer(compute='_compute_progress', string='Items Settled')
    progress_label = fields.Char(compute='_compute_progress', string='Progress')

    submitted_on = fields.Datetime(string='Submitted On', readonly=True, copy=False)
    approved_by_id = fields.Many2one('res.users', string='Approved By', readonly=True, copy=False)
    approved_on = fields.Datetime(string='Approved On', readonly=True, copy=False)
    refused_by_id = fields.Many2one('res.users', string='Refused By', readonly=True, copy=False)
    refused_on = fields.Datetime(string='Refused On', readonly=True, copy=False)
    refusal_reason = fields.Text(string='Refusal Reason', readonly=True, copy=False)
    cancelled_by_id = fields.Many2one('res.users', string='Cancelled By', readonly=True, copy=False)
    cancelled_on = fields.Datetime(string='Cancelled On', readonly=True, copy=False)
    delivered_on = fields.Datetime(string='Delivered On', readonly=True, copy=False)
    delivery_days = fields.Float(
        string='Days to Deliver', compute='_compute_delivery_days', store=True,
        aggregator='avg', digits=(16, 1),
        help='Days from submission until the last item was settled.')
    received_by_id = fields.Many2one('res.users', string='Receipt Confirmed By', readonly=True, copy=False)
    received_on = fields.Datetime(string='Receipt Confirmed On', readonly=True, copy=False)
    received_on_behalf = fields.Boolean(
        string='Confirmed on Behalf', readonly=True, copy=False,
        help='The employee has no user account, so an officer confirmed the '
             'receipt for them.')

    picking_ids = fields.One2many(
        'stock.picking', 'equipment_request_id', string='Transfers', readonly=True,
        groups='stock.group_stock_user')
    picking_count = fields.Integer(compute='_compute_picking_count', string='Transfers Count')
    equipment_ids = fields.Many2many(
        'maintenance.equipment', compute='_compute_equipment_ids', string='Assigned Equipment')
    equipment_count = fields.Integer(compute='_compute_equipment_ids', string='Equipment Count')

    # What the current user may do, for the buttons.
    is_requester = fields.Boolean(compute='_compute_user_rights')
    can_decide = fields.Boolean(compute='_compute_user_rights', search='_search_can_decide')
    can_fulfil = fields.Boolean(compute='_compute_user_rights')
    can_issue_stock = fields.Boolean(compute='_compute_user_rights')
    can_confirm_receipt = fields.Boolean(compute='_compute_user_rights')
    can_cancel = fields.Boolean(compute='_compute_user_rights')
    can_reset = fields.Boolean(compute='_compute_user_rights')
    has_pending_stock = fields.Boolean(compute='_compute_progress')

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------
    @api.depends(
        'employee_id.user_id',
        'employee_id.parent_id.user_id',
        'employee_id.department_id.manager_id.user_id',
    )
    def _compute_approver_id(self):
        for request in self:
            request.approver_id = request.employee_id._equipment_request_approver()

    @api.depends('line_ids.state', 'line_ids.kind', 'line_ids.open_move_count',
                 'line_ids.remaining_qty')
    def _compute_progress(self):
        for request in self:
            lines = request.line_ids
            settled = lines.filtered(lambda line: line.state != 'pending')
            request.line_count = len(lines)
            request.settled_count = len(settled)
            request.progress_label = _('%(done)s of %(total)s settled',
                                       done=len(settled), total=len(lines))
            request.has_pending_stock = bool(lines._stock_lines_to_issue())

    @api.depends('submitted_on', 'delivered_on')
    def _compute_delivery_days(self):
        for request in self:
            if request.submitted_on and request.delivered_on:
                delta = request.delivered_on - request.submitted_on
                request.delivery_days = round(delta.total_seconds() / 86400.0, 1)
            else:
                request.delivery_days = 0.0

    def _compute_picking_count(self):
        # A count only, so that the form opens for users without Inventory
        # rights; the transfers themselves stay behind Inventory's own rules.
        counts = dict(self.env['stock.picking'].sudo()._read_group(
            [('equipment_request_id', 'in', self.ids)], ['equipment_request_id'], ['__count']))
        for request in self:
            request.picking_count = counts.get(request, 0)

    @api.depends('line_ids.assigned_equipment_id')
    def _compute_equipment_ids(self):
        for request in self:
            units = request.line_ids.assigned_equipment_id
            request.equipment_ids = units
            request.equipment_count = len(units)

    @api.depends_context('uid')
    @api.depends('state', 'user_id', 'requested_by_id', 'approver_id', 'line_ids.state')
    def _compute_user_rights(self):
        user = self.env.user
        is_officer = user.has_group(OFFICER_GROUP)
        stock_user = user.has_group(STOCK_USER_GROUP)
        for request in self:
            request.is_requester = request._is_requester(user)
            request.can_decide = request.state == 'to_approve' and request._may_decide(user, is_officer)
            request.can_fulfil = is_officer and request.state == 'approved'
            request.can_issue_stock = request.can_fulfil and stock_user
            request.can_confirm_receipt = (
                request.state == 'delivered' and not request.received_on
                and (request.user_id == user if request.user_id else is_officer))
            request.can_cancel = request._may_cancel(user, is_officer)
            request.can_reset = request.state in ('refused', 'cancelled') and (
                is_officer or request._is_requester(user))

    def _search_can_decide(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            return NotImplemented
        user = self.env.user
        domain = [
            ('state', '=', 'to_approve'),
            ('user_id', '!=', user.id),
            ('requested_by_id', '!=', user.id),
        ]
        if not user.has_group(OFFICER_GROUP):
            domain.append(('approver_id', '=', user.id))
        if (operator == '=') == value:
            return Domain(domain)
        return ~Domain(domain)

    # ------------------------------------------------------------------
    # Rights
    # ------------------------------------------------------------------
    def _is_requester(self, user):
        self.ensure_one()
        return (bool(self.user_id) and self.user_id == user) or self.requested_by_id == user

    def _may_decide(self, user, is_officer):
        """Approver or officer, and never the employee or whoever asked."""
        self.ensure_one()
        if self._is_requester(user):
            return False
        return is_officer or (bool(self.approver_id) and self.approver_id == user)

    def _may_cancel(self, user, is_officer):
        self.ensure_one()
        if self.state in ('draft', 'to_approve'):
            return (is_officer or self._is_requester(user)
                    or (bool(self.approver_id) and self.approver_id == user))
        if self.state == 'approved':
            return is_officer and not self._has_handed_over()
        return False

    def _has_handed_over(self):
        self.ensure_one()
        return any(line.state == 'fulfilled' or line.issued_qty > 0 for line in self.line_ids)

    def _check_officer(self):
        if not self.env.user.has_group(OFFICER_GROUP):
            raise AccessError(_('Only an equipment request officer can do this.'))

    def _check_state(self, *states):
        labels = dict(self._fields['state']._description_selection(self.env))
        for request in self:
            if request.state not in states:
                raise UserError(_(
                    '%(request)s is "%(state)s"; this step is not possible now.',
                    request=request.display_name, state=labels[request.state]))

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [dict(vals) for vals in vals_list]
        guarded = not self.env.su
        is_officer = self.env.user.has_group(OFFICER_GROUP)
        for vals in vals_list:
            if guarded and WORKFLOW_FIELDS & vals.keys() - {'state'}:
                raise AccessError(_('Decision and receipt details are recorded by the '
                                    'workflow buttons and cannot be entered by hand.'))
            if guarded and vals.get('state', 'draft') != 'draft':
                raise AccessError(_('A new equipment request always starts as a draft.'))
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('equipment.request') or _('New')
        requests = super().create(vals_list)
        if guarded and not is_officer:
            own_employees = self.env.user.employee_ids
            foreign = requests.filtered(lambda r: r.employee_id not in own_employees)
            if foreign:
                raise AccessError(_(
                    'You can only request equipment for yourself. Ask IT to raise '
                    'a request for %(employees)s.',
                    employees=', '.join(foreign.employee_id.mapped('name'))))
        return requests

    def write(self, vals):
        if not self.env.su:
            self.check_access('write')
            if WORKFLOW_FIELDS & vals.keys():
                raise AccessError(_('The status, decision and receipt details of an '
                                    'equipment request change only through its buttons.'))
            if CONTENT_FIELDS & vals.keys():
                locked = self.filtered(lambda r: r.state != 'draft')
                if locked:
                    raise UserError(_(
                        '%(request)s has been submitted and can no longer be changed. '
                        'Cancel it and reset it to draft first.',
                        request=locked[0].display_name))
                if 'employee_id' in vals and not self.env.user.has_group(OFFICER_GROUP):
                    employee = self.env['hr.employee'].browse(vals['employee_id'])
                    if employee not in self.env.user.employee_ids:
                        raise AccessError(_('You can only request equipment for yourself.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_drafts(self):
        blocked = self.filtered(lambda r: r.state not in ('draft', 'cancelled'))
        if blocked:
            raise UserError(_(
                '%(request)s cannot be deleted; only draft or cancelled requests can.',
                request=blocked[0].display_name))

    def copy_data(self, default=None):
        vals_list = super().copy_data(default=default)
        for vals in vals_list:
            vals.pop('name', None)
        return vals_list

    def _workflow_write(self, vals):
        """Write workflow fields after the caller's right was checked.

        The approver can read but not edit the request, so the move runs
        with superuser rights; the acting user stays the same, so tracking
        and chatter still show who did it."""
        return self.sudo().write(vals)

    def _policy(self):
        self.ensure_one()
        return self.env['equipment.request.policy']._get_for_company(self.company_id)

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_submit(self):
        user = self.env.user
        is_officer = user.has_group(OFFICER_GROUP)
        today = fields.Date.context_today(self)
        for request in self:
            request._check_state('draft')
            if not (is_officer or request._is_requester(user)):
                raise AccessError(_('Only the employee, whoever raised the request, or an '
                                    'officer can submit %(request)s.', request=request.display_name))
            if not request.line_ids:
                raise UserError(_('Add at least one item before submitting %(request)s.',
                                  request=request.display_name))
            if not (request.reason or '').strip():
                raise UserError(_('Explain why the equipment is needed before submitting.'))
            if request.date_needed and request.date_needed < today:
                raise UserError(_('The "Needed By" date is in the past. Pick today or a later date.'))
            request._workflow_write({'state': 'to_approve', 'submitted_on': fields.Datetime.now()})
            subscribers = (request.user_id | request.approver_id).partner_id
            if subscribers:
                request.sudo().message_subscribe(partner_ids=subscribers.ids)
            if not request._policy().approval_required:
                request._approve()
                request.message_post(body=_('Manager approval is switched off for this company, '
                                            'so the request went straight to IT.'))
                continue
            approver = request.approver_id
            if approver and not request._is_requester(approver):
                request.sudo().activity_schedule(
                    DECISION_ACTIVITY,
                    date_deadline=request.date_needed if request.date_needed and request.date_needed > today else None,
                    user_id=approver.id,
                    summary=_('Decide on equipment for %s', request.employee_id.name))
            else:
                request.message_post(body=_(
                    'Nobody in the reporting line other than the requester can approve '
                    'this request, so an equipment request officer will decide it.'))
        return True

    def action_approve(self):
        user = self.env.user
        is_officer = user.has_group(OFFICER_GROUP)
        for request in self:
            request._check_state('to_approve')
            request._check_decider(user, is_officer)
            request._approve()
        return True

    def _check_decider(self, user, is_officer):
        self.ensure_one()
        if self._is_requester(user):
            raise AccessError(_('You cannot approve or refuse an equipment request that '
                                'you raised or that is for yourself.'))
        if not self._may_decide(user, is_officer):
            if self.approver_id:
                raise AccessError(_(
                    'Only %(approver)s or an equipment request officer can decide %(request)s.',
                    approver=self.approver_id.name, request=self.display_name))
            raise AccessError(_(
                '%(request)s has no approver in the reporting line; only an equipment '
                'request officer can decide it.', request=self.display_name))

    def _approve(self):
        self.ensure_one()
        self._workflow_write({
            'state': 'approved',
            'approved_by_id': self.env.user.id,
            'approved_on': fields.Datetime.now(),
        })
        self.sudo().activity_feedback([DECISION_ACTIVITY])
        self._schedule_handover_todos()

    def _schedule_handover_todos(self):
        """One to-do per person who has to hand something over: the
        category's responsible technician, else the policy's IT contact."""
        self.ensure_one()
        fallback = self._policy().default_it_user_id
        company = self.company_id
        responsible = self.env['res.users']
        for line in self.line_ids.sudo():
            person = line.kind == 'equipment' and line.category_id.technician_user_id
            if not person or not person.active or person.share or company not in person.company_ids:
                person = fallback
            if person and person.active:
                responsible |= person
        for person in responsible:
            self.sudo().activity_schedule(
                HANDOVER_ACTIVITY,
                date_deadline=self.date_needed if self.date_needed and self.date_needed > fields.Date.context_today(self) else None,
                user_id=person.id,
                summary=_('Hand over equipment to %s', self.employee_id.name))

    def action_open_refuse(self):
        self.ensure_one()
        self._check_state('to_approve')
        self._check_decider(self.env.user, self.env.user.has_group(OFFICER_GROUP))
        return {
            'name': _('Refuse Equipment Request'),
            'type': 'ir.actions.act_window',
            'res_model': 'equipment.request.refuse.wizard',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'new',
            'context': {'default_request_id': self.id},
        }

    def _refuse(self, reason):
        user = self.env.user
        is_officer = user.has_group(OFFICER_GROUP)
        if not (reason or '').strip():
            raise UserError(_('Give a reason for the refusal.'))
        for request in self:
            request._check_state('to_approve')
            request._check_decider(user, is_officer)
            request._workflow_write({
                'state': 'refused',
                'refused_by_id': user.id,
                'refused_on': fields.Datetime.now(),
                'refusal_reason': reason.strip(),
            })
            request.sudo().activity_unlink([DECISION_ACTIVITY])
            request.message_post(body=_('Refused: %s', reason.strip()))
        return True

    def action_cancel(self):
        user = self.env.user
        is_officer = user.has_group(OFFICER_GROUP)
        for request in self:
            request._check_state('draft', 'to_approve', 'approved')
            if not request._may_cancel(user, is_officer):
                if request.state == 'approved' and is_officer:
                    raise UserError(_(
                        '%(request)s cannot be cancelled: items have already been handed '
                        'over. Mark the remaining lines as not provided instead.',
                        request=request.display_name))
                raise AccessError(_('You are not allowed to cancel %(request)s.',
                                    request=request.display_name))
            open_pickings = request.sudo().picking_ids.filtered(
                lambda p: p.state not in ('done', 'cancel'))
            if open_pickings:
                # The officer may lack Inventory rights; only this request's
                # own unprocessed transfers are cancelled.
                open_pickings.action_cancel()
            request._workflow_write({
                'state': 'cancelled',
                'cancelled_by_id': user.id,
                'cancelled_on': fields.Datetime.now(),
            })
            request.sudo().activity_unlink([DECISION_ACTIVITY, HANDOVER_ACTIVITY])
        return True

    def action_reset_to_draft(self):
        user = self.env.user
        is_officer = user.has_group(OFFICER_GROUP)
        for request in self:
            request._check_state('refused', 'cancelled')
            if not (is_officer or request._is_requester(user)):
                raise AccessError(_('Only the employee, whoever raised the request, or an '
                                    'officer can reopen %(request)s.', request=request.display_name))
            request._workflow_write({
                'state': 'draft',
                'submitted_on': False,
                'approved_by_id': False, 'approved_on': False,
                'refused_by_id': False, 'refused_on': False, 'refusal_reason': False,
                'cancelled_by_id': False, 'cancelled_on': False,
            })
            request.line_ids.filtered(lambda line: line.state == 'not_provided').sudo().write({
                'resolution': False, 'outcome_note': False,
                'settled_by_id': False, 'settled_on': False,
            })
        return True

    def action_confirm_receipt(self):
        user = self.env.user
        is_officer = user.has_group(OFFICER_GROUP)
        for request in self:
            request._check_state('delivered')
            if request.received_on:
                raise UserError(_('Receipt of %(request)s was already confirmed.',
                                  request=request.display_name))
            if request.user_id:
                if request.user_id != user:
                    raise AccessError(_('Only %(employee)s can confirm receiving these items.',
                                        employee=request.employee_id.name))
                on_behalf = False
            else:
                if not is_officer:
                    raise AccessError(_('Only an equipment request officer can confirm receipt '
                                        'for an employee without a user account.'))
                on_behalf = True
            request._workflow_write({
                'received_by_id': user.id,
                'received_on': fields.Datetime.now(),
                'received_on_behalf': on_behalf,
            })
            request.sudo().activity_feedback([RECEIPT_ACTIVITY])
            if on_behalf:
                request.message_post(body=_('Receipt confirmed on behalf of %s.',
                                            request.employee_id.name))
        return True

    # ------------------------------------------------------------------
    # Fulfilment
    # ------------------------------------------------------------------
    def _check_fulfilment(self):
        self._check_officer()
        self._check_state('approved')

    def action_issue_stock(self):
        """Issue every pending stock line on one internal transfer."""
        self.ensure_one()
        self._check_fulfilment()
        if not self.env.user.has_group(STOCK_USER_GROUP):
            raise AccessError(_('Issuing stock items needs the Inventory / User right as well.'))
        lines = self.line_ids._stock_lines_to_issue()
        if not lines:
            raise UserError(_('There are no stock items left to issue on %(request)s.',
                              request=self.display_name))
        picking_type, source, destination = self._policy()._resolve_stock_settings()
        employee = self.env['hr.employee.public'].browse(self.employee_id.id)
        picking = self.env['stock.picking'].create({
            'picking_type_id': picking_type.id,
            'location_id': source.id,
            'location_dest_id': destination.id,
            'partner_id': employee.work_contact_id.id or False,
            'origin': self.name,
            'company_id': self.company_id.id,
            'move_ids': [(0, 0, {
                'product_id': line.product_id.id,
                'product_uom_qty': line.remaining_qty,
                'product_uom': line.uom_id.id,
                'location_id': source.id,
                'location_dest_id': destination.id,
                'company_id': self.company_id.id,
                'equipment_request_line_id': line.id,
            }) for line in lines],
        })
        picking.action_confirm()
        self.message_post(body=_('Stock items are being issued on %s.', picking._get_html_link()))
        return True

    def _sync_delivery(self):
        """Move approved requests whose lines are all settled to Delivered."""
        for request in self.filtered(lambda r: r.state == 'approved'):
            if not request.line_ids or any(line.state == 'pending' for line in request.line_ids):
                continue
            request._workflow_write({'state': 'delivered', 'delivered_on': fields.Datetime.now()})
            request.sudo().activity_feedback([HANDOVER_ACTIVITY])
            if request.user_id:
                request.sudo().activity_schedule(
                    RECEIPT_ACTIVITY, user_id=request.user_id.id,
                    summary=_('Confirm you received your equipment'))
                request.message_post(
                    body=_('Everything on this request has been handled. Please check the '
                           'items and confirm receipt.'),
                    partner_ids=request.user_id.partner_id.ids,
                    subtype_xmlid='mail.mt_note')
            else:
                request.message_post(body=_(
                    'Everything on this request has been handled. %(employee)s has no user '
                    'account, so an officer confirms receipt on their behalf.',
                    employee=request.employee_id.name))

    # ------------------------------------------------------------------
    # Smart buttons and printing
    # ------------------------------------------------------------------
    def action_view_pickings(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('stock.action_picking_tree_all')
        action['domain'] = [('equipment_request_id', '=', self.id)]
        action['context'] = {'create': False}
        if self.picking_count == 1:
            action['views'] = [(False, 'form')]
            action['res_id'] = self.picking_ids.id
        return action

    def action_view_equipment(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('maintenance.hr_equipment_action')
        action['domain'] = [('id', 'in', self.equipment_ids.ids)]
        action['context'] = {'create': False}
        action['view_mode'] = 'list,form'
        action['views'] = [(False, 'list'), (False, 'form')]
        return action

    def action_print_handover(self):
        self.ensure_one()
        self._check_state('delivered')
        return self.env.ref('kx_equipment_request.action_report_equipment_handover').report_action(self)
