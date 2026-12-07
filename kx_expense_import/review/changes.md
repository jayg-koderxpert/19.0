# Change & Independence Review - kx_expense_import

_Before: the vendor module. After: the KoderXpert rebuild. Generated 2026-10-22 from `review/independence.json` + `review/review-content.json`._

|  | Before (vendor) | After (KoderXpert) |
| --- | --- | --- |
| Module directory | odoo_expense_import_excel | kx_expense_import |
| Manifest name | Import Expense and Expense Sheet from Excel | Expense Import from Spreadsheets |
| Author | Probuse Consulting Service Pvt. Ltd. | KoderXpert Technologies Private Limited |
| License | Other proprietary | OPL-1 |
| Manifest version | 5.1.16 | 19.0.1.0.0 |
| Odoo series | undeclared (unknown) | 19.0 (declared) |
| Depends | hr_expense | hr_expense |
| Source files | 6 | 21 |
| Source lines | 420 | 2786 |
| Models declared | 1 | 3 |
| Reviewed on | 2026-10-22 | 2026-10-22 |

**Scan verdict: CLEAR**


## 1. Summary

The vendor module (Probuse 'Import Expense and Expense Sheet from Excel', manifest 5.1.16 with no Odoo series, 'Other proprietary', 15 EUR) is one transient wizard of about 300 lines for expense administrators: pick a company and a mode, upload an .xls/.xlsx read by xlrd, and it creates single expenses or expense reports row by row from fixed column positions, stopping at the first bad row, with no amount imported (that code is commented out) and unknown employees, categories or managers silently left empty. kx_expense_import solves the same business problem - getting a spreadsheet of expenses into Odoo - with a different design built for 19.0, which removed expense reports: header-matched reading of .xlsx (openpyxl), .xls (xlrd) and .csv with size and row limits; a whole-file check against the expense rules that lists every problem with row, column, value and reason and creates nothing while one remains; creation as the importing user so core rules decide whose expenses may be recorded (employees, team approvers, all approvers); duplicate and same-file protection; a downloadable template built from the user's own categories; and an import batch model (status, totals, chatter, Submit, Undo) that replaces the removed expense report as the way to keep an import together. The two modules share no model, field, XML id, method, string, comment, asset or file path. Scan verdict CLEAR: G1-G11 pass, G8 flags 3 low-band XML pairs that are the XML declaration and record grammar, and structural similarity to the vendor (0.259) is below an unrelated core addon (sale_margin 0.310, lift 0.84 < 1.60).


## 2. How this rebuild was done

| Step | Record | Notes |
| --- | --- | --- |
| Vendor source opened | 2026-10-14 (stage 1, separate agent) | read once for extraction into dev_docs/kx_expense_import/spec.md, SECURITY_NOTES.md and ENHANCEMENT_IDEAS.md (prose only; spec.md section 0 records that nothing was transcribed: no code, labels, identifiers, menu names, help texts or sample-file layouts) |
| Vendor source closed | 2026-10-14 | closed after the three documents were written. Stage 2 (build, tests, docs, 2026-10-22) ran as a different agent from the three documents only and never opened, listed or grepped the vendor directory (MIGRATION_RUN_LOG stage-2 entry, TESTING_LOG header). The vendor directory was reopened only by this stage-3 agent, after the build was frozen, for the scan and to read the flagged lines - no module code was changed afterwards |
| Built from | dev_docs/kx_expense_import/spec.md, dev_docs/kx_expense_import/SECURITY_NOTES.md, dev_docs/kx_expense_import/ENHANCEMENT_IDEAS.md | the build reads these, never the vendor tree |
| Target Odoo series | 19.0 | per the KX manifest |
| Vendor Odoo series | undeclared | not declared ('5.1.16'); syntax puts it below 13.0 |

Vendor series: the manifest version 5.1.16 carries no series and the scan reports 'unknown' (one @api.one/@api.multi era hit, removed in 13.0). Resolved per skill section 4 from the evidence in spec.md section 0: commented-out @api.multi decorators and onchange helpers of the 12/13 era, the default company read from the user record, an 'expense report' target model and 17.0-style amount fields, in a pool named '17 new just code' - a 12.0/13.0-era module patched forward to run on 17.0. Baselines for the convergence control: Odoo 19 core maintenance, fleet, lunch and sale_margin - unrelated to expenses or imports, not base, not a kx_ module, not from the same vendor.


