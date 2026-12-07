# Change & Independence Review - kx_equipment_request

_Before: the vendor module. After: the KoderXpert rebuild. Generated 2026-10-14 from `review/independence.json` + `review/review-content.json`._

|  | Before (vendor) | After (KoderXpert) |
| --- | --- | --- |
| Module directory | hr_it_operations | kx_equipment_request |
| Manifest name | Equipment Request & IT Operations | Equipment Requests and Handover |
| Author | Probuse Consulting Service Pvt. Ltd. | Koderxpert Technologies Private Limited |
| License | Other proprietary | OPL-1 |
| Manifest version | 8.7.1 | 19.0.1.0.0 |
| Odoo series | 8.7 (declared) | 19.0 (declared) |
| Depends | stock, hr_expense | hr_maintenance, stock, hr_expense |
| Source files | 10 | 40 |
| Source lines | 913 | 3976 |
| Models declared | 3 | 6 |
| Reviewed on | 2026-10-14 | 2026-10-14 |

**Scan verdict: BLOCKED**

> Every FAIL and REVIEW below has to be either fixed in the module or justified in section 8 before this module ships.


## 1. Summary

The vendor module (Probuse 'Equipment Request & IT Operations', manifest version 8.7.1, 'Other proprietary', depends stock + hr_expense) lets an employee raise one request flagged hardware or software with a list of products, passes it through a department approval and then an HR approval, after which a stock user creates an internal transfer for the products; separately, HR can generate expense lines for 'damage' on the employee's behalf, and a PDF prints the request. Its transitions are guarded only by hidden buttons, every internal user gets full rights on the request and read access to all stock transfers, and several steps no longer work on 17.0 (an employee rule on a field nothing fills, old-API tracking). KX keeps only the problem - an employee asks for equipment and someone approves and hands it over - and rebuilds it as a request-and-handover layer in front of Odoo 19's own equipment register (hr_maintenance): one approval by the reporting manager (derived through hr.employee.public, switchable per company) with officers as fallback and no self-approval for anyone; lines of three kinds fulfilled differently - a specific free unit from the core register assigned through core's own assignment fields (live free-unit check, serial search, warranty / open-repair warning), stock items issued on one confirmed, company-correct internal transfer with backorder and cancel handling, access marked provided; replacement of a held unit (damaged -> core corrective maintenance request, lost -> archived, upgrade -> back to the pool); receipt confirmation and a handover form with signature lines; handover to-dos routed to the category's responsible technician; a per-company policy record the module administrator edits without Settings rights; 'Log Repair Expense' on the core maintenance request pre-filling a normal core expense; and an analysis view. The two modules share no model, field, method, class, XML id, file path, comment, asset or CSV label (G3, G4, G6, G7 pass). The scan flags one two-word string, 'Equipment Requests' - the plain name of the object and the module's own title - and one file pair, security/security.xml against the vendor's security file, whose overlap is ir.rule XML grammar that 82 of 102 unrelated Odoo 19 core rule files match at least as closely (review/g8_core_control.txt). Structural similarity to the vendor is lower than to two of the four unrelated core baselines (G9 lift 0.81). Scan verdict: BLOCKED on G5 and G8. Reviewer reading: REVIEW (justified) - section 8 explains both; nothing was renamed or resplit to move a number.


## 2. How this rebuild was done

| Step | Record | Notes |
| --- | --- | --- |
| Vendor source opened | 2026-10-14 | read once by the stage 1 (extract) agent for dev_docs/kx_equipment_request/spec.md, SECURITY_NOTES.md and ENHANCEMENT_IDEAS.md (Phase 0 + 1 only) |
| Vendor source closed | 2026-10-14 | closed after the three documents were written. The stage 2 (build + test) agent was a separate session that never opened, listed or grepped the vendor directory (MIGRATION_RUN_LOG.md, stage 2 entry) and built from the three documents only. The vendor directory was reopened only by this stage 3 agent, for this scan and the parity rows below, after the build was frozen; no module code was changed after the scan (stage 3 touched only README.md, review/, docs/banner/ and static/description/). |
| Built from | dev_docs/kx_equipment_request/spec.md, dev_docs/kx_equipment_request/SECURITY_NOTES.md, dev_docs/kx_equipment_request/ENHANCEMENT_IDEAS.md | the build reads these, never the vendor tree |
| Target Odoo series | 19.0 | per the KX manifest |
| Vendor Odoo series | 8.7 | manifest version key '8.7.1' |

