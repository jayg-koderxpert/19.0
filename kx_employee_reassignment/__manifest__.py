{
    'name': 'Employee Transfers',
    'version': '19.0.1.0.0',
    'category': 'Human Resources/Employees',
    'summary': 'Approved, effective-dated employee transfers: internal moves as dated '
               'versions, company and branch transfers that keep both histories.',
    'description': """
Employee Transfers
==================

Every change of an employee's post becomes a document that HR requests, an HR
Administrator approves, and the system carries out on the effective date.

* Moves inside a company (department, job, manager, work address, location,
  working hours, contract terms) become a new dated version of the employee.
* Moves to another company or branch close the old employee the day before with
  a "Transfer" departure and open a new employee in the destination company,
  carrying the person's private data, photo, tags, bank accounts, user, badge
  and PIN. Past versions stay with the company they happened in.
* Future-dated transfers are carried out by a daily scheduled action.
""",
    'author': 'KoderXpert Technologies Private Limited',
    'maintainer': 'KoderXpert Technologies Private Limited',
    'company': 'KoderXpert Technologies Private Limited',
    'website': 'https://www.koderxpert.com',
    'license': 'OPL-1',
    'depends': ['hr'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/hr_departure_reason_data.xml',
        'data/ir_cron_data.xml',
        'wizard/transfer_refusal_wizard_views.xml',
        'views/employee_transfer_views.xml',
        'views/hr_employee_views.xml',
        'views/menus.xml',
        'report/transfer_letter_report.xml',
    ],
    'assets': {
        'web.assets_tests': [
            'kx_employee_reassignment/static/tests/tours/*.js',
        ],
    },
    'images': ['static/description/banner.gif', 'static/description/icon.png'],
    'installable': True,
    'application': False,
}
