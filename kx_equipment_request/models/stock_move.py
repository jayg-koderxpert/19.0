from odoo import api, fields, models


class StockMove(models.Model):
    _inherit = 'stock.move'

    equipment_request_line_id = fields.Many2one(
        'equipment.request.line', string='Equipment Request Item', index='btree_not_null',
        readonly=True, copy=False, ondelete='set null')

    def _prepare_move_split_vals(self, qty):
        vals = super()._prepare_move_split_vals(qty)
        # A backorder keeps serving the same request item.
        if self.equipment_request_line_id:
            vals['equipment_request_line_id'] = self.equipment_request_line_id.id
        return vals

    def _action_done(self, cancel_backorder=False):
        moves = super()._action_done(cancel_backorder=cancel_backorder)
        self._sync_equipment_requests()
        return moves

    def _action_cancel(self):
        res = super()._action_cancel()
        self._sync_equipment_requests()
        return res

    def _sync_equipment_requests(self):
        requests = self.sudo().equipment_request_line_id.request_id
        if requests:
            requests._sync_delivery()


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    equipment_request_id = fields.Many2one(
        'equipment.request', string='Equipment Request', compute='_compute_equipment_request_id',
        store=True, index='btree_not_null')

    @api.depends('move_ids.equipment_request_line_id')
    def _compute_equipment_request_id(self):
        for picking in self:
            picking.equipment_request_id = picking.move_ids.equipment_request_line_id.request_id[:1]