Vendor series: the manifest key is '8.7.1', which the scan reads as '8.7' because it names no Odoo series. Resolved from evidence (spec.md section 0): a stale __openerp__.py beside the manifest (OpenERP era), decimal_precision imports (gone after 13.0), @api.one / @api.multi decorators (removed in 13.0), a name_get override (not called from 17.0), attrs= and <tree> in the views, a div.oe_chatter, while visibility uses 17.0 inline invisible= expressions. Conclusion: 8.0-era code hand-patched to load on 17.0, matching the folder it came from ('17 new just code'). The batch table proposed kx_it_operations - the vendor's technical name with the prefix swapped - and stage 1 rejected it for kx_equipment_request before anything was built (spec.md, 'Name'). The scan was re-run after the listing assets, logo and banner were added (result unchanged), and a SHA-256 comparison of every file in both trees (including the vendor's description page, backup files and the KX images) found 0 identical files.


## 3. Version migration - changes that are not ours to claim

The vendor module targets **Odoo 8.7** and this module targets **Odoo 19.0**. Some differences below exist only because the framework changed between those releases. They are listed here so they are not counted as KoderXpert enhancements - and so that the reverse mistake is caught too: vendor-era syntax surviving in the KX module would mean a file was carried over rather than rebuilt.


### 3.1 Vendor-era syntax found in the vendor module

| Pattern | Removed in | Occurrences | What the KX module must do instead |
| --- | --- | --- | --- |
| py_api_one_multi | 13.0 | 13 in 1 file(s) | @api.one / @api.multi were removed in 13.0 |
| py_decimal_precision | 13.0 | 4 in 1 file(s) | dp.get_precision was replaced by digits="Product Price" style declarations |
| py_name_get | 17.0 | 1 in 1 file(s) | name_get() was replaced by the _compute_display_name compute in 17.0 |
| xml_attrs | 17.0 | 2 in 1 file(s) | attrs= was removed in 17.0; put invisible/readonly/required directly on the node as a python expression |
| xml_chatter_div | 18.0 | 1 in 1 file(s) | the chatter is the <chatter/> tag from 18.0, not a div.oe_chatter |
| xml_tree_tag | 18.0 | 4 in 1 file(s) | the list view root tag is <list> from 18.0; <tree> is the vendor era |
| xml_view_mode_tree | 18.0 | 4 in 1 file(s) | view_mode should read list,form on 18.0+ |


### 3.2 Vendor-era syntax surviving in the KX module

None. No error-severity vendor-era pattern survives in the KX module.


### 3.3 Migration decisions taken

