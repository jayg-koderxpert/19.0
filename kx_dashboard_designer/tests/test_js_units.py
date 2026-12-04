"""The client-side unit tests (Hoot), run in a real browser.

Formatting, remembering a period when storage is refused, and the card the
wallboard module mounts with only its six 1.0.0 props.
"""

from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestClientUnits(HttpCase):

    def test_hoot_suite(self):
        self.browser_js(
            '/web/tests?headless&loglevel=2&preset=desktop&timeout=15000'
            '&filter=kx_dashboard_designer',
            "", "", login='admin', timeout=1800,
            success_signal="[HOOT] Test suite succeeded")
