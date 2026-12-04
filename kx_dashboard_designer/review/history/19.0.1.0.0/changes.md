# Change & Independence Review - kx_dashboard_designer

_Before: the vendor module. After: the KoderXpert rebuild. Generated 2026-08-25 from `review/independence.json` + `review/review-content.json`._

|  | Before (vendor) | After (KoderXpert) |
| --- | --- | --- |
| Module directory | ks_dashboard_ninja | kx_dashboard_designer |
| Manifest name | Dashboard Ninja with AI | Dashboard Designer |
| Author | Ksolves India Ltd. | Koderxpert Technologies Private Limited |
| License | OPL-1 | OPL-1 |
| Manifest version | 17.0.1.9.0 | 19.0.1.0.0 |
| Odoo series | 17.0 (declared) | 19.0 (declared) |
| Depends | base, web, base_setup, bus, base_geolocalize | base, web |
| Source files | 153 | 25 |
| Source lines | 36622 | 3910 |
| Models declared | 24 | 4 |
| Reviewed on | 2026-08-25 | 2026-08-25 |

**Scan verdict: BLOCKED**

> Every FAIL and REVIEW below has to be either fixed in the module or justified in section 8 before this module ships.


## 1. Summary

Both products let an administrator assemble a dashboard from their own records and give it a menu. The vendor module is 153 files and 36,622 lines, of which about 12 MB is bundled JavaScript - amCharts 5, which is commercially licensed, plus a second copy of Chart.js, jsPDF, html2canvas, pdfmake, canvg, gridstack and spectrum - and of which roughly 5 MB is source-map files that do nothing at run time and 6,273 lines are the vendor's own JavaScript commented out of its asset bundle. This is 25 files and 3,910 lines and bundles nothing at all: Odoo 19 ships Chart.js and declares it as `web.chartjs_lib`, so nine chart shapes arrive by including a bundle. Three findings from Phase 1 drove the rest. The vendor's spreadsheet import builds an INSERT by wrapping every cell of an uploaded file in quotes and executing it, so the data source is dropped entirely. Its access file grants every internal user full create, write and unlink on every one of its tables - making its one group decorative - and additionally grants them write on ir.ui.menu, where Odoo core grants that to administrators alone. And every figure here is an aggregate read through the ORM as the person looking at it, so record rules apply; the scope agreed with the customer was the core designer plus import/export, filters, click-through and data export, with the AI narration, the map, funnel, bullet, flower and radial-bar item types and the whole-dashboard PDF deliberately out.


## 2. How this rebuild was done

| Step | Record | Notes |
| --- | --- | --- |
| Vendor source opened | 2026-08-25, for Phase 1 | The vendor tree was read once, to produce docs/spec.md, docs/SECURITY_NOTES.md and docs/ENHANCEMENT_IDEAS.md. Three copies exist on this machine - 13.0, 15.0 and 17.0 - and the 17.0 one was read because it is the newest, the most complete and the closest to the target. Those documents describe behaviour and defects in prose; none of them reproduces vendor code, identifiers or strings. |
| Vendor source closed | 2026-08-25, before any implementation began | The build paused at the Phase 1 review point for a scope decision, and the source was already closed when it did. Reopened only for this review. No module code was written or edited while it was open. |
| Built from | docs/spec.md, docs/SECURITY_NOTES.md, docs/ENHANCEMENT_IDEAS.md | the build reads these, never the vendor tree |
| Target Odoo series | 19.0 | per the KX manifest |
| Vendor Odoo series | 17.0 | manifest version key '17.0.1.9.0' |

Odoo 19 core was read freely and heavily: web/__manifest__.py for the chartjs bundle, views/graph/graph_renderer.js for how the standard graph view loads and configures it, core/colors/colors.js for the palette, webclient/actions for how a Component is registered as a client action, orm/models.py for the _read_group contract, ir_rule.py and base's own ir.model.access.csv for what core actually grants. Core is LGPL and is the reference this pipeline points at. Several of those readings changed the design and are recorded in docs/spec.md section 10 with file and line.


## 3. Version migration - changes that are not ours to claim

The vendor module targets **Odoo 17.0** and this module targets **Odoo 19.0**. Some differences below exist only because the framework changed between those releases. They are listed here so they are not counted as KoderXpert enhancements - and so that the reverse mistake is caught too: vendor-era syntax surviving in the KX module would mean a file was carried over rather than rebuilt.


### 3.1 Vendor-era syntax found in the vendor module