| Area | Vendor approach (8.7) | KX approach (19.0) | Why |
| --- | --- | --- | --- |
| Where equipment lives | no equipment register: 'equipment' is a product on a transfer; core maintenance was not a dependency | units come from the core register (maintenance.equipment) and are assigned through hr_maintenance's own fields equipment_assign_to / employee_id / assign_date (models/equipment_request_line.py:363-404) | in 19.0 the equipment register and its employee assignment are core (hr_maintenance auto-installs with hr + maintenance); rebuilding a parallel register would duplicate it |
| Storable products and units | product type 'product', purchase unit / UoM category defaults | stock lines require is_storable products; the unit defaults from uom_id (models/equipment_request_line.py:114-118, 207-229) | 19.0 dropped the 'product' type (is_storable on consumables) and UoM categories / uom_po_id |
| Stock moves | moves created with a name and left in draft | moves without a name on one picking, then action_confirm (models/equipment_request.py:517-548) | stock.move.name is no longer required in 19.0; the picking API confirms explicitly |
| Expense fields | unit price used as the total, 17.0-era states | the module never writes amounts or states; it pre-fills a draft through the form context (models/maintenance_request.py:33-60) | 19.0 hr.expense uses price_unit / quantity / total_amount_currency and approval_state |
| Employee data | an employee code field and the work address as transfer partner | work_contact_id as partner; department from the employee (stored on hr.version in 19.0); reporting line read through hr.employee.public (models/hr_employee.py:24-38) | 19.0 has no address_home_id, keeps department/job on hr.version and restricts hr.employee details to HR |
| Groups | res.groups with category_id | res.groups.privilege + groups with privilege_id, user_ids (security/security.xml:3-24) | 19.0 group shape |
| Views, display name, report | <tree>, attrs=, div.oe_chatter, name_get, view_mode tree,form, report under <openerp> with the container inside the layout | <list>, inline invisible/readonly, <chatter/>, _compute_display_name, list,kanban,form, ir.actions.report with web.html_container around web.external_layout (report/handover_report.xml) | 18.0+ view grammar; name_get removed in 17.0 |
| create / defaults | single-record create, employee default searched with limit 1 and no company | @api.model_create_multi with a sequence (models/equipment_request.py:239-260), callable date default, employee default from the current company | batch create is the 19.0 API |


## 4. Feature parity - before vs after

