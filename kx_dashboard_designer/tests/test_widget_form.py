"""The widget form, as the dashboard opens it (1.1.0 step D4).

The dialog was a large one with two field columns inside the settings column,
so each field had about a quarter of the width: model, group-by and date names
were cut off and the domain editor wrapped letter by letter. Switching to List
said a column was missing without saying where. The layout is checked in the
browser (tour ``dashboard_designer_d4_widget_form_tour``); the arch here.
"""

from lxml import etree

from odoo.tests import HttpCase, TransactionCase, tagged

from .common import DashboardFixture

POSITIONS = {
    'Contacts': (0, 0, 3, 4), 'By type': (3, 0, 6, 7), 'Countries': (9, 0, 3, 4),
    'Contact list': (0, 7, 12, 6), 'Contacts by country': (0, 13, 6, 7),
}


class WidgetFormFixture(DashboardFixture):

    @classmethod
    def setup_widget_form(cls):
        cls.by_country = cls.env['dashboard.widget'].create({
            'board_id': cls.d1.id, 'name': 'Contacts by country', 'kind': 'bar',
            'model_id': cls.partner_model,
            'domain': "[('name', 'like', 'DDX ')]",
            'group_field_id': cls._field('res.partner', 'country_id').id,
            'date_field_id': cls._field('res.partner', 'write_date').id,
        })
        for widget in cls.d1.widget_ids:
            column, row, width, height = POSITIONS[widget.name]
            widget.write({'column': column, 'row': row, 'width': width,
                          'height': height})


@tagged('post_install', '-at_install')
class TestWidgetFormArch(DashboardFixture, TransactionCase):

    def arch(self):
        return etree.fromstring(self.env['dashboard.widget'].get_view(
            self.env.ref('kx_dashboard_designer.dashboard_widget_view_form').id,
            'form')['arch'])

    def test_the_settings_are_one_field_per_line_beside_the_preview(self):
        arch = self.arch()
        row = arch.xpath("//div[hasclass('o_dashboard_designer_widget_form')]")[0]
        settings = row.xpath("div[hasclass('o_dashboard_designer_settings')]")[0]
        self.assertTrue(row.xpath(
            "div[hasclass('o_dashboard_designer_preview_column')]"
            "/widget[@name='dashboard_designer_widget_preview']"))
        self.assertFalse(arch.xpath('//sheet//group/group[not(ancestor::notebook)]'),
                         "no two-column groups above the notebook")
        for name in ('kind', 'group_field_id', 'date_field_id', 'target_display'):
            self.assertTrue(settings.xpath(".//group/field[@name='%s']" % name), name)

    def test_what_it_reads_and_the_domain_run_the_whole_width(self):
        arch = self.arch()
        sheet = arch.xpath('//sheet')[0]
        self.assertTrue(sheet.xpath("group[@name='reads']/field[@name='model_id']"))
        domain = sheet.xpath(".//field[@name='domain']")[0]
        self.assertFalse(domain.xpath('ancestor::group'), "a label column would narrow it")
        self.assertFalse(domain.xpath("ancestor::*[contains(@class, 'o_dashboard_designer_settings')]"),
                         "the domain is not inside the settings column")
        # 1.1.14: the rules sit in the Data Conditions section, straight under
        # the sheet, with the formula beside them - full width as well.
        section = domain.xpath("ancestor::div[contains(@class, 'o_dashboard_designer_conditions')]")[0]
        self.assertEqual(section.getparent(), sheet)
        self.assertTrue(section.xpath(".//field[@name='formula']"))
        self.assertFalse(section.xpath(".//field[@name='formula']/ancestor::group"))

    def test_the_columns_tab_opens_when_it_appears(self):
        arch = self.arch()
        page = arch.xpath("//notebook/page[@name='columns']")[0]
        self.assertEqual(page.get('autofocus'), 'autofocus')
        self.assertEqual(page.get('invisible'), "kind != 'list'")


@tagged('post_install', '-at_install')
class TestWidgetFormTours(WidgetFormFixture, HttpCase):

    # A common laptop screen: the dialog is extra large from 1200 px.
    browser_size = '1366x768'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        cls.setup_widget_form()

    def test_the_owner_reads_every_value_whole_and_is_told_where_columns_go(self):
        self.start_tour('/odoo', 'dashboard_designer_d4_widget_form_tour',
                        login='dd_designer_owner')
        self.assertEqual(self.by_country.kind, 'bar',
                         "the form was closed without saving")
