"""Dates and times as the reader reads them (1.1.0 step D1).

The database keeps a date and time in UTC, and 1.0.0 to step C printed that
text in list widgets ("2026-10-21 20:41:00"). A person reads a date and time
in their own time zone and their language's date format, as on every other
Odoo screen. These tests prove it for list cells, for the day and hour labels
of a chart, for the click-through's title and the drill-down breadcrumb, and
for the CSV (text as on screen) and XLSX (real date cells) downloads - with
readers in Kolkata (German), New York (US English) and UTC.

UTC 2026-10-21 20:41 is 22 October 02:11 in Kolkata (UTC+5:30) and 21 October
16:41 in New York (UTC-4 in October); UTC 2026-03-01 10:00 is 15:30 in Kolkata
and 05:00 in New York (UTC-5 in March).
"""

import csv
import io
import json
from datetime import date, datetime

from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tests import HttpCase, TransactionCase, tagged

from odoo.addons.kx_dashboard_designer.controllers.dashboard_export import (
    _excel_format,
)

from .common import AmountsFixture, DashboardFixture

RAW_UTC = '2026-10-21 20:41:00'


class DatesFixture(AmountsFixture, DashboardFixture):

    @classmethod
    def setup_dates(cls):
        env = cls.env
        env['res.lang']._activate_lang('de_DE')
        cls.setup_amounts()
        group_user = env.ref('base.group_user')
        # A reader by group in Kolkata who reads German, one by name in New
        # York in US English; the fixture's dd_reader_user stays on UTC.
        cls.reader_de = cls._make_user('dd_reader_kolkata', [group_user, cls.g_sales],
                                       tz='Asia/Kolkata', lang='de_DE')
        cls.reader_ny = cls._make_user('dd_reader_new_york', [group_user],
                                       tz='America/New_York', lang='en_US')
        cls.reader_user.write({'tz': 'UTC', 'lang': 'en_US'})
        cls.d1.audience_user_ids = [Command.link(cls.reader_ny.id)]
        cls.amounts([{'name': 'DDT One', 'day': '2026-10-05'},
                     {'name': 'DDT Two'}])
        env.cr.execute("""
            UPDATE x_dd_amount SET create_date = CASE x_name
                WHEN 'DDT One' THEN TIMESTAMP '2026-10-21 20:41:00'
                ELSE TIMESTAMP '2026-03-01 10:00:00' END
             WHERE x_name LIKE 'DDT %%'
        """)
        env['x_dd_amount'].invalidate_model(['create_date'])
        field = cls.amount_field
        domain = "[('x_name', 'like', 'DDT ')]"
        cls.dates_list = env['dashboard.widget'].create({
            'board_id': cls.d1.id, 'name': 'Dated contacts', 'kind': 'list',
            'model_id': cls.amount_model.id, 'limit': 10, 'domain': domain,
            'list_order_field_id': field('x_name').id,
            'column_ids': [
                Command.create({'field_id': field('x_name').id, 'sequence': 1}),
                Command.create({'field_id': field('create_date').id,
                                'label': 'Created', 'sequence': 2}),
                Command.create({'field_id': field('x_day').id,
                                'label': 'Day', 'sequence': 3}),
            ],
        })
        created = field('create_date')
        cls.by_day = env['dashboard.widget'].create({
            'board_id': cls.d1.id, 'name': 'Created by day', 'kind': 'bar',
            'model_id': cls.amount_model.id, 'domain': domain,
            'group_field_id': created.id, 'group_interval': 'day',
            'drill_ids': [Command.create({'group_field_id': created.id,
                                          'group_interval': 'hour'})],
        })
        cls.by_hour = env['dashboard.widget'].create({
            'board_id': cls.d1.id, 'name': 'Created by hour', 'kind': 'bar',
            'model_id': cls.amount_model.id, 'domain': domain,
            'group_field_id': created.id, 'group_interval': 'hour',
        })