| Capability | Vendor (before) | KoderXpert (after) | Status | Note |
| --- | --- | --- | --- | --- |
| Employee raises an equipment request | yes; one request typed hardware or software with product lines | yes; each line has its own kind (register equipment / stock item / access or software), reason and Needed By date required at submit | Improved | E3, S3 |
| Approval | department approval then HR approval, both only hidden buttons | one approval by the reporting manager (employee manager, else department manager) or an officer; never the requester; checked on the server; the policy can switch approval off per company | Improved | E1, E7, E11, S2, S4 |
| Refuse / reject | two look-alike states, no reason asked | one Refused state with a mandatory reason posted on the request; Reset to Draft clears the decision trail | Improved | E13, S16 |
| Issue items from stock | a stock user creates an internal transfer (draft, any company's operation type) | one confirmed internal transfer with the policy's company-correct operation type and locations, partner = employee's work contact; lines fulfilled from the quantity moved; backorder and cancellation handled; needs Inventory User | Improved | E5, S6-S9 |
| Damage handling | HR generates expense lines for damage on the employee's behalf | a line can replace a held unit as damaged (core corrective maintenance request raised), lost (archived after confirmation) or upgrade (back to the pool); repair costs logged by the employee through a pre-filled normal expense from the maintenance request | Improved | E4, E10, S10 |
| Printed document | PDF of the request with audit dates | handover form: items handed over with model and serial, items taken back, receipt stamp, signature lines | Improved | E6, S17 |
| Separate top-level menu | its own 'Equipments' menu tree with one list per approval stage | not built: menus sit inside the core Maintenance app next to the equipment register | Deliberately dropped | spec section 5 |
| Second (HR) approval stage | yes | not built: one decision by the reporting line, with officers as fallback | Deliberately dropped | no customer workflow needed two sign-offs for a mouse; the policy toggle covers the opposite case |
| Expenses created by HR for the employee | yes, without receipt or state check | not built: the module never creates expenses; core expense approval does its job | Deliberately dropped | S10, spec section 10 |
| Portal mixin on the request | inherited, unused | not built | Deliberately dropped | S19 |
| Assign a specific register unit (serial, model) to the employee | no | yes, through core assignment fields, with live free-unit check, serial search and warranty / open-repair warning | New in KX | E2, E19 |
| Receipt confirmation, handover to-dos, availability hint, per-company policy, analysis, employee / equipment / transfer links | no | yes | New in KX | E6, E8, E9, E11, E12 |

Tally: Deliberately dropped 4, Improved 6, New in KX 2.


## 5. Enhancements over the vendor module

| Enhancement | What it does | Where it lives |
| --- | --- | --- |
| Rights checked on the server for every step, no self-approval | Submit, approve, refuse, fulfil, cancel, reset and confirm receipt each check the caller in Python; the requester (as employee or creator) can never decide, whatever their group; workflow and decision fields cannot be written directly (fixes S1-S4). | models/equipment_request.py:199-237 (_is_requester, _may_decide, _may_cancel, _check_officer), 262-293 (write guard, unlink rule), 357-369 (_check_decider); tests/test_access.py (9), tests/test_request_workflow.py test_nobody_approves_their_own_request, test_workflow_fields_are_not_editable |
| Stock issue that is company-correct and confirmed | One internal transfer per request from the company's policy (operation type, source, 'Issued to employees' destination created once), confirmed, partner = employee's work contact; lines follow the quantity actually moved, backorders keep the request open, cancellation returns lines to Pending (fixes S6-S9). | models/equipment_request.py:517-573 (action_issue_stock, _sync_delivery); models/stock_move.py:11-32; models/equipment_request_policy.py:81-132; tests/test_stock_issue.py (9) |
| Replacement instead of a damage flag | A line can name a unit the employee holds and why it is replaced; on handover the old unit is unassigned and, by reason, sent to repair through a core corrective maintenance request, archived after confirmation, or returned to the pool. | models/equipment_request_line.py:231-242 (_check_replaced_unit_held), 363-439 (_assign_unit, _take_back); tests/test_handover.py test_replacing_a_damaged_unit_raises_a_repair, test_replacing_a_lost_unit_archives_it_after_confirmation, test_upgrade_returns_the_old_unit_to_the_pool |
| Repair expenses through core expense approval | 'Log Repair Expense' on a maintenance request opens a normal expense pre-filled with the employee, description and link; totals on the request and the equipment follow the reader's expense rights (fixes S10). | models/maintenance_request.py:19-67; models/maintenance_equipment.py:27-46; models/hr_expense.py; tests/test_repair_expense.py |
| Mandatory reasons and partial completion | Refusal and Not Provided ask for a reason posted on the request; a request completes when every line is Fulfilled or Not Provided (fixes S16; E13, E14). | wizard/request_refuse_wizard.py, wizard/line_outcome_wizard.py; models/equipment_request.py:415-431; models/equipment_request_line.py:336-361 |


## 6. New features with no vendor equivalent

| Feature | What it does | Where it lives |
| --- | --- | --- |
| Fulfil from the core equipment register | The Hand Over dialog offers only free units of the line's category in the request's company, finds them by name or serial, shows model / serial / location and warns about expired warranty or open repairs; the assignment is re-checked against the live register. | wizard/unit_assign_wizard.py:33-57; models/equipment_request_line.py:180-190 (_free_unit_domain), 363-404; tests/test_handover.py test_unit_is_assigned_through_core_fields, test_only_free_units_of_the_category |
| Receipt confirmation and handover form | The employee (or an officer on behalf of an employee without login) confirms receipt; the handover form lists items with snapshots of name, model and serial at handover, items taken back and signature lines. | models/equipment_request.py:481-511; report/handover_report.xml; tests/test_handover.py test_receipt_on_behalf_of_an_employee_without_login, test_handover_form_lists_given_and_returned_items |
| Reporting-line approver and routed handover to-dos | The approver is derived from the employee's manager, else the department manager, read through hr.employee.public and stored for record rules; after approval one to-do goes to each category responsible, else the policy's default IT contact. | models/hr_employee.py:24-38; models/equipment_request.py:123-127, 381-399; tests/test_request_workflow.py test_manager_approves_and_handover_todos_are_routed |
| Per-company policy without Settings rights | Manager approval on/off, stock operation type and locations, default IT contact, on a record the module administrator edits. | models/equipment_request_policy.py; views/equipment_request_policy_views.xml; tests/test_request_workflow.py test_policy_is_for_administrators_without_settings_rights |
| Availability hint and analysis | Each line shows free register units or on-hand quantity; officers get a pivot/graph of items by department, type, category, month and days to deliver. | models/equipment_request_line.py:156-178; views/equipment_request_line_views.xml (analysis views) |


## 7. Independence evidence

| Gate | Result | What the scan measured |
| --- | --- | --- |
| G1 - Module technical name is kx_<feature> | PASS | directory is 'kx_equipment_request' |
| G2 - No kx/ks fragment inside identifiers or file names | PASS | 0 leaked identifier(s) |
| G3 - No non-standard identifier shared with the vendor | PASS | none |
| G4 - No non-skeleton file path shared with the vendor | PASS | 0 shared path(s) |
| G5 - No user-facing string survives verbatim | **FAIL** | 1 shared string(s) |
| G6 - No comment survives verbatim | PASS | 0 shared comment(s) |
| G7 - No asset shares a content hash with the vendor | PASS | 0 identical asset(s) |
| G8 - No file pair above the verbatim near-duplicate band | **FAIL** | 1 pair(s) >= 0.25, 16 flagged for review (unrelated-addon control: 17 - see references/plagiarism.md 12.1, this gate still has no usable control and a G8-only BLOCKED is unproven) |
| G9 - Structural similarity is no higher than to unrelated addons | PASS | vendor 0.347 vs control max 0.429 (lift 0.81, limit 1.60) |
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

Standard Odoo vocabulary is excluded from these counts - 5344 names, taken from the built-in list plus every identifier used by the control addons.

Both modules inherit: `hr.expense`, `mail.activity.mixin`, `mail.thread`, `stock.picking`. Inheriting the same core model is expected when two modules solve the same problem and is not evidence of copying.


### 7.2 Shared file paths, strings and comments

| Check | Count | Detail |
| --- | --- | --- |
| Non-skeleton file paths in both | 0 | none |
| User-facing strings verbatim in both | 1 | equipment requests |
| Comments verbatim in both | 0 | none |
| Access-rule labels in both | 0 | none |
| Assets with an identical content hash | 0 | none |


### 7.3 Near-duplicate scan

Winnowed 9-token fingerprints, window 4. *Verbatim* keeps identifiers and string content, so it catches a literal copy. *Structural* blanks every name that is not Odoo or Python vocabulary, so it catches a copy whose identifiers were renamed.

| Kind | KX file | Vendor file | Containment | Band | KX lines |
| --- | --- | --- | --- | --- | --- |
| verbatim | security/security.xml | security/hr_it_operation_security.xml | 0.386 | high | 1-22, 28-64, 68-94, 98-102 |
| verbatim | wizard/request_refuse_wizard_views.xml | views/hr_it_operations.xml | 0.200 | investigate | 1-6, 12-15 |
| verbatim | views/stock_picking_views.xml | views/hr_it_operations.xml | 0.185 | investigate | 1-7 |
| verbatim | views/hr_employee_views.xml | views/hr_it_operations.xml | 0.159 | investigate | 1-9 |
| verbatim | views/equipment_request_policy_views.xml | views/hr_it_operations.xml | 0.131 | investigate | 1-11, 25-25, 35-42, 48-54 |
| verbatim | report/handover_report.xml | report/hr_it_operation_report.xml | 0.130 | investigate | 1-14, 19-19, 29-31, 36-40, 55-69 |
| verbatim | security/ir.model.access.csv | security/ir.model.access.csv | 0.128 | investigate | 1-1 |
| verbatim | wizard/line_outcome_wizard_views.xml | views/hr_it_operations.xml | 0.118 | investigate | 1-9, 28-31 |
| verbatim | views/equipment_request_views.xml | views/hr_it_operations.xml | 0.117 | investigate | 1-19, 23-28, 33-33, 42-42, 57-58 |
| verbatim | views/hr_expense_views.xml | views/hr_it_operations.xml | 0.115 | investigate | 1-7, 13-20 |
| verbatim | data/mail_activity_type_data.xml | views/hr_it_operations.xml | 0.110 | investigate | 1-20 |
| verbatim | data/mail_activity_type_data.xml | views/it_operations_data.xml | 0.110 | investigate | 1-20 |
| verbatim | views/equipment_request_line_views.xml | views/hr_it_operations.xml | 0.110 | investigate | 1-13, 20-24, 34-34, 38-48, 53-53 |
| verbatim | security/security.xml | views/it_operations_data.xml | 0.107 | investigate | 1-9, 14-17, 26-28, 32-34, 38-40 |
| verbatim | wizard/unit_assign_wizard_views.xml | views/hr_it_operations.xml | 0.102 | investigate | 1-8, 21-21, 37-40 |
| verbatim | views/maintenance_views.xml | views/hr_it_operations.xml | 0.101 | investigate | 1-7, 22-39, 50-50 |
| structural | security/security.xml | security/hr_it_operation_security.xml | 0.756 | high | 1-22, 27-102 |
| structural | wizard/request_refuse_wizard_views.xml | views/hr_it_operations.xml | 0.532 | investigate | 1-15 |
| structural | security/security.xml | views/it_operations_data.xml | 0.520 | investigate | 1-62, 67-92, 97-102 |
| structural | data/mail_activity_type_data.xml | report/hr_it_operation_report.xml | 0.487 | investigate | 1-21 |
| structural | data/mail_activity_type_data.xml | views/hr_it_operations.xml | 0.487 | investigate | 1-21 |
| structural | data/mail_activity_type_data.xml | views/it_operations_data.xml | 0.487 | investigate | 1-21 |
| structural | wizard/unit_assign_wizard_views.xml | views/hr_it_operations.xml | 0.471 | investigate | 1-40 |
| structural | data/mail_activity_type_data.xml | security/hr_it_operation_security.xml | 0.462 | investigate | 1-21 |
| structural | views/hr_expense_views.xml | views/hr_it_operations.xml | 0.448 | investigate | 1-23 |
| structural | views/equipment_request_views.xml | security/hr_it_operation_security.xml | 0.433 | investigate | 1-5, 24-24, 34-34, 55-66, 73-73 |
| structural | views/equipment_request_views.xml | views/it_operations_data.xml | 0.420 | investigate | 1-5, 34-34, 55-58, 63-63, 73-73 |
| structural | views/menus.xml | views/hr_it_operations.xml | 0.412 | investigate | 1-20 |
| structural | wizard/line_outcome_wizard_views.xml | views/hr_it_operations.xml | 0.400 | investigate | 1-11, 15-31 |
| structural | views/equipment_request_line_views.xml | views/hr_it_operations.xml | 0.393 | investigate | 1-34, 38-120 |
| structural | views/maintenance_views.xml | views/hr_it_operations.xml | 0.388 | investigate | 1-14, 20-44, 50-51 |
| structural | report/handover_report.xml | views/it_operations_data.xml | 0.380 | investigate | 1-11, 31-31, 36-38 |
| structural | views/equipment_request_policy_views.xml | views/it_operations_data.xml | 0.380 | investigate | 1-5, 14-15, 36-55 |
| structural | views/equipment_request_line_views.xml | views/it_operations_data.xml | 0.360 | investigate | 1-5, 11-14, 20-20, 24-24, 39-57 |


### 7.4 Convergence control

Two independent Odoo modules that solve the same problem look alike: same base classes, same view grammar, same access-rule file. The control measures how alike this module is to **unrelated** Odoo addons, so the vendor number has something to mean.

| Compared against | Structural similarity |
| --- | --- |
| Vendor module (the comparison) | 0.347 |
| fleet (control) | 0.260 |
| lunch (control) | 0.228 |
| survey (control) | 0.381 |
| sale_margin (control) | 0.429 |
| **Lift over the strongest control** | **0.81x** (limit 1.60x) |

The KX module resembles the vendor module about as much as it resembles an unrelated Odoo addon. That pattern is framework convergence, not copying.


## 8. Residual similarity and why it is unavoidable

| What is similar | Why it could not be otherwise |
| --- | --- |
| G5: the string 'Equipment Requests' | The plain English name of the object, and the first two words of the module's own title 'Equipment Requests and Handover'. KX uses it as the privilege (group section) name, the list and search view titles and the action names; the vendor uses it as its model description and in its action names. Neither Odoo core nor the vendor owns the phrase, and no other string of either module is shared (G5 counts 1: the vendor's menus, states, buttons and help texts appear nowhere in KX). Renaming the object to dodge the gate would make the product worse and is what section 8 of the skill forbids. |
| G8: security/security.xml against the vendor's security file (containment 0.386, high band) | Both files declare groups and ir.rule records; the shared fingerprints are the record grammar (<record model="ir.rule">, name, model_id, domain_force, groups eval, the global multi-company rule pattern). The content differs: KX uses the 19.0 privilege shape, an Officer/Administrator pair implying Equipment Manager, and rules on the stored approver, employee user and creator; the vendor has a department-manager group and three unrestricted (1,'=',1) rules. review/g8_core_control.txt scores the KX file against every Odoo 19 Community security file containing an ir.rule with the scanner's own tokeniser: 82 of 102 reach the high band and five unrelated core files score higher than the vendor (sms 0.587, website_event_booth 0.571, l10n_my_edi 0.553, hr_fleet 0.534, l10n_id_efaktur_coretax 0.531). The scanner itself notes the G8 control for this gate is unusable (17 unrelated-addon pairs flagged). |
| G8 'investigate' band (0.10-0.20): KX XML views and data against the vendor's single view file | Below the high band. Every pair matches the XML prolog, <odoo>/<record model="ir.ui.view">/<field name="arch" type="xml"> skeleton and action boilerplate; the vendor has one 238-line view file and KX has ten view/data files, so the same skeleton pairs ten times. No view id, field name, button or label is shared (G3, G5). |
| Shared inherited models: mail.thread, mail.activity.mixin, stock.picking, hr.expense | Declared in spec section 9: every approvable HR document in core uses the mail mixins; stock.picking and hr.expense get a back-link to the document that produced them, which is how core links documents. KX does not inherit portal.mixin (vendor does) and adds hr.mixin, hr.employee, maintenance.equipment, maintenance.request and stock.move. |