| Pattern | Removed in | Occurrences | What the KX module must do instead |
| --- | --- | --- | --- |
| js_odoo_define | 17.0 | 6 in 6 file(s) | the legacy odoo.define module system was dropped in 17.0; use ES module syntax with /** @odoo-module */ |
| py_create_single | - | 1 in 1 file(s) | override create with @api.model_create_multi and a vals_list signature |
| py_name_get | 17.0 | 1 in 1 file(s) | name_get() was replaced by the _compute_display_name compute in 17.0 |
| qweb_t_esc | 15.0 | 152 in 19 file(s) | t-esc is deprecated in favour of t-out |
| qweb_t_raw | 15.0 | 2 in 2 file(s) | t-raw was removed in 15.0 and is an XSS vector; use t-out |
| xml_attrs | 17.0 | 3 in 1 file(s) | attrs= was removed in 17.0; put invisible/readonly/required directly on the node as a python expression |
| xml_settings_legacy | 17.0 | 1 in 1 file(s) | settings pages use <app>/<block>/<setting> from 17.0; confirm the 19.0 markup |
| xml_tree_tag | 18.0 | 15 in 4 file(s) | the list view root tag is <list> from 18.0; <tree> is the vendor era |
| xml_view_mode_tree | 18.0 | 6 in 4 file(s) | view_mode should read list,form on 18.0+ |


### 3.2 Vendor-era syntax surviving in the KX module

None. No error-severity vendor-era pattern survives in the KX module.


### 3.3 Migration decisions taken

| Area | Vendor approach (17.0) | KX approach (19.0) | Why |
| --- | --- | --- | --- |
| Charting | amCharts 5 and a copy of Chart.js 2.8.0, both bundled | `('include', 'web.chartjs_lib')` | 19.0 ships Chart.js at web/static/lib/Chart/Chart.js and declares it as a bundle, with the luxon date adapter, and the standard graph view draws with it. This is a version fact before it is a design choice: on 17.0 the bundle exists too, but the decisive point is that nothing needs vendoring. |
| `name_get()` | Overridden on the item model | Gone; `_compute_display_name` instead | Removed. `name_get` no longer exists anywhere in odoo/orm/models.py. |
| `_read_group` | The older signature, called once per measure and per comparison | `_read_group(domain, groupby, aggregates, ...)` | Changed signature. 19.0 also adds `_read_grouping_sets` for several groupings in one round trip, noted in ENHANCEMENT_IDEAS E3. |
| The group field on a menu | `groups_id` | `group_ids` | Renamed at ir_ui_menu.py:29. Writing the old name fails outright. |
| The group field on a record rule | `groups` | `groups` - unchanged | Worth listing precisely because the one above changed and this one did not, so the same module spells the same idea two ways. Getting it wrong stopped the module installing, which is the better half of the news. |
| Group category | `ir.module.category` on the group | `res.groups.privilege` | New in 19.0. |
| SQL constraints | `_sql_constraints` | `models.Constraint` | Superseded. |
| An act_window returned from Python | `view_mode` alone was enough | `views` as well | 19.0's action service maps over `action.views` without checking it exists, so a dictionary carrying only view_mode produces a TypeError in the browser and nothing at all on screen. |
| Demo data | Installed unless `--without-demo` | **Not** installed unless `--with-demo` | The default flipped at odoo/tools/config.py:233. Costs an hour if met as 'why is my dashboard empty'. |


## 4. Feature parity - before vs after

