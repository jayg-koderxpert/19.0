from . import controllers
from . import models


def uninstall_hook(env):
    """Take the generated menus, client actions and menu groups with us.

    A menu pointing at an action that no longer exists breaks the menu tree for
    every user in the database, so this is not tidiness - it is the difference
    between a module that can be removed and one that cannot.
    """
    env['dashboard.board'].sudo().with_context(active_test=False).search(
        [])._drop_menu()
