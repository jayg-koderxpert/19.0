import io
from unittest.mock import patch

from odoo.tests import BaseCase, tagged

from ..utils import photo_checks, spreadsheet
from ..utils.photo_checks import MAX_PIXELS, PhotoRejected, check_photo
from .common import csv_of, picture, xlsx_of

FIVE_MB = 5 * 1024 * 1024


@tagged('post_install', '-at_install')
class TestPhotoChecks(BaseCase):

    def assertRejected(self, data, code, max_bytes=FIVE_MB):
        with self.assertRaises(PhotoRejected) as caught:
            check_photo(data, max_bytes)
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    def test_jpeg_and_png_are_kept_as_they_are(self):
        for fmt in ('JPEG', 'PNG'):
            data = picture(fmt)
            self.assertEqual(check_photo(data, FIVE_MB), data)

    def test_webp_is_converted_so_odoo_can_resize_it(self):
        stored = check_photo(picture('WEBP'), FIVE_MB)
        self.assertTrue(stored.startswith(b'\xff\xd8\xff'), "a WebP photo is stored as JPEG")
        transparent = check_photo(picture('WEBP', mode='RGBA', color=(0, 0, 0, 0)), FIVE_MB)
        self.assertTrue(transparent.startswith(b'\x89PNG'), "a transparent WebP photo is stored as PNG")
        # the size is read from the WebP header before the decoder is used
        with patch.object(photo_checks, 'MAX_PIXELS', 100), \
                patch.object(photo_checks.Image, 'open', side_effect=AssertionError('decoded')):
            self.assertRejected(picture('WEBP'), 'too_many_pixels')

    def test_svg_and_other_formats_are_refused_by_content(self):
        svg = b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
        self.assertEqual(self.assertRejected(svg, 'type_refused').params['kind'], 'SVG')
        self.assertEqual(self.assertRejected(picture('GIF'), 'type_refused').params['kind'], 'GIF')
        # an HTML page or a PDF named .jpg: the name is never trusted
        self.assertRejected(b'<html><body>not a photo</body></html>', 'not_image')
        self.assertRejected(b'%PDF-1.7\n1 0 obj<<>>endobj\n', 'not_image')
        self.assertRejected(b'', 'empty')

    def test_truncated_jpeg_is_refused(self):
        data = picture('JPEG', size=(400, 300), color=(10, 200, 30))
        self.assertRejected(data[:len(data) // 2], 'not_image')

    def test_resolution_checked_before_decoding(self):
        # 6,000 x 5,000 = 30 Mpx, a few kilobytes as a plain PNG
        big = picture('PNG', size=(6000, 5000), mode='L', color=0)
        self.assertGreater(6000 * 5000, MAX_PIXELS)
        self.assertLess(len(big), FIVE_MB)
        self.assertRejected(big, 'too_many_pixels')

    def test_byte_limit(self):
        data = picture('PNG', size=(300, 300))
        self.assertRejected(data, 'too_large', max_bytes=len(data) - 1)
        self.assertEqual(check_photo(data, len(data)), data)


@tagged('post_install', '-at_install')
class TestPhotoSpreadsheet(BaseCase):

    def test_xlsx_numbers_spaces_and_blank_rows(self):
        data = xlsx_of([
            ['Badge ID', 'Photo'],
            [1023.0, '  1023.jpg '],
            [None, None],
            ['  Ana Lopez ', 'ana.png', 'ignored column'],
            [77, None],
        ])
        self.assertEqual(spreadsheet.read_rows(data, 'photos.xlsx'), [
            (2, '1023', '1023.jpg'),
            (4, 'Ana Lopez', 'ana.png'),
            (5, '77', ''),
        ])

    def test_csv_with_semicolons_and_bom(self):
        data = '﻿' + 'Work Email;Photo\nana.lopez@harbourline.example;https://photos.example.com/a.jpg\n'
        self.assertEqual(spreadsheet.read_rows(data.encode('utf-8'), 'photos.csv'),
                         [(2, 'ana.lopez@harbourline.example', 'https://photos.example.com/a.jpg')])

    def test_refusals(self):
        with self.assertRaises(spreadsheet.SheetRefused) as caught:
            spreadsheet.read_rows(b'', 'x.csv')
        self.assertEqual(caught.exception.code, 'empty')
        with self.assertRaises(spreadsheet.SheetRefused) as caught:
            spreadsheet.read_rows(b'%PDF-1.4', 'photos.pdf')
        self.assertEqual(caught.exception.code, 'unsupported')
        with self.assertRaises(spreadsheet.SheetRefused) as caught:
            spreadsheet.read_rows(b'PK\x03\x04 not really a workbook', 'photos.xlsx')
        self.assertEqual(caught.exception.code, 'unreadable')
        rows = [['Key', 'Photo']] + [['K%s' % index, 'p%s.jpg' % index] for index in range(spreadsheet.MAX_ROWS + 1)]
        with self.assertRaises(spreadsheet.SheetRefused) as caught:
            spreadsheet.read_rows(csv_of(rows), 'big.csv')
        self.assertEqual(caught.exception.code, 'too_many_rows')

    def test_template_key_column_is_text(self):
        import openpyxl  # noqa: PLC0415
        content = spreadsheet.build_template('Badge ID', 'Photo file in the ZIP', '041000123', '041000123.jpg',
                                             'Employee photos')
        sheet = openpyxl.load_workbook(io.BytesIO(content)).active
        self.assertEqual([cell.value for cell in sheet[1]], ['Badge ID', 'Photo file in the ZIP'])
        self.assertEqual(sheet['A2'].value, '041000123', "leading zeros are kept")
        self.assertEqual(sheet['A2'].number_format, '@')
