import ipaddress
import os
from unittest.mock import patch

from odoo.tests import BaseCase, tagged

from ..utils import web_fetch
from ..utils.photo_checks import PhotoRejected
from .common import picture

PUBLIC_IP = '93.184.215.14'
LIMIT = 5 * 1024 * 1024


class FakeResponse:
    def __init__(self, status=200, body=b'', headers=None):
        self.status = status
        self._body = body
        self._headers = headers or {}
        self.bytes_read = 0

    def getheader(self, name, default=None):
        return self._headers.get(name, default)

    def read(self, amount):
        chunk = self._body[self.bytes_read:self.bytes_read + amount]
        self.bytes_read += len(chunk)
        return chunk


class EndlessResponse(FakeResponse):
    """A body that never ends, without a Content-Length."""

    def read(self, amount):
        self.bytes_read += amount
        return b'\0' * amount


class FakeConnection:
    closed = False

    def close(self):
        self.closed = True


@tagged('post_install', '-at_install')
class TestWebFetch(BaseCase):

    def setUp(self):
        super().setUp()
        self.dns = {}
        self.responses = {}
        self.requests = []
        resolve = patch.object(web_fetch, 'resolve_host', side_effect=self._resolve)
        respond = patch.object(web_fetch, 'open_response', side_effect=self._respond)
        resolve.start()
        respond.start()
        self.addCleanup(resolve.stop)
        self.addCleanup(respond.stop)

    def _resolve(self, host):
        try:
            return [str(ipaddress.ip_address(host))]  # an IP literal resolves to itself
        except ValueError:
            return self.dns.get(host, [PUBLIC_IP])

    def _respond(self, host, path, address):
        self.requests.append((host, path, address))
        return FakeConnection(), self.responses[(host, path)]

    def assertRefused(self, address, code, allowed_hosts=()):
        with self.assertRaises(PhotoRejected) as caught:
            web_fetch.fetch_photo(address, LIMIT, allowed_hosts)
        self.assertEqual(caught.exception.code, code, address)

    # ------------------------------------------------------------------

    def test_address_parser(self):
        for address in (
            'http://photos.example.com/a.jpg',
            'ftp://photos.example.com/a.jpg',
            'file:///etc/passwd',
            'file:///etc/passwd#https://photos.example.com',
            'data:image/png;base64,iVBORw0KGgo=',
            'https://user:secret@photos.example.com/a.jpg',
            'https://photos.example.com@169.254.169.254/latest',
            'https://photos.example.com:8443/a.jpg',
            'https://photos.example.com:99999/a.jpg',
            'https://photos.example.com/a b.jpg',
            'https://photos.example.com/a.jpg\nHost: internal',
            ' https://photos.example.com/a.jpg',
            'https:///a.jpg',
            'photos.example.com/a.jpg',
        ):
            self.assertRefused(address, 'address_not_allowed')
        self.assertFalse(self.requests, "nothing is fetched for a refused address")
        self.assertEqual(web_fetch.parse_address('https://Photos.Example.com:443/staff/a.jpg?v=2#top'),
                         ('photos.example.com', '/staff/a.jpg?v=2'))

    def test_non_public_addresses_are_refused(self):
        for address in ('127.0.0.1', '10.20.30.40', '192.168.1.10', '172.16.0.5', '169.254.169.254',
                        '100.64.1.1', '0.0.0.0', '224.0.0.1', '192.0.2.1', '::1', 'fd00::1', 'fe80::1',
                        '::ffff:127.0.0.1', '::127.0.0.1', 'fec0::1', '2002:7f00:1::1', '64:ff9b::a00:1',
                        '2001:db8::1'):
            self.assertFalse(web_fetch.is_public_ip(address), address)
        for address in (PUBLIC_IP, '2606:4700::1111', '::ffff:8.8.8.8', '64:ff9b::808:808'):
            self.assertTrue(web_fetch.is_public_ip(address), address)

    def test_hosts_resolving_inside_the_network_are_refused(self):
        for internal in ('127.0.0.1', '10.0.0.8', '192.168.0.20', '169.254.169.254', '100.64.0.9',
                         '::1', 'fd12:3456::1', '::ffff:127.0.0.1'):
            self.dns['intranet.example.com'] = [internal]
            self.assertRefused('https://intranet.example.com/a.jpg', 'address_not_allowed')
        # one bad answer among good ones is enough to refuse
        self.dns['mixed.example.com'] = [PUBLIC_IP, '10.0.0.1']
        self.assertRefused('https://mixed.example.com/a.jpg', 'address_not_allowed')
        # IP literals are checked the same way
        self.dns.pop('intranet.example.com')
        self.assertRefused('https://169.254.169.254/latest/meta-data', 'address_not_allowed')
        self.assertFalse(self.requests)

    def test_download_and_connection_pinned_to_the_vetted_address(self):
        photo = picture()
        self.responses[('photos.example.com', '/staff/a.jpg')] = FakeResponse(body=photo)
        self.assertEqual(web_fetch.fetch_photo('https://photos.example.com/staff/a.jpg', LIMIT), photo)
        self.assertEqual(self.requests, [('photos.example.com', '/staff/a.jpg', PUBLIC_IP)])

    def test_redirect_to_a_private_host_is_refused(self):
        self.dns['internal.example.com'] = ['10.1.1.1']
        self.responses[('photos.example.com', '/a.jpg')] = FakeResponse(
            302, headers={'Location': 'https://internal.example.com/secret.jpg'})
        self.assertRefused('https://photos.example.com/a.jpg', 'address_not_allowed')
        self.responses[('photos.example.com', '/b.jpg')] = FakeResponse(
            301, headers={'Location': 'http://photos.example.com/b.jpg'})
        self.assertRefused('https://photos.example.com/b.jpg', 'address_not_allowed')

    def test_at_most_three_redirects(self):
        photo = picture('PNG')
        for hop in range(4):
            self.responses[('cdn.example.com', '/r%s' % hop)] = FakeResponse(302, headers={'Location': '/r%s' % (hop + 1)})
        self.responses[('cdn.example.com', '/r4')] = FakeResponse(body=photo)
        self.assertRefused('https://cdn.example.com/r0', 'too_many_redirects')
        self.assertEqual(web_fetch.fetch_photo('https://cdn.example.com/r1', LIMIT), photo)

    def test_size_cap_with_and_without_content_length(self):
        declared = FakeResponse(body=b'x' * 10, headers={'Content-Length': str(LIMIT + 1)})
        self.responses[('photos.example.com', '/declared.jpg')] = declared
        self.assertRefused('https://photos.example.com/declared.jpg', 'too_large')
        self.assertEqual(declared.bytes_read, 0, "nothing is read when the declared size is too large")
        endless = EndlessResponse()
        self.responses[('photos.example.com', '/endless.jpg')] = endless
        self.assertRefused('https://photos.example.com/endless.jpg', 'too_large')
        self.assertLessEqual(endless.bytes_read, LIMIT + web_fetch.READ_CHUNK)

    def test_allowed_hosts(self):
        photo = picture()
        self.responses[('cdn.photos.example.com', '/a.jpg')] = FakeResponse(body=photo)
        allowed = ['photos.example.com']
        self.assertEqual(web_fetch.fetch_photo('https://cdn.photos.example.com/a.jpg', LIMIT, allowed), photo)
        self.assertRefused('https://evilphotos.example.com/a.jpg', 'address_not_allowed', allowed)
        self.assertRefused('https://photos.example.com.evil.net/a.jpg', 'address_not_allowed', allowed)
        self.assertTrue(web_fetch.host_is_allowed('anything.example.org', []))

    def test_http_errors_are_reported_generically(self):
        self.responses[('photos.example.com', '/gone.jpg')] = FakeResponse(404, body=b'<h1>internal detail</h1>')
        error = None
        try:
            web_fetch.fetch_photo('https://photos.example.com/gone.jpg', LIMIT)
        except PhotoRejected as rejection:
            error = rejection
        self.assertEqual(error.code, 'download_failed')
        self.assertNotIn('internal detail', error.log_detail)


