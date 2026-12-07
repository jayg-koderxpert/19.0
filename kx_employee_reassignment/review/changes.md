# Change & Independence Review - kx_employee_reassignment

_Before: the vendor module. After: the KoderXpert rebuild. Generated 2026-10-14 from `review/independence.json` + `review/review-content.json`._

|  | Before (vendor) | After (KoderXpert) |
| --- | --- | --- |
| Module directory | hr_employee_transfer | kx_employee_reassignment |
| Manifest name | Open HRMS Branch Transfer | Employee Transfers |
| Author | Cybrosys Techno solutions,Open HRMS | Koderxpert Technologies Private Limited |
| License | LGPL-3 | OPL-1 |
| Manifest version | 17.0.1.0.0 | 19.0.1.0.0 |
| Odoo series | 17.0 (declared) | 19.0 (declared) |
| Depends | hr, hr_contract | hr |
| Source files | 9 | 26 |
| Source lines | 450 | 2646 |
| Models declared | 1 | 3 |
| Reviewed on | 2026-10-14 | 2026-10-14 |

**Scan verdict: BLOCKED**

> Every FAIL and REVIEW below has to be either fixed in the module or justified in section 8 before this module ships.


## 1. Summary

The vendor module (Open HRMS / Cybrosys 'Branch Transfer', 17.0, LGPL-3) moves one employee to another company: an HR manager raises a transfer with a date and a note, confirms it, and a user allowed in the destination company 'receives' it, which copies five personal fields into a new employee there, ends every open 17.0 contract on today's date, archives the old employee and opens a blank contract form whose save completes the transfer. It does not handle moves inside a company, checks nothing on the server, adds a global employee rule restricted to the current company and gives HR managers write access to companies. KX keeps only the idea - a recorded transfer of a person to another post - and rebuilds it on Odoo 19's own building blocks: one transfer document (Draft, Submitted, Approved, Done, plus Refused / Cancelled / Back to Draft) whose kind is computed; internal moves become a dated employee version through core create_version; company and branch transfers close the old employee the day before with a country-free 'Transfer' departure and open a new employee in the destination carrying identity, private data, photo, tags, shared bank accounts, user, badge and PIN, with past versions left on the company where they happened; a frozen From side readable by a destination administrator who has no access to the source; server-side rights with no self-approval; future-dated transfers carried out by a daily job in per-transfer savepoints; approval warnings, a printable letter and an analysis view. The two modules share no model, field, method, class, comment, asset or CSV label. The scan flags two XML ids and two file paths that both follow Odoo's '<model noun>_view_<type>' / '<model noun>_views.xml' convention for a model about an 'employee transfer' (core hr_skills names hr.employee.skill views 'employee_skill_view_form' the same way), the model's own two-word description 'Employee Transfer', and file pairs whose overlap is the ir.rule and ir.ui.view XML skeleton. Scan verdict: BLOCKED on G3, G4, G5 and G8. Reviewer reading: REVIEW (justified) - each finding is Odoo's naming convention for this domain noun or Odoo record grammar that unrelated core files match as closely or more closely (section 8, review/g8_core_control.txt); G1, G2, G6, G7, G9 (lift 1.17) and G10 pass, and nothing was renamed or resplit to move a number.


## 2. How this rebuild was done

| Step | Record | Notes |
| --- | --- | --- |
| Vendor source opened | 2026-10-14 | read once by the stage 1 (extract) agent for dev_docs/kx_employee_reassignment/spec.md, SECURITY_NOTES.md and ENHANCEMENT_IDEAS.md (Phase 0 + 1 only) |
| Vendor source closed | 2026-10-14 | closed after the three documents were written. The stage 2 (build + test) agent was a separate session that never opened, listed or grepped the vendor directory (MIGRATION_RUN_LOG.md, stage 2 entry) and built from the three documents only. The vendor directory was reopened only by this stage 3 agent, for this scan and the parity rows below, after the build was frozen; no module code was changed after the scan (stage 3 touched only README.md, review/, docs/banner/ and static/description/). |
| Built from | dev_docs/kx_employee_reassignment/spec.md, dev_docs/kx_employee_reassignment/SECURITY_NOTES.md, dev_docs/kx_employee_reassignment/ENHANCEMENT_IDEAS.md | the build reads these, never the vendor tree |
| Target Odoo series | 19.0 | per the KX manifest |
| Vendor Odoo series | 17.0 | manifest version key '17.0.1.0.0' |