## 3. Version migration - changes that are not ours to claim

The vendor module targets **Odoo an undeclared series** and this module targets **Odoo 19.0**. Some differences below exist only because the framework changed between those releases. They are listed here so they are not counted as KoderXpert enhancements - and so that the reverse mistake is caught too: vendor-era syntax surviving in the KX module would mean a file was carried over rather than rebuilt.


### 3.1 Vendor-era syntax found in the vendor module

| Pattern | Removed in | Occurrences | What the KX module must do instead |
| --- | --- | --- | --- |
| py_api_one_multi | 13.0 | 1 in 1 file(s) | @api.one / @api.multi were removed in 13.0 |


### 3.2 Vendor-era syntax surviving in the KX module

None. No error-severity vendor-era pattern survives in the KX module.


### 3.3 Migration decisions taken

| Area | Vendor approach (before) | KX approach (19.0) | Why |
| --- | --- | --- | --- |
| Expense reports | a report mode that creates an expense report per grouping key with lines | an import batch model only groups the created expenses; approval, posting and payment stay per expense in core | hr.expense.sheet was removed in 19.0 (spec.md section 9) |
| Amount entry | unit price and quantity (code commented out) | total_amount_currency with quantity; fixed-cost categories priced by core | price_unit is a read-only computed field in 19.0; the entry point is the total in currency (spec.md section 9) |
| File readers | xlrd for both .xls and .xlsx | openpyxl (read-only) for .xlsx, xlrd for .xls, csv module for .csv | Odoo 19 pins xlrd 2.x, which no longer reads .xlsx; openpyxl and xlsxwriter are pinned too (spec.md section 9) |
| Employee lookup | hr.employee searched by name | hr.employee.public by work email or exact name; core rules decide on create | in 19.0 employee details and the expense employee domain are HR-only; the public model is readable by every internal user |
| Groups and views | access for the expense manager group; form wizard with separator text | core 19.0 expense groups (Team Approver / All Approver / Administrator) with record rules; <list>, inline invisible, <chatter/> | 19.0 res.groups privilege shape and view syntax |


## 4. Feature parity - before vs after

| Capability | Vendor (before) | KoderXpert (after) | Status | Note |
| --- | --- | --- | --- | --- |
| Import single expenses from a spreadsheet | yes, .xls/.xlsx via xlrd, fixed column positions | yes, .xlsx/.xls/.csv, columns matched by heading in any order | Improved | wizard/expense_sheet.py read_rows (line 59); wizard/hr_expense_import.py COLUMN_HEADINGS (19), _map_headings (412) |
| Import expense reports with lines | yes, rows grouped by a key into one report | not carried over; the optional Group column names import batches | Deliberately dropped | expense reports do not exist in 19.0 (spec.md sections 1 and 11); models/hr_expense_import_batch.py |
| Amount and quantity | not imported (code commented out); expenses created at category cost | Amount (total incl. taxes) and Quantity columns with fixed-cost rules | Improved | wizard/hr_expense_import.py _check_row (597) |
| Validation and error reporting | stops at the first bad row; unknown values silently empty | whole file checked, every problem listed with row/column/value/reason, nothing created while one remains | Replaced | wizard/hr_expense_import.py _FileCheck.run (373), problem (362), _run_check (180); issue model (41) |
| Who may import | expense administrators only, company chosen in the wizard | every expense user for the employees core lets them claim for; current company only | Replaced | wizard/hr_expense_import.py _allowed_employee_ids (495), _create_expenses as the user (216) |
| Account and manager columns | account by numeric code (sudo, no company filter); manager by name | Account by code in the import company for accounting readers only; no manager column (core derives the approver) | Replaced | wizard/hr_expense_import.py _refused_columns (257); spec.md section 11 |
| Sample files | static .xls samples shipped in the module | Download Template builds an .xlsx with the user's usable columns and categories | Replaced | wizard/hr_expense_import.py action_download_template (152), _build_template (272) |
| Check only / dry run | no | Check File button | New in KX | wizard/hr_expense_import.py action_check (128) |
| Import batches, submit, undo | no | batch model with status, totals, chatter, Submit, Undo | New in KX | models/hr_expense_import_batch.py action_submit_expenses (129), action_undo_import (137) |
| Duplicate protection | no | in-file, existing expenses, same file by fingerprint | New in KX | wizard/hr_expense_import.py _check_duplicates (773), _check_same_file (811) |

