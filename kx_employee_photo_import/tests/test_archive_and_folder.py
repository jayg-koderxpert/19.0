import io
import os
import shutil
import tempfile
import zipfile
from unittest.mock import patch

from odoo.tests import BaseCase, tagged

from ..utils import photo_archive, photo_folder
from ..utils.photo_archive import ArchiveRefused, PhotoArchive
from ..utils.photo_checks import PhotoRejected
from .common import picture, zip_of

LIMIT = 5 * 1024 * 1024


@tagged('post_install', '-at_install')
class TestPhotoArchive(BaseCase):

    def assertEntryRefused(self, archive, name, code):
        info = next(info for info in archive.entries if info.filename == name)
        with self.assertRaises(PhotoRejected) as caught:
            archive.read(info, LIMIT)
        self.assertEqual(caught.exception.code, code)

    def test_keys_folders_and_clutter(self):
        photo = picture()
        archive = PhotoArchive(zip_of([
            ('HLB1001.jpg', photo),
            ('team-b/Ana Lopez.png', photo),
            ('team-b/', b''),
            ('__MACOSX/team-b/._Ana Lopez.png', b'x'),
            ('.DS_Store', b'x'),
            ('team-b/Thumbs.db', b'x'),
        ]))
        self.assertEqual([archive.key_of(info) for info in archive.entries], ['HLB1001', 'Ana Lopez'])
        self.assertEqual(archive.read(archive.entries[0], LIMIT), photo)

    def test_zip_bomb_like_entries(self):
        zeros = b'\0' * (3 * 1024 * 1024)  # deflates about a thousand times
        archive = PhotoArchive(zip_of({'HLB1001.jpg': zeros}, compression=zipfile.ZIP_DEFLATED))
        self.assertEntryRefused(archive, 'HLB1001.jpg', 'suspicious_compression')
        big = PhotoArchive(zip_of({'HLB1002.jpg': b'\1' * (LIMIT + 1)}))
        self.assertEntryRefused(big, 'HLB1002.jpg', 'too_large')

    def test_nested_and_encrypted_entries(self):
        inner = zip_of({'HLB1001.jpg': picture()})
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w') as archive:
            archive.writestr('more-photos.zip', inner)
            archive.writestr('disguised.jpg', inner)
            archive.writestr('HLB1003.jpg', picture())
        archive = PhotoArchive(output.getvalue())
        # zipfile cannot write encrypted entries: mark one as the reader would see it
        next(info for info in archive.entries if info.filename == 'HLB1003.jpg').flag_bits |= 0x1
        self.assertEntryRefused(archive, 'more-photos.zip', 'nested_archive')
        self.assertEntryRefused(archive, 'disguised.jpg', 'nested_archive')
        self.assertEntryRefused(archive, 'HLB1003.jpg', 'encrypted')

    def test_whole_archive_refusals(self):
        with self.assertRaises(ArchiveRefused) as caught:
            PhotoArchive(b'this is not a zip')
        self.assertEqual(caught.exception.code, 'bad_zip')
        many = zip_of([('p%04d.jpg' % index, b'x') for index in range(photo_archive.MAX_ENTRIES + 1)])
        with self.assertRaises(ArchiveRefused) as caught:
            PhotoArchive(many)
        self.assertEqual(caught.exception.code, 'too_many_entries')
        with patch.object(photo_archive, 'MAX_TOTAL_SIZE', 1000):
            with self.assertRaises(ArchiveRefused) as caught:
                PhotoArchive(zip_of({'a.jpg': b'1' * 600, 'b.jpg': b'2' * 600}))
        self.assertEqual(caught.exception.code, 'too_big')

    def test_spreadsheet_references(self):
        photo = picture()
        archive = PhotoArchive(zip_of([('a/same.jpg', photo), ('b/same.jpg', photo), ('a/unique.jpg', photo)]))
        self.assertEqual(archive.find('unique.jpg').filename, 'a/unique.jpg')
        self.assertEqual(archive.find('B/Same.JPG').filename, 'b/same.jpg')
        for reference, code in (('same.jpg', 'ambiguous_in_zip'), ('missing.jpg', 'missing_in_zip'),
                                ('c/unique.jpg', 'missing_in_zip')):
            with self.assertRaises(PhotoRejected) as caught:
                archive.find(reference)
            self.assertEqual(caught.exception.code, code, reference)


@tagged('post_install', '-at_install')
class TestPhotoFolder(BaseCase):

    def setUp(self):
        super().setUp()
        self.base = tempfile.mkdtemp(prefix='photo-import-test-')
        self.addCleanup(shutil.rmtree, self.base)
        self.folder = os.path.join(self.base, 'photos')
        self.sibling = os.path.join(self.base, 'photos2')
        os.makedirs(os.path.join(self.folder, 'badge-day'))
        os.makedirs(self.sibling)
        self.photo = picture()
        for path in (os.path.join(self.folder, 'badge-day', 'HLB1001.jpg'), os.path.join(self.sibling, 'secret.jpg'),
                     os.path.join(self.base, 'outside.jpg')):
            with open(path, 'wb') as handle:
                handle.write(self.photo)
        os.symlink(os.path.join(self.base, 'outside.jpg'), os.path.join(self.folder, 'link.jpg'))

    def test_configured_only_in_the_server_configuration(self):
        with patch.dict(photo_folder.config._runtime_options, {photo_folder.CONFIG_KEY: '  '}):
            self.assertIsNone(photo_folder.configured_folder())
        with patch.dict(photo_folder.config._runtime_options, {photo_folder.CONFIG_KEY: self.folder}):
            self.assertEqual(photo_folder.configured_folder(), self.folder)

    def test_files_inside_the_folder_are_read(self):
        self.assertEqual(photo_folder.read_from_folder(self.folder, 'badge-day/HLB1001.jpg', LIMIT), self.photo)
        with self.assertRaises(PhotoRejected) as caught:
            photo_folder.read_from_folder(self.folder, 'badge-day/HLB1001.jpg', 10)
        self.assertEqual(caught.exception.code, 'too_large')

    def test_everything_else_gets_the_same_answer(self):
        for name in ('../outside.jpg', 'badge-day/../../outside.jpg', '/etc/hosts', '~/x.jpg',
                     'C:/Windows/win.ini', 'badge-day\\HLB1001.jpg', 'link.jpg', '../photos2/secret.jpg',
                     'badge-day', 'missing.jpg', 'bad\x00name.jpg', '', 'a' * 256):
            with self.assertRaises(PhotoRejected) as caught:
                photo_folder.read_from_folder(self.folder, name, LIMIT)
            self.assertEqual(caught.exception.code, 'folder_not_found', repr(name))
