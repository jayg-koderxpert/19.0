import base64
import hashlib
import io
import logging
from collections import defaultdict

from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Domain
from odoo.tools.misc import formatLang

from . import expense_sheet as sheet

_logger = logging.getLogger(__name__)

# Column key -> accepted heading spellings (compared through sheet.heading_key).
COLUMN_HEADINGS = {
    'date': ('Date', 'Expense Date', 'Day'),
    'description': ('Description', 'Expense', 'Label', 'Name'),
    'category': ('Category', 'Expense Category', 'Product', 'Category Reference'),
    'amount': ('Amount', 'Total', 'Total Amount', 'Amount Incl Tax', 'Amount Including Taxes'),
    'quantity': ('Quantity', 'Qty'),
    'currency': ('Currency', 'Currency Code'),
    'employee': ('Employee', 'Employee Email', 'Work Email', 'Employee Name'),
    'paid_by': ('Paid By', 'Payment', 'Payment Mode'),
    'vendor': ('Vendor', 'Supplier', 'Merchant'),
    'analytic': ('Analytic', 'Analytic Account'),
    'account': ('Account', 'Account Code', 'Expense Account'),
    'notes': ('Notes', 'Note', 'Internal Notes', 'Comment'),
    'group': ('Group', 'Batch', 'Import Batch'),
}
REQUIRED_COLUMNS = ('date', 'description', 'category')
# The order the template shows them in.
TEMPLATE_COLUMNS = ('date', 'description', 'category', 'amount', 'quantity', 'currency',
                    'employee', 'paid_by', 'vendor', 'analytic', 'account', 'notes', 'group')
EXCLUDED_ACCOUNT_TYPES = ('asset_receivable', 'liability_payable', 'asset_cash', 'liability_credit_card')


class HrExpenseImportIssue(models.TransientModel):
    _name = 'hr.expense.import.issue'
    _description = "Expense Import Problem"
    _order = 'sequence, id'

    wizard_id = fields.Many2one('hr.expense.import', required=True, ondelete='cascade')
    sequence = fields.Integer()
    row_number = fields.Integer(string="Row")
    column = fields.Char(string="Column")
    value = fields.Char(string="Value Found")
    message = fields.Char(string="Problem")


