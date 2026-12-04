"""Read photos from the drop folder the server operator defined.

The folder exists only as a key of the server configuration file, e.g.::

    [options]
    employee_photo_import_folder = /srv/odoo/employee-photos

It is never a database value. A spreadsheet may name files inside it (sub
folders allowed), never anything outside. Every failure to find a file gives
the same answer, so the feature cannot be used to learn which paths exist.
"""
import os
import re
import stat

from odoo.tools import config

from .photo_checks import PhotoRejected

CONFIG_KEY = 'employee_photo_import_folder'
MAX_NAME_LENGTH = 255
_DRIVE = re.compile(r'^[A-Za-z]:')


def configured_folder():
    """The folder from the server configuration file, or None."""
    value = config.get(CONFIG_KEY)
    if not value or not isinstance(value, str) or not value.strip():
        return None
    return value.strip()


def folder_is_available(folder):
    return bool(folder) and os.path.isdir(folder)


def _is_safe_relative_name(name):
    if not isinstance(name, str) or not name or len(name) > MAX_NAME_LENGTH:
        return False
    if any(ord(char) < 32 or ord(char) == 127 for char in name):
        return False
    if '\\' in name or name.startswith(('/', '~')) or _DRIVE.match(name):
        return False
    return '..' not in name.split('/')


def read_from_folder(folder, name, max_bytes):
    """The bytes of ``name`` inside ``folder`` or PhotoRejected."""
    name = (name or '').strip()
    if not _is_safe_relative_name(name):
        raise PhotoRejected('folder_not_found', log_detail='unsafe name')
    root = os.path.realpath(folder)
    candidate = os.path.realpath(os.path.join(root, name))
    try:
        inside = os.path.commonpath([root, candidate]) == root and candidate != root
    except ValueError:
        inside = False
    if not inside:
        raise PhotoRejected('folder_not_found', log_detail='outside the folder')
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    try:
        descriptor = os.open(candidate, flags)
    except OSError:
        raise PhotoRejected('folder_not_found', log_detail='cannot open')
    try:
        status = os.fstat(descriptor)
        if not stat.S_ISREG(status.st_mode):
            raise PhotoRejected('folder_not_found', log_detail='not a regular file')
        if status.st_size > max_bytes:
            raise PhotoRejected('too_large')
        with os.fdopen(descriptor, 'rb', closefd=False) as handle:
            data = handle.read(max_bytes + 1)
    except OSError:
        raise PhotoRejected('folder_not_found', log_detail='cannot read')
    finally:
        os.close(descriptor)
    if len(data) > max_bytes:
        raise PhotoRejected('too_large')
    return data