| Capability | Vendor (before) | KoderXpert (after) | Status | Note |
| --- | --- | --- | --- | --- |
| Assemble a dashboard from widgets over any model, with a domain, a group-by and a measure | Yes | Yes | Parity | The shared idea, and about as far as the similarity goes. |
| A dashboard becomes a menu item | Yes | Yes | Parity | The mechanism differs entirely - see the security section on how the vendor made room for it. |
| Drag and resize widgets on a grid | Yes, via gridstack | Yes, CSS grid and about 150 lines of pointer handling | Enhanced | One fewer library, pointer events rather than mouse events so a touchscreen needs no second code path, and widgets push each other down rather than stacking. |
| Chart types | Fourteen, drawn by amCharts 5 and Chart.js | Nine, drawn by the Chart.js Odoo already ships | Deliberately reduced | Map, funnel, bullet, flower and radial bar are not carried over. Chart.js cannot draw them, and the alternative is licensing amCharts commercially into every copy we sell - a commercial decision, not an engineering one, and not one to take by default. The listing page says which nine, rather than implying fourteen. |
| Relative date periods, cascading from the dashboard | Yes, about thirty | Yes, thirty-one | Enhanced | Resolved in the reader's own timezone and week start, with half-open bounds so consecutive periods tile exactly, and with a comparison figure for the period before. Twenty-two tests, because this is the part most likely to be wrong at a boundary. |
| Predefined and user-saved filters | Yes | Yes | Enhanced | A personal filter is saved through a method that sets the owner from the session, and a record rule means nobody else can read or change it. A filter id from the browser that belongs to another dashboard is ignored. |
| Click a widget to open the records behind it | Yes | Yes, carrying the period and the active filters | Enhanced | So the list is the same set of records the widget counted, rather than the model's default. |
| Export a dashboard definition as JSON, and import one | Yes | Yes | Enhanced | Models and fields are named rather than numbered, so a definition moves between databases where ir.model ids differ. An import of a dashboard that is already here is renamed rather than refused, and one naming an uninstalled model keeps every other widget and says which it left out. |
| Export a widget's data | Yes - XLSX and CSV, plus PDF of the whole dashboard | XLSX and CSV | Deliberately reduced | The PDF path needs jsPDF, html2canvas and canvg - about 600 KB of libraries to produce what the browser's own print already produces. What people want from a chart is the numbers. |
| Auto-refresh | Yes | Yes | Enhanced | Never overlapping a fetch, never fetching while the tab is hidden, and stopping when the component goes away. A wall display left open for a fortnight makes one request per interval rather than a backlog. |
| Multi-company separation | On widgets only | On the dashboard and its widgets together | Enhanced | Filtering the contents and not the container produces a dashboard with holes in it rather than an error, which is the harder failure to notice. |
| Separating who designs a dashboard from who reads one | Nominally - one group, and every internal user granted full create, write and unlink on every table anyway | Yes, and enforced in the methods as well as the access rules | Enhanced | See the security section. Rearranging counts as designing, because moving a tile changes what everybody else sees. |
| Spreadsheet and CSV upload becoming a queryable model | Yes | Deliberately not carried over | Deliberately dropped | It is a data-import product inside a dashboard product, it creates models and fields at run time, and its insert path is a SQL injection. Odoo's own importer already does the job; ENHANCEMENT_IDEAS R1 records that this must stay rejected. |
| AI narration of a dashboard, read aloud | Yes, in the 17.0 'with AI' variant | Deliberately not carried over | Deliberately dropped | It sends business data to a third party, needs an API key in the database, and the vendor grants every employee write access to that key. It also belongs to a dearer product than the one this row is priced for. |
| A to-do checklist widget | Yes | Deliberately not carried over | Deliberately dropped | A checklist is not a figure. It is 1,525 lines of the vendor's JavaScript - all of it commented out of their own asset bundle - and Odoo already has activities and projects. |
| Alternative layouts of one dashboard | Yes - child dashboards | Not in this version | Deliberately dropped | A reasonable idea for a screen shown on both a wall and a laptop. The data model leaves room for it by keeping geometry on the widget rather than in a blob; ENHANCEMENT_IDEAS D3. |

Tally: Other 14, Parity 2.


## 5. Enhancements over the vendor module

