# Change & Independence Review - kx_expense_advance_sign

_Before: the vendor module. After: the KoderXpert rebuild. Generated 2026-10-14 from `review/independence.json` + `review/review-content.json`._

|  | Before (vendor) | After (KoderXpert) |
| --- | --- | --- |
| Module directory | hr_expense_advance_omax | kx_expense_advance_sign |
| Manifest name | HR Expense Advance \| HR Advance Expense \| Mass Advance Expense | Expense Advance Control & E-Signature |
| Author | OMAX Informatics | Koderxpert Technologies Private Limited |
| License | OPL-1 | OPL-1 |
| Manifest version | 1.0 | 19.0.1.0.0 |
| Odoo series | 17.0 (with 16.0-era habits) (resolved by the reviewer: the manifest version '1.0' carries no series; the vendor's pre-install hook refuses any server whose series is not 17.0, and it extends the expense-report (sheet) model that exists up to 17.x; see section 2) | 19.0 (declared) |
| Depends | account, hr_expense, hr, sign | kx_expense_advance, sign, mail |
| Source files | 26 | 35 |
| Source lines | 1689 | 3989 |
| Models declared | 6 | 4 |
| Reviewed on | 2026-10-14 | 2026-10-14 |

**Scan verdict: BLOCKED**

> Every FAIL and REVIEW below has to be either fixed in the module or justified in section 8 before this module ships.


## 1. Summary

The vendor app (OMAX Informatics 'HR Expense Advance | HR Advance Expense | Mass Advance Expense', manifest 1.0, OPL-1, 17.0) is a complete advance app: an employee requests an advance, an approver approves or rejects it by e-mail-notified steps, paying posts an entry, expenses are created against it, a dialog creates advances for several employees, a second advance is blocked while one is unsettled, an Excel wizard exports them, a daily mail reminds people of late advances, and the printed voucher shows the saved Sign signature images of submitter and approver. Its settlement replaces Odoo's expense posting and overrides how every journal item computes debit and credit. kx_expense_advance_sign is not a rebuild of that app: the request/approve/pay/settle core already exists in KoderXpert's own kx_expense_advance (built in August 2026 from a different vendor's module), and this module EXTENDS it with only what was missing - a real signature workflow through Enterprise Sign (the vendor never asks anyone to sign), payment gated on that signature, settle-by dates with cadence reminders, the one-open-advance rule at submit, allocations as a persisted document, team-approver routing that mirrors core 19.0 expenses, and a separate reconciled clearing entry instead of a replaced posting. The two modules share no model, field, XML id, template or comment. What they share is Odoo convention: three class names Odoo uses for inherited models, three action method names that come from the KX base module, three skeleton file paths, two ir.sequence field names, a core domain and the label 'Submitted by' (the base module's own field label). Structurally the KX module resembles the vendor less than it resembles an unrelated Odoo addon (0.247 against a control maximum of 0.375, lift 0.66). Reviewer conclusion: REVIEW (justified) - the scanner's BLOCKED rests on G3, G4, G5 and G8 only, every hit is explained in section 8 with a core or base-module control, and G2, G6, G7, G9 and G10 are clean. Nothing was renamed to pass a gate.


## 2. How this rebuild was done

| Step | Record | Notes |
| --- | --- | --- |
| Vendor source opened | 2026-10-14 (stage 1, separate agent) | read once for extraction into dev_docs/kx_expense_advance_sign/spec.md, SECURITY_NOTES.md and ENHANCEMENT_IDEAS.md (prose only; spec.md section 0 records that nothing was transcribed) |
| Vendor source closed | 2026-10-14 | closed after the three documents were written. Stage 2 (build, tests, docs) ran as a different agent from the three documents and the KX base module only, and never opened, listed or grepped the vendor directory (MIGRATION_RUN_LOG.md, stage-2 entry). The vendor directory was reopened only by this stage-3 agent, after the build was frozen, for the scan and to locate the flagged lines - no module code was changed afterwards |
| Built from | dev_docs/kx_expense_advance_sign/spec.md, dev_docs/kx_expense_advance_sign/SECURITY_NOTES.md, dev_docs/kx_expense_advance_sign/ENHANCEMENT_IDEAS.md, kx_custom_v19/Modules/hr/kx_expense_advance (KoderXpert base module, extended, not edited) | the build reads these, never the vendor tree |
| Target Odoo series | 19.0 | per the KX manifest |
| Vendor Odoo series | 17.0 (with 16.0-era habits) | not declared ('1.0'); syntax puts it below 15.0 |

Vendor series: manifest version '1.0' (no series; the scan reports 'unknown' and reads the syntax as below 15.0 because of single-record create overrides and t-esc). Resolved from evidence 2-4: the package sits under '17 new just code', its __init__ pre-install check refuses any series but 17.0, it extends the expense report (sheet) model removed in 18.0, and it still carries <tree>, a hand-built oe_chatter div, view_mode 'tree', states= field arguments and a cron numbercall. Conclusion: a 17.0 module written with 16.0 habits. Supplementary scan: the KX BASE module kx_expense_advance (built 2026-08-21 from Probuse's employee_expense_advance, before this vendor was ever read) against this vendor scores lift 0.69 and shares 'job_id', 'Job Position' and 'Submitted by' - the same ordinary vocabulary, from a module this vendor never touched (review/control-base-module.txt).


## 3. Version migration - changes that are not ours to claim

The vendor module targets **Odoo 17.0 (with 16.0-era habits)** and this module targets **Odoo 19.0**. Some differences below exist only because the framework changed between those releases. They are listed here so they are not counted as KoderXpert enhancements - and so that the reverse mistake is caught too: vendor-era syntax surviving in the KX module would mean a file was carried over rather than rebuilt.


### 3.1 Vendor-era syntax found in the vendor module

| Pattern | Removed in | Occurrences | What the KX module must do instead |
| --- | --- | --- | --- |
| py_create_single | - | 2 in 2 file(s) | override create with @api.model_create_multi and a vals_list signature |
| qweb_t_esc | 15.0 | 2 in 1 file(s) | t-esc is deprecated in favour of t-out |
| xml_chatter_div | 18.0 | 1 in 1 file(s) | the chatter is the <chatter/> tag from 18.0, not a div.oe_chatter |
| xml_tree_tag | 18.0 | 2 in 2 file(s) | the list view root tag is <list> from 18.0; <tree> is the vendor era |
| xml_view_mode_tree | 18.0 | 1 in 1 file(s) | view_mode should read list,form on 18.0+ |


### 3.2 Vendor-era syntax surviving in the KX module

None. No error-severity vendor-era pattern survives in the KX module.


### 3.3 Migration decisions taken

| Area | Vendor approach (17.0 (with 16.0-era habits)) | KX approach (19.0) | Why |
| --- | --- | --- | --- |
| Expense reports | extends the expense report (sheet) and its posting | hooks the 19.0 per-expense posting (one in_receipt per employee) and its reset/reverse | hr.expense.sheet was removed in 18.0; 19.0 posts expenses directly (spec.md section 10) |
| Expense state | writes the payment state of the expense by hand | reconciles the receivable/payable line and lets core's stored compute say Paid | 19.0 expense state is a stored compute from approval and payment state |
| Views | <tree>, view_mode tree, hand-built oe_chatter div | <list>, list,form, <chatter/> | list root tag and chatter tag since 18.0 |
| Field readonly | states= keyword arguments on fields | readonly/invisible expressions in the views plus write guards in Python | states= removed in 17.0 |
| Scheduled action | cron with numbercall | ir.cron without numbercall/doall | fields removed in 18.0 |
| Mail templates | templates with a lang expression in ${...} syntax | chatter notifications to the employee partner and mail.activity to approvers | ${} inline templates are invalid in 19.0; the notification design is also a fix (section 9, S10) |
| Settings | res.config.settings fields and a global system parameter | one hr.expense.advance.policy record per company, editable by expense administrators | 19.0 Settings needs the system right, which an expense manager lacks |
| Saved signatures | report reads the users' saved Sign signature directly | elevated read scoped to the three users who acted, inside the report only, option off by default | res.users.sign_signature is restricted to system administrators in 19.0 |
| ORM | single-record create overrides, _sql_constraints, t-esc | @api.model_create_multi, models.Constraint, t-out | 19.0 API (expense_advance.py line 205, advance_policy.py line 96, report templates) |
| Excel | xlwt workbook wizard | core list export (xlsx) with new search filters | xlwt is not a 19.0 dependency; core export respects record rules |


## 4. Feature parity - before vs after

| Capability | Vendor (before) | KoderXpert (after) | Status | Note |
| --- | --- | --- | --- | --- |
| Request, approve/reject, pay with a posted entry, expenses against the advance | in the app | provided by the KX base module kx_expense_advance (not rebuilt here) | carried by base | spec.md section 1; this module only adds guards to those transitions |
| Approval routing | any member of the approver group; no own-advance rule | core 19.0 expense matrix: all-approver, team approver for their people, nobody below administrator decides own | Improved | expense_advance.py _decision_block_reason (line 308), security.xml team-approver rule (line 7) |
| Notifications | mails to whole groups on submit/approve/reject | one Approve Advance activity for the responsible approver; chatter notifications to the employee | Improved | expense_advance.py _schedule_approval_activity (line 381), _notify_employee (line 277) |
| One open advance | checked when a new form opens; counts drafts and rejections | checked at submit; counts only submitted/approved/paid; exemptions on the policy and employee | Improved | expense_advance.py _open_advance_in_the_way (line 346), action_submit (line 363) |
| Mass advances | transient dialog open to every user | persisted allocation document for expense approvers: lines, Add Department, confirm once, cancel rules | Improved | models/advance_allocation.py action_confirm (line 106), action_add_department (line 87) |
| Late-advance reminders | mail on exactly N days late, global parameter | per-company cadence with last-reminder date; employee message + approver overdue to-do | Improved | expense_advance.py _cron_remind_overdue_advances (line 633) |
| Settlement accounting | replaces core expense posting and overrides journal-item debit/credit | core posting untouched; separate reconciled clearing entry; undone before reset/reverse | Improved | models/hr_expense.py _clear_against_advances (line 47), _undo_advance_clearing (line 111) |
| Signatures | saved signature images printed on the voucher | real Sign request for an acknowledgement; saved-signature block optional and scoped | Improved | expense_advance.py action_request_acknowledgement (line 540), _report_signature_rows (line 682) |
| Excel report wizard | xlwt wizard with filters | not rebuilt: core export plus Overdue / Waiting for signature / Signed / allocation filters | deliberately dropped | spec.md section 12; SECURITY_NOTES S9 |
| Journal-item debit/credit override | database-wide override | not carried - a defect, not a feature | deliberately dropped | SECURITY_NOTES S1 |
| Install-time series check | pre-init hook calling the version service | not carried; the manifest version does this | deliberately dropped | SECURITY_NOTES S18 |
| Signed acknowledgement through Odoo Sign | none | shipped template + auto-filled fields, signer = employee work contact, signed PDF filed on the advance | New in KX | data/advance_sign_template_data.xml, data/advance_acknowledgement.pdf |
| Pay gated on the signature | none | policy switch; Pay refused with the reason | New in KX | expense_advance.py _check_signature_before_payment (line 474) |
| Settle-by date | none (days late counted from payment) | proposed at payment, editable by approvers/accountants, Overdue filter, ribbon | New in KX | expense_advance.py _check_settle_by_date (line 130), action_pay (line 450) |
| Close with cash return or salary recovery | cash return only inside the replaced posting | close dialog: posted return entry, or payroll to-do | New in KX | wizard/advance_close_wizard.py _post_return_entry (line 68), _ask_payroll (line 118) |

Tally: Improved 7, New in KX 4, Other 4.


## 5. Enhancements over the vendor module

| Enhancement | What it does | Where it lives |
| --- | --- | --- |
| Every transition checked on the server | Approve/refuse follow the core expense matrix for every caller; Pay checks the signature rule; policy and allocations have least-privilege access rows; nothing is open to an empty group. | models/expense_advance.py _check_can_decide (line 331), action_pay (line 450); security/ir.model.access.csv |
| Ledger that nets to zero | Posting an employee-paid expense against an advance posts a clearing entry (debit payable, credit holding account) and reconciles it with the receipt; reset or reversal undoes it first; manual reset of a clearing entry is refused. | models/hr_expense.py _clear_against_advances (line 47), AccountMove._post (line 178), button_draft (line 204), _reverse_moves (line 209) |
| Reminders that cannot be missed | Cadence plus last-reminder date per company instead of an exact-day match; archived approver noted once. | models/expense_advance.py _send_overdue_reminder (line 649) |
| Open-advance rule that does not lock people out | At submit, one query, only money asked for or out, exemptions. | models/expense_advance.py _open_advance_in_the_way (line 346) |
| Allocations as a document | Persisted, totalled, confirmed once, cancellable until an advance is paid; approve immediately except own. | models/advance_allocation.py action_confirm (line 106), action_cancel (line 153) |


## 6. New features with no vendor equivalent

| Feature | What it does | Where it lives |
| --- | --- | --- |
| Signed acknowledgement through Enterprise Sign | A KX-authored one-page PDF and Sign template with auto-filled read-only fields; request created elevated only after the advance rights check, only from the policy template, signer = employee; one waiting request at a time; cancelled with the advance. | models/expense_advance.py action_request_acknowledgement (line 540), _cancel_waiting_acknowledgement (line 581); data/advance_sign_template_data.xml |
| Signature before payment | Policy switch; Pay refused with a message naming the missing signature. | models/expense_advance.py _check_signature_before_payment (line 474) |
| Per-company Advance Policy record | Editable by expense administrators without the Settings right. | models/advance_policy.py (line 5), views/advance_policy_views.xml |
| Close dialog: cash return or salary recovery | Posted return entry to a bank/cash journal, or a to-do for the payroll responsible. | wizard/advance_close_wizard.py action_confirm (line 42) |


## 7. Independence evidence

| Gate | Result | What the scan measured |
| --- | --- | --- |
| G1 - Module technical name is kx_<feature> | PASS | directory is 'kx_expense_advance_sign' |
| G2 - No kx/ks fragment inside identifiers or file names | PASS | 0 leaked identifier(s) |
| G3 - No non-standard identifier shared with the vendor | **FAIL** | classes=3; methods=3; xml_fields=2 |
| G4 - No non-skeleton file path shared with the vendor | **FAIL** | 3 shared path(s): data/ir_sequence_data.xml, models/hr_employee.py, models/hr_expense.py |
| G5 - No user-facing string survives verbatim | **FAIL** | 2 shared string(s) |
| G6 - No comment survives verbatim | PASS | 0 shared comment(s) |
| G7 - No asset shares a content hash with the vendor | PASS | 0 identical asset(s) |
| G8 - No file pair above the verbatim near-duplicate band | **FAIL** | 20 pair(s) >= 0.25, 60 flagged for review (unrelated-addon control: 26 - see references/plagiarism.md 12.1, this gate still has no usable control and a G8-only BLOCKED is unproven) |
| G9 - Structural similarity is no higher than to unrelated addons | PASS | vendor 0.247 vs control max 0.375 (lift 0.66, limit 1.60) |
| G10 - No vendor-era Odoo syntax survives in the kx module | PASS | 0 error-severity hit(s); 0 to verify against 19.0 source |
| G11 - kx manifest targets 19.0 with license and author set | PASS | version='19.0.1.0.0' license='OPL-1' author='Koderxpert Technologies Private Limited' |


### 7.1 Shared identifiers

| Kind | Shared with vendor | Names |
| --- | --- | --- |
| classes | 3 | AccountMove, HrEmployee, HrExpense |
| csv_ids | 0 |  |
| field_defs | 0 |  |
| fields | 0 |  |
| methods | 3 | action_approve, action_pay, action_submit |
| models | 0 |  |
| selectors | 0 |  |
| templates | 0 |  |
| xml_fields | 2 | padding, prefix |
| xml_ids | 0 |  |

Standard Odoo vocabulary is excluded from these counts - 4490 names, taken from the built-in list plus every identifier used by the control addons.

Both modules inherit: `account.move`, `hr.employee`, `hr.expense`, `mail.thread`. Inheriting the same core model is expected when two modules solve the same problem and is not evidence of copying.


### 7.2 Shared file paths, strings and comments

| Check | Count | Detail |
| --- | --- | --- |
| Non-skeleton file paths in both | 3 | data/ir_sequence_data.xml, models/hr_employee.py, models/hr_expense.py |
| User-facing strings verbatim in both | 2 | [('can_be_expensed', '=', true)]; submitted by |
| Comments verbatim in both | 0 | none |
| Access-rule labels in both | 0 | none |
| Assets with an identical content hash | 0 | none |


### 7.3 Near-duplicate scan

Winnowed 9-token fingerprints, window 4. *Verbatim* keeps identifiers and string content, so it catches a literal copy. *Structural* blanks every name that is not Odoo or Python vocabulary, so it catches a copy whose identifiers were renamed.

| Kind | KX file | Vendor file | Containment | Band | KX lines |
| --- | --- | --- | --- | --- | --- |
| verbatim | views/hr_employee_views.xml | views/hr_employee.xml | 0.491 | high | 1-11 |
| verbatim | data/ir_sequence_data.xml | data/ir_sequence_data.xml | 0.489 | high | 1-10 |
| verbatim | data/ir_cron_data.xml | data/advance_expense_cron.xml | 0.456 | high | 1-12 |
| verbatim | views/account_move_views.xml | views/account_move.xml | 0.420 | high | 1-9, 17-18 |
| verbatim | views/hr_employee_views.xml | views/res_config_settings.xml | 0.418 | high | 1-12 |
| verbatim | views/hr_expense_views.xml | views/hr_expense.xml | 0.415 | high | 1-9 |
| verbatim | views/hr_employee_views.xml | views/account_move.xml | 0.345 | high | 1-11 |
| verbatim | views/hr_employee_views.xml | views/hr_expense.xml | 0.345 | high | 1-11 |
| verbatim | views/hr_expense_views.xml | views/res_config_settings.xml | 0.340 | high | 1-8, 14-14 |
| verbatim | views/hr_expense_views.xml | views/account_move.xml | 0.321 | high | 1-9 |
| verbatim | views/expense_advance_views.xml | views/account_move.xml | 0.319 | high | 1-8, 47-47, 86-87, 91-95, 99-99 |
| verbatim | views/expense_advance_views.xml | views/hr_employee.xml | 0.309 | high | 1-8, 63-63, 86-87, 91-95, 105-106 |
| verbatim | views/account_move_views.xml | views/res_config_settings.xml | 0.303 | high | 1-8, 17-19 |
| verbatim | views/hr_expense_views.xml | views/hr_employee.xml | 0.302 | high | 1-8 |
| verbatim | views/account_move_views.xml | views/hr_employee.xml | 0.279 | high | 1-8, 17-18 |
| verbatim | views/account_move_views.xml | views/hr_expense.xml | 0.276 | high | 1-9, 17-18 |
| verbatim | views/expense_advance_views.xml | views/hr_expense.xml | 0.274 | high | 1-15, 21-22, 41-47, 61-62, 86-87 |
| verbatim | views/expense_advance_views.xml | views/res_config_settings.xml | 0.269 | high | 1-8, 17-17, 63-63, 86-87, 91-95 |
| verbatim | views/hr_expense_views.xml | wizard/adv_exp_reject_view.xml | 0.264 | high | 1-8, 14-14 |
| verbatim | views/hr_expense_views.xml | wizard/adv_exp_report_view.xml | 0.264 | high | 1-8 |
| verbatim | views/hr_employee_views.xml | wizard/adv_exp_reject_view.xml | 0.236 | investigate | 1-8, 12-12 |
| verbatim | views/hr_employee_views.xml | wizard/adv_exp_report_view.xml | 0.236 | investigate | 1-8 |
| verbatim | views/advance_allocation_views.xml | wizard/adv_exp_reject_view.xml | 0.235 | investigate | 1-7, 23-29, 115-122, 136-141, 151-151 |
| verbatim | data/advance_policy_data.xml | data/ir_sequence_data.xml | 0.231 | investigate | 1-1, 8-9 |
| verbatim | data/advance_policy_data.xml | report/report_menu.xml | 0.231 | investigate | 1-1, 8-9 |
| verbatim | views/advance_policy_views.xml | wizard/adv_exp_reject_view.xml | 0.226 | investigate | 1-7, 15-21, 68-74, 80-80 |
| verbatim | views/hr_expense_views.xml | views/advance_expense.xml | 0.226 | investigate | 1-8 |
| verbatim | views/hr_expense_views.xml | wizard/mass_advance_expense.xml | 0.226 | investigate | 1-8 |
| verbatim | views/hr_employee_views.xml | views/advance_expense.xml | 0.218 | investigate | 1-8 |
| verbatim | views/hr_employee_views.xml | wizard/mass_advance_expense.xml | 0.218 | investigate | 1-8 |
| verbatim | wizard/advance_close_wizard_views.xml | views/advance_expense.xml | 0.213 | investigate | 1-7, 13-19, 23-25, 29-29, 33-33 |
| verbatim | data/ir_cron_data.xml | data/ir_sequence_data.xml | 0.208 | investigate | 1-7, 12-13 |
| verbatim | data/mail_activity_type_data.xml | data/ir_sequence_data.xml | 0.208 | investigate | 1-4, 11-11, 18-18, 25-25, 29-31 |
| verbatim | data/advance_policy_data.xml | views/account_move.xml | 0.205 | investigate | 1-1, 8-9 |
| verbatim | data/advance_policy_data.xml | views/hr_employee.xml | 0.205 | investigate | 1-1, 8-9 |
| verbatim | data/advance_policy_data.xml | views/hr_expense.xml | 0.205 | investigate | 1-1, 8-9 |
| verbatim | data/ir_cron_data.xml | report/report_menu.xml | 0.205 | investigate | 1-1, 12-13 |
| verbatim | views/advance_allocation_views.xml | wizard/mass_advance_expense.xml | 0.205 | investigate | 1-7, 23-29, 55-55, 62-62, 85-88 |
| verbatim | views/advance_allocation_views.xml | views/hr_employee.xml | 0.191 | investigate | 1-7, 26-29, 119-122 |
| verbatim | views/expense_advance_views.xml | wizard/adv_exp_reject_view.xml | 0.191 | investigate | 1-8, 88-95, 107-114, 134-139, 146-146 |


### 7.4 Convergence control

Two independent Odoo modules that solve the same problem look alike: same base classes, same view grammar, same access-rule file. The control measures how alike this module is to **unrelated** Odoo addons, so the vendor number has something to mean.

| Compared against | Structural similarity |
| --- | --- |
| Vendor module (the comparison) | 0.247 |
| maintenance (control) | 0.264 |
| fleet (control) | 0.240 |
| lunch (control) | 0.219 |
| sale_margin (control) | 0.375 |
| **Lift over the strongest control** | **0.66x** (limit 1.60x) |

The KX module resembles the vendor module about as much as it resembles an unrelated Odoo addon. That pattern is framework convergence, not copying.


## 8. Residual similarity and why it is unavoidable

| What is similar | Why it could not be otherwise |
| --- | --- |
| G3 - class names AccountMove, HrEmployee, HrExpense | Odoo names the Python class of an inherited model after the model; core 19.0 itself declares class HrEmployee and HrExpense in several addons and AccountMove in dozens. KX puts AccountMove in models/hr_expense.py beside the expense logic, not in its own file as the vendor does. |
| G3 - method names action_submit, action_approve, action_pay | These are the KX BASE module's own methods (kx_expense_advance/models/expense_advance.py lines 284, 311, 379, written in August 2026 from a different vendor's module). This module overrides them with super(); renaming them is impossible without breaking the extension. |
| G3 - XML field names padding, prefix | Fields of ir.sequence; every sequence record in Odoo sets them. |
| G4 - data/ir_sequence_data.xml, models/hr_employee.py, models/hr_expense.py | Odoo's naming guideline (one file per inherited model, <model>.py; ir_sequence_data.xml is used by sale, crm_iap_mine and others). Contents differ: the KX sequence numbers allocations, not advances; KX hr_expense.py holds the clearing logic for three models. |
| G5 - "[('can_be_expensed', '=', True)]" | Core hr_expense's own product domain (hr_expense/models/hr_expense.py line 102 and four more places); the only way to say "expense categories". |
| G5 - 'Submitted by' | Row label of the optional signature block (expense_advance.py line 695). The KX base module already labels its field "Submitted By" (kx_expense_advance/models/expense_advance.py line 60, August 2026); the supplementary scan finds the same string shared between that base and this vendor. |
| G8 - 20 XML file pairs in the high verbatim band | All 20 are Odoo record grammar: inherited ir.ui.view records, one ir.cron and one ir.sequence record, matched across unrelated vendor files (e.g. the KX employee view pairs with the vendor's settings, journal-entry and expense views alike). The unrelated-addon control produces 26 such pairs. review/g8_core_control.txt scores every flagged KX file against all Odoo 19 Community files of the same kind: 948 of 1192 core inherited-view files reach the high band against the KX employee view (20 above the vendor's score; hr_attendance 0.745), 46 of 47 core cron files (16 above the vendor), and core stock/crm_iap_mine sequence files equal the vendor's 0.489. |


## 9. Security and quality delta

| Signal | Vendor | KX | Reading |
| --- | --- | --- | --- |
| bare_except | 0 | 0 | same |
| hardcoded_secret | 0 | 0 | same |
| raw_sql_format | 0 | 0 | same |
| sudo | 6 | 51 | worse - explain |
| t_raw | 0 | 0 | same |

These are counted occurrences, not an audit. `sudo` is not a defect by itself; a large jump either way is what deserves a sentence.

| Issue found in the vendor module | How the KX module handles it |
| --- | --- |
| S1: database-wide override of journal-item debit/credit | never touched; entries built consistently and posted through the API |
| S2: access rows with an empty group on every model | per-role rows only; portal/public get nothing |
| S3: no record rules | base ownership/company rules kept; team-approver rule; company rules on policy and allocations |
| S4: workflow methods unguarded (pay, reset, approve) | rights and source state checked in the model; own-advance rule for every caller |
| S5: raw SQL UPDATE and commit inside expense creation | ORM relational field; no commits |
| S6: expense posting replaced wholesale | core posting untouched; separate clearing entry |
| S7: rejection reason taken from the newest rejection anywhere | reason stored on the refused advance |
| S8: mass dialog open to every user | allocations restricted to expense approvers, company checked per line |
| S9: Excel export with elevated search and a shared temp file name | not rebuilt; core export respects rules |
| S10/S11: group-wide recipient lists, links built with raw SQL | one activity for one approver; native record links |
| S12: blocking check in default values, N+1 search | checked at submit, one query |
| S13: other users' saved signatures printed | off by default; scoped elevated read for three users inside the report |
| S14-S18: partner-less entries, no amount validation, exact-day reminder, typos, install-time version check | work contact required; positive amounts; cadence reminder; not carried |


## 10. Before / after screenshots

### Advance Policy (expense administrator)

| Before (vendor 17.0 (with 16.0-era habits)) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module refuses to install on any series but 17.0 (its pre-install check) and has no 19.0 counterpart; no 17.0 instance with it exists on this machine. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/manager-01-policy.png) |