Tally: Deliberately dropped 1, Improved 2, New in KX 3, Replaced 4.


## 5. Enhancements over the vendor module

| Enhancement | What it does | Where it lives |
| --- | --- | --- |
| Whole-file validation, every problem at once | Every row is parsed from scratch and checked; problems are collected with row, column heading, value and reason, sorted by row, and nothing is created while any remains. Lookups are cached per distinct value. | wizard/hr_expense_import.py _FileCheck.run (373), _check_rows (537), _check_row (597), _load_simple (521) |
| Amounts that import, with expense rules | Positive total including taxes, fixed-cost categories priced by quantity and kept in company currency, active currencies, vendors only on company-paid rows, analytic only when enabled, accounts in the company and not receivable/payable/cash. | wizard/hr_expense_import.py _check_row (597), _number (758); wizard/expense_sheet.py parse_number (202) |
| Robust parsing and limits | Real date cells and text dates in a chosen day/month order, numbers with either decimal separator, codes compared as text; 5 MB / 5,000 rows checked before parsing; reader errors reported, never a traceback. | wizard/expense_sheet.py MAX_FILE_BYTES/MAX_DATA_ROWS (13-14), parse_date (161), _read_xlsx (89), _read_csv (137) |
| Role-aware import enforced by core | Employees import for themselves and those whose expense approver they are, team approvers for their team, all approvers for anyone; pre-checked per row and enforced again because creation runs as the user. | wizard/hr_expense_import.py _allowed_employee_ids (495), _create_expenses (216) |


## 6. New features with no vendor equivalent

| Feature | What it does | Where it lives |
| --- | --- | --- |
| Import batches replacing the removed expense report | One batch per file or per Group value with importer, date, file name, fingerprint, count, totals per currency, derived status and chatter; Import Batch filter and group-by on expenses. | models/hr_expense_import_batch.py (18-104); models/hr_expense.py import_batch_id; views/hr_expense_views.xml |
| Submit after import, Submit and Undo on the batch | Submission through core's action_submit; undo only while every expense is draft, by the importer or an Expenses administrator. | wizard/hr_expense_import.py (239-241); models/hr_expense_import_batch.py action_submit_expenses (129), action_undo_import (137), _compute_can_undo (90) |
| Check File, template download and duplicate protection | Dry run with a summary of what would be created; an .xlsx template with the user's usable columns and categories; in-file, existing-expense and same-file duplicate checks overridable by Allow Likely Duplicates. | wizard/hr_expense_import.py action_check (128), _build_template (272), _check_duplicates (773), _check_same_file (811), summary_html (828) |
| Private uploads | Odoo 19 does not restrict transient records to their creator; record rules keep the import window and its problem lines visible to the uploader only, so a colleague cannot download the spreadsheet via /web/content (HTTP test). | security/security.xml expense_import_wizard_rule_own (40), expense_import_issue_rule_own (47); tests/test_tours.py |


## 7. Independence evidence

| Gate | Result | What the scan measured |
| --- | --- | --- |
| G1 - Module technical name is kx_<feature> | PASS | directory is 'kx_expense_import' |
| G2 - No kx/ks fragment inside identifiers or file names | PASS | 0 leaked identifier(s) |
| G3 - No non-standard identifier shared with the vendor | PASS | none |
| G4 - No non-skeleton file path shared with the vendor | PASS | 0 shared path(s) |
| G5 - No user-facing string survives verbatim | PASS | 0 shared string(s) |
| G6 - No comment survives verbatim | PASS | 0 shared comment(s) |
| G7 - No asset shares a content hash with the vendor | PASS | 0 identical asset(s) |
| G8 - No file pair above the verbatim near-duplicate band | PASS | 0 pair(s) >= 0.25, 3 flagged for review (unrelated-addon control: 1 - see references/plagiarism.md 12.1, this gate still has no usable control and a G8-only BLOCKED is unproven) |
| G9 - Structural similarity is no higher than to unrelated addons | PASS | vendor 0.259 vs control max 0.310 (lift 0.84, limit 1.60) |
| G10 - No vendor-era Odoo syntax survives in the kx module | PASS | 0 error-severity hit(s); 0 to verify against 19.0 source |
| G11 - kx manifest targets 19.0 with license and author set | PASS | version='19.0.1.0.0' license='OPL-1' author='KoderXpert Technologies Private Limited' |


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

