# Testing log — `kx_dashboard_designer`

What was run, on what, and what it found. Dated 2026-08-25, WSL (Ubuntu on
Windows), Odoo 19.0 from source at `~/odoo/odoo`, PostgreSQL local.

Ports used: **8090/8091** for the test install, **8070/8073** for the review
server. 8069/8072 belong to the developer's own instance and were not touched.

---

## 1. Automated suite

| Run | Database | Result |
|---|---|---|
| 1 | `kx_r32_test` | **registry failed to load** — the module would not install |
| 2 | `kx_r32_test` | 2 failed, 2 errors of 82 |
| 3 | `kx_r32_test` | 0 failed, 0 errors of 85 |
| 4 | `kx_r32_test` | 0 failed, 0 errors of 88 |
| 5 | `kx_r32_test` | 0 failed, 0 errors of 90 |
| 6 | `kx_r32_test` | **0 failed, 0 errors of 93** (101 tests including setup) |

Each run drops and recreates the database. The script fails the run if the log
does not report a test count, so "it passed" cannot mean "nothing ran".

### What the runs found

**Run 1 — `ir.rule` still spells it `groups`.** 19.0 renamed the group field on
`ir.ui.menu` (`groups_id` → `group_ids`) and on `res.users`, and left
`ir.rule.groups` alone. So the same module spells the same idea two ways, and
getting it wrong stops installation outright — which is the better half of the
news, and is now written into the security file next to the field.

**Run 2 — three things, only one of which was the module.**

*The label of a null many2one.* A group with no value comes back from
`_read_group` as an **empty recordset**, not as `False`, so the obvious
`value is False` test missed it and `value.display_name` returned `False` — a
chart legend entry reading "false". Fixed by asking the recordset whether it has
anything in it.

*An import that collided.* Importing a dashboard whose name already existed hit
the unique constraint and surfaced a PostgreSQL error about a constraint the
user has never heard of. Importing a dashboard that is already here is the
normal case — staging to production, or last quarter's beside this quarter's —
so it now takes the first free variation of the name.

*A test of mine asserting the wrong product.* `test_a_previous_period_is_the_
same_length` demanded that the quarter before this one be the same length as
this one. Q3 2026 is 92 days and Q2 is 91. The comparison a person means by
"against last quarter" is the calendar quarter, not a 92-day window ending where
it began — so the test was asserting something the module should not do. Split
into two: calendar periods must be *contiguous*, rolling windows must be *equal
length*.

## 2. Browser walkthrough

`kx_review_32`, port 8070, Chromium, as `admin` and as `dd_employee`. One
dashboard carrying **all twelve widget kinds** over Odoo's sale demo data, plus
a second dashboard restricted to administrators.

Final run:

```
  apps: ['Discuss','Business Dashboards','Contacts','Sales','Dashboards','Invoicing','Apps','Settings']
  widgets on the grid: 12          canvases: 7
  on load        all 7 canvases have pixels on them
  tile values: ['20', '17.7k', '1,244.03', '4']
  list rows: 8
  after period   all 7 canvases have pixels on them
  period this_year='20' today='10'
  filter off='20' on='15'
  click-through landed on a list
  while dragging all 7 canvases have pixels on them
  after drag     all 7 canvases have pixels on them
  first card grid-column after drag: 4 / span 3
  downloaded Orders.xlsx / Orders.csv
  employee menu bar: 'Sales Overview'      employee widgets: 12
  summary: nothing to report
```

### What the browser found that the suite did not

**The dashboard was blank for everybody except an administrator.** Every widget
rendered perfectly for `admin` and the employee's dashboard showed nothing at
all. Odoo grants `base.group_user` **0,0,0,0** on `ir.model.fields` in core's own
access file, so working out that a widget groups by `state`, that `state` is a
selection, and that its label is "Status" is itself a forbidden read. The
figures were never the problem; the *metadata* was.