Recaptured 2026-10-16 the listing skill way (1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_expense_advance_sign_test_capture, a byte copy (database + filestore) of the stage-2 test database kx_expense_advance_sign_test (seed dev_docs/kx_expense_advance_sign/scripts/seed_test_db.py, fictitious Harbourline Trading Ltd, prepared by scripts/prepare_capture_db.py), served on port 8150; images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Team lead: submitted advance with the approval activity

| Before (vendor 17.0 (with 16.0-era habits)) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module refuses to install on any series but 17.0 (its pre-install check) and has no 19.0 counterpart; no 17.0 instance with it exists on this machine. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/lead-01-approve-activity.png) |

Recaptured 2026-10-16 the listing skill way (1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_expense_advance_sign_test_capture, a byte copy (database + filestore) of the stage-2 test database kx_expense_advance_sign_test (seed dev_docs/kx_expense_advance_sign/scripts/seed_test_db.py, fictitious Harbourline Trading Ltd, prepared by scripts/prepare_capture_db.py), served on port 8150; images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Pay refused until the acknowledgement is signed

| Before (vendor 17.0 (with 16.0-era habits)) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module refuses to install on any series but 17.0 (its pre-install check) and has no 19.0 counterpart; no 17.0 instance with it exists on this machine. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/accountant-03-pay-refused-until-signed.png) |

