import base64
import os
import shutil
import tempfile
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from ..models import hr_employee_photo_import as run_module
from ..utils import photo_folder
from ..utils.photo_checks import PhotoRejected
from .common import PhotoImportWorld, b64, csv_of, picture, xlsx_of, zip_of


@tagged('post_install', '-at_install')
class TestPhotoImportRuns(PhotoImportWorld, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_photo_world()
        cls.photo_a = picture(color=(10, 120, 200))
        cls.photo_b = picture('PNG', color=(250, 180, 20))

    def _photo_of(self, employee):
        employee.invalidate_recordset(['image_1920'])
        return base64.b64decode(employee.with_context(bin_size=False).image_1920 or b'')

    # ------------------------------------------------------------------
    # ZIP: statuses, apply, restore
    # ------------------------------------------------------------------

    def test_zip_statuses_cover_every_edge_case(self):
        run = self._zip_run([
            ('badge-day/HLB1001.jpg', self.photo_a),      # Ana: ready
            ('HLB1002.jpg', self.photo_a),                # Ben: duplicate (twice)
            ('HLB1002.png', self.photo_b),
            ('HLB1003.jpg', self.photo_a),                # Chloe: already has a real photo
            ('HLB1004.jpg', self.photo_a),                # Dev: archived
            ('HLB2001.jpg', self.photo_a),                # Lars: other company, not allowed
            ('HLB9999.jpg', self.photo_a),                # nobody
            ('HLB1005.gif', picture('GIF')),              # refused format
            ('notes.txt', b'remember the tripod'),        # not an image
            ('__MACOSX/._HLB1001.jpg', b'x'),             # ignored
        ], user=self.user_officer)
        self.assertEqual(run.name[:6], 'PHOTO/')
        run.action_check()
        self.assertEqual(run.state, 'checked')
        self.assertEqual(run.line_count, 9)

        def status(source_ref):
            line = self._line(run, source_ref)
            self.assertEqual(len(line), 1, source_ref)
            return line.status, line.message or ''

        self.assertEqual(status('badge-day/HLB1001.jpg')[0], 'ready')
        self.assertEqual(self._line(run, 'badge-day/HLB1001.jpg').employee_id, self.emp_ana)
        self.assertEqual(status('HLB1002.jpg')[0], 'duplicate')
        self.assertEqual(status('HLB1002.png')[0], 'duplicate')
        self.assertEqual(status('HLB1003.jpg')[0], 'has_photo')
        archived = status('HLB1004.jpg')
        self.assertEqual(archived[0], 'no_match')
        self.assertIn('archived', archived[1])
        self.assertEqual(status('HLB2001.jpg')[0], 'no_match')
        self.assertEqual(status('HLB9999.jpg')[0], 'no_match')
        gif = status('HLB1005.gif')
        self.assertEqual(gif[0], 'invalid')
        self.assertIn('GIF', gif[1])
        self.assertEqual(status('notes.txt')[0], 'invalid')
        self.assertEqual((run.ready_count, run.problem_count, run.skipped_count), (1, 7, 1))
        # Check never writes to employees: Ana still has Odoo's generated avatar
        self.assertTrue(self._photo_of(self.emp_ana).lstrip().startswith(b'<'))

    def test_apply_then_restore(self):
        chloe_before = self._photo_of(self.emp_chloe)
        run = self._zip_run({'HLB1001.jpg': self.photo_a, 'HLB1003.jpg': self.photo_b},
                            user=self.user_officer, only_missing=False)
        run.action_check()
        self.assertEqual(run.ready_count, 2)
        action = run.action_apply()
        self.assertEqual(run.state, 'applied')
        self.assertEqual(run.applied_by_id, self.user_officer)
        self.assertEqual(set(action['domain'][0][2]), {self.emp_ana.id, self.emp_chloe.id})
        self.assertTrue(self._photo_of(self.emp_ana).startswith(b'\xff\xd8'))
        self.assertTrue(self._photo_of(self.emp_chloe).startswith(b'\x89PNG'))
        ana_line = self._line(run, 'HLB1001.jpg')
        self.assertEqual(ana_line.status, 'applied')
        self.assertFalse(ana_line.photo, "the new photo is dropped from the line once written")
        self.assertTrue(ana_line.preview)
        self.assertFalse(ana_line.had_previous_photo)
        self.assertTrue(self._line(run, 'HLB1003.jpg').had_previous_photo)
        note = self.emp_ana.message_ids[:1]
        self.assertIn(run.name, note.body)
        self.assertEqual(note.message_type, 'notification')

        run.with_user(self.user_officer).action_restore()
        self.assertEqual(run.state, 'restored')
        self.assertEqual(run.restored_count, 2)
        self.assertFalse(self.emp_ana.with_context(bin_size=False).image_1920)
        self.assertEqual(self._photo_of(self.emp_chloe), chloe_before)

    def test_restore_leaves_photos_changed_after_the_run(self):
        run = self._zip_run({'HLB1001.jpg': self.photo_a, 'HLB1002.jpg': self.photo_a}, user=self.user_officer)
        run.action_check()
        run.action_apply()
        newer = picture(color=(1, 2, 3))
        self.emp_ben.image_1920 = b64(newer)
        run.action_restore()
        self.assertEqual(self._line(run, 'HLB1002.jpg').status, 'applied')
        self.assertIn('changed after', self._line(run, 'HLB1002.jpg').message)
        self.assertEqual(self._photo_of(self.emp_ben), newer)
        self.assertEqual(self._line(run, 'HLB1001.jpg').status, 'restored')
        self.assertIn('Ben Carter', run.message_ids[0].body)

    def test_photo_added_between_check_and_apply_is_not_overwritten(self):
        run = self._zip_run({'HLB1001.jpg': self.photo_a}, user=self.user_officer)
        run.action_check()
        meanwhile = picture(color=(90, 90, 90))
        self.emp_ana.image_1920 = b64(meanwhile)
        run.action_apply()
        self.assertEqual(self._line(run, 'HLB1001.jpg').status, 'has_photo')
        self.assertEqual(self._photo_of(self.emp_ana), meanwhile)

    def test_failed_photo_never_clears_an_existing_one(self):
        chloe_before = self._photo_of(self.emp_chloe)
        run = self._zip_run({'HLB1003.jpg': b'GIF89a broken'}, user=self.user_officer, only_missing=False)
        run.action_check()
        self.assertEqual(self._line(run, 'HLB1003.jpg').status, 'invalid')
        with self.assertRaises(UserError):
            run.action_apply()
        self.assertEqual(self._photo_of(self.emp_chloe), chloe_before)

    def test_generated_avatar_and_user_photo_count_as_no_photo(self):
        # created by the superuser: Odoo puts its generated initials SVG in the photo
        fresh = self.env['hr.employee'].create({'name': 'Mira Kovac', 'barcode': 'HLB1010'})
        self.assertTrue(self._photo_of(fresh).lstrip().startswith(b'<'))
        # an employee whose user has a photo but who has none of her own
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Oskar Lind', 'login': 'photo_oskar', 'image_1920': b64(picture(color=(0, 200, 0)))})
        oskar = self.env['hr.employee'].create({'name': 'Oskar Lind (driver)', 'barcode': 'HLB1011',
                                                'user_id': user.id})
        oskar.image_1920 = False
        run = self._zip_run({'HLB1010.jpg': self.photo_a, 'HLB1011.jpg': self.photo_b}, user=self.user_officer)
        run.action_check()
        self.assertEqual(run.line_ids.mapped('status'), ['ready', 'ready'])
        run.action_apply()
        self.assertTrue(self._photo_of(fresh).startswith(b'\xff\xd8'))
        self.assertTrue(self._photo_of(oskar).startswith(b'\x89PNG'))

    def test_include_archived_employees(self):
        run = self._zip_run({'HLB1004.jpg': self.photo_a}, user=self.user_officer, include_archived=True)
        run.action_check()
        self.assertEqual(self._line(run, 'HLB1004.jpg').employee_id, self.emp_dev)
        run.action_apply()
        self.assertTrue(self._photo_of(self.emp_dev))

    def test_other_match_keys(self):
        cases = [
            ('identification_id', {'HL-ID-0458.jpg': self.photo_a}, self.emp_ben),
            ('work_email', {'ANA.LOPEZ@harbourline.example.png': self.photo_b}, self.emp_ana),
            ('name', {'ben carter.jpg': self.photo_a}, self.emp_ben),
        ]
        for match_key, entries, expected in cases:
            run = self._zip_run(entries, user=self.user_officer, match_key=match_key)
            run.action_check()
            self.assertEqual(run.line_ids.employee_id, expected, match_key)
            self.assertEqual(run.line_ids.status, 'ready', match_key)
        twins = self._zip_run({'Sam Rivera.jpg': self.photo_a}, user=self.user_officer, match_key='name')
        twins.action_check()
        self.assertEqual(twins.line_ids.status, 'several')
        self.assertIn('Badge ID', twins.line_ids.message)
        # wildcards in a key are plain characters: "_" must not match any letter
        wildcard = self._zip_run({'ana_lopez@harbourline.example.jpg': self.photo_a}, user=self.user_officer,
                                 match_key='work_email')
        wildcard.action_check()
        self.assertEqual(wildcard.line_ids.status, 'no_match')

    def test_reset_to_draft_and_frozen_options(self):
        run = self._zip_run({'HLB1001.jpg': self.photo_a}, user=self.user_officer)
        run.action_check()
        with self.assertRaises(UserError):
            run.with_user(self.user_officer).match_key = 'name'
        run.action_reset_draft()
        self.assertEqual(run.state, 'draft')
        self.assertFalse(run.line_ids)
        run.with_user(self.user_officer).match_key = 'name'
        with self.assertRaises(UserError):
            run.action_apply()

    def test_whole_file_refusals(self):
        run = self._run(user=self.user_officer, source='zip')
        with self.assertRaisesRegex(UserError, 'Upload the ZIP'):
            run.action_check()
        run.write({'zip_file': b64(b'definitely not a zip'), 'zip_filename': 'photos.zip'})
        with self.assertRaisesRegex(UserError, 'not a valid ZIP'):
            run.action_check()
        run.write({'zip_file': b64(zip_of({'readme.md': b''}))})
        run.action_check()
        self.assertEqual(run.line_ids.status, 'invalid')

    # ------------------------------------------------------------------
    # Spreadsheet sources
    # ------------------------------------------------------------------

    def test_spreadsheet_and_zip(self):
        sheet = xlsx_of([
            ['Badge ID', 'Photo file in the ZIP'],
            ['HLB1001', 'shoot/img_0001.jpg'],
            ['HLB1002', 'img_0002.jpg'],
            ['HLB1005', 'missing.jpg'],
            ['HLB1006', ''],
            [None, None],
            ['', 'img_0001.jpg'],
        ])
        archive = zip_of({'shoot/img_0001.jpg': self.photo_a, 'shoot/img_0002.jpg': self.photo_b})
        run = self._run(user=self.user_officer, source='sheet_zip', sheet_file=b64(sheet), sheet_filename='p.xlsx',
                        zip_file=b64(archive), zip_filename='shoot.zip')
        run.action_check()
        by_row = {line.row_number: line for line in run.line_ids}
        self.assertEqual(sorted(by_row), [2, 3, 4, 5, 7])
        self.assertEqual((by_row[2].status, by_row[2].employee_id), ('ready', self.emp_ana))
        self.assertEqual((by_row[3].status, by_row[3].employee_id), ('ready', self.emp_ben))
        self.assertEqual(by_row[4].status, 'invalid')
        self.assertIn('No file with this name', by_row[4].message)
        self.assertEqual(by_row[5].status, 'invalid')
        self.assertEqual(by_row[7].status, 'no_match')

    def test_spreadsheet_with_web_addresses(self):
        self.env['ir.config_parameter'].set_param(run_module.PARAM_ALLOW_WEB, 'True')
        sheet = csv_of([
            ['Work Email', 'Photo web address (https)'],
            ['ana.lopez@harbourline.example', 'https://photos.example.com/ana.jpg'],
            ['ben.carter@harbourline.example', 'https://intranet.example.com/ben.jpg'],
        ])
        run = self._run(user=self.user_hr_admin, source='sheet_url', match_key='work_email',
                        sheet_file=b64(sheet), sheet_filename='photos.csv')

        def fake_fetch(address, max_bytes, allowed_hosts):
            if 'intranet' in address:
                raise PhotoRejected('address_not_allowed', log_detail='10.0.0.7')
            return self.photo_a

        with patch.object(run_module, 'fetch_photo', side_effect=fake_fetch) as fetch:
            run.action_check()
        self.assertEqual(fetch.call_count, 2)
        ana, ben = run.line_ids.sorted('row_number')
        self.assertEqual(ana.status, 'ready')
        self.assertEqual(ana.source_ref, 'https://photos.example.com/ana.jpg')
        self.assertEqual(ben.status, 'invalid')
        self.assertIn('Address not allowed', ben.message)
        self.assertNotIn('10.0.0.7', ben.message, "internal details never reach the user")

    def test_web_address_cap_is_checked_before_fetching(self):
        self.env['ir.config_parameter'].set_param(run_module.PARAM_ALLOW_WEB, 'True')
        self.env['ir.config_parameter'].set_param(run_module.PARAM_MAX_WEB, '2')
        rows = [['Badge ID', 'Photo']] + [['HLB100%s' % index, 'https://photos.example.com/%s.jpg' % index]
                                          for index in range(1, 4)]
        run = self._run(user=self.user_hr_admin, source='sheet_url', sheet_file=b64(csv_of(rows)),
                        sheet_filename='photos.csv')
        with patch.object(run_module, 'fetch_photo') as fetch, self.assertRaisesRegex(UserError, 'at most 2'):
            run.action_check()
        fetch.assert_not_called()

    def test_spreadsheet_with_server_folder(self):
        base = tempfile.mkdtemp(prefix='photo-import-run-')
        self.addCleanup(shutil.rmtree, base)
        os.makedirs(os.path.join(base, 'badge-day'))
        with open(os.path.join(base, 'badge-day', 'ana.jpg'), 'wb') as handle:
            handle.write(self.photo_a)
        sheet = csv_of([['Badge ID', 'Photo file in the server folder'],
                        ['HLB1001', 'badge-day/ana.jpg'],
                        ['HLB1002', '../../etc/hosts']])
        with patch.dict(photo_folder.config._runtime_options, {photo_folder.CONFIG_KEY: base}):
            run = self._run(user=self.user_hr_admin, source='sheet_folder', sheet_file=b64(sheet),
                            sheet_filename='photos.csv')
            run.action_check()
            ana, ben = run.line_ids.sorted('row_number')
            self.assertEqual(ana.status, 'ready')
            self.assertEqual(ben.status, 'invalid')
            self.assertEqual(ben.message, 'File not found in the photo folder.')
            run.action_apply()
        self.assertTrue(self._photo_of(self.emp_ana).startswith(b'\xff\xd8'))

    def test_template_download(self):
        run = self._run(user=self.user_officer, source='sheet_zip', match_key='work_email')
        action = run.action_download_template()
        self.assertIn('/template_file/', action['url'])
        import io  # noqa: PLC0415

        import openpyxl  # noqa: PLC0415
        content = base64.b64decode(run.template_file)
        sheet = openpyxl.load_workbook(io.BytesIO(content)).active
        self.assertEqual([cell.value for cell in sheet[1]], ['Work Email', 'Photo file in the ZIP'])
        zip_only = self._run(user=self.user_officer, source='zip')
        with self.assertRaises(UserError):
            zip_only.action_download_template()