Standard Odoo vocabulary is excluded from these counts - 1797 names, taken from the built-in list plus every identifier used by the control addons.


### 7.2 Shared file paths, strings and comments

| Check | Count | Detail |
| --- | --- | --- |
| Non-skeleton file paths in both | 0 | none |
| User-facing strings verbatim in both | 0 | none |
| Comments verbatim in both | 0 | none |
| Access-rule labels in both | 0 | none |
| Assets with an identical content hash | 0 | none |


### 7.3 Near-duplicate scan

Winnowed 9-token fingerprints, window 4. *Verbatim* keeps identifiers and string content, so it catches a literal copy. *Structural* blanks every name that is not Odoo or Python vocabulary, so it catches a copy whose identifiers were renamed.

| Kind | KX file | Vendor file | Containment | Band | KX lines |
| --- | --- | --- | --- | --- | --- |
| verbatim | wizard/hr_expense_import_views.xml | wizard/multipal_expense_import_wizard_view.xml | 0.222 | investigate | 1-7, 26-30, 59-60, 65-68 |
| verbatim | views/hr_expense_import_batch_views.xml | wizard/multipal_expense_import_wizard_view.xml | 0.154 | investigate | 1-1, 5-7, 25-28, 53-53, 59-59 |
| verbatim | views/menus.xml | wizard/multipal_expense_import_wizard_view.xml | 0.147 | investigate | 1-1 |
| structural | wizard/hr_expense_import_views.xml | wizard/multipal_expense_import_wizard_view.xml | 0.374 | investigate | 1-7, 12-12, 20-21, 25-30, 36-38 |


### 7.4 Convergence control

Two independent Odoo modules that solve the same problem look alike: same base classes, same view grammar, same access-rule file. The control measures how alike this module is to **unrelated** Odoo addons, so the vendor number has something to mean.

| Compared against | Structural similarity |
| --- | --- |
| Vendor module (the comparison) | 0.259 |
| maintenance (control) | 0.202 |
| fleet (control) | 0.177 |
| lunch (control) | 0.155 |
| sale_margin (control) | 0.310 |
| **Lift over the strongest control** | **0.84x** (limit 1.60x) |

The KX module resembles the vendor module about as much as it resembles an unrelated Odoo addon. That pattern is framework convergence, not copying.


## 8. Residual similarity and why it is unavoidable

| What is similar | Why it could not be otherwise |
| --- | --- |
| Shared inherited model hr.expense and dependency hr_expense | Both modules create expenses, so both depend on Expenses. KX extends hr.expense only with one many-to-one (models/hr_expense.py, 10 lines); the vendor does not extend it at all. |
| A transient wizard with a binary file field and an import button | That is how every core and KX import is offered (spec.md section 10). Model names, fields, labels and layout differ entirely; G3/G5 find no shared identifier or string. |
| G8 low band: 3 XML file pairs at containment 0.147-0.222 (investigate band, below 0.25) | The overlapping lines are the XML declaration and the <odoo>/<record model='ir.ui.view'>/<field name='arch'> and act_window record grammar (KX lines 1-7 and the action records) against the vendor's single view file; the same scan finds such a pair against the unrelated core baselines too. Nothing is in the high band. |
| Two justified sudo() calls (stage-2 TESTING_LOG section 4) | (a) _allowed_employee_ids (wizard/hr_expense_import.py:518) searches hr.employee with core's own rule conditions (expense approver, department manager, reporting line - HR-only fields), limited to ids the user already resolved through the public employee directory, and returns ids only; (b) _check_same_file (wizard/hr_expense_import.py:821) runs search_count of batches with the same fingerprint in the company so another user's batch is reported as 'imported by someone else' without its name or contents (SECURITY_NOTES rule 3). Both return a yes/no per row; expenses and batches are always created as the user. The vendor's sudo() searches were account lookups with no company filter - a different use. |


## 9. Security and quality delta

| Signal | Vendor | KX | Reading |
| --- | --- | --- | --- |
| bare_except | 2 | 0 | improved |
| hardcoded_secret | 0 | 0 | same |
| raw_sql_format | 0 | 0 | same |
| sudo | 5 | 2 | improved |
| t_raw | 0 | 0 | same |