Recaptured 2026-10-16 the listing skill way (1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_expense_advance_sign_test_capture, a byte copy (database + filestore) of the stage-2 test database kx_expense_advance_sign_test (seed dev_docs/kx_expense_advance_sign/scripts/seed_test_db.py, fictitious Harbourline Trading Ltd, prepared by scripts/prepare_capture_db.py), served on port 8150; images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### The employee signs the acknowledgement in Odoo Sign

| Before (vendor 17.0 (with 16.0-era habits)) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module refuses to install on any series but 17.0 (its pre-install check) and has no 19.0 counterpart; no 17.0 instance with it exists on this machine. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/signer-01-sign-page.png) |

Recaptured 2026-10-16 the listing skill way (1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_expense_advance_sign_test_capture, a byte copy (database + filestore) of the stage-2 test database kx_expense_advance_sign_test (seed dev_docs/kx_expense_advance_sign/scripts/seed_test_db.py, fictitious Harbourline Trading Ltd, prepared by scripts/prepare_capture_db.py), served on port 8150; images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Signed and paid advance with settle-by date

| Before (vendor 17.0 (with 16.0-era habits)) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module refuses to install on any series but 17.0 (its pre-install check) and has no 19.0 counterpart; no 17.0 instance with it exists on this machine. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/accountant-01-signed-advance.png) |