Metadata now goes through one narrow `sudo()` — `_meta()` — and the figures
still do not: a widget's rows are an aggregate through the ORM as the reader,
with every rule applying. The vendor product met the same wall and granted every
internal user read on `ir.model.fields` and `ir.model`, which is widening two of
Odoo's own rules to avoid typing `sudo()`. A test now asserts both halves: an
employee can open a dashboard with labelled groups, and still cannot read
`ir.model.fields` directly.

**Charts went permanently blank after any drag.** Three of four — every chart
with an axis, while the doughnuts survived, which made it look like a data
problem. The cause was `useEffect(() => this.render_())` with no dependency
array: it destroys and rebuilds the Chart.js instance after *every* patch, and
dragging a card patches the DOM on every pointer move. Rebuilding on each frame
would have been wasteful even if it had worked. The chart is now built once and
updated in place.

The probe missed this on its first pass because it checked the canvases once, on
load. It now checks them **four times** — on load, after a period change, while
dragging and after dragging. Checking a thing once is checking it in one state.

**Two widgets could be dragged on top of each other.** CSS grid stacks two items
claiming the same cells and the one underneath simply disappears. Found because
Playwright refused to click an export button and reported that an element from a
*different* card was intercepting — two cards were overlapping. Widgets are now
pushed down until nothing overlaps, in the browser as you drag and again on the
server when the layout is saved, because "the browser already checked" is not a
guarantee about anything.

**Click-through failed silently.** `TypeError: Cannot read properties of
undefined (reading 'map')`. 19.0's action service maps over `action.views`
without checking it exists, so a returned dictionary carrying only `view_mode` —
which every older Odoo accepted — produces nothing at all on screen. Both keys
are now sent, and a test reads the action back.