## 9. Security and quality delta

| Signal | Vendor | KX | Reading |
| --- | --- | --- | --- |
| bare_except | 0 | 0 | same |
| hardcoded_secret | 0 | 0 | same |
| raw_sql_format | 0 | 0 | same |
| sudo | 1 | 29 | worse - explain |
| t_raw | 0 | 0 | same |

These are counted occurrences, not an audit. `sudo` is not a defect by itself; a large jump either way is what deserves a sentence.

| Issue found in the vendor module | How the KX module handles it |
| --- | --- |
| S1 - every internal user has full CRUD on requests, lines and damage lines; approved requests deletable | employees write only their own Draft requests; only Draft/Cancelled deletable, enforced in Python (models/equipment_request.py:282-287); tests/test_access.py test_delete_only_drafts_and_cancelled |
| S2 - no transition checks its caller; self-approval over RPC | every transition checks in Python; nobody decides their own request (tests/test_request_workflow.py test_nobody_approves_their_own_request) |
| S3/S4 - employee rule on a never-filled, user-editable field; unrestricted rules for managers, HR and stock users | rules on the stored employee user, creator and computed approver; officers see all by group within allowed companies (security/security.xml) |
| S6 - read access to all stock transfers and moves for every internal user | no rights on core stock models; transfer fields carry groups=stock.group_stock_user, the count is a read-only elevated count |
| S7-S9 - operation type from any company, wrong partner, draft moves, empty products | policy per company with check_company, work contact as partner, picking confirmed, storable product and quantity > 0 required |
| S10 - expenses generated by HR without receipt, unit price as total | the module never creates expenses; Log Repair Expense pre-fills a normal core expense |
| S11-S20 - email-type chatter posts, dead tracking/subtypes, redeclared magic fields, wrong UoM default, multi-company employee default, duplicate states, inverted report wrapper, backup files, unused portal mixin, sudo read of an action | internal notes + field tracking, no dead subtypes or magic-field redeclarations, UoM from the product, current-company employee, one Refused state, correct report wrapper, no backup files, no portal mixin, actions via _for_xml_id |


