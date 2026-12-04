# Functional specification — `kx_dashboard_designer`

Written during Phase 1 from the vendor module. The source was open only while
this document, `SECURITY_NOTES.md` and `ENHANCEMENT_IDEAS.md` were written, and
is closed before any implementation.

- **Worklist row:** 32, `ks_dashboard_ninja` ("Dashboard Ninja"), Ksolves India
  Ltd., listed at €279.
- **Source used:** the 17.0 copy at
  `…/All modules/odoo-17.0/appstore_addons/ks_dashboard_ninja`, manifest
  `17.0.1.9.0`, named "Dashboard Ninja with AI" and priced €422.35 in its own
  manifest. Two older copies exist on this machine (15.0.1.0.7 and 13.0.3.1.4);
  the 17.0 one is the newest, the most complete and the closest to the target,
  so it is the one read. **The AI features it adds over the €279 product are
  out of scope for this row** — see §7.
- **Vendor series:** 17.0 — declared outright.
- **Target series:** 19.0.
- **Proposed technical name:** `kx_dashboard_designer` — you design dashboards,
  and "designer" is the plain word for it. Runner-up `kx_business_dashboard`.
  Deliberately not a `kx_`-prefixed transliteration of the vendor's name, and
  deliberately not `kx_dashboard_builder`, which would read as a sibling of row
  31's `kx_report_builder` and invite confusion between two different products.
