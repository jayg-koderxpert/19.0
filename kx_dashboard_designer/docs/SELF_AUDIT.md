# Self-audit: `kx_dashboard_designer` 19.0.1.1.0

Started in **Step A** (security, access model, migration), 2026-10-21. Steps B
(Phase 1 gaps) and C (filters, drill-down) add their own sections; the security
section below must stay true after both.

Working copy: `kx_custom_v19/v19_tools_migrated/kx_dashboard_designer/`
(19.0.1.1.0). The base in `git_custom_modules/kx_demo_19_community/` was read and
not modified. The vendor module was not opened.

---

## 1. Security: every finding of `SECURITY_AUDIT.md`, fixed and proved

Test files are in `tests/`; the class is given where the name alone is
ambiguous. "Upgrade" means a check in `tests/upgrade/assert_110.py`.

| Audit | Fix (where) | Proof (tests) |
|---|---|---|
| **S1** No audience rule (High) | `security/dashboard_rules_v2.xml`: read rule for `base.group_user` = owner, editor, named user, member of a named group, or both lists empty; the same rule through `board_id.` on widgets and filters and through `widget_id.board_id.` on list columns. `_readable()` is now `check_access('read')` plus a sentence, same name and return value | `test_sharing`: `test_search_read_by_rpc_leaks_nothing_of_d1`, `test_outsiders_read_neither_d1_nor_its_children`, `test_the_audience_reads_d1_and_every_child`, `test_a_reader_by_group_and_a_reader_by_name_both_open_d1`, `test_d4_opens_for_its_named_user_only`, `test_readable_still_returns_the_record_and_still_refuses`; `test_access.test_a_restricted_dashboard_does_not_open_for_an_outsider` [changed]; tour `kx_dd_outsider_tour`; upgrade "S1 outsider cannot search_read D1" |
| **S2** No owner/editor (High) | `user_id` (Owner), `editor_ids` (designers only, constraint), new group `group_dashboard_admin` implying Designer and implied by `base.group_system`. Rules: designers write/create on boards they own or edit, unlink only what they own; administrators all. One `_check_can_edit()` (asks the rules via `has_access`) in board write/copy/export/publish/unpublish/`save_layout`, widget and column create/write/unlink, shared-filter create/write/unlink. Only owner/admin change owner or editors; a transfer needs a designer and keeps the old owner as editor; designers always create for themselves | `test_sharing`: `test_owner_editor_and_admin_change_d1_and_its_children`, `test_nobody_else_changes_d1_or_its_children`, `test_an_unrelated_designer_cannot_touch_d1_s_widgets`, `test_the_owner_deletes`, `test_an_administrator_deletes`, `test_an_editor_archives_but_does_not_delete`, `test_no_reader_deletes`, `test_the_owner_and_admin_change_editors`, `test_an_editor_cannot_change_editors_or_the_owner`, `test_the_editor_constraint_refuses_a_non_designer`, `test_an_editor_who_loses_the_role_loses_write_access`, `test_a_transfer_needs_a_designer_and_keeps_the_old_owner_as_editor`, `test_an_administrator_transfers_any_dashboard`, `test_an_archived_owner_leaves_the_dashboard_readable_and_admin_only`, `test_a_designer_creates_for_themselves_only`, `test_a_refusal_does_not_name_a_dashboard_the_user_cannot_read`; tours `kx_dd_editor_tour`, `kx_dd_designer_other_tour`, `kx_dd_admin_tour` |
| **S3** Menu publication (Medium) | `menu_published` (readonly, never in create/copy/import vals; direct writes refused). `action_publish_menu` / `action_unpublish_menu` only. Designers publish under the app root only; administrators also under a top-level app menu (no parent, with a child or an action), from `allowed_parent_menu_ids`; anything else refused on write, create and publish. Menu groups (changed by the 1.1.0 menu fix, section 12): exactly who may open the dashboard - audience groups ∪ Dashboard Administrator ∪ a hidden per-dashboard menu group (owner, editors, named people); for a dashboard of one company the menu group alone, listing everyone who may open it there; `base.group_user` for an empty audience. Users-only audiences can be published. `import_definition(parent_menu_id=)` ignores the parameter. Grandfathered 1.0.0 menus: kept, `menu_outside_policy` flag (searchable), administrators only; copies of them reset to the app root | `test_publishing` (all 19), `test_access.test_a_dashboard_creates_a_menu_and_an_action` [changed], `test_access.test_the_menu_carries_the_same_groups` [changed], `test_sharing.test_a_copy_belongs_to_the_copier_without_menu_or_personal_filters`; tours `kx_dd_owner_tour`, `kx_dd_admin_tour`; upgrade "M2 grandfathered menu kept/flagged" |
| **S4** No isolation, no caps (Medium) | `_render_one` runs `_figures` inside `_isolated()`: `cr.savepoint()` + `SET LOCAL statement_timeout = 15000ms` (built with `SQL`), previous value read once per `_render` and restored explicitly after every widget. `QueryCanceled` gets its own message. Caps: pie/doughnut 10 + exact "Others" (count/sum/avg), split-by 10 series + exact "Others", axis `limit` 1-366 with a `truncated` flag, split rows ≤ limit × 11 (was limit × limit), list ≤ 50 rows, 60 widgets per dashboard (constraint), `too_many_widgets` flag past 30 | `test_isolation`: `test_a_database_error_stays_on_its_own_card`, `test_a_slow_widget_is_stopped_and_the_timeout_is_put_back`, `test_the_timeout_is_in_force_while_a_widget_runs`; `test_caps` (all 8) |
| **S5** Import (Medium) | `import_definitions(payload, dry_run=False)`: ≤ 5 MB, `version` must be 1 or 2 (newer refused in words), v1 single shape and v2 list shape, ≤ 20 dashboards, ≤ 60 widgets each; known keys only; every selection checked; model policy; fields by name against stored fields; domains through the one helper; each widget in its own savepoint and skipped with a reason; the whole file in one savepoint (any dashboard-level failure rolls everything back); dry run = preview report, nothing kept; importer is owner; audience = importer only (D2); company = current; menu keys ignored; free name found without sudo (savepoint + unique constraint). `import_definition()` kept for 1.0.0 callers | `test_import_export.TestImport` (all 10), `test_publishing.test_import_never_publishes_and_ignores_the_caller_s_parent`, `test_domain_policy.test_the_policy_refuses_on_import`; fixture `tests/data/v1_dashboard.json` |
| **S6** Formula injection (Medium) | `controllers/dashboard_export.py`: `_safe_cell()` prefixes `'` to text starting with `= + - @ \t \r`; numbers untouched; CSV headings and cells through it; XLSX `write_string` for every text cell including headings, `write_number` for numbers, no `write()` | `test_exports_http`: `test_csv_cells_that_look_like_formulas_are_prefixed`, `test_xlsx_writes_every_text_cell_as_text` |
| **S7** Model policy UI-only (Medium) | `models/domain_tools.py`: deny-list in code (`ir.*`, `res.users.log`, `res.users.apikeys*`, `res.device*`, `bus.*`, `base_import.*`, `web_tour.*`, `iap.*`, `auth_*`/`auth.*`, `mail.*` except `mail.activity`/`mail.message`), transient, abstract and `dashboard.*` always refused; `x_` models allowed. Admin allow-list `dashboard.model.policy` (Configuration > Model Policy, administrators). Enforced in widget `create`/`write` (not a constraint: constraints run as sudo), in import, and at render time | `test_domain_policy.TestModelPolicy` (all 9); tour `kx_dd_admin_tour` (adds an exception); upgrade "M8 policy widget kept / renders the policy refusal" |
| **S8** Reader JSON export (Low) | `export_definition()` calls `_check_can_edit()`; the route also takes `board_ids` (multi) and writes schema 2; the client draws the button only when `can_edit` | `test_import_export.test_only_editors_export_a_definition`, `test_the_reader_payload_hides_the_editor_controls`; `test_exports_http.test_json_export_is_for_editors_only`; tours `kx_dd_reader_tour`, `kx_dd_designer_other_tour` (no Export-definition control) |
| **S9** Domain evaluation (Low) | One `eval_domain()` (the module's only `safe_eval`) with `{uid, user, company_id, company_ids, context_today, datetime, relativedelta}`; `Domain(...).validate(model)` on create/write of widgets and filters. Readers never write `domain`: refused in filter `create`/`write` for non-designers; `save_personal(board_id, name, conditions, model_name)` takes `{field, operator, value}` conditions, checked per type, coerced, max 10, model must be one the dashboard shows, max 20 personal filters; the server builds the domain. Legacy 1.0.0 text filters still evaluate (M7) | `test_domain_policy.TestDomains` (all 12, including `test_one_safe_eval_in_the_whole_module`); `test_widgets.test_a_domain_cannot_carry_code` (kept); `test_access.test_an_employee_may_save_a_filter_of_their_own` [changed] |
| **S10** Field pointers (Low) | `_check_field_pointers` on measure (numeric), group-by (groupable), split-by (m2o/selection/boolean), date (date/datetime): same model, stored, right type. List columns: same model, stored. Import checks the same before creating | `test_domain_policy.TestFieldPointersAndIcons` (6 pointer tests) |
| **S11** Icon in `class` (Low) | Constraint `^fa-[a-z0-9-]{1,40}$`; an invalid icon already stored is not drawn (`icon: ''`) | `test_an_icon_is_a_font_awesome_name_and_nothing_else`, `test_a_bad_icon_already_stored_is_not_drawn` |
| **S12** Column/filter rules, copy (Low) | Column company/read/edit/admin rules; filter company rule plus shared/personal rules that need a readable board; `filter_ids` is `copy=False` and `copy_data` copies shared filters only; a copy belongs to the copier, keeps the audience, has no menu, no editors | `test_sharing`: `test_a_copy_belongs_to_the_copier_without_menu_or_personal_filters`, `test_an_administrator_copy_leaves_personal_filters_behind_too`, `test_an_unrelated_designer_cannot_duplicate_d1`, `test_a_personal_filter_is_its_owner_s_alone`, `test_a_personal_filter_needs_a_readable_board` |
| **S13** Raw error text (Low) | Unexpected exceptions: INFO log with widget id, a short reference and the exception text (traceback at DEBUG); the card says "This widget could not be read (error reference …)". Access, validation and user errors keep their words | `test_isolation.test_an_unexpected_error_shows_a_reference_and_no_internals`, `test_a_user_error_keeps_its_own_words`, `test_an_unknown_period_is_refused_in_words` |
| **S14** Missing proofs | Portal, two viewers, uninstall orphans | `test_sharing.TestPortalAndTwoViewers.test_portal_gets_access_error_on_every_model`, `test_two_viewers_with_different_rules_see_different_numbers`; `test_lifecycle` (both); upgrade step 7 (real uninstall on a copy: 0 orphan menus, 0 module tables) |

### 1.1 Build rules re-checked

| Rule | State |
|---|---|
| B1 access file | Groups on every row; no portal/public row; no core model row; new model `dashboard.model.policy` read for employees, CRUD for administrators (`test_this_module_grants_nothing_outside_its_own_models`, both copies) |
| B3 read as viewer | Unchanged path (`_target()` as the user); proved by the two-viewer test |
| B5 raw SQL | `cr.execute` only in `_statement_timeout()` / `_isolated()` (with `SQL`) and in the migration scripts |
| B6 no core patches | No `base` override, no ORM patch. One narrow exception since the menu fix: `res.users`/`res.groups` create/write/unlink extended to re-sync menu groups after Odoo's own work (section 12.2 decision 3); `allowed_parent_menu_ids`, `model_domain` are fields on this module's models |
| B16 deprecated API | Grep gate clean (`read_group(`, `_cr`, `._uid`, `._context`, `name_get`, `<tree`, `attrs=`, `groups_id`, `_sql_constraints`, `odoo.define`, `markup(`, `t-raw`, `innerHTML`, `sheet.write(`: no hits outside tests) |

### 1.2 Every `sudo()` outside tests, and why

| Where | Why |
|---|---|
| `__init__.uninstall_hook` | drop generated menus and actions |
| `dashboard_widget._meta()` and the metadata reads that go through it (`_target` model name, `_groupby_spec`, `_label`, `_export_definition`, controller headings), column `_check_field`, model id → name in `_check_model_policy` | `ir.model` / `ir.model.fields` are 0,0,0,0 for employees in core; names, types and labels are not sensitive, the records are, and those are read as the user |
| `dashboard_board._policy_parent_menus` (search of top-level menus), `_sync_menu`, `_drop_menu`, `_unpublish`, the `menu_published` flag in `action_publish_menu` | menu publication: exactly the menu and the client action, after `_check_can_edit()` and the parent check |
| `dashboard_board._menu_members`, `_sync_menu_group`, `_sync_published_menus`, `_check_audience_groups`, `_compute_menu_visibility_warning` (menu fix, section 12) | the hidden menu group: other users' groups, companies and active state decide who is a member (nothing of them is shown; the warning shows a count only); the group is created/written/unlinked by the module, never from client values |
| `save_layout` | widget geometry, after `_check_can_edit()` |

No `sudo()` launders a viewer's data request; every figure is read as the viewer.

---

## 2. Data migration 19.0.1.0.0 → 19.0.1.1.0 (Step A part)

| Step | Where | State |
|---|---|---|
| M1 owners | `migrations/19.0.1.1.0/pre-migrate.py` (SQL before the ORM adds the NOT NULL column): creator if active and internal, else `base.user_admin`, else first active Settings admin | done; upgrade checks "M1 creator owns", "M1 admin-created…", "M1 superuser-created dashboard falls back to the administrator" |
| M2 `menu_published = menu_id IS NOT NULL`; menus kept, outside-policy ones flagged and logged | post-migrate | done |
| M3 audiences unchanged | `group_ids` keeps its table; new lists start empty | done |
| M4 non-admin designers → Administrator (D1), names logged | post-migrate | done |
| M7 legacy personal filters keep their text | `_parsed_domain` | done |
| M8 policy-refused widgets kept, logged at WARNING, render the refusal | post-migrate + `_figures` | done |
| M9 pointers/icons that new checks refuse: kept, logged | post-migrate (constraints not re-run on existing rows; bad icons not drawn) | done |
| M11 groups, labels | `security/dashboard_groups.xml` | done |
| 6.3 noupdate trap | New rule XML ids in `dashboard_rules_v2.xml` (not noupdate); `dashboard_rules.xml` keeps only `rule_dashboard_board_company`; post-migrate deletes `rule_dashboard_widget_company`, `rule_dashboard_filter_read`, `rule_dashboard_filter_own`, `rule_dashboard_filter_designer` | done; upgrade "rule set equals a fresh 1.1.0 install" (18 rules both) |
| M5, M6, M10 | widget display options, custom range dates, `layout_revision` | done in **Step B** (post-migrate; see section 5.1); upgrade checks "M5 …", "M6 …", "M10 …" |

---

## 3. Decisions taken inside Step A (for review)

1. **Dashboard administrators open every dashboard of their companies.** In
   1.0.0 they were refused by the screen for dashboards outside their groups but
   could already read and edit the full definition. The upgrade assertions log
   this as a documented difference instead of failing on it.
2. **The model policy is not a constraint.** Odoo 19 runs `@api.constrains` as
   sudo, so a constraint cannot tell a designer's request from code running as
   the superuser. The check is in widget `create`/`write` and skipped only for
   real superuser calls; such widgets still render the policy refusal.
3. ~~**A menu is shown to the audience groups only.**~~ **Superseded by the
   1.1.0 menu fix (section 12, orchestrator decision):** a published menu is
   shown to exactly the people who may open the dashboard, owner, editors and
   named people included. `kx_dd_owner_tour` now proves the owner (outside the
   group) finds the menu.
4. **"Others" is exact or absent.** For min/max pies the remainder cannot be
   derived from one bounded read, so those pies show the top 10 with
   `truncated: true` instead of an invented "Others".
5. **Personal-filter conditions are checked against the model's stored
   fields** (supported types, operator per type), and the model must be one a
   widget on that dashboard reads. Step C narrows this to the designer's exposed
   fields (`dashboard.filter.field`).

## 4. Known gaps handed to Steps B and C (Step A's list; see section 5 for what B did)

- **Non-admin designers cannot use the widget form's model and field pickers**
  (`ir.model` / `ir.model.fields` are 0,0,0,0 for employees in core, and B1
  forbids widening them). Server paths are fixed (export, import, rendering
  read metadata through `_meta()`); the form needs a picker that does not
  `name_search` those models as the user. **Step B must solve this** before the
  "Add widget" dialog and the owner tour that edits a widget.
- Import wizard UI with preview (the server API `import_definitions(dry_run=True)`
  and its `lines` report are ready), icon dropdown, Sharing summary greying of
  editors without the role, confirmation before unpublishing on narrowing the
  audience (the server already unpublishes) - Step B screens.
- `.pot` regenerated at the end of Step A; regenerate again after B and C.

---

## 5. Step B (2026-10-21): the remaining Phase 1 gaps

Working copy unchanged in place: `v19_tools_migrated/kx_dashboard_designer/`
(19.0.1.1.0). Base and vendor module not opened for writing / not opened.
Section 1 (security) still holds: every new server method checks the role and
the dashboard through the record rules, and every figure is still read as the
viewer (proofs below and in the re-run Step A tests).

### 5.1 What was built, where, and what proves it

| Spec | Built (where) | Proof |
|---|---|---|
| **Decision 1** pickers for non-admin designers | `dashboard.widget.picker_models()` (policy allows **and** `ir.model.access.check(read)` as the user; labels from `ir.model` read with sudo - names only) and `picker_fields(model, role)` (`fields_get` **as the user**, stored, type per role, groupable for axes; ids from `ir.model.fields._get_ids`, an internal SQL lookup). JS field widgets `kx_dashboard_model_picker` / `kx_dashboard_field_picker` (SelectMenu) replace the many2one autocomplete for `model_id`, the four pointers, the list sort field and list columns. `model_domain` now = the same list. Server create/write keep the policy check only (a designer may build over RPC for an audience with wider rights; the preview then says "no access") | `test_pickers` (13): employee has no `ir.model` read and still gets models; refused/unreadable models and group-restricted fields not offered; roles; admin exception; readers refused. Tour `kx_dd_b_owner_tour` adds a widget as `dd_designer_owner` (plain designer) through both pickers |
| §4.2 switcher, My Dashboards (D5) | `switcher_entries()` (ORM search as the user; sections mine / shared / everyone / other), `resolve_home(preferred)`, client action `action_my_dashboards` + menu "My Dashboards" (seq 1, `base.group_user`); header dropdown; last dashboard in localStorage; empty state "No dashboard has been shared with you yet" + "Create one" for designers | `test_switcher` (14) incl. company rule, archived, portal, deleted-dashboard message (edge 10); tours reader, outsider, owner (switch + reload reopens the last one) |
| §4.3 Arrange: Save/Discard, leave confirmation, stale warning, phones (L1, L3, edge 11/14) | `layout_revision` (M10); `save_layout(board_id, layout, revision=None, force=False)` returns `{saved, stale, revision}`; client edit mode with **Save**/**Discard**, `useSetupAction` `beforeLeave` (dialog) + `beforeUnload`; stale -> dialog **Reload** / **Overwrite** (force); `ui.isSmall` -> one column in reading order, fixed heights per kind, no Arrange, no card menu | `test_layout` (11): stale refused and nothing written, editor overwrite, non-editors refused even with force, 1.0.0 call without revision, compaction kept. Tours: owner (drag -> Discard restores; leave -> "Unsaved layout" -> Stay; drag -> Save -> reload keeps it), phone tour at 375x667 |
| §4.4 Between Two Dates really filters (F1, F4) | `date_from`/`date_to` on board and widget; `date_periods.range_bounds` (end day included, half-open); widget `period_mode` follow / preset / range / ignore; `_resolve_range` (None = dashboard's, '' = open side, else strict ISO; from > to refused); reader dates through `load_board`/`load_widget(s)`/click-through/exports (context `kx_dd_range`); subtitle names the dates or says "custom range not set"; reader's period + dates remembered per dashboard (localStorage, try/catch) | `test_custom_range` (18) incl. UTC+5:30 datetime bounds, bad dates refused, own range overrides, ignore mode, legacy pinned custom (M6), export/import of the dates; reader tour (empty -> 3, January 2000 -> 0, open end -> 3, remembered after click-through and back); Hoot `memory` tests (storage that throws) |
| §4.5 KPI target, direction, change (T2, S19, edge 4) | `target_value`, `target_display` none/number/progress, `higher_is_better`; payload `target`, `progress`, `trend` (up/down/new/same), `trend_good`; avg/min/max over no records = `None` ("–") | `test_display` KPI block (9); Hoot card tests (red rise when lower is better, "new", progress bar, dash) |
| §4.6 clicked-segment click-through (I1, E10) | `keys` (+ `series_keys`) parallel to labels: m2o id, selection value, boolean, char, int, ISO bucket start (local time), `None`, `{"others": true}`; `action_open_records(..., segment=)` checks every key against its field type (`_key_condition`), date buckets as half-open ranges in the grouping's zone (`_tz_name`, now also passed to `_read_group`), Others = NOT any shown key (nulls included); one record -> form; breadcrumb "widget - segment" | `test_click_through` (18): search_count equals the segment for every key type incl. a Kolkata day bucket, None, pie Others, split series + series Others, single record, as-the-reader record rule, 14 tampering cases; reader tour clicks the Contact bar (Chart.js element) and gets Alpha + Gamma only |
| §4.7 options | hour interval (datetime only); locale date labels (client, luxon, from ISO keys; server labels unchanged for exports); sort auto / value / label; list paging (`page_size` 5-50, pager on the card, `load_widget(page=)`), list sort column + direction; decimals auto/0-4; unit = company currency (monetary measure only); legend auto/show/hide; per-widget refresh override on one timer (GCD tick, due widgets in one `load_widgets` call); "Updated hh:mm"; mixed-currency warning (`array_agg_distinct` on the currency field in the same `_read_group`); "No data for this period"; duplicate group names stay two bars ("X (2)"); a boolean axis reads Yes/No (1.0.0 said "None" for False) | `test_display` (31), Hoot formatting tests (5) |
| §4.8 add/edit in a dialog + live preview (I6 P1, I7) | header **Add widget** (FormViewDialog, `kx_dd_place` context -> first free slot, default size per kind), card menu Edit / Duplicate on this dashboard / Remove; `preview_widget(values)` - whitelisted keys, unsaved `new()` record as the user, same checks as a save (`_check_preview`), figures in a rolled-back savepoint; view widget `kx_dashboard_widget_preview` (debounced 400 ms) draws the same `WidgetCard` | `test_preview` (11): writes nothing, reads as the user (two designers, two numbers), policy and save checks in words, readers refused, unknown keys ignored; `test_layout` placement/duplicate; owner tour (preview follows the measure), editor tour (rename from the card) |
| §4.11 import screen (X2) | transient `dashboard.import.wizard`: file -> **Preview** (dry run report as plain text) -> **Import** -> **Open**; Configuration › Import (designers); own-records rule `rule_dashboard_import_wizard_own_v2` | `test_import_wizard` (11) incl. 5 MB, bad files, v1 file, readers refused, another designer cannot read the wizard; owner tour uploads a file whose widget is named `<img src=x onerror=alert(1)>` and checks it stays text in the preview and on the card |
| §4.12 multi-select JSON export (X1) | list header button **Export Definitions** -> `action_export_definitions()` -> `act_url` (download) to the existing route with `board_ids` | `TestMultiExport` (3) |
| S11 icon dropdown | `kx_dashboard_icon_picker` (40 common names, free text within the pattern) | owner tour picks fa-globe; constraint tests from Step A |
| §4.1.5 edge 2 greyed editors | `lapsed_editor_ids` (editors without the Designer group, membership read with sudo), `kx_dashboard_editor_tags` strikes them through, a note explains | `test_sharing_screens`, admin tour |
| **Decision 3** publish warning | `menu_visibility_warning` (owner/editors in none of the menu groups); alert on the Sharing page; **Show In Menu** carries a `confirm=` when the warning is set | `test_sharing_screens`, admin tour |
| §4.1.5 edge 4 | onchange warning before saving a users-only audience on a published dashboard | `test_sharing_screens` |
| D7, D11 | header ⚙ menu: Settings (board form in a dialog, reload on save), Export definition, Delete (owner/admin only, confirmation) | editor tour (Settings dialog; no Delete for an editor) |
| caps in the UI (§7) | "Only the first N groups are shown", too-many-widgets banner for editors (count / 30 / 60), Add widget disabled at 60, list pager "1-5 of 12" | `test_caps` (Step A), Hoot pager test |
| C6 demo data | `demo/dashboard_demo.xml`: "Contacts by country", "Companies vs individuals", owner admin, open audience, no menu | `test_demo` (3) loads the file itself, so it runs with and without `--with-demo` |
| M5, M6, M10 | `post-migrate.py`: display defaults, `period_mode` (preset where pinned, range for a pinned custom, ignore without date field), `page_size = min(limit, 50)`, `layout_revision = 1` | `assert_110.py` Step-B block (M5 per widget, M6 subtitle + unchanged figure, M10) |

### 5.2 Every `sudo()` added in Step B

| Where | Why |
|---|---|
| `picker_models` | `ir.model` names (labels) of the models offered; employees cannot read `ir.model`. No record of any listed model is read |
| `_compute_lapsed_editor_ids` | which editors still hold the Designer group (group membership of other users) |
| `_compute_menu_visibility_warning` | which of the owner/editors are in the menu groups, and the groups' names |
| `_first_free_slot` | geometry of the dashboard's widgets, after `_check_can_edit()` (Add widget, Duplicate) |

`preview_widget`, the pickers' field lists, click-through and every figure are
read as the user. The Step A list (section 1.2) is otherwise unchanged.

### 5.3 Decisions taken inside Step B (for review)

1. **Readable models are enforced in the pickers, not on save.** A designer
   creating a widget over RPC on a model they cannot read is not refused: the
   figures are read as each reader, and a dashboard for an audience with wider
   rights is legitimate. Their own preview says "no access".
2. **`save_layout` answers a stale save instead of raising**: `{saved: False,
   stale: True}`. Nothing is written, so there is nothing to roll back, and the
   client needs the current revision to offer Overwrite.
3. **A pinned 1.0.0 "custom" period becomes an empty own range** (M6), and a
   widget without a date field gets `period_mode = ignore` (M5, as the spec
   says). Figures are identical (proved by the upgrade test).
4. **List page size.** The form refuses fewer than 5 or more than 50 rows per
   page; 1.0.0 callers that set only `limit` get `page_size = limit` clamped to
   5-50 on create; migrated lists keep `min(limit, 50)` even below 5, so they
   show exactly what they showed (reads clamp to 1-50).
5. **Compact numbers keep 1.0.0's look** ("25.0k", "+100.0%"); explicit
   decimals apply to the shortened figure too. Count axes use whole-number
   ticks.
6. **The editor's "Delete" is hidden, archive stays in the form**: the header
   menu offers Delete only to who may delete (owner, administrators).
7. **The import wizard's records are private to their creator** by a rule (Odoo
   19 does not restrict transient records to their creator by itself).

### 5.4 Not done in Step B (deferred, with the reason)

- Extra measures (§4.9), PNG / "All rows" exports (§5.3), templates (§5.4):
  1.2.0 by the release split.
- Dashboard filters with groups/defaults/ad-hoc conditions (§5.1) and
  drill-down (§5.2): Step C. The `keys`/`series_keys` and `_key_condition`
  built here are what drill-down's segment condition needs.
- Edge 1 (log when an uninstalled model cascades a widget away) and edge 8
  (company-switch tour): not built; the cascade is unchanged from 1.0.0.
- Stale-layout conflict is proved in Python only (two browser sessions in one
  tour are brittle, as the test plan says).

---

## 6. Step C (2026-10-21): dashboard filters and drill-down

Working copy unchanged in place: `v19_tools_migrated/kx_dashboard_designer/`
(19.0.1.1.0). Base and sibling not modified; vendor module not opened.
Section 1 (security) still holds: every new read path checks the dashboard
through the record rules (`_open` / `_readable`), every new structural method
calls `_check_can_edit()`, every figure, condition value and drill level is
read as the viewer, and the module's only `safe_eval` is still
`domain_tools.eval_domain` (grep gate and `test_one_safe_eval_in_the_whole_module`).

### 6.1 What was built, where, and what proves it

| Spec | Built (where) | Proof |
|---|---|---|
| §5.1 groups, defaults | `dashboard.filter.filter_group` (OR inside a group, AND across; a group with one member that cannot apply to a widget's model is not applied there at all and is named), `default_active` (applies when the reader sent no filter state, `filter_ids=None`, which is also every 1.0.0 caller such as the wallboard; `[]` means "all off"). `_combine()` in `models/dashboard_filter.py`; `load_board` returns `active_filter_ids` | `test_filters.TestFilterGroups` (9); reader and owner tours |
| §5.1 applies to | domain text about one model applies to that model only; about no model, to every model that has its fields (validated with `Domain.validate`, skipped and logged at debug otherwise). Widgets name what was not applied: payload `not_filtered`, card line "Filter not applied: ..." | `test_a_filter_about_countries_does_not_touch_contacts`, `test_an_unscoped_filter_is_skipped_where_its_field_is_missing`; reader tours; Hoot card test |
| §5.1 exposed fields (per-model mapping) | new models `dashboard.filter.field` (label, max 20 per dashboard) and `dashboard.filter.field.mapping` (model, field; one per model; stored; types char, selection, many2one, boolean, date, datetime, integer, float, monetary; every mapping of one field the same kind of thing - numbers one family, many2one one relation; model policy). Board form page "Filterable Fields" with the model/field pickers (new role `filter`) | `TestFilterFieldRights` (6), `test_the_reader_is_offered_exposed_fields_only`; owner tour defines one as a plain designer |
| §5.1 ad-hoc conditions | `{field_ref, operator, value}` only; `_normalise_conditions()` checks the field is exposed on **this** dashboard, the operator against the type, coerces the value, and refuses a many2one record the reader cannot see (`search_count` as the reader - company-correct); max 10; another dashboard's field refused, a removed field skipped and counted (`skipped_conditions`), anything malformed refused. Applied per widget through that widget's model's mapping (`_conditions_for`); a value a model does not take is not applied there and is named. Read paths take `conditions=` (`load_board`, `load_widgets`, `load_widget`, `action_open_records`, CSV/XLSX routes) and the widget re-checks them at use, whatever the context carries. "Between" on a datetime covers whole days in the reader's zone | `TestConditions` (15); reader, reader-by-name and outsider tours; Hoot editor tests |
| §5.1 saved filters | `save_personal(board, name, conditions)` (exposed fields only; `{'field', ...}` + model still accepted when that field is exposed on that model), rename/delete own through ordinary write/unlink (conditions re-checked as the reader); `save_shared(..., filter_group, default_active)` for owner/editors/admins; bar: personal filters with Rename/Delete, broken ones struck through | `TestSavedFilters` (9); reader tour (save, rename, delete), editor tour (share), designer-other tour (refused) |
| §5.1 where filters apply | every figure, KPI previous figure, click-through, drill-down, CSV/XLSX | `TestFiltersEverywhere` (3), `TestDrillExport.test_the_csv_carries_conditions`, `test_a_stale_path_goes_back_to_the_top_with_a_flag` |
| §5.1 edge cases | broken personal filter flagged and skipped; filter of an uninstalled model hidden; empty results show empty states; state per dashboard in localStorage (`kx_dashboard_designer.<uid>.filters.<board>`, try/catch) re-validated at every load, forgotten if refused | `test_a_personal_filter_whose_field_was_removed_is_flagged_and_skipped`, `test_a_filter_about_an_uninstalled_model_is_hidden`; reader tour (remembered after click-through) |
| §5.2 drill levels | new model `dashboard.widget.drill` (field, interval, kind, order, limit; max 4; charts only; S10 checks; no level grouping like the level above it - the same date field allowed only with a finer interval, so year > quarter > month > day works). Widget form page "Drill-Down" | `TestDrillDefinitions` (5), `TestDrillHours`; owner tour adds a level through the picker |
| §5.2 reading | `Axis` + `_axis()`: every chart path reads its grouping from the level in force (`kx_dd_level`, set only by the read paths after checking the path), so one code path draws every level. `_drill_state()` checks each segment like a click-through (`_key_condition`), refuses "Others", resets a stale path (segment holds no record) or a malformed one to the top with `reset`, and returns breadcrumbs. `load_widget(drill=)`, `load_board/load_widgets(drills=)` (refresh keeps paths); card breadcrumb "All > Contact > Belgium", drill hint, last level opens records | `TestDrillDown` (12), `TestDrillDates` (Kolkata year > quarter > month); reader and owner tours; Hoot card tests |
| §5.2 Open with (I3) | `open_action_id` (window action on the widget's model; constraint; a designer may only choose an action they may use - `group_ids` - via `picker_actions`, names only). `action_open_records` returns the plain act_window **plus** `kx_open_with: <id>` when the reader may use it; the client loads the action through the action service (`loadAction`) and replaces only its domain and name, falling back to the plain list. No action context is ever read or evaluated here | `TestOpenWith` (5) incl. the patched `safe_eval`; admin tour opens the chosen kanban |
| §5.3 exports (current level) | CSV/XLSX take `conditions` and `drill` (JSON), export the level on screen; headings from the level's field | `TestDrillExport` (3) |
| §6.4 export schema v2 | boards carry `filter_fields`; filters carry `group`, `default_active`, `conditions` naming their field by name; widgets carry `drill_levels` and `open_action` (external id). Import recreates them (missing models/fields/actions left out with a note). Copy re-points condition filters at the copy's own fields | `TestFiltersTravel` (3), `test_a_copy_and_a_file_keep_the_levels`, `test_a_file_names_the_action_by_its_external_id` |
| Rules | 12 new rules (`rule_dashboard_filter_field*_v2`, `..._mapping_*_v2`, `rule_dashboard_widget_drill_*_v2`): company, read with the dashboard, edit for owner/editors, admin - like widgets and columns. Access rows: designer CRUD, employee read; no portal row | registry-wide portal test; `test_outsiders_and_portal_read_nothing_of_d1_s_filter_fields`, `test_who_may_change_drill_levels`; upgrade: 31 rules, fresh = upgraded |
| Caps (§7) | 30 shared filters, 20 exposed fields, 10 mappings per field, 10 conditions, 4 drill levels, 20 personal filters | `test_thirty_one_shared_filters_are_refused`, `test_twenty_one_exposed_fields_are_refused`, `test_eleven_conditions_are_refused`, `test_levels_are_charts_only_four_at_most_and_checked` (in the step C files rather than `test_caps.py`) |
| Demo | `demo/dashboard_demo.xml`: "Country" exposed field, Companies/Individuals in group "Kind", a doughnut drill level | `test_demo.test_the_demo_filters_and_drill_down_work_for_an_employee`; `--with-demo` run |
| M7 and the upgrade | `post-migrate.py`: filters no group, off by default (explicit); upgrade assertions: no 1.0.0 filter grouped/default, legacy text filter not broken and combines with the shared one, nothing switched on without a choice, and on the upgraded D1 an exposed field + condition + default filter + drill level work as the reader, while the outsider reads none of them | 261 checks, CE and EE |

### 6.2 Every `sudo()` added in Step C

| Where | Why |
|---|---|
| `dashboard.filter.field._mappings` / `_compute_field_info`, `board.sudo().filter_field_ids` in `_normalise_conditions`, `_condition_label`, `_conditions_for`, `_broken`, `_export_definition`, `_clean_conditions` | filterable-field definitions point at `ir.model.fields`, which employees cannot read; names and types only, after the dashboard was checked readable. The *values* (many2one records) are checked as the reader |
| `_clean_conditions`: `dashboard.filter.field.sudo().browse(ref).exists()` | to tell another dashboard's field (refused) from a removed one (skipped); returns nothing but the refusal |
| mapping `_check_mapping` (constraint), `_check_policy` model name, drill `_check_level` / `_compute_field_type` | metadata (constraints run as sudo anyway in 19) |
| `_may_use_action`, `_check_action_rights`, `_check_open_action`, `picker_actions`, export `xml_id`, import `env.ref(...).sudo()` | employees cannot read `ir.actions.act_window`; only the action's model, groups, name and external id are read |
| `board._copy_condition_filters`: `Filter.sudo().create` | the copy's condition filters, re-pointed at the copy's fields, after `copy()` checked the copier may change the source; the copier owns the copy |

No `sudo()` reads a viewer's records; every figure, drill level, record search
for a value, and click-through is read as the user.

### 6.3 Decisions taken inside Step C (for review)

1. **Mapping per model, not per widget.** An exposed field maps onto one field
   per model; every widget over that model uses it. Two widgets over the same
   model cannot map one exposed field differently.
2. **Not applied is said, not silent.** The spec says a filter that does not
   fit a widget is skipped silently; the step C instruction asks widgets to say
   "filter not applied". The card names every filter, group or condition that
   did not narrow it (`not_filtered`).
3. **An OR group applies whole or not at all** for a widget (Belgium or France
   must not become Belgium only).
4. **Designer filters are domain text or conditions.** Condition filters are
   saved from the dashboard's bar ("Save as filter" -> offer to everyone, group,
   on by default); the board form lists them read-only with a summary. There is
   no conditions editor inside the form.
5. **Same date field, finer interval** is allowed below a level (the spec's
   "same field as the parent is refused" would forbid year > quarter > month >
   day, the example asked for). Repeating any other field, or a date at the
   same or a coarser interval, is refused.
6. **A stale drill path** is one whose segment holds no record any more (one
   `search(limit=1)`), not "no longer among the groups shown".
7. **Open with checks the action's groups itself**: in Odoo 19 every user can
   load any window action (`/web/action/load` reads with sudo), so "the user's
   rights" means: the action is on the widget's model and the user is in one
   of its groups (or it has none). The opened action keeps its own views and
   context; its domain is replaced by the segment's.
8. **"Between" on a datetime means whole days in the reader's time zone** (was
   up to midnight UTC at the start of the last day).
9. **1.0.0 legacy text filters about no model** that name a field another
   widget's model lacks no longer turn that widget into an error card: the
   filter is skipped there and named (upgrade assertion documents it).

### 6.4 Not done in Step C (deferred, with the reason)

- Filter relation paths to related models: out of scope (§9).
- PNG / "All rows" exports, templates, extra measures: 1.2.0 by the release split.
- A phone tour for the filter strip (it wraps; the Step B phone tour still
  passes with it present).
- USER_GUIDE / USE_CASES for 1.1.0: the listing/doc stage (Step D).
- **Observation for Step D (pre-existing, not Step C):** list widgets print a
  datetime cell as the raw UTC string (`2026-10-10 09:41:00`), visible in the
  demo database's "Latest orders". A one-line fix in `_cell` (user zone,
  `format_datetime`) would change the list payload and exports; left for a
  decision rather than slipped in here.

---

## 7. Step D1 (2026-10-21): dates, end-user docs, independence review

Working copy unchanged in place. Section 1 (security) still holds: the fix
formats values already read as the viewer; it adds no `sudo()`, no new read
path and no new parameter a client can send. The module's only `safe_eval`
is still `domain_tools.eval_domain`.

### 7.1 What was built, where, and what proves it

| Item | Built (where) | Proof |
|---|---|---|
| List date cells in the viewer's zone and format (orchestrator decision; step C observation 6.4) | `dashboard_widget._cell` (date -> `format_date`; datetime -> `_local_datetime` in `_tz_name()`'s zone, then `_date_text` = `format_datetime(..., 'short')`); `typed=True` keeps `date`/local `datetime` | `tests/test_dates.py` `TestDatesOnScreen` (Kolkata/German, New York/US English, UTC), tour `kx_dd_d_dates_tour` (CE and EE) |
| Day/hour labels, drill breadcrumb, click-through title | `_format_period`: day and hour through `_date_text`; week/month/quarter/year unchanged | `test_hour_labels_…`, `test_day_labels_…`, `test_the_click_through_title_…`, `test_the_drill_breadcrumb_…`; `test_display.test_an_hourly_axis_on_a_date_and_time` [changed in 1.1.0 step D1] |
| CSV text / XLSX real dates | `controllers/dashboard_export.py`: `_table` renders with `kx_dd_typed_cells`, list rows from `typed_rows`, chart first column from `_axis_cells` (day/hour buckets as `date`/`datetime`); CSV writes `_date_text`, XLSX `write_datetime` with `_date_formats` (language format translated by `_excel_format`, ISO fallback) | `TestDatesInDownloads` (6, HTTP per reader), `TestExcelFormats` (2) |
| Upgrade | `fixture_100.py` adds a 1.0.0 list with a date-and-time column; `assert_110.py` checks the documented change against core `format_datetime` and that nothing else moved | 267 checks, CE and EE |
| End-user docs | `USER_GUIDE.md`, `USE_CASES.md` (41 use cases) + `.pdf`/`.docx` via the bundle's `build_docs.py` (wkhtmltopdf, python-docx; pandoc absent); copies in the module's `docs/`; module `README.md` written for 1.1.0 | sizes in TESTING_LOG D1; every figure in USE_CASES read from `kx_dashboard_v2_test` as the named user (shell, rolled back) |
| Independence review | `review/` (see 7.3) | `review/scan.log`, `review/independence.json`, `review/changes.md` |

### 7.2 Decisions taken inside Step D1 (for review)

1. **"Odoo's user date format" = the language's Date Format and Time Format
   without seconds** (`format_datetime(..., dt_format='short')`), because Odoo
   19's own lists hide seconds (`l10n/dates.js` `showSeconds: false`).
2. **Day and hour chart labels follow the same format; month, quarter, week and
   year labels do not change** (`2026-09`, `2026 Q3`): they are periods, not
   dates, and changing them would change every 1.0.0 export and breadcrumb for
   no reader benefit. The chart axis itself was already localised by the client.
3. **XLSX date cells hold the viewer's wall-clock time** (no zone in Excel),
   as Odoo's own export does (`fields.Datetime.convert_to_export` converts to
   the context zone). Their number format follows the viewer's language; a
   format Excel cannot express falls back to core's ISO layout.
4. **The request's time zone wins over the preference**, the same rule as
   grouping and click-through (`_tz_name`), so a list and the chart beside it
   never disagree.

### 7.3 Independence review (companion skill Part A)

Scanned after the build was frozen, against
`kx_custom_v18/new_module/ks_dashboard_ninja` (18.0.1.1.1) - the only read of
that directory in 1.1.0, done by `scan_independence.py` - with six unrelated
core baselines (sale, stock, maintenance, mail, account, survey). The 1.0.0
review is kept unchanged in `review/history/19.0.1.0.0/`.

**Scan verdict: BLOCKED** on three gates; G1, G3, G4, G6, G7, G9 (lift 0.35),
G10, G11 pass.

| Gate | Finding | Reading |
|---|---|---|
| G5 | 6 shared strings (doughnut chart, horizontal bar chart, polar area chart, last 90 days, last 365 days, next quarter) | Justified: domain words, a subset of the 9 justified in 1.0.0; 1.1.0 added none |
| G8 | 1 verbatim pair >= 0.25: `security/dashboard_rules_v2.xml` vs the vendor's group/rule file, 0.279 | Justified: Odoo `ir.rule` grammar - the same file scores 0.602 verbatim / 0.855 structural against core `web/security/web_security.xml`; unrelated-addon control 58 high pairs vs 1; plagiarism.md 12.1 |
| G2 | 4 HTML element ids `kx_dd_filter_name/_shared/_group/_default` in `static/src/dashboard/filters.xml:156-184` (Save as filter dialog, step C) | **Resolved by the naming follow-up (section 8)**; was an open item, not an independence finding (G3 clean). Re-scan: G2 PASS, 0 leaked identifiers |

No vendor code, identifier or string is described or quoted in `changes.md`;
vendor behaviour comes from the extraction in `dev_docs/kx_custom_dashboard/`.

---

## 8. Naming follow-up (2026-10-21): kx-prefixed internal identifiers

Rule (kx-odoo-module-builder section 4): "kx" only in the module's technical
name and in what Odoo prefixes with it. Gate G2 named four DOM ids; the
follow-up searched the whole module (`grep` for every token containing `kx`,
compared with the 1.0.0 base) and renamed every internal identifier, not only
the four. The vendor module was not opened; the only read of it was the final
re-scan by `scan_independence.py`. The base and `kx_dashboard_query_widgets`
were read, not modified.

### 8.1 What was renamed (details and counts in TESTING_LOG "Naming follow-up")

| Kind | Count | Now | From |
|---|---|---|---|
| CSS classes `o_kx_*` (+ colour/kind built at run time) | 115 | `o_dashboard_designer_*` | 21 from 1.0.0, 94 from 1.1.0 |
| Auto class of a field widget | 1 | `o_field_dashboard_designer_editor_tags` | 1.1.0 |
| DOM ids of the Save as filter dialog (G2) | 4 | `o_dashboard_designer_save_filter_*` | 1.1.0 |
| Context keys `kx_dd_*` + action key `kx_open_with` | 9 | `dashboard_designer_*` | 1.1.0 |
| Tour names | 20 | `dashboard_designer_*_tour` | 1.1.0 |
| Field-widget registry keys | 6 | `dashboard_designer_*` | 1.1.0 |
| Browser-storage key | 1 | `dashboard_designer.<uid>.*`, old key read once and moved | 1.1.0 |
| Upgrade-test markers/env vars, test data | 3 | `DASHBOARD_DESIGNER_*`, `dashboard_designer_pwned`, `drill_marker` | 1.1.0 |

Checked and found clean: Python identifiers, model and field names, XML ids,
`noupdate` records, bus channels (none used), sessionStorage (none used).
Nothing persisted in the database carried a `kx` prefix, so no migration code
was needed and none of the "report instead of rename" cases arose.

### 8.2 Decisions taken inside the follow-up (for review)

1. **Prefix `o_dashboard_designer_` for classes, `dashboard_designer_` for keys.**
   `o_dashboard_*` was rejected: core uses `.o_dashboard` (board),
   `.o_dashboard_name` (spreadsheet_dashboard) and `.o_dashboard_grid`
   (Enterprise esg), and the tours select by these classes.
2. **Module-name identifiers stay** (`kx_dashboard_designer.*` templates, the
   client-action tag stored in `ir.actions.client` since 1.0.0, the export
   routes): the rule allows the module name, and renaming the tag would have
   meant rewriting stored actions for no reader benefit.
3. **Six 1.0.0 card classes kept on display cards only** (`WALLBOARD_CLASSES`,
   `static/src/dashboard/widget_card.js`): the wallboard of
   `kx_dashboard_query_widgets` styles the borrowed card by
   `o_kx_widget/_widget_head/_number/_value/_subtitle/_list`, and that module
   must not be changed here. Without them the wallboard would lose its
   room-size figure, not fail - but "keep the sibling working" was read as
   keeping its look too. The dashboard's own cards carry none of them (Hoot
   test). **Open item:** drop the map when the wallboard moves to the new names.
4. **The storage key moves, not forks**: `memory.adopt` copies the old value
   only when the new key is empty and always removes the old key, so a reader
   keeps their last dashboard, period and filters, and nothing is left behind.
5. **Dev tooling outside the module left alone**: `demo_seed/seed_test_db.py`
   still reads `KXDD_SEED_DIR` (dev_docs only, not shipped).

### 8.3 Proof

Fresh CE and EE: 0 failed of 494, 20/20 tours, Hoot 31/31 (4 new), 0 skipped,
0 tracebacks; upgrade 1.0.0 -> 1.1.0 PASS on both (267 checks); `.pot`
unchanged; `kx_dashboard_v2_test` upgraded in place without errors. Re-scan:
**BLOCKED on G5 and G8 only** (both justified as before in `review/changes.md`
section 8); G2 PASS.


---

## 9. Step D2 (2026-10-21): Apps listing, screenshots, logo, banner (final)

Build frozen: no Python, XML, data, security, JS, test or `.pot` file touched. Files written:
`listing-content.json`, `static/description/` (index.html, images/screens/*, overview.gif,
four feature icons, shots.json, banner.gif), `docs/banner/` (logo, film, config, report),
`__manifest__.py` `images` only (`banner.gif`, `icon.png`), `README.md` (Apps listing section),
`review/review-content.json` screenshot paths + re-rendered `review/changes.md`. Removed as
unreferenced: `images/slides/` (1.0.0 captures), `images/figma/overview.gif`, `banner.png`,
`features/feat-03.svg`, `feat-06.svg` (backups in `listing_check/`).

### 9.1 How the listing was made

| Item | What / where | Evidence |
|---|---|---|
| Capture DB | `kx_dashboard_v2_capture` = `createdb -T kx_dashboard_v2_test` + filestore copy, prepared by `scripts/prepare_capture_db.py` (refuses any other DB): Discuss counters seen, OdooBot onboarding off; one Model Policy exception (Attachments, by Ada); a fourth dashboard *Sales Trends* (line, polar, radar, area + a sale.order filter that the opportunities tile reports as not applied); pricelist and orders moved USD -> EUR (amounts unchanged; the company is EUR); `pipeline_review.json` for the import preview; the sibling `kx_dashboard_query_widgets` uninstalled so the screens show this module only. Served on 8340/8341 (Community path, `--max-cron-threads=0`), TZ Europe/Brussels; dropped afterwards with its filestore | `prepare.log` lines `KXDD_CAPTURE_READY`, `KXDD_CAPTURE_SIBLING_UNINSTALLED`; `psql -l` shows no capture DB; `kx_dashboard_v2_test` unchanged (4 dashboards, sibling installed) |
| Stills | 29, `scripts/capture_shots.py` (port of the kx_visitor_book SKILL MODE) from `static/description/shots.json` (generated by `scripts/gen_shots.py`): viewport 1440x1002, device scale 2, whole content area, skill `cover_crop` to exactly 1030x717 RGB; Brussels time zone, en-US; push-notification prompt dismissed in the browser's own storage so no navbar badge. Roles: reader by group (rita), reader by name (uma), no access (oscar), designer owner (dana), editor (eli), dashboard Administrator without Settings (ada), Settings admin (admin), phone | `capture.log` 30/30 ok; `images/screens/manifest.json` (login, URL, what each shows, SHA-256); every still looked at |
| Phone slide | The web client switches layout by window width and refuses to load in a frame, so the slide is three real 390x950 phone-viewport captures (`is_mobile`) set side by side on the 1440x1002 canvas, then the same cover_crop - documented in shots.json and the manifest | `phone.png` looked at |
| Overview GIF | `images/overview.gif`, the skill's `make_gif.py`, 900x626, 10 frames x 2.5 s, 0.54 MB, one workflow: Dana adds "Orders by sales team" (preview, save, on the dashboard) -> Rita switches on Benelux -> drills 2026 -> Q3 2026 -> Sep 2026 -> clicks Sep 18 -> order S00211 opens. Used once (Overview) | every frame looked at |
| Copy | `scripts/write_listing_content.py` -> `listing-content.json`: hero chip "Visual" (measured 342 px <= 385) + "Dashboard Designer", 3 why cards, 10 features (4 new stroke icons), 29 slides in reading order, 4 benefits, 10 FAQ. Captions describe what each image shows | side-by-side looked at; no card overflows |
| Build | pinned `dev_docs/_shared/kx_canvas_generator/scripts/build_index.py`: "all 81 referenced assets present", exit 0; no `<style>`/`<script>`/`@media`; every path `/kx_dashboard_designer/static/description/...`; re-running both scripts reproduces `listing-content.json` and `index.html` byte for byte | `listing_check/build_index.log` |
| Side by side | `canvas_side_by_side.py` vs kx_account_bulk_operations at 1319 px: same 10 sections in the same order, same heights except FAQ (10 rows vs the reference's count) | `listing_check/side_by_side.txt`, `side-by-side-1319.png` |
| Local Apps check | `local_canvas_check.py kx_dashboard_designer --url http://localhost:8340 --db kx_dashboard_v2_capture --login admin` (the script already had these options; unchanged, default still 8099/db_v19_test): **RESULT: PASS** - 81/81 assets, 85/85 images, 29/29 slides forward and 28/28 back visible and on top, 2/2 benefit pages, 10/10 FAQ, the four contact links (sales@koderxpert.com, +91 74879 74892, WhatsApp wa.me/917487974892, koderxpert.com), 0 JS errors, 0 HTTP >= 400 | `listing_check/local_canvas_check.txt`, `kx_dashboard_designer-canvas-*.png` inspected |
| Logo | `scripts/build_logo.py` - local wrapper on the kit's `form()` stack (shared `logo_variants.py` not edited): blue board, orange bars and KPI doughnut, near-black pointer clicking a bar (agrees with icon.svg's widget grid); wordmark BOARDS in Bowlby One on the measured curves (span 362 px). icon.svg/icon.png kept | `listing_check/logo-review.png` (template, 361x311, 219x188 on dark) |
| Banner | kit `build_banner.py docs/banner/banner-config.json`: frame surgery, 3 FEATURES passes for 10 titles, standing trim (frames 85, 86, 100), `docs/banner/banner-full.gif` 1620x1140 6.9 MB (256 colours, lossy 26); masked diff worst frame 95, max error 30, mean 3.06 (the extra lossy step that 3 passes need; 179 spliced frames at 0). `static/description/banner.gif` 750x375, 452 frames, 2.1 MB via the even-scaling `scripts/fit_banner.py` (copied from kx_expense_advance_sign) | `docs/banner/build.log`, `banner-report.json`; stills looked at |

### 9.2 Defects and observations found by the screenshots (recorded in D2; D2-1, D2-2, O-1, O-2 fixed in step D3, section 10)

| # | What | Where | Effect on the listing | Status (step D3) |
|---|---|---|---|---|
| **D2-1** | A drill level's own **Shown As** is ignored when the level is reached by clicking: `ChartWidget.sync()` (`static/src/dashboard/chart_widget.js`) updates `chart.data`/`options` in place but never `config.type`, so the chart keeps the parent's type (Revenue over time months/days are configured as lines and draw as bars; Customers by country > Belgium is configured as a pie and draws as a multicoloured bar chart with a one-entry legend) | demo DB, Chart.js `chart.config.type` stays `bar` at every level (probe) | drill slides show bars and their captions say so; the Belgium pie drill is not shown | **Fixed.** `sync()` rebuilds the chart when the kind changes (bar -> line -> pie and back). Proved by Hoot *a drill level is drawn as its own kind, and going up restores the parent's*, *new figures of the same kind update the chart in place*, *a bar level under a horizontal bar chart turns upright*; tour `dashboard_designer_d3_chart_kinds_tour` (`TestChartKindsTours.test_a_reader_sees_each_level_in_its_kind_and_scatter_points`: bar by year -> line by month -> pie by day -> up to the line -> up to the bars); Python `TestChartKinds.test_each_drill_level_sends_its_own_kind`, `test_a_level_without_a_kind_is_drawn_like_the_widget`. Before the fix: Hoot `Expected "line", Received "bar"`; tour `Amounts by year is drawn as bar, not line`. Slides drill-dates, click-through and the overview GIF recaptured |
| **D2-2** | **Scatter charts draw no points**: the data are plain numbers under category labels while Chart.js `scatter` uses a linear x axis that needs `{x, y}` points (axis 0..1, empty plot) | Sales Trends probe on the capture copy | scatter left out of the capture dashboard and of the copy (features name the eight working chart kinds). The manifest summary/description still say "nine charts" - not changed (build frozen) | **Fixed.** Cause: Chart.js 4.4.5 (Odoo 19's `web.chartjs_lib`) `ScatterController` overrides the x scale to `linear`; our data are plain numbers under category labels, `parsePrimitiveData` parses each label on that linear scale to NaN, and every point is skipped. The scatter kind now has a `category` x axis (`offset: true`). Proved by Hoot *a scatter chart draws one point per group, on axes, with tooltips* (4 points placed, category/linear axes, hover tooltip `Gamma` / `310.00 €`) and *a scatter chart split in series draws every series* (before: `Expected length: 4, Received: 0`); tour step `Amounts scatter is drawn as scatter with 4 segments` + tooltip `DK Beta` / 250; Python `test_a_scatter_chart_sends_one_figure_per_group`. New slide `scatter`; feature card names all nine kinds, so the manifest's "nine charts" is true |
| O-1 | Unit *Company currency* labels a sum with the company currency even when every record is in another currency (test DB: company EUR, pricelist and all 230 orders USD -> "1,500 EUR" beside Odoo's own "$ 1,500.00"); the mixed-currency warning only fires for two or more currencies | `kx_dashboard_v2_test` data | capture copy aligned to EUR; worth a decision (by design or fix) | **Fixed.** `_currency_unit()`: the currency aggregate already read with each figure decides the label - one currency: that currency (tile, KPI, chart, split chart, every drill level); several: the company's label plus the warning, as before; none: the company's. Tests `TestDisplay.test_records_all_in_another_currency_are_labelled_with_it`, `test_a_split_chart_in_another_currency_is_labelled_with_it` (both FAILED before: `'$' != '€'`), `test_mixed_currencies_keep_the_company_label_and_warn`, `test_nothing_read_keeps_the_company_currency`, `test_without_the_unit_no_currency_is_added`; `test_the_company_currency_on_a_monetary_measure` now creates its records in the company currency (marked `[changed in 1.1.0 step D3]`). Unit help text reworded (.pot) |
| O-2 | Widget form shows **Interval: Month** for a non-date Group By (Country) | Add widget dialog | cosmetic; visible on the add-widget slide | **Fixed.** New non-stored `group_field_type` (metadata read through sudo, like the drill line's `field_type`); the form shows Interval only for `date`/`datetime`. Tour `dashboard_designer_d3_interval_tour` as the owner (`TestChartKindsTours.test_a_designer_is_asked_for_an_interval_only_for_a_date`: shown for a date, hidden for a char, shown after switching to a date, closed without saving; FAILED before at `Grouped by a name: no Interval`); Python `test_the_form_knows_whether_the_group_by_is_a_date` (ERROR before). add-widget slide recaptured (no Interval) |
| O-3 | Sales Overview's filter *Large orders (5,000+)* matches no order in the demo data (largest is about 4,400) | test DB seed | not switched on in any shot | open (seed data, not a defect) |

### 9.3 Pipeline checklist (kx-odoo-module-builder section 14), honestly

**Independence & naming**

| Item | Result | Reason |
|---|---|---|
| No kx/ks except the technical name | PASS (note) | G2 PASS after the naming follow-up (section 8); six 1.0.0 card classes kept on display cards only for the sibling wallboard - **open item `WALLBOARD_CLASSES`**: drop the map when kx_dashboard_query_widgets moves to the new names |
| No identifiers resembling the vendor's | PASS | G3 0 shared identifiers, G4 0 shared paths |
| Functional name, not vendor name + kx_ | PASS | `kx_dashboard_designer` vs `ks_dashboard_ninja` |
| No verbatim strings/comments/copy | PASS (justified) | G6 0 comments; G5 6 domain words (doughnut chart, horizontal bar chart, polar area chart, last 90 days, last 365 days, next quarter) justified in changes.md section 8; listing copy written fresh from the module |
| Odoo naming conventions | PASS | `dashboard.*` models, `<list>`, `models.Constraint`, `group_ids` |
| Does not look derived | PASS | G9 lift 0.35 (vendor 0.134 vs control 0.380) |
| "What would make someone say same code?" | PASS | answered in changes.md sections 1 and 8: nothing beyond the problem |

**Independence verdict: scan BLOCKED on G5 and G8 only, both justified -> REVIEW (justified).**
G8: one pair, `security/dashboard_rules_v2.xml` vs the vendor's group/rule file at 0.279, which is
`ir.rule` grammar (0.602 against core `web/security/web_security.xml`; unrelated-addon control 58
high pairs). Needs the user's acceptance, as for 1.0.0.

**Placement**

| Item | Result | Reason |
|---|---|---|
| Lives in `kx_apps/kx_apps_<category>/` | N/A by brief | the brief places 1.1.0 in `kx_custom_v19/v19_tools_migrated/kx_dashboard_designer` (base in git_custom_modules untouched) |
| Correct category repo, path reported | N/A by brief | path reported above |

**Correctness for target version**

| Item | Result | Reason |
|---|---|---|
| No deprecated APIs | PASS | G10 0 vendor-era hits |
| Manifest version/depends/licence | PASS | 19.0.1.1.0, base + web, OPL-1, no price (user decision) |
| Enterprise-derived depends | N/A | not Enterprise-derived |

**Security**

| Item | Result | Reason |
|---|---|---|
| Every SECURITY_AUDIT finding fixed | PASS | section 1 (S1-S14 with tests) |
| No secrets / unguarded sudo / t-raw / raw SQL | PASS | sections 1.2, 5.2, 6.2 list every sudo with its reason |
| Access CSV + rules for every model | PASS | 30 rules in `dashboard_rules_v2.xml`, portal refused on every model |
| A group per role | PASS | Designer, Administrator; readers = employees by audience |

**Documentation**

| Item | Result | Reason |
|---|---|---|
| USER_GUIDE / USE_CASES in md, pdf, docx | PASS | step D1, sizes checked (TESTING_LOG D1) |
| Every field by label, verified menus | PASS | USER_GUIDE sections 3-5 |
| Every role incl. no access | PASS | USER_GUIDE 6, TEST_PLAN users table |
| Exact inputs/outputs, refusals per role | PASS | USE_CASES UC-01..UC-41 |
| Readable by non-technical testers | PASS | technical names only in the appendix |

**Testing** (not re-run in D2: the build is frozen; evidence from steps A-D1 and the naming follow-up)

| Item | Result | Reason |
|---|---|---|
| Dedicated DB from scratch, commands recorded | PASS | TEST_PLAN 1, TESTING_LOG |
| Fresh install 0 tracebacks | PASS | CE and EE: 0 failed / 0 errors of 494, 0 skipped, 0 tracebacks |
| User matrix created in the test DB | PASS | TEST_PLAN 3; all logins used again in D2 captures |
| Testing followed USE_CASES by ID | PASS | step D1 |
| Workflows as each user | PASS | 20 tours, one per role |
| Denials verified positively | PASS | test_sharing, portal AccessError on every model; D2 refusal slide (Oscar) |
| Browser, more than one role, no console errors | PASS | 20/20 tours CE + EE, Hoot 31/31; D2 captures 0 page errors across 7 logins |
| TEST_PLAN / TESTING_LOG cover every workflow | PASS | |
| Every step a genuine PASS | PASS (note) | D2-1 and D2-2 are new findings outside the tests; no known test FAIL carried |
| Integrations with mocks | N/A | none |
| Throwaway credentials only | PASS | `Quill-Pine-2026!` (TEST_PLAN) |
| Commands recorded for this OS | PASS | |
| Own ports only | PASS (by brief) | 8340-8343 (brief), never 8019/8069-8074/8099 |

**Independence review**

| Item | Result | Reason |
|---|---|---|
| `review/changes.md` from Part A on the real vendor dir | PASS | step D1 + naming re-scan; D2 only repointed screenshot paths and re-rendered (0 TODO) |
| Two or more unrelated core baselines | PASS | sale, stock, maintenance, mail, account, survey |
| CLEAR or every FAIL justified | PASS (REVIEW-justified) | G5, G8 in changes.md section 8 |
| No gate cleared by renaming | PASS | G2 rename changed internal ids only and was a rule (section 8), recorded |
| Rework in a separate session, re-scan | PASS | naming follow-up, scan re-run |
| Carry-overs declared | PASS | |

**Completeness**

| Item | Result | Reason |
|---|---|---|
| Strongest enhancement implemented | PASS | read-as-viewer + record-rule audience + filters/drill |
| icon.svg + icon.png 128 | PASS | kept from 1.0.0 |
| index.html store-safe build (gate.py, preview 1319/414) | N/A by user decision | the user's house canvas design is mandatory (LISTING_CANVAS_BRIEF); verified instead by build_index, side-by-side and the local Apps check (PASS). Open owner decision from LISTING_CANVAS_PATTERN: apps.odoo.com strips position/zoom/url(); canvas does not reflow below 1319 px |
| Image paths carry this module's name | PASS | build check |
| No `<img>` to a missing file | PASS | 81/81 assets, 85/85 images (after D3: 82/82, 86/86) |
| Overview GIF + shots.json | PASS | 900x626, one workflow; shots.json recapturable |
| Shot list sized from the module | PASS | 29 stills (30 after D3: + scatter): configuration (roles, model policy, dashboard form, filters, filterable fields, sharing), each new model's main view (dashboard list/form, widget dialog, filter + filterable field, model policy, import wizard), every workflow (switch, period/dates, conditions, saved/shared filter, drill by date and by person, click-through, Open with, arrange, stale layout, menu publishing, import preview), role screens that differ (reader, named reader, designer bar, editor, administrator, phone) and refusals (not shared, two viewers, import skips) |
| No near-duplicate shots | PASS | each slide shows a different screen or state |
| GIF to the real end, one workflow, < few MB | PASS | ends on the opened order, 0.54 MB |
| No client names / unfinished test data | PASS | fictional Quillfeather & Pine data; capture copy cleaned of counters |
| banner.gif 750x375, undistorted, animated, margin | PASS (note) | 452 frames, uniform scale, 24 px margin; worst masked diff 30 (lossy 26 needed for 10 features under 7.5 MB); a faint content-box edge shows on some frames, as with every fit_banner banner |
| Manifest images banner first, icon after | PASS | |
| Canonical contact block | PASS | from the pinned template; links checked |
| Installs cleanly | PASS | fresh CE/EE runs; capture copy served without errors |
| Committed in the category repo | N/A by brief | "No git commits" |

**Not DONE-clean (as of D2):** D2-1 and D2-2 were real defects in shipped behaviour. **Resolved
in step D3** (section 10), still 19.0.1.1.0 (unreleased): all nine chart kinds draw, and the
manifest's "nine charts" is true.

## 10. Step D3 (2026-10-21): the D2 findings fixed, listing refreshed

Version stays **19.0.1.1.0** (unreleased). Details, before/after runs and commands in
TESTING_LOG "Step D3".

### 10.1 What changed and what proves it

| Finding | Change | Proof (fails before, passes after) |
|---|---|---|
| D2-1 drill level kind | `chart_widget.js` `sync()`: a change of `kind` destroys and recreates the Chart.js instance; same kind still updates in place | Hoot *a drill level is drawn as its own kind, and going up restores the parent's*; tour `dashboard_designer_d3_chart_kinds_tour` (line-month under bar-year, pie-day below, back up restores line then bar) |
| D2-2 scatter | scatter kind gets a `category` x axis (Chart.js 4.4.5 forces `linear`, where named groups have no position) | Hoot *a scatter chart draws one point per group, on axes, with tooltips* (4 points), *... split in series ...*; same tour, scatter steps (4 points, tooltip) |
| O-1 currency label | `_currency_unit()`: one currency read -> that currency; several -> company label + warning; none -> company | `TestDisplay.test_records_all_in_another_currency_are_labelled_with_it`, `test_a_split_chart_in_another_currency_is_labelled_with_it` (+3 guards) |
| O-2 Interval | `group_field_type` (non-stored, sudo metadata) + `invisible="group_field_type not in ('date', 'datetime')"` | tour `dashboard_designer_d3_interval_tour`; `TestChartKinds.test_the_form_knows_whether_the_group_by_is_a_date` |

Suites: CE and EE fresh **0 failed / 0 errors of 505**, 22/22 tours, Hoot 36/36, 0 skipped,
0 tracebacks; upgrade 1.0.0 -> 1.1.0 CE and EE **PASS (267 checks)**, suites on the upgraded
DBs 505/505; `kx_dashboard_v2_test` upgraded in place, 0 errors.

### 10.2 Every `sudo()` added in Step D3

| Where | Why |
|---|---|
| `DashboardWidget._compute_group_field_type` | reads `ttype` of the widget's own group-by field; employees and designers cannot read `ir.model.fields` (same pattern as `DashboardWidgetDrill._compute_field_type`). Returns a field type only, no record data |

### 10.3 Decisions taken inside Step D3 (for review)

- **Mixed currencies keep the company label** with the warning (unchanged behaviour); only a
  single shared currency replaces it. The selection label stays *Company currency* (screens and
  docs use it); its help text now says the records' own currency is shown when they share one.
- **One existing expectation changed on purpose**: `test_the_company_currency_on_a_monetary_measure`
  creates its records in the company currency; the old version asserted exactly O-1.
- **Capture copy still moves orders to EUR** (one currency on every slide, unchanged slides stay
  valid). The demo DB itself keeps USD orders, so its money widgets now read `$`.
- **Listing**: recaptured drill-dates, click-through, overview.gif (wrong kinds), add-widget
  (Interval), chart-shapes and board-list (Sales Trends gained the scatter widget); added slide
  `scatter`; feature 1 names all nine chart kinds, so the manifest's "nine charts" is now true.
  The pie drill (Customers by country > city) is fixed but not shown on a slide.

### 10.4 Listing check

Pinned generator, 82/82 assets, re-run byte-identical; `local_canvas_check.py` on the capture
copy (8340): **PASS** (30/30 slides forward, 29/29 back, 86/86 images, 0 JS errors). Every
recaptured still and all 10 GIF frames looked at.

## 11. Step D4 (2026-10-21): the widget form in the dashboard's dialog

Version stays **19.0.1.1.0** (unreleased). Details, measurements, before/after runs and commands
in TESTING_LOG "Step D4"; screenshots in `listing_check/widget_form_fix/`.

### 11.1 What changed and what proves it

| Finding (user screenshot) | Change | Proof (fails before, passes after) |
|---|---|---|
| Edit dialog: model, group-by and date values truncated; domain editor wrapping letter by letter; rule cut | form re-laid out: What it reads + domain across the whole width; settings as single-column groups beside the preview (`col-lg-7`/`col-lg-5`, stacked below 992 px); preview sticky; Add/Edit open `size: "xl"` | tour `dashboard_designer_d4_widget_form_tour` (owner, 1366x768: `modal-xl`, three pickers >= 300 px and not overflowing, domain >= 450 px, Match line and rule one line high, preview beside); `TestWidgetFormArch` (3). Before: tour fails at the xl step; with xl alone, "model_id is 170 px wide" |
| List: "… needs at least one column" without saying where | preview: "This list has no columns yet. Add at least one column on the Columns tab below."; Columns page `autofocus` (Odoo 19 Notebook opens the default page when it turns visible) | `TestPreview.test_a_list_without_columns_says_where_to_add_them`; same tour (Appearance open, choose List -> Columns active, message shown) |

Suites: CE and EE fresh **0 failed / 0 errors of 510**, 23/23 tours, Hoot 36/36, 0 skipped,
0 tracebacks. Upgrade 1.0.0 -> 1.1.0 CE and EE **PASS (267 checks)**, suites on the upgraded DBs 510/510, 23 tours; `kx_dashboard_v2_test` upgraded in place (user server on 8340 untouched), 0 errors.

### 11.2 Checks

| Check | Result |
|---|---|
| Odoo 19 conventions | PASS - no `attrs`/`states`; `invisible`/`required` expressions kept field by field; `<list>`; `FormViewDialog` `size` validated against 19's `Dialog.props.size`; page `autofocus` read by 19's `form_compiler.compileNotebook` |
| No new `sudo()`, no `eval`/`exec`, nothing read differently | PASS - the preview check runs on the unsaved record as the user, after the save checks, inside the existing rolled-back savepoint |
| Field conditions unchanged | PASS - every field and condition of the old form is present (list-only/chart-only groups folded into one group with the same conditions per field; `list_order_desc` now `kind != 'list' or not list_order_field_id`, equal to the old nested condition) |
| Strings | `.pot` 599 msgids (+1) |
| Existing tests | none changed or weakened |
| Listing | add-widget, kpi-target and overview.gif (every image showing the dialog) recaptured from a fresh-seeded capture copy on 8342, each looked at; shots.json + manifest.json rewritten; index.html byte-identical; local canvas check PASS |

### 11.3 Decisions taken inside Step D4 (for review)

- **What it reads spans the whole form** rather than the settings column: in the 1140 px dialog a
  column-wide domain editor (~630 px) still shortened Odoo's operator ("is e…"); full width shows
  "Status / is equal to / Sales Order" whole. The preview therefore starts beside *What it
  shows*, not at the top.
- **Below 992 px Odoo's own rule editor still shortens long operator names** (its fixed column
  ratio); not overridden - core layout, no CSS against core class names.
- **The x2many dialog** (dashboard form > Widgets) stays Odoo's default size; the single-column
  layout keeps it readable.
- **The capture copy was seeded fresh**, because the user is editing `kx_dashboard_v2_test`.

---

## 12. Menu visibility fix (2026-10-21): the menu reaches everyone who may open the dashboard

Version stays **19.0.1.1.0** (unreleased). Runs and figures in TESTING_LOG "Menu visibility fix".

**Defect (user report).** *Shown In Menu* ticked on Sales Overview, Sales Pipeline and Team
Leads Weekly, but no menu for admin (Morgan Ellery): each menu's `group_ids` was the audience
groups only (decision 3), so administrators, owner and editors outside the group and people
shared with by name (Uma) could open the dashboard but never saw its menu. Reproduced on a copy
of `kx_dashboard_v2_test` with the pre-fix code (admin `load_menus`: none of the three).

### 12.1 What changed

| Where | Change |
|---|---|
| `dashboard.board.menu_group_id` (new, readonly, `copy=False`, in `MENU_STATE_FIELDS`) | one hidden `res.groups` per published dashboard: **no privilege** (Odoo 19's `res_user_group_ids` widget lists privilege-less groups only under *Extra Rights* in developer mode - verified in `web/static/src/webclient/res_user_group_ids_field/res_user_group_ids_field.js`), no implied groups, no ACL, no rule, no view: it grants the menu and nothing else |
| `_menu_members()` | active internal (`share = False`) users among owner, editors, named people; for a dashboard with a company also the members of the audience groups and of Dashboard Administrator; always filtered on access to the dashboard's company (`company_ids`) |
| `_menu_groups()` | empty audience: `base.group_user` (unchanged); no company: audience groups ∪ Dashboard Administrator ∪ menu group; one company: the menu group alone (a group's members may lack the company) |
| `_sync_menu()` / `_sync_menu_group()` | idempotent: writes the action, menu and group only where something differs (every menu write clears every worker's caches); clears the registry cache when membership changed, because `load_menus` and `_get_group_ids` are cached per user and `res.groups.write(user_ids)` invalidates neither |
| `write()` | `user_id`, `editor_ids`, `company_id` added to `MENU_SYNC_FIELDS`; narrowing to named people no longer unpublishes |
| `action_publish_menu` | the users-only refusal is gone |
| `_drop_menu()` (unpublish, delete, uninstall hook) | also unlinks the menu group |
| `_check_audience_groups` (constraint) + string domain on `group_ids` | a menu group can never be an audience (picker hides them; RPC refused) |
| `models/res_users.py` (new): `res.users` create/write (`active`, `group_ids`, `company_ids`, `company_id`, `share`), `res.groups` create/write (`user_ids`, `all_user_ids`, `implied_ids`, `implied_by_ids`)/unlink | call `_sync_published_menus()` after Odoo's own work. `res.groups.dashboard_menu_board_ids`: column-less inverse for the picker domain (`bypass_search_access`) |
| `_sync_published_menus()` + `data/dashboard_menu_sync.xml` (`<function>`, every install/update) + post-migrate **M12** | re-sync of every published menu: repairs 1.0.0 menus and menus published by the pre-fix 1.1.0 code (same version number, so a migration script would not run) |
| `_compute_menu_visibility_warning` | replaced: the step-B warning (owner/editors outside the groups) no longer applies. The only gap left is the kept behaviour of "everyone in the company" dashboards (menu = every internal user): warns with a **count** of internal users without access to that company, only when there are some. **Show In Menu** asks for confirmation then |
| `_onchange_audience_menu` | removed (narrowing no longer takes the dashboard out of the menu) |

### 12.2 Decisions taken (for review)

1. **Lapsed editors keep the menu.** The read rule names editors whatever their role, so an
   editor who lost the Designer role can still open the dashboard; "exactly who may open it"
   keeps their menu. The re-sync runs on the role change (it matters for the Dashboard
   Administrator role, which is lost with the menu of dashboards outside one's audience).
2. **Companies.** "Access to the dashboard's company" = the company is in the user's allowed
   companies. The menu is not company-switcher aware (Odoo menus never are): a user allowed in
   company B but working in A sees a B dashboard's menu and opens it after switching. Documented.
3. **B6 exception.** `_inherit` of `res.users` and `res.groups` (write/create/unlink, post-super,
   re-sync only) - the first core-model extension in this module. Required by the orchestrator's
   "sync when a user loses the role or is archived"; no behaviour of Odoo is changed, no field is
   stored on a core table, nothing is granted. A global `base` override would still be refused.
4. **Archived dashboards keep their group** (menu inactive); unpublish/delete removes it.
5. **Hand edits are undone.** Adding someone to a menu group (developer mode, group form, RPC)
   triggers the re-sync, which writes the computed membership back.

### 12.3 Checks

| Check | Result |
|---|---|
| Per role, via `load_menus` as the user | admin, dashboard admin, owner and editor outside the group, user shared by name, group member: visible; no access, other designer, other company, in the group but other company, portal: not visible (`TestMenuPerRole`, 8) |
| Sync on every change | owner, editors, people, groups, company, publish/unpublish, archive, delete, copy, import, Designer/Administrator role loss, archived user, user turned portal, new user, group joined/left from either side, implied group, company access, deleted audience group, hand edits, deleted menu group, repair of a pre-fix menu, idempotent re-sync (`TestMenuSync`, 23) |
| Tours | owner (outside DD Sales) and user by name find the menu in the navbar; outsider does not; the user form (no debug) does not list the menu group (`TestMenuTours`, 3; `dashboard_designer_owner_tour` changed) |
| Fails before | the new tests against the pre-fix code: 13 failed + 19 errors of 35; the outsider tour and two group-membership guards pass before and after |
| Upgrade test | `assert_110.py` M12 checks (menu groups, menu-group shape, admin/reader/promoted designer/outsider per `load_menus`, 1.0.0 hid D1 from its owner, idempotent re-sync, sharing by name after the upgrade); `uninstall_check.py` also checks no menu group is left |
| No new `eval`/`exec`/`safe_eval`; no viewer's data read with sudo | PASS - sudo only for membership and the module's own menu records |
