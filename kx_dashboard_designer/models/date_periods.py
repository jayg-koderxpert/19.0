"""Relative periods, resolved to a pair of datetimes.

A dashboard's date filter says "this quarter" or "last 90 days"; a query needs
two timestamps. That translation is the whole of this module, and it is kept
apart from the ORM for two reasons: it is the part most likely to be wrong at a
boundary, and it is the part easiest to test if nothing else has to exist first.

Everything here works in the *user's* timezone and returns naive UTC, which is
what Odoo stores. "Today" for somebody in Auckland is not "today" for the
server, and a dashboard that disagrees with the user's own calendar is a
dashboard nobody trusts.

The pair is half-open - start inclusive, end exclusive - so consecutive periods
tile without overlapping and a record written at midnight belongs to exactly one
of them. Domains are built with ``>=`` and ``<``, never ``<=``.
"""

from datetime import date, datetime, time, timedelta

from dateutil.relativedelta import relativedelta

#: Selection for the period field, in the order a person would look for them.
#: The keys are deliberately readable: they end up in exported dashboards, and
#: 'this_quarter' survives a support conversation where 't_quarter' does not.
PERIOD_SELECTION = [
    ('all', 'All Time'),

    ('today', 'Today'),
    ('yesterday', 'Yesterday'),
    ('this_week', 'This Week'),
    ('this_month', 'This Month'),
    ('this_quarter', 'This Quarter'),
    ('this_year', 'This Year'),

    ('week_to_date', 'Week to Date'),
    ('month_to_date', 'Month to Date'),
    ('quarter_to_date', 'Quarter to Date'),
    ('year_to_date', 'Year to Date'),

    ('last_week', 'Last Week'),
    ('last_month', 'Last Month'),
    ('last_quarter', 'Last Quarter'),
    ('last_year', 'Last Year'),

    ('last_7_days', 'Last 7 Days'),
    ('last_30_days', 'Last 30 Days'),
    ('last_90_days', 'Last 90 Days'),
    ('last_365_days', 'Last 365 Days'),

    ('tomorrow', 'Tomorrow'),
    ('next_week', 'Next Week'),
    ('next_month', 'Next Month'),
    ('next_quarter', 'Next Quarter'),
    ('next_year', 'Next Year'),

    ('next_7_days', 'Next 7 Days'),
    ('next_30_days', 'Next 30 Days'),
    ('next_90_days', 'Next 90 Days'),

    ('past', 'Everything Before Now'),
    ('past_before_today', 'Everything Before Today'),
    ('future', 'Everything After Now'),
    ('future_from_tomorrow', 'Everything From Tomorrow'),

    ('custom', 'Between Two Dates'),
]

PERIOD_KEYS = [key for key, _label in PERIOD_SELECTION]

#: Periods whose answer depends on where the week begins. Odoo carries that on
#: the language, so the caller passes it in rather than this module assuming
#: Monday - which is right for most of the world and wrong for enough of it.
_WEEK_SENSITIVE = frozenset({'this_week', 'week_to_date', 'last_week',
                             'next_week'})


def _start_of_week(day, week_start):
    """The first day of ``day``'s week. ``week_start`` is 0 for Monday."""
    return day - timedelta(days=(day.weekday() - week_start) % 7)