| Enhancement | What it does | Where it lives |
| --- | --- | --- |
| Every figure is read as the person looking at it | A widget is an ordinary aggregate through Odoo's ORM, executed as the logged-in user, so record rules, access rights and multi-company filtering apply exactly as they do on the model's own screens. Two people open the same dashboard and correctly see different numbers, with nothing configured to make that happen. A widget over a model the reader cannot access renders a message in its own frame rather than a figure. | models/dashboard_widget.py:_target and :_figures - no sudo in the data path; tests/test_access.py asserts a widget over ir.model.access says so to an employee. |
| The one sudo, and where the line is | Odoo grants base.group_user 0,0,0,0 on ir.model.fields in core's own access file, so working out that a widget groups by `state`, that `state` is a selection and that its label is 'Status' is itself a forbidden read - and the dashboard was blank for every non-administrator while rendering perfectly for admins. Metadata now goes through one narrow helper that elevates; the figures do not. The vendor met the same wall and granted every internal user read on ir.model.fields and ir.model, which is widening two of Odoo's rules to avoid typing sudo(). | models/dashboard_widget.py:_meta, and the comment above it. Two tests pin both halves: an employee can open a dashboard with labelled groups, and still cannot read ir.model.fields directly. |
| Odoo's own access rules are not widened | The vendor grants every internal user WRITE on ir.ui.menu, where core grants that to base.group_system alone - so any employee can rename, re-parent or re-point any menu in the database, including Settings. It is there because creating a dashboard creates a menu and the menu is created as the user. Here menus are created with sudo() from a method that has already established the caller holds the designer role. | models/dashboard_board.py:_check_may_design and :_sync_menu; tests assert that an employee still cannot write to ir.ui.menu after installing, and that every access rule this module ships names a model of its own. |
| Nothing is bundled | Odoo 19 ships Chart.js and declares it as an asset bundle, so nine chart shapes cost one line in the manifest. No third-party licence is carried into any copy of this module, there is nothing vendored to re-test on the next Odoo release, and the palette is Odoo's own - so a dashboard chart and a graph view of the same data agree. | __manifest__.py assets, and static/src/dashboard/chart_widget.js:loadBundle. The vendor ships about 12 MB, including roughly 5 MB of source-map files that do nothing at run time. |
| A widget that cannot be read fails on its own tile | Every widget is fetched and rendered independently, and every failure - a removed field, an uninstalled model, a domain that no longer parses, an access error - is caught and returned as text in that widget's frame. A dashboard with one broken tile and eleven working ones is worth more than an error page, and the broken one says what is wrong with it. | models/dashboard_widget.py:_render_one; a test removes a field from a saved domain behind the ORM's back and asserts the rest still renders. |
| Widgets cannot be stacked on top of each other | CSS grid places two items claiming the same cells one over the other, and the one underneath simply disappears - which reads as a widget that has vanished. Widgets are pushed down until nothing overlaps: in the browser as you drag, for the feedback, and again on the server when the layout is saved, because 'the browser already checked' is not a guarantee about anything. | models/dashboard_board.py:compact and static/src/dashboard/dashboard_board.js:compact; three tests, including one where the payload never mentions the widget that has to move. |
| Periods are the reader's, and they tile | Thirty-one relative periods resolved in the reader's own timezone and week start, with half-open bounds - start inclusive, end exclusive - so consecutive periods tile without overlapping and a record written at midnight is counted once. A comparison figure asks the same question about an earlier day rather than subtracting months from two timestamps and hoping February behaves. | models/date_periods.py, kept free of the ORM so it can be tested before anything else exists; twenty-two tests including leap days, the month before the 31st of March, a quarter crossing a year, and a week starting on Sunday. |
| Values read the way the rest of Odoo reads | A many2one group shows the record's name, a selection shows its label rather than its stored value, a boolean reads Yes or No, and a date is formatted by the interval it was grouped by. In lists as well as in charts - which is worth saying because the first version got it right in the charts and wrong in the lists, and a status column reading `sale` where every other screen says 'Sales Order' is the single most common way a dashboard looks amateur. | models/dashboard_widget.py:_label and :_cell; tests for each on both paths. |
| A refresh that cannot pile up | The interval skips a tick if the previous fetch has not returned, does nothing while the tab is hidden, and stops when the component is unmounted. | static/src/dashboard/dashboard_board.js:startRefreshing. |
| Removable without trace | A dashboard's menu and client action are recorded on it and removed when it is deleted; uninstalling removes all of them. A menu pointing at an action that no longer exists breaks the menu tree for every user in the database. | __init__.py:uninstall_hook and models/dashboard_board.py:_drop_menu; a test reads the menu's action value back and asserts the menu tree still loads. |


## 6. New features with no vendor equivalent

| Feature | What it does | Where it lives |
| --- | --- | --- |
| A widget says what its number is | Every tile carries its measure and period as a subtitle - 'Sum of Total, This Quarter'. Eight lines of code, and the difference between a screenshot that still means something next month and one that does not. Almost no dashboard tool does this and almost every dashboard needs it. | models/dashboard_widget.py:_subtitle. |
| Data export rather than picture export | The two buttons on a widget download the rows behind it as XLSX or CSV, produced from the same query that drew it and re-read as the caller. The CSV carries a byte-order mark, because the overwhelmingly likely next step is opening it in Excel, which otherwise reads UTF-8 as the local code page and mangles every accented name. | controllers/dashboard_export.py. Sheet names are also stripped of the five characters Excel refuses and truncated at thirty-one, so a widget called 'Sales / Margin by month' does not produce a file that will not open. |
| A dashboard that moves between databases | Export names models and fields; import matches them by name, renames a collision rather than failing on a constraint, and reports what it could not build instead of refusing the file. | models/dashboard_board.py:export_definition, :import_definition and :_available_name; five tests. |


## 7. Independence evidence

