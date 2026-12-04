"""Read the two columns of a photo spreadsheet, and write its template.

Row 1 is a header. Column 1 holds the employee key, column 2 the photo
(file name in the ZIP, web address or drop-folder file name). Further
columns are ignored. Rows whose first two cells are blank are skipped, and
real sheet row numbers are kept so messages point at the right row.
"""
import csv
import datetime
import io
import os

import chardet

MAX_ROWS = 2000


class SheetRefused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _cell_text(value):
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'True' if value else 'False'
    if isinstance(value, float):
        # Excel stores numbers as floats: 1023.0 is the key 1023
        return str(int(value)) if value.is_integer() else repr(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()
    return str(value).strip()


def _kind(data, filename):
    extension = os.path.splitext(filename or '')[1].lower()
    if data[:4] == b'PK\x03\x04':
        return 'xlsx'
    if data[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
        return 'xls'
    if extension in ('.csv', '.txt', ''):
        return 'csv'
    raise SheetRefused('unsupported')


def _xlsx_rows(data):
    import openpyxl  # noqa: PLC0415 - only needed for this format
    book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        sheet = book.worksheets[0]
        for row in sheet.iter_rows(values_only=True):
            yield list(row[:2])
    finally:
        book.close()


def _xls_rows(data):
    import xlrd  # noqa: PLC0415 - only needed for this format
    book = xlrd.open_workbook(file_contents=data)
    sheet = book.sheet_by_index(0)
    for index in range(sheet.nrows):
        values = []
        for cell in sheet.row(index)[:2]:
            if cell.ctype == xlrd.XL_CELL_DATE:
                values.append(datetime.datetime(*xlrd.xldate.xldate_as_tuple(cell.value, book.datemode)))
            elif cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK, xlrd.XL_CELL_ERROR):
                values.append(None)
            else:
                values.append(cell.value)
        yield values


def _csv_rows(data):
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        encoding = (chardet.detect(data[:65536]) or {}).get('encoding') or 'latin-1'
        try:
            text = data.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            text = data.decode('latin-1')
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=',;\t|')
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ','
    yield from csv.reader(io.StringIO(text), delimiter=delimiter)


def read_rows(data, filename):
    """Return ``[(row_number, key, photo), ...]`` for the data rows."""
    if not data:
        raise SheetRefused('empty')
    reader = {'xlsx': _xlsx_rows, 'xls': _xls_rows, 'csv': _csv_rows}[_kind(data, filename)]
    rows = []
    try:
        for number, values in enumerate(reader(data), start=1):
            if number == 1:
                continue  # header
            values = list(values) + [None, None]
            key, photo = _cell_text(values[0]), _cell_text(values[1])
            if not key and not photo:
                continue
            rows.append((number, key, photo))
            if len(rows) > MAX_ROWS:
                raise SheetRefused('too_many_rows')
    except SheetRefused:
        raise
    except Exception:  # noqa: BLE001 - any reader failure means "cannot read this file"
        raise SheetRefused('unreadable')
    return rows


def build_template(key_heading, photo_heading, example_key, example_photo, sheet_name):
    """A two-column .xlsx whose key column is formatted as text, so badge
    numbers keep their leading zeros."""
    import xlsxwriter  # noqa: PLC0415
    output = io.BytesIO()
    book = xlsxwriter.Workbook(output, {'in_memory': True})
    sheet = book.add_worksheet(sheet_name[:31])
    as_text = book.add_format({'num_format': '@'})
    heading = book.add_format({'bold': True, 'num_format': '@', 'bg_color': '#E8EEF4', 'bottom': 1})
    sheet.set_column(0, 0, 30, as_text)
    sheet.set_column(1, 1, 52, as_text)
    sheet.write_string(0, 0, key_heading, heading)
    sheet.write_string(0, 1, photo_heading, heading)
    sheet.write_string(1, 0, example_key, as_text)
    sheet.write_string(1, 1, example_photo, as_text)
    sheet.freeze_panes(1, 0)
    book.close()
    return output.getvalue()
