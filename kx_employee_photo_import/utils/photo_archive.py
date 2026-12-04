"""Read photos out of an uploaded ZIP, in memory, one entry at a time."""
import io
import os
import zipfile
import zlib

from .photo_checks import PhotoRejected

# One run handles at most this many photos (Check and Apply stay inside one
# request on a standard worker).
MAX_ENTRIES = 2000
# 2,000 typical 250 KB photos with plenty of headroom; also a zip-bomb bound.
MAX_TOTAL_SIZE = 500 * 1024 * 1024
# JPEG and PNG hardly compress; anything above this was crafted.
MAX_RATIO = 100
CLUTTER = {'.ds_store', 'thumbs.db', 'desktop.ini'}
ARCHIVE_SUFFIXES = ('.zip', '.rar', '.7z', '.tar', '.gz', '.tgz', '.bz2', '.xz')


class ArchiveRefused(Exception):
    """The whole archive is refused (``code`` selects the message)."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _parts(name):
    return [part for part in name.replace('\\', '/').split('/') if part]


class PhotoArchive:

    def __init__(self, data):
        try:
            self._zip = zipfile.ZipFile(io.BytesIO(data or b''))
        except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, ValueError, EOFError):
            raise ArchiveRefused('bad_zip')
        files = [info for info in self._zip.infolist() if not info.is_dir()]
        if len(files) > MAX_ENTRIES:
            raise ArchiveRefused('too_many_entries')
        self.entries = [info for info in files if not self._is_clutter(info)]
        if sum(info.file_size for info in self.entries) > MAX_TOTAL_SIZE:
            raise ArchiveRefused('too_big')

    @staticmethod
    def _is_clutter(info):
        parts = _parts(info.filename)
        if not parts or '__MACOSX' in parts:
            return True
        base = parts[-1]
        return base.startswith('.') or base.lower() in CLUTTER

    @staticmethod
    def base_name(info):
        return _parts(info.filename)[-1]

    @classmethod
    def key_of(cls, info):
        """``photos/041000123.jpg`` -> ``041000123``."""
        return os.path.splitext(cls.base_name(info))[0].strip()

    def find(self, reference):
        """The entry a spreadsheet names: full path first, then file name."""
        wanted = _parts(reference.strip())
        if not wanted:
            raise PhotoRejected('empty_photo_ref')
        wanted_path = '/'.join(wanted).lower()
        exact = [info for info in self.entries if '/'.join(_parts(info.filename)).lower() == wanted_path]
        if len(exact) == 1:
            return exact[0]
        if len(wanted) == 1:
            same_name = [info for info in self.entries if self.base_name(info).lower() == wanted[0].lower()]
            if len(same_name) == 1:
                return same_name[0]
            if len(same_name) > 1:
                raise PhotoRejected('ambiguous_in_zip')
        raise PhotoRejected('missing_in_zip')

    def read(self, info, max_bytes):
        """The bytes of one entry, with every archive rule applied."""
        if info.flag_bits & 0x1:
            raise PhotoRejected('encrypted')
        if self.base_name(info).lower().endswith(ARCHIVE_SUFFIXES):
            raise PhotoRejected('nested_archive')
        if info.file_size > max_bytes:
            raise PhotoRejected('too_large')
        if info.file_size and (not info.compress_size or info.file_size / info.compress_size > MAX_RATIO):
            raise PhotoRejected('suspicious_compression')
        try:
            with self._zip.open(info) as handle:
                # declared sizes can lie: never read more than the cap + 1
                data = handle.read(max_bytes + 1)
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, zlib.error, OSError, ValueError) as error:
            raise PhotoRejected('unreadable_entry', log_detail=repr(error))
        if len(data) > max_bytes:
            raise PhotoRejected('too_large')
        if data[:4] in (b'PK\x03\x04', b'PK\x05\x06'):
            raise PhotoRejected('nested_archive')
        return data