The vendor manifest declares version '17.0.1.0.0', so the series is 17.0 from the manifest itself (scan: declared); its <tree> list root and tree,form view mode confirm the era. The vendor depends on the 17.0 contracts app (hr_contract), which no longer exists in 19.0, so it cannot be installed on this server. spec.md section 0 records that no code, label, identifier, menu name, help text or state name was transcribed; the module name was changed from the batch table's kx_employee_transfer (the vendor's technical name with a kx_ prefix) to kx_employee_reassignment before the build. The model name hr.employee.transfer, its file name and its view ids were chosen by the stage 2 agent from the spec's instruction to use the domain word 'transfer' in the hr. namespace.


## 3. Version migration - changes that are not ours to claim

The vendor module targets **Odoo 17.0** and this module targets **Odoo 19.0**. Some differences below exist only because the framework changed between those releases. They are listed here so they are not counted as KoderXpert enhancements - and so that the reverse mistake is caught too: vendor-era syntax surviving in the KX module would mean a file was carried over rather than rebuilt.


### 3.1 Vendor-era syntax found in the vendor module

| Pattern | Removed in | Occurrences | What the KX module must do instead |
| --- | --- | --- | --- |
| py_create_single | - | 2 in 2 file(s) | override create with @api.model_create_multi and a vals_list signature |
| xml_tree_tag | 18.0 | 1 in 1 file(s) | the list view root tag is <list> from 18.0; <tree> is the vendor era |
| xml_view_mode_tree | 18.0 | 1 in 1 file(s) | view_mode should read list,form on 18.0+ |


### 3.2 Vendor-era syntax surviving in the KX module

None. No error-severity vendor-era pattern survives in the KX module.


### 3.3 Migration decisions taken

| Area | Vendor approach (17.0) | KX approach (19.0) | Why |
| --- | --- | --- | --- |
| Where contract data lives | the 17.0 contracts model (hr.contract): open contracts ended, a contract form opened after the move | contract dates, type and wage on hr.version; the internal move writes them on the dated version (models/employee_transfer.py:792-820), the company transfer ends the version's contract the day before through core's synced contract_date_end (models/employee_transfer.py:822-875) | hr.contract was removed in 19.0; contract terms are fields of the employee version |
| Why a company move creates a second employee | a new employee created by copying a handful of fields | a new employee in the destination company; the old one closed and archived; past versions keep their company | in 19.0 hr.version.company_id is a stored compute from the employee, so writing the company on the employee would relabel every past version; core itself advises a new employee per company (spec.md section 8) |
| Departure data | old employee archived without a reason | departure reason / date / description on the old employee's version, with a module 'Transfer' reason created without a country (data/hr_departure_reason_data.xml) | 19.0 keeps departure fields on the version, and hr.departure.reason is filtered by country unless the country is empty |
| Views | <tree> root, view_mode tree,form | <list>, list/kanban/form plus pivot/graph, <chatter/> (views/employee_transfer_views.xml) | 18.0+ view grammar |
| create override | single-record create that builds the name from the employee | @api.model_create_multi with the reference from an ir.sequence (models/employee_transfer.py:325-333, data/ir_sequence_data.xml) | batch create is the 19.0 API; a single-record override breaks imports |
| Scheduled job | none in the vendor | ir.cron with interval only, no numbercall (data/ir_cron_data.xml) | numbercall / doall no longer exist in 18.0+ (listed here only because a reader may expect a 17.0 cron) |


## 4. Feature parity - before vs after