| Gate | Result | What the scan measured |
| --- | --- | --- |
| G1 - Module technical name is kx_<feature> | PASS | directory is 'kx_dashboard_designer' |
| G2 - No kx/ks fragment inside identifiers or file names | PASS | 0 leaked identifier(s) |
| G3 - No non-standard identifier shared with the vendor | PASS | none |
| G4 - No non-skeleton file path shared with the vendor | PASS | 0 shared path(s) |
| G5 - No user-facing string survives verbatim | **FAIL** | 9 shared string(s) |
| G6 - No comment survives verbatim | PASS | 0 shared comment(s) |
| G7 - No asset shares a content hash with the vendor | PASS | 0 identical asset(s) |
| G8 - No file pair above the verbatim near-duplicate band | **FAIL** | 9 pair(s) >= 0.25, 60 flagged for review (unrelated-addon control: 41 - see references/plagiarism.md 12.1, this gate still has no usable control and a G8-only BLOCKED is unproven) |
| G9 - Structural similarity is no higher than to unrelated addons | PASS | vendor 0.255 vs control max 0.544 (lift 0.47, limit 1.60) |
| G10 - No vendor-era Odoo syntax survives in the kx module | PASS | 0 error-severity hit(s); 0 to verify against 19.0 source |
| G11 - kx manifest targets 19.0 with license and author set | PASS | version='19.0.1.0.0' license='OPL-1' author='Koderxpert Technologies Private Limited' |


### 7.1 Shared identifiers

| Kind | Shared with vendor | Names |
| --- | --- | --- |
| classes | 0 |  |
| csv_ids | 0 |  |
| field_defs | 0 |  |
| fields | 0 |  |
| methods | 0 |  |
| models | 0 |  |
| selectors | 0 |  |
| templates | 0 |  |
| xml_fields | 0 |  |
| xml_ids | 0 |  |

Standard Odoo vocabulary is excluded from these counts - 16364 names, taken from the built-in list plus every identifier used by the control addons.


### 7.2 Shared file paths, strings and comments

| Check | Count | Detail |
| --- | --- | --- |
| Non-skeleton file paths in both | 0 | none |
| User-facing strings verbatim in both | 9 | doughnut chart; horizontal bar chart; last 365 days; last 90 days; next quarter; polar area chart |
| Comments verbatim in both | 0 | none |
| Access-rule labels in both | 0 | none |
| Assets with an identical content hash | 0 | none |


### 7.3 Near-duplicate scan

Winnowed 9-token fingerprints, window 4. *Verbatim* keeps identifiers and string content, so it catches a literal copy. *Structural* blanks every name that is not Odoo or Python vocabulary, so it catches a copy whose identifiers were renamed.

