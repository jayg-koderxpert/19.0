# Runs inside `odoo-bin shell`: writes the active ir.rule set of the module's
# models to $DASHBOARD_DESIGNER_WORK/$DASHBOARD_DESIGNER_RULES_FILE, in a form two databases can compare.
import json
import os

rules = env['ir.rule'].with_context(active_test=False).search(
    [('model_id.model', '=like', 'dashboard.%')])
dump = sorted(
    [rule.model_id.model, ' '.join((rule.domain_force or '').split()),
     sorted(rule.groups.get_external_id().values()),
     [rule.perm_read, rule.perm_write, rule.perm_create, rule.perm_unlink],
     rule.active]
    for rule in rules)
with open(os.path.join(os.environ['DASHBOARD_DESIGNER_WORK'], os.environ['DASHBOARD_DESIGNER_RULES_FILE']), 'w') as handle:
    json.dump(dump, handle, indent=1)
print('DASHBOARD_DESIGNER_RULES_OK %s rules' % len(dump))
