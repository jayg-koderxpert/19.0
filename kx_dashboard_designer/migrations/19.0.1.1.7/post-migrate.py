"""1.1.7: "Compact blocks" now means gravity to the top-left and is on by
default; existing dashboards get it too. Only the option changes - the saved
cells stay as they were until somebody saves the layout, and switching the
option off shows them exactly as before."""


def migrate(cr, version):
    cr.execute("UPDATE dashboard_board SET layout_compact = TRUE "
               "WHERE layout_compact IS NOT TRUE")