| Kind | KX file | Vendor file | Containment | Band | KX lines |
| --- | --- | --- | --- | --- | --- |
| verbatim | security/dashboard_rules.xml | data/dn_data.xml | 0.357 | high | 1-2, 73-74 |
| verbatim | security/dashboard_rules.xml | data/sequence.xml | 0.308 | high | 1-1, 11-11, 19-20, 41-41, 50-53 |
| verbatim | security/dashboard_groups.xml | data/dn_data.xml | 0.286 | high | 1-1, 43-44 |
| verbatim | security/dashboard_groups.xml | data/sequence.xml | 0.282 | high | 1-2, 12-12, 30-30, 43-44 |
| verbatim | views/dashboard_widget_views.xml | views/ks_dashboard_csv_group_by.xml | 0.282 | high | 1-7, 27-27, 32-32, 44-44, 48-48 |
| verbatim | views/dashboard_board_views.xml | views/ks_dashboard_csv_group_by.xml | 0.274 | high | 1-7, 35-35, 41-44, 52-52, 67-67 |
| verbatim | views/dashboard_widget_views.xml | views/ks_dashboard_group_by.xml | 0.268 | high | 1-7, 27-27, 32-32, 44-44, 48-48 |
| verbatim | security/dashboard_rules.xml | security/ks_security_groups.xml | 0.260 | high | 2-2, 11-22, 41-74 |
| verbatim | views/dashboard_board_views.xml | views/ks_dashboard_group_by.xml | 0.260 | high | 1-7, 35-35, 41-44, 52-52, 67-67 |
| verbatim | static/src/dashboard/widget_card.xml | static/src/xml/ks_dashboard_ninja_item_templates.xml | 0.231 | investigate | 1-2, 107-107 |
| verbatim | views/dashboard_widget_views.xml | views/ks_key_fetch.xml | 0.210 | investigate | 4-7, 17-17, 27-27, 32-32, 44-44 |
| verbatim | static/src/dashboard/widget_card.xml | static/src/widgets/ks_item_type_selection/ks_item_type_selection.xml | 0.207 | investigate | 1-2, 34-34, 46-46, 62-62, 94-98 |
| verbatim | static/src/dashboard/dashboard_board.xml | static/src/xml/ks_dashboard_ninja_item_templates.xml | 0.205 | investigate | 1-2, 89-89 |
| verbatim | static/src/dashboard/dashboard_board.xml | static/src/widgets/ks_bullet_chart/ks_bullet_chart.xml | 0.200 | investigate | 1-2, 50-50, 87-89 |
| verbatim | static/src/dashboard/dashboard_board.xml | static/src/widgets/ks_funnel_chart/ks_funnel_chart.xml | 0.197 | investigate | 1-2, 50-50, 87-89 |
| verbatim | static/src/dashboard/dashboard_board.xml | static/src/widgets/ks_new_dashboard_item_theme/ks_theme_component.xml | 0.196 | investigate | 1-2, 49-49, 82-82, 89-89 |
| verbatim | static/src/dashboard/widget_card.xml | static/src/widgets/ks_new_dashboard_item_theme/ks_theme_component.xml | 0.196 | investigate | 1-2, 102-102, 106-106 |
| verbatim | static/src/dashboard/dashboard_board.xml | static/src/widgets/ks_flower_chart/ks_flower_chart.xml | 0.194 | investigate | 1-2, 50-50, 87-89 |
| verbatim | static/src/dashboard/dashboard_board.xml | static/src/widgets/ks_graph_view/ks_graph_view.xml | 0.194 | investigate | 1-2, 50-50, 87-89 |
| verbatim | static/src/dashboard/dashboard_board.xml | static/src/widgets/ks_radial_chart/ks_radial_chart.xml | 0.194 | investigate | 1-2, 50-50, 87-89 |
| verbatim | views/dashboard_board_views.xml | views/ks_key_fetch.xml | 0.193 | investigate | 4-10, 35-35, 41-44, 96-96, 111-118 |
| verbatim | static/src/dashboard/dashboard_board.xml | static/src/widgets/ks_map_view/ks_map_view.xml | 0.188 | investigate | 1-2, 50-50, 87-89 |
| verbatim | static/src/dashboard/widget_card.xml | static/src/widgets/ks_bullet_chart/ks_bullet_chart.xml | 0.183 | investigate | 1-2, 34-34, 46-46, 62-62, 98-98 |
| verbatim | views/dashboard_board_views.xml | views/ks_whole_ai_dashboard.xml | 0.183 | investigate | 4-10, 35-35, 41-44, 96-96, 111-118 |
| verbatim | views/dashboard_widget_views.xml | views/ks_whole_ai_dashboard.xml | 0.183 | investigate | 4-7, 27-27, 32-32, 42-44, 48-48 |
| verbatim | static/src/dashboard/widget_card.xml | static/src/widgets/ks_funnel_chart/ks_funnel_chart.xml | 0.180 | investigate | 1-2, 34-34, 46-46, 62-62, 98-98 |
| verbatim | views/dashboard_board_views.xml | data/dn_data.xml | 0.179 | investigate | 1-1 |
| verbatim | views/dashboard_menus.xml | data/dn_data.xml | 0.179 | investigate | 1-1 |
| verbatim | views/dashboard_widget_views.xml | data/dn_data.xml | 0.179 | investigate | 1-1 |
| verbatim | static/src/dashboard/widget_card.xml | static/src/widgets/ks_flower_chart/ks_flower_chart.xml | 0.177 | investigate | 1-2, 34-34, 46-46, 62-62, 98-98 |
| verbatim | static/src/dashboard/widget_card.xml | static/src/widgets/ks_graph_view/ks_graph_view.xml | 0.177 | investigate | 1-2, 34-34, 46-46, 62-62, 98-98 |
| verbatim | static/src/dashboard/widget_card.xml | static/src/widgets/ks_radial_chart/ks_radial_chart.xml | 0.177 | investigate | 1-2, 34-34, 46-46, 62-62, 98-98 |
| verbatim | static/src/dashboard/widget_card.xml | static/src/widgets/ks_map_view/ks_map_view.xml | 0.172 | investigate | 1-2, 34-34, 46-46, 62-62, 98-98 |
| verbatim | security/dashboard_rules.xml | demo/ks_dashboard_ninja_demo.xml | 0.170 | investigate | 1-1, 11-11, 16-20, 41-41, 48-53 |
| verbatim | static/src/dashboard/dashboard_board.xml | static/src/widgets/ks_item_type_selection/ks_item_type_selection.xml | 0.159 | investigate | 1-2, 49-50, 82-82, 87-89 |
| verbatim | views/dashboard_board_views.xml | views/ks_dashboard_action.xml | 0.158 | investigate | 5-10, 35-35, 40-44, 91-91, 96-96 |
| verbatim | views/dashboard_widget_views.xml | views/ks_dashboard_action.xml | 0.158 | investigate | 5-7, 16-17, 27-27, 32-32, 41-44 |
| verbatim | security/dashboard_groups.xml | security/ks_security_groups.xml | 0.154 | investigate | 9-16, 30-33, 38-44 |
| verbatim | views/dashboard_board_views.xml | data/sequence.xml | 0.154 | investigate | 1-1, 133-133 |
| verbatim | views/dashboard_widget_views.xml | data/sequence.xml | 0.154 | investigate | 1-1, 148-148 |