These are counted occurrences, not an audit. `sudo` is not a defect by itself; a large jump either way is what deserves a sentence.

| Issue found in the vendor module | How the KX module handles it |
| --- | --- |
| S1/S2: unknown employee, category or manager silently left empty (expense filed under the importer) | every lookup that finds nothing or several records is a problem on the row; nothing is created |
| S3: blank cells reuse the previous row's value; blank first row crashes | each row parsed from scratch; blanks mean the documented default |
| S4: account searched with sudo() and no company filter | account by code in the import company with the user's rights; column only for accounting readers |
| S5: no check that the employee belongs to the company or may be claimed for | current company only; core rules pre-checked per row and enforced on create as the user |
| S6: amounts never imported | Amount and Quantity columns with expense rules |
| S7/S8: first-error-only reporting and tracebacks | whole-file problem list; typed parsing with translated messages; reader errors caught by type |
| S9: .xlsx broken on xlrd 2.x | openpyxl for .xlsx |
| S11: no duplicate protection | in-file, existing-expense and same-file checks |
| S12/S13: untranslatable messages, N+1 searches | _() with named placeholders; one search per distinct value |
| S14/S15: debug prints, backup and lock files shipped; unbounded input | no samples or backups shipped; 5 MB / 5,000 rows |
| New in 19.0 (found in stage 2): transient records not limited to their creator | creator-only record rules on the import window and problem lines, proven by an HTTP test |


## 10. Before / after screenshots

### Import Spreadsheet button on the expense list (plain employee)

| Before (vendor ?) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module cannot install on Odoo 19: it targets 'expense reports' (hr.expense.sheet), which no longer exist in 19.0, and reads .xlsx through xlrd, which Odoo 19's xlrd 2.x refuses; no instance of its own series (12/13-era code patched to 17.0) exists on this machine. The vendor's own marketing screenshots were not used._ | ![after](../static/description/images/screens/employee-01-import-button.png) |

Captured 2026-10-22 the listing skill's way (viewport 1440x1002 at device scale 2, whole browser content area, saved exactly 1030x717; overview.gif by the skill's make_gif.py at 900x626; TZ Europe/London) from kx_expense_import_test_capture, a copy (database + filestore) of the stage-2 test database kx_expense_import_test (seed dev_docs/kx_expense_import/scripts/seed_test_db.py, fictitious Calder & Finch Trading) prepared by dev_docs/kx_expense_import/scripts/prepare_capture_db.py (stale counters cleared, fictional logo), served on port 8416 without cron; static/description/shots.json recaptures the set and images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Whole-file check: every problem listed, nothing imported

| Before (vendor ?) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module cannot install on Odoo 19: it targets 'expense reports' (hr.expense.sheet), which no longer exist in 19.0, and reads .xlsx through xlrd, which Odoo 19's xlrd 2.x refuses; no instance of its own series (12/13-era code patched to 17.0) exists on this machine. The vendor's own marketing screenshots were not used._ | ![after](../static/description/images/screens/coordinator-02-problems.png) |

Captured 2026-10-22 the listing skill's way (viewport 1440x1002 at device scale 2, whole browser content area, saved exactly 1030x717; overview.gif by the skill's make_gif.py at 900x626; TZ Europe/London) from kx_expense_import_test_capture, a copy (database + filestore) of the stage-2 test database kx_expense_import_test (seed dev_docs/kx_expense_import/scripts/seed_test_db.py, fictitious Calder & Finch Trading) prepared by dev_docs/kx_expense_import/scripts/prepare_capture_db.py (stale counters cleared, fictional logo), served on port 8416 without cron; static/description/shots.json recaptures the set and images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Check File: clean file summarised, nothing created

| Before (vendor ?) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module cannot install on Odoo 19: it targets 'expense reports' (hr.expense.sheet), which no longer exist in 19.0, and reads .xlsx through xlrd, which Odoo 19's xlrd 2.x refuses; no instance of its own series (12/13-era code patched to 17.0) exists on this machine. The vendor's own marketing screenshots were not used._ | ![after](../static/description/images/screens/coordinator-03-ready.png) |