| Capability | Vendor (before) | KoderXpert (after) | Status | Note |
| --- | --- | --- | --- | --- |
| Transfer an employee to another company or branch | yes; confirm, then a user in the destination 'receives' | yes; Submit, then an HR Administrator allowed in the destination approves; carried out at once if due, else by the daily job | Improved | section 5 |
| Effective date | a date on the form; the move happens whenever 'receive' is clicked and contracts end on today's date | the move happens on the effective date; the old contract and departure are dated the day before | Improved | S6, E4 |
| Data carried to the new employee | five personal fields | identity, private data, photo, tags, bank accounts (shared contact, not copied), user, badge and PIN, work contact details | Improved | S14, E5 |
| Old employee closed | archived; every open contract ended today | contract running the day before ended on that day, 'Transfer' departure recorded, badge/PIN/user cleared, direct reports given a replacement manager, archived, linked both ways | Improved | S5-S7, E3, E7 |
| Contract in the destination | a blank contract form must be saved to finish the transfer | optional new contract on the new employee's first version with type and wage (wage required for another currency); no follow-up form needed | Improved | S5 |
| Cancel | cancel from the confirmed state | Draft / Submitted / Approved -> Cancelled; officers their own, administrators any; Back to Draft | Improved | S15 |
| Responsible person | first employee linked to the current user | named approver (an HR Administrator of the destination) with a to-do; decisions stamped with the deciding user | Improved | S11, E9 |
| Separate employee multi-company rule and company write access for HR managers | yes | not built: core's employee rule is used and the module grants no rights on models it does not own | Deliberately dropped | S1, S2 |
| Link field on the 17.0 contract back to the transfer | yes | not built: the transfer stores its results (version or new employee) and both employees point to it | Deliberately dropped | hr.contract does not exist in 19.0 |
| Arabic translation | one .po file | not built: no translations shipped in 1.0 | Deliberately dropped | no customer asked for it |
| Internal moves (department, job, manager, location, hours, contract terms) as dated versions | no | yes, through core create_version, named after the transfer | New in KX | E2 |
| Refusal with reason, approval warnings, letter, analysis, employee smart button and links | no | yes | New in KX | E8-E11 |

Tally: Deliberately dropped 3, Improved 7, New in KX 2.


## 5. Enhancements over the vendor module

| Enhancement | What it does | Where it lives |
| --- | --- | --- |
| Rights checked on the server for every step | Submit, approve, refuse, carry out, cancel and reset each check the caller's group, company scope and that nobody decides their own transfer; workflow fields are written only by the buttons and a Done transfer is frozen (fixes S3, S4). | models/employee_transfer.py:374-414 (_check_officer, _check_decider, _check_own_or_admin), 335-362 (write guard and unlink rule); tests/test_transfer_security.py (13 tests) |
| One transaction, idempotent, never half-done | Carrying out a transfer runs in a savepoint; a failure leaves it Approved with the error posted; a Done transfer cannot be carried out again (fixes S5). | models/employee_transfer.py:763-790 (_carry_out_safely, _carry_out); tests/test_company_transfer.py test_daily_job_isolates_failures, test_archived_destination_company_fails_cleanly |
| Dates follow the transfer, not the click | The old contract and departure are dated the day before the effective date; only the contract running then is ended (fixes S6). | models/employee_transfer.py:314-323 (_contract_before), 822-875 (_carry_out_company) |
| Full carry-over with history kept | Identity, private data, photo, tags, shared bank accounts, user, badge and PIN move to the new employee; the old employee's versions keep their company (fixes S14, S7). | models/employee_transfer.py:822-938; tests/test_company_transfer.py test_company_transfer_moves_the_person_and_keeps_history |
| Checks before submit and before carrying out | Reason, approver, no rewriting history, one open transfer per person, nothing-to-change, company consistency of every destination value, user allowed in the destination, badge/PIN clash, contract starting after the date, wage for another currency (fixes S13). | models/employee_transfer.py:422-545 (_find_problems, _check_ready); tests/test_internal_move.py, tests/test_company_transfer.py |


## 6. New features with no vendor equivalent

| Feature | What it does | Where it lives |
| --- | --- | --- |
| Internal moves as dated employee versions | Department, job, title, manager, work address, location, hours and contract terms change on a version dated the effective date (or the version already on that date), named after the transfer. | models/employee_transfer.py:547-576, 792-820; tests/test_internal_move.py |
| Frozen From side readable by the receiving administrator | The source values are snapshotted at submit, so a destination HR Administrator without access to the source company can decide, and the record stays correct after the move. | models/employee_transfer.py:211-229 (_compute_snapshot, _snapshot_values); tests/test_company_transfer.py test_receiving_administrator_without_source_company |
| Daily job for future-dated transfers | Approved transfers whose date has come are carried out each night, each in its own savepoint, failures posted on the transfer. | models/employee_transfer.py:952-; data/ir_cron_data.xml |
| Approval warnings | On approval HR is told when the person manages a department or leaves direct reports without a manager. | models/employee_transfer.py:578-599 (_warnings) |
| Transfer letter, analysis and employee links | PDF letter in the destination company's layout, pivot/graph analysis, kanban by status, Transfer button, Transfers smart button and 'Transferred from / to' band on the employee. | report/transfer_letter.py, report/transfer_letter_report.xml, views/employee_transfer_views.xml:166-276, models/hr_employee.py, views/hr_employee_views.xml |


## 7. Independence evidence

