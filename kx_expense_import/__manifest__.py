{
    'name': 'Expense Import from Spreadsheets',
    'version': '19.0.1.0.0',
    'category': 'Human Resources/Expenses',
    'summary': 'Turn a spreadsheet of expenses into draft or submitted expenses, '
               'with every problem in the file listed at once and each import '
               'kept together as a batch you can submit or undo',
    'description': """
Expense Import from Spreadsheets
================================

A trade-fair team, a card statement, a month of mileage: one spreadsheet,
many expenses. This module reads it into Odoo Expenses in one pass.

* Reads .xlsx, .xls and .csv; columns are found by their heading, in any order.
* A ready-made template to download, listing the categories you may use.
* The whole file is checked before anything is created. Every problem is
  listed with its row, column, value and reason; nothing is created while
  one remains. A check-only button validates a file without importing it.
* Expense rules are checked up front: positive totals including taxes,
  fixed-cost categories, currencies, vendors on company-paid lines,
  analytic accounts and expense accounts.
* Employees import their own expenses, approvers import for the people
  they approve, all approvers for anyone: Odoo's own expense rights decide.
* Likely duplicates (inside the file, against existing expenses, or the same
  file imported twice) are refused unless explicitly allowed.
* Each import becomes an import batch: open its expenses, submit them for
  approval, or undo the whole import while everything is still draft.
""",
    'author': 'KoderXpert Technologies Private Limited',
    'maintainer': 'KoderXpert Technologies Private Limited',
    'company': 'KoderXpert Technologies Private Limited',
    'website': 'https://www.koderxpert.com',
    'license': 'OPL-1',
    'price': 12.99,
    'currency': 'USD',
    'depends': ['hr_expense'],
    'external_dependencies': {'python': ['openpyxl', 'xlrd', 'xlsxwriter']},
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'wizard/hr_expense_import_views.xml',
        'views/hr_expense_import_batch_views.xml',
        'views/hr_expense_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_tests': [
            'kx_expense_import/static/tests/tours/*.js',
        ],
    },
    'images': ['static/description/banner.gif', 'static/description/icon.png'],
    'installable': True,
    'application': False,
    'auto_install': False,
}