def _start_of_quarter(day):
    return date(day.year, 3 * ((day.month - 1) // 3) + 1, 1)


def bounds(period, today, now=None, week_start=0):
    """Return ``(start, end)`` as naive dates, or ``None`` for no limit.

    ``start`` is inclusive and ``end`` exclusive, both as ``datetime`` in the
    caller's local sense; ``None`` in either position means unbounded on that
    side. ``today`` is the user's own current date and ``now`` their current
    time, which the caller works out - this module never asks the clock, so its
    answers are reproducible and its tests do not drift.
    """
    if period in ('all', 'custom'):
        return None, None
    if now is None:
        now = datetime.combine(today, time.min)

    midnight = datetime.combine(today, time.min)
    tomorrow = midnight + timedelta(days=1)

    if period == 'today':
        return midnight, tomorrow
    if period == 'yesterday':
        return midnight - timedelta(days=1), midnight
    if period == 'tomorrow':
        return tomorrow, tomorrow + timedelta(days=1)

    if period in _WEEK_SENSITIVE:
        week = datetime.combine(_start_of_week(today, week_start), time.min)
        if period == 'this_week':
            return week, week + timedelta(days=7)
        if period == 'week_to_date':
            return week, tomorrow
        if period == 'last_week':
            return week - timedelta(days=7), week
        if period == 'next_week':
            return week + timedelta(days=7), week + timedelta(days=14)

    if period in ('this_month', 'month_to_date', 'last_month', 'next_month'):
        first = datetime.combine(today.replace(day=1), time.min)
        if period == 'this_month':
            return first, first + relativedelta(months=1)
        if period == 'month_to_date':
            return first, tomorrow
        if period == 'last_month':
            return first - relativedelta(months=1), first
        return first + relativedelta(months=1), first + relativedelta(months=2)

    if period in ('this_quarter', 'quarter_to_date', 'last_quarter',
                  'next_quarter'):
        first = datetime.combine(_start_of_quarter(today), time.min)
        if period == 'this_quarter':
            return first, first + relativedelta(months=3)
        if period == 'quarter_to_date':
            return first, tomorrow
        if period == 'last_quarter':
            return first - relativedelta(months=3), first
        return first + relativedelta(months=3), first + relativedelta(months=6)

    if period in ('this_year', 'year_to_date', 'last_year', 'next_year'):
        first = datetime.combine(date(today.year, 1, 1), time.min)
        if period == 'this_year':
            return first, first + relativedelta(years=1)
        if period == 'year_to_date':
            return first, tomorrow
        if period == 'last_year':
            return first - relativedelta(years=1), first
        return first + relativedelta(years=1), first + relativedelta(years=2)

    # "Last 30 days" counts back from midnight tonight and includes today, so
    # a daily chart of it has thirty bars and the rightmost is today. Counting
    # back from now instead gives a final bar that is a fraction of a day and
    # always looks like a collapse in the numbers.
    for key, days in (('last_7_days', 7), ('last_30_days', 30),
                      ('last_90_days', 90), ('last_365_days', 365)):
        if period == key:
            return tomorrow - timedelta(days=days), tomorrow
    for key, days in (('next_7_days', 7), ('next_30_days', 30),
                      ('next_90_days', 90)):
        if period == key:
            return midnight, midnight + timedelta(days=days)

    if period == 'past':
        return None, now
    if period == 'past_before_today':
        return None, midnight
    if period == 'future':
        return now, None
    if period == 'future_from_tomorrow':
        return tomorrow, None

    raise ValueError("Unknown period %r" % (period,))


def previous_bounds(period, today, now=None, week_start=0):
    """The same period, one step earlier - for a comparison figure.

    "Up 12% on last quarter" needs the quarter before the one being shown, and
    the honest way to get it is to ask this module the same question about an
    earlier day rather than to subtract three months from two timestamps and
    hope February behaves.
    """
    shift = {
        'today': relativedelta(days=1), 'yesterday': relativedelta(days=1),
        'tomorrow': relativedelta(days=1),
        'this_week': relativedelta(weeks=1), 'week_to_date': relativedelta(weeks=1),
        'last_week': relativedelta(weeks=1), 'next_week': relativedelta(weeks=1),
        'this_month': relativedelta(months=1), 'month_to_date': relativedelta(months=1),
        'last_month': relativedelta(months=1), 'next_month': relativedelta(months=1),
        'this_quarter': relativedelta(months=3), 'quarter_to_date': relativedelta(months=3),
        'last_quarter': relativedelta(months=3), 'next_quarter': relativedelta(months=3),
        'this_year': relativedelta(years=1), 'year_to_date': relativedelta(years=1),
        'last_year': relativedelta(years=1), 'next_year': relativedelta(years=1),
        'last_7_days': relativedelta(days=7), 'next_7_days': relativedelta(days=7),
        'last_30_days': relativedelta(days=30), 'next_30_days': relativedelta(days=30),
        'last_90_days': relativedelta(days=90), 'next_90_days': relativedelta(days=90),
        'last_365_days': relativedelta(days=365),
    }.get(period)
    if shift is None:
        # All Time, the open-ended periods and a custom range have no natural
        # predecessor. Saying so is better than inventing one.
        return None
    return bounds(period, today - shift, (now - shift) if now else None,
                  week_start)


def range_bounds(date_from, date_to):
    """``(start, end)`` for "Between Two Dates", half-open like every period.

    Both bounds are days as a person picks them: ``date_from`` is included from
    its first moment and ``date_to`` up to the end of that day, so the range
    1 to 31 March holds everything written on the 31st. Either may be empty,
    which leaves that side open. The caller refuses ``date_from > date_to``.
    """
    start = datetime.combine(date_from, time.min) if date_from else None
    end = (datetime.combine(date_to, time.min) + timedelta(days=1)
           if date_to else None)
    return start, end
