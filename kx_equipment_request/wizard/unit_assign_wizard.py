from odoo import _, api, fields, models


class EquipmentRequestUnitAssignWizard(models.TransientModel):
    _name = 'equipment.request.unit.assign.wizard'
    _description = 'Hand Over a Register Unit'

    line_id = fields.Many2one('equipment.request.line', string='Item', required=True,
                              ondelete='cascade')
    employee_id = fields.Many2one(related='line_id.request_id.employee_id', string='Employee')
    company_id = fields.Many2one(related='line_id.request_id.company_id', string='Company')
    category_id = fields.Many2one(related='line_id.category_id', string='Category')
    description = fields.Char(related='line_id.description', string='Details')
    equipment_id = fields.Many2one(
        'maintenance.equipment', string='Unit to Hand Over', required=True,
        domain="[('category_id', '=', category_id), ('scrap_date', '=', False), "
               "('employee_id', '=', False), ('department_id', '=', False), "
               "('company_id', 'in', [company_id, False])]")
    unit_model = fields.Char(related='equipment_id.model', string='Model')
    unit_serial = fields.Char(related='equipment_id.serial_no', string='Serial Number')
    unit_location = fields.Char(compute='_compute_unit_details', string='Location')
    unit_warning = fields.Char(compute='_compute_unit_details')
    free_count = fields.Integer(compute='_compute_free_count', string='Free Units')

    replaced_equipment_id = fields.Many2one(related='line_id.replaced_equipment_id', string='Takes Back')
    replacement_reason = fields.Selection(related='line_id.replacement_reason', string='Why Replace')
    confirm_loss = fields.Boolean(
        string='I confirm the old unit is lost or stolen',
        help='The old unit is archived when the new one is handed over.')
    note = fields.Text(string='Handover Note')

    @api.depends('line_id')
    def _compute_free_count(self):
        units = self.env['maintenance.equipment']
        for wizard in self:
            line = wizard.line_id
            wizard.free_count = units.search_count(line._free_unit_domain(line.request_id.company_id)) if line else 0

    @api.depends('equipment_id')
    def _compute_unit_details(self):
        today = fields.Date.context_today(self)
        for wizard in self:
            unit = wizard.equipment_id
            location = unit._fields.get('location_id') and unit.location_id.display_name
            wizard.unit_location = location or False
            warnings = []
            if unit.warranty_date and unit.warranty_date < today:
                warnings.append(_('warranty expired on %s', unit.warranty_date))
            if unit.maintenance_open_count:
                warnings.append(_('%s maintenance request(s) still open', unit.maintenance_open_count))
            wizard.unit_warning = (_('Check before handing over: %s.', ', '.join(warnings))
                                   if warnings else False)

    def action_assign(self):
        self.ensure_one()
        self.line_id._assign_unit(self.equipment_id, note=self.note, confirm_loss=self.confirm_loss)
        return {'type': 'ir.actions.act_window_close'}