## 10. Before / after screenshots

### Overview GIF: one request from Oscar Lind's Submit to his Received ribbon: Greta Holm approves, IT hands over phone PH-3002, issues the stock items on one transfer, marks the CRM licence provided and validates the transfer in Inventory, Oscar confirms receipt

| Before (vendor 8.7) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor is 8.0-era code patched to 17.0 (decimal_precision, @api.one/@api.multi, attrs=) and cannot be installed on the 19.0 review server; no 17.0 instance exists on this machine_ | ![after](../static/description/images/overview.gif) |

eq_other / eq_other_manager / eq_it, recaptured 2026-10-16 the listing skill's way (viewport 1440x1002 at device scale 2, whole browser content area cover-cropped to 1030x717; GIF 900x626 by the skill's make_gif.py) from kx_equipment_request_test_capture (DB + filestore copy of kx_equipment_request_test, prepared by dev_docs/kx_equipment_request/scripts/prepare_capture_db.py) on port 8140, then the copy was dropped; static/description/shots.json drives the capture and images/screens/manifest.json records URL, login and SHA-256 of each file

### An approved request as IT sees it: Issue Stock Items, Hand Over / Not Provided per line, availability, handover to-dos

| Before (vendor 8.7) | After (KX 19.0) |
| --- | --- |
| _not captured - as above_ | ![after](../static/description/images/screens/it-02-to-fulfil-form.png) |

