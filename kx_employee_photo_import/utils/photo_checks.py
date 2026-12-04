"""Decide from its bytes whether a file may become an employee photo."""
import io
import warnings

from PIL import Image, ImageOps

from odoo.tools.mimetypes import guess_mimetype

# Formats cameras, phones and badge systems produce. Pillow's name for each.
ACCEPTED_TYPES = {
    'image/jpeg': 'JPEG',
    'image/png': 'PNG',
    'image/webp': 'WEBP',
}
# Images we recognise but refuse, with the name shown to the user.
REFUSED_IMAGE_TYPES = {
    'image/svg+xml': 'SVG',
    'image/gif': 'GIF',
    'image/tiff': 'TIFF',
    'image/bmp': 'BMP',
    'image/x-icon': 'ICO',
    'image/vnd.microsoft.icon': 'ICO',
}
# A 24 Mpx DSLR frame fits; one decode stays around 100 MB of memory.
MAX_PIXELS = 25_000_000


class PhotoRejected(Exception):
    """A photo (or its source) is refused. ``code`` selects the message shown
    to the user; ``params`` fill it. Details for the server log only go in
    ``log_detail`` and are never shown."""

    def __init__(self, code, log_detail='', **params):
        super().__init__(code)
        self.code = code
        self.params = params
        self.log_detail = log_detail


def is_markup_image(data):
    """True for SVG/XML content, the way Odoo itself spots it (its generated
    initials avatar is an SVG)."""
    return bool(data) and data.lstrip()[:1] == b'<'


def check_photo(data, max_bytes):
    """Return the bytes to store for ``data`` or raise PhotoRejected.

    The type comes from the content, never from a file name or a header. The
    picture is fully decoded, after its pixel count was read from the header.
    WebP is converted to JPEG (or PNG when it has transparency) because Odoo
    does not make its smaller sizes from WebP pictures.
    """
    if not data:
        raise PhotoRejected('empty')
    if len(data) > max_bytes:
        raise PhotoRejected('too_large')
    if is_markup_image(data):
        # SVG can carry scripts; HTML or XML named .jpg is simply not a photo
        if b'<svg' in data[:65536].lower():
            raise PhotoRejected('type_refused', kind='SVG')
        raise PhotoRejected('not_image', log_detail='markup')
    mimetype = guess_mimetype(data, default='application/octet-stream')
    if mimetype not in ACCEPTED_TYPES:
        if mimetype in REFUSED_IMAGE_TYPES:
            raise PhotoRejected('type_refused', kind=REFUSED_IMAGE_TYPES[mimetype])
        raise PhotoRejected('not_image', log_detail=mimetype)
    if mimetype == 'image/webp':
        _prepare_webp(data)

    with warnings.catch_warnings():
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        try:
            with Image.open(io.BytesIO(data)) as picture:
                if picture.format != ACCEPTED_TYPES[mimetype]:
                    raise PhotoRejected('not_image', log_detail=picture.format)
                width, height = picture.size
                if width * height > MAX_PIXELS:
                    raise PhotoRejected('too_many_pixels')
                picture.verify()
            if mimetype == 'image/jpeg' and not _jpeg_is_complete(data):
                # Odoo lets Pillow pad truncated images (a global switch), so
                # an incomplete download would otherwise pass as a photo.
                raise PhotoRejected('not_image', log_detail='truncated JPEG')
            with Image.open(io.BytesIO(data)) as picture:
                picture.load()
                if mimetype == 'image/webp':
                    return _webp_to_storable(picture)
        except PhotoRejected:
            raise
        except (Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise PhotoRejected('too_many_pixels')
        except Exception as error:  # noqa: BLE001 - any decoder failure means "not a valid image"
            raise PhotoRejected('not_image', log_detail=repr(error))
    return data


def _prepare_webp(data):
    """Odoo loads only Pillow's common image plugins (BMP, GIF, JPEG, PPM,
    PNG). The WebP decoder is registered here, on demand, and only after the
    picture size was read from the WebP header with Odoo's own parser, so a
    huge picture is refused before libwebp sees it."""
    from odoo.exceptions import UserError  # noqa: PLC0415
    from odoo.tools.image import get_webp_size  # noqa: PLC0415
    try:
        size = get_webp_size(data)
    except (UserError, ValueError, IndexError):
        raise PhotoRejected('not_image', log_detail='bad WebP header')
    if not size:
        raise PhotoRejected('not_image', log_detail='WebP size unknown')
    if size[0] * size[1] > MAX_PIXELS:
        raise PhotoRejected('too_many_pixels')
    from PIL import WebPImagePlugin  # noqa: F401, PLC0415 - registers the WebP decoder


def _jpeg_is_complete(data):
    """A complete JPEG ends its last scan with the end-of-image marker.
    Inside scan data every 0xFF byte is followed by 0x00, so the marker
    cannot appear there by chance; data after it (camera trailers) is fine."""
    last_scan = data.rfind(b'\xff\xda')
    return last_scan != -1 and data.find(b'\xff\xd9', last_scan) != -1


def _webp_to_storable(picture):
    picture = ImageOps.exif_transpose(picture)
    has_alpha = picture.mode in ('RGBA', 'LA', 'PA') or 'transparency' in picture.info
    output = io.BytesIO()
    if has_alpha:
        picture.convert('RGBA').save(output, format='PNG', optimize=True)
    else:
        picture.convert('RGB').save(output, format='JPEG', quality=92)
    return output.getvalue()