### 7.4 Convergence control

Two independent Odoo modules that solve the same problem look alike: same base classes, same view grammar, same access-rule file. The control measures how alike this module is to **unrelated** Odoo addons, so the vendor number has something to mean.

| Compared against | Structural similarity |
| --- | --- |
| Vendor module (the comparison) | 0.255 |
| sale (control) | 0.330 |
| stock (control) | 0.431 |
| maintenance (control) | 0.214 |
| mail (control) | 0.544 |
| account (control) | 0.505 |
| survey (control) | 0.333 |
| **Lift over the strongest control** | **0.47x** (limit 1.60x) |

The KX module resembles the vendor module about as much as it resembles an unrelated Odoo addon. That pattern is framework convergence, not copying.


## 8. Residual similarity and why it is unavoidable

| What is similar | Why it could not be otherwise |
| --- | --- |
| Both products are a grid of configurable widgets over Odoo models, each with a domain, a group-by and a measure, reachable from a menu. | That is what a dashboard builder is. The scan reports no shared identifier, no shared file path, no shared comment and no shared asset, and structural similarity to the vendor of 0.255 against a control maximum of 0.544 - a lift of 0.47, meaning this module resembles unrelated core addons about twice as much as it resembles the vendor's. |
| G5: nine shared strings, every one of them the name of the thing it names - 'doughnut chart', 'horizontal bar chart', 'polar area chart', 'scatter chart', 'week to date', 'quarter to date', 'next quarter', 'last 90 days', 'last 365 days'. | These are the domain's words, not the vendor's. A doughnut chart is called a doughnut chart; Chart.js itself calls its types 'doughnut', 'polarArea' and 'scatter', and Odoo ships that file. 'Quarter to date' and 'week to date' are ordinary business English. Two of the eleven originally reported - 'this quarter' and 'last quarter' - cleared on their own once the standard-vocabulary corpus was made representative, which is the strongest evidence that the rest are the same kind of word. Renaming a doughnut chart to something nobody says, in order to move a number, would make the module worse and is exactly what the process forbids. They are reported as they stand. |
| G8: nine file pairs above the verbatim band, all of them XML, and the highest is this module's record-rule file against the vendor's default-data file. | It is Odoo's data-file grammar - the record element, its model attribute, the field elements and their names - which every Odoo data file on earth shares and which there is no other way to write. The skill's own reference (references/plagiarism.md 12.1) records that G8 counts pairs above a band with nothing to compare them against, that it reported 18 pairs for a literal copy and 14 for an independent rebuild on its validation set, and that a G8 failure is to be read as unproven rather than as evidence; 12.2 records that a raw pair-count control was tried and reverted because it let a planted copy pass. The unrelated-addon control here is 41 against this module's 9. No threshold was changed. |
| Both restrict dashboard design to system administrators, and both use res.groups to do it. | It is the only defensible answer - building a dashboard writes a menu, which adds a screen to everybody else's Odoo - and res.groups is how Odoo expresses it. The implementations differ in the way that matters: here the check is applied inside the methods that create, write, unlink and rearrange, so it holds against a direct RPC, where the vendor's group is consulted only to decide which buttons the interface draws. |
| Both call Odoo's read_group to produce their figures. | It is the ORM's aggregation method. What differs is that this module calls it as the reader and the vendor calls it after granting every employee the metadata access needed to avoid doing so. |


## 9. Security and quality delta

| Signal | Vendor | KX | Reading |
| --- | --- | --- | --- |
| bare_except | 7 | 0 | improved |
| hardcoded_secret | 0 | 0 | same |
| raw_sql_format | 0 | 0 | same |
| sudo | 44 | 14 | improved |
| t_raw | 2 | 0 | improved |

These are counted occurrences, not an audit. `sudo` is not a defect by itself; a large jump either way is what deserves a sentence.

