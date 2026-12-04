{
    'name': 'Dashboard Designer',
    'version': '19.0.1.1.18',
    'category': 'Productivity',
    'summary': 'Build dashboards from your own data - tiles, KPIs, lists and '
               'nine charts, on a grid, shared with exactly who needs them',
    # Flush-left: Odoo renders this through docutils, which reads leading
    # indentation as a block quote and warns on every module load.
    'description': '''
Assemble a dashboard from your own records and give it its own menu.

A widget names a model, a filter, something to measure and something to group
by, and comes out as a tile, a KPI, a short list or one of nine charts. Drag it
where you want it. Set a period once on the dashboard and every widget that has
a date follows it.

**Every figure is read as the person looking at it.** Widgets are ordinary
aggregate queries through Odoo's own ORM, so record rules, access rights and
multi-company filtering apply exactly as they do on the model's own screens. A
widget over a model somebody cannot access says so instead of showing them a
number.

**No charting library is bundled.** Odoo 19 already ships Chart.js and declares
it as an asset bundle; this module includes that bundle. Nothing here carries a
third-party licence, and there is no vendored library to re-test on the next
Odoo release.

**Designing is separate from reading, and each dashboard has an owner.**
Designers build dashboards and change the ones they own or edit; dashboard
administrators can change all of them. Who may open a dashboard - named people,
groups, or everyone in the company - is enforced by record rules, so a
dashboard's definition is hidden from everybody outside its audience. Showing a
dashboard in a menu is a separate, deliberate step. Nothing in this module
widens any of Odoo's own access rules.

Readers switch between the dashboards shared with them, pick any period -
including two dates of their own - and click one bar or slice to open exactly
the records behind it. Designers add and edit widgets from the dashboard itself,
with a live preview read as them, arrange the grid with Save and Discard, set KPI
targets, decimals and the company currency, and import definitions after a
preview of what will be created. On a phone the dashboard is one column.

Filters work the way readers expect. Designers offer named filters - grouped,
so Belgium or France reads as OR, and on by default where it makes sense - and
expose fields readers may filter on themselves, mapped onto every model the
dashboard reads. Readers add conditions on those fields without ever typing a
domain, save them as their own filters, and see on each widget whether a
filter applied to it. Charts drill down up to four levels - year, quarter,
month, day; or stage, then salesperson - with a breadcrumb back up, and the
last level opens the records, in a window action of the designer's choosing
if they like.

Also: dashboard definitions export and import as JSON, a widget can open the
records behind it, and its data exports to XLSX or CSV at the level on screen. One slow or broken widget is
isolated in its own savepoint and time limit and never takes the others with
it. Everything a dashboard creates is removed when the dashboard is deleted,
and when the module is uninstalled.
''',
    'author': 'KoderXpert Technologies Private Limited',
    'maintainer': 'KoderXpert Technologies Private Limited',
    'company': 'KoderXpert Technologies Private Limited',
    'website': 'https://www.koderxpert.com',
    'license': 'OPL-1',
    'depends': [
        'base',
        'web',
        # Alerts and scheduled reports (1.1.15) notify and email through Odoo's
        # own mail: the person's inbox or email preference, the outgoing queue.
        'mail',
    ],
    'data': [
        'security/dashboard_groups.xml',
        'security/ir.model.access.csv',
        'security/dashboard_rules.xml',
        'security/dashboard_rules_v2.xml',
        'security/dashboard_alert_rules.xml',
        'views/dashboard_menus.xml',
        'views/dashboard_widget_views.xml',
        'views/dashboard_board_views.xml',
        'views/dashboard_model_policy_views.xml',
        'views/dashboard_import_views.xml',
        'views/dashboard_alert_views.xml',
        'data/dashboard_menu_sync.xml',
        'data/dashboard_cron.xml',
    ],
    'demo': [
        'demo/dashboard_demo.xml',
    ],
    'assets': {
        'web.assets_backend': [
            # Chart.js and its date adapter, as Odoo ships them. Declared here
            # rather than vendored: see docs/spec.md 6.1.
            ('include', 'web.chartjs_lib'),
            'kx_dashboard_designer/static/src/**/*.scss',
            'kx_dashboard_designer/static/src/**/*.js',
            'kx_dashboard_designer/static/src/**/*.xml',
        ],
        'web.assets_tests': [
            'kx_dashboard_designer/static/tests/tours/**/*.js',
        ],
        'web.assets_unit_tests': [
            'kx_dashboard_designer/static/tests/**/*.test.js',
        ],
    },
    'images': [
        'static/description/banner.gif',
        'static/description/icon.png',
    ],
    'uninstall_hook': 'uninstall_hook',
    'installable': True,
    'application': True,
    'auto_install': False,
}
