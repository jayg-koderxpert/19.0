from unittest.mock import patch

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged

from .common import EquipmentCase


@tagged('post_install', '-at_install')
class TestStockIssue(EquipmentCase):

    def _stock_request(self, headsets=2, cables=1):
        lines = [{'kind': 'stock', 'product_id': self.headset.id, 'quantity': headsets}]
        if cables:
            lines.append({'kind': 'stock', 'product_id': self.cable.id, 'quantity': cables})
        # Read as the IT officer, who also holds Inventory / User.
        return self._approved(lines=lines).with_user(self.user_it)

    def _validate(self, picking, quantities=None, backorder=None):
        """Validate like a warehouse user; ``backorder`` answers the
        backorder question (True: create it, False: no backorder)."""
        picking = picking.with_user(self.user_it)
        for move in picking.move_ids:
            qty = (quantities or {}).get(move.product_id, move.product_uom_qty)
            move.quantity = qty
            move.picked = True
        result = picking.button_validate()
        if isinstance(result, dict) and result.get('res_model') == 'stock.backorder.confirmation':
            wizard = Form(self.env['stock.backorder.confirmation'].with_user(self.user_it).with_context(
                result['context'])).save()
            if backorder:
                wizard.process()
            else:
                wizard.process_cancel_backorder()
        return picking

    def test_issue_creates_one_confirmed_internal_transfer(self):
        request = self._stock_request()
        self.assertTrue(request.with_user(self.user_it).can_issue_stock)
        self.assertTrue(request.has_pending_stock)
        self.assertEqual(request.line_ids[0].with_user(self.user_dev).availability, '10 Units on hand')
        request.with_user(self.user_it).action_issue_stock()
        picking = request.picking_ids
        self.assertEqual(len(picking), 1)
        self.assertEqual(picking.picking_type_id.code, 'internal')
        self.assertEqual(picking.picking_type_id, self.warehouse.int_type_id)
        self.assertIn(picking.state, ('assigned', 'confirmed'))
        self.assertEqual(picking.origin, request.name)
        self.assertEqual(picking.partner_id, self.emp_dev.work_contact_id)
        self.assertEqual(picking.location_id, self.stock_location)
        self.assertEqual(picking.location_dest_id, self.policy.issue_location_id)
        self.assertEqual(picking.location_dest_id.name, 'Issued to employees')
        self.assertEqual(picking.location_dest_id.location_id, self.warehouse.view_location_id)
        self.assertEqual(len(picking.move_ids), 2)
        self.assertFalse(request.has_pending_stock)
        self.assertEqual(set(request.line_ids.mapped('state')), {'pending'})
        self.assertEqual(request.picking_count, 1)

        self._validate(picking)
        self.assertEqual(picking.state, 'done')
        self.assertEqual(request.line_ids.mapped('state'), ['fulfilled', 'fulfilled'])
        self.assertEqual(request.line_ids.mapped('issued_qty'), [2.0, 1.0])
        self.assertEqual(request.state, 'delivered')
        self.assertEqual(self.headset.with_context(location=self.policy.issue_location_id.id).qty_available, 2)

    def test_issue_needs_inventory_rights(self):
        request = self._stock_request(cables=0)
        self.assertFalse(request.with_user(self.user_it_nostock).can_issue_stock)
        with self.assertRaisesRegex(AccessError, 'Inventory / User'):
            request.with_user(self.user_it_nostock).action_issue_stock()
        with self.assertRaises(AccessError):
            request.with_user(self.user_manager).action_issue_stock()
        self.assertFalse(request.picking_ids)

    def test_partial_validation_with_backorder(self):
        request = self._stock_request(headsets=5, cables=0)
        request.with_user(self.user_it).action_issue_stock()
        line = request.line_ids
        self._validate(request.picking_ids, {self.headset: 3}, backorder=True)
        self.assertEqual(line.issued_qty, 3)
        self.assertEqual(line.state, 'pending')
        self.assertEqual(request.state, 'approved')
        backorder = request.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
        self.assertEqual(len(backorder), 1, 'the backorder stays linked to the request')
        self.assertEqual(backorder.move_ids.equipment_request_line_id, line)
        self.assertFalse(request.has_pending_stock)
        self._validate(backorder)
        self.assertEqual(line.issued_qty, 5)
        self.assertEqual(line.state, 'fulfilled')
        self.assertEqual(request.state, 'delivered')

    def test_cancelled_backorder_leaves_the_rest_pending(self):
        request = self._stock_request(headsets=5, cables=0)
        request.with_user(self.user_it).action_issue_stock()
        line = request.line_ids
        self._validate(request.picking_ids, {self.headset: 3}, backorder=False)
        self.assertEqual(line.issued_qty, 3)
        self.assertEqual(line.remaining_qty, 2)
        self.assertEqual(line.state, 'pending')
        self.assertTrue(request.has_pending_stock)
        # Issue the remaining two on a second transfer.
        request.with_user(self.user_it).action_issue_stock()
        second = request.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
        self.assertEqual(second.move_ids.product_uom_qty, 2)
        second.with_user(self.user_it).action_cancel()
        self.assertEqual(line.state, 'pending')
        # Or close the line with what was issued.
        self._record_outcome(line, 'not_provided', note='Only three in stock this month.')
        self.assertEqual(line.state, 'fulfilled')
        self.assertEqual(line.resolution, 'provided')
        self.assertEqual(request.state, 'delivered')

    def test_cancelled_transfer_returns_lines_to_pending(self):
        request = self._stock_request(cables=0)
        request.with_user(self.user_it).action_issue_stock()
        line = request.line_ids
        with self.assertRaisesRegex(UserError, 'still open'):
            line.with_user(self.user_it).action_open_not_provided()
        with self.assertRaisesRegex(UserError, 'no stock items left'):
            request.with_user(self.user_it).action_issue_stock()
        request.picking_ids.with_user(self.user_it).action_cancel()
        self.assertEqual(line.state, 'pending')
        self.assertTrue(request.has_pending_stock)
        request.with_user(self.user_it).action_issue_stock()
        self.assertEqual(len(request.picking_ids), 2)

    def test_cancelling_the_request_cancels_its_open_transfer(self):
        request = self._stock_request(cables=0)
        request.with_user(self.user_it).action_issue_stock()
        picking = request.picking_ids
        request.with_user(self.user_it_nostock).action_cancel()
        self.assertEqual(request.state, 'cancelled')
        self.assertEqual(picking.state, 'cancel')

    def test_stock_line_checks(self):
        with self.assertRaisesRegex(ValidationError, 'not tracked in inventory'):
            self._request(self.user_dev, lines=[{'kind': 'stock', 'product_id': self.service.id}])
        with self.assertRaisesRegex(ValidationError, 'Choose the product'):
            self._request(self.user_dev, lines=[{'kind': 'stock'}])
        with self.assertRaisesRegex(ValidationError, 'greater than zero'):
            self._request(self.user_dev, lines=[{'kind': 'stock', 'product_id': self.headset.id, 'quantity': 0}])
        request = self._request(self.user_dev, lines=[{'kind': 'stock', 'product_id': self.cable.id}])
        self.assertEqual(request.line_ids.uom_id, self.cable.uom_id)

    def test_missing_warehouse_names_the_setting(self):
        request = self._stock_request(cables=0)
        Policy = type(self.env['equipment.request.policy'])
        with patch.object(Policy, '_first_warehouse', lambda self: self.env['stock.warehouse']), \
                self.assertRaisesRegex(UserError, 'Operation Type for Stock Issues'):
            request.with_user(self.user_it).action_issue_stock()

    def test_policy_operation_type_and_locations_are_used(self):
        shelf = self.env['stock.location'].create({
            'name': 'IT Shelf', 'usage': 'internal', 'location_id': self.stock_location.id})
        handed = self.env['stock.location'].create({
            'name': 'With staff', 'usage': 'internal', 'location_id': self.warehouse.view_location_id.id})
        self.env['stock.quant']._update_available_quantity(self.headset, shelf, 4)
        self.policy.write({'source_location_id': shelf.id, 'issue_location_id': handed.id})
        request = self._stock_request(cables=0)
        self.assertEqual(request.line_ids.with_user(self.user_dev).availability, '4 Units on hand')
        request.with_user(self.user_it).action_issue_stock()
        self.assertEqual(request.picking_ids.location_id, shelf)
        self.assertEqual(request.picking_ids.location_dest_id, handed)
        with self.assertRaises(ValidationError):
            self.policy.picking_type_id = self.warehouse.out_type_id
