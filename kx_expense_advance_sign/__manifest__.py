{
    'name': 'Expense Advance Control & E-Signature',
    'version': '19.0.1.0.0',
    'category': 'Human Resources/Expenses',
    'summary': 'Signed acknowledgements through Odoo Sign, settle-by dates and '
               'reminders, bulk advances, team approvals and a ledger that '
               'clears expenses against the advance',
    'description': """
Expense Advance Control & E-Signature
=====================================

Builds on Expense Advance Requests. Getting the money out is handled there;
this module controls it once it is out.

* The employee signs an acknowledgement of the advance through Odoo Sign,
  pre-filled from the request; payment can be made to wait for the signature,
  and the signed PDF is filed on the advance.
* Every paid advance has a settle-by date. Late ones are chased on a cadence,
  in the employee's and the approver's to-do lists.
* Optionally one open advance per employee, with per-employee exemptions.
* Advance allocations: one document gives advances to a whole team.
* Team approvers decide for their own people, never for themselves, as Odoo
  does for expenses; the right approver gets an activity.
* An expense settled against an advance is cleared against the advance's
  holding account by a reconciled entry, so the employee is not reimbursed
  twice; the unspent balance comes back in cash or through payroll.
""",
    'author': 'KoderXpert Technologies Private Limited',
    'maintainer': 'KoderXpert Technologies Private Limited',
    'company': 'KoderXpert Technologies Private Limited',
    'website': 'https://www.koderxpert.com',
    'license': 'OPL-1',
    'price': 130.0,
    'currency': 'USD',
    'depends': ['kx_expense_advance', 'sign', 'mail'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/mail_activity_type_data.xml',
        'data/ir_cron_data.xml',
        'data/advance_sign_template_data.xml',
        'data/advance_policy_data.xml',
        'wizard/advance_close_wizard_views.xml',
        'views/expense_advance_views.xml',
        'views/advance_allocation_views.xml',
        'views/advance_policy_views.xml',
        'views/hr_employee_views.xml',
        'views/hr_expense_views.xml',
        'views/account_move_views.xml',
        'report/expense_advance_report_templates.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_tests': [
            'kx_expense_advance_sign/static/tests/tours/*.js',
        ],
    },
    'post_init_hook': '_post_init_link_policy',
    'images': ['static/description/banner.gif', 'static/description/icon.png'],
    'installable': True,
    'application': False,
    'auto_install': False,
}
