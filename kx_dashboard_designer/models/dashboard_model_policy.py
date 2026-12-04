import fnmatch

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .domain_tools import DENIED_PATTERNS, MAIL_ALLOWED, OWN_PREFIX


class DashboardModelPolicy(models.Model):
    """An administrator's exception to the model deny-list.

    The deny-list lives in code (``domain_tools.DENIED_PATTERNS``): technical
    tables, security-sensitive tables and mail plumbing. Sometimes a company
    really does want, say, a count of attachments on a wall. An administrator
    adds the model here and dashboards may read it - still as each reader, so
    the model's own access rules decide what anybody sees.

    The model is a selection over the registry rather than a link to
    ``ir.model``: ordinary employees, and therefore dashboard administrators
    who are not Odoo administrators, cannot read ``ir.model`` at all.
    """

    _name = 'dashboard.model.policy'
    _description = 'Dashboard Model Exception'
    _order = 'model_name'

    model_name = fields.Selection(
        selection='_selection_models', string='Model', required=True,
        help="A model the dashboard deny-list would refuse, allowed anyway.")
    note = fields.Char(string='Why',
                       help="Why this exception exists, for whoever reviews it next.")

    _model_uniq = models.Constraint(
        'unique(model_name)', "That model already has an exception.")

    @api.model
    def _selection_models(self):
        """Every model the deny-list refuses and an exception could open.

        Transient, abstract and this module's own models are not offered:
        those are refused whatever this table says.
        """
        names = []
        for name, model in self.env.registry.items():
            if model._transient or model._abstract or name.startswith(OWN_PREFIX):
                continue
            if name in MAIL_ALLOWED:
                continue
            if any(fnmatch.fnmatchcase(name, pattern) for pattern in DENIED_PATTERNS):
                names.append((name, '%s (%s)' % (model._description or name, name)))
        return sorted(names, key=lambda pair: pair[0])

    @api.constrains('model_name')
    def _check_model_name(self):
        for record in self:
            model = self.env.registry.get(record.model_name)
            if model is None or model._transient or model._abstract \
                    or record.model_name.startswith(OWN_PREFIX):
                raise ValidationError(_(
                    "%(model)s cannot be opened to dashboards.",
                    model=record.model_name))
