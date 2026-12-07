"""Reading an expense spreadsheet into plain Python values.

Nothing in here touches the database: it turns the uploaded bytes into
numbered rows of cell values, and turns cell values into dates and numbers.
The wizard decides what the values mean.
"""
import csv
import datetime
import io
import re
import zipfile

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_DATA_ROWS = 5000
SUPPORTED_EXTENSIONS = ('.xlsx', '.xls', '.csv')

# Spreadsheet serial day 0 (the 1900 date system, as stored by Excel/LibreOffice).
SERIAL_EPOCH = datetime.date(1899, 12, 30)


class SheetError(Exception):
    """The file as a whole cannot be read. ``code`` says why; ``detail`` adds context."""

    def __init__(self, code, detail=None):
        super().__init__(code)
        self.code = code
        self.detail = detail


class RowLimitExceeded(SheetError):
    def __init__(self):
        super().__init__('too_many_rows')


def heading_key(text):
    """Normalise a heading for matching: case, spaces, underscores, dashes and dots ignored."""
    return re.sub(r'[\s_\-.]+', '', str(text or '').casefold())


def cell_text(value):
    """A cell as text, without losing what the user typed.

    Whole floats lose their '.0' (a code 610 stored as 610.0 compares as
    '610'); text keeps leading zeros because it is never converted.
    """
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'TRUE' if value else 'FALSE'
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    if isinstance(value, datetime.datetime):
        return value.date().isoformat() if not value.time() else value.isoformat(sep=' ')
    if isinstance(value, datetime.date):
        return value.isoformat()
    return str(value).strip()


def read_rows(content, file_name):
    """Return ``[(row_number, [cell, ...]), ...]`` for the non-empty rows of the first sheet.

    Row numbers are the ones the user sees in the spreadsheet (first row = 1).
    Raises SheetError for anything that stops the file being read at all.
    """
    name = (file_name or '').lower()
    if not name.endswith(SUPPORTED_EXTENSIONS):
        raise SheetError('extension')
    if len(content) > MAX_FILE_BYTES:
        raise SheetError('too_big')
    if not content:
        raise SheetError('empty')
    if name.endswith('.xlsx'):
        rows = _read_xlsx(content)
    elif name.endswith('.xls'):
        rows = _read_xls(content)
    else:
        rows = _read_csv(content)
    return rows


def _keep(rows, number, cells):
    if any(cell not in (None, '') and not (isinstance(cell, str) and not cell.strip()) for cell in cells):
        rows.append((number, list(cells)))
        # heading row + MAX_DATA_ROWS data rows; stop reading as soon as we know
        if len(rows) > MAX_DATA_ROWS + 1:
            raise RowLimitExceeded()


def _read_xlsx(content):
    import openpyxl  # pinned by Odoo 19
    from openpyxl.utils.exceptions import InvalidFileException
    try:
        workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except (zipfile.BadZipFile, InvalidFileException, KeyError, OSError, ValueError) as error:
        # A password-protected workbook is an encrypted container, not a zip.
        raise SheetError('unreadable', str(error)) from error
    try:
        if not workbook.worksheets:
            raise SheetError('empty')
        rows = []
        for number, cells in enumerate(workbook.worksheets[0].iter_rows(values_only=True), start=1):
            _keep(rows, number, cells)
        return rows
    finally:
        workbook.close()


def _read_xls(content):
    import xlrd  # 2.x: legacy .xls only
    from xlrd.compdoc import CompDocError
    try:
        book = xlrd.open_workbook(file_contents=content, on_demand=True)
    except (xlrd.XLRDError, CompDocError, OSError, ValueError, AssertionError, IndexError) as error:
        raise SheetError('unreadable', str(error)) from error
    try:
        if not book.nsheets:
            raise SheetError('empty')
        sheet = book.sheet_by_index(0)
        rows = []
        for index in range(sheet.nrows):
            cells = []
            for cell in sheet.row(index):
                if cell.ctype == xlrd.XL_CELL_DATE:
                    cells.append(xlrd.xldate_as_datetime(cell.value, book.datemode))
                elif cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK, xlrd.XL_CELL_ERROR):
                    cells.append(None)
                elif cell.ctype == xlrd.XL_CELL_BOOLEAN:
                    cells.append(bool(cell.value))
                else:
                    cells.append(cell.value)
            _keep(rows, index + 1, cells)
        return rows
    finally:
        book.release_resources()


