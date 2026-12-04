from odoo import fields, models

LINE_STATUSES = [
    ('ready', 'Ready'),
    ('no_match', 'No Match'),
    ('several', 'Several Matches'),
    ('duplicate', 'Duplicate'),
    ('has_photo', 'Has a Photo'),
    ('invalid', 'Invalid Photo'),
    ('applied', 'Applied'),
    ('restored', 'Restored'),
]


class HrEmployeePhotoImportLine(models.Model):
    _name = 'hr.employee.photo.import.line'
    _description = 'Employee Photo Import Line'
    _order = 'import_id, sequence, id'
    _rec_name = 'source_ref'

    import_id = fields.Many2one('hr.employee.photo.import', string='Photo Import', required=True,
                                ondelete='cascade', index=True, readonly=True)
    sequence = fields.Integer(readonly=True)
    preview = fields.Image(string='Preview', max_width=256, max_height=256, readonly=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', readonly=True, ondelete='set null')
    status = fields.Selection(LINE_STATUSES, string='Status', required=True, default='ready', readonly=True)
    message = fields.Char(string='Message', readonly=True)
    key_value = fields.Char(string='Key', readonly=True,
                            help="The employee detail read from the file name or from column 1.")
    source_ref = fields.Char(string='From', readonly=True,
                             help="File name inside the ZIP, web address or server folder file name.")
    row_number = fields.Integer(string='Row', readonly=True, help="Spreadsheet row (0 for a ZIP alone).")

    # The validated photo waits here between Check and Apply, then is dropped.
    photo = fields.Image(string='New Photo', max_width=1920, max_height=1920, readonly=True)
    # What the employee had before Apply, for Restore.
    previous_photo = fields.Binary(string='Previous Photo', attachment=True, readonly=True)
    had_previous_photo = fields.Boolean(string='Had a Photo Before', readonly=True)
    applied_checksum = fields.Char(readonly=True)

    company_id = fields.Many2one(related='import_id.company_id', store=True)
    import_state = fields.Selection(related='import_id.state', string='Import Status')