Recaptured 2026-10-16 the listing skill way (1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_expense_advance_sign_test_capture, a byte copy (database + filestore) of the stage-2 test database kx_expense_advance_sign_test (seed dev_docs/kx_expense_advance_sign/scripts/seed_test_db.py, fictitious Harbourline Trading Ltd, prepared by scripts/prepare_capture_db.py), served on port 8150; images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Clearing entry against the advance

| Before (vendor 17.0 (with 16.0-era habits)) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module refuses to install on any series but 17.0 (its pre-install check) and has no 19.0 counterpart; no 17.0 instance with it exists on this machine. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/accountant-06-clearing-entry.png) |

Recaptured 2026-10-16 the listing skill way (1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_expense_advance_sign_test_capture, a byte copy (database + filestore) of the stage-2 test database kx_expense_advance_sign_test (seed dev_docs/kx_expense_advance_sign/scripts/seed_test_db.py, fictitious Harbourline Trading Ltd, prepared by scripts/prepare_capture_db.py), served on port 8150; images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Close dialog with the unspent balance

| Before (vendor 17.0 (with 16.0-era habits)) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module refuses to install on any series but 17.0 (its pre-install check) and has no 19.0 counterpart; no 17.0 instance with it exists on this machine. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/accountant-07-close-dialog.png) |