| Gate | Result | What the scan measured |
| --- | --- | --- |
| G1 - Module technical name is kx_<feature> | PASS | directory is 'kx_employee_reassignment' |
| G2 - No kx/ks fragment inside identifiers or file names | PASS | 0 leaked identifier(s) |
| G3 - No non-standard identifier shared with the vendor | **FAIL** | xml_ids=2 |
| G4 - No non-skeleton file path shared with the vendor | **FAIL** | 2 shared path(s): models/employee_transfer.py, views/employee_transfer_views.xml |
| G5 - No user-facing string survives verbatim | **FAIL** | 1 shared string(s) |
| G6 - No comment survives verbatim | PASS | 0 shared comment(s) |
| G7 - No asset shares a content hash with the vendor | PASS | 0 identical asset(s) |
| G8 - No file pair above the verbatim near-duplicate band | **FAIL** | 3 pair(s) >= 0.25, 17 flagged for review (unrelated-addon control: 7 - see references/plagiarism.md 12.1, this gate still has no usable control and a G8-only BLOCKED is unproven) |
| G9 - Structural similarity is no higher than to unrelated addons | PASS | vendor 0.424 vs control max 0.363 (lift 1.17, limit 1.60) |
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
| xml_ids | 2 | employee_transfer_view_form, employee_transfer_view_search |

Standard Odoo vocabulary is excluded from these counts - 2319 names, taken from the built-in list plus every identifier used by the control addons.


### 7.2 Shared file paths, strings and comments

| Check | Count | Detail |
| --- | --- | --- |
| Non-skeleton file paths in both | 2 | models/employee_transfer.py, views/employee_transfer_views.xml |
| User-facing strings verbatim in both | 1 | employee transfer |
| Comments verbatim in both | 0 | none |
| Access-rule labels in both | 0 | none |
| Assets with an identical content hash | 0 | none |


### 7.3 Near-duplicate scan

Winnowed 9-token fingerprints, window 4. *Verbatim* keeps identifiers and string content, so it catches a literal copy. *Structural* blanks every name that is not Odoo or Python vocabulary, so it catches a copy whose identifiers were renamed.

| Kind | KX file | Vendor file | Containment | Band | KX lines |
| --- | --- | --- | --- | --- | --- |
| verbatim | security/security.xml | security/hr_contract_security.xml | 0.453 | high | 1-11 |
| verbatim | security/security.xml | security/hr_employee_security.xml | 0.439 | high | 1-11 |
| verbatim | views/employee_transfer_views.xml | views/employee_transfer_views.xml | 0.269 | high | 1-19, 28-39, 49-51, 68-73, 77-83 |
| verbatim | wizard/transfer_refusal_wizard_views.xml | views/employee_transfer_views.xml | 0.232 | investigate | 1-8, 16-16 |
| verbatim | data/hr_departure_reason_data.xml | views/employee_transfer_views.xml | 0.216 | investigate | 1-1, 5-7 |
| verbatim | views/menus.xml | security/hr_contract_security.xml | 0.152 | investigate | 1-1 |
| verbatim | views/menus.xml | security/hr_employee_security.xml | 0.152 | investigate | 1-1 |
| verbatim | views/menus.xml | views/employee_transfer_views.xml | 0.152 | investigate | 1-1 |
| verbatim | data/ir_cron_data.xml | security/hr_employee_security.xml | 0.140 | investigate | 1-5 |
| verbatim | data/ir_sequence_data.xml | security/hr_employee_security.xml | 0.136 | investigate | 1-4 |
| verbatim | data/ir_sequence_data.xml | views/employee_transfer_views.xml | 0.136 | investigate | 1-4 |
| verbatim | data/hr_departure_reason_data.xml | security/hr_contract_security.xml | 0.135 | investigate | 1-2 |
| verbatim | data/hr_departure_reason_data.xml | security/hr_employee_security.xml | 0.135 | investigate | 1-2 |
| verbatim | data/ir_cron_data.xml | security/hr_contract_security.xml | 0.132 | investigate | 1-5 |
| verbatim | data/ir_sequence_data.xml | security/hr_contract_security.xml | 0.114 | investigate | 1-3 |
| verbatim | views/employee_transfer_views.xml | security/hr_contract_security.xml | 0.113 | investigate | 1-1, 200-200, 229-229, 240-240, 251-251 |
| verbatim | views/employee_transfer_views.xml | security/hr_employee_security.xml | 0.105 | investigate | 1-1, 200-200, 229-229, 240-240, 251-251 |
| structural | views/employee_transfer_views.xml | views/employee_transfer_views.xml | 0.517 | investigate | 1-51, 55-55, 62-83, 87-111, 115-134 |


