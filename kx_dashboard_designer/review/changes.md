# Change & Independence Review - kx_dashboard_designer

_Before: the vendor module. After: the KoderXpert rebuild. Generated 2026-10-21 from `review/independence.json` + `review/review-content.json`._

|  | Before (vendor) | After (KoderXpert) |
| --- | --- | --- |
| Module directory | ks_dashboard_ninja | kx_dashboard_designer |
| Manifest name | Dashboard Ninja | Dashboard Designer |
| Author | Ksolves India Ltd. | KoderXpert Technologies Private Limited |
| License | OPL-1 | OPL-1 |
| Manifest version | 18.0.1.1.1 | 19.0.1.1.0 |
| Odoo series | 18.0 (declared) | 19.0 (declared) |
| Depends | base, web, base_setup, bus | base, web |
| Source files | 81 | 80 |
| Source lines | 22021 | 19689 |
| Models declared | 16 | 9 |
| Reviewed on | 2026-10-21 | 2026-10-21 |

**Scan verdict: BLOCKED**

> Every FAIL and REVIEW below has to be either fixed in the module or justified in section 8 before this module ships.


## 1. Summary

This is the review of Dashboard Designer 19.0.1.1.0 as a whole, after the 1.1.0 build was frozen (steps A-C, the date fix of step D1, and a build follow-up that renamed the module's kx-prefixed internal identifiers). The 19.0.1.0.0 review of 2026-08-25 compared the module with the vendor's 17.0 'with AI' package; it is kept unchanged in review/history/19.0.1.0.0/. This scan compares the module with the vendor package the 1.1.0 extraction described, Dashboard Ninja 18.0.1.1.1, using six unrelated Odoo 19 addons as controls. Both products let a business assemble a dashboard of tiles, KPIs, lists and charts over their own records, filter it by period and by named filters, drill into a chart and open the records behind a figure. The vendor does it with a grid library, a bundled charting stack, access lines that give every user every right on every dashboard table, menus written as superuser, and an unrestricted Python evaluator on three paths (findings V1-V8 of KoderXpert's extraction, dev_docs/kx_custom_dashboard/SECURITY_NOTES.md). KoderXpert does it by reading every figure through the ORM as the viewer, enforcing who may open a dashboard with record rules, separating owner, editors and administrators, opening models to dashboards through a policy, letting readers filter only on fields the designer exposed (never by typing a domain), and keeping one checked domain evaluator. The scan finds no shared identifier, no shared non-skeleton file path, no shared comment and no shared asset; the module resembles the vendor structurally at 0.134 against 0.380 for an unrelated core addon (lift 0.35). Two gates fail. G5 (six shared strings) and G8 (one record-rule file pair) are the domain's words and Odoo's data-file grammar, and section 8 shows each against Odoo core itself. G2, which the first 1.1.0 scan failed on four 'kx_dd_' HTML element ids, now passes: the build follow-up renamed every kx-prefixed internal identifier of the module, not only the four the gate named, and section 8 records the six 1.0.0 class names it deliberately keeps for the sibling wallboard module.


## 2. How this rebuild was done

| Step | Record | Notes |
| --- | --- | --- |
| Vendor source opened | 2026-10-21, step D1 and the naming follow-up's re-scan only, by scan_independence.py | The vendor directory kx_custom_v18/new_module/ks_dashboard_ninja was read twice in 1.1.0, both times by the scan and never by a person: once after the build was frozen (step D1) and once to re-check the naming follow-up. The reviewer did not open vendor files: everything said here about the vendor's behaviour comes from the plain-language extraction in dev_docs/kx_custom_dashboard/ (spec.md section 2, SECURITY_NOTES.md part A), written when that package was read for the extraction stage, and from the scan's own output (file names, scores, shared strings). Steps A, B and C of 1.1.0 record in SELF_AUDIT.md that the vendor module was not opened. |
| Vendor source closed | 2026-10-21, at the end of each scan | No module code was written or edited by anyone who had the vendor tree open; the scan is the only reader of it. The one code change of step D1 (dates in list cells, labels and exports) was made, tested and frozen before the scan ran. The G2 finding was handed to a separate build session (the naming follow-up, 2026-10-21), which worked from the module, its sibling kx_dashboard_query_widgets and the gate table - whose G2 line names only KoderXpert identifiers - and did not open the vendor tree. It renamed 158 identifiers and two run-time class prefixes (CSS classes, four DOM ids, context keys, tour names, field-widget registry keys, the browser-storage key, test-harness markers), changed no behaviour and no user-facing text (the .pot is identical), re-ran both suites and the upgrade test on Community and Enterprise, and only then re-ran the scan. |
| Built from | dev_docs/kx_dashboard_designer_v2/spec.md (delta spec 1.0.0 -> 1.1.0), dev_docs/kx_dashboard_designer_v2/SECURITY_AUDIT.md (audit of KX 1.0.0, not of the vendor), dev_docs/kx_dashboard_designer_v2/GAP_ANALYSIS.md, dev_docs/kx_dashboard_designer_v2/TEST_PLAN_OUTLINE.md, dev_docs/kx_custom_dashboard/spec.md, SECURITY_NOTES.md, ENHANCEMENT_IDEAS.md, PHASE_PLAN.md (background; plain-language extraction) | the build reads these, never the vendor tree |
| Target Odoo series | 19.0 | per the KX manifest |
| Vendor Odoo series | 18.0 | manifest version key '18.0.1.1.1' |

1.1.0 is an extension of KoderXpert's own 19.0.1.0.0 (git_custom_modules/kx_demo_19_community/kx_dashboard_designer), copied to v19_tools_migrated and changed there; the base was read freely and never modified. Odoo 19 core was read for every API the build used: orm/models.py (_read_group, read_group granularity and time zones), orm/fields_temporal.py (datetime export in the context zone), tools/misc.py (format_date, format_datetime, posix_to_ldml), web/controllers/export.py (spreadsheet date formats), web/static/src/core/l10n/dates.js (no seconds by default), ir_rule.py and ir_actions.py (who may load an action), res_groups privileges, and the web client action service. Findings from those readings are in SELF_AUDIT.md sections 3, 5.3, 6.3 and 7. Review history: 19.0.1.0.0 was reviewed on 2026-08-25 against the vendor's 17.0.1.9.0 package (verdict BLOCKED on G5, 9 strings, and G8, 9 pairs, both justified in its section 8); that review and its scan are kept unchanged in review/history/19.0.1.0.0/. This document is the 19.0.1.1.0 review; its scan output is review/independence.json and review/scan.log.


## 3. Version migration - changes that are not ours to claim

The vendor module targets **Odoo 18.0** and this module targets **Odoo 19.0**. Some differences below exist only because the framework changed between those releases. They are listed here so they are not counted as KoderXpert enhancements - and so that the reverse mistake is caught too: vendor-era syntax surviving in the KX module would mean a file was carried over rather than rebuilt.


### 3.1 Vendor-era syntax found in the vendor module

| Pattern | Removed in | Occurrences | What the KX module must do instead |
| --- | --- | --- | --- |
| js_odoo_define | 17.0 | 17 in 17 file(s) | the legacy odoo.define module system was dropped in 17.0; use ES module syntax with /** @odoo-module */ |
| py_create_single | - | 1 in 1 file(s) | override create with @api.model_create_multi and a vals_list signature |
| py_name_get | 17.0 | 1 in 1 file(s) | name_get() was replaced by the _compute_display_name compute in 17.0 |
| qweb_t_esc | 15.0 | 106 in 5 file(s) | t-esc is deprecated in favour of t-out |
| xml_attrs | 17.0 | 148 in 4 file(s) | attrs= was removed in 17.0; put invisible/readonly/required directly on the node as a python expression |
| xml_tree_tag | 18.0 | 11 in 2 file(s) | the list view root tag is <list> from 18.0; <tree> is the vendor era |
| xml_view_mode_tree | 18.0 | 4 in 2 file(s) | view_mode should read list,form on 18.0+ |


### 3.2 Vendor-era syntax surviving in the KX module

None. No error-severity vendor-era pattern survives in the KX module.


### 3.3 Migration decisions taken

| Area | Vendor approach (18.0) | KX approach (19.0) | Why |
| --- | --- | --- | --- |
| Charting | Chart.js 2.8 and plugins bundled in the package | ('include', 'web.chartjs_lib') - Odoo 19's Chart.js 4 and its luxon adapter | 19.0 ships and declares the bundle; nothing needs vendoring. |
| Front-end framework | legacy widget framework (odoo.define modules) | OWL components registered as a client action and field widgets | odoo.define and the legacy widgets were removed in 17.0. |
| View attributes | attrs= and <tree> | invisible/readonly/required expressions and <list> | Removed in 17.0 and 18.0. |
| Group fields | groups_id on menus and users | group_ids, and res.groups.privilege for the user form | Renamed and introduced in 19.0. |
| Constraints | _sql_constraints | models.Constraint | Superseded in 19.0. |
| Aggregation | read_group | _read_group(domain, groupby, aggregates) with granularity and the context time zone | The public read_group was replaced; 19.0 groups dates in the tz of the context. |
| Uninstall hook | two-argument signature | uninstall_hook(env) | Signature changed; the old one is never called in 19.0. |
| Window actions returned from Python | view_mode alone | views as well as view_mode | 19.0's action service maps over action.views. |
| Constraints and sudo | - | model policy checked in create/write, not in @api.constrains | Odoo 19 runs constraints as sudo (_validate_fields), so a constraint cannot tell a designer from the superuser (SELF_AUDIT decision 3.2). |


## 4. Feature parity - before vs after

| Capability | Vendor (before) | KoderXpert (after) | Status | Note |
| --- | --- | --- | --- | --- |
| Dashboards of widgets over any model, with a domain, a measure and a group-by | Yes | Yes | Parity | The shared idea. Every figure is read as the viewer here (section 5). |
| A dashboard in a menu | Created automatically, as superuser, with any parent | Only on Show In Menu; designers under Business Dashboards, administrators also under another app; menu groups = audience groups | Improved | Spec 4.1, models/dashboard_board.py:566 action_publish_menu. |
| Who may open a dashboard | Menu groups only; every dashboard definition readable by every user | Record rules on dashboards and every child, for named users and groups; owner, editors, administrators | Improved | security/dashboard_rules_v2.xml (30 rules), models/dashboard_board.py:739 _readable. |
| Dashboard switcher, duplicate, delete from the screen, settings dialog | Yes | Yes | Parity | Duplicate belongs to the copier, keeps the audience, never has a menu. |
| Item types | Tile layouts, KPI, two-source KPI, bar, horizontal bar, line, area, pie, doughnut, polar, lists (grouped and ungrouped), to-do checklist | Tile, KPI, list and nine charts (bar, horizontal bar, line, area, pie, doughnut, polar, radar, scatter) | Replaced | Two-source KPI and grouped lists are planned for later; radar and scatter are KX additions. |
| Several measures on one chart, second axis, multipliers, cumulative series | Yes | Not in 1.1.0 | Deliberately dropped | Extra measures are scheduled for 1.2.0 by the release split; multipliers and running totals were not asked for. |
| Raw SQL as a data source | Offered in the form | Not here | Deliberately dropped | Injection and privilege vector; SQL widgets live in the separate kx_dashboard_query_widgets with its own review. |
| Period picker with custom dates; item overrides | Yes | Yes - 31 periods, Between Two Dates that really filters, own period / own dates / ignore | Improved | Whole days in the reader's time zone; models/date_periods.py, models/dashboard_board.py:766. |
| Fiscal-year presets, "N more periods", "same period N years ago" | Yes | No | Deliberately dropped | Not in scope for 1.1.0 (GAP_ANALYSIS F5, F6, F8). |
| Named filters with groups (OR inside, AND across) and default on/off | Yes | Yes | Improved | A group applies to a widget whole or not at all, and the card says which filters did not fit (models/dashboard_filter.py:567 _combine). |
| Reader-built conditions on exposed fields | Yes | Yes | Improved | Per-model mapping of each exposed field, values checked as the reader, readers never send domain text (models/dashboard_filter.py:368). |
| Click-through to the records, optionally in a chosen action | Yes; the action context evaluated with eval | Yes; the action loaded by the client action service, its context never evaluated on the server | Improved | models/dashboard_widget.py:1827 action_open_records, :563 _may_use_action. |
| Multi-level drill-down with drill-up | Yes | Yes, up to four levels, breadcrumb on the card | Parity | Every segment checked like a click-through; stale paths reset (models/dashboard_widget.py:1179). |
| Quick edit and live preview | Side panel and previews | Full widget form in a dialog with a live preview read as the designer | Replaced | models/dashboard_widget.py:1751 preview_widget. |
| Grid layout, save/discard, phone layout | Grid library | CSS grid with pointer events, Save/Discard, stale-layout check, one column on phones | Improved | models/dashboard_board.py:1016 save_layout. |
| Auto-refresh, item override, manual refresh | Yes | Yes, one timer for the whole dashboard | Parity |  |
| Live refresh pushed on every write in the database | Yes (global create/write hook) | No | Deliberately dropped | A hook on every business write is the performance and noise problem of vendor finding V5. |
| JSON export/import of dashboards | Yes | Yes, with preview, limits and private imports | Improved | models/dashboard_board.py:1216 import_definitions. |
| Chart and list data to CSV / Excel | Yes | Yes, at the drill level and page on screen; real date cells in XLSX | Improved | controllers/dashboard_export.py. |
| Chart image / PDF, templates, child layouts, to-do list, item move/copy to another dashboard | Yes | No | Deliberately dropped | Images and templates are 1.2.0 scope; PDF needs a bundled library; child layouts and to-do lists were not asked for. |
| Dates and times in the viewer's time zone and date format | - | Yes, in lists, day/hour labels, click-through titles and downloads | New in KX | models/dashboard_widget.py:1695 _cell, :1727, :1735 (step D1). |
| Model policy for what dashboards may read | No | Deny-list in code plus an administrator allow-list | New in KX | models/domain_tools.py:62 policy_refusal; models/dashboard_model_policy.py. |

Tally: Deliberately dropped 5, Improved 9, New in KX 2, Parity 4, Replaced 2.


## 5. Enhancements over the vendor module

| Enhancement | What it does | Where it lives |
| --- | --- | --- |
| Every figure read as the viewer | Widgets, drill levels, click-through, condition values and exports are read through the ORM as the user, so record rules and multi-company apply exactly as on the model's own screens. Two viewers see different numbers on the same dashboard. | models/dashboard_widget.py:773 _target (no sudo); tests/test_sharing.py TestPortalAndTwoViewers; demo database: rita 182 vs uma 56 confirmed orders. |
| Audience enforced by record rules | A dashboard and all of its widgets, filters, columns, exposed fields and drill levels are hidden from anyone outside its audience, by RPC as well as on screen. | security/dashboard_rules_v2.xml; tests/test_sharing.py test_search_read_by_rpc_leaks_nothing_of_d1. |
| Owner, editors and administrators | Designers change only what they own or edit; only owners and administrators delete or change sharing; a transfer needs a designer and keeps the old owner as editor. | models/dashboard_board.py:381 _check_can_edit; tests/test_sharing.py. |
| One checked domain evaluator | The module's only safe_eval, with a fixed context; readers never send domain text, only conditions on exposed fields. | models/domain_tools.py:138 eval_domain; tests/test_domain_policy.py test_one_safe_eval_in_the_whole_module. |
| Isolation and caps | Each widget runs in its own savepoint with a 15-second statement timeout; caps on slices, series, groups, rows, widgets, filters, conditions and drill levels. | models/dashboard_widget.py:993 _isolated; tests/test_isolation.py, tests/test_caps.py. |
| Filters that say where they did not apply | A filter, group or condition that does not fit a widget's model leaves it alone and is named on the card. | models/dashboard_filter.py:451 _conditions_for; static/src/dashboard/widget_card.js (Filter not applied). |
| Exports hardened | Formula-looking text prefixed in CSV and written as text in XLSX; dates as text in CSV and as real date cells in the reader's format in XLSX. | controllers/dashboard_export.py:18 _safe_cell, :53 _excel_format; tests/test_exports_http.py, tests/test_dates.py. |
| Upgrade path from 1.0.0 | Owners from creators, menus kept and flagged, designers promoted so nobody loses rights, old noupdate rules replaced by new XML ids, display defaults so dashboards render the same; proved by a 267-check upgrade test on Community and Enterprise. | migrations/19.0.1.1.0/; tests/upgrade/run_upgrade_test.sh. |


## 6. New features with no vendor equivalent

| Feature | What it does | Where it lives |
| --- | --- | --- |
| Dates in the viewer's zone and language | List cells, day and hour labels, the drill breadcrumb, click-through titles and downloads show a date and time in the viewer's time zone and their language's date format; never the stored UTC text. | models/dashboard_widget.py:1695-1745; tests/test_dates.py (22 tests, readers in Kolkata, New York and UTC). |
| Model policy with an administrator allow-list | Technical and security-sensitive models are refused to dashboards in code; administrators can open one deliberately, with a reason. | models/domain_tools.py; Configuration > Model Policy. |
| Pickers that work for ordinary designers | Model and field pickers list what the policy allows and the designer can read, without granting employees read on ir.model or ir.model.fields. | models/dashboard_widget.py:634 picker_models, :655 picker_fields; static/src/fields/pickers.js. |


## 7. Independence evidence

| Gate | Result | What the scan measured |
| --- | --- | --- |
| G1 - Module technical name is kx_<feature> | PASS | directory is 'kx_dashboard_designer' |
| G2 - No kx/ks fragment inside identifiers or file names | PASS | 0 leaked identifier(s) |
| G3 - No non-standard identifier shared with the vendor | PASS | none |
| G4 - No non-skeleton file path shared with the vendor | PASS | 0 shared path(s) |
| G5 - No user-facing string survives verbatim | **FAIL** | 6 shared string(s) |
| G6 - No comment survives verbatim | PASS | 0 shared comment(s) |
| G7 - No asset shares a content hash with the vendor | PASS | 0 identical asset(s) |
| G8 - No file pair above the verbatim near-duplicate band | **FAIL** | 1 pair(s) >= 0.25, 30 flagged for review (unrelated-addon control: 58 - see references/plagiarism.md 12.1, this gate still has no usable control and a G8-only BLOCKED is unproven) |
| G9 - Structural similarity is no higher than to unrelated addons | PASS | vendor 0.134 vs control max 0.380 (lift 0.35, limit 1.60) |
| G10 - No vendor-era Odoo syntax survives in the kx module | PASS | 0 error-severity hit(s); 0 to verify against 19.0 source |
| G11 - kx manifest targets 19.0 with license and author set | PASS | version='19.0.1.1.0' license='OPL-1' author='KoderXpert Technologies Private Limited' |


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

Standard Odoo vocabulary is excluded from these counts - 16389 names, taken from the built-in list plus every identifier used by the control addons.


### 7.2 Shared file paths, strings and comments

| Check | Count | Detail |
| --- | --- | --- |
| Non-skeleton file paths in both | 0 | none |
| User-facing strings verbatim in both | 6 | doughnut chart; horizontal bar chart; last 365 days; last 90 days; next quarter; polar area chart |
| Comments verbatim in both | 0 | none |
| Access-rule labels in both | 0 | none |
| Assets with an identical content hash | 0 | none |


### 7.3 Near-duplicate scan

Winnowed 9-token fingerprints, window 4. *Verbatim* keeps identifiers and string content, so it catches a literal copy. *Structural* blanks every name that is not Odoo or Python vocabulary, so it catches a copy whose identifiers were renamed.

| Kind | KX file | Vendor file | Containment | Band | KX lines |
| --- | --- | --- | --- | --- | --- |
| verbatim | security/dashboard_rules_v2.xml | security/ks_security_groups.xml | 0.279 | high | 27-208, 215-341, 349-354 |
| verbatim | views/dashboard_import_views.xml | views/ks_import_dashboard_view.xml | 0.233 | investigate | 4-9, 20-20, 44-54 |
| verbatim | views/dashboard_import_views.xml | wizard/ks_duplicate_dashboard_wiz_view.xml | 0.212 | investigate | 1-7, 34-46, 50-54 |
| verbatim | views/dashboard_board_views.xml | views/ks_dashboard_action.xml | 0.173 | investigate | 5-10, 27-28, 54-54, 59-60, 64-64 |
| verbatim | views/dashboard_import_views.xml | wizard/ks_create_dashboard_wiz_view.xml | 0.170 | investigate | 1-7, 34-54 |
| verbatim | views/dashboard_model_policy_views.xml | wizard/ks_create_dashboard_wiz_view.xml | 0.167 | investigate | 1-7, 12-17 |
| verbatim | security/dashboard_rules_v2.xml | demo/ks_dashboard_ninja_demo.xml | 0.159 | investigate | 1-1, 27-27, 33-38, 46-49, 54-61 |
| verbatim | views/dashboard_board_views.xml | wizard/ks_duplicate_dashboard_wiz_view.xml | 0.158 | investigate | 1-12, 18-18, 210-210, 240-240, 244-250 |
| verbatim | views/dashboard_board_views.xml | wizard/ks_create_dashboard_wiz_view.xml | 0.157 | investigate | 1-12, 18-18, 54-54, 59-60, 64-64 |
| verbatim | views/dashboard_widget_views.xml | views/ks_dashboard_action.xml | 0.157 | investigate | 5-7, 25-30, 42-42, 70-70, 74-74 |
| verbatim | security/dashboard_groups.xml | security/ks_security_groups.xml | 0.154 | investigate | 15-18, 22-23, 34-37, 48-51, 55-61 |
| verbatim | views/dashboard_board_views.xml | views/ks_import_dashboard_view.xml | 0.151 | investigate | 4-10, 27-28, 54-54, 60-60, 64-64 |
| verbatim | views/dashboard_widget_views.xml | views/ks_import_dashboard_view.xml | 0.144 | investigate | 4-7, 29-30, 42-42, 70-70, 74-74 |
| verbatim | views/dashboard_model_policy_views.xml | wizard/ks_duplicate_dashboard_wiz_view.xml | 0.143 | investigate | 1-7, 15-17 |
| verbatim | views/dashboard_widget_views.xml | wizard/ks_create_dashboard_wiz_view.xml | 0.143 | investigate | 1-7, 42-42, 70-70, 74-74, 86-90 |
| verbatim | views/dashboard_widget_views.xml | wizard/ks_duplicate_dashboard_wiz_view.xml | 0.139 | investigate | 1-7, 47-47, 74-74, 98-98, 177-177 |
| verbatim | security/dashboard_groups.xml | demo/ks_dashboard_ninja_demo.xml | 0.136 | investigate | 1-2, 15-18, 34-34, 48-48, 55-55 |
| verbatim | views/dashboard_import_views.xml | views/ks_dashboard_action.xml | 0.134 | investigate | 4-9, 20-20, 44-46 |
| verbatim | static/src/fields/widget_preview.xml | static/src/xml/ks_dashboard_ninja_templates.xml | 0.133 | investigate | 1-1, 9-9, 22-23 |
| verbatim | static/src/fields/widget_preview.xml | static/src/xml/ks_to_do_template.xml | 0.133 | investigate | 1-1, 9-9, 22-23 |
| verbatim | static/src/fields/widget_preview.xml | static/src/xml/ks_dashboard_ninja_item_templates.xml | 0.120 | investigate | 1-1, 9-9, 22-23 |
| verbatim | static/src/fields/widget_preview.xml | static/src/xml/ks_dashboard_pro.xml | 0.120 | investigate | 1-1, 9-9, 22-22 |
| verbatim | views/dashboard_model_policy_views.xml | views/ks_import_dashboard_view.xml | 0.119 | investigate | 4-7, 12-17 |
| verbatim | static/src/dashboard/dashboard_board.xml | static/src/xml/ks_dashboard_ninja_item_theme.xml | 0.108 | investigate | 1-1, 28-28, 54-54, 109-109, 126-126 |
| verbatim | static/src/fields/widget_preview.xml | static/src/xml/ks_dashboard_ninja_item_theme.xml | 0.108 | investigate | 1-1, 9-9, 22-23 |
| verbatim | static/src/fields/widget_preview.xml | static/src/xml/ks_dn_global_filter.xml | 0.107 | investigate | 1-1, 9-9, 22-23 |
| verbatim | demo/dashboard_demo.xml | security/ks_security_groups.xml | 0.106 | investigate | 14-14, 18-21, 25-25, 31-32, 36-39 |
| verbatim | views/dashboard_model_policy_views.xml | views/ks_dashboard_ninja_item_view.xml | 0.103 | investigate | 4-8, 16-17 |
| verbatim | demo/dashboard_demo.xml | demo/ks_dashboard_ninja_demo.xml | 0.102 | investigate | 1-1, 14-14, 18-18, 25-25, 39-39 |
| verbatim | static/src/fields/pickers.xml | static/src/xml/ks_to_do_template.xml | 0.102 | investigate | 1-1, 6-7, 15-16, 23-25, 47-51 |
| structural | demo/dashboard_demo.xml | demo/ks_dashboard_ninja_demo.xml | 0.617 | high | 1-1, 7-138, 146-176 |
| structural | security/dashboard_rules_v2.xml | security/ks_security_groups.xml | 0.608 | high | 13-15, 25-208, 214-341, 348-354 |
| structural | security/dashboard_groups.xml | demo/ks_dashboard_ninja_demo.xml | 0.553 | investigate | 1-2, 10-24, 33-38, 47-61 |
| structural | security/dashboard_rules_v2.xml | demo/ks_dashboard_ninja_demo.xml | 0.532 | investigate | 1-1, 25-208, 214-341, 348-354 |
| structural | static/src/dashboard/filters.xml | static/src/xml/ks_dashboard_ninja_item_theme.xml | 0.526 | investigate | 1-5, 11-11, 19-19, 30-30, 48-48 |
| structural | static/src/dashboard/filters.xml | static/src/xml/ks_widget_toggle.xml | 0.500 | investigate | 1-4, 11-11, 19-19, 30-30, 73-77 |
| structural | static/src/dashboard/widget_card.xml | static/src/xml/ks_dashboard_ninja_item_theme.xml | 0.500 | investigate | 1-4, 21-21, 28-28, 49-49, 60-63 |
| structural | static/src/fields/widget_preview.xml | static/src/xml/ks_dashboard_ninja_templates.xml | 0.500 | investigate | 1-23 |
| structural | demo/dashboard_demo.xml | security/ks_security_groups.xml | 0.473 | investigate | 6-138, 146-175 |
| structural | views/dashboard_widget_views.xml | demo/ks_dashboard_ninja_demo.xml | 0.468 | investigate | 1-6, 26-29, 37-37, 52-54, 65-68 |


### 7.4 Convergence control

Two independent Odoo modules that solve the same problem look alike: same base classes, same view grammar, same access-rule file. The control measures how alike this module is to **unrelated** Odoo addons, so the vendor number has something to mean.

| Compared against | Structural similarity |
| --- | --- |
| Vendor module (the comparison) | 0.134 |
| sale (control) | 0.192 |
| stock (control) | 0.259 |
| maintenance (control) | 0.339 |
| mail (control) | 0.380 |
| account (control) | 0.340 |
| survey (control) | 0.190 |
| **Lift over the strongest control** | **0.35x** (limit 1.60x) |

The KX module resembles the vendor module about as much as it resembles an unrelated Odoo addon. That pattern is framework convergence, not copying.


## 8. Residual similarity and why it is unavoidable

| What is similar | Why it could not be otherwise |
| --- | --- |
| Both products are a grid of configurable widgets over Odoo models with a domain, a group-by, a measure, filters and drill-down, reachable from a menu. | That is what a dashboard builder is. G3, G4, G6 and G7 find no shared identifier, file path, comment or asset; G9 measures 0.134 against the vendor and up to 0.380 against unrelated core addons (lift 0.35), lower than 1.0.0's 0.47. |
| G5 - six shared strings: doughnut chart, horizontal bar chart, polar area chart, last 90 days, last 365 days, next quarter. | They are the names of the things they name - the chart types Chart.js itself calls doughnut and polarArea, and ordinary period names. They are a subset of the nine strings justified in the 1.0.0 review (section 8 there), and 1.1.0 added none of them: they are the selection labels of 1.0.0, unchanged (1.1.0 added no chart type and no period). Renaming a doughnut chart to move a number is what the process forbids. |
| G8 - one verbatim pair above the band: security/dashboard_rules_v2.xml against the vendor's security/ks_security_groups.xml, containment 0.279 (structural 0.608); context pairs in the investigate band are all view, data and template XML. | It is Odoo's ir.rule data-file grammar: <record model="ir.rule">, model_id ref, domain_force, groups eval, perm_* fields, 30 times. Measured with the scanner's own fingerprints, the same KX file matches Odoo core's web/security/web_security.xml at 0.602 verbatim and 0.855 structural, hr_attendance's overtime ruleset security at 0.531 and sms_security.xml at 0.522 - every one higher than the vendor pair. The demo file's structural 0.617 against the vendor demo is likewise below its 0.825 against website_event_track's tag demo. The scan's own unrelated-addon count is 58 high pairs against the vendor's 1. references/plagiarism.md 12.1 records that a G8-only failure has no usable control and is unproven; no threshold was changed. |
| G2 - resolved. The first 1.1.0 scan found four HTML element ids in static/src/dashboard/filters.xml (the Save as filter dialog) prefixed 'kx_dd_'. The re-scan finds 0 leaked identifiers. | Not a similarity (none of them existed in the vendor; G3 was and is clean), but a breach of KoderXpert's naming rule ('kx' only in the module's technical name). The build follow-up renamed every kx-prefixed internal identifier, including the many the gate's pattern does not inspect: 115 CSS class names o_kx_* -> o_dashboard_designer_* (21 of them from 1.0.0) plus the colour and kind classes built at run time, the four ids -> o_dashboard_designer_save_filter_*, eight context keys kx_dd_* and the action key kx_open_with -> dashboard_designer_*, 20 tour names, six field-widget registry keys kx_dashboard_*_picker/editor_tags/widget_preview -> dashboard_designer_*, the browser-storage key (read once under the old key and moved, static/src/dashboard/dashboard_board.js adoptMemory), and the upgrade-test markers. Nothing persisted in the database carried the prefix: no model, field or XML id did, and the client-action tag, template names and routes use the module name, which the rule allows. Kept on purpose: six 1.0.0 class names (o_kx_widget, o_kx_widget_head, o_kx_number, o_kx_value, o_kx_subtitle, o_kx_list) are emitted on display cards only (WALLBOARD_CLASSES in static/src/dashboard/widget_card.js), because the wallboard stylesheet of kx_dashboard_query_widgets, which this build must not change, targets them; they go when that module adopts the new names. The scan's G2 pattern does not match these names, so they are recorded here rather than left to the gate. |
| Both restrict designing, and both ship a security file declaring groups. | res.groups is how Odoo expresses roles. The difference that matters is enforcement: here every structural method checks the role and the record rules (models/dashboard_board.py:381), where the vendor's group only changes which buttons are drawn (extraction finding V1). |


## 9. Security and quality delta

| Signal | Vendor | KX | Reading |
| --- | --- | --- | --- |
| bare_except | 0 | 0 | same |
| hardcoded_secret | 0 | 0 | same |
| raw_sql_format | 0 | 0 | same |
| sudo | 17 | 60 | worse - explain |
| t_raw | 0 | 0 | same |

These are counted occurrences, not an audit. `sudo` is not a defect by itself; a large jump either way is what deserves a sentence.

| Issue found in the vendor module | How the KX module handles it |
| --- | --- |
| V1 - every user, portal included, gets full rights on every dashboard table; the module group only changes the buttons drawn. | Access rows name a group on every line, no portal row; record rules for read, edit and delete per role and dashboard; portal refused on every model (tests/test_sharing.py test_portal_gets_access_error_on_every_model). |
| V2 / V3 / V8 - unrestricted Python eval of a free-text domain extension, of an imported layout string, and of an action context. | No eval or exec anywhere; one safe_eval for domains with a fixed context (models/domain_tools.py:138); imports parse JSON and check every key; an Open with action is loaded by the client, its context never evaluated on the server. |
| V4 - every user may write Odoo's menus; dashboards create menus as superuser anywhere. | Nothing outside the module's own models is granted; menus are written only by Show In Menu after the edit right and the parent are checked; designers under Business Dashboards only. |
| V5 / V6 - a hook on every create/write in the database and process-wide ORM monkey-patches. | Neither exists: no override of base models, no patch of core code (SELF_AUDIT 1.1 rule B6). |
| V7 - dashboard definitions (domains, filters) readable by every user. | Record rules on dashboards and every child; the switcher lists only what the user may open. |
| V9 - privileged copies of items into any dashboard. | Copies are made as the user after the edit check; the copy belongs to the copier and never has a menu. Only the copy's own condition filters, re-pointed at the copy, are written with sudo (SELF_AUDIT 6.2). |
| V10 - unbounded reads and exports, no timeout. | Caps on groups, series, rows, widgets; 15-second statement timeout per widget in a savepoint; exports are the page or level on screen. |
| V12 / V13 - client context trusted for exports; formula injection handled only in CSV. | Exports rebuild every parameter on the server (period, filters, dates, conditions, drill path checked); formula prefixes neutralised in CSV and XLSX. |
| Scan signal: sudo 60 (KX) against 17 (vendor). | Expected and deliberate: 57 sudo() calls in module code, each listed with its reason in SELF_AUDIT 1.2, 5.2 and 6.2. They read metadata ordinary employees cannot read in core (ir.model, ir.model.fields, action names and groups) or write the menu and layout after the edit check; none reads a viewer's records. The vendor needs fewer because it grants every user the rights instead (V1, V4). |


## 10. Before / after screenshots

### A reader on Sales Overview: KPI with target, tiles, charts and the filter bar

| Before (vendor 18.0) | After (KX 19.0) |
| --- | --- |
| _not captured - The vendor package is labelled 18.0 but uses the legacy widget framework and attrs=, so it does not install on 18.0 or 19.0 (extraction spec 2.13); no instance exists to capture. Vendor marketing images were not substituted._ | ![after](static/description/images/screens/reader-dashboard.png) |

Rita, a reader in the group Sales Team Leads; every figure read as her. Captured on 19.0.1.1.0 (step D2) from a copy of kx_dashboard_v2_test.

### Line, polar area, radar and area charts, drawn with the Chart.js Odoo already ships

| Before (vendor 18.0) | After (KX 19.0) |
| --- | --- |
| _not captured - As above._ | ![after](static/description/images/screens/chart-shapes.png) |

Bar, horizontal bar, doughnut and pie appear on the other slides. The palette is Odoo's own. The scatter kind draws no points in 1.1.0 (SELF_AUDIT.md section 9, D2-2), so it is not shown. Captured on 19.0.1.1.0 (step D2) from a copy of kx_dashboard_v2_test.

### A widget is a model, a filter, a measure and a group-by - with a live preview

| Before (vendor 18.0) | After (KX 19.0) |
| --- | --- |
| _not captured - As above._ | ![after](static/description/images/screens/add-widget.png) |

The preview is read as the designer; nothing is saved until Save. Captured on 19.0.1.1.0 (step D2) from a copy of kx_dashboard_v2_test.

### The dashboard itself: its period, its refresh, its widgets

| Before (vendor 18.0) | After (KX 19.0) |
| --- | --- |
| _not captured - As above._ | ![after](static/description/images/screens/board-form.png) |

The notice at the top: every figure is read as whoever is looking at it. Captured on 19.0.1.1.0 (step D2) from a copy of kx_dashboard_v2_test.

### Arrange with Save and Discard - widgets push each other down rather than stacking

| Before (vendor 18.0) | After (KX 19.0) |
| --- | --- |
| _not captured - As above._ | ![after](static/description/images/screens/arrange.png) |

Only owners, editors and administrators are offered it; a stale layout asks before overwriting. Captured on 19.0.1.1.0 (step D2) from a copy of kx_dashboard_v2_test.

### Owner, editors, users and groups - and who sees the menu

| Before (vendor 18.0) | After (KX 19.0) |
| --- | --- |
| _not captured - As above._ | ![after](static/description/images/screens/sharing.png) |

Enforced by record rules; the yellow note warns when a manager is outside the menu groups. Captured on 19.0.1.1.0 (step D2) from a copy of kx_dashboard_v2_test.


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
| Reviewer | KoderXpert Technologies Private Limited |
| Date | 2026-10-21 |
| Scan verdict | BLOCKED |

---

_Section 7 is generated from `independence.json`; re-run `scan_independence.py` and re-render after any change to either module. A clean scan is evidence, not a guarantee - independence comes from the clean-room process, and the scan only checks that the process held._
