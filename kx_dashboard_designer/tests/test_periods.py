from datetime import date, datetime

from odoo.tests import TransactionCase, tagged

from odoo.addons.kx_dashboard_designer.models.date_periods import (
    PERIOD_KEYS, bounds, previous_bounds,
)


@tagged('post_install', '-at_install')
class TestPeriods(TransactionCase):
    """Relative periods, resolved.

    Every case fixes the day rather than asking the clock, so these tests say
    the same thing in June as in December and on the 29th of February.
    """

    # A Wednesday, in the middle of a month, in the middle of a quarter.
    DAY = date(2026, 8, 12)
    NOW = datetime(2026, 8, 12, 14, 30)

    def at(self, period, **kwargs):
        return bounds(period, self.DAY, self.NOW, **kwargs)

    # --- The obvious ones -------------------------------------------------

    def test_all_time_has_no_bounds(self):
        self.assertEqual(self.at('all'), (None, None))

    def test_a_custom_range_is_left_to_the_caller(self):
        self.assertEqual(self.at('custom'), (None, None))

    def test_today(self):
        self.assertEqual(self.at('today'),
                         (datetime(2026, 8, 12), datetime(2026, 8, 13)))

    def test_yesterday_and_tomorrow_do_not_overlap_today(self):
        _start, end = self.at('yesterday')
        today_start, today_end = self.at('today')
        tomorrow_start, _tomorrow_end = self.at('tomorrow')
        self.assertEqual(end, today_start)
        self.assertEqual(today_end, tomorrow_start)

    # --- The half-open contract ------------------------------------------

    def test_consecutive_months_tile_exactly(self):
        """The end of one period is the start of the next, so a record written
        at midnight belongs to one of them and not to both or to neither."""
        _start, end = self.at('last_month')
        this_start, _this_end = self.at('this_month')
        self.assertEqual(end, this_start)

    def test_every_period_starts_before_it_ends(self):
        for period in PERIOD_KEYS:
            with self.subTest(period=period):
                start, end = self.at(period)
                if start and end:
                    self.assertLess(start, end)

    # --- Calendar arithmetic that is easy to get wrong --------------------

    def test_this_month_ends_on_the_first_of_the_next(self):
        self.assertEqual(self.at('this_month'),
                         (datetime(2026, 8, 1), datetime(2026, 9, 1)))

    def test_this_quarter_is_july_to_october(self):
        self.assertEqual(self.at('this_quarter'),
                         (datetime(2026, 7, 1), datetime(2026, 10, 1)))

    def test_last_quarter_of_a_january_day(self):
        """The one that crosses a year boundary."""
        self.assertEqual(
            bounds('last_quarter', date(2026, 1, 5)),
            (datetime(2025, 10, 1), datetime(2026, 1, 1)))

    def test_the_month_before_the_31st_of_march(self):
        """February has no 31st; naive date arithmetic produces one anyway."""
        start, end = bounds('last_month', date(2026, 3, 31))
        self.assertEqual((start, end), (datetime(2026, 2, 1), datetime(2026, 3, 1)))

    def test_a_leap_day(self):
        start, end = bounds('this_month', date(2028, 2, 29))
        self.assertEqual((start, end), (datetime(2028, 2, 1), datetime(2028, 3, 1)))

    # --- Weeks depend on where the week starts ---------------------------

    def test_this_week_starting_monday(self):
        self.assertEqual(self.at('this_week', week_start=0),
                         (datetime(2026, 8, 10), datetime(2026, 8, 17)))

    def test_this_week_starting_sunday(self):
        """Not a detail: half the world starts the week on Sunday, and a
        dashboard that disagrees with the user's own calendar is wrong."""
        self.assertEqual(self.at('this_week', week_start=6),
                         (datetime(2026, 8, 9), datetime(2026, 8, 16)))

    # --- Rolling windows --------------------------------------------------

    def test_last_30_days_includes_today_and_is_30_days_long(self):
        """Counting back from now instead of from midnight makes the final bar
        of a daily chart a fraction of a day, which always reads as a crash in
        the numbers."""
        start, end = self.at('last_30_days')
        self.assertEqual(end, datetime(2026, 8, 13))
        self.assertEqual((end - start).days, 30)

    def test_last_7_days_ends_after_today(self):
        _start, end = self.at('last_7_days')
        self.assertEqual(end, datetime(2026, 8, 13))

    # --- Open-ended -------------------------------------------------------

    def test_past_ends_now_not_at_midnight(self):
        self.assertEqual(self.at('past'), (None, self.NOW))

    def test_past_before_today_ends_at_midnight(self):
        self.assertEqual(self.at('past_before_today'), (None, datetime(2026, 8, 12)))

    def test_future_starts_now(self):
        self.assertEqual(self.at('future'), (self.NOW, None))

    def test_future_from_tomorrow(self):
        self.assertEqual(self.at('future_from_tomorrow'),
                         (datetime(2026, 8, 13), None))

    # --- Comparisons ------------------------------------------------------

    def test_the_previous_quarter_is_the_quarter_before(self):
        self.assertEqual(previous_bounds('this_quarter', self.DAY, self.NOW),
                         (datetime(2026, 4, 1), datetime(2026, 7, 1)))

    def test_the_previous_month_of_the_31st_of_march(self):
        """Asking this module the same question about an earlier day, rather
        than subtracting a month from two timestamps and hoping."""
        self.assertEqual(previous_bounds('this_month', date(2026, 3, 31)),
                         (datetime(2026, 2, 1), datetime(2026, 3, 1)))

    def test_all_time_has_no_previous(self):
        self.assertIsNone(previous_bounds('all', self.DAY))

    def test_the_open_ended_periods_have_no_previous(self):
        for period in ('past', 'future', 'past_before_today',
                       'future_from_tomorrow', 'custom'):
            with self.subTest(period=period):
                self.assertIsNone(previous_bounds(period, self.DAY))

    def test_a_previous_calendar_period_ends_where_this_one_begins(self):
        for period in ('today', 'this_week', 'this_month', 'this_quarter',
                       'this_year'):
            with self.subTest(period=period):
                start, _end = self.at(period)
                before = previous_bounds(period, self.DAY, self.NOW)
                self.assertEqual(before[1], start)

    def test_a_previous_calendar_period_is_not_forced_to_the_same_length(self):
        """Q3 2026 is 92 days and Q2 is 91, and the comparison a person means
        by "against last quarter" is the calendar quarter - not a 92-day window
        ending where it began. Asserting equal lengths here would be asserting
        the wrong product."""
        this_start, this_end = self.at('this_quarter')
        before_start, before_end = previous_bounds('this_quarter', self.DAY,
                                                   self.NOW)
        self.assertEqual(before_end, this_start)
        self.assertNotEqual(this_end - this_start, before_end - before_start)

    def test_a_previous_rolling_window_is_the_same_length(self):
        for period in ('last_7_days', 'last_30_days', 'last_90_days'):
            with self.subTest(period=period):
                start, end = self.at(period)
                before = previous_bounds(period, self.DAY, self.NOW)
                self.assertEqual(before[1], start)
                self.assertEqual(end - start, before[1] - before[0])

    # --- Every key resolves ----------------------------------------------

    def test_every_offered_period_resolves(self):
        """A selection value with no branch would be a period that silently
        shows everything."""
        for period in PERIOD_KEYS:
            with self.subTest(period=period):
                self.at(period)

    def test_an_unknown_period_is_refused(self):
        with self.assertRaises(ValueError):
            bounds('last_fortnight', self.DAY)
