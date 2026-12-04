import base64
import binascii

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .dashboard_board import IMPORT_MAX_BYTES


class DashboardImportWizard(models.TransientModel):
    """Import dashboard definitions from a JSON file, after a preview.

    Two steps, both on the server's one importer
    (``dashboard.board.import_definitions``): a dry run that builds everything
    and rolls it back, so the preview says exactly what will be created and
    what will be skipped and why; then the real import, in one transaction.
    The preview is plain text - names from the file are never markup.
    """

    _name = 'dashboard.import.wizard'
    _description = 'Import Dashboards'

    file = fields.Binary(string='Dashboard File', attachment=False,
                         help="A .json file exported from Business Dashboards.")
    filename = fields.Char()
    state = fields.Selection(
        [('upload', 'Choose a file'), ('preview', 'Preview'), ('done', 'Done')],
        default='upload', required=True)
    preview = fields.Text(readonly=True)
    can_import = fields.Boolean(readonly=True)
    board_ids = fields.Many2many('dashboard.board', string='Created Dashboards',
                                 readonly=True)

    @api.model
    def default_get(self, fields_list):
        self.env['dashboard.board']._check_may_design()
        return super().default_get(fields_list)

    def _payload(self):
        self.ensure_one()
        if not self.file:
            raise UserError(_("Choose a dashboard file first."))
        try:
            raw = base64.b64decode(self.file, validate=False)
        except (binascii.Error, ValueError) as error:
            raise UserError(_("That file could not be read.")) from error
        if len(raw) > IMPORT_MAX_BYTES:
            raise UserError(_(
                "That file is %(size)s MB. Dashboard files are limited to 5 MB.",
                size=round(len(raw) / 1024 / 1024, 1)))
        return raw

    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'views': [[False, 'form']],
            'view_mode': 'form',
            'target': 'new',
            'name': _("Import Dashboards"),
        }

    @staticmethod
    def _text(report, heading):
        lines = [heading, ''] + [str(line) for line in report['lines']]
        return '\n'.join(lines)

    def action_preview(self):
        """The dry run: build everything, report, keep nothing."""
        self.ensure_one()
        report = self.env['dashboard.board'].import_definitions(
            self._payload(), dry_run=True)
        heading = _("Nothing has been created yet. Import will create:") \
            if report['dashboards'] else _("Nothing in this file can be imported.")
        self.write({'state': 'preview', 'preview': self._text(report, heading),
                    'can_import': bool(report['dashboards'])})
        return self._reopen()

    def action_import(self):
        """The import itself, all of it or none of it."""
        self.ensure_one()
        report = self.env['dashboard.board'].import_definitions(self._payload())
        self.write({
            'state': 'done',
            'board_ids': [fields.Command.set(report['board_ids'])],
            'preview': self._text(report, _(
                "Created, owned by you and visible only to you until you "
                "share them:")),
            'can_import': False,
        })
        return self._reopen()

    def action_back(self):
        self.ensure_one()
        self.write({'state': 'upload', 'preview': False, 'can_import': False})
        return self._reopen()

    def action_open_dashboards(self):
        self.ensure_one()
        boards = self.board_ids
        if len(boards) == 1:
            return boards.action_open()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Imported Dashboards"),
            'res_model': 'dashboard.board',
            'domain': [('id', 'in', boards.ids)],
            'views': [[False, 'list'], [False, 'form']],
            'view_mode': 'list,form',
            'target': 'current',
        }