Captured 2026-10-22 the listing skill's way (viewport 1440x1002 at device scale 2, whole browser content area, saved exactly 1030x717; overview.gif by the skill's make_gif.py at 900x626; TZ Europe/London) from kx_expense_import_test_capture, a copy (database + filestore) of the stage-2 test database kx_expense_import_test (seed dev_docs/kx_expense_import/scripts/seed_test_db.py, fictitious Calder & Finch Trading) prepared by dev_docs/kx_expense_import/scripts/prepare_capture_db.py (stale counters cleared, fictional logo), served on port 8416 without cron; static/description/shots.json recaptures the set and images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Import batches list (All Approver)

| Before (vendor ?) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module cannot install on Odoo 19: it targets 'expense reports' (hr.expense.sheet), which no longer exist in 19.0, and reads .xlsx through xlrd, which Odoo 19's xlrd 2.x refuses; no instance of its own series (12/13-era code patched to 17.0) exists on this machine. The vendor's own marketing screenshots were not used._ | ![after](../static/description/images/screens/coordinator-04-batches.png) |

Captured 2026-10-22 the listing skill's way (viewport 1440x1002 at device scale 2, whole browser content area, saved exactly 1030x717; overview.gif by the skill's make_gif.py at 900x626; TZ Europe/London) from kx_expense_import_test_capture, a copy (database + filestore) of the stage-2 test database kx_expense_import_test (seed dev_docs/kx_expense_import/scripts/seed_test_db.py, fictitious Calder & Finch Trading) prepared by dev_docs/kx_expense_import/scripts/prepare_capture_db.py (stale counters cleared, fictional logo), served on port 8416 without cron; static/description/shots.json recaptures the set and images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Import batch form with its expenses and chatter

| Before (vendor ?) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module cannot install on Odoo 19: it targets 'expense reports' (hr.expense.sheet), which no longer exist in 19.0, and reads .xlsx through xlrd, which Odoo 19's xlrd 2.x refuses; no instance of its own series (12/13-era code patched to 17.0) exists on this machine. The vendor's own marketing screenshots were not used._ | ![after](../static/description/images/screens/coordinator-05-batch-form.png) |

Captured 2026-10-22 the listing skill's way (viewport 1440x1002 at device scale 2, whole browser content area, saved exactly 1030x717; overview.gif by the skill's make_gif.py at 900x626; TZ Europe/London) from kx_expense_import_test_capture, a copy (database + filestore) of the stage-2 test database kx_expense_import_test (seed dev_docs/kx_expense_import/scripts/seed_test_db.py, fictitious Calder & Finch Trading) prepared by dev_docs/kx_expense_import/scripts/prepare_capture_db.py (stale counters cleared, fictional logo), served on port 8416 without cron; static/description/shots.json recaptures the set and images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Submit / Undo Import on an all-draft batch

| Before (vendor ?) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module cannot install on Odoo 19: it targets 'expense reports' (hr.expense.sheet), which no longer exist in 19.0, and reads .xlsx through xlrd, which Odoo 19's xlrd 2.x refuses; no instance of its own series (12/13-era code patched to 17.0) exists on this machine. The vendor's own marketing screenshots were not used._ | ![after](../static/description/images/screens/employee-06-undo.png) |

Captured 2026-10-22 the listing skill's way (viewport 1440x1002 at device scale 2, whole browser content area, saved exactly 1030x717; overview.gif by the skill's make_gif.py at 900x626; TZ Europe/London) from kx_expense_import_test_capture, a copy (database + filestore) of the stage-2 test database kx_expense_import_test (seed dev_docs/kx_expense_import/scripts/seed_test_db.py, fictitious Calder & Finch Trading) prepared by dev_docs/kx_expense_import/scripts/prepare_capture_db.py (stale counters cleared, fictional logo), served on port 8416 without cron; static/description/shots.json recaptures the set and images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Team approver refused for an employee outside the team

| Before (vendor ?) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module cannot install on Odoo 19: it targets 'expense reports' (hr.expense.sheet), which no longer exist in 19.0, and reads .xlsx through xlrd, which Odoo 19's xlrd 2.x refuses; no instance of its own series (12/13-era code patched to 17.0) exists on this machine. The vendor's own marketing screenshots were not used._ | ![after](../static/description/images/screens/lead-07-refused-outside-team.png) |