eq_it, capture copy on port 8140

### Delivered request: new laptop handed over, damaged one taken back

| Before (vendor 8.7) | After (KX 19.0) |
| --- | --- |
| _not captured - as above (the vendor has no register units or replacement)_ | ![after](../static/description/images/screens/it-06-delivered-with-replacement.png) |

eq_it

### The reporting manager deciding a request: Approve / Refuse, no fulfilment buttons

| Before (vendor 8.7) | After (KX 19.0) |
| --- | --- |
| _not captured - as above_ | ![after](../static/description/images/screens/manager-01-to-approve.png) |

eq_manager

### Handover form (HTML render of the PDF), with the fictional Northbeam Analytics logo set in the capture copy; no post-edit

| Before (vendor 8.7) | After (KX 19.0) |
| --- | --- |
| _not captured - as above_ | ![after](../static/description/images/screens/employee-06-handover-form.png) |

eq_dev

### Equipment Request Policy edited by the module administrator without Settings rights

| Before (vendor 8.7) | After (KX 19.0) |
| --- | --- |
| _not captured - as above (the vendor has no configuration)_ | ![after](../static/description/images/screens/admin-01-policy.png) |

eq_admin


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
| Reviewer | Claude (HR batch, stage 3 agent) for Nikunj L, KoderXpert |
| Date | 2026-10-14 |
| Scan verdict | BLOCKED |

---

_Section 7 is generated from `independence.json`; re-run `scan_independence.py` and re-render after any change to either module. A clean scan is evidence, not a guarantee - independence comes from the clean-room process, and the scan only checks that the process held._