class HrExpenseImport(models.TransientModel):
    _name = 'hr.expense.import'
    _description = "Import Expenses from a Spreadsheet"

    def _default_date_order(self):
        lang = self.env['res.lang']._lang_get(self.env.user.lang or 'en_US')
        date_format = lang.date_format or '%m/%d/%Y'
        return 'month_first' if date_format.startswith('%m') else 'day_first'

    data_file = fields.Binary(string="Spreadsheet", attachment=False)
    file_name = fields.Char(string="File Name")
    company_id = fields.Many2one(
        'res.company', string="Company", required=True, readonly=True,
        default=lambda self: self.env.company)
    batch_title = fields.Char(
        string="Batch Title",
        help="Name of the import batch. Rows with a Group value are batched under that value "
             "instead. Empty: the file name and today's date.")
    date_order = fields.Selection(
        [('day_first', "Day first (31/12/2026)"), ('month_first', "Month first (12/31/2026)")],
        string="Dates Typed as Text", required=True, default=_default_date_order,
        help="How to read dates typed as text such as 03/04/2026. Real date cells and "
             "2026-04-03 are always read correctly.")
    submit_after_import = fields.Boolean(
        string="Submit after Import",
        help="Submit every created expense for approval straight away, exactly as the "
             "Submit button on an expense does.")
    allow_duplicates = fields.Boolean(
        string="Allow Likely Duplicates",
        help="Import rows that look like an expense already in Odoo, and a file that was "
             "already imported. Leave this off unless you are sure.")
    state = fields.Selection(
        [('upload', "Upload"), ('problems', "Problems"), ('ready', "Ready")],
        default='upload', required=True)
    issue_ids = fields.One2many('hr.expense.import.issue', 'wizard_id', string="Problems")
    issue_count = fields.Integer(compute='_compute_issue_count')
    summary = fields.Html(string="Summary", readonly=True, sanitize=True)
    template_file = fields.Binary(string="Template", attachment=False, readonly=True)
    template_name = fields.Char(readonly=True)
    blocking_reason = fields.Char(compute='_compute_blocking_reason')

    @api.depends('issue_ids')
    def _compute_issue_count(self):
        for wizard in self:
            wizard.issue_count = len(wizard.issue_ids)

    @api.depends_context('uid', 'allowed_company_ids')
    @api.depends('company_id')
    def _compute_blocking_reason(self):
        for wizard in self:
            wizard.blocking_reason = wizard._get_blocking_reason()

    def _get_blocking_reason(self):
        user = self.env.user
        if user.share:
            return _("Only internal users can import expenses.")
        if not user.with_company(self.company_id).employee_id and not user.has_group(
                'hr_expense.group_hr_expense_team_approver'):
            return _(
                "You are not linked to an employee in %(company)s, and expenses can only be "
                "recorded for employees. Ask your HR officer to link your user to your "
                "employee record.", company=self.company_id.name)
        return False

    @api.onchange('data_file')
    def _onchange_data_file(self):
        self.state = 'upload'
        self.issue_ids = [fields.Command.clear()]
        self.summary = False

    # ------------------------------------------------------------------
    # Buttons
    # ------------------------------------------------------------------

    def action_check(self):
        self.ensure_one()
        self._run_check()
        return self._reopen()

    def action_import(self):
        self.ensure_one()
        rows = self._run_check()
        if self.state != 'ready':
            return self._reopen()
        batches = self._create_expenses(rows)
        if len(batches) == 1:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'hr.expense.import.batch',
                'res_id': batches.id,
                'view_mode': 'form',
                'views': [(False, 'form')],
                'target': 'main',
            }
        action = self.env['ir.actions.act_window']._for_xml_id('kx_expense_import.hr_expense_import_batch_action')
        action.update({'domain': [('id', 'in', batches.ids)], 'target': 'main'})
        return action

    def action_download_template(self):
        self.ensure_one()
        self.write({
            'template_file': base64.b64encode(self._build_template()),
            'template_name': _("expense_import_template.xlsx"),
        })
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content?model=%s&id=%s&field=template_file&filename_field=template_name&download=true' % (
                self._name, self.id),
            'target': 'download',
        }

    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _("Import Expenses"),
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'new',
        }

    # ------------------------------------------------------------------
    # Checking
    # ------------------------------------------------------------------

    def _run_check(self):
        """Validate the whole file, store problems or a summary, return prepared rows."""
        reason = self._get_blocking_reason()
        if reason:
            raise UserError(reason)
        if not self.data_file:
            raise UserError(_("Choose a spreadsheet first."))
        check = _FileCheck(self)
        rows = check.run()
        self.issue_ids = [fields.Command.clear()] + [
            fields.Command.create({
                'sequence': index,
                'row_number': problem['row'] or 0,
                'column': problem['column'] or '',
                'value': (problem['value'] or '')[:200],
                'message': problem['message'],
            }) for index, problem in enumerate(sorted(check.problems, key=lambda problem: problem['row'] or 0))
        ]
        if check.problems:
            self.state = 'problems'
            self.summary = False
            return []
        self.state = 'ready'
        self.summary = check.summary_html(rows)
        return rows

    # ------------------------------------------------------------------
    # Creating
    # ------------------------------------------------------------------

    def _default_batch_title(self):
        if self.batch_title:
            return self.batch_title.strip()
        return _("%(file)s of %(date)s", file=self.file_name or _("Import"),
                 date=fields.Date.to_string(fields.Date.context_today(self)))

    def _create_expenses(self, rows):
        """Create batches and expenses as the current user, all or nothing."""
        checksum = hashlib.sha256(base64.b64decode(self.data_file)).hexdigest()
        Batch = self.env['hr.expense.import.batch']
        Expense = self.env['hr.expense']
        batches = {}
        created = Expense
        for row in rows:
            key = row['group'] or ''
            if key not in batches:
                batches[key] = Batch.create({
                    'name': row['group'] or self._default_batch_title(),
                    'company_id': self.company_id.id,
                    'file_name': self.file_name,
                    'file_checksum': checksum,
                })
            values = dict(row['values'], import_batch_id=batches[key].id)
            try:
                created |= Expense.create(values)
            except (UserError, ValidationError, AccessError) as error:
                raise UserError(_(
                    "Nothing was imported. Odoo refused row %(row)s: %(reason)s",
                    row=row['row'], reason=error.args[0] if error.args else error)) from error
        if self.submit_after_import:
            try:
                created.action_submit()
            except (UserError, ValidationError, AccessError) as error:
                raise UserError(_(
                    "Nothing was imported. Submitting the expenses failed: %(reason)s",
                    reason=error.args[0] if error.args else error)) from error
        all_batches = Batch.browse([batch.id for batch in batches.values()])
        for batch in all_batches:
            batch.message_post(body=_(
                "%(count)s expenses imported from %(file)s.",
                count=len(batch.expense_ids), file=self.file_name or _("a spreadsheet")))
        return all_batches

    # ------------------------------------------------------------------
    # Template
    # ------------------------------------------------------------------

    def _refused_columns(self):
        """Columns the current user may not use (reported as a problem if present)."""
        refused = set()
        if not self.env.user.has_group('analytic.group_analytic_accounting'):
            refused.add('analytic')
        if not self.env.user.has_group('account.group_account_readonly'):
            refused.add('account')
        return refused

    def _template_categories(self):
        Product = self.env['product.product']
        return Product.search(
            Domain('can_be_expensed', '=', True) & Domain(Product._check_company_domain(self.company_id)),
            order='default_code, name')

    def _build_template(self):
        import xlsxwriter  # pinned by Odoo 19
        output = io.BytesIO()
        book = xlsxwriter.Workbook(output, {'in_memory': True})
        bold = book.add_format({'bold': True, 'bg_color': '#E8EEF4', 'border': 1})
        date_format = book.add_format({'num_format': 'yyyy-mm-dd'})
        company = self.company_id
        categories = self._template_categories().with_company(company)
        user = self.env.user
        employee = user.with_company(company).employee_id

        expenses = book.add_worksheet(_("Expenses"))
        # Only the columns this user may fill in, so the template imports as it is.
        columns = [key for key in TEMPLATE_COLUMNS if key not in self._refused_columns()]
        for col, key in enumerate(columns):
            expenses.write(0, col, COLUMN_HEADINGS[key][0], bold)
            expenses.set_column(col, col, 18)
        example = categories.filtered(lambda product: company.currency_id.is_zero(product.standard_price))[:1]
        if example:
            sample = {
                'description': _("Taxi from the airport"),
                'category': example.default_code or example.name,
                'amount': 42.5,
                'quantity': 1,
                'currency': company.currency_id.name,
                'employee': employee.work_email or employee.name or '',
                'paid_by': _("Employee"),
            }
            for col, key in enumerate(columns):
                if key == 'date':
                    expenses.write_datetime(
                        1, col, fields.Datetime.to_datetime(fields.Date.context_today(self)), date_format)
                elif key in sample:
                    expenses.write(1, col, sample[key])
        expenses.freeze_panes(1, 0)

        sheet_categories = book.add_worksheet(_("Categories"))
        for col, heading in enumerate((_("Reference"), _("Category"), _("Fixed Cost"))):
            sheet_categories.write(0, col, heading, bold)
        sheet_categories.set_column(0, 0, 16)
        sheet_categories.set_column(1, 1, 36)
        sheet_categories.set_column(2, 2, 14)
        for row, product in enumerate(categories, start=1):
            sheet_categories.write(row, 0, product.default_code or '')
            sheet_categories.write(row, 1, product.name)
            if not company.currency_id.is_zero(product.standard_price):
                sheet_categories.write_number(row, 2, product.standard_price)

        notes = book.add_worksheet(_("Notes"))
        notes.set_column(0, 0, 110)
        lines = [
            _("One row per expense. Headings are matched by name, in any order; unknown headings are reported."),
            _("Required: Date, Description, Category. Amount is required unless the category has a fixed cost."),
            _("Date: a date cell, 2026-10-14, or day/month/year text in the order chosen in the import window."),
            _("Category: the reference or exact name from the Categories sheet."),
            _("Amount: the total including taxes, in the row's currency. The category's taxes apply."),
            _("Fixed-cost categories: leave Amount empty, use Quantity; they are always in %(currency)s.",
              currency=company.currency_id.name),
            _("Currency: an ISO code such as EUR; empty means %(currency)s.", currency=company.currency_id.name),
            _("Employee: work email or exact name; empty means yourself."),
            _("Paid By: Employee (to reimburse) or Company. Vendor is only for company-paid rows."),
            _("Analytic: name or code of an analytic account (only when analytic accounting is enabled)."),
            _("Account: expense account code (only for users with accounting access)."),
            _("Group: rows with the same value become one import batch named after it."),
            _("Limits: %(size)s MB and %(rows)s rows per file. Nothing is created while any problem remains.",
              size=sheet.MAX_FILE_BYTES // (1024 * 1024), rows=sheet.MAX_DATA_ROWS),
        ]
        for row, line in enumerate(lines):
            notes.write(row, 0, line)
        book.close()
        return output.getvalue()


class _FileCheck:
    """One validation pass over one uploaded file, for one wizard."""

    def __init__(self, wizard):
        self.wizard = wizard
        self.env = wizard.env
        self.company = wizard.company_id
        self.user = wizard.env.user
        self.problems = []
        lang = self.env['res.lang']._lang_get(self.user.lang or 'en_US')
        self.decimal_point = lang.decimal_point or '.'
        self.thousands_sep = lang.thousands_sep or ''
        self.today = fields.Date.context_today(wizard)
        self.headings = {}
        self.usable_columns = set()
        self.bad_rows = set()

    def problem(self, row, column_key, value, message):
        self.bad_rows.add(row)
        self.problems.append({
            'row': row,
            'column': self.headings.get(column_key, column_key or ''),
            'value': sheet.cell_text(value),
            'message': message,
        })

    # -- file and headings ------------------------------------------------

    def run(self):
        wizard = self.wizard
        content = base64.b64decode(wizard.data_file)
        try:
            rows = sheet.read_rows(content, wizard.file_name)
        except sheet.SheetError as error:
            self.problem(False, '', '', self._sheet_error_message(error))
            return []
        if not rows:
            self.problem(False, '', '', _("The file is empty."))
            return []
        heading_row, heading_cells = rows[0]
        data_rows = rows[1:]
        columns = self._map_headings(heading_row, heading_cells, data_rows)
        if columns is None:
            return []
        if not data_rows:
            self.problem(False, '', '', _("The file has headings but no expense rows."))
            return []
        records = [
            (number, {key: (cells[index] if index < len(cells) else None) for key, index in columns.items()})
            for number, cells in data_rows
        ]
        return self._check_rows(records)

    def _sheet_error_message(self, error):
        messages = {
            'extension': _("Only .xlsx, .xls and .csv files can be imported."),
            'too_big': _("The file is larger than %(size)s MB. Split it into smaller files.",
                         size=sheet.MAX_FILE_BYTES // (1024 * 1024)),
            'too_many_rows': _("The file has more than %(rows)s expense rows. Split it into smaller files.",
                               rows=sheet.MAX_DATA_ROWS),
            'empty': _("The file is empty."),
            'encoding': _("The CSV file is not UTF-8 text. Save it again as 'CSV UTF-8'."),
            'unreadable': _("The file could not be read as a spreadsheet. It may be damaged, "
                            "password-protected, or saved with the wrong extension."),
        }
        return messages.get(error.code, messages['unreadable'])

    def _map_headings(self, heading_row, cells, data_rows):
        lookup = {
            sheet.heading_key(spelling): key
            for key, spellings in COLUMN_HEADINGS.items()
            for spelling in spellings
        }
        columns = {}
        for index, cell in enumerate(cells):
            text = sheet.cell_text(cell)
            if not text:
                if any(index < len(row) and sheet.cell_text(row[index]) for _number, row in data_rows):
                    self.problem(heading_row, '', '', _(
                        "Column %(number)s has values but no heading.", number=index + 1))
                continue
            key = lookup.get(sheet.heading_key(text))
            if not key:
                self.problem(heading_row, text, text, _(
                    "Unknown column. Expected headings: %(names)s.",
                    names=", ".join(COLUMN_HEADINGS[k][0] for k in TEMPLATE_COLUMNS)))
                continue
            if key in columns:
                self.problem(heading_row, text, text, _("This column appears twice."))
                continue
            columns[key] = index
            self.headings[key] = text
        missing = [key for key in REQUIRED_COLUMNS if key not in columns]
        if missing:
            # One clear message; checking rows without these columns would only add noise.
            self.problems = [{
                'row': heading_row, 'column': '', 'value': '',
                'message': _("Required column missing: %(names)s.",
                             names=", ".join(COLUMN_HEADINGS[key][0] for key in missing)),
            }]
            return None
        refused = self.wizard._refused_columns()
        if 'analytic' in columns and 'analytic' in refused:
            self.problem(heading_row, 'analytic', self.headings['analytic'], _(
                "Analytic accounting is not enabled for you; remove the Analytic column."))
            columns.pop('analytic')
        if 'account' in columns and 'account' in refused:
            self.problem(heading_row, 'account', self.headings['account'], _(
                "Only users with accounting access can choose the expense account; remove the Account column."))
            columns.pop('account')
        self.usable_columns = set(columns)
        return columns

    # -- lookups ------------------------------------------------------------

    def _distinct(self, records, key, transform=sheet.cell_text):
        return {transform(values[key]) for _number, values in records if sheet.cell_text(values.get(key))}

    def _load_categories(self, records):
        values = self._distinct(records, 'category')
        Product = self.env['product.product'].with_company(self.company)
        products = Product.search(
            Domain('can_be_expensed', '=', True)
            & Domain(Product._check_company_domain(self.company))
            & (Domain('default_code', 'in', list(values)) | Domain('name', 'in', list(values)))
        ) if values else Product
        by_code, by_name = defaultdict(lambda: Product), defaultdict(lambda: Product)
        for product in products:
            if product.default_code:
                by_code[product.default_code.strip()] |= product
            by_name[product.name] |= product
        return by_code, by_name

    def _load_employees(self, records):
        values = self._distinct(records, 'employee')
        Public = self.env['hr.employee.public']
        emails = {value.casefold() for value in values if '@' in value}
        names = {value for value in values if '@' not in value}
        by_email, by_name = defaultdict(lambda: Public), defaultdict(lambda: Public)
        if not values:
            return by_email, by_name
        domain = Domain.OR(
            [Domain('name', 'in', list(names))] + [Domain('work_email', '=ilike', email) for email in emails]
        ) if names or emails else Domain.FALSE
        for employee in Public.search(Domain('company_id', '=', self.company.id) & domain):
            if employee.work_email:
                by_email[employee.work_email.strip().casefold()] |= employee
            by_name[employee.name] |= employee
        return by_email, by_name

    def _allowed_employee_ids(self, candidate_ids):
        """Which of these employees core lets the current user record expenses for.

        Mirrors core's expense record rules for creation. Expense approvers and
        accountants may claim for anyone of the company. Others: themselves,
        the employees whose expense approver they are and, for team approvers,
        their department and reporting line. Core enforces the same rules again
        when the expenses are created, as this user.
        """
        if not candidate_ids:
            return set()
        user = self.user
        if user.has_group('hr_expense.group_hr_expense_user') or user.has_group('account.group_account_user'):
            return set(candidate_ids)
        scope = Domain('user_id', '=', user.id) | Domain('expense_manager_id', '=', user.id)
        if user.has_group('hr_expense.group_hr_expense_team_approver'):
            scope |= Domain('department_id.manager_id.user_id', '=', user.id)
            if user.employee_ids:
                scope |= Domain('id', 'child_of', user.employee_ids.ids)
        # sudo: the expense approver, department manager and reporting line are
        # HR-only fields. The search is limited to employees the user already
        # found through the public employee directory and returns their ids
        # only, so nothing is disclosed beyond a yes/no per row.
        return set(self.env['hr.employee'].sudo().search(
            Domain('id', 'in', list(candidate_ids)) & scope).ids)

    def _load_simple(self, Model, records, key, field_names, extra_domain=None):
        values = self._distinct(records, key)
        result = defaultdict(lambda: Model)
        if not values:
            return result
        domain = Domain.OR([Domain(field_name, 'in', list(values)) for field_name in field_names])
        if extra_domain:
            domain &= Domain(extra_domain)
        for record in Model.search(domain):
            for field_name in field_names:
                if record[field_name]:
                    result[str(record[field_name]).strip()] |= record
        return result

    # -- rows ---------------------------------------------------------------

    def _check_rows(self, records):
        wizard = self.wizard
        company = self.company
        company_currency = company.currency_id
        cat_by_code, cat_by_name = self._load_categories(records)
        emp_by_email, emp_by_name = self._load_employees(records)
        currencies = self._load_simple(self.env['res.currency'], [
            (number, {**values, 'currency': sheet.cell_text(values.get('currency')).upper()})
            for number, values in records], 'currency', ['name'])
        vendors = self._load_simple(
            self.env['res.partner'], records, 'vendor', ['name'],
            self.env['res.partner']._check_company_domain(company))
        # None: the column is absent or refused at heading level (already reported).
        analytics = accounts = None
        if 'analytic' in self.usable_columns:
            Analytic = self.env['account.analytic.account']
            analytics = self._load_simple(
                Analytic, records, 'analytic', ['name', 'code'], Analytic._check_company_domain(company))
        if 'account' in self.usable_columns:
            # Account codes are company-dependent: search with the import's company.
            accounts = self._load_simple(
                self.env['account.account'].with_company(company), records, 'account', ['code'],
                Domain('company_ids', 'parent_of', company.id)
                & Domain('account_type', 'not in', EXCLUDED_ACCOUNT_TYPES))

        own_employee = self.user.with_company(company).employee_id
        payment_modes = self._payment_mode_words()
        day_first = wizard.date_order == 'day_first'

        rows = [
            self._check_row(
                number, values, company_currency, own_employee, day_first, payment_modes,
                cat_by_code, cat_by_name, emp_by_email, emp_by_name, currencies, vendors,
                analytics, accounts)
            for number, values in records
        ]
        # Rights are checked for every row whose employee was found, even when
        # the row has other problems, so the list is complete in one pass.
        with_employee = [row for row in rows if row['values']['employee_id']]
        allowed = self._allowed_employee_ids({row['values']['employee_id'] for row in with_employee})
        for row in with_employee:
            if row['values']['employee_id'] not in allowed:
                self.problem(row['row'], 'employee', row['employee_label'], _(
                    "You may not record expenses for %(employee)s. You can import for yourself, for "
                    "employees whose expense approver you are and, as a team approver, for your team.",
                    employee=row['employee_label']))
        self._check_duplicates([row for row in rows if row['row'] not in self.bad_rows])
        return rows

    def _payment_mode_words(self):
        words = {
            'employee': 'own_account', 'ownaccount': 'own_account', 'employeetoreimburse': 'own_account',
            'company': 'company_account', 'companyaccount': 'company_account',
        }
        selection = self.env['hr.expense']._fields['payment_mode']._description_selection(self.env)
        for value, label in selection:
            words[sheet.heading_key(label)] = value
            words[sheet.heading_key(value)] = value
        return words

    def _check_row(self, number, values, company_currency, own_employee, day_first, payment_modes,
                   cat_by_code, cat_by_name, emp_by_email, emp_by_name, currencies, vendors,
                   analytics, accounts):
        text = {key: sheet.cell_text(value) for key, value in values.items()}
        vals = {'company_id': self.company.id}

        # Date
        expense_date = False
        if not text['date']:
            self.problem(number, 'date', '', _("A date is required."))
        else:
            try:
                expense_date = sheet.parse_date(values['date'], day_first=day_first)
            except (ValueError, OverflowError):
                self.problem(number, 'date', values['date'], _(
                    "Not a date. Use a date cell, 2026-10-14, or %(example)s.",
                    example='14/10/2026' if day_first else '10/14/2026'))
            else:
                if expense_date > self.today:
                    self.problem(number, 'date', values['date'], _("The date is in the future."))
                vals['date'] = expense_date

        # Description
        if not text['description']:
            self.problem(number, 'description', '', _("A description is required."))
        else:
            vals['name'] = text['description']

        # Category
        product = self.env['product.product']
        if not text['category']:
            self.problem(number, 'category', '', _("A category is required."))
        else:
            product = cat_by_code.get(text['category']) or cat_by_name.get(text['category']) or product
            if not product:
                self.problem(number, 'category', text['category'], _(
                    "No expense category with this reference or name in %(company)s.",
                    company=self.company.name))
            elif len(product) > 1:
                self.problem(number, 'category', text['category'], _(
                    "Several expense categories match; use the reference from the template."))
                product = product[:1].browse()
            else:
                vals['product_id'] = product.id
        fixed_cost = bool(product) and not company_currency.is_zero(product.standard_price)

        # Quantity
        quantity = 1.0
        if text.get('quantity'):
            quantity = self._number(number, 'quantity', values['quantity'])
            if quantity is not None and quantity <= 0:
                self.problem(number, 'quantity', values['quantity'], _("The quantity must be more than zero."))
            quantity = quantity or 1.0
        vals['quantity'] = quantity

        # Currency
        currency = company_currency
        if text.get('currency'):
            currency = currencies.get(text['currency'].upper())
            if not currency:
                self.problem(number, 'currency', text['currency'], _("No active currency with this code."))
                currency = company_currency
        if fixed_cost and currency != company_currency:
            self.problem(number, 'currency', text['currency'], _(
                "This category has a fixed cost, which is always in %(currency)s.",
                currency=company_currency.name))

        # Amount
        amount = None
        if text.get('amount'):
            amount = self._number(number, 'amount', values['amount'])
            if fixed_cost:
                self.problem(number, 'amount', values['amount'], _(
                    "This category has a fixed cost; leave Amount empty and use Quantity."))
            elif amount is not None and amount <= 0:
                self.problem(number, 'amount', values['amount'], _("The amount must be more than zero."))
        elif product and not fixed_cost:
            self.problem(number, 'amount', '', _("An amount (total including taxes) is required."))
        if not fixed_cost and amount:
            vals['total_amount_currency'] = currency.round(amount)
            vals['currency_id'] = currency.id

        # Employee
        employee_label = text.get('employee') or own_employee.name or ''
        employee_id = False
        if text.get('employee'):
            value = text['employee']
            matches = emp_by_email.get(value.casefold()) if '@' in value else emp_by_name.get(value)
            if not matches:
                self.problem(number, 'employee', value, _(
                    "No employee of %(company)s with this work email or name.", company=self.company.name))
            elif len(matches) > 1:
                self.problem(number, 'employee', value, _(
                    "Several employees have this name; use their work email."))
            else:
                employee_id = matches.id
                employee_label = matches.name
        elif own_employee:
            employee_id = own_employee.id
        else:
            self.problem(number, 'employee', '', _(
                "You have no employee record in this company, so the employee must be filled in."))
        vals['employee_id'] = employee_id

        # Paid by
        payment_mode = 'own_account'
        if text.get('paid_by'):
            payment_mode = payment_modes.get(sheet.heading_key(text['paid_by']))
            if not payment_mode:
                self.problem(number, 'paid_by', text['paid_by'], _("Use Employee or Company."))
                payment_mode = 'own_account'
        vals['payment_mode'] = payment_mode

        # Vendor
        if text.get('vendor'):
            if payment_mode != 'company_account':
                self.problem(number, 'vendor', text['vendor'], _(
                    "A vendor can only be given for an expense paid by the company."))
            else:
                partner = vendors.get(text['vendor'])
                if not partner:
                    self.problem(number, 'vendor', text['vendor'], _("No contact with exactly this name."))
                elif len(partner) > 1:
                    self.problem(number, 'vendor', text['vendor'], _("Several contacts have this name."))
                else:
                    vals['vendor_id'] = partner.id

        # Analytic
        if text.get('analytic') and analytics is not None:
            account = analytics.get(text['analytic'])
            if not account:
                self.problem(number, 'analytic', text['analytic'], _("No analytic account with this name or code."))
            elif len(account) > 1:
                self.problem(number, 'analytic', text['analytic'], _("Several analytic accounts match."))
            else:
                vals['analytic_distribution'] = {str(account.id): 100.0}

        # Account
        if text.get('account') and accounts is not None:
            account = accounts.get(text['account'])
            if not account:
                self.problem(number, 'account', text['account'], _(
                    "No expense account with this code in %(company)s.", company=self.company.name))
            elif len(account) > 1:
                self.problem(number, 'account', text['account'], _("Several accounts have this code."))
            else:
                vals['account_id'] = account.id

        if text.get('notes'):
            vals['description'] = text['notes']

        return {
            'row': number,
            'values': vals,
            'group': text.get('group') or '',
            'employee_label': employee_label,
            'currency': currency,
            'amount': amount,
            'fixed_cost': fixed_cost,
        }

    def _number(self, number, key, value):
        try:
            return sheet.parse_number(value, self.decimal_point, self.thousands_sep)
        except sheet.AmbiguousNumber:
            self.problem(number, key, value, _(
                "Ambiguous number: write 1250.00 or 1.25 without a thousands separator."))
        except ValueError:
            self.problem(number, key, value, _("Not a number."))
        return None

    def _duplicate_key(self, row):
        vals = row['values']
        measure = ('quantity', vals['quantity']) if row['fixed_cost'] else ('amount', vals.get('total_amount_currency'))
        return (vals['employee_id'], vals.get('date'), vals.get('product_id'), measure)

    def _check_duplicates(self, prepared):
        seen = {}
        for row in prepared:
            key = self._duplicate_key(row)
            if key in seen:
                self.problem(row['row'], '', '', _(
                    "Same employee, date, category and amount as row %(row)s.", row=seen[key]))
            else:
                seen[key] = row['row']
        if self.wizard.allow_duplicates or not prepared:
            return
        # Existing expenses, searched with the user's own rights: an expense the
        # user cannot see is not reported (core warns its approver anyway).
        existing = self.env['hr.expense'].search([
            ('employee_id', 'in', list({row['values']['employee_id'] for row in prepared})),
            ('date', 'in', list({row['values']['date'] for row in prepared})),
            ('product_id', 'in', list({row['values']['product_id'] for row in prepared})),
            ('state', '!=', 'refused'),
            ('company_id', '=', self.company.id),
        ])
        index = defaultdict(list)
        for expense in existing:
            index[(expense.employee_id.id, expense.date, expense.product_id.id)].append(expense)
        for row in prepared:
            vals = row['values']
            for expense in index.get((vals['employee_id'], vals['date'], vals['product_id']), []):
                same = (expense.quantity == vals['quantity']) if row['fixed_cost'] else (
                    expense.currency_id.id == vals['currency_id']
                    and expense.currency_id.compare_amounts(expense.total_amount_currency,
                                                            vals['total_amount_currency']) == 0)
                if same:
                    self.problem(row['row'], '', '', _(
                        "Looks like an existing expense: %(name)s of %(date)s. Tick 'Allow Likely "
                        "Duplicates' if it is really a second expense.",
                        name=expense.name, date=fields.Date.to_string(expense.date)))
                    break
        self._check_same_file()

    def _check_same_file(self):
        checksum = hashlib.sha256(base64.b64decode(self.wizard.data_file)).hexdigest()
        domain = [('file_checksum', '=', checksum), ('company_id', '=', self.company.id)]
        visible = self.env['hr.expense.import.batch'].search(domain, limit=1)
        if visible:
            self.problem(False, '', self.wizard.file_name, _(
                "This file was already imported as %(batch)s on %(date)s. Tick 'Allow Likely "
                "Duplicates' to import it again.",
                batch=visible.name, date=fields.Date.to_string(visible.imported_on.date())))
        # sudo: yes/no only. Another user's batch is never named or opened.
        elif self.env['hr.expense.import.batch'].sudo().search_count(domain, limit=1):
            self.problem(False, '', self.wizard.file_name, _(
                "This file was already imported in this company by someone else. Tick 'Allow "
                "Likely Duplicates' to import it again."))

    # -- summary ----------------------------------------------------------

    def summary_html(self, rows):
        per_currency = defaultdict(float)
        fixed = 0
        for row in rows:
            if row['fixed_cost']:
                fixed += 1
            else:
                per_currency[row['currency']] += row['amount'] or 0.0
        batches = {row['group'] for row in rows}
        employees = {row['values']['employee_id'] for row in rows}
        totals = ", ".join(
            formatLang(self.env, amount, currency_obj=currency)
            for currency, amount in sorted(per_currency.items(), key=lambda item: item[0].name))
        items = [
            _("%(count)s expenses for %(employees)s employees, in %(batches)s batch(es).",
              count=len(rows), employees=len(employees), batches=len(batches)),
        ]
        if totals:
            items.append(_("Amounts: %(totals)s.", totals=totals))
        if fixed:
            items.append(_("%(count)s fixed-cost lines, priced by their category.", count=fixed))
        if self.wizard.submit_after_import:
            items.append(_("They will be submitted for approval."))
        return Markup('<p class="mb-1"><strong>%s</strong></p><ul class="mb-0">%s</ul>') % (
            _("No problems found."),
            Markup('').join(Markup('<li>%s</li>') % escape(item) for item in items),
        )
