import datetime
import io

from odoo.tests import BaseCase, tagged

from odoo.addons.kx_expense_import.wizard import expense_sheet as sheet

from .common import ExpenseImportWorld


@tagged('post_install', '-at_install')
class TestExpenseSheet(BaseCase):
    """File reading and value parsing, without the database."""

    def test_numbers_with_either_separator(self):
        cases = {
            '1,250.50': 1250.5, '1.250,50': 1250.5, '12,5': 12.5, '0,500': 0.5,
            '1.234.567': 1234567.0, '1 250,50': 1250.5, '-15.00': -15.0, '42': 42.0,
            '1250,500': 1250.5,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(sheet.parse_number(text, '.', ','), expected)
        self.assertEqual(sheet.parse_number(19.9), 19.9)

    def test_ambiguous_number_settled_by_language(self):
        # English: '.' decimal, ',' thousands
        self.assertEqual(sheet.parse_number('1,250', '.', ','), 1250.0)
        self.assertEqual(sheet.parse_number('1.250', '.', ','), 1.25)
        # German: ',' decimal, '.' thousands
        self.assertEqual(sheet.parse_number('1.250', ',', '.'), 1250.0)
        # French-style: ',' decimal, narrow space thousands - a '.' group is ambiguous
        with self.assertRaises(sheet.AmbiguousNumber):
            sheet.parse_number('1.250', ',', ' ')

    def test_not_numbers(self):
        for text in ('abc', '1,2,3', '12.', '', True, '1.250,5.0'):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    sheet.parse_number(text)

    def test_dates(self):
        day = datetime.date(2026, 10, 1)
        self.assertEqual(sheet.parse_date('2026-10-01'), day)
        self.assertEqual(sheet.parse_date('2026-10-01 00:00:00'), day)
        self.assertEqual(sheet.parse_date('01/10/2026', day_first=True), day)
        self.assertEqual(sheet.parse_date('10/01/2026', day_first=False), day)
        self.assertEqual(sheet.parse_date('1.10.26', day_first=True), day)
        self.assertEqual(sheet.parse_date(datetime.datetime(2026, 10, 1, 9, 30)), day)
        self.assertEqual(sheet.parse_date(46296), day)  # spreadsheet serial number
        for bad in ('31/02/2026', 'next week', '2026-13-01', True, 0):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    sheet.parse_date(bad)

    def test_codes_keep_their_text(self):
        self.assertEqual(sheet.cell_text(610.0), '610')
        self.assertEqual(sheet.cell_text('0610'), '0610')
        self.assertEqual(sheet.cell_text(12.5), '12.5')
        self.assertEqual(sheet.cell_text(None), '')
        self.assertEqual(sheet.heading_key(' Paid_By '), sheet.heading_key('paid by'))

    def test_csv_semicolon_and_bom(self):
        content = ExpenseImportWorld._csv([['Date', 'Amount'], ['2026-10-01', '12,50'], [], ['', '']],
                                          delimiter=';', bom=True)
        rows = sheet.read_rows(content, 'card.CSV')
        self.assertEqual(rows, [(1, ['Date', 'Amount']), (2, ['2026-10-01', '12,50'])])

    def test_xlsx_keeps_real_dates_and_numbers(self):
        content = ExpenseImportWorld._xlsx([['Date', 'Amount', 'Code'],
                                            [datetime.datetime(2026, 10, 1), 12.5, '0610'],
                                            [None, None, None],
                                            [datetime.datetime(2026, 10, 2), 3, 610]])
        rows = sheet.read_rows(content, 'expenses.xlsx')
        self.assertEqual([number for number, _cells in rows], [1, 2, 4])
        self.assertEqual(rows[1][1][0].date(), datetime.date(2026, 10, 1))
        self.assertEqual(rows[1][1][1], 12.5)
        self.assertEqual(rows[1][1][2], '0610')

    def test_xls_legacy_file(self):
        try:
            import xlwt  # noqa: F401
        except ImportError:
            self.skipTest("xlwt is needed to write a .xls fixture")
        content = ExpenseImportWorld._xls([['Date', 'Amount'], [datetime.date(2026, 10, 1), 12.5]])
        rows = sheet.read_rows(content, 'expenses.xls')
        self.assertEqual(rows[1][1][0].date(), datetime.date(2026, 10, 1))
        self.assertEqual(rows[1][1][1], 12.5)

    def test_whole_file_refusals(self):
        with self.assertRaises(sheet.SheetError) as caught:
            sheet.read_rows(b'a,b', 'expenses.ods')
        self.assertEqual(caught.exception.code, 'extension')
        with self.assertRaises(sheet.SheetError) as caught:
            sheet.read_rows(b'not a zip at all', 'expenses.xlsx')
        self.assertEqual(caught.exception.code, 'unreadable')
        with self.assertRaises(sheet.SheetError) as caught:
            sheet.read_rows(b'not an old workbook', 'expenses.xls')
        self.assertEqual(caught.exception.code, 'unreadable')
        with self.assertRaises(sheet.SheetError) as caught:
            sheet.read_rows('Date\n\xe9t\xe9'.encode('latin-1'), 'expenses.csv')
        self.assertEqual(caught.exception.code, 'encoding')
        with self.assertRaises(sheet.SheetError) as caught:
            sheet.read_rows(b'x' * (sheet.MAX_FILE_BYTES + 1), 'expenses.csv')
        self.assertEqual(caught.exception.code, 'too_big')

    def test_row_limit(self):
        buffer = io.StringIO()
        buffer.write('Date,Description\n')
        for index in range(sheet.MAX_DATA_ROWS + 1):
            buffer.write('2026-10-01,Line %s\n' % index)
        with self.assertRaises(sheet.SheetError) as caught:
            sheet.read_rows(buffer.getvalue().encode(), 'expenses.csv')
        self.assertEqual(caught.exception.code, 'too_many_rows')
        # exactly at the limit is fine
        exact = '\n'.join(['Date'] + ['2026-10-01'] * sheet.MAX_DATA_ROWS).encode()
        self.assertEqual(len(sheet.read_rows(exact, 'expenses.csv')), sheet.MAX_DATA_ROWS + 1)