### 7.4 Convergence control

Two independent Odoo modules that solve the same problem look alike: same base classes, same view grammar, same access-rule file. The control measures how alike this module is to **unrelated** Odoo addons, so the vendor number has something to mean.

| Compared against | Structural similarity |
| --- | --- |
| Vendor module (the comparison) | 0.424 |
| maintenance (control) | 0.209 |
| fleet (control) | 0.194 |
| lunch (control) | 0.228 |
| sale_margin (control) | 0.363 |
| **Lift over the strongest control** | **1.17x** (limit 1.60x) |

The KX module resembles the vendor module about as much as it resembles an unrelated Odoo addon. That pattern is framework convergence, not copying.


## 8. Residual similarity and why it is unavoidable

| What is similar | Why it could not be otherwise |
| --- | --- |
| G3: XML ids employee_transfer_view_form and employee_transfer_view_search | Odoo's guideline names views '<model>_view_<type>'. The KX model is hr.employee.transfer and its ids drop the 'hr_' app prefix exactly as core hr_skills does for hr.employee.skill ('employee_skill_view_form', hr_skills/views/hr_views.xml:399) and hr.resume.line ('resume_line_view_form', line 40). The vendor's model is a different one (employee.transfer, no hr. namespace), so the two ids come from two different model names reduced to the same domain noun. Where the convention leaves a choice the modules differ: KX's list view is employee_transfer_view_list (vendor: _view_tree), its action is action_employee_transfer (vendor: employee_transfer_action), and KX adds kanban, pivot and graph views, a refusal dialog and an employee-form extension the vendor does not have. Nothing was renamed to pass the gate. |
| G4: models/employee_transfer.py and views/employee_transfer_views.xml | Odoo's file guideline is models/<main model>.py and views/<main model>_views.xml; with the 'hr_' prefix dropped as above, any module whose main object is an employee transfer gets these two names. The contents share nothing beyond Odoo grammar: KX's model file is 958 lines with a six-state workflow, snapshots, checks, versions and a daily job; the vendor's is a four-state form with three buttons (scan: no shared field, method or class). The rest of the layout differs (KX: wizard/, report/, data/, models/hr_employee.py, views/menus.xml, views/hr_employee_views.xml, tests/; vendor: models/hr_contract.py, two security files, i18n/). |
| G5: the string 'Employee Transfer' | The plain name of the object, used by both as the model description (KX also as the sequence name). The KX module's store name is 'Employee Transfers' and its UI says 'Transfer' everywhere else; no other string of either module is shared (G5 counts 1). |
| G8: security/security.xml against both vendor security files (containment 0.45 / 0.44) | All three files are a single ir.rule record in <data noupdate="1">; the overlap is the XML skeleton (record, name, model_id, domain_force). review/g8_core_control.txt scores the KX file against every Odoo 19 Community security file containing an ir.rule with the scanner's own tokeniser: 49 of 102 reach the high band and core's own hr/security/hr_security.xml (0.460) and hr_holidays/security/hr_holidays_security.xml (0.460) score higher than the vendor (0.453). The rules differ in substance: the vendor's restrict hr.contract and hr.employee to the user's current company and its children; KX's is a global rule on its own model allowing the source OR destination company among the user's allowed companies, and adds no rule on core models (SECURITY_NOTES S2, S12). |
| G8: views/employee_transfer_views.xml pair (containment 0.27, jaccard 0.08) and the 'investigate' band pairs | The matched lines are ir.ui.view record headers and form grammar (header/sheet/group/field, statusbar, invisible on state). review/g8_core_control.txt scores the KX file against all 1,297 Odoo 19 Community view files: 276 reach the high band and the best (product/views/product_attribute_value_views.xml, 0.578) is more than twice the vendor's 0.269. The remaining 'investigate' pairs match KX data, cron, sequence and menu files against the vendor's view or security file on the XML prolog alone; the scan's own unrelated-addon control already finds 7 such pairs. Field names, buttons, states and layout share nothing (G3 field/method overlap 0), and G9 puts overall structure at a lift of 1.17 over unrelated addons (limit 1.60). |
| sudo count 3 (vendor) -> 46 (KX) | Not shared code but a deliberate design, listed so the jump is explained: SECURITY_NOTES 'Elevated access' items 1-3. A receiving HR Administrator may lack the source company, so the frozen From snapshot, the duplicate/clash checks across companies and the source-side writes of a company transfer (end contract, departure, badge/PIN/user, direct reports, archive) read or write with elevated rights - always after _check_decider and _check_ready('apply') on an Approved transfer (models/employee_transfer.py:374-414, 540-545). Most occurrences are narrow reads (a user's company_ids, an employee's user or contract dates). tests/test_transfer_security.py test_officer_cannot_carry_out_through_rpc proves an officer cannot reach the elevated path. |


