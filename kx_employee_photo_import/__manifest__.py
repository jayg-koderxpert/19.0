{
    'name': 'Employee Photo Import',
    'version': '19.0.1.0.0',
    'category': 'Human Resources/Employees',
    'summary': 'Put photos on existing employees in bulk from a ZIP or a spreadsheet, '
               'matched by badge ID, identification number, work email or name, '
               'with a preview before anything is written and a one-click undo',
    'description': """
Employee Photo Import
=====================

Badge-photo day, a move to Odoo, a photographer's folder of 400 pictures:
this module puts the photos on the right employees in one run.

* Upload a ZIP whose photos are named after the employee key
  (041000123.jpg, Ana Lopez.png), or a spreadsheet that lists the key and
  the photo file inside the ZIP.
* Match employees by Badge ID, Identification No, Work Email or Employee
  Name. A photo is only used when exactly one employee matches.
* Check first: one line per photo with a thumbnail, the matched employee
  and a plain-language status. Nothing is written until you click Apply.
* Only employees without a photo (the default) leaves chosen photos alone;
  Odoo's generated initials avatar counts as no photo.
* Every run is kept: who checked and applied it, a log note on each
  employee, and Restore Previous Photos to undo the run.
* Photos are verified from their content: JPEG, PNG and WebP only, size
  and resolution limits, SVG refused, ZIP bombs refused.
* Optional, off by default, for HR administrators only: photos from
  https web addresses (public hosts only, redirects re-checked, optional
  host allow-list) and from a photo drop folder that only the server
  operator can define in the server configuration file.
""",
    'author': 'KoderXpert Technologies Private Limited',
    'maintainer': 'KoderXpert Technologies Private Limited',
    'company': 'KoderXpert Technologies Private Limited',
    'website': 'https://www.koderxpert.com',
    'license': 'OPL-1',
    'price': 42.45,
    'currency': 'USD',
    'depends': ['hr'],
    'external_dependencies': {'python': ['openpyxl', 'xlrd', 'xlsxwriter']},
    'data': [
        'security/ir.model.access.csv',
        'security/photo_import_security.xml',
        'data/ir_sequence_data.xml',
        'views/hr_employee_photo_import_line_views.xml',
        'views/hr_employee_photo_import_views.xml',
        'views/hr_employee_views.xml',
        'views/res_config_settings_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_tests': [
            'kx_employee_photo_import/static/tests/tours/*.js',
        ],
    },
    'images': ['static/description/banner.gif', 'static/description/icon.png'],
    'installable': True,
    'application': False,
    'auto_install': False,
}
