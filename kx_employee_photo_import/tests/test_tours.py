import base64
from unittest.mock import patch

from odoo.tests import HttpCase, tagged

from ..models import hr_employee_photo_import as run_module
from ..utils.photo_checks import PhotoRejected
from .common import PASSWORD_SUFFIX, PhotoImportWorld, b64, picture, zip_of


@tagged('post_install', '-at_install')
class TestPhotoImportTours(PhotoImportWorld, HttpCase):
    # With several HR apps installed the navbar moves sections into "More"
    # at the default 1366 px.
    browser_size = '1920x1080'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_photo_world()

    def _photo_of(self, employee):
        employee.invalidate_recordset(['image_1920'])
        return base64.b64decode(employee.with_context(bin_size=False).image_1920 or b'')

    def _login(self, user):
        self.authenticate(user.login, user.login + PASSWORD_SUFFIX)

    def test_officer_imports_a_zip_from_the_employee_list(self):
        self.env['ir.attachment'].with_user(self.user_officer).create({
            'name': 'badge_day.zip',
            'raw': zip_of({
                'HLB1001.jpg': picture(color=(30, 90, 160)),
                'HLB1003.jpg': picture(color=(30, 90, 160)),
                'HLB9999.jpg': picture(),
                'notes.txt': b'bring the tripod',
            }),
        })
        self.start_tour('/odoo', 'photo_import_officer_zip', login='photo_officer')
        run = self.env['hr.employee.photo.import'].search([])
        self.assertEqual(run.state, 'applied')
        self.assertEqual(run.user_id, self.user_officer)
        self.assertTrue(self._photo_of(self.emp_ana).startswith(b'\xff\xd8'))

    def test_admin_imports_from_web_addresses_then_restores(self):
        self.env['ir.config_parameter'].set_param(run_module.PARAM_ALLOW_WEB, 'True')
        photo = picture(color=(5, 150, 90))

        def fake_fetch(address, max_bytes, allowed_hosts):
            if 'intranet' in address:
                raise PhotoRejected('address_not_allowed')
            return photo

        with patch.object(run_module, 'fetch_photo', side_effect=fake_fetch):
            self.start_tour('/odoo', 'photo_import_admin_web', login='photo_hradmin')
        run = self.env['hr.employee.photo.import'].search([])
        self.assertEqual(run.state, 'restored')
        self.assertEqual(run.applied_by_id, self.user_hr_admin)
        self.assertFalse(self.emp_ana.with_context(bin_size=False).image_1920, "the restore cleared the photo again")

    def test_system_administrator_enables_web_addresses(self):
        self.start_tour('/odoo/action-hr.hr_config_settings_action', 'photo_import_settings', login='photo_sysadmin')
        params = self.env['ir.config_parameter']
        self.assertEqual(params.get_param(run_module.PARAM_ALLOW_WEB), 'True')
        self.assertEqual(params.get_param(run_module.PARAM_ALLOWED_HOSTS), 'photos.example.com')

    def test_employee_without_hr_rights_has_no_menu(self):
        self.start_tour('/odoo', 'photo_import_no_hr_rights', login='photo_internal')

    def test_uploaded_files_and_photos_cannot_be_downloaded_by_colleagues(self):
        photo = picture(color=(222, 11, 99))
        run = self._zip_run({'HLB1001.jpg': photo, 'HLB1003.jpg': photo}, user=self.user_officer, only_missing=False)
        run.write({'sheet_file': b64(b'Badge ID,Photo\nHLB1001,a.jpg\n'), 'sheet_filename': 'list.csv'})
        run.action_check()
        run.action_apply()
        chloe_line = self._line(run, 'HLB1003.jpg')
        self.assertTrue(chloe_line.had_previous_photo)
        urls = [
            '/web/content/hr.employee.photo.import/%s/zip_file' % run.id,
            '/web/content/hr.employee.photo.import/%s/sheet_file' % run.id,
            '/web/content/hr.employee.photo.import.line/%s/preview' % chloe_line.id,
            '/web/content/hr.employee.photo.import.line/%s/previous_photo' % chloe_line.id,
        ]
        self._login(self.user_officer)
        for url in urls:
            self.assertEqual(self.url_open(url).status_code, 200, url)
        template = '/web/content/hr.employee.photo.import/%s/template_file/template.xlsx' % run.id
        self.assertTrue(self.url_open(template).content.startswith(b'PK'))
        for colleague in (self.user_officer_2, self.user_internal):
            self._login(colleague)
            for url in urls + [template]:
                self.assertNotEqual(self.url_open(url).status_code, 200, '%s as %s' % (url, colleague.login))
            image = self.url_open('/web/image/hr.employee.photo.import.line/%s/preview' % chloe_line.id)
            preview = base64.b64decode(chloe_line.with_context(bin_size=False).preview)
            self.assertNotEqual(image.content, preview, "the preview is not served to %s" % colleague.login)
        self._login(self.user_hr_admin)
        self.assertEqual(self.url_open(urls[0]).status_code, 200)