def _read_csv(content):
    try:
        text = content.decode('utf-8-sig')
    except UnicodeDecodeError as error:
        raise SheetError('encoding') from error
    first_line = next((line for line in text.splitlines() if line.strip()), '')
    delimiter = ';' if first_line.count(';') > first_line.count(',') else ','
    rows = []
    try:
        for number, cells in enumerate(csv.reader(io.StringIO(text, newline=''), delimiter=delimiter), start=1):
            _keep(rows, number, cells)
    except csv.Error as error:
        raise SheetError('unreadable', str(error)) from error
    return rows


# ----------------------------------------------------------------------
# Values
# ----------------------------------------------------------------------

_ISO_DATE = re.compile(r'^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[ T]\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?$')
_LOCAL_DATE = re.compile(r'^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})$')


def parse_date(value, day_first=True):
    """A date from a real date cell, a spreadsheet serial number or text.

    Text is either year-month-day, or day/month/year (month/day/year when
    ``day_first`` is false) with '/', '-' or '.' between the parts.
    Raises ValueError when the value is not a date.
    """
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, bool):
        raise ValueError(value)
    if isinstance(value, (int, float)):
        if not 1 <= value < 2958466:
            raise ValueError(value)
        return SERIAL_EPOCH + datetime.timedelta(days=int(value))
    text = cell_text(value)
    match = _ISO_DATE.match(text)
    if match:
        year, month, day = (int(part) for part in match.groups())
        return datetime.date(year, month, day)
    match = _LOCAL_DATE.match(text)
    if match:
        first, second, year = (int(part) for part in match.groups())
        if len(match.group(3)) == 2:
            year += 2000
        day, month = (first, second) if day_first else (second, first)
        return datetime.date(year, month, day)
    raise ValueError(value)


class AmbiguousNumber(ValueError):
    """'1,250' or '1.250' with no way to tell a thousands separator from a decimal one."""


def _grouped(digits, separator):
    groups = digits.split(separator)
    return bool(groups[0]) and len(groups[0]) <= 3 and all(len(group) == 3 for group in groups[1:])


def parse_number(value, decimal_point='.', thousands_sep=','):
    """A number from a numeric cell or from text such as '1,250.50' or '1.250,50'.

    A single separator followed by exactly three digits is ambiguous; the
    user's language settles it when it can, otherwise AmbiguousNumber is
    raised. Raises ValueError for anything that is not a number.
    """
    if isinstance(value, bool):
        raise ValueError(value)
    if isinstance(value, (int, float)):
        return float(value)
    text = re.sub(r"[\s  ']", '', cell_text(value))
    if not re.fullmatch(r'[+-]?[\d.,]*\d[\d.,]*', text or ''):
        raise ValueError(value)
    sign = -1.0 if text.startswith('-') else 1.0
    text = text.lstrip('+-')
    has_dot, has_comma = '.' in text, ',' in text
    if has_dot and has_comma:
        decimal = '.' if text.rfind('.') > text.rfind(',') else ','
        thousands = ',' if decimal == '.' else '.'
        whole, fraction = text.rsplit(decimal, 1)
        if thousands in fraction or not fraction or not _grouped(whole, thousands):
            raise ValueError(value)
        return sign * float(whole.replace(thousands, '') + '.' + fraction)
    if not has_dot and not has_comma:
        return sign * float(text)
    separator = '.' if has_dot else ','
    parts = text.split(separator)
    if len(parts) > 2:
        if not _grouped(text, separator):
            raise ValueError(value)
        return sign * float(text.replace(separator, ''))
    whole, fraction = parts
    if not fraction:
        raise ValueError(value)
    if len(fraction) != 3 or whole in ('', '0') or len(whole) > 3:
        # not a thousands group: '12.5', '0,500', '1250,500'
        return sign * float((whole or '0') + '.' + fraction)
    if separator == decimal_point:
        return sign * float(whole + '.' + fraction)
    if separator == thousands_sep:
        return sign * float(whole + fraction)
    raise AmbiguousNumber(value)
