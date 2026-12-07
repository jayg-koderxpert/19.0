from . import models
from . import wizard


def _post_init_link_policy(env):
    """Give the shipped policy a journal for clearing entries.

    The policy record is data, but which miscellaneous journal a company uses
    is not known until its chart of accounts exists, so it is looked up here.
    A company that installs its chart later sets it on the policy form.
    """
    for policy in env['hr.expense.advance.policy'].search([('clearing_journal_id', '=', False)]):
        policy.clearing_journal_id = env['account.journal'].search([
            *env['account.journal']._check_company_domain(policy.company_id),
            ('type', '=', 'general'),
        ], limit=1)
