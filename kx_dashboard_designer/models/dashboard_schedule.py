"""Scheduled reports: a dashboard's data, emailed as a workbook.

Every day, week or month, each recipient gets one XLSX file with a sheet per
widget - the same tables the download button gives, read **as that
recipient**: their access rights, record rules and language, the dashboard's
period and its filters that are on by default. Two people on one schedule can
therefore get different figures, as they would on screen. Somebody who can no
longer open the dashboard is skipped, and the schedule says so.
"""

import base64
import logging
from datetime import datetime, time, timedelta

import pytz
from dateutil.relativedelta import relativedelta
from markupsafe import Markup, escape

from odoo import _, api, fields, models, modules
from odoo.exceptions import AccessError, UserError, ValidationError

from .export_tools import write_workbook

_logger = logging.getLogger(__name__)

FREQUENCY_SELECTION = [
    ('daily', 'Every day'),
    ('weekly', 'Every week'),
    ('monthly', 'Every month'),
]
WEEKDAY_SELECTION = [
    ('0', 'Monday'), ('1', 'Tuesday'), ('2', 'Wednesday'), ('3', 'Thursday'),
    ('4', 'Friday'), ('5', 'Saturday'), ('6', 'Sunday'),
]
BATCH = 50


class DashboardSchedule(models.Model):
    _name = 'dashboard.schedule'
    _description = 'Dashboard Scheduled Report'
    _order = 'next_run, id'

    name = fields.Char(compute='_compute_name', store=True)
    active = fields.Boolean(default=True)
    board_id = fields.Many2one('dashboard.board', string='Dashboard', required=True,
                               ondelete='cascade', index=True)
    user_ids = fields.Many2many(
        'res.users', string='Recipients', required=True,
        default=lambda self: self.env.user,
        help="Each gets their own workbook, read with their own rights.")
    frequency = fields.Selection(FREQUENCY_SELECTION, required=True, default='weekly')
    weekday = fields.Selection(WEEKDAY_SELECTION, string='On', default='0')
    month_day = fields.Integer(string='Day Of The Month', default=1,
                               help="1 to 28, so every month has it.")
    hour = fields.Integer(string='At (Hour)', default=7, help="0 to 23, in the time zone below.")
    tz = fields.Selection('_tz_names', string='Time Zone', required=True,
                          default=lambda self: self.env.user.tz or 'UTC')
    next_run = fields.Datetime(compute='_compute_next_run', store=True, readonly=False,
                               copy=False)
    last_sent = fields.Datetime(readonly=True, copy=False)
    last_error = fields.Text(readonly=True, copy=False)

    @api.model
    def _tz_names(self):
        return [(name, name) for name in pytz.common_timezones]

    @api.depends('board_id', 'frequency')
    def _compute_name(self):
        labels = dict(FREQUENCY_SELECTION)
        for schedule in self:
            schedule.name = '%s - %s' % (schedule.board_id.sudo().name or '',
                                         labels.get(schedule.frequency, ''))

    @api.constrains('hour', 'month_day')
    def _check_when(self):
        for schedule in self:
            if not 0 <= schedule.hour <= 23:
                raise ValidationError(_("The hour is between 0 and 23."))
            if not 1 <= schedule.month_day <= 28:
                raise ValidationError(_("The day of the month is between 1 and 28."))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._check_recipients()
        return records

    def write(self, vals):
        result = super().write(vals)
        if {'board_id', 'user_ids'} & set(vals):
            self._check_recipients()
        return result

    def _check_recipients(self):
        """Anyone who can open a dashboard may have it emailed to themselves;
        only those who may change it (or an administrator) add others.
        Called from create and write, as the user making the change."""
        if self.env.su:
            return
        for schedule in self:
            board = schedule.board_id
            board._readable()
            others = schedule.user_ids - self.env.user
            if others and not board.can_edit:
                raise ValidationError(_(
                    "You can schedule %(board)s for yourself only; its owner or an "
                    "editor can add other people.", board=board.name))

    # ------------------------------------------------------------------ when

    def _next_after(self, moment):
        """The first run strictly after ``moment`` (UTC, naive)."""
        self.ensure_one()
        zone = pytz.timezone(self.tz or 'UTC')
        local = pytz.utc.localize(moment).astimezone(zone).replace(tzinfo=None)
        at = time(min(max(self.hour, 0), 23))
        candidate = datetime.combine(local.date(), at)
        if self.frequency == 'daily':
            if candidate <= local:
                candidate += timedelta(days=1)
        elif self.frequency == 'weekly':
            ahead = (int(self.weekday or 0) - candidate.weekday()) % 7
            candidate += timedelta(days=ahead)
            if candidate <= local:
                candidate += timedelta(days=7)
        else:
            day = min(max(self.month_day or 1, 1), 28)
            candidate = datetime.combine(local.date().replace(day=day), at)
            if candidate <= local:
                candidate += relativedelta(months=1)
        return zone.localize(candidate).astimezone(pytz.utc).replace(tzinfo=None)

    @api.depends('frequency', 'weekday', 'month_day', 'hour', 'tz', 'active')
    def _compute_next_run(self):
        now = fields.Datetime.now()
        for schedule in self:
            schedule.next_run = schedule._next_after(now)

    # ------------------------------------------------------------------ send

    def _workbook_for(self, user):
        """``(file name, bytes)``: one sheet per widget, read as ``user``."""
        self.ensure_one()
        board = self.board_id.with_user(user).with_context(lang=user.lang, tz=user.tz)
        board._readable()
        active = board._active_filter_ids(None, board._visible_filters())
        widgets = board.widget_ids.filtered('active').sorted(
            lambda widget: (widget.row, widget.column, widget.id))
        sheets = []
        for widget in widgets:
            title = widget.sudo().name
            try:
                headings, rows = widget._export_table(board.period, active)
            except (UserError, AccessError, ValidationError) as error:
                headings, rows = [_("Not available")], [[str(error.args[0] if error.args else error)]]
            sheets.append((title, headings, rows))
        if not sheets:
            sheets.append((board.sudo().name, [_("This dashboard has no widgets.")], []))
        # An ISO date: a localised one may carry slashes, which a file name
        # cannot.
        day = fields.Date.to_string(fields.Date.context_today(board))
        name = '%s - %s.xlsx' % (board.sudo().name, day)
        return name, write_workbook(board.env, sheets)

    def _send(self):
        """Email this schedule's workbook to each recipient, now."""
        self.ensure_one()
        board = self.board_id.sudo()
        problems = []
        Mail = self.env['mail.mail'].sudo()
        for user in self.user_ids:
            if not user.email:
                problems.append(_("%(user)s has no email address.", user=user.name))
                continue
            try:
                name, payload = self._workbook_for(user)
            except (UserError, AccessError) as error:
                problems.append(_("%(user)s was skipped: %(why)s", user=user.name,
                                  why=error.args[0] if error.args else error))
                continue
            body = Markup("<p>%s</p><p>%s</p>") % (
                escape(_("Hello %(user)s,", user=user.name)),
                escape(_("Attached is the data of %(board)s, as you see it in Odoo.",
                         board=board.name)))
            Mail.create({
                'subject': _("%(board)s - scheduled report", board=board.name),
                'body_html': body,
                'email_to': user.email_formatted,
                'auto_delete': True,
                'attachment_ids': [(0, 0, {
                    'name': name, 'datas': base64.b64encode(payload),
                    'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                })],
            })
        self.sudo().write({'last_sent': fields.Datetime.now(),
                           'last_error': '\n'.join(str(problem) for problem in problems) or False})
        return not problems

    def action_send_now(self):
        for schedule in self:
            schedule._send()
        return True

    @api.model
    def _cron_send(self):
        now = fields.Datetime.now()
        due = self.sudo().search([('next_run', '<=', now)], limit=BATCH)
        for schedule in due:
            try:
                schedule._send()
            except Exception:   # one broken schedule must not stop the others
                _logger.exception("Dashboard scheduled report %s failed", schedule.id)
            schedule.next_run = schedule._next_after(now)
            if not modules.module.current_test:
                self.env.cr.commit()
