"""Data alerts: tell me when a figure crosses a line.

An alert watches one tile or KPI for one person: "tell me when Overdue
invoices is above 50". A scheduled job reads the figure **as that person** -
their access rights and record rules, the dashboard's period and its filters
that are on by default - and notifies them (Odoo inbox or email, as they
chose in their preferences) when the condition becomes true. It says so once,
not every hour while it stays true; when the figure falls back, the alert
re-arms.
"""

import logging
from datetime import timedelta

from markupsafe import Markup, escape

from odoo import _, api, fields, models, modules
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import formatLang

_logger = logging.getLogger(__name__)

OPERATOR_SELECTION = [
    ('>', 'is above'),
    ('>=', 'is at least'),
    ('<', 'is below'),
    ('<=', 'is at most'),
    ('==', 'equals'),
    ('!=', 'is not'),
]
FREQUENCY_SELECTION = [
    ('hourly', 'Every hour'),
    ('daily', 'Every day'),
]
INTERVALS = {'hourly': {'hours': 1}, 'daily': {'days': 1}}
#: Alerts checked per run of the scheduled job, the most overdue first.
BATCH = 200


def holds(value, operator, threshold):
    if value is None:
        return False
    return {
        '>': value > threshold, '>=': value >= threshold,
        '<': value < threshold, '<=': value <= threshold,
        '==': value == threshold, '!=': value != threshold,
    }[operator]


class DashboardAlert(models.Model):
    _name = 'dashboard.alert'
    _description = 'Dashboard Alert'
    _order = 'id desc'

    name = fields.Char(compute='_compute_name', store=True)
    active = fields.Boolean(default=True)
    widget_id = fields.Many2one(
        'dashboard.widget', string='Widget', required=True, ondelete='cascade', index=True,
        domain="[('kind', 'in', ('tile', 'kpi'))]",
        help="The tile or KPI whose figure is watched.")
    board_id = fields.Many2one(related='widget_id.board_id', store=True, string='Dashboard')
    user_id = fields.Many2one(
        'res.users', string='Notify', required=True, index=True, ondelete='cascade',
        default=lambda self: self.env.user,
        help="Who is told - and whose rights the figure is read with.")
    operator = fields.Selection(OPERATOR_SELECTION, string='When The Figure',
                                required=True, default='>')
    threshold = fields.Float(string='Value', required=True)
    frequency = fields.Selection(FREQUENCY_SELECTION, string='Check', required=True,
                                 default='daily')
    next_check = fields.Datetime(default=fields.Datetime.now, copy=False)
    last_checked = fields.Datetime(readonly=True, copy=False)
    last_value = fields.Float(readonly=True, copy=False)
    last_notified = fields.Datetime(readonly=True, copy=False)
    state = fields.Selection([('waiting', 'Not met'), ('met', 'Met')], default='waiting',
                             readonly=True, copy=False,
                             help="Met: the condition was true at the last check and the "
                                  "person was told; they are told again only after it has "
                                  "been false in between.")
    last_error = fields.Char(readonly=True, copy=False)

    @api.depends('widget_id', 'operator', 'threshold')
    def _compute_name(self):
        labels = dict(OPERATOR_SELECTION)
        for alert in self:
            widget = alert.widget_id.sudo()
            alert.name = '%s %s %s' % (widget.name or '', labels.get(alert.operator, ''),
                                       formatLang(self.env, alert.threshold, digits=2)
                                       .rstrip('0').rstrip('.,'))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and not self.env.user.has_group(
                'kx_dashboard_designer.group_dashboard_admin'):
            for vals in vals_list:
                if vals.get('user_id') and vals['user_id'] != self.env.uid:
                    raise ValidationError(_("You can set alerts for yourself only."))
        records = super().create(vals_list)
        records._check_audience()
        return records

    def write(self, vals):
        result = super().write(vals)
        if {'widget_id', 'user_id'} & set(vals):
            self._check_audience()
        return result

    def _check_audience(self):
        """A tile or KPI the person may read; nobody sets alerts for others
        but a dashboard administrator. Called from create and write - as the
        user making the change, which a constraint (run as the superuser)
        would not be."""
        for alert in self:
            widget = alert.widget_id.sudo()
            if widget.kind not in ('tile', 'kpi'):
                raise ValidationError(_("An alert watches a tile or a KPI - one figure."))
            if self.env.su:
                continue
            if alert.user_id != self.env.user \
                    and not self.env.user.has_group('kx_dashboard_designer.group_dashboard_admin'):
                raise ValidationError(_("You can set alerts for yourself only."))
            try:
                alert.widget_id.with_user(alert.user_id).board_id._readable()
            except (AccessError, UserError):
                raise ValidationError(_(
                    "%(user)s cannot open %(board)s, so cannot be alerted about it.",
                    user=alert.user_id.name, board=widget.board_id.name)) from None

    # ------------------------------------------------------------------ checks

    def _read_figure(self):
        """The watched figure, read as the person to notify."""
        self.ensure_one()
        user = self.user_id
        widget = self.widget_id.with_user(user).with_context(
            lang=user.lang, tz=user.tz)
        board = widget.board_id
        board._readable()
        active = board._active_filter_ids(None, board._visible_filters())
        figures = widget._render_one(board.period, active)
        if figures.get('error'):
            raise UserError(figures['error'])
        return figures.get('value')

    def action_check_now(self):
        for alert in self:
            alert._check(notify=True)
        return True

    def _check(self, notify=True):
        self.ensure_one()
        now = fields.Datetime.now()
        values = {'last_checked': now, 'last_error': False,
                  'next_check': now + timedelta(**INTERVALS[self.frequency])}
        try:
            value = self._read_figure()
        except Exception as error:   # the figure's own words; the job carries on
            _logger.info("Dashboard alert %s: %s", self.id, error)
            values['last_error'] = str(error.args[0] if getattr(error, 'args', None) else error)[:250]
            self.sudo().write(values)
            return False
        met = holds(value, self.operator, self.threshold)
        values['last_value'] = value or 0
        if met and self.state != 'met':
            values['state'] = 'met'
            if notify:
                self._notify(value)
                values['last_notified'] = now
        elif not met:
            values['state'] = 'waiting'
        self.sudo().write(values)
        return met

    def _notify(self, value):
        widget = self.widget_id.sudo()
        board = widget.board_id
        shown = formatLang(self.env, value or 0, digits=2).rstrip('0').rstrip('.,')
        subject = _("Alert: %(widget)s is %(value)s", widget=widget.name, value=shown)
        body = Markup("<p>%s</p><p>%s</p>") % (
            escape(_("%(widget)s on %(board)s is now %(value)s.",
                     widget=widget.name, board=board.name, value=shown)),
            escape(_("Your alert: %(name)s.", name=self.name)))
        self.env['mail.thread'].sudo().message_notify(
            partner_ids=self.user_id.partner_id.ids, subject=subject, body=body,
            model='dashboard.board', res_id=board.id,
            subtype_xmlid='mail.mt_note', email_layout_xmlid='mail.mail_notification_light')

    @api.model
    def _cron_check(self):
        due = self.sudo().search([('next_check', '<=', fields.Datetime.now())],
                                 order='next_check', limit=BATCH)
        for alert in due:
            alert._check(notify=True)
            # Each alert's result is kept even if a later one fails, so nobody
            # is told twice about the same crossing.
            if not modules.module.current_test:
                self.env.cr.commit()