## 9. Security and quality delta

| Signal | Vendor | KX | Reading |
| --- | --- | --- | --- |
| bare_except | 0 | 0 | same |
| hardcoded_secret | 0 | 0 | same |
| raw_sql_format | 0 | 0 | same |
| sudo | 3 | 46 | worse - explain |
| t_raw | 0 | 0 | same |

These are counted occurrences, not an audit. `sudo` is not a defect by itself; a large jump either way is what deserves a sentence.

| Issue found in the vendor module | How the KX module handles it |
| --- | --- |
| S1 - HR managers get create/write on res.company | no access rows on any model the module does not own (security/ir.model.access.csv) |
| S2 - a global employee rule restricted to the current company, noupdate | no rule on core models; core's employee multi-company rule applies |
| S3 - 'receive' checks nothing on the server; officers can trigger it over RPC | every transition checks group, company scope and self-transfer in Python (tests/test_transfer_security.py test_officer_cannot_carry_out_through_rpc, test_no_self_approval) |
| S4 - private data read and new employee created with sudo in any company | elevation only for source-side writes after the transition checks on an Approved transfer; the new employee is created in a company the caller is allowed in |
| S5 - discarding the contract form leaves the transfer half-done; a second click duplicates the employee | one savepoint, ends Done, idempotent |
| S6/S7 - contracts ended today; source company forgotten after the move | day-before dates; source company stored and From side frozen |
| S12/S13 - no record rule on transfers; no validation | global rule source-or-destination company; checks at submit and carry-out |
| S8-S11, S14-S16 - dead warning, single create, import-time default date, arbitrary responsible, lost data, no delete, unloaded file | chatter/notifications, batch create + sequence, callable default, deciding user stamped, full carry-over, Draft/Cancelled deletable, no dead files |


## 10. Before / after screenshots

### Overview GIF: an HR Officer prepares and submits Ellie Shaw's company transfer to Bristol Branch; Bristol's HR Administrator approves it (carried out at once) and opens the new employee record in Bristol Branch

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module targets 17.0 and depends on the 17.0 contracts app (hr_contract), so it cannot be installed on the 19.0 review server; no 17.0 instance exists on this machine_ | ![after](../static/description/images/overview.gif) |

tr_officer then tr_receiver; recaptured 2026-10-16 (listing skill way: 1440x1002 viewport, device scale 2, stills 1030x717, overview.gif 900x626 by make_gif.py) from kx_employee_reassignment_test_capture (DB + filestore copy of kx_employee_reassignment_test, prepared by dev_docs/kx_employee_reassignment/scripts/prepare_capture_db.py) on port 8200, then the copy was dropped; static/description/images/screens/manifest.json records URL, login and SHA-256 of each file

### Transfers list: internal moves and company transfers in every status

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - as above_ | ![after](../static/description/images/screens/admin-01-transfer-list.png) |

tr_admin, port 8200

### An internal move carried out as a dated version, frozen From side, Resulting Version

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - as above (the vendor has no internal move)_ | ![after](../static/description/images/screens/admin-03-internal-move-done.png) |

tr_admin

### A company transfer Leeds -> Bristol Branch, Done, with carry-over options and the new employee record

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - as above_ | ![after](../static/description/images/screens/admin-09-company-transfer-done.png) |

tr_admin

### The destination's HR Administrator (Bristol only) deciding a transfer from Leeds; with Payroll installed, New Contract Type and New Wage are read-only for her

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - as above_ | ![after](../static/description/images/screens/receiver-02-decide-company-transfer.png) |

tr_receiver, captured last, after Enterprise hr_payroll was installed on the capture copy only

### HR Officer's draft: Submit only, no decision buttons, no contract terms

| Before (vendor 17.0) | After (KX 19.0) |
| --- | --- |
| _not captured - as above_ | ![after](../static/description/images/screens/officer-01-draft-no-contract-terms.png) |

tr_officer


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
