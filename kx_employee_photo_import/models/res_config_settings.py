from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..utils import photo_folder
from .hr_employee_photo_import import (
    DEFAULT_MAX_PHOTO_MB,
    DEFAULT_MAX_WEB,
    MAX_PHOTO_MB_RANGE,
    MAX_WEB_RANGE,
    PARAM_ALLOW_WEB,
    PARAM_ALLOWED_HOSTS,
    PARAM_MAX_PHOTO_MB,
    PARAM_MAX_WEB,
)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    employee_photo_allow_web = fields.Boolean(
        string='Photos from Web Addresses', config_parameter=PARAM_ALLOW_WEB,
        help="Let HR administrators import photos from https web addresses listed in a spreadsheet.")
    employee_photo_allowed_hosts = fields.Char(
        string='Allowed Web Hosts', config_parameter=PARAM_ALLOWED_HOSTS,
        help="Comma-separated host names, e.g. photos.example.com, cdn.example.net. "
             "Their sub-domains are allowed too. Empty: any public host.")
    employee_photo_max_mb = fields.Integer(
        string='Maximum Photo Size (MB)', config_parameter=PARAM_MAX_PHOTO_MB, default=DEFAULT_MAX_PHOTO_MB)
    employee_photo_max_web = fields.Integer(
        string='Web Addresses per Import', config_parameter=PARAM_MAX_WEB, default=DEFAULT_MAX_WEB)
    employee_photo_folder = fields.Char(string='Server Photo Folder', compute='_compute_employee_photo_folder')

    @api.depends_context('uid')
    def _compute_employee_photo_folder(self):
        folder = photo_folder.configured_folder()
        for settings in self:
            if not folder:
                settings.employee_photo_folder = self.env._("Not set")
            elif photo_folder.folder_is_available(folder):
                settings.employee_photo_folder = folder
            else:
                settings.employee_photo_folder = self.env._("%(folder)s (not found on the server)", folder=folder)

    @api.constrains('employee_photo_max_mb', 'employee_photo_max_web')
    def _check_employee_photo_limits(self):
        for settings in self:
            low, high = MAX_PHOTO_MB_RANGE
            if not low <= settings.employee_photo_max_mb <= high:
                raise ValidationError(self.env._(
                    "The maximum photo size must be between %(low)s and %(high)s MB.", low=low, high=high))
            low, high = MAX_WEB_RANGE
            if not low <= settings.employee_photo_max_web <= high:
                raise ValidationError(self.env._(
                    "The number of web addresses per import must be between %(low)s and %(high)s.",
                    low=low, high=high))
