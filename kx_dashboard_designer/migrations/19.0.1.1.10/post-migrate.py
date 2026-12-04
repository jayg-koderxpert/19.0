def migrate(cr, version):
    """A Split By from before 1.1.10 is a field of the widget's own model: its
    Split By Model is that model, with no path, so the form shows it under the
    new Split By Model field."""
    cr.execute("""
        UPDATE dashboard_widget w
           SET sub_group_model_id = w.model_id
         WHERE w.sub_group_field_id IS NOT NULL
           AND w.sub_group_model_id IS NULL
    """)
