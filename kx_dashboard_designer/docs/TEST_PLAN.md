# Test plan — `kx_dashboard_designer`

What is checked, by what, and why that is the right instrument. The results of
running it are in `TESTING_LOG.md`.

This module is roughly nine parts front end to one part Python, which changes
where the effort goes. On the previous five rows of this worklist the browser
found most of the defects and the Python suite found the rest; here that ratio
is not a lesson, it is the plan. The suite is aimed at what a suite is good at —
periods, aggregation, access, portability — and everything a person sees is
walked in a real browser, twice over, as two different users.

Two rules carried from earlier rows. **A check that cannot fail is not a
check**: the install script fails the run if the log does not report a test
count. And **a value written but never read back is not tested**: row 31 shipped
a menu that pointed at nothing while 75 tests passed, so anything written for
the client to consume is read back here.

---

## 1. Automated — `tests/`

Run on a fresh database with `--test-enable --test-tags
'/kx_dashboard_designer'` on ports 8090/8091.

### 1.1 `test_periods.py` — relative periods

The part most likely to be wrong at a boundary and the easiest to test in
isolation, so it is tested first and hardest. Every case fixes the day rather
than asking the clock, so these say the same thing in June as in December.

| Group | What it asserts |
|---|---|
| The contract | Every period starts before it ends; consecutive periods tile exactly, because half-open bounds mean a record written at midnight belongs to one of them and not to both |
| Calendar arithmetic | `this_month` ends on the first of the next; `last_quarter` of a January day crosses the year; the month before the 31st of March is February, which naive date arithmetic gets wrong; a leap day |
| Weeks | `this_week` differs when the week starts on Sunday — half the world does, and a dashboard that disagrees with the user's calendar is wrong |
| Rolling windows | `last_30_days` is thirty days long and ends after today, so the last bar of a daily chart is a whole day rather than a fraction of one |
| Open-ended | `past` ends *now*; `past_before_today` ends at midnight; the difference is the whole point of having both |
| Comparisons | The previous calendar period ends where this one begins, and is **not** forced to the same length — Q3 is 92 days and Q2 is 91, and "against last quarter" means the calendar quarter |
| Completeness | Every key in the selection resolves; an unknown one raises rather than silently meaning "everything" |

### 1.2 `test_widgets.py` — what a widget returns

| Area | What it asserts |
|---|---|
| Numbers | A tile counts; a sum needs a field to sum and says so |
| Grouping | A many2one shows names not ids; a **selection shows labels not stored values**; an empty group is named rather than blank; a date is formatted by its interval; the limit applies |
| Lists | Columns come back in order; a list with no columns says so on the widget; a many2one cell shows its name |
| Domains | A domain that is not a list, one that does not parse, and one carrying code are all refused **when saved** — `safe_eval`, so there is nothing to execute |
| Failure | A widget whose field has vanished fails on its own tile, with the reason, and identifies itself |
| Periods | Without a date field the period is ignored; with one it applies; a pinned period ignores the dashboard; a comparison reports the period before |
| Filters | A dashboard filter narrows a widget; one for another model is ignored; **one belonging to another dashboard is ignored**, so a filter id from the browser cannot reach across dashboards |
| Click-through | The action carries `views` as well as `view_mode`, and its domain carries the period and the active filters |

### 1.3 `test_access.py` — designing versus reading

Written against real users through the ORM, because the product this replaces
declares a group of a similar name and then grants every internal user full
create, write and unlink, so one RPC goes around it.

| Area | What it asserts |
|---|---|
| Designing | An employee may read a dashboard and may not create, change, delete, add a widget to, or **rearrange** one; a designer may do all of it |
| Odoo's own rules | Installing this module does not give `base.group_user` write on `ir.ui.menu`, and every access rule it ships names a model of its own |
| Opening | A dashboard with no groups opens for anyone; a restricted one does not open for an outsider and does for a member; the menu carries the same groups |
| Reading as the reader | A widget over a model the reader cannot access says so instead of showing a number |
| **The metadata boundary** | An ordinary employee can open a dashboard and see labelled groups — and still cannot read `ir.model.fields` directly |
| Personal filters | An employee may save one of their own, may not save a shared one, may not change a shared one, and does not see anybody else's |
| The grid | Two widgets cannot be saved on top of each other; widgets the payload never mentioned take part in that check; nothing can be pushed off the right edge |
| Menus | A dashboard creates a menu and a client action; **the menu is read back** to prove it points at the action and that the menu tree still loads; renaming renames; deleting removes both |
| Portability | An export names models and fields rather than numbering them; a round trip rebuilds the widgets; an import of a dashboard that is already here is renamed rather than refused; a definition naming an uninstalled model keeps what it can and says what it could not; a file that is not a definition is refused; an employee may not import |

## 2. Manual — a browser, twice over

`r32_probe.py` drives Chromium against the seeded review database on port 8070
and fails the run on anything it finds.

**As the administrator** — the apps menu, checking no two apps share a name; the
dashboard with all twelve widget kinds on it; the period selector actually
changing the figures; a filter actually narrowing them; click-through landing on
a list; Arrange mode, dragging a card and confirming it moved and the layout
saved; and both exports, checking a real file arrives.

**As an ordinary employee** — that the app is there, that the open dashboard is
in the menu bar and the restricted one and Configuration are not, and that the
dashboard renders with all twelve widgets and no Arrange button.

### 2.1 The chart check, and why it runs four times

A `<canvas>` that exists but never drew looks identical to one that did in the
DOM, and nearly identical in a screenshot. So the probe reads each canvas's
pixels and fails if fewer than five sampled pixels are painted.

It runs **on load, after changing the period, while dragging, and after
dragging** — because the first version ran it once, on load, and missed that
three of the four charts went permanently blank the moment anybody dragged a
card. Checking a thing once is checking it in one state.

## 3. What is deliberately not tested

- **That a figure is the right business number.** A widget is a domain and an
  aggregate; if the domain says something the user did not mean, that is the
  domain. What is tested is that the aggregate is the one asked for and that it
  is read as the reader.
- **Chart.js itself.** It is Odoo's copy of a library with its own test suite.
  What is tested is that we hand it the right shape and that something is drawn.
- **Every one of the twelve kinds in the Python suite.** The seeded review
  database carries all twelve and the browser walk covers them; duplicating that
  server-side would assert the same `_read_group` twelve times.
- **The listing page's appearance.** Generated from a frozen template; what is
  checked is that every image it references exists.