- **Licence:** OPL-1 (the vendor's is also OPL-1).
- **Enterprise dependency:** none. The vendor depends on `base`, `web`,
  `base_setup`, `bus` and `base_geolocalize`.
- **Source completeness:** complete, and then some — see §8.

---

## 1. What the vendor module does

It is a **dashboard designer**. An administrator assembles a dashboard from
*items*, arranges them by dragging on a grid, and the dashboard becomes a menu
item that other users open like any other screen.

An item is defined against an Odoo model, and carries:

- a **domain** deciding which records it counts;
- a **group-by** field (the x-axis), an optional **sub-group-by** (the series),
  and for date fields an interval — day, week, month, quarter, year;
- a **measure**: a count of records, or the sum/average/minimum/maximum of a
  numeric field, with a second measure available for comparison;
- a **date filter** on a chosen date field, from a list of about thirty
  relative periods (today, this quarter, last 90 days, past till now, …);
- presentation: a title, an icon, a colour theme, a layout variant, number
  formatting (global / Indian / exact), and a target or goal line.

**Eighteen item types** are offered: tile, KPI, list view, to-do, and fourteen
chart shapes — bar, horizontal bar, line, area, pie, doughnut, polar area,
radial bar, scatter, radar, flower, map, funnel and bullet.

A dashboard itself carries a name, the menu it appears under, a menu sequence,
a default date filter that cascades to its items, an auto-refresh interval, a
group-access list, predefined filters and user-defined custom filters, and an
optional set of alternative layouts of the same dashboard.

Around that: dashboards can be exported and imported as JSON, items can be
exported individually, chart and list data can be exported to XLSX and CSV, and
the whole dashboard can be printed to PDF. A to-do item type keeps checklists
on the dashboard. Clicking a chart segment or tile can open the underlying
records.

### 1.1 The three data sources

A dashboard item reads from one of:

| Source | How |
|---|---|
| **Odoo** | The normal case: a model, a domain, a group-by, a measure |
| **Excel** | An uploaded `.xlsx`/`.xls` becomes a new Odoo model whose columns are the spreadsheet's, populated row by row |
| **CSV** | The same, from a `.csv` |

The Excel and CSV paths are not a reporting feature but a data-import feature:
they call `ir.model.create` at run time to make a model, add a field per
column, then insert the rows. They are also where the module's worst defect
lives — `SECURITY_NOTES.md` #1.

## 2. Data model

| Vendor model | What it holds |
|---|---|
| The dashboard | Name, menu, menu sequence, group access, default date filter, refresh interval, grid layout as a JSON string, formatting, template |
| The item | Everything in §1 — roughly 250 fields on one model |
| A child dashboard | An alternative layout of the same dashboard |
| A predefined filter | A named domain offered on the dashboard's filter bar |
| A custom filter | The same, saved by a user rather than by the designer |
| An item action | What clicking the item does |
| A goal / target line | A value to draw across a chart |
| A multiplier line | A scaling factor applied to a measure |
| To-do header and description | The checklist item type's own records |
| A dashboard template | A starting point offered when creating a dashboard |
| Group-by lines, CSV group-by lines | Column definitions for the spreadsheet import |

The item model is one Python file of **4,534 lines**, with about forty
`@api.onchange` handlers on it.

## 3. Screens

| Screen | Who | What |
|---|---|---|
| The dashboard | Anyone the group access allows | A grid of items, a filter bar, a date filter, export and print buttons |
| Dashboard configuration | Administrator | The dashboard's own form: name, menu, access, filters |
| Item configuration | Administrator | The item form — model, domain, group-by, measure, type, appearance |
| Import / export | Administrator | JSON in and out |

## 4. Roles

The vendor declares **one** group, "Show Full Dashboard Features", implied from
`base.group_system`.

It does not do what it appears to do. The access file grants **every internal
user** full create, write and unlink on the dashboard, the item and every
related model, so the group gates which buttons are drawn and nothing else. Any
employee can create, alter or delete any dashboard in the database through an
ordinary RPC. `SECURITY_NOTES.md` #2.

The access file also **widens two of Odoo's own** access rules, which is the
more serious half — `SECURITY_NOTES.md` #3.

Company separation exists for items (a record rule on `ks_company_id`) but not
for dashboards.

## 5. Behaviour and edge cases a rebuild must cover

- **A dashboard is a menu.** Creating one creates an `ir.ui.menu` and a client
  action; deleting one must remove them, and uninstalling must remove all of
  them. A menu pointing at a deleted action breaks the menu tree for everybody.
- **The date filter cascades.** A dashboard-level period applies to every item
  that has a date field configured, unless the item overrides it.
- **Grid geometry must survive a reload.** Positions and sizes are stored per
  dashboard; a resize is saved, and the layout must come back as it was.
- **A domain that no longer parses** — because a field was removed, or a model
  uninstalled — must fail visibly on that item and leave the rest of the
  dashboard working.
- **An item whose model the reader cannot access** must not leak counts. This
  is the case a dashboard tool gets wrong most often.
- **Grouping by a many2one** shows names, not ids; grouping by a selection
  shows labels, not stored values; grouping by a date needs an interval.
- **Refresh** must not stack requests when a dashboard is left open.

## 6. What the KX module must do differently

Decisions taken now so Phase 2 builds to them.

### 6.1 No third-party charting library

The vendor bundles **amCharts 5** (`index.js`, `xy.js`, `map.js`, `percent.js`,
`radar.js`, `exporting.js`, the `worldLow` geodata and four theme files) *and* a
copy of **Chart.js 2.8.0**, *and* jsPDF, pdfmake, html2canvas, canvg, gridstack
and spectrum — about **12 MB** of JavaScript, of which **5 MB is source-map
files** that do nothing at run time.

amCharts is commercially licensed. Shipping it inside a paid module is a
commercial decision with a licence attached, and it is not one to take by
default.

It is also unnecessary. **Odoo 19 ships Chart.js itself**, at
`web/static/lib/Chart/Chart.js`, in a declared asset bundle `web.chartjs_lib`
together with the luxon date adapter — it is what the standard graph view
draws with. A dashboard module can include that bundle and get bar, line, area,
pie, doughnut, polar-area, radar, scatter and bubble charts with **no bundled
library and no third-party licence**.

The item types that Chart.js cannot draw — map, flower, funnel, bullet, radial
bar — are dropped, and §7 says so plainly rather than quietly shipping fewer.

### 6.2 Defining a dashboard is administration; reading one is not

The vendor's single group is decorative. The KX module separates the two
properly: a **Dashboard Designer** role to create and change dashboards, and
per-dashboard group access deciding who may open one. Every check is applied on
the server, in the method that acts, not by hiding a button.

### 6.3 Odoo's own access rules are not widened

The vendor grants every internal user **write on `ir.ui.menu`**, where Odoo
core grants that to `base.group_system` alone. That is not a dashboard feature;
it lets any employee rename, re-parent or re-point any menu in the database.

The KX module creates its menus with `sudo()` from code that has already
checked the caller holds the designer role — which is what row 31's
`kx_report_builder` does, and is the reason no widening is needed.

### 6.4 An item shows only what its reader may see

Every item's query runs **as the reader**, through the ORM, so record rules and
access rights apply. Where the reader cannot access the model at all, the item
says so instead of showing a number. This is the opposite of row 31's report
builder, where a database view genuinely cannot carry record rules; here there
is no reason to leave the ORM, so we do not.

### 6.5 No runtime schema generation from uploaded files

The Excel and CSV data sources are dropped. They are a data-import product
bolted onto a dashboard product, they create models and fields at run time, and
their insert path is a SQL injection (`SECURITY_NOTES.md` #1). A customer who
wants to chart a spreadsheet should import it into a model with Odoo's own
importer and point a dashboard item at that.

### 6.6 One model, not two hundred and fifty fields

The vendor's item model carries every option for all eighteen types in one flat
record, which is why it is 4,534 lines and forty onchanges. The KX design
separates what every item has from what a particular type has, so that adding a
type does not widen the table.

### 6.7 Nothing dead ships

The vendor ships 6,273 lines of its own JavaScript that the manifest comments
out of the asset bundle — `ks_dashboard_ninja.js` alone is 3,847 lines — plus
5 MB of source maps. Whatever is in the KX module is loaded and used.

## 7. What the KX module will not do

Stated here so it is a decision, not an omission, and so the listing page can
say it.

- **No AI narration.** The 17.0 source adds an "explain this dashboard" feature
  calling an external model with an API key, and `gTTS` to read the answer
  aloud. That belongs to the dearer variant, sends business data to a third
  party, and is not row 32's product.
- **No spreadsheet-to-model import.** §6.5.
- **No map, flower, funnel, bullet or radial-bar item.** §6.1.
- **No PDF export of the whole dashboard.** Printing a canvas to PDF needs
  jsPDF plus html2canvas plus canvg — about 600 KB of libraries for a feature
  the browser's own print does adequately. Chart and list data still export to
  XLSX and CSV.
- **No pandas, xlrd, openpyxl or gTTS.** The vendor declares all four as hard
  external dependencies, so the module refuses to install without them.

## 8. Size, and where the vendor's size comes from

| | Vendor (17.0) | Notes |
|---|---|---|
| Python | 7,982 lines | 5,927 of them in two files |
| Own JS / XML / SCSS | 22,607 lines | of which **6,273 are commented out of the assets** |
| Bundled libraries | ~12 MB | of which **~5 MB are `.map` files** |
| Data / views / security | ~6,800 lines | includes 28 pre-built demo items |

The rebuild's effort is not in the Python. It is a front-end product: a grid, a
configuration form, and eighteen — in our case nine — ways of drawing a number.
That is the honest reading of this row, and §9 is the recommendation that
follows from it.

## 9. Recommendation, for the Phase 1 review

This row is materially larger than anything before it on the worklist.
Rows 27–31 were one to two days each; this is a front-end build, and the useful
question is which of three shapes it should take.

| Option | What ships | Rough cost |
|---|---|---|
| **A — Core designer** | Dashboards, menus, grid layout, group access, date filter, and nine Chart.js item types plus tile, KPI and list. No import/export, no to-do, no custom filters. | The smallest thing that is a product |
| **B — Core plus the working parts** | A, plus dashboard JSON import/export, predefined and custom filters, item click-through to records, XLSX/CSV export, auto-refresh | What the €279 listing actually promises, minus what §7 drops |
| **C — Faithful** | B, plus the remaining item types, which means licensing amCharts or writing five chart types by hand | Not recommended — the licence is a commercial decision and the five types are the least-used |

**Recommendation: B.** It is the honest match for the price point, it needs no
third-party licence because Odoo 19 already ships the charting, and everything
in §7 is a defensible omission rather than a gap.

---

## 10. Version notes — 17.0 to 19.0 (Phase 0)

Checked against the 19.0 source on this machine. Rows marked **confirmed** were
verified by reading it, not inferred.

| Area | 17.0 (vendor) | 19.0 | Status |
|---|---|---|---|
| Charting library | amCharts 5 + own Chart.js 2.8 copy, bundled | `web/static/lib/Chart/Chart.js`, bundle `web.chartjs_lib`, with `chartjs-adapter-luxon` | **Confirmed.** The single most consequential finding for this row |
| `name_get()` | Overridden on the item model | Removed; `_compute_display_name` instead | **Confirmed** — `name_get` no longer exists in `odoo/orm/models.py` |
| `_read_group` | Old signature | `_read_group(domain, groupby, aggregates, …)`, plus `_read_grouping_sets` for several groupings in one query | **Confirmed.** The vendor issues many separate `read_group` calls; grouping sets may replace several |
| List view tag | `<tree>` | `<list>` | Confirmed on earlier rows |
| Group category | `ir.module.category` on the group | `res.groups.privilege` | Confirmed on earlier rows |
| Menu group field | `groups_id` | `group_ids` | Confirmed on row 31 — writing the old name fails outright |
| SQL constraints | `_sql_constraints` | `models.Constraint` | Confirmed on earlier rows |
| `create` | `@api.model_create_multi` already used | unchanged | — |
| jQuery | Available | Gone from `web.assets_backend`; only `web.tests_assets` pulls it | Confirmed on an earlier row. The vendor's spectrum colour picker is a jQuery plugin |
| `.less` | — | Not compiled; SCSS only | Confirmed on an earlier row |
| Demo data | On by default | **Off** unless `--with-demo` | Confirmed on row 31 |
| Uninstall hook | `uninstall_hook(cr, registry)` | `uninstall_hook(env)` | Confirmed on row 31 |
| Owl components | Owl 2 | Owl 2, but `web` component and hook paths have moved | **To verify per import** during Phase 2, against the 19.0 source rather than from memory |
