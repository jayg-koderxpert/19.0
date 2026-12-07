{
    'name': 'Equipment Requests and Handover',
    'version': '19.0.1.0.0',
    'category': 'Human Resources/Equipment',
    'summary': 'Employees ask for laptops, accessories and software access; '
               'the manager approves; IT hands items over from the equipment '
               'register or from stock, with a signed handover form.',
    'description': """
Equipment Requests and Handover
===============================

Odoo Maintenance keeps the register of company equipment and who holds it.
This module adds the step in front of it: an employee asks for equipment,
stock items or software access, the reporting manager approves, and IT
fulfils each line from the right source. A register unit is assigned to the
employee through Odoo's own assignment fields, stock items leave the
warehouse on a normal internal transfer, and access lines are marked as
provided. The employee confirms receipt and a handover form can be printed.

A line can replace an item the employee already holds: the old unit goes
back to the pool, a corrective maintenance request is raised when it is
damaged, and it is archived when it was lost. Repair expenses can be logged
from a maintenance request, so repair costs show on the equipment.
""",
    'author': 'KoderXpert Technologies Private Limited',
    'maintainer': 'KoderXpert Technologies Private Limited',
    'company': 'KoderXpert Technologies Private Limited',
    'website': 'https://www.koderxpert.com',
    'license': 'OPL-1',
    'price': 29.0,
    'currency': 'USD',
    'depends': ['hr_maintenance', 'stock', 'hr_expense'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/mail_activity_type_data.xml',
        'wizard/request_refuse_wizard_views.xml',
        'wizard/line_outcome_wizard_views.xml',
        'wizard/unit_assign_wizard_views.xml',
        'views/equipment_request_views.xml',
        'views/equipment_request_line_views.xml',
        'views/equipment_request_policy_views.xml',
        'views/maintenance_views.xml',
        'views/hr_expense_views.xml',
        'views/hr_employee_views.xml',
        'views/stock_picking_views.xml',
        'views/menus.xml',
        'report/handover_report.xml',
    ],
    'assets': {
        'web.assets_tests': [
            'kx_equipment_request/static/tests/tours/*.js',
        ],
    },
    'images': ['static/description/banner.gif', 'static/description/icon.png'],
    'installable': True,
    'application': False,
}
