"""Arrange mode on the server: the stale-layout check, overwrite, placement
(spec 4.3, 4.8; M10)."""

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import DashboardCase


@tagged('post_install', '-at_install')
class TestLayout(DashboardCase):

    def save(self, user, layout=(), revision=None, force=False, board=None):
        return self.env['dashboard.board'].with_user(user).save_layout(
            (board or self.d1).id, list(layout), revision, force)

    def test_a_new_dashboard_starts_at_revision_one(self):
        self.assertEqual(self.d1.layout_revision, 1)
        self.assertEqual(self.env['dashboard.board'].with_user(
            self.reader_group).load_board(self.d1.id)['layout_revision'], 1)

    def test_each_save_moves_the_revision_on(self):
        result = self.save(self.owner, revision=1)
        self.assertEqual(result, {'saved': True, 'stale': False, 'revision': 2})
        self.assertEqual(self.save(self.editor, revision=2)['revision'], 3)

    def test_a_save_from_an_older_copy_is_refused_as_stale(self):
        widget = self.d1.widget_ids[0]
        self.save(self.owner, revision=1)                       # owner saves first
        before = (widget.column, widget.row)
        result = self.save(self.editor, [{'id': widget.id, 'column': 6, 'row': 30,
                                          'width': 3, 'height': 4}], revision=1)
        self.assertEqual(result, {'saved': False, 'stale': True, 'revision': 2})
        self.assertEqual((widget.column, widget.row), before, "nothing was written")
        self.assertEqual(self.d1.layout_revision, 2)

    def test_an_editor_may_overwrite_a_newer_layout(self):
        widget = self.d1.widget_ids[0]
        self.save(self.owner, revision=1)
        result = self.save(self.editor, [{'id': widget.id, 'column': 6, 'row': 30,
                                          'width': 3, 'height': 4}],
                           revision=1, force=True)
        self.assertTrue(result['saved'])
        self.assertEqual(result['revision'], 3)
        self.assertEqual((widget.column, widget.row), (6, 30))

    def test_nobody_else_may_overwrite(self):
        for user in (self.reader_group, self.other_designer, self.outsider):
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                self.save(user, revision=1, force=True)
        self.assertEqual(self.d1.layout_revision, 1)

    def test_a_1_0_0_caller_without_a_revision_still_saves(self):
        result = self.env['dashboard.board'].with_user(self.owner).save_layout(
            self.d1.id, [])
        self.assertTrue(result['saved'])

    def test_the_revision_must_be_a_number(self):
        with self.assertRaises(UserError):
            self.save(self.owner, revision='1')

    def test_compaction_still_applies_to_a_forced_save(self):
        first, second = self.d2.widget_ids[:2]
        self.save(self.owner, [
            {'id': first.id, 'column': 0, 'row': 0, 'width': 6, 'height': 4},
            {'id': second.id, 'column': 0, 'row': 0, 'width': 6, 'height': 4},
        ], revision=1, force=True, board=self.d2)
        self.assertNotEqual(first.row, second.row)

    # --- placing a widget added from the dashboard -------------------------

    def test_a_widget_added_from_the_dashboard_lands_in_the_first_free_slot(self):
        board = self.env['dashboard.board'].create({
            'name': 'Placement', 'user_id': self.owner.id})
        Widget = self.env['dashboard.widget'].with_user(self.owner)
        tile = Widget.create({'board_id': board.id, 'name': 'T', 'kind': 'tile',
                              'model_id': self.partner_model, 'column': 0, 'row': 0,
                              'width': 12, 'height': 2})
        placed = Widget.with_context(dashboard_designer_place=True).create({
            'board_id': board.id, 'name': 'Chart', 'kind': 'bar',
            'model_id': self.partner_model, 'column': 0, 'row': 0,
            'group_field_id': self._field('res.partner', 'type').id})
        self.assertEqual((placed.column, placed.row, placed.width, placed.height),
                         (0, tile.height, 6, 7))
        second = Widget.with_context(dashboard_designer_place=True).create({
            'board_id': board.id, 'name': 'Tile 2', 'kind': 'tile',
            'model_id': self.partner_model})
        self.assertEqual((second.column, second.row, second.width, second.height),
                         (6, 2, 3, 3))

    # --- shown as another kind (1.1.9) -------------------------------------

    def _kind_board(self):
        board = self.env['dashboard.board'].create({
            'name': 'Kinds', 'user_id': self.owner.id})
        Widget = self.env['dashboard.widget'].with_user(self.owner).with_context(
            dashboard_designer_place=True)
        kpi = Widget.create({'board_id': board.id, 'name': 'K', 'kind': 'kpi',
                             'model_id': self.partner_model})
        tile = Widget.create({'board_id': board.id, 'name': 'T', 'kind': 'tile',
                              'model_id': self.partner_model})
        return board, kpi.with_context(dashboard_designer_place=False), tile

    def cell(self, widget):
        return (widget.column, widget.row, widget.width, widget.height)

    def test_a_kpi_turned_into_a_chart_gets_a_chart_sized_card(self):
        board, kpi, tile = self._kind_board()
        self.assertEqual(self.cell(kpi), (0, 0, 3, 4))
        self.assertEqual(self.cell(tile), (3, 0, 3, 3))
        revision = board.layout_revision
        kpi.write({'kind': 'bar', 'group_field_id': self._field('res.partner', 'type').id})
        # Where it was, at a chart's default size; the tile it now covers
        # moved down, and the layout revision moved on.
        self.assertEqual(self.cell(kpi), (0, 0, 6, 7))
        self.assertEqual(self.cell(tile), (3, 7, 3, 3))
        self.assertEqual(board.layout_revision, revision + 1)
        # And back: a KPI at the chart's default size is a KPI-sized card again.
        kpi.write({'kind': 'kpi', 'group_field_id': False})
        self.assertEqual(self.cell(kpi), (0, 0, 3, 4))

    def test_a_widget_sized_by_hand_keeps_its_size_grown_to_the_minimum(self):
        board, kpi, tile = self._kind_board()
        group = self._field('res.partner', 'type').id
        tile.write({'column': 6, 'row': 0, 'width': 5, 'height': 9})
        tile.write({'kind': 'bar', 'group_field_id': group})
        self.assertEqual(self.cell(tile), (6, 0, 5, 9), "big enough: kept as it is")
        kpi.write({'width': 2, 'height': 2})
        kpi.write({'kind': 'pie', 'group_field_id': group})
        self.assertEqual(self.cell(kpi), (0, 0, 4, 4), "grown to a chart's minimum")

    def test_a_kind_change_that_says_where_it_goes_is_left_alone(self):
        _board, kpi, _tile = self._kind_board()
        kpi.write({'kind': 'bar', 'group_field_id': self._field('res.partner', 'type').id,
                   'column': 0, 'row': 20, 'width': 5, 'height': 5})
        self.assertEqual(self.cell(kpi), (0, 20, 5, 5))

    def test_a_card_at_the_right_edge_moves_left_to_fit(self):
        _board, kpi, _tile = self._kind_board()
        kpi.write({'column': 9, 'row': 30})
        kpi.write({'kind': 'bar', 'group_field_id': self._field('res.partner', 'type').id})
        self.assertEqual(self.cell(kpi), (6, 30, 6, 7))

    def test_duplicate_on_this_dashboard(self):
        source = self.d1.widget_ids.filtered(lambda w: w.kind == 'list')
        copy_id = source.with_user(self.editor).action_duplicate_on_board()
        copy = self.env['dashboard.widget'].browse(copy_id)
        self.assertEqual(copy.board_id, self.d1)
        self.assertEqual(copy.name, '%s (copy)' % source.name)
        self.assertEqual(len(copy.column_ids), len(source.column_ids))
        others = (self.d1.widget_ids - copy)
        self.assertFalse([w for w in others
                          if w.column < copy.column + copy.width
                          and copy.column < w.column + w.width
                          and w.row < copy.row + copy.height
                          and copy.row < w.row + w.height
                          and w.active])

    def test_only_who_may_change_the_dashboard_duplicates_on_it(self):
        source = self.d1.widget_ids[0]
        for user in (self.reader_group, self.other_designer):
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                source.with_user(user).action_duplicate_on_board()


