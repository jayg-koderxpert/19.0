from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestWidgets(TransactionCase):
    """What a widget returns, and what it does when it cannot."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner_model = cls.env['ir.model']._get_id('res.partner')
        cls.board = cls.env['dashboard.board'].create({
            'name': 'Contacts',
            'menu_name': 'Contacts',
        })
        cls.country = cls.env['res.country'].search([], limit=1)
        cls.partners = cls.env['res.partner'].create([
            {'name': 'Alpha', 'country_id': cls.country.id, 'type': 'contact'},
            {'name': 'Beta', 'country_id': cls.country.id, 'type': 'invoice'},
            {'name': 'Gamma', 'type': 'contact'},
        ])

    def field(self, model, name):
        return self.env['ir.model.fields']._get(model, name)

    def widget(self, **values):
        return self.env['dashboard.widget'].create({
            'board_id': self.board.id,
            'name': values.pop('name', 'A widget'),
            'model_id': self.partner_model,
            **values,
        })

    # --- Numbers ----------------------------------------------------------

    def test_a_tile_counts_records(self):
        widget = self.widget(kind='tile', measure='count',
                             domain="[('name', 'in', ['Alpha', 'Beta', 'Gamma'])]")
        self.assertEqual(widget._render_one()['value'], 3)

    def test_a_tile_can_sum_a_field(self):
        widget = self.widget(
            kind='tile', measure='sum',
            measure_field_id=self.field('res.partner', 'partner_latitude').id)
        self.assertIsNotNone(widget._render_one()['value'])

    def test_a_measure_other_than_count_needs_a_field(self):
        with self.assertRaises(ValidationError):
            self.widget(kind='tile', measure='sum')

    # --- Grouping ---------------------------------------------------------

    def test_a_chart_needs_something_to_group_by(self):
        with self.assertRaises(ValidationError):
            self.widget(kind='bar')

    def test_a_many2one_group_shows_names_not_ids(self):
        widget = self.widget(
            kind='bar', group_field_id=self.field('res.partner', 'country_id').id,
            domain="[('name', 'in', ['Alpha', 'Beta'])]")
        figures = widget._render_one()
        self.assertIn(self.country.display_name, figures['labels'])

    def test_a_selection_group_shows_labels_not_stored_values(self):
        """The single most common way a dashboard looks wrong: a status column
        reading 'draft' where every other screen says 'Quotation'."""
        widget = self.widget(
            kind='bar', group_field_id=self.field('res.partner', 'type').id,
            domain="[('name', 'in', ['Alpha', 'Beta'])]")
        labels = widget._render_one()['labels']
        self.assertIn('Contact', labels)
        self.assertNotIn('contact', labels)

    def test_an_empty_group_is_named_rather_than_blank(self):
        widget = self.widget(
            kind='bar', group_field_id=self.field('res.partner', 'country_id').id,
            domain="[('name', '=', 'Gamma')]")
        self.assertEqual(widget._render_one()['labels'], ['None'])

    def test_a_date_group_is_formatted_by_its_interval(self):
        widget = self.widget(
            kind='line',
            group_field_id=self.field('res.partner', 'create_date').id,
            group_interval='month')
        for label in widget._render_one()['labels']:
            self.assertRegex(label, r'^\d{4}-\d{2}$')

    def test_the_group_limit_is_applied(self):
        widget = self.widget(
            kind='bar', group_field_id=self.field('res.partner', 'name').id,
            limit=2)
        self.assertLessEqual(len(widget._render_one()['labels']), 2)

    def test_a_limit_outside_the_range_is_refused(self):
        with self.assertRaises(ValidationError):
            self.widget(kind='tile', limit=0)
        with self.assertRaises(ValidationError):
            self.widget(kind='tile', limit=10_000)

    # --- Lists ------------------------------------------------------------

    def test_a_list_returns_its_columns(self):
        widget = self.widget(kind='list', limit=5, column_ids=[
            (0, 0, {'field_id': self.field('res.partner', 'name').id}),
            (0, 0, {'field_id': self.field('res.partner', 'email').id}),
        ])
        figures = widget._render_one()
        self.assertEqual([c['name'] for c in figures['columns']],
                         ['name', 'email'])
        self.assertTrue(figures['rows'])

    def test_a_list_with_no_columns_says_so_on_the_widget(self):
        widget = self.widget(kind='list')
        self.assertIn('at least one column', widget._render_one()['error'])

    def test_a_selection_cell_shows_its_label(self):
        """The same defect as the chart labels, living in a second place.
        read() resolves a many2one and leaves a selection as its stored value,
        so a status column read 'contact' where every other screen says
        'Contact'."""
        widget = self.widget(kind='list', limit=1,
                             domain="[('name', '=', 'Alpha')]",
                             column_ids=[(0, 0, {
                                 'field_id': self.field('res.partner',
                                                        'type').id})])
        self.assertEqual(widget._render_one()['rows'][0][0], 'Contact')

    def test_a_numeric_column_says_it_is_numeric(self):
        """So the client can right-align it and format the thousands."""
        widget = self.widget(kind='list', limit=1, column_ids=[
            (0, 0, {'field_id': self.field('res.partner', 'name').id,
                    'sequence': 10}),
            (0, 0, {'field_id': self.field('res.partner',
                                           'partner_latitude').id,
                    'sequence': 20}),
        ])
        columns = widget._render_one()['columns']
        self.assertFalse(columns[0]['numeric'])
        self.assertTrue(columns[1]['numeric'])

    def test_a_boolean_cell_reads_as_yes_or_no(self):
        widget = self.widget(kind='list', limit=1,
                             domain="[('name', '=', 'Alpha')]",
                             column_ids=[(0, 0, {
                                 'field_id': self.field('res.partner',
                                                        'active').id})])
        self.assertIn(widget._render_one()['rows'][0][0], ('Yes', 'No'))

    def test_a_many2one_cell_shows_its_name(self):
        widget = self.widget(kind='list', limit=1,
                             domain="[('name', '=', 'Alpha')]",
                             column_ids=[(0, 0, {
                                 'field_id': self.field('res.partner',
                                                        'country_id').id})])
        self.assertEqual(widget._render_one()['rows'][0][0],
                         self.country.display_name)

    # --- Domains ----------------------------------------------------------

    def test_a_domain_that_is_not_a_list_is_refused(self):
        with self.assertRaises(ValidationError):
            self.widget(kind='tile', domain="'not a domain'")

    def test_a_domain_that_does_not_parse_is_refused_when_saved(self):
        with self.assertRaises(ValidationError):
            self.widget(kind='tile', domain="[('name', '=',]")

    def test_a_domain_cannot_carry_code(self):
        """safe_eval, not eval. A domain is data."""
        with self.assertRaises(ValidationError):
            self.widget(kind='tile', domain="__import__('os').system('true')")

    def test_removing_a_measured_field_breaks_the_widget_and_does_not_delete_it(self):
        """A widget whose measured field has gone is broken, not meaningless.

        With ondelete='cascade' on the field pointer, renaming one column of a
        generated model would silently delete half a dashboard, with nothing
        left to tell anybody it had existed. It survives, and says so on its own
        tile where somebody can fix it.
        """
        custom = self.env['ir.model.fields'].create({
            'name': 'x_dd_temporary',
            'field_description': 'Temporary',
            'ttype': 'float',
            'model_id': self.partner_model,
            'model': 'res.partner',
            'state': 'manual',
            'store': True,
        })
        widget = self.widget(kind='tile', measure='sum',
                             measure_field_id=custom.id)
        custom.unlink()
        widget.invalidate_recordset()

        self.assertTrue(widget.exists(), "the widget must survive")
        self.assertFalse(widget.measure_field_id)
        self.assertTrue(widget._render_one()['error'])

    def test_a_widget_whose_field_vanished_fails_alone(self):
        """One broken tile beats an error page - and it says what is wrong."""
        widget = self.widget(kind='tile')
        widget.invalidate_recordset()
        self.env.cr.execute(
            "UPDATE dashboard_widget SET domain = %s WHERE id = %s",
            ("[('not_a_field', '=', 1)]", widget.id))
        widget.invalidate_recordset()
        rendered = widget._render_one()
        self.assertTrue(rendered['error'])
        self.assertEqual(rendered['id'], widget.id)

    # --- Periods ----------------------------------------------------------

    def test_without_a_date_field_the_period_is_ignored(self):
        widget = self.widget(kind='tile',
                             domain="[('name', 'in', ['Alpha', 'Beta'])]")
        self.assertEqual(widget._render_one(period='last_year')['value'],
                         widget._render_one(period='today')['value'])

    def test_with_a_date_field_the_period_applies(self):
        widget = self.widget(
            kind='tile', date_field_id=self.field('res.partner', 'create_date').id,
            domain="[('name', 'in', ['Alpha', 'Beta'])]")
        self.assertEqual(widget._render_one(period='today')['value'], 2)
        self.assertEqual(widget._render_one(period='last_year')['value'], 0)

    def test_a_pinned_period_ignores_the_dashboard(self):
        widget = self.widget(
            kind='tile', date_field_id=self.field('res.partner', 'create_date').id,
            period='today', domain="[('name', 'in', ['Alpha', 'Beta'])]")
        self.assertEqual(widget._render_one(period='last_year')['value'], 2)

    def test_a_comparison_reports_the_previous_period(self):
        widget = self.widget(
            kind='kpi', compare=True, period='today',
            date_field_id=self.field('res.partner', 'create_date').id,
            domain="[('name', 'in', ['Alpha', 'Beta'])]")
        figures = widget._render_one()
        self.assertEqual(figures['value'], 2)
        self.assertEqual(figures['previous'], 0)

    def test_a_subtitle_says_what_the_number_is(self):
        widget = self.widget(
            kind='tile', measure='count', period='this_month',
            date_field_id=self.field('res.partner', 'create_date').id)
        self.assertIn('This Month', widget._render_one()['subtitle'])

    # --- Filters ----------------------------------------------------------

    def test_a_dashboard_filter_narrows_a_widget(self):
        widget = self.widget(kind='tile',
                             domain="[('name', 'in', ['Alpha', 'Beta'])]")
        narrow = self.env['dashboard.filter'].create({
            'board_id': self.board.id,
            'name': 'Alpha only',
            'model_name': 'res.partner',
            'domain': "[('name', '=', 'Alpha')]",
        })
        self.assertEqual(widget._render_one(filter_ids=[narrow.id])['value'], 1)

    def test_a_filter_for_another_model_is_ignored(self):
        widget = self.widget(kind='tile',
                             domain="[('name', 'in', ['Alpha', 'Beta'])]")
        other = self.env['dashboard.filter'].create({
            'board_id': self.board.id,
            'name': 'Users',
            'model_name': 'res.users',
            'domain': "[('login', '=', 'admin')]",
        })
        self.assertEqual(widget._render_one(filter_ids=[other.id])['value'], 2)

    def test_a_filter_from_another_dashboard_is_ignored(self):
        """Otherwise a filter id from the browser reaches across dashboards."""
        widget = self.widget(kind='tile',
                             domain="[('name', 'in', ['Alpha', 'Beta'])]")
        elsewhere = self.env['dashboard.board'].create({'name': 'Elsewhere'})
        foreign = self.env['dashboard.filter'].create({
            'board_id': elsewhere.id, 'name': 'Alpha only',
            'domain': "[('name', '=', 'Alpha')]",
        })
        self.assertEqual(widget._render_one(filter_ids=[foreign.id])['value'], 2)

    # --- Click-through ----------------------------------------------------

    def test_clicking_a_widget_returns_an_action_the_client_can_open(self):
        """`views` as well as `view_mode`. 19.0's action service maps over
        action.views without checking it exists, so a dictionary carrying only
        view_mode - which every older Odoo accepted - fails in the browser and
        nothing appears at all. The server-side suite cannot see that, so this
        asserts the shape the client needs."""
        widget = self.widget(kind='tile',
                             domain="[('name', 'in', ['Alpha', 'Beta'])]")
        action = widget.action_open_records()
        self.assertEqual(action['type'], 'ir.actions.act_window')
        self.assertEqual(action['res_model'], 'res.partner')
        self.assertIn('views', action)
        self.assertTrue(all(isinstance(entry, list) and len(entry) == 2
                            for entry in action['views']))

    def test_the_click_through_domain_carries_the_period_and_filters(self):
        widget = self.widget(
            kind='tile', period='today',
            date_field_id=self.field('res.partner', 'create_date').id)
        narrow = self.env['dashboard.filter'].create({
            'board_id': self.board.id, 'name': 'Alpha only',
            'domain': "[('name', '=', 'Alpha')]",
        })
        domain = widget.action_open_records(filter_ids=[narrow.id])['domain']
        self.assertIn(('name', '=', 'Alpha'), domain)
        self.assertTrue([term for term in domain
                         if isinstance(term, tuple) and term[0] == 'create_date'])

    def test_a_widget_that_does_not_open_records_refuses(self):
        widget = self.widget(kind='tile', click_through=False)
        with self.assertRaises(UserError):
            widget.action_open_records()

    # --- The dashboard as a whole ----------------------------------------

    def test_load_board_returns_the_widgets_and_the_periods(self):
        self.widget(kind='tile')
        payload = self.env['dashboard.board'].load_board(self.board.id)
        self.assertEqual(payload['id'], self.board.id)
        self.assertTrue(payload['widgets'])
        self.assertTrue(payload['periods'])
        self.assertTrue(payload['can_design'])

    def test_an_archived_widget_is_not_loaded(self):
        widget = self.widget(kind='tile')
        widget.active = False
        payload = self.env['dashboard.board'].load_board(self.board.id)
        self.assertFalse([w for w in payload['widgets'] if w['id'] == widget.id])
