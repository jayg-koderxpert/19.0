"""Spreadsheet cells and workbooks: one way of writing them, for a download
(controllers/dashboard_export.py) and for a scheduled email
(dashboard_schedule.py)."""

import datetime
import io

from odoo.tools.misc import get_lang

#: A cell that starts with one of these is read as a formula by Excel,
#: LibreOffice and Google Sheets - quoting it in the CSV does not stop that.
FORMULA_PREFIXES = ('=', '+', '-', '@', '\t', '\r')


def _safe_cell(value):
    """A value as it may go into a spreadsheet cell.

    Text that a spreadsheet would read as a formula gets a leading
    apostrophe, so ``=HYPERLINK(...)`` in a partner's name stays text. Numbers
    stay numbers: a negative number is not text and is not prefixed.
    """
    if value is None or value is False:
        return ''
    if isinstance(value, datetime.date):
        # Dates are turned into text (CSV) or written as date cells (XLSX)
        # before they get here; a date never starts a formula anyway.
        return value
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    if text.startswith(FORMULA_PREFIXES):
        return "'" + text
    return text


#: strftime directives of a language's Date Format / Time Format, as Excel
#: number-format codes. A format using anything else falls back to the ISO
#: layout of Odoo's own spreadsheet export.
EXCEL_CODES = {
    '%d': 'dd', '%e': 'd', '%m': 'mm', '%Y': 'yyyy', '%y': 'yy', '%b': 'mmm',
    '%B': 'mmmm', '%a': 'ddd', '%A': 'dddd', '%H': 'hh', '%I': 'hh',
    '%M': 'mm', '%p': 'AM/PM',
}
#: Separators an Excel number format shows as they are.
EXCEL_LITERALS = set(' /-.,:')


def _excel_format(posix):
    """A strftime pattern as an Excel number format, or None when it uses
    anything this does not translate."""
    result, index = [], 0
    while index < len(posix):
        if posix[index] == '%':
            code = EXCEL_CODES.get(posix[index:index + 2])
            if code is None:
                return None
            result.append(code)
            index += 2
        elif posix[index] in EXCEL_LITERALS:
            result.append(posix[index])
            index += 1
        else:
            return None
    return ''.join(result) or None


def _date_formats(env):
    """(date format, date-and-time format) of spreadsheet date cells, in the
    reader's language - as Odoo's lists show them, without seconds."""
    lang = get_lang(env)
    day = _excel_format(lang.date_format or '') or 'yyyy-mm-dd'
    clock = _excel_format((lang.time_format or '').replace(':%S', '')) or 'hh:mm'
    return day, '%s %s' % (day, clock)


def _sheet_title(title, taken):
    """Excel refuses []:*?/\\ in a sheet name, truncates at thirty-one
    characters, and wants every name different."""
    title = str(title or 'Data')
    for character in '[]:*?/\\':
        title = title.replace(character, ' ')
    title = title[:31].strip() or 'Data'
    base, number = title, 2
    while title.lower() in taken:
        suffix = ' (%s)' % number
        title = base[:31 - len(suffix)] + suffix
        number += 1
    taken.add(title.lower())
    return title


def write_workbook(env, sheets):
    """An XLSX file (bytes): one sheet per ``(title, headings, rows)``.

    Real date cells in the reader's date format, numbers as numbers, and every
    text cell through write_string (xlsxwriter's write() would turn a string
    starting with "=" into a formula), after _safe_cell.
    """
    import xlsxwriter                                   # noqa: PLC0415

    buffer = io.BytesIO()
    book = xlsxwriter.Workbook(buffer, {'in_memory': True})
    heading_format = book.add_format({'bold': True, 'bg_color': '#EEF2FF', 'border': 1})
    day_format, moment_format = _date_formats(env)
    day_cell = book.add_format({'num_format': day_format})
    moment_cell = book.add_format({'num_format': moment_format})
    taken = set()
    for title, headings, rows in sheets:
        sheet = book.add_worksheet(_sheet_title(title, taken))
        for column, heading in enumerate(headings):
            sheet.write_string(0, column, str(_safe_cell(heading)), heading_format)
            sheet.set_column(column, column, max(12, min(40, len(str(heading)) + 6)))
        for index, row in enumerate(rows, start=1):
            for column, value in enumerate(row):
                value = _safe_cell(value)
                if isinstance(value, datetime.datetime):
                    sheet.write_datetime(index, column, value, moment_cell)
                elif isinstance(value, datetime.date):
                    sheet.write_datetime(index, column, value, day_cell)
                elif isinstance(value, (int, float)):
                    sheet.write_number(index, column, value)
                else:
                    sheet.write_string(index, column, value)
    book.close()
    return buffer.getvalue()
