"""Domains and the model policy, in one place each.

Two questions every widget and every filter asks, answered once:

* **What does this domain text mean?** ``eval_domain`` is the module's only
  call to ``safe_eval``. It gets the same small context Odoo's own saved
  filters get (the user, their companies, ``context_today`` and the date
  helpers), so a domain copied from a core filter works here unchanged. A
  domain is data; ``safe_eval`` reads it as data, and nothing in this module
  ever evaluates anything else.

* **May a dashboard read this model at all?** ``policy_refusal`` answers it
  from a deny-list kept in code, with exceptions an administrator may add
  (``dashboard.model.policy``). It is enforced on the server, on create, write
  and import, and again when a widget is drawn - never only by the form's
  dropdown, which an RPC call does not go through.
"""

import fnmatch

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.fields import Domain
from odoo.tools.safe_eval import datetime as safe_datetime
from odoo.tools.safe_eval import safe_eval

#: Models no dashboard may read, whoever asks. Glob patterns, matched on the
#: technical name. Three kinds of thing are here: the technical tables of the
#: framework (ir.*, bus.*, base_import.*, web_tour.*), the security-sensitive
#: ones (API keys, devices, login logs, authentication), and the mail
#: internals - a count of outgoing e-mails or of notifications is not a
#: business figure and can say more than it should.
DENIED_PATTERNS = (
    'ir.*',
    'res.users.log',
    'res.users.apikeys*',
    'res.device*',
    'bus.*',
    'base_import.*',
    'web_tour.*',
    'iap.*',
    'auth_*',
    'auth.*',
    'mail.*',
)

#: The two mail models that are business data rather than plumbing.
MAIL_ALLOWED = frozenset({'mail.activity', 'mail.message'})

#: This module's own tables. A dashboard about dashboards would show their
#: definitions - the very thing the record rules keep to each audience.
OWN_PREFIX = 'dashboard.'


def policy_exceptions(env):
    """The models an administrator has opened to dashboards."""
    return set(env['dashboard.model.policy'].search([]).mapped('model_name'))


def policy_refusal(env, model_name, exceptions=None):
    """``None`` when a dashboard may read ``model_name``, else the reason.

    Transient and abstract models are refused outright: neither holds data a
    dashboard could aggregate. Manual ``x_`` models (including the ones a
    report builder generates) are ordinary models and are allowed.
    """
    if not model_name:
        return env._("No model is set.")
    model = env.registry.get(model_name)
    if model is None:
        return env._("%(model)s is not installed in this database.", model=model_name)
    if model._transient or model._abstract:
        return env._("%(model)s holds no stored records a dashboard could count.",
                 model=model_name)
    if model_name.startswith(OWN_PREFIX):
        return env._("Dashboards cannot be built over the dashboard designer's own "
                 "tables.")
    denied = (model_name not in MAIL_ALLOWED
              and any(fnmatch.fnmatchcase(model_name, pattern)
                      for pattern in DENIED_PATTERNS))
    if denied and exceptions is None:
        exceptions = policy_exceptions(env)
    if denied and model_name not in exceptions:
        return env._("%(model)s is not allowed by the dashboard model policy. An "
                 "administrator can add an exception under Configuration > "
                 "Model Policy.", model=model_name)
    return None


def allowed_model_names(env):
    """Every installed model a dashboard may read, for the form's picker."""
    exceptions = policy_exceptions(env)
    return [name for name in env.registry
            if policy_refusal(env, name, exceptions) is None]


def may_read_model(env, model_name):
    """Whether the current user may read ``model_name`` at all - Odoo's own
    access rights, asked as that user (record rules decide which records)."""
    return env['ir.model.access'].check(model_name, 'read', raise_exception=False)


def readable_model_names(env):
    """The models a designer may build on: allowed by the policy *and* readable
    by the designer. What the widget form's model picker offers."""
    return [name for name in allowed_model_names(env)
            if may_read_model(env, name)]


def check_model_readable(env, model_name):
    if not may_read_model(env, model_name):
        raise ValidationError(env._(
            "You cannot read %(model)s yourself, so you cannot build a widget "
            "on it.", model=model_name))


def check_model_allowed(env, model_name):
    reason = policy_refusal(env, model_name)
    if reason:
        raise ValidationError(reason)


def eval_context(env):
    """What a domain may refer to - the context of Odoo's own saved filters."""
    return {
        'uid': env.uid,
        'user': env.user.with_context({}),
        'company_id': env.company.id,
        'company_ids': env.companies.ids,
        'context_today': lambda: fields.Date.context_today(env.user),
        'datetime': safe_datetime,
        'relativedelta': relativedelta,
    }


def eval_domain(env, text, label='?'):
    """Domain text, read as data. The module's one ``safe_eval``."""
    text = (text or '').strip() or '[]'
    try:
        parsed = safe_eval(text, eval_context(env))
    except Exception as error:
        raise ValidationError(env._(
            "The filter on %(name)s could not be read.\n\n%(error)s",
            name=label, error=error)) from error
    if not isinstance(parsed, (list, tuple)):
        raise ValidationError(env._(
            "The filter on %(name)s must be a domain, in square brackets.",
            name=label))
    return list(parsed)


def validate_domain(env, domain, model_name, label='?'):
    """Refuse a domain that does not fit ``model_name``.

    ``Domain.validate`` walks every condition against the model's fields, so an
    unknown field or an operator a field cannot take is refused when the
    widget is saved - with the field's name in the message - rather than on
    every reader's screen afterwards.
    """
    if model_name not in env:
        return
    try:
        Domain(domain).validate(env[model_name])
    except (ValueError, TypeError, KeyError) as error:
        raise ValidationError(env._(
            "The filter on %(name)s does not fit %(model)s: %(error)s",
            name=label, model=model_name, error=error)) from error