**My app menu was called "Dashboards", and so is Odoo's.** `spreadsheet_
dashboard` arrives with several common apps and puts a second identically-named
tile in the apps menu. Renamed to "Business Dashboards". This also explains a
"security failure" the first probe reported — the employee walk had been
navigating into *Odoo's* Dashboards app the whole time.

**Single-series charts drew a one-entry legend, and every palette was blue.**
Two small things in one place. `plugins.legend.display` was `datasets.length > 1
|| kind.perPoint`, and `kind.perPoint` is `undefined` for most kinds, which
Chart.js reads as "unset" and defaults to `true`. And `getColor(index, scheme)`
without its third argument falls through to the extra-large palette, where
adjacent indices are neighbouring shades of one hue — so a three-slice doughnut
came out as three blues.

**The export buttons could not be reached on a tablet.** They lived inside the
card header with `opacity: 0` until `:hover`, which is tidy on a desktop and
unreachable where there is no hover. They are their own overlay now, dimmed
rather than hidden, and out of the element that carries the drag gesture.

## 3. What is still true

- Every figure is read **as the person looking at it**. There is no `sudo()` in
  the data path — only in the metadata path, and a test pins that boundary.
- Installing this module changes nothing about what anybody may do to Odoo's own
  models. A test asserts it.
- No charting library is bundled. Odoo's own Chart.js is included by bundle
  name, so there is nothing here to carry a licence or to re-test on the next
  release.

## 19.0.1.1.1 - the dashboard screen's look and menu (2026-10-26)

Ported onto 1.1.0 from a 1.0.0-based prototype (archived in
`dev_docs/kx_dashboard_designer_newlook/`).

- **Suites, Community:** fresh database, `-i kx_dashboard_designer,kx_dashboard_query_widgets`,
  `--test-tags /kx_dashboard_designer,/kx_dashboard_query_widgets`: designer 652 tests, wallboard 19,
  **0 failed, 0 errors**; Hoot 36 tests / 115 assertions passed. New: `tests/test_side_menu.py` (7).
- **Upgrade rehearsal:** a copy of `kx_dashboard_v2_test` (1.1.0, 4 dashboards, 17 widgets) upgraded to
  1.1.1 with no error or warning; dashboards, widgets and menus kept, `icon` defaulted.
- **Browser, on that copy:** left / right / top menu, folded, phone bottom bar (390px); six presets, a custom
  accent, Light / Dark / Auto; Esc closes the panel and returns focus; settings survive a reload; Reset clears
  them; filters and scroll position survive a layout switch; charts recolour without a reload; no horizontal
  page scroll at 390px or 1440px. Contrast audit of every preset and eight extreme accents in both modes:
  text, muted text and text on the accent all at or above 4.5:1.

What the tours needed, and why:

- Steps that read Odoo's top bar on the dashboard screen also accept the dashboard's own menu
  (`.o_kx_sidenav_*`); the screen is full screen, so the top bar is not there.
- Each entry into an app first waits for `.o_action_manager .o_action`. Without it the top bar's apps button
  could be clicked while the default app (this dashboard) was still loading, which opened the dashboard a
  second time; the second copy replaced the first under an open Configuration menu.
- The menu redraws on `MENUS:APP-CHANGED`: after a reload of a dashboard opened from the switcher, Odoo
  sets the current app only once the screen is drawn, and the menu came up empty.

Not run this time: the Enterprise suite. The apps button opens Enterprise's home menu through the
`home_menu` service, unverified on Enterprise.

## 19.0.1.1.2 - one theme colour, no leftover colours (2026-10-26)

- **Suites, Community:** designer 652, wallboard 19, **0 failed**; Hoot 53 tests / 846 assertions (17 new
  in `dashboard_designer_theme.test.js`).
- **Browser, on the copy of `kx_dashboard_v2_test`:** #ff0000, #00ff88, #ffff00, #ffffff, #000000, #808080,
  each in dark and light, set through the hex field. Lowest values across all twelve: text 6.40:1, muted
  4.57:1, text on the accent 4.68:1, up / down / caution 4.60:1, focus ring 3.11:1, chart marks 3.10:1,
  widget edges 3.11:1, neighbouring series 1.34:1. Every chart's fills, axis text and grid lines read the
  theme variables.
- **Leftover colours:** every rendered colour of 442 elements compared between #ff0000 and #00ff88; the
  only ones unchanged are the dark text on an accent fill (both colours need it), the "down" red of a trend
  (fixed on purpose) and an empty Odoo overlay container that draws nothing.
- **Flashes:** hover, pressed and focus forced (DevTools) on every control of the dashboard, the Appearance
  panel, the switcher, the dashboard options, the Configuration menu, the user menu and the Add widget dialog,
  in four colour / mode runs: no Bootstrap default fill or border, no near-white fill on a dark theme, no
  Odoo focus glow.
- **Hex field:** "#12zz" is flagged and ignored (the theme does not change); leaving the field restores the
  colour in force.

## 19.0.1.1.3 - appearance per dashboard (2026-10-26)

- **Suites, Community:** designer 658 (4 new: `existing_board_ids`), wallboard 19, **0 failed**; Hoot 62 tests /
  873 assertions (9 new in `dashboard_designer_appearance.test.js`).
- **Browser flow, on the copy of `kx_dashboard_v2_test`** (46 checks, all passed): three dashboards created
  and published; D1 = top + #e53935, D2 = left + #fdd835 through the panel, D3 untouched. D1 -> D2 -> D3
  three times, through the menu and the switcher, a reload after every switch: position and colour always
  that dashboard's, and no rendered colour left from the previous dashboard's palette. Menu dots, browser
  back / forward, "All dashboards" waits for its confirmation and keeps the other fields dashboards set,
  a second tab follows a change live, deleting D2 drops only its settings, an override for a deleted id is
  cleared on load, corrupt storage falls back to the defaults, a phone gets the bottom bar in D1's colour,
  a 1.1.x setting migrates into the defaults, Reset everything.

## 19.0.1.1.4 - arranging without re-flow (2026-10-28)

- **Suites, Community:** designer 664 (4 new in `test_layout.py`), wallboard 19, **0 failed**; Hoot 70 tests /
  902 assertions (8 new in `dashboard_designer_layout.test.js`); the arrange tour now drags by the grid's real
  row step (row height plus gap) instead of 40 px.
- **Browser, real pointer input, on the copy of `kx_dashboard_v2_test`** (24 checks, all passed), dashboard with
  A KPI (0,0 3x3), B chart (3,0 5x6), C chart (8,8 4x5), D KPI (0,14 3x3): C dragged far left into empty space -
  mid-drag a dashed placeholder at the snapped cell, C under a transform, nothing else moved; dropped at the
  chosen cell. Discard - exact layout back. A onto B - only B pushed, just below A; C and D still. KPI resized
  wider - only B pushed; a KPI never smaller than 2 x 2. Arrow / Shift+arrow, screen-reader announcement,
  Ctrl+Z twice, Ctrl+Y. Save, refresh - identical. Compact on - up, in order, never sideways; off - nothing
  jumps; saved per dashboard. Auto-scroll at the bottom edge. A widget added from the dashboard - first free
  cell, nothing else moved; one saved over another - placed in a free cell on load, nothing else moved; no two
  cards overlap. 900 px - one column, no arranging; back at 1440 px the saved layout is unchanged.
- **Found and fixed on the way:** the new `save_layout` argument was first called `compact`, which hid the
  module's own `compact()` inside that method ("'bool' object is not callable" on save); renamed
  `layout_compact`.

## 19.0.1.1.5 - swap blocks of the same size (2026-11-21)

- **Suites, Community:** designer 664, wallboard 19, **0 failed**; Hoot 72 tests / 911 assertions (2 new for swapping).
- **Browser, real pointer input, on the copy of `kx_dashboard_v2_test`** (12 checks, all passed): K1 and K2
  (4 x 4 KPIs side by side), a 4 x 6 chart, a 3 x 3 KPI. K1 dragged onto K2: mid-drag K2 marked and K1's old
  cell shown as its destination, nothing moved; on drop they swapped, the rest untouched; one Ctrl+Z undid it,
  Ctrl+Y redid it, Discard restored; saved and refreshed, the swap stayed. K1 onto the bigger chart: no swap,
  the chart pushed just below. K2 moved only part-way over K1 (its old cell still covered): pushed, no swap.

## 19.0.1.1.6 - the next widget slides into the place left (2026-11-21)

- **Suites, Community:** designer 664, wallboard 19, **0 failed**; Hoot 74 tests / 917 assertions (2 new).
- **Browser, real pointer input, on the copy of `kx_dashboard_v2_test`** (10 checks, all passed): Team Leads
  Weekly (two 4 x 4 KPIs side by side) - Orders dragged down: Quotations slides into its place during the drag
  and stays there on drop; Ctrl+Z / Ctrl+Y / Discard; saved and refreshed identical. QA Swap - K1 away: K2
  slides left, the 4 x 6 chart does not follow; K2 away: the chart is another size, nothing slides; K1 onto K2
  still swaps.

## 19.0.1.1.7 - every widget to the top, then to the left (2026-11-21)

- **Suites, Community:** designer 664, wallboard 19, **0 failed**; Hoot 77 tests / 930 assertions (3 new for
  `compactUpLeft()`); every tour passes. The owner tour now turns Compact blocks off before its free-placement
  drags (it is on by default) and the Python side checks that "off" is saved.
- **Upgrade** of a copy of `kx_dashboard_v2_test` from 1.1.6: no errors; the migration turns Compact blocks on
  for every existing dashboard.
- **Browser, real pointer input, on that copy** (15 checks, all passed), Team Leads Weekly saved as the user
  left it (Orders at 1,3, Quotations at 4,7): shown packed at the top left; Orders dragged below and right -
  Quotations first, Orders beside it on the top row, the placeholder showing that cell during the drag; the
  second drag (Quotations away) - Orders slides into the first place and Quotations floats back to the top row;
  dragged straight down - lands right under the other; dragged far right and down - back to the top, left
  first; Ctrl+Z; saved and refreshed identical; Compact blocks off - a widget stays where it is dropped, saved
  and refreshed identical; on again - packs at once.

## 19.0.1.1.8 - the Glass theme (2026-11-21)

- **Suites, Community:** designer 664, wallboard 19, **0 failed**; Hoot 79 tests (2 new: the glass palette reads
  at AA from any colour and mode underneath, and the `glass` setting per dashboard / for all); every tour passes.
- **Palette (Node):** text 11.4:1, muted 8.0:1, white on the frosted "on" fill 5.6:1, focus ring 3.9:1, chart
  neighbours at least 1.34:1 apart.
- **Browser, real clicks, on the copy of `kx_dashboard_v2_test`** (15 checks, all passed, no JS errors), Sales
  Overview starting in its own #2fff82 as in the user's screenshot: the panel shows "Glass theme", off; on -
  navy glass, white text, dark scheme, the colour and mode disabled, saved as this dashboard's own with the
  green kept; cards 14px with a light edge and blur; the menu dot turns glass; Sales Pipeline unaffected;
  survives a reload; off - the green is back; "All dashboards" stages it, asks to confirm, then every
  dashboard follows.

## 19.0.1.1.9 - the size follows the kind; readable dialogs (2026-11-21)

- **Suites, Community:** designer 668 (4 new: KPI to chart and back, a hand-sized widget grown to the minimum,
  a kind change that gives its own cell, a card at the right edge), wallboard 19, **0 failed**; Hoot 79 (the
  palette test now also holds `--link` to 4.5:1 on every backdrop and dialog surface); every tour passes.
- **Upgrade** of the copy of `kx_dashboard_v2_test` with a pie chart shrunk to 3 x 4: it came back 6 x 7, what
  it covered moved down, no overlaps. In the user's database only "bar" (id 28, a bar chart at 3 x 4) matches.
- **Browser, on that copy** (9 checks, all passed, no JS errors): a WCAG contrast audit of every visible text
  - background layers composited, translucent glass included - on the dashboard and in a widget's Edit dialog,
  in Glass, dark and light: **0 under AA** in all six (before: the active tab 1:1, the domain's field path
  1.05:1, "New Rule" 2:1, "all" 1.7:1, the "?" 2.7:1 in Glass and dark). A KPI switched to Bar Chart in its
  Edit form: 6 x 7 as soon as it is saved, nothing overlaps, the same after a reload.

## 19.0.1.1.10 - Split By Model: split by a field of a related model (2026-11-21)

- **Suites, Community:** designer 681 (13 new in `test_split_related.py`: the picker - own model first, nearest
  first, every route leads where it says, policy-allowed models only, several routes to one model each
  offered; figures one and two steps away; every series and point opens exactly the records it counted,
  records with an empty step included in "None"; bad paths, a model that is not where the path leads, a split
  field of another model, a path without its model all refused; export and import keep the route), wallboard
  19, **0 failed**; Hoot 79; every tour passes. Two older tests now expect text fields to split.
- **Probe on the copy of `kx_dashboard_v2_test`:** from `sale.order.line`, 47 models within three steps;
  `product.category` is three steps away (`product_id.product_tmpl_id.categ_id` - Odoo 19 does not store
  `categ_id` on the variant); `product.attribute` is reached only through a many-to-many and is not offered.
- **Upgrade** of the copy: an existing split (Order Status) gets its own model as Split By Model.
- **Browser, real clicks, on the copy** (16 checks, all passed, no JS errors): the user's "sale order line" bar
  chart (lines by customer, split by Order Status): the form shows Split By Model = Sales Order Line and Split
  By = Order Status; the menu groups This model / Directly related / Two / Three steps away, Product before
  Product Category; Product Category is offered "via Product › Product Template › Product Category"; picking it
  clears Split By and offers product.category's fields; Name picked - the preview splits by category at once;
  saved as product.category / product_id.product_tmpl_id.categ_id / name, and the dashboard draws Desk &
  Office, Stationery, Outdoor, Services as series. The dialog's text reads at AA.

## 19.0.1.1.11 - Stacked Column Chart; themed lists in dialogs (2026-11-21)

- **Suites, Community:** designer 682 (1 new: a stacked column chart reads exactly the bar chart's groups,
  series and figures), wallboard 19, **0 failed**; Hoot 81 (2 new: the stacked chart stacks both axes, its
  second series sits on the first in the same column, the tooltip footer is the column total; a plain bar
  chart is not stacked); every tour passes.
- **Browser, real clicks, on the copy of `kx_dashboard_v2_test`** (9 checks, all passed, no JS errors): the
  "sale order line" chart (customers, split by product category): Shown As offers Stacked Column Chart right
  after Bar Chart; the preview stacks the four category series; saved, the dashboard draws one column per
  customer with the series on top of each other; the Drill-Down table header is the theme's surface, not white;
  the Edit dialog's text reads at AA in dark, Glass and light.

## 19.0.1.1.12 - the glass frosts; Glass theme detail (2026-11-23)

- **Found:** the grid showed sharp through the glass because the menu and the content always carried a
  view-transition name (backdrop roots). Shown side by side in a probe: named - grid through the menu pane;
  unnamed - frosted. Then the new grain painted every pane solid black: Odoo's bundler had rewritten the
  SVG's `url(#n)` into `/kx_dashboard_designer/static/src/dashboard/#n` (read from the compiled CSS), so
  the filter was lost and the rect drew in its default black. Fixed (encoded parentheses, transparent rect)
  and probed again: panes (34, 63, 103) over a backdrop of (29, 58, 85).
- **Suites, Community:** designer 682, wallboard 19, **0 failed**; Hoot 83 (2 new: the transition names are on
  only while a transition runs, and come off when it is skipped); every tour passes.
- **Browser, on the copy of `kx_dashboard_v2_test`** (9 checks, all passed, no JS errors): a contrast audit on
  the *rendered pixels* - every text's colour against the brightest 2% of the pixels behind it with all text
  and icons hidden, so blur, light pools, grain and sheen count - on three dashboards in Glass (worst 5.19:1)
  and in dark and light (worst 4.68:1, the chat counter's badge): 0 under AA. No view-transition name at rest;
  moving the menu still animates, named during the move and not after.

## 19.0.1.1.13 - Backspace in the widget domain editor (2026-11-23)

- **Found:** Odoo 19's field picker (`ModelFieldSelectorPopover.onInputKeydown`) handles the arrows, Enter
  and Escape, not Backspace; nothing in this module blocked the key. Added, scoped to the widget form's
  domain (`.o_dashboard_designer_domain`): the picker gets an `onEmptyBackspace` prop only when opened there.
- **Suites, Community:** designer 682, wallboard 19, **0 failed**; Hoot 83; every tour passes.
- **Browser, real key presses, on the copy of `kx_dashboard_v2_test`** (8 checks, all passed, no JS errors):
  the "sale order line" widget with two rules (Salesperson › Sales Order › ID = 1, Quantity > 0): typing "ab"
  then Backspace leaves "a" and the path; with the search empty, Backspace goes Salesperson › Sales Order ›
  ID → Salesperson › Sales Order → Salesperson, the picker staying open; once more removes that rule only,
  "Quantity" stays, the picker closes, the preview follows. With the scope class taken away (any other
  domain editor in Odoo), Backspace in the picker changes nothing.

## 19.0.1.1.14 - Data Conditions: formulas and conditions on related models (2026-11-23)

- **Analysis first:** the widget form already had Odoo's rule editor (related fields through paths,
  operators by type, AND / OR, nested groups, record count); what was missing was arithmetic between
  fields (a domain cannot say `price_unit * product_uom_qty > 50000`), picking a related *model* to put a
  condition on, a preview with the formula, and clearing. Odoo 19's `Domain.custom(to_sql=...)` (used by
  core: purchase, account, mrp) lets a formula be SQL inside an ORM search, so record rules still apply.