@tagged('post_install', '-at_install')
class TestFreePlacement(DashboardCase):
    """1.1.4: a saved layout is kept exactly - gaps and all - and "Compact
    blocks" is an option of the dashboard, saved with the layout."""

    def cells(self, board):
        return {w.id: (w.column, w.row, w.width, w.height) for w in board.widget_ids}

    def test_gaps_are_kept(self):
        widgets = self.d2.widget_ids.sorted('id')
        layout = [{'id': w.id, 'column': 0, 'row': i * 10, 'width': 3, 'height': 3}
                  for i, w in enumerate(widgets)]
        self.env['dashboard.board'].with_user(self.owner).save_layout(
            self.d2.id, layout, self.d2.layout_revision)
        for i, w in enumerate(widgets):
            self.assertEqual((w.column, w.row), (0, i * 10))

    def test_a_widget_nobody_moved_stays_put(self):
        """Only the moved widget is sent; the others keep their cells exactly."""
        # The fixture's widgets all sit at the corner, on top of each other:
        # lay them out side by side first, so the layout is a valid one.
        for i, widget in enumerate(self.d2.widget_ids.sorted('id')):
            widget.sudo().write({'column': i * 3, 'row': 0, 'width': 3, 'height': 4})
        before = self.cells(self.d2)
        moved = self.d2.widget_ids.sorted('id')[0]
        bottom = max(row + height for _c, row, _w, height in before.values())
        self.env['dashboard.board'].with_user(self.owner).save_layout(
            self.d2.id, [{'id': moved.id, 'column': 9, 'row': bottom + 2,
                          'width': 3, 'height': 3}], self.d2.layout_revision)
        after = self.cells(self.d2)
        for widget_id, cell in before.items():
            if widget_id != moved.id:
                self.assertEqual(after[widget_id], cell)
        self.assertEqual(after[moved.id], (9, bottom + 2, 3, 3))

    def test_compact_blocks_is_saved_with_the_layout(self):
        Board = self.env['dashboard.board'].with_user(self.owner)
        # On by default (1.1.7): blocks gravitate to the top-left.
        self.assertTrue(self.d2.layout_compact)
        Board.save_layout(self.d2.id, [], self.d2.layout_revision, False, layout_compact=False)
        self.assertFalse(self.d2.layout_compact)
        self.assertFalse(Board.load_board(self.d2.id)['layout_compact'])
        # Not given: left as it is.
        Board.save_layout(self.d2.id, [], self.d2.layout_revision)
        self.assertFalse(self.d2.layout_compact)

    def test_compact_blocks_needs_the_right_to_change_the_dashboard(self):
        with self.assertRaises(AccessError):
            self.env['dashboard.board'].with_user(self.reader_user).save_layout(
                self.d2.id, [], self.d2.layout_revision, False, layout_compact=True)
