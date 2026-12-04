"""The download routes, through HTTP with a real session per user (S6, S8)."""

import csv
import io
import json

from odoo.fields import Command
from odoo.tests import HttpCase, tagged

from .common import DashboardFixture

NASTY = ['=1+1', '+1', '-cmd', '@x', '\tx', '\rx']


@tagged('post_install', '-at_install')
class TestExportRoutes(DashboardFixture, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        cls.env['res.partner'].create(
            [{'name': name, 'ref': 'DDCSV'} for name in NASTY]
            + [{'name': 'Plain', 'ref': 'DDCSV', 'partner_latitude': -5}])
        cls.listing = cls.env['dashboard.widget'].create({
            'board_id': cls.d1.id, 'name': 'Nasty names', 'kind': 'list',
            'model_id': cls.partner_model, 'limit': 20,
            'domain': "[('ref', '=', 'DDCSV')]",
            'column_ids': [
                Command.create({'field_id': cls._field('res.partner', 'name').id,
                                'label': '=HEADER()', 'sequence': 1}),
                Command.create({'field_id': cls._field(
                    'res.partner', 'partner_latitude').id, 'sequence': 2}),
            ],
        })

    def download(self, fmt, widget, **params):
        return self.url_open('/kx_dashboard_designer/export/%s' % fmt, params={
            'widget_id': widget.id, 'period': params.get('period', ''),
            'filter_ids': json.dumps(params.get('filter_ids', [])),
        })

    def test_csv_cells_that_look_like_formulas_are_prefixed(self):
        self.authenticate('dd_designer_owner', 'dd_designer_owner')
        response = self.download('csv', self.listing)
        self.assertEqual(response.status_code, 200)
        text = response.content.decode('utf-8-sig')
        rows = list(csv.reader(io.StringIO(text, newline='')))
        self.assertEqual(rows[0][0], "'=HEADER()")
        names = {row[0] for row in rows[1:]}
        for name in NASTY:
            self.assertIn("'" + name, names)
        plain = next(row for row in rows[1:] if row[0] == 'Plain')
        self.assertEqual(float(plain[1]), -5.0, "a negative number is not text")

    def test_xlsx_writes_every_text_cell_as_text(self):
        import openpyxl
        self.authenticate('dd_designer_owner', 'dd_designer_owner')
        response = self.download('xlsx', self.listing)
        self.assertEqual(response.status_code, 200)
        sheet = openpyxl.load_workbook(io.BytesIO(response.content)).active
        header = sheet.cell(row=1, column=1)
        self.assertEqual(header.data_type, 's')
        self.assertEqual(header.value, "'=HEADER()")
        for row in sheet.iter_rows():
            for cell in row:
                self.assertNotEqual(cell.data_type, 'f', cell.coordinate)
                if isinstance(cell.value, str):
                    self.assertEqual(cell.data_type, 's', cell.coordinate)
        numbers = [row[1].value for row in sheet.iter_rows(min_row=2)
                   if row[0].value == 'Plain']
        self.assertEqual(numbers, [-5])

    def test_a_reader_downloads_what_they_can_see(self):
        self.authenticate('dd_reader_user', 'dd_reader_user')
        for fmt in ('csv', 'xlsx'):
            with self.subTest(fmt=fmt):
                self.assertEqual(self.download(fmt, self.listing).status_code, 200)

    def test_an_outsider_downloads_nothing(self):
        self.authenticate('dd_outsider', 'dd_outsider')
        for fmt in ('csv', 'xlsx'):
            with self.subTest(fmt=fmt):
                response = self.download(fmt, self.listing)
                self.assertNotEqual(response.status_code, 200)
                self.assertNotIn(b'HEADER', response.content)

    def test_json_export_is_for_editors_only(self):
        url = '/kx_dashboard_designer/export/dashboard'
        self.authenticate('dd_reader_user', 'dd_reader_user')
        response = self.url_open(url, params={'board_id': self.d1.id})
        self.assertNotEqual(response.status_code, 200)
        self.assertNotIn(b'"widgets"', response.content)

        self.authenticate('dd_designer_owner', 'dd_designer_owner')
        response = self.url_open(url, params={'board_id': self.d1.id})
        self.assertEqual(response.status_code, 200)
        exported = response.json()
        self.assertEqual(exported['version'], 2)
        self.assertEqual(exported['dashboards'][0]['name'], self.d1.name)

        response = self.url_open(url, params={'board_ids': '%s,%s' % (
            self.d1.id, self.d2.id)})
        self.assertEqual(len(response.json()['dashboards']), 2)

    def test_tampered_parameters_are_ignored(self):
        """Another dashboard's filter and an unknown period change nothing."""
        foreign = self.env['dashboard.filter'].create({
            'board_id': self.d2.id, 'name': 'Elsewhere',
            'domain': "[('name', '=', 'Plain')]"})
        self.authenticate('dd_reader_user', 'dd_reader_user')
        honest = self.download('csv', self.listing).content
        tampered = self.download('csv', self.listing, period='since_forever',
                                 filter_ids=[foreign.id]).content
        self.assertEqual(honest, tampered)
        response = self.url_open('/kx_dashboard_designer/export/csv', params={
            'widget_id': self.listing.id, 'filter_ids': '"[1] or 1"'})
        self.assertEqual(response.status_code, 200)