- **Engine probe on the copy of `kx_dashboard_v2_test`** (577 sale order lines): eight formulas - arithmetic,
  and/or/not, division, a related list price, dates two levels up, a record id, a category three steps away
  - each kept exactly the lines Python's own evaluation of the same records kept (204, 213, 0, 189, 247, 17,
  197). Twelve bad formulas refused in words with the position, `__import__(...)` and `; drop table`
  included. A formula together with a related Split By groups in one read.
- **Routes:** every rule "Add a condition on" offers was run as a condition on `sale.order.line` (160),
  `res.partner` (166), `account.move.line` (159) and `crm.lead` (149): all valid, after two fixes it found -
  routes only through stored relations (a computed `res.users.all_group_ids` cannot be followed), and never
  through a table-less model with a search of its own (`account.code.mapping`).
- **Found in the browser:** saving a widget with a formula failed - the chart figures carried their domain to
  the browser, and the SQL condition cannot be JSON. Nothing reads that key; it is dropped when a formula is
  in it, and a test now dumps the figures and the click actions to JSON.
- **Suites, Community:** designer 695 (13 new in `test_formula.py`: ten formulas against hand counts, related
  fields and record ids, a record rule on the *related* model holding inside a formula, thirteen refusals and
  their words, the tidy write-back, tile count and sum, rules plus formula and the preview text, a chart with
  a related split and every click matching its bar, the form preview, export and import, every offered route
  valid), wallboard 19, **0 failed**; Hoot 83; every tour passes.
