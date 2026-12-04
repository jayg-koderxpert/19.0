"""Download one photo from an https web address without letting the address
reach the server's own network.

Rules (see the module's security notes):

* https only, port 443, no user/password, no whitespace or control characters;
* optional allow-list of hosts, matched on a dot boundary;
* every address the host resolves to must be public, and the connection is
  pinned to the vetted address (the original host name is still used for TLS
  SNI and certificate checks), so a second DNS answer cannot redirect it;
* redirects are not followed automatically: at most three, each hop checked
  again from the start;
* no proxy from the environment (``http.client`` never reads one);
* connect and read timeouts, a byte cap enforced while reading.

Only ``fetch_photo`` is meant to be called from outside. ``resolve_host`` and
``open_response`` are separate functions so tests can replace the network.
"""
import http.client
import ipaddress
import logging
import socket
import ssl
from urllib.parse import urljoin, urlsplit

from .photo_checks import PhotoRejected

_logger = logging.getLogger(__name__)

CONNECT_TIMEOUT = 5
READ_TIMEOUT = 15
MAX_REDIRECTS = 3
READ_CHUNK = 64 * 1024
USER_AGENT = 'Odoo employee photo import (https://www.odoo.com)'
REDIRECT_STATUSES = (301, 302, 303, 307, 308)

# Ranges whose embedded IPv4 address decides (NAT64 well-known prefix).
_NAT64 = ipaddress.ip_network('64:ff9b::/96')
# Never public, whatever Python's tables say about them.
_ALWAYS_REFUSED = tuple(ipaddress.ip_network(net) for net in (
    '::/96',            # IPv4-compatible IPv6 (deprecated)
    '64:ff9b:1::/48',   # local-use NAT64
    '2001::/32',        # Teredo
    'fec0::/10',        # site-local (deprecated)
))


def parse_address(address):
    """Return ``(host, path)`` for an acceptable address, else refuse."""
    if not isinstance(address, str) or not address:
        raise PhotoRejected('address_not_allowed', log_detail='empty')
    if any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in address):
        raise PhotoRejected('address_not_allowed', log_detail='whitespace or control character')
    if address[:8].lower() != 'https://':
        raise PhotoRejected('address_not_allowed', log_detail='scheme')
    parts = urlsplit(address)
    if '@' in parts.netloc:
        raise PhotoRejected('address_not_allowed', log_detail='credentials')
    try:
        port = parts.port
    except ValueError:
        raise PhotoRejected('address_not_allowed', log_detail='port')
    if port not in (None, 443):
        raise PhotoRejected('address_not_allowed', log_detail='port %s' % port)
    host = (parts.hostname or '').rstrip('.')
    if not host:
        raise PhotoRejected('address_not_allowed', log_detail='no host')
    try:
        host = host.encode('idna').decode('ascii')
    except UnicodeError:
        raise PhotoRejected('address_not_allowed', log_detail='host encoding')
    path = parts.path or '/'
    if parts.query:
        path = '%s?%s' % (path, parts.query)
    return host.lower(), path


def host_is_allowed(host, allowed_hosts):
    """Empty list: any public host. Otherwise the host must be an entry or a
    sub-domain of one (``cdn.example.com`` for ``example.com``, never
    ``evilexample.com``)."""
    entries = [entry.strip().strip('.').lower() for entry in allowed_hosts or () if entry and entry.strip('. ')]
    if not entries:
        return True
    host = host.lower().rstrip('.')
    return any(host == entry or host.endswith('.' + entry) for entry in entries)


def is_public_ip(value):
    """True only for globally routable unicast addresses, after unwrapping
    the IPv6 forms that embed an IPv4 address."""
    try:
        ip = ipaddress.ip_address(value.split('%', 1)[0] if isinstance(value, str) else value)
    except ValueError:
        return False
    if ip.version == 6:
        if ip.ipv4_mapped:
            return is_public_ip(str(ip.ipv4_mapped))
        if ip.sixtofour:
            return is_public_ip(str(ip.sixtofour))
        if ip in _NAT64:
            return is_public_ip(str(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)))
        if any(ip in network for network in _ALWAYS_REFUSED):
            return False
    return bool(
        ip.is_global
        and not ip.is_multicast
        and not ip.is_private
        and not ip.is_reserved
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_unspecified
        and not getattr(ip, 'is_site_local', False)
    )