@tagged('post_install', '-at_install')
class TestPinnedConnection(BaseCase):
    """The connection itself, with the socket layer replaced."""

    class FakeSocket:
        def __init__(self, peer):
            self.peer = peer
            self.closed = False
            self.timeout = None

        def getpeername(self):
            return (self.peer, 443)

        def settimeout(self, value):
            self.timeout = value

        def close(self):
            self.closed = True

    def test_connected_peer_must_be_the_vetted_address(self):
        sock = self.FakeSocket('10.0.0.5')
        with patch.object(web_fetch.socket, 'create_connection', return_value=sock) as create:
            connection = web_fetch.PinnedHTTPSConnection('photos.example.com', PUBLIC_IP)
            with self.assertRaises(PhotoRejected) as caught:
                connection.connect()
        self.assertEqual(caught.exception.code, 'address_not_allowed')
        create.assert_called_once_with((PUBLIC_IP, 443), timeout=web_fetch.CONNECT_TIMEOUT)
        self.assertTrue(sock.closed)

    def test_tls_uses_the_host_name_and_ignores_proxies(self):
        sock = self.FakeSocket(PUBLIC_IP)
        with patch.dict(os.environ, {'HTTPS_PROXY': 'http://10.0.0.1:3128', 'https_proxy': 'http://10.0.0.1:3128'}), \
                patch.object(web_fetch.socket, 'create_connection', return_value=sock) as create:
            connection = web_fetch.PinnedHTTPSConnection('photos.example.com', PUBLIC_IP)
            with patch.object(connection._context, 'wrap_socket', return_value='tls') as wrap:
                connection.connect()
        create.assert_called_once_with((PUBLIC_IP, 443), timeout=web_fetch.CONNECT_TIMEOUT)
        wrap.assert_called_once_with(sock, server_hostname='photos.example.com')
        self.assertEqual(sock.timeout, web_fetch.READ_TIMEOUT)
        self.assertTrue(connection._context.check_hostname)