Recaptured 2026-10-16 the listing skill way (1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_expense_advance_sign_test_capture, a byte copy (database + filestore) of the stage-2 test database kx_expense_advance_sign_test (seed dev_docs/kx_expense_advance_sign/scripts/seed_test_db.py, fictitious Harbourline Trading Ltd, prepared by scripts/prepare_capture_db.py), served on port 8150; images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Overdue advance with reminder

| Before (vendor 17.0 (with 16.0-era habits)) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module refuses to install on any series but 17.0 (its pre-install check) and has no 19.0 counterpart; no 17.0 instance with it exists on this machine. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/accountant-09-overdue-form.png) |

Recaptured 2026-10-16 the listing skill way (1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_expense_advance_sign_test_capture, a byte copy (database + filestore) of the stage-2 test database kx_expense_advance_sign_test (seed dev_docs/kx_expense_advance_sign/scripts/seed_test_db.py, fictitious Harbourline Trading Ltd, prepared by scripts/prepare_capture_db.py), served on port 8150; images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Confirmed advance allocation

| Before (vendor 17.0 (with 16.0-era habits)) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module refuses to install on any series but 17.0 (its pre-install check) and has no 19.0 counterpart; no 17.0 instance with it exists on this machine. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/approver-01-allocation.png) |

Recaptured 2026-10-16 the listing skill way (1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_expense_advance_sign_test_capture, a byte copy (database + filestore) of the stage-2 test database kx_expense_advance_sign_test (seed dev_docs/kx_expense_advance_sign/scripts/seed_test_db.py, fictitious Harbourline Trading Ltd, prepared by scripts/prepare_capture_db.py), served on port 8150; images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.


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
| Reviewer | Claude (HR batch stage-3 agent) for Nikunj L, KoderXpert |
| Date | 2026-10-14 |
| Scan verdict | BLOCKED |

---

_Section 7 is generated from `independence.json`; re-run `scan_independence.py` and re-render after any change to either module. A clean scan is evidence, not a guarantee - independence comes from the clean-room process, and the scan only checks that the process held._