| Issue found in the vendor module | How the KX module handles it |
| --- | --- |
| The spreadsheet and CSV import builds its INSERT by string formatting - every cell of the uploaded file is wrapped in single quotes with no escaping of any kind - and executes it on the main cursor, then commits. A cell that closes the quote and continues the statement is run and persisted. The payload arrives in a spreadsheet, which is exactly the kind of file an administrator is sent and asked to load. | The data source is dropped entirely. No statement anywhere in this module is built by formatting a value into it. A customer who wants to chart a spreadsheet imports it with Odoo's own importer and points a widget at the model. |
| Every internal user is granted full create, write and unlink on every model the module defines, so any employee can delete a dashboard, re-point one at a model they should not see, or add a widget to somebody else's screen. The module's one group is consulted only by the interface. | A Dashboard Designer role for defining, read for everyone else, and per-dashboard visibility for opening. The check is in the methods as well as the access rules, so it holds against a direct RPC. Rearranging counts as designing. |
| Every internal user is granted WRITE on ir.ui.menu, where Odoo core grants that to base.group_system alone. That is a privilege escalation with a dashboard label on it: one RPC call renames or re-points any menu in the database. | Menus are created with sudo() from code that has already checked the caller's role. Nothing outside this module's own models is granted to anybody, and a test asserts both - that an employee still cannot write to ir.ui.menu, and that every access rule shipped names a dashboard model. |
| ir.model and ir.model.fields are granted read to every internal user, so that the dashboard can resolve field metadata. | One narrow helper elevates for metadata only, inside the render path, and the figures are still read as the user. A test asserts an employee cannot read ir.model.fields directly after installing. |
| There is a company record rule on the widget and none on the dashboard, so a dashboard is visible across companies while its contents are filtered - a dashboard with holes in it rather than an error. | Company rules on the dashboard and on its widgets, consistently. |
| Changing a dashboard's group access writes groups_id onto the menu with sudo(), and in one branch onto the module's root menu - so a change to one dashboard's audience can alter who sees the whole app. The caller's right to grant those groups is not checked. | Visibility is a field on the dashboard, applied to that dashboard's own menu, and only by a designer. |
| The AI feature reads an API key from ir.config_parameter with sudo() and sends dashboard contents to an external service; every internal user has full write access to the key model. | Not carried over. No part of this module sends anything anywhere. |
| A commit() inside a model method breaks the caller's transaction boundary, and a bare except around the import loop swallows every error including the ones a user needs to see. | Neither pattern appears. The only broad except is in the per-widget render, where it is deliberate and where the exception text is shown to the user on the widget. |


## 10. Before / after screenshots

### One screen, twelve widgets, its own menu

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - The vendor module targets 17.0 and will not install on 19.0; no 17.0 instance was available on this machine, and it additionally declares pandas, xlrd, openpyxl and gTTS as hard external dependencies, so it refuses to install without them. Its own description images were not substituted - a vendor asset inside a document about independence would be the worst possible illustration._ | ![after](static/description/images/slides/after-dashboard.png) |

Every tile carries its measure and period underneath it.

### Nine chart shapes, all drawn with the Chart.js Odoo already ships

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - As above._ | ![after](static/description/images/slides/after-charts.png) |

The palette is Odoo's own, so these agree with a graph view of the same data. The list at the bottom reads 'Sales Order' rather than 'sale', and its numeric column is right-aligned and separated.

### A widget is a model, a filter, a measure and a group-by

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - As above._ | ![after](static/description/images/slides/after-widget.png) |

### The dashboard itself: its period, its refresh, and who may open it

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - As above._ | ![after](static/description/images/slides/after-board.png) |

The notice at the top is the one thing a designer should know and the product this replaces never says: every figure is read as whoever is looking at it.

### Drag to arrange - widgets push each other down rather than stacking

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - As above._ | ![after](static/description/images/slides/after-arrange.png) |

Arranging is a design act and an ordinary reader is not offered it.

### Who gets the menu - and every figure still read as whoever opens it

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - As above._ | ![after](static/description/images/slides/after-access.png) |


## 11. Sign-off

This review is complete when every line is true:

- [ ] Every gate in section 7 is PASS, or has a justification in section 8.
- [ ] Section 3.2 is empty - no vendor-era syntax survives in the KX module.
- [ ] Every "verify" row in 3.2 was checked against the 19.0 source, not assumed.
- [ ] Every parity row in section 4 names a real capability, including the dropped ones.
- [ ] No enhancement in section 5 is really a version-migration change from section 3.
- [ ] Every claim in sections 5 and 6 points at a file that exists.
- [ ] Screenshots in section 10 came from a running instance, and any missing "before" says why rather than being omitted.
- [ ] The vendor source was closed after extraction and not reopened.
- [ ] No vendor screenshot, icon, SVG or marketing copy is used anywhere in the module.

| | |
| --- | --- |
| Reviewer | Koderxpert Technologies Private Limited |
| Date | 2026-08-25 |
| Scan verdict | BLOCKED |

---

_Section 7 is generated from `independence.json`; re-run `scan_independence.py` and re-render after any change to either module. A clean scan is evidence, not a guarantee - independence comes from the clean-room process, and the scan only checks that the process held._