def resolve_host(host):
    """All addresses ``host`` resolves to (an IP literal resolves to itself)."""
    try:
        return [str(ipaddress.ip_address(host))]
    except ValueError:
        pass
    infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    return list(dict.fromkeys(info[4][0] for info in infos))


def _vetted_addresses(host):
    try:
        addresses = resolve_host(host)
    except (OSError, UnicodeError) as error:
        raise PhotoRejected('download_failed', log_detail='cannot resolve %s: %s' % (host, error))
    if not addresses:
        raise PhotoRejected('download_failed', log_detail='no address for %s' % host)
    refused = [address for address in addresses if not is_public_ip(address)]
    if refused:
        raise PhotoRejected('address_not_allowed', log_detail='%s resolves to a non-public address' % host)
    return addresses


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPS connection to ``host`` that only ever connects to ``address``,
    an address vetted beforehand, and checks the connected peer again."""

    def __init__(self, host, address):
        super().__init__(host, 443, timeout=CONNECT_TIMEOUT, context=ssl.create_default_context())
        self.pinned_address = address

    def connect(self):
        sock = socket.create_connection((self.pinned_address, 443), timeout=CONNECT_TIMEOUT)
        try:
            peer = sock.getpeername()[0]
            if not is_public_ip(peer) or ipaddress.ip_address(peer.split('%', 1)[0]) != ipaddress.ip_address(self.pinned_address):
                raise PhotoRejected('address_not_allowed', log_detail='connected peer is not the vetted address')
            sock.settimeout(READ_TIMEOUT)
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


def open_response(host, path, address):
    """Send the GET request; return ``(connection, response)``."""
    connection = PinnedHTTPSConnection(host, address)
    connection.request('GET', path, headers={
        'User-Agent': USER_AGENT,
        'Accept': 'image/jpeg, image/png, image/webp',
        'Accept-Encoding': 'identity',
    })
    return connection, connection.getresponse()


def _connect(host, path, addresses):
    last_error = None
    for address in addresses:
        try:
            return open_response(host, path, address)
        except PhotoRejected:
            raise
        except (OSError, ssl.SSLError, http.client.HTTPException) as error:
            last_error = error
    raise PhotoRejected('download_failed', log_detail='%s: %r' % (host, last_error))


def _read_capped(response, max_bytes):
    length = response.getheader('Content-Length')
    if length:
        try:
            if int(length) > max_bytes:
                raise PhotoRejected('too_large', log_detail='Content-Length %s' % length)
        except ValueError:
            pass
    chunks = []
    total = 0
    try:
        while True:
            chunk = response.read(READ_CHUNK)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise PhotoRejected('too_large', log_detail='body above %s bytes' % max_bytes)
            chunks.append(chunk)
    except PhotoRejected:
        raise
    except (OSError, http.client.HTTPException) as error:
        raise PhotoRejected('download_failed', log_detail=repr(error))
    return b''.join(chunks)


def fetch_photo(address, max_bytes, allowed_hosts=()):
    """Return the downloaded bytes or raise PhotoRejected."""
    current = address
    for _hop in range(MAX_REDIRECTS + 1):
        host, path = parse_address(current)
        if not host_is_allowed(host, allowed_hosts):
            raise PhotoRejected('address_not_allowed', log_detail='%s not in the allowed hosts' % host)
        addresses = _vetted_addresses(host)
        connection, response = _connect(host, path, addresses)
        try:
            if response.status in REDIRECT_STATUSES:
                location = response.getheader('Location')
                if not location:
                    raise PhotoRejected('download_failed', log_detail='redirect without Location')
                current = urljoin(current, location.strip())
                continue
            if response.status != 200:
                raise PhotoRejected('download_failed', log_detail='HTTP %s from %s' % (response.status, host))
            return _read_capped(response, max_bytes)
        finally:
            connection.close()
    raise PhotoRejected('too_many_redirects')