Captured 2026-10-22 the listing skill's way (viewport 1440x1002 at device scale 2, whole browser content area, saved exactly 1030x717; overview.gif by the skill's make_gif.py at 900x626; TZ Europe/London) from kx_expense_import_test_capture, a copy (database + filestore) of the stage-2 test database kx_expense_import_test (seed dev_docs/kx_expense_import/scripts/seed_test_db.py, fictitious Calder & Finch Trading) prepared by dev_docs/kx_expense_import/scripts/prepare_capture_db.py (stale counters cleared, fictional logo), served on port 8416 without cron; static/description/shots.json recaptures the set and images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Expense list grouped by Import Batch

| Before (vendor ?) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module cannot install on Odoo 19: it targets 'expense reports' (hr.expense.sheet), which no longer exist in 19.0, and reads .xlsx through xlrd, which Odoo 19's xlrd 2.x refuses; no instance of its own series (12/13-era code patched to 17.0) exists on this machine. The vendor's own marketing screenshots were not used._ | ![after](../static/description/images/screens/expense-08-group-by-batch.png) |

Captured 2026-10-22 the listing skill's way (viewport 1440x1002 at device scale 2, whole browser content area, saved exactly 1030x717; overview.gif by the skill's make_gif.py at 900x626; TZ Europe/London) from kx_expense_import_test_capture, a copy (database + filestore) of the stage-2 test database kx_expense_import_test (seed dev_docs/kx_expense_import/scripts/seed_test_db.py, fictitious Calder & Finch Trading) prepared by dev_docs/kx_expense_import/scripts/prepare_capture_db.py (stale counters cleared, fictional logo), served on port 8416 without cron; static/description/shots.json recaptures the set and images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### User without an employee: reason shown instead of buttons

| Before (vendor ?) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module cannot install on Odoo 19: it targets 'expense reports' (hr.expense.sheet), which no longer exist in 19.0, and reads .xlsx through xlrd, which Odoo 19's xlrd 2.x refuses; no instance of its own series (12/13-era code patched to 17.0) exists on this machine. The vendor's own marketing screenshots were not used._ | ![after](../static/description/images/screens/noemployee-09-reason.png) |

Captured 2026-10-22 the listing skill's way (viewport 1440x1002 at device scale 2, whole browser content area, saved exactly 1030x717; overview.gif by the skill's make_gif.py at 900x626; TZ Europe/London) from kx_expense_import_test_capture, a copy (database + filestore) of the stage-2 test database kx_expense_import_test (seed dev_docs/kx_expense_import/scripts/seed_test_db.py, fictitious Calder & Finch Trading) prepared by dev_docs/kx_expense_import/scripts/prepare_capture_db.py (stale counters cleared, fictional logo), served on port 8416 without cron; static/description/shots.json recaptures the set and images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.

### Overview GIF: bad file refused, corrected file imported and submitted into two batches

| Before (vendor ?) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module cannot install on Odoo 19: it targets 'expense reports' (hr.expense.sheet), which no longer exist in 19.0, and reads .xlsx through xlrd, which Odoo 19's xlrd 2.x refuses; no instance of its own series (12/13-era code patched to 17.0) exists on this machine. The vendor's own marketing screenshots were not used._ | ![after](../static/description/images/overview.gif) |

Captured 2026-10-22 the listing skill's way (viewport 1440x1002 at device scale 2, whole browser content area, saved exactly 1030x717; overview.gif by the skill's make_gif.py at 900x626; TZ Europe/London) from kx_expense_import_test_capture, a copy (database + filestore) of the stage-2 test database kx_expense_import_test (seed dev_docs/kx_expense_import/scripts/seed_test_db.py, fictitious Calder & Finch Trading) prepared by dev_docs/kx_expense_import/scripts/prepare_capture_db.py (stale counters cleared, fictional logo), served on port 8416 without cron; static/description/shots.json recaptures the set and images/screens/manifest.json records login, URL and SHA-256. The copy was dropped afterwards.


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
| Reviewer | Claude (HR batch 2 stage-3 agent) for Nikunj L, KoderXpert |
| Date | 2026-10-22 |
| Scan verdict | CLEAR |

---

_Section 7 is generated from `independence.json`; re-run `scan_independence.py` and re-render after any change to either module. A clean scan is evidence, not a guarantee - independence comes from the clean-room process, and the scan only checks that the process held._
