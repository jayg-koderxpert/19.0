from odoo import api, fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    equipment_request_count = fields.Integer(
        string='Equipment Requests', compute='_compute_equipment_request_count')

    def _compute_equipment_request_count(self):
        counts = dict(self.env['equipment.request']._read_group(
            [('employee_id', 'in', self.ids)], ['employee_id'], ['__count']))
        for employee in self:
            employee.equipment_request_count = counts.get(employee, 0)

    def action_open_equipment_requests(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'kx_equipment_request.equipment_request_action_all')
        action['domain'] = [('employee_id', '=', self.id)]
        action['context'] = {'default_employee_id': self.id}
        return action

    def _equipment_request_approver(self):
        """The user who approves this employee's equipment requests: the
        manager's user, else the department manager's user, never the
        employee themself. Read through the public profile, which every
        internal user may read."""
        self.ensure_one()
        public = self.env['hr.employee.public']
        if not self.id:
            return self.env['res.users']
        profile = public.browse(self.id)
        candidates = [profile.parent_id.id, profile.department_id.manager_id.id]
        for manager in public.browse([c for c in candidates if c]):
            if manager.user_id and manager.user_id != profile.user_id:
                return manager.user_id
        return self.env['res.users']