@tagged('post_install', '-at_install')
class TestDatesOnScreen(DatesFixture, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        cls.setup_dates()

    def as_reader(self, user):
        """The reader as the browser calls: their language in the context,
        their time zone from their preferences."""
        return self.env['dashboard.board'].with_user(user).with_context(lang=user.lang)

    def list_rows(self, user):
        payload = self.as_reader(user).load_widget(self.dates_list.id)
        self.assertFalse(payload['error'], payload['error'])
        return payload['rows']

    # --- list cells ------------------------------------------------------

    def test_a_list_shows_the_kolkata_reader_their_own_time_and_format(self):
        self.assertEqual(self.list_rows(self.reader_de), [
            ['DDT One', '22.10.2026 02:11', '05.10.2026'],
            ['DDT Two', '01.03.2026 15:30', ''],
        ])

    def test_a_list_shows_the_new_york_reader_their_own_time_and_format(self):
        self.assertEqual(self.list_rows(self.reader_ny), [
            ['DDT One', '10/21/2026 04:41 PM', '10/05/2026'],
            ['DDT Two', '03/01/2026 05:00 AM', ''],
        ])

    def test_a_utc_reader_sees_utc_in_their_format(self):
        self.assertEqual(self.list_rows(self.reader_user)[0],
                         ['DDT One', '10/21/2026 08:41 PM', '10/05/2026'])

    def test_a_date_without_a_time_never_moves_with_the_zone(self):
        days = {user.login: self.list_rows(user)[0][2]
                for user in (self.reader_de, self.reader_ny, self.reader_user)}
        self.assertEqual(days, {'dd_reader_kolkata': '05.10.2026',
                                'dd_reader_new_york': '10/05/2026',
                                'dd_reader_user': '10/05/2026'})

    def test_the_zone_the_browser_sends_wins_over_the_preference(self):
        """Same rule as grouping and click-through (``_tz_name``)."""
        payload = self.as_reader(self.reader_de).with_context(
            tz='America/New_York').load_widget(self.dates_list.id)
        self.assertEqual(payload['rows'][0][1], '21.10.2026 16:41')

    def test_the_raw_utc_text_is_gone_from_the_whole_dashboard(self):
        """[changed in 1.1.0 step D1] 1.0.0 printed the stored UTC text."""
        payload = self.as_reader(self.reader_de).load_board(self.d1.id)
        text = json.dumps(payload, default=str)
        self.assertNotIn(RAW_UTC, text)
        self.assertNotIn('2026-10-21 20:41', text)
        self.assertNotIn('typed_rows', text, "spreadsheet values stay on the server")
        widget = next(w for w in payload['widgets'] if w['id'] == self.dates_list.id)
        self.assertEqual(widget['rows'][0][1], '22.10.2026 02:11')

    def test_spreadsheet_values_are_real_dates_in_the_reader_s_zone(self):
        widget = self.dates_list.with_user(self.reader_de).with_context(
            lang='de_DE', dashboard_designer_typed_cells=True)
        figures = widget._render_one()
        self.assertEqual(figures['typed_rows'], [
            ['DDT One', datetime(2026, 10, 22, 2, 11), date(2026, 10, 5)],
            ['DDT Two', datetime(2026, 3, 1, 15, 30), ''],
        ])
        self.assertEqual(figures['rows'][0][1], '22.10.2026 02:11')

    def test_a_reader_who_cannot_read_the_records_gets_no_dates(self):
        """The cells are still read as the reader: the outsider is refused."""
        self.d1.audience_user_ids = [Command.unlink(self.reader_ny.id)]
        with self.assertRaises(AccessError):
            self.as_reader(self.reader_ny).load_widget(self.dates_list.id)

    # --- chart labels, breadcrumbs, click-through -------------------------

    def test_hour_labels_are_in_the_reader_s_zone_and_format(self):
        payload = self.as_reader(self.reader_de).load_widget(self.by_hour.id)
        self.assertEqual(payload['keys'], ['2026-03-01 15:00:00', '2026-10-22 02:00:00'])
        self.assertEqual(payload['labels'], ['01.03.2026 15:00', '22.10.2026 02:00'])
        payload = self.as_reader(self.reader_ny).load_widget(self.by_hour.id)
        self.assertEqual(payload['labels'], ['03/01/2026 05:00 AM', '10/21/2026 04:00 PM'])

    def test_day_labels_follow_the_zone_across_midnight(self):
        de = self.as_reader(self.reader_de).load_widget(self.by_day.id)
        ny = self.as_reader(self.reader_ny).load_widget(self.by_day.id)
        self.assertEqual(de['labels'], ['01.03.2026', '22.10.2026'])
        self.assertEqual(ny['labels'], ['03/01/2026', '10/21/2026'])

    def test_the_click_through_title_names_the_hour_as_the_reader_reads_it(self):
        action = self.by_hour.with_user(self.reader_de).with_context(
            lang='de_DE').action_open_records(segment={'key': '2026-10-22 02:00:00'})
        self.assertEqual(action['name'], 'Created by hour - 22.10.2026 02:00')
        records = self.env['x_dd_amount'].with_user(self.reader_de).search(action['domain'])
        self.assertEqual(records.mapped('x_name'), ['DDT One'])

    def test_the_drill_breadcrumb_and_title_name_the_day_and_the_hour(self):
        board = self.as_reader(self.reader_de)
        level = board.load_widget(self.by_day.id,
                                  drill=[{'key': '2026-10-22 00:00:00'}])
        self.assertEqual(level['drill']['crumbs'], ['All', '22.10.2026'])
        self.assertEqual(level['labels'], ['22.10.2026 02:00'])
        action = self.by_day.with_user(self.reader_de).with_context(
            lang='de_DE').action_open_records(
            drill=[{'key': '2026-10-22 00:00:00'}],
            segment={'key': '2026-10-22 02:00:00'})
        self.assertEqual(action['name'],
                         'Created by day - 22.10.2026 / 22.10.2026 02:00')
        self.assertEqual(self.env['x_dd_amount'].with_user(self.reader_de).search(
            action['domain']).mapped('x_name'), ['DDT One'])

    def test_a_tampered_hour_key_is_still_refused(self):
        for key in ('22.10.2026 02:00', '2026-10-22T02:00:00', '2026-10-22 02:00'):
            with self.subTest(key=key), self.assertRaises(UserError):
                self.by_hour.with_user(self.reader_de).action_open_records(
                    segment={'key': key})


@tagged('post_install', '-at_install')
class TestExcelFormats(TransactionCase):

    def test_a_language_s_format_becomes_an_excel_number_format(self):
        self.assertEqual(_excel_format('%m/%d/%Y'), 'mm/dd/yyyy')
        self.assertEqual(_excel_format('%d.%m.%Y'), 'dd.mm.yyyy')
        self.assertEqual(_excel_format('%I:%M %p'), 'hh:mm AM/PM')
        self.assertEqual(_excel_format('%H:%M'), 'hh:mm')

    def test_anything_untranslatable_falls_back(self):
        for posix in ('%j', '%d de %B', '%Y年%m月', ''):
            with self.subTest(posix=posix):
                self.assertIsNone(_excel_format(posix))


@tagged('post_install', '-at_install')
class TestDatesInDownloads(DatesFixture, HttpCase):
    """Through HTTP, with each reader's own session: lang and time zone come
    from their preferences, exactly as in the browser."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        cls.setup_dates()

    def download(self, fmt, widget, user, **params):
        self.authenticate(user.login, user.login)
        response = self.url_open('/kx_dashboard_designer/export/%s' % fmt, params={
            'widget_id': widget.id, 'period': '', 'filter_ids': '[]',
            'drill': json.dumps(params.get('drill', []))})
        self.assertEqual(response.status_code, 200)
        return response

    def csv_rows(self, widget, user, **params):
        text = self.download('csv', widget, user, **params).content.decode('utf-8-sig')
        return list(csv.reader(io.StringIO(text, newline='')))

    def sheet(self, widget, user, **params):
        import openpyxl
        response = self.download('xlsx', widget, user, **params)
        return openpyxl.load_workbook(io.BytesIO(response.content)).active

    def test_the_csv_writes_dates_as_the_screen_shows_them(self):
        self.assertEqual(self.csv_rows(self.dates_list, self.reader_de), [
            ['Name', 'Created', 'Day'],
            ['DDT One', '22.10.2026 02:11', '05.10.2026'],
            ['DDT Two', '01.03.2026 15:30', ''],
        ])
        self.assertEqual(self.csv_rows(self.dates_list, self.reader_ny)[1],
                         ['DDT One', '10/21/2026 04:41 PM', '10/05/2026'])

    def test_the_xlsx_writes_real_dates_in_the_reader_s_zone(self):
        sheet = self.sheet(self.dates_list, self.reader_de)
        created, day = sheet.cell(row=2, column=2), sheet.cell(row=2, column=3)
        self.assertTrue(created.is_date)
        self.assertEqual(created.value, datetime(2026, 10, 22, 2, 11))
        self.assertEqual(created.number_format, 'dd.mm.yyyy hh:mm')
        self.assertTrue(day.is_date)
        self.assertEqual(day.value, datetime(2026, 10, 5))
        self.assertEqual(day.number_format, 'dd.mm.yyyy')
        self.assertEqual(sheet.cell(row=3, column=2).value, datetime(2026, 3, 1, 15, 30))
        self.assertIn(sheet.cell(row=3, column=3).value, (None, ''))
        self.assertEqual(sheet.cell(row=2, column=1).data_type, 's')

    def test_the_xlsx_date_format_follows_the_reader_s_language(self):
        sheet = self.sheet(self.dates_list, self.reader_ny)
        created = sheet.cell(row=2, column=2)
        self.assertEqual(created.value, datetime(2026, 10, 21, 16, 41))
        self.assertEqual(created.number_format, 'mm/dd/yyyy hh:mm AM/PM')
        self.assertEqual(sheet.cell(row=2, column=3).number_format, 'mm/dd/yyyy')

    def test_a_chart_by_day_downloads_days(self):
        rows = self.csv_rows(self.by_day, self.reader_de)
        self.assertEqual([row[0] for row in rows], ['Created on', '01.03.2026', '22.10.2026'])
        sheet = self.sheet(self.by_day, self.reader_ny)
        cells = [sheet.cell(row=index, column=1) for index in (2, 3)]
        self.assertEqual([cell.value for cell in cells],
                         [datetime(2026, 3, 1), datetime(2026, 10, 21)])
        self.assertTrue(all(cell.is_date for cell in cells))

    def test_a_drilled_chart_downloads_hours(self):
        drill = [{'key': '2026-10-22 00:00:00'}]
        rows = self.csv_rows(self.by_day, self.reader_de, drill=drill)
        self.assertEqual(rows[1][0], '22.10.2026 02:00')
        sheet = self.sheet(self.by_day, self.reader_de, drill=drill)
        self.assertEqual(sheet.cell(row=2, column=1).value, datetime(2026, 10, 22, 2, 0))
        self.assertEqual(sheet.cell(row=2, column=1).number_format, 'dd.mm.yyyy hh:mm')

    def test_an_outsider_downloads_no_dates(self):
        self.authenticate('dd_outsider', 'dd_outsider')
        response = self.url_open('/kx_dashboard_designer/export/csv', params={
            'widget_id': self.dates_list.id})
        self.assertNotEqual(response.status_code, 200)
        self.assertNotIn(b'DDT One', response.content)


@tagged('post_install', '-at_install')
class TestDatesTour(DatesFixture, HttpCase):

    browser_size = '1920x1080'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        cls.setup_dates()
        positions = {'Contacts': (0, 0, 3, 4), 'By type': (3, 0, 6, 7),
                     'Countries': (9, 0, 3, 4), 'Contact list': (0, 7, 6, 6),
                     'Dated contacts': (6, 7, 6, 6), 'Created by day': (0, 13, 6, 7),
                     'Created by hour': (6, 13, 6, 7)}
        for widget in cls.d1.widget_ids:
            column, row, width, height = positions[widget.name]
            widget.write({'column': column, 'row': row, 'width': width,
                          'height': height})

    def test_a_kolkata_reader_reads_their_own_dates(self):
        self.start_tour('/odoo', 'dashboard_designer_d_dates_tour', login='dd_reader_kolkata')
