import base64
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from ..models import hr_employee_photo_import as run_module
from ..utils import photo_folder
from .common import PhotoImportWorld, b64, csv_of, picture


@tagged('post_install', '-at_install')
class TestPhotoImportAccess(PhotoImportWorld, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_photo_world()
        cls.photo = picture()
        cls.sheet = b64(csv_of([['Badge ID', 'Photo'], ['HLB1001', 'https://photos.example.com/a.jpg']]))

    def _enable_web(self, value='True'):
        self.env['ir.config_parameter'].set_param(run_module.PARAM_ALLOW_WEB, value)

    def test_who_may_use_which_source(self):
        Run = self.env['hr.employee.photo.import']
        officer = Run.with_user(self.user_officer)
        admin = Run.with_user(self.user_hr_admin)
        self.assertEqual(officer._permitted_sources(), ['zip', 'sheet_zip'])
        self.assertEqual(admin._permitted_sources(), ['zip', 'sheet_zip'])
        self._enable_web()
        with patch.dict(photo_folder.config._runtime_options, {photo_folder.CONFIG_KEY: '/srv/photos'}):
            self.assertEqual(officer._permitted_sources(), ['zip', 'sheet_zip'])
            self.assertEqual(admin._permitted_sources(), ['zip', 'sheet_zip', 'sheet_url', 'sheet_folder'])
            run = admin.new({})
            self.assertEqual(run.allowed_sources, ['zip', 'sheet_zip', 'sheet_url', 'sheet_folder'])
        self.assertEqual(Run.with_user(self.user_internal)._permitted_sources(), [])

    def test_officer_cannot_use_web_or_folder_even_over_rpc(self):
        self._enable_web()
        with patch.dict(photo_folder.config._runtime_options, {photo_folder.CONFIG_KEY: '/srv/photos'}):
            for source in ('sheet_url', 'sheet_folder'):
                with self.assertRaises(AccessError):
                    self._run(user=self.user_officer, source=source, sheet_file=self.sheet, sheet_filename='a.csv')
                run = self._run(user=self.user_officer, source='sheet_zip')
                with self.assertRaises(AccessError):
                    run.write({'source': source})
                # a run switched behind the officer's back is still refused on Check and Apply
                run.sudo().write({'source': source, 'sheet_file': self.sheet, 'sheet_filename': 'a.csv'})
                with patch.object(run_module, 'fetch_photo') as fetch, self.assertRaises(AccessError):
                    run.action_check()
                fetch.assert_not_called()
                run.sudo().state = 'checked'
                with self.assertRaises(AccessError):
                    run.action_apply()

    def test_admin_needs_the_switch_and_the_server_key(self):
        with self.assertRaises(AccessError):
            self._run(user=self.user_hr_admin, source='sheet_url', sheet_file=self.sheet, sheet_filename='a.csv')
        with self.assertRaises(AccessError):
            self._run(user=self.user_hr_admin, source='sheet_folder', sheet_file=self.sheet, sheet_filename='a.csv')
        self._enable_web()
        run = self._run(user=self.user_hr_admin, source='sheet_url', sheet_file=self.sheet, sheet_filename='a.csv')
        # switched off again by a system administrator before the Check
        self._enable_web('False')
        with patch.object(run_module, 'fetch_photo') as fetch, self.assertRaises(AccessError):
            run.action_check()
        fetch.assert_not_called()

    def test_officers_see_only_their_own_imports(self):
        mine = self._zip_run({'HLB1001.jpg': self.photo}, user=self.user_officer)
        mine.action_check()
        theirs = self._zip_run({'HLB1002.jpg': self.photo}, user=self.user_officer_2)
        Run = self.env['hr.employee.photo.import']
        Line = self.env['hr.employee.photo.import.line']
        self.assertEqual(Run.with_user(self.user_officer).search([]), mine)
        self.assertEqual(Run.with_user(self.user_officer_2).search([]), theirs)
        self.assertFalse(Line.with_user(self.user_officer_2).search([]))
        with self.assertRaises(AccessError):
            mine.with_user(self.user_officer_2).read(['zip_file'])
        with self.assertRaises(AccessError):
            mine.line_ids.with_user(self.user_officer_2).read(['preview'])
        with self.assertRaises(AccessError):
            mine.with_user(self.user_officer_2).action_apply()
        self.assertEqual(Run.with_user(self.user_hr_admin).search([]), mine | theirs)
        # an HR administrator may act on any run
        mine.with_user(self.user_hr_admin).action_apply()
        self.assertEqual(mine.applied_by_id, self.user_hr_admin)

    def test_creator_is_always_the_current_user(self):
        run = self._run(user=self.user_officer, source='zip', user_id=self.user_officer_2.id)
        self.assertEqual(run.user_id, self.user_officer)
        with self.assertRaises(UserError):
            run.write({'user_id': self.user_officer_2.id})

    def test_users_without_hr_rights_see_nothing(self):
        self._zip_run({'HLB1001.jpg': self.photo}, user=self.user_officer)
        for user in (self.user_internal, self.user_portal):
            for model in ('hr.employee.photo.import', 'hr.employee.photo.import.line'):
                with self.assertRaises(AccessError):
                    self.env[model].with_user(user).search([])
            with self.assertRaises(AccessError):
                self.env['hr.employee.photo.import'].with_user(user).create({'source': 'zip'})

    def test_deleting_runs(self):
        draft = self._zip_run({'HLB1001.jpg': self.photo}, user=self.user_officer)
        draft.unlink()
        applied = self._zip_run({'HLB1001.jpg': self.photo}, user=self.user_officer)
        applied.action_check()
        applied.action_apply()
        with self.assertRaisesRegex(UserError, 'Only HR administrators'):
            applied.unlink()
        applied.with_user(self.user_hr_admin).unlink()
        self.assertFalse(applied.exists())

    def test_multi_company(self):
        # Ruth works in both companies; the officer only in Harbourline Logistics
        Run = self.env['hr.employee.photo.import']
        nordic_run = Run.with_user(self.user_hr_admin).with_company(self.company_nordic).create({
            'source': 'zip', 'zip_file': b64(self._zip({'HLB2001.jpg': self.photo})), 'zip_filename': 'n.zip'})
        self.assertEqual(nordic_run.company_id, self.company_nordic)
        nordic_run.with_context(allowed_company_ids=[self.company_nordic.id]).action_check()
        self.assertEqual(nordic_run.line_ids.employee_id, self.emp_lars)
        self.user_officer_2.write({'group_ids': [Command.link(self.env.ref('hr.group_hr_manager').id)]})
        self.assertFalse(Run.with_user(self.user_officer_2).search([('id', '=', nordic_run.id)]),
                         "an administrator of one company does not see another company's imports")

    def test_officer_who_lost_the_hr_right(self):
        run = self._zip_run({'HLB1001.jpg': self.photo}, user=self.user_officer)
        run.action_check()
        self.user_officer.write({'group_ids': [Command.unlink(self.env.ref('hr.group_hr_user').id)]})
        with self.assertRaises(AccessError):
            run.with_user(self.user_officer).action_apply()
        self.assertEqual(self.env['hr.employee.photo.import'].with_user(self.user_hr_admin).search([]), run)

    def test_settings_limits(self):
        Settings = self.env['res.config.settings'].with_user(self.user_sysadmin)
        with self.assertRaises(ValidationError):
            Settings.create({'employee_photo_max_mb': 50})
        with self.assertRaises(ValidationError):
            Settings.create({'employee_photo_max_web': 0})
        Settings.create({'employee_photo_allow_web': True, 'employee_photo_allowed_hosts': 'photos.example.com',
                         'employee_photo_max_mb': 8}).execute()
        policy = self.env['hr.employee.photo.import'].with_user(self.user_officer)._get_policy()
        self.assertEqual(policy, {'allow_web': True, 'allowed_hosts': ['photos.example.com'],
                                  'max_photo_mb': 8, 'max_web': 100})
        with self.assertRaises(AccessError):
            self.env['res.config.settings'].with_user(self.user_hr_admin).create({'employee_photo_allow_web': True})
        # the folder is shown, never editable from Odoo
        self.assertEqual(Settings.create({}).employee_photo_folder, 'Not set')
        self.assertTrue(Settings._fields['employee_photo_folder'].readonly)

    @staticmethod
    def _zip(entries):
        from .common import zip_of  # noqa: PLC0415
        return zip_of(entries)

    def test_uploaded_files_stay_with_the_run(self):
        run = self._zip_run({'HLB1001.jpg': self.photo}, user=self.user_officer)
        attachment = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', run._name), ('res_id', '=', run.id), ('res_field', '=', 'zip_file')])
        self.assertTrue(attachment)
        with self.assertRaises(AccessError):
            attachment.with_user(self.user_officer_2).read(['datas'])
        self.assertTrue(base64.b64decode(attachment.with_user(self.user_officer).datas).startswith(b'PK'))