- **Browser, real clicks and typing, on the copy** (12 checks, all passed, no JS errors): the user's example -
  "sale order line" split by product category: Add a condition on Product Category (with its route) adds a
  rule that keeps all 577 until "Stationery" is typed (197); the formula `product_uom_qty > 5 and
  price_subtotal > 1000` narrows to 13 and is written back; a broken formula is explained; saved, the chart
  draws one series, Stationery, of 13; Clear all conditions brings back 577; the dialog reads at AA.

## 19.0.1.1.15 - analysis features: measures, pivot, combo, slicers, cross-filtering, alerts, reports (2026-11-24)

- **Probe on the copy of `kx_dashboard_v2_test`** (577 sale order lines), each against a Python recount: 36
  distinct customers; average order value 1,599.14; a calculated chart's top five in order; a pivot of
  customer x product category (through Product) with grand total 8,776 and rows adding up; a combo with a
  count line; a slicer; selections narrowing the same model (464), translated to sale.order (182) and
  refused, with a note, on res.partner; five bad measure formulas refused in words.
- **Found and fixed while testing:** an Owl template calling `Boolean()` (every dashboard failed to render);
  `mail` now starting Discuss after login (tours' first step) and Discuss services in unit tests
  (`defineMailModels`); a selection translated through a non-stored field (res.company.country_id); the
  alert and schedule permission checks ran as a constraint, i.e. as the superuser, so never refused anyone -
  moved to create/write; a `%` in a translated message; Odoo 19 has no `registry.in_test_mode()`; the
  schedule's time-zone selection callable; a localised date (slashes) in the workbook's file name; the
  combo's column series named after the widget; the pivot's corner naming a related field ("Name").
- **Suites, Community (with mail):** designer 722 (25 new in `test_bi.py`: distinct counts, calculated
  measures and their refusals, division by zero, exact "Others", % of total over groups not shown, running
  totals, the show-as rules, pivot cells and totals - an average's total read, not added - pivot clicks,
  percent and export, combo lines, slicers, selections on the same and other models and their checks,
  alerts telling once and re-arming, read as their person under a record rule, personal, the job; reports
  emailing a workbook per recipient read with their rights, only editors adding others, next runs across
  time zones), wallboard 19, **0 failed**; Hoot 85 (2 new: combo's own axis, percent ticks); every tour.
- **Browser, real clicks, on the copy** (17 checks, all passed, no JS errors): every new widget renders; a
  calculated KPI says its formula; pivot with categories and totals; combo on two axes; % axis; a slicer
  pick filters the tile (64 cancelled) and keeps listing every status, and clears; a clicked bar selects its
  customer (tile 27, the other bars fade) and unselects on a second click; a pivot cell selects customer and
  category (tile 7); chips remove; the dashboard reads at AA; an alert set from the bell; a weekly report
  from the envelope. Then on the server: the alert notified Morgan ("Alert: Lines is 577", linked to the
  dashboard) and Send Now emailed a seven-sheet workbook.

## 19.0.1.1.16 - Dot Column and Range charts, reference lines, Live (2026-11-27)

- **Suites, Community (with mail):** designer 727 (5 new: a dot column chart reads exactly a bar chart's
  groups and series, with its total as headline; a range chart's lowest / average / highest per group
  (100-200-300, 50-325-600), its overall average (210), reference line, subtitle and three export columns
  per series; split by a related model; a range chart needs a number field and refuses "show as"; no
  reference line on a pie), wallboard 19, **0 failed**; Hoot 87 (2 new: the dot chart's invisible hit bars
  and hidden axis, the range chart's [low, high] capsules, averages and reference); every tour passes.
- **Browser, on the copy of `kx_dashboard_v2_test`** (sale orders by month, split by status; 6 checks, all
  passed, no JS errors): both charts drawn by the plugin with a headline (230 orders; average 1,638.79) and
  the Live badge (the dashboard refreshes every 5 minutes); hovering a capsule says "Sales Order: average
  2,182.56 (1,113.00 to 3,486.00)"; the glass theme reads at AA. Seen and fixed on the screenshots: the top
  dots clipped (10% headroom), legend swatches lost with the invisible bars (dot / series colours), a
  single-order month with no capsule (minimum length), the range caption saying "Number of records".

## 19.0.1.1.17 - KX theme (2026-11-27)

- **Suites, Community (with mail):** designer 727, wallboard 19, **0 failed**; Hoot 90 (3 new: the KX
  palette is the same from any colour and mode - near-neutral page, white cards, ink "on", magenta first
  series, text / muted / link / up / down at 4.5:1 and the ring at 3:1 on every surface, charts at 3:1 on
  white a tier apart, Glass winning if both are asked; the store keeps `kx` per dashboard or for all and
  `styleOf` decides; the Appearance panel's two buttons turn one theme on and the other off and disable
  the colour and mode); every tour passes.
- **Browser, on the copy of `kx_dashboard_v2_test`** (18 checks, all passed, no JS errors): the KX theme
  button beside Glass; on: grey page, white 16px cards without blur, dark header with the glow and a white
  title, ink text, magenta accent, light scheme forced; saved for this dashboard only with its green kept
  underneath; Glass then KX switch each other off; the menu dot is magenta; another dashboard keeps its
  look; for all dashboards; the panel, two dashboards and the widget Edit dialog read at AA.
- **Seen and fixed:** the domain editor's "all" (Odoo draws it at 75% opacity) at 4.05:1 - the KX link
  held at 8.2:1 (now 4.8:1 faded); small tiles' titles cut to nothing by four buttons and the Live badge
  (0-26px wide; 2-40px in the default theme too) - in the KX theme the buttons show on hover, titles now
  122-140px; the dot / range headline drawn thin - bold in KX.
- **Not changed:** the default theme's tile titles are still cut by the buttons (since 1.1.15).

## 19.0.1.1.18 - Alerts and Scheduled Reports under Configuration (2026-11-27)

- Menus only. Configuration opened to every user (`-group_dashboard_designer,base.group_user`: an update
  only adds or removes the groups it names, so the "-" takes the old group off existing databases);
  Dashboards, Widgets and Import carry the designer group themselves; Alerts (50) and Scheduled Reports
  (60) moved into it.
- **Suites:** 1 new test (both menus under Configuration; a reader sees Configuration, Alerts and Scheduled
  Reports but not Dashboards, Widgets, Import or Model Policy; the owner sees them all; the designer group
  is off Configuration after the upgrade). The reader tour now opens Configuration and finds only Alerts
  and Scheduled Reports.
