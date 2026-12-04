# Dashboard Designer

Build dashboards from your own Odoo records - tiles, KPIs, lists and nine
charts on a grid - and share each one with exactly the people who need it.
Every figure is read as the person looking at it. Odoo 19, Community or
Enterprise.

- **Technical name:** `kx_dashboard_designer`
- **Odoo version:** 19.0.1.1.18 · **License:** OPL-1
- **Author:** KoderXpert Technologies Private Limited · https://www.koderxpert.com
- **Depends on:** `base`, `web`, `mail` (alerts and scheduled reports, 1.1.15) (Chart.js comes from Odoo's own `web.chartjs_lib` bundle; nothing is vendored)
- **App menu:** Business Dashboards

## What it does

A widget names a model, which of its records count, what to measure and how
to group them, and comes out as a tile, a KPI, a short list or a bar,
horizontal bar, line, area, pie, doughnut, polar, radar or scatter chart.
Widgets sit on a twelve-column grid that the owner arranges by dragging. A
dashboard has a period that every dated widget follows, filters on its own
bar, and an audience. Readers switch between the dashboards shared with them,
choose a period or two dates, filter, click a bar to open exactly its records,
drill down, and download the data.

Widgets are ordinary aggregate reads through the ORM **as the viewer**, so
access rights, record rules and multi-company apply exactly as on the model's
own screens. Nothing in this module widens Odoo's own access rules.

## What is new in 1.1.18

| Area | Change |
|---|---|
| **Menus** | Alerts and Scheduled Reports moved under Configuration. Configuration is now shown to every user: a reader sees only Alerts and Scheduled Reports in it (their own); Dashboards, Widgets and Import stay for designers, Model Policy for administrators |

Menus are data: upgrade the module (`-u kx_dashboard_designer`).

## What is new in 1.1.17

| Area | Change |
|---|---|
| **KX theme** | A second button under Style in the Appearance panel, beside Glass theme: white cards with a hairline edge on a soft grey page, near-black text, the dashboard's header a dark card with a magenta and violet glow, "on" buttons in ink, magenta links, progress and first chart series, each widget's colour as a tinted tile behind its icon. Always light; the theme colour and mode are kept underneath. Turning it on turns Glass off, and the other way round |
| **Cards in the KX theme** | On a computer, a card's alert, download and menu buttons show when the pointer is over the card (or it has the keyboard focus), so a small tile's title has the whole width; touch screens keep them shown |

JavaScript and stylesheet only: a restart is enough, nothing to upgrade. See `docs/APPEARANCE.md`.

## What is new in 1.1.16

| Area | Change |
|---|---|
| **Dot Column Chart** | Each group a column of dots, each dot a share of the scale, a part-dot on top drawn lighter; with a Split By the series stack in tones of one colour (or the palette past three). A big headline figure (the measure over every record) above, no value axis, the tooltip and clicks as on a bar chart |
| **Range Chart (Min, Max and Average)** | For each group - and each Split By series, the four largest - a rounded capsule from the lowest to the highest value of a number field, and the average as a dot on a stem; the headline is the overall average; the tooltip says "average X (low to high)"; exports three columns per series |
| **Reference Line** | A dashed line across bar, column, combo, dot, range, line, area and scatter charts at a value (a target, a limit), always within the chart's scale |
| **Live** | A widget that refreshes itself on a timer (its own or the dashboard's) says so in its title |

Both new charts are drawn by Chart.js (as Odoo ships it) with a small drawing step of the module's own - no new library. See `docs/BI.md`.

## What is new in 1.1.15

| Area | Change |
|---|---|
| **Distinct count** | A measure: how many different customers, orders, products... |
| **Calculated measures** | `sum(price_subtotal) / count_distinct(order_id)`, margin %, average price: aggregates with + - * /, read in one query per group, never `eval` |
| **Show values as** | % of total (of every record counted, groups not shown included) or a running total, on charts and pivot tables, for counts and sums |
| **Pivot Table** | Rows by Group By, columns by Split By (own or related model), totals per row, column and overall - read, not added, so averages and distinct counts are right |
| **Combo Chart** | Columns and a line of a second measure on its own axis |
| **Slicer** | Pick values of a field to filter the whole dashboard |
| **Cross-filtering** | "Clicks Filter The Dashboard": a click on a bar, slice or pivot cell filters every other widget it fits (Ctrl/Cmd + click opens); chips in the filter row; downloads and clicks follow |
| **Data alerts** | The bell on a tile or KPI: be told (inbox / email) when its figure crosses a value, read with your own rights, once per crossing |
| **Scheduled reports** | The envelope: the dashboard as an Excel workbook (a sheet per widget) by email every day, week or month, read with each recipient's rights |

Week/Month/Quarter/Year to Date periods were already available. Now depends on Odoo's `mail` app. See `docs/BI.md`.

## What is new in 1.1.14

| Area | Change |
|---|---|
| **Data Conditions** | The widget form's conditions in one section: **Add a condition on** (the widget's model or any related model - one to three steps away, through many-to-one, one-to-many and many-to-many fields - with its route found for you), Odoo's rule editor (operators by field type, AND / OR, nested groups), a **Formula**, a preview line and **Clear all conditions**. See `docs/CONDITIONS.md` |
| **Formulas** | `price_unit * product_uom_qty > 50000 and state == 'sale'`: fields of the model and of related ones, numbers, text, dates, `+ - * /`, comparisons, and / or / not. Read by the module's own parser - never `eval` - and compiled to SQL for the ORM: the reader's access rights and record rules apply (related models' included), and PostgreSQL does the filtering. Applied to every figure, series, comparison, drill level, list, export and click |

## What is new in 1.1.13

| Area | Change |
|---|---|
| **Backspace in the domain editor** | In a widget's Domain, with a rule's field picker open and its search box empty, Backspace takes the last field off the path ("Salesperson › Sales Order › ID" → "Salesperson › Sales Order"), one per press; at the first field, one more Backspace removes the whole rule, as its trash button does. Typing in the search box still deletes characters as usual. Only in the widget form's domain: Odoo's other domain editors keep their own keys (`static/src/fields/domain_backspace.js`) |

## What is new in 1.1.12

| Area | Change |
|---|---|
| **The glass frosts** | Every glass pane - menu, header, cards - now really blurs what is behind it. Since 1.1.1 the menu and the content carried a permanent view-transition name (for the animated menu move), which made each a "backdrop root": the panes inside had nothing to blur, and the backdrop showed through sharp - the grid lines seen through the cards. The names are now set only while the menu moves |
| **Glass theme detail** | A finer grid, a touch out of focus and fading towards the edges; three dim pools of light behind the glass; panes with a stronger frost (22px), a faint sheen from the top left, a fine grain, an edge that catches the light at the top and fades along the sides, and a soft shadow; a card lifts a little under the pointer; "on" buttons and the selected menu entry are lit panes. Text checked on the real pixels: all at AA or better |

## What is new in 1.1.11

| Area | Change |
|---|---|
| **Stacked Column Chart** | A new "Shown As": one column per group with its series stacked on top of each other, so each column is the group's total cut into its parts - for instance sales order lines per customer, split by product category. The tooltip adds the column's total. It reads the same figures as a bar chart: drill-down, click-through, Split By (own or related model), exports all work as they do there |
| **Readable lists in dialogs** | A list inside a form on a dark or Glass theme - the Drill-Down levels - no longer has a white header |

## What is new in 1.1.10

| Area | Change |
|---|---|
| **Split By Model** | A chart can be split by a field of a *related* model, not only of its own. The new **Split By Model** field lists the widget's model, then every model its records lead to through stored many-to-one fields - directly, two or three steps away - each with its route ("Product Category · via Product › Product Template › Product Category"). Pick one, then **Split By** lists that model's fields. Nothing is hard-coded: the routes are found from the model's own fields, as the designer (only models the model policy allows and the designer may read) |
| **How it reads** | The chart groups by the path (`product_id.product_tmpl_id.categ_id.name`) through Odoo's own group-by, as the reader: record rules apply on every model along the way. Clicking a bar of one series opens exactly the records it counted, a record with an empty step on the way included in "None". Saved in export files (`sub_group_model`, `sub_group_path`) and checked again on import |
| **Split By on text** | Split By also takes text (char) fields, such as a category's name |

Several routes to the same model are different splits and each is offered: an order's customer, invoice address and delivery address are all contacts. Models reached only through a many-to-many field - a product's attributes, for instance - are not offered: Odoo's group-by follows many-to-one fields only, and a line with three attribute values would be counted three times.

## What is new in 1.1.9

| Area | Change |
|---|---|
| **Size follows the kind** | A widget switched to another kind in its Edit form gets a card that fits: a KPI made into a bar chart becomes chart-sized (6 x 7) instead of a chart squeezed into a KPI's corner, and back again. A widget sized by hand keeps its size, grown only to the new kind's minimum. Whatever it now covers moves down, and the dashboard shows the new layout at once. The upgrade repairs charts and lists already saved below their minimum |
| **Readable dialogs** | On a dark or Glass theme, text Odoo draws in its own colours is now readable in the Edit dialog and other forms: the active tab (was white on white), the field path in a domain ("Stage > Is Won Stage?", was white on light grey), "New Rule", "Match all records" and the "?" beside a label (Odoo's purple and teal). Links use a new theme colour, `--link`, held to 5.2:1 on every surface |

## What is new in 1.1.8

| Area | Change |
|---|---|
| **Glass theme** | A "Glass theme" button in the Appearance panel: clear frosted glass on deep navy, thin light edges, white text, a faint grid behind. For this dashboard only or for every dashboard, like the other settings. The theme colour and mode are kept and come back when it is turned off. Every colour is still checked for WCAG AA |

## What is new in 1.1.7

| Area | Change |
|---|---|
| **Top, then left** | "Compact blocks" now moves every widget to the top first, then to the left, so no empty space is left above or before it - after every drag, not only the first. A widget dropped further down or to the right floats back up into the first free place. Shown live while dragging (the placeholder is the cell it will land in) |
| **On by default** | Compact blocks is on for every dashboard, new and existing (the upgrade turns it on). Turn it off in the arrange toolbar to place widgets freely, gaps included; the choice is saved with the layout |

## What is new in 1.1.6

| Area | Change |
|---|---|
| **Slide into the gap** | A widget dragged away leaves its place to the widget right next to it in the same row, if that one has exactly the same size: it slides left into the empty place (and the next one into the place it left, along the row). No exact fit, nothing moves. Shown live while dragging; one Ctrl+Z undoes it |

## What is new in 1.1.5

| Area | Change |
|---|---|
| **Swap** | Drop a widget on one of the same size and they swap: the other takes the dragged one's old place - only if it fits there exactly (same size, nothing else in the way); otherwise it is pushed down as in 1.1.4. While dragging, nothing moves yet: the other widget is marked and its new place shown (⇄); one Ctrl+Z undoes the swap |

## What is new in 1.1.4

| Area | Change |
|---|---|
| **Arranging** | Only the dragged or resized widget changes, plus the widgets it would cover - pushed straight down just far enough, cascading only on a real collision. Everything else stays exactly where it is; gaps stay. A dashed placeholder shows the landing cell; pushed widgets glide (150 ms). See `docs/ARRANGING.md` |
| **Compact blocks** | Per dashboard, in the arrange toolbar: widgets float up to close vertical gaps, in order, never sideways (1.1.7: also to the left, and on by default) |
| **Control** | Undo / redo (Ctrl+Z / Ctrl+Y and toolbar buttons), Discard back to exactly the layout before arranging, size limits per kind, arrow keys move and Shift+arrows resize the focused widget, auto-scroll at the screen edge, touch |
| **Placement** | A widget saved over another (created outside the dashboard) is shown in the first free cell, once, without moving the rest; narrow screens show one column and never overwrite the desktop layout |
| **Upgrade** | New `layout_compact` field: upgrade the module |

## What is new in 1.1.3

| Area | Change |
|---|---|
| **Per dashboard** | Every dashboard has its own menu position, theme colour and Light / Dark / Auto, applied the moment it opens - from a menu, the switcher, a direct link, back / forward or a reload - before its first frame. A dashboard nobody has customised follows the defaults |
| **Panel** | "Appearance: <dashboard>"; edits this dashboard only, or - after a confirmation - all dashboards (sets the default and clears that setting from every dashboard). Shows which settings are the dashboard's own; Reset this dashboard, Reset everything |
| **Menu** | A colour dot beside each dashboard in the menu and the switcher |
| **Lifecycle** | Settings are keyed by the dashboard's id: renaming or reordering changes nothing; deleting a dashboard drops its settings, and settings of dashboards deleted elsewhere are cleared on load (`existing_board_ids`) |
| **Storage** | `localStorage["dashAppearance:v1"] = { defaults, overrides }` through a two-function adapter that can be pointed at a server instead; a second tab follows changes live. 1.1.x settings become the defaults |

## What is new in 1.1.2

| Area | Change |
|---|---|
| **Any colour** | The six presets are replaced by one colour picker, a hex field and a hue slider. Every theme colour - backdrop, glass, lines, hover and pressed fills, text, focus ring, chart series, widget edges - is generated from that one colour, live while dragging, saved when let go. A 1.1.1 preset carries over as its colour |
| **No leftovers** | No colour is written in the stylesheet or the markup any more: borders, shadows, glow, hover, pressed, focus and selected states, Bootstrap's buttons and inputs, and the dropdowns, popovers and dialogs opened from the dashboard all read the theme. No white or grey flash on click, no purple focus glow |
| **One root** | The variables are written in one pass on `<html>` while a dashboard is on screen - before its first render, so there is no flash of the default theme - and removed when it leaves |
| **Readable** | Text, muted text and text on the accent are checked at 4.5:1 on every surface, focus ring, chart marks and edges at 3:1, and moved until they pass, whatever the colour (white, black, grey and pure primaries included) |

No data change: restarting the server is enough; the upgrade is optional.

## What is new in 1.1.1

The dashboard screen's look and navigation. Nothing about data, sharing or
security changes.

| Area | Change |
|---|---|
| **Look** | Frosted glass on a coloured backdrop: the header card (switcher, period, filters), every widget card, the charts. The widget form's preview and the wallboard keep the plain card |
| **Navigation** | The screen opens full screen; Odoo's top bar is hidden there and its own menu carries all of it - apps, this app's menus (with each dashboard's icon), search, the systray (chat, activities, company), the user menu and Log Out. It sits on the left, the right, or across the top, and folds to icons; on a phone it is a bar along the bottom |
| **Appearance** | A panel (palette button) for the menu position, six theme presets or a custom accent, Light / Dark / Auto. Text colours are chosen and checked for WCAG AA on every theme; charts follow the theme live. Choices are kept per browser (`localStorage`). See `docs/APPEARANCE.md` |
| **Icon** | A dashboard has an Icon (Where It Appears tab), shown in the menu; exported and imported with the dashboard |
| **Upgrade** | The new `icon` column takes its default; nothing else in the database changes |

## What is new in 1.1.0

| Area | Change |
|---|---|
| **Ownership and sharing** | Each dashboard has an Owner and Editors; it is shared with users and/or groups, enforced by record rules (outsiders cannot read its definition by RPC either). Roles: reader (any employee), **Designer** (own dashboards), **Administrator** (all; implied by Settings administrators) |
| **Menus** | Publishing is an explicit Show In Menu / Remove From Menu step; designers publish under Business Dashboards only, administrators also under another app's top menu; the menu is shown to exactly the people who may open the dashboard (audience groups and named people, owner, editors, dashboard administrators; within its company) through a hidden per-dashboard group kept in sync automatically |
| **Security fixes** | Model policy (deny-list in code + administrator allow-list), one checked domain evaluator, field-pointer and icon checks, import limits and preview, CSV/XLSX formula-injection guard, per-widget savepoint and 15-second time limit, caps on groups, series, rows and widgets, no raw error text on cards |
| **Reading** | My Dashboards with a switcher, Between Two Dates that really filters, KPI targets and direction, click-through on the clicked bar or slice, list paging and sorting, decimals, company currency, legend, per-widget refresh, phone layout |
| **Designing** | Add/Edit widget in a dialog with a live preview read as the designer; model and field pickers that work for non-admin designers; Arrange with Save/Discard and a stale-layout check; import wizard with preview; multi-dashboard JSON export |
| **Filters** | Grouped filters (OR inside a group, AND across), on-by-default filters, filterable fields mapped per model, readers' own conditions without typing a domain, private saved filters, "Filter not applied" on cards that a filter does not fit |
| **Drill-down** | Up to four levels per chart (year > quarter > month > day, or stage > salesperson > customer) with a breadcrumb on the card; "Open with" a window action of the designer's choice |
| **Dates** | List cells, day/hour labels, click-through titles and downloads show dates and times in the viewer's time zone and language date format; XLSX gets real date cells, CSV the text on screen |
| **Upgrade** | `migrations/19.0.1.1.0`: owners from creators, existing menus kept (flagged when outside the new policy), non-admin designers promoted to Administrator so they keep their rights, 1.0.0 rules replaced by new XML ids, display options defaulted so 1.0.0 dashboards render the same |

## Roles

| Role | Can |
|---|---|
| Reader (any internal user in the audience) | Open shared dashboards, change period/dates/filters for themselves, add conditions, save private filters, click through, drill down, download |
| Designer | Also create dashboards (as owner), change/arrange/publish/export/share the ones they own or edit, delete the ones they own, import |
| Administrator | Everything on every dashboard of their companies, ownership transfer, Model Policy, menus under other apps |
| Portal / public | Nothing |

## Design decisions worth knowing

**Read as the viewer, always.** No `sudo()` touches a viewer's records; the
few `sudo()` calls read metadata (`ir.model`, `ir.model.fields`, action names)
or write the menu and layout after the edit right was checked. They are listed
in `SELF_AUDIT.md`.

**One evaluator.** Widget and filter domains go through a single
`safe_eval`-based helper with a fixed context; readers never send domain text,
only `{field, operator, value}` conditions on fields the designer exposed.

**Exports are the data, not a picture.** CSV and XLSX come from the same read
that drew the widget, at the drill level and page on screen.

## Documentation

- `docs/USER_GUIDE.md` (`.pdf`, `.docx`) - every screen, field, role and message, for non-technical readers
- `docs/USE_CASES.md` (`.pdf`, `.docx`) - 41 numbered test scenarios on the demo database
- Development record (security audit, spec, test plan, testing log, self-audit, independence review): `dev_docs/kx_dashboard_designer_v2/` and `review/`

## Apps listing

- `static/description/index.html` - the KoderXpert canvas page, **generated**: edit
  `listing-content.json` (written by `dev_docs/kx_dashboard_designer_v2/scripts/write_listing_content.py`)
  and rebuild with the pinned generator
  `python3 dev_docs/_shared/kx_canvas_generator/scripts/build_index.py listing-content.json static/description`.
  Never edit the built page by hand.
- `static/description/images/screens/` - 30 walkthrough screenshots (1030x717, captured at
  1440x1002, device scale 2, Europe/Brussels) and `manifest.json` (login, URL, what each shows,
  SHA-256); `images/overview.gif` (900x626, one workflow: a designer adds a widget, a reader
  filters, drills from year to day and opens the order).
- `static/description/shots.json` - the capture plan; recapture with the commands in its
  `_recapture` list (a disposable copy of `kx_dashboard_v2_test`, prepared by
  `dev_docs/kx_dashboard_designer_v2/scripts/prepare_capture_db.py`).
- `static/description/banner.gif` (750x375) - the store cover, frame surgery on the KoderXpert
  reference film (kx-banner-logo-kit) with the module logo `docs/banner/logo.png` ("BOARDS")
  and the ten feature titles; the full-size film is `docs/banner/banner-full.gif`.
- Manifest `images`: `banner.gif`, then `icon.png`.

## Verifying it

```bash
cd /home/nikunj/Documents/workspace/V19/odoo
PYTHONPATH=<dir with websocket-client> ./odoo19e/bin/python odoo-bin \
  -d kx_dashboard_v2_check --http-port=8340 --gevent-port=8341 \
  --addons-path=./addons,/home/nikunj/Documents/workspace/kx_custom_v19/v19_tools_migrated,\
/home/nikunj/Documents/workspace/kx_custom_v19/git_custom_modules/kx_demo_19_community \
  -i kx_dashboard_designer,kx_dashboard_query_widgets --test-enable \
  --test-tags /kx_dashboard_designer,/kx_dashboard_query_widgets --stop-after-init
```

Expected: `0 failed, 0 error(s) of 494 tests`, 20 tours "tour succeeded", the
Hoot suite "Test suite succeeded". Add `/home/nikunj/Cursor/enterprise` before
the custom paths and `-i web_enterprise` for the Enterprise run. The upgrade
test from 19.0.1.0.0 is `tests/upgrade/run_upgrade_test.sh <ce|ee> <work dir> [port]`.

`--addons=` is silently ignored by `odoo-bin`; only `--addons-path` works.
