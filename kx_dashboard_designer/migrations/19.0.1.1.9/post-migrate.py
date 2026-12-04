from odoo import SUPERUSER_ID, api

from odoo.addons.kx_dashboard_designer.models.dashboard_board import GRID_COLUMNS


def migrate(cr, version):
    """Charts and lists saved smaller than their kind can show - a KPI turned
    into a bar chart before 1.1.9 kept the KPI's 3 x 4 - get their kind's
    default size, where they are; what they then cover moves down."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    Widget = env['dashboard.widget']
    cells = {}
    for widget in Widget.search([('board_id', '!=', False)]):
        min_width, min_height = Widget._min_size(widget.kind)
        if widget.width >= min_width and widget.height >= min_height:
            continue
        width, height = Widget._default_size(widget.kind)
        width = min(GRID_COLUMNS, width)
        cells[widget.id] = {
            'column': max(0, min(widget.column, GRID_COLUMNS - width)),
            'row': widget.row,
            'width': width,
            'height': height,
        }
    if cells:
        Widget._apply_cells(cells)
