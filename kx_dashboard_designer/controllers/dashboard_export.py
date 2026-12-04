import csv
import datetime
import io
import json

from odoo import _, http
from odoo.exceptions import UserError
from odoo.http import content_disposition, request

from odoo.addons.kx_dashboard_designer.models.date_periods import PERIOD_KEYS

from odoo.addons.kx_dashboard_designer.models.export_tools import (  # noqa: F401
    EXCEL_CODES, EXCEL_LITERALS, FORMULA_PREFIXES, _date_formats, _excel_format,
    _safe_cell, write_workbook,
)


class DashboardExport(http.Controller):
    """Download the rows behind a widget.

    The data, not a picture of it. The product this replaces rasterises the
    canvas and drives it through jsPDF, html2canvas and canvg - about 600 KB of
    libraries so that somebody can have a screenshot the browser's own print
    command would have given them. What people actually want from a chart is
    the numbers, and those come from the same query that drew it.

    ``auth="user"`` and every figure re-read as the caller: this endpoint grants
    nothing the caller could not read by opening the dashboard.
    """

    def _widget(self, widget_id):
        widget = request.env['dashboard.widget'].browse(int(widget_id)).exists()
        if not widget:
            raise UserError(_("That widget no longer exists."))
        widget.board_id._readable()
        return widget

    def _table(self, widget, period, filter_ids, dates=None, page=0,
               conditions=None, drill=None, selections=None):
        """(headings, rows) for whatever kind of widget this is - built by the
        widget (``_export_table``), which a scheduled email uses as well."""
        return widget._export_table(period, filter_ids, dates=dates, page=page,
                                    conditions=conditions, drill=drill,
                                    selections=selections)

    def _params(self, kwargs, widget=None):
        """Only a known period key, a list of integer filter ids, two dates
        and a page number.

        Anything else from the query string is dropped rather than applied: the
        widget, its domain and the filters' domains all come from the server.
        The dates go through the dashboard's own check (ISO dates, the first
        not after the second); an empty one leaves that side open.
        """
        period = kwargs.get('period') or None
        if period not in PERIOD_KEYS:
            period = None
        raw = kwargs.get('filter_ids') or '[]'
        try:
            values = json.loads(raw)
            filter_ids = [int(value) for value in values
                          if isinstance(value, int) and not isinstance(value, bool)]
        except (ValueError, TypeError):
            filter_ids = []
        if widget is None:
            return period, filter_ids
        board = widget.board_id
        dates = board._resolve_range(kwargs.get('date_from'),
                                     kwargs.get('date_to'))
        page = kwargs.get('page') or '0'
        page = int(page) if str(page).isdigit() else 0
        # Conditions and the drill path arrive as JSON and are checked like
        # every other read: conditions against this dashboard's filterable
        # fields (malformed ones refused), the path against the widget's
        # levels (one that does not fit reads the top level).
        conditions = self._json(kwargs.get('conditions'))
        conditions = board._clean_conditions(
            conditions if isinstance(conditions, list) else [])[0]
        drill = self._json(kwargs.get('drill'))
        # Selections (cross-filtering): the same check as the screen's.
        selections = board._clean_selections(self._json(kwargs.get('selections')) or [])
        return (period, filter_ids, dates, page, conditions,
                drill if isinstance(drill, list) else None, selections)

    @staticmethod
    def _json(raw):
        if not raw:
            return None
        try:
            return json.loads(raw)
        except (TypeError, ValueError):
            raise UserError(_("That export request is not valid.")) from None

    @http.route('/kx_dashboard_designer/export/csv', type='http', auth='user')
    def export_csv(self, widget_id, **kwargs):
        widget = self._widget(widget_id)
        headings, rows = self._table(widget, *self._params(kwargs, widget))

        buffer = io.StringIO()
        writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)
        writer.writerow([_safe_cell(value) for value in headings])
        # A date is written as the reader reads it on screen: their zone,
        # their language's date (and time) format.
        writer.writerows([[_safe_cell(widget._date_text(value)
                                      if isinstance(value, datetime.date) else value)
                           for value in row] for row in rows])
        # A byte-order mark, because the overwhelmingly likely next step is
        # opening this in Excel, which reads a BOM-less UTF-8 file as the local
        # code page and mangles every accented name in it.
        payload = ('﻿' + buffer.getvalue()).encode('utf-8')

        return request.make_response(payload, headers=[
            ('Content-Type', 'text/csv;charset=utf-8'),
            ('Content-Length', len(payload)),
            ('Content-Disposition', content_disposition('%s.csv' % widget.name)),
        ])

    @http.route('/kx_dashboard_designer/export/xlsx', type='http', auth='user')
    def export_xlsx(self, widget_id, **kwargs):
        widget = self._widget(widget_id)
        headings, rows = self._table(widget, *self._params(kwargs, widget))
        payload = write_workbook(request.env, [(widget._meta().name, headings, rows)])

        return request.make_response(payload, headers=[
            ('Content-Type', 'application/vnd.openxmlformats-officedocument.'
                             'spreadsheetml.sheet'),
            ('Content-Length', len(payload)),
            ('Content-Disposition', content_disposition('%s.xlsx' % widget.name)),
        ])

    @http.route('/kx_dashboard_designer/export/dashboard', type='http',
                auth='user')
    def export_dashboard(self, board_id=None, board_ids=None, **kwargs):
        """The definition of one or several dashboards, as JSON (schema 2).

        For the owner, the editors and dashboard administrators only: a
        definition carries every widget's domain, and reading a dashboard is
        not the right to take its design away.
        """
        ids = []
        for raw in (board_ids or board_id or '').split(','):
            raw = raw.strip()
            if raw.isdigit():
                ids.append(int(raw))
        boards = request.env['dashboard.board'].browse(ids).exists()
        if not boards:
            raise UserError(_("That dashboard no longer exists."))
        for board in boards:
            board._readable()
        boards._check_can_edit()
        payload = json.dumps(boards.export_definitions(), indent=2).encode('utf-8')
        name = boards.name if len(boards) == 1 else _("dashboards")
        return request.make_response(payload, headers=[
            ('Content-Type', 'application/json'),
            ('Content-Length', len(payload)),
            ('Content-Disposition',
             content_disposition('%s.dashboard.json' % name)),
        ])
