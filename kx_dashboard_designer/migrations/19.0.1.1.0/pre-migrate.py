"""19.0.1.0.0 -> 19.0.1.1.0, before the new schema is applied.

M1 (spec section 6.2): every dashboard gets an owner *before* the ORM adds the
required ``user_id`` column, so the NOT NULL constraint can be set on a full
column. The owner is the user who created the dashboard when that user is
still an active internal user; otherwise the active Settings administrator
(``base.user_admin`` when active, else the first active member of
``base.group_system`` who is not the superuser).
"""

import logging

_logger = logging.getLogger(__name__)


def _fallback_owner(cr):
    cr.execute("""
        SELECT u.id
          FROM res_users u
          JOIN ir_model_data d
            ON d.model = 'res.users' AND d.res_id = u.id
           AND d.module = 'base' AND d.name = 'user_admin'
         WHERE u.active
    """)
    row = cr.fetchone()
    if row:
        return row[0]
    cr.execute("""
        SELECT u.id
          FROM res_users u
          JOIN res_groups_users_rel r ON r.uid = u.id
          JOIN ir_model_data d
            ON d.model = 'res.groups' AND d.res_id = r.gid
           AND d.module = 'base' AND d.name = 'group_system'
         WHERE u.active AND u.id != 1
         ORDER BY u.id
         LIMIT 1
    """)
    row = cr.fetchone()
    return row and row[0]


def migrate(cr, version):
    if not version:
        return
    cr.execute("""
        SELECT 1 FROM information_schema.columns
         WHERE table_name = 'dashboard_board' AND column_name = 'user_id'
    """)
    if not cr.fetchone():
        cr.execute("ALTER TABLE dashboard_board ADD COLUMN user_id int4")

    cr.execute("""
        UPDATE dashboard_board b
           SET user_id = b.create_uid
          FROM res_users u
         WHERE u.id = b.create_uid
           AND u.active
           AND NOT COALESCE(u.share, FALSE)
           AND b.user_id IS NULL
    """)
    from_creator = cr.rowcount

    cr.execute("SELECT count(*) FROM dashboard_board WHERE user_id IS NULL")
    missing = cr.fetchone()[0]
    if missing:
        owner = _fallback_owner(cr)
        if not owner:
            raise RuntimeError(
                "kx_dashboard_designer 1.1.0 needs an owner for %s dashboards "
                "and found no active administrator to give them to." % missing)
        cr.execute("UPDATE dashboard_board SET user_id = %s WHERE user_id IS NULL",
                   [owner])
        _logger.info("kx_dashboard_designer: %s dashboards owned by their "
                     "creator, %s given to administrator user %s",
                     from_creator, missing, owner)
    else:
        _logger.info("kx_dashboard_designer: %s dashboards owned by their creator",
                     from_creator)
