# Change & Independence Review - kx_employee_photo_import

_Before: the vendor module. After: the KoderXpert rebuild. Generated 2026-10-22 from `review/independence.json` + `review/review-content.json`._

|  | Before (vendor) | After (KoderXpert) |
| --- | --- | --- |
| Module directory | odoo_import_employee_image | kx_employee_photo_import |
| Manifest name | Import Employee Images from Excel (from Path and URL) | Employee Photo Import |
| Author | Probuse Consulting Service Pvt. Ltd. | KoderXpert Technologies Private Limited |
| License | Other proprietary | OPL-1 |
| Manifest version | 6.2.1 | 19.0.1.0.0 |
| Odoo series | 6.2 (declared) | 19.0 (declared) |
| Depends | hr | hr |
| Source files | 7 | 29 |
| Source lines | 250 | 3410 |
| Models declared | 1 | 2 |
| Reviewed on | 2026-10-22 | 2026-10-22 |

**Scan verdict: CLEAR**


## 1. Summary

The vendor module (Probuse, "Import Employee Images from Excel (from Path and URL)", manifest version 6.2.1, Other proprietary, 49 EUR, from the "17 new just code" pool) is one pop-up of about 120 lines of Python: an .xls/.xlsx upload read by fixed column position with xlrd and a create/update switch. Create makes one employee per row; update finds employees by identification number or else by name and writes the photo to every match. The photo cell is fetched as a web address when it merely contains "http", otherwise opened as a file path on the server, with no limit, type check or report; failures are swallowed and a failed fetch can blank the existing photo. kx_employee_photo_import is a 19.0 rebuild from a written specification and deliberately narrower in one way: it never creates employees. It keeps every photo import as a record (Draft > Checked > Applied > Restored) with a preview line per photo (thumbnail, matched employee, status, reason), takes a ZIP of photos named by key or a spreadsheet + ZIP, matches by Badge ID, Identification No, Work Email or Employee Name with an exactly-one-match rule, leaves chosen photos alone by default, writes only on Apply, logs a note on each employee, and can restore the previous photos. Photos are verified by content; web addresses and a server folder exist only as switched-off, HR-administrator-only sources with SSRF and path-confinement controls. The modules share no model, field, XML id, method, file path, string, comment or asset (G3-G7 PASS), no file pair reaches the near-duplicate band (G8 PASS, top pair 0.213), structural lift is 1.18 against a 1.60 limit (G9 PASS) and no vendor-era syntax survives (G10 PASS). Scanner verdict CLEAR; reviewer conclusion CLEAR.


## 2. How this rebuild was done

| Step | Record | Notes |
| --- | --- | --- |
| Vendor source opened | 2026-10-14 (stage 1, separate agent) | read once for extraction into dev_docs/kx_employee_photo_import/spec.md, SECURITY_NOTES.md and ENHANCEMENT_IDEAS.md (prose only; spec.md section 0 records that no code, labels, identifiers, menu names, help texts or column layouts were transcribed) |
| Vendor source closed | 2026-10-14 | closed after the three documents were written. Stage 2 (build, tests, docs, 2026-10-22) ran as a different agent from the three documents only and did not open, list or grep the vendor directory (MIGRATION_RUN_LOG.md stage-2 entry, TESTING_LOG header). The vendor directory was reopened only by this stage-3 agent, after the build was frozen, for the scan and to describe vendor behaviour - no module code was changed afterwards |
| Built from | dev_docs/kx_employee_photo_import/spec.md, dev_docs/kx_employee_photo_import/SECURITY_NOTES.md, dev_docs/kx_employee_photo_import/ENHANCEMENT_IDEAS.md | the build reads these, never the vendor tree |
| Target Odoo series | 19.0 | per the KX manifest |
| Vendor Odoo series | 6.2 | manifest version key '6.2.1' |

Vendor series: the scan reads the manifest version "6.2.1" as the series "6.2"; it is the vendor's own release number. Evidence of the era (spec.md section 0): a commented-out @api.multi marked for 13.0 (the scan's one era hit, wizard/import_employee_image_xls.py:29), the 13.0+ image_1920 field, and xlrd-only reading although .xlsx is claimed (xlrd 2.x reads .xls only). Conclusion: a 12.0/13.0-era module carried forward to 17.0 without functional change. Baselines for the convergence control: Odoo 19 core maintenance, fleet, lunch and sale_margin - unrelated to HR photos, not base, not a kx_ module, not from the same vendor.


## 3. Version migration - changes that are not ours to claim

The vendor module targets **Odoo 6.2** and this module targets **Odoo 19.0**. Some differences below exist only because the framework changed between those releases. They are listed here so they are not counted as KoderXpert enhancements - and so that the reverse mistake is caught too: vendor-era syntax surviving in the KX module would mean a file was carried over rather than rebuilt.


### 3.1 Vendor-era syntax found in the vendor module

| Pattern | Removed in | Occurrences | What the KX module must do instead |
| --- | --- | --- | --- |
| py_api_one_multi | 13.0 | 1 in 1 file(s) | @api.one / @api.multi were removed in 13.0 |


### 3.2 Vendor-era syntax surviving in the KX module

None. No error-severity vendor-era pattern survives in the KX module.


### 3.3 Migration decisions taken

| Area | Vendor approach (6.2) | KX approach (19.0) | Why |
| --- | --- | --- | --- |
| Spreadsheet reading | xlrd.open_workbook on the upload (xlrd 2.x reads .xls only) | openpyxl for .xlsx, xlrd for .xls, csv module for .csv (utils/spreadsheet.py read_rows, line 94); declared in external_dependencies | xlrd 2.x in the Odoo 19 environment no longer opens .xlsx (spec.md section 9). base_import's reader was not used because it drops blank rows and so loses the real row numbers every line message cites (TESTING_LOG section 5) |
| Identification number | searched directly on hr.employee | searched through hr.employee, which reaches the current hr.version (identification_id moved there in 19.0); _employee_domain (models/hr_employee_photo_import.py line 440) | Odoo 19 moved identity fields to hr.version (spec.md section 9) |
| Generated avatar | n/a (image_1920 empty when no photo) | an SVG initials avatar in image_1920 counts as "no photo" (_employee_has_photo, models/hr_employee_photo_import.py line 498) | Odoo 19 auto-generates an SVG avatar for new employees (spec.md section 9) |
| Image pipeline | any bytes written to the photo field | WebP decoded on demand and stored as JPEG/PNG; JPEG end-of-image marker required (utils/photo_checks.py _prepare_webp line 98, _jpeg_is_complete 116, _webp_to_storable 124) | Odoo 19 pre-loads only some Pillow plugins and sets LOAD_TRUNCATED_IMAGES globally; core does not resize WebP (TESTING_LOG section 4 rows 2-3) |
| Views, groups, constraints | form pop-up with oe_highlight/btn-default, menu under the HR root, access for hr.group_hr_manager | <list>/<kanban>/<form> with <chatter/>, inline invisible/readonly expressions, group_ids on the action binding (views/hr_employee_views.xml line 12), access for hr.group_hr_user plus record rules | 19.0 view grammar and res.groups privilege shape |
| Settings | none | res.config.settings fields backed by ir.config_parameter keys, read with one read-only sudo() (_get_policy, models/hr_employee_photo_import.py line 110); server folder from odoo.tools.config | HR users may not read system parameters in 19.0; the folder key must not be editable from the database (SECURITY_NOTES "Justified sudo()", Part 2 section B) |


## 4. Feature parity - before vs after

| Capability | Vendor (before) | KoderXpert (after) | Status | Note |
| --- | --- | --- | --- | --- |
| Photos from a spreadsheet | xls/xlsx, three fixed columns (name, identification no, path or URL) | Spreadsheet + ZIP (.xlsx, .xls, .csv): key column + file name in the uploaded ZIP; header row skipped, blank rows skipped, real row numbers kept | Replaced | models/hr_employee_photo_import.py _read_sheet (line 328), _read_candidates (338); utils/spreadsheet.py read_rows (94) |
| Update existing employees' photos | match by identification number, else by name; photo written to every match | one key per run (Badge ID, Identification No, Work Email, Employee Name); a photo is used only with exactly one match; duplicates and archived-only matches reported | Improved | models/hr_employee_photo_import.py _employee_domain (440), _match_lines (445) |
| Create employees with a photo | create mode makes one employee per row | not carried over: core import and kx_employee_import create employees (spec.md section 11) | Deliberately dropped | no create path in models/hr_employee_photo_import.py |
| Photo from a web address | any cell containing "http" fetched with a generic opener, no limits | Spreadsheet with web addresses: off by default, HR administrators only once a system administrator enables it; https:443 only, public IPs only, pinned connection, re-validated redirects, size and time caps, optional host allow-list | Improved | utils/web_fetch.py parse_address (48), is_public_ip (89), PinnedHTTPSConnection (140), fetch_photo (210); models/hr_employee_photo_import.py _permitted_sources (132) |
| Photo from a server file path | any other cell opened as a path on the server | arbitrary paths removed; optional drop folder defined only in the server configuration file, real-path confinement, HR administrators only | Replaced | utils/photo_folder.py configured_folder (25), _is_safe_relative_name (37), read_from_folder (47) |
| Result | employee list filtered to the touched records | after Apply the employees who got a photo open in a kanban; the run keeps counters and its line list | Parity | models/hr_employee_photo_import.py action_apply (523) |
| Who may import | access line for HR managers, menu shown to HR officers (officers get an access error) | HR officers (upload sources, own runs) and HR administrators (all runs; risky sources when enabled); checked in Python on create/write/Check/Apply | Improved | security/ir.model.access.csv; security/photo_import_security.xml; models/hr_employee_photo_import.py _check_source_permitted (145), create (213), write (223) |
| Sample files | two static .xls samples (plus office lock files) shipped in the module | not carried over as files; Download Template builds a two-column sheet headed after the chosen key and source, key column as text | Deliberately dropped | models/hr_employee_photo_import.py action_download_template (621); utils/spreadsheet.py build_template (118) |
| ZIP of photos named by key | none | default source; file name without extension is the key; folders and OS clutter ignored; read in memory | New in KX | utils/photo_archive.py PhotoArchive (32), _is_clutter (47), find (63) |
| Preview before writing | none (writes immediately) | Check builds one line per photo with thumbnail, employee, status and message; Problems tab; Photo Cards kanban | New in KX | models/hr_employee_photo_import.py action_check (296), _create_lines (408), action_open_photo_cards (632) |
| Undo | none | Restore Previous Photos; photos changed after the run are left alone and listed | New in KX | models/hr_employee_photo_import.py action_restore (582), _checksum (512) |

Tally: Deliberately dropped 2, Improved 3, New in KX 3, Parity 1, Replaced 2.


## 5. Enhancements over the vendor module

| Enhancement | What it does | Where it lives |
| --- | --- | --- |
| Exactly-one-match rule | A key matching several employees, or several photos for one employee, is reported and not applied; an archived-only match gets a hint to include archived employees. | models/hr_employee_photo_import.py _match_lines (line 445); tests/test_import_runs.py test_zip_statuses_cover_every_edge_case, test_other_match_keys |
| Chosen photos left alone | Only Employees Without a Photo (default) treats the generated SVG avatar as no photo and is re-checked at Apply time. | models/hr_employee_photo_import.py _employee_has_photo (498), action_apply (523); tests test_photo_added_between_check_and_apply_is_not_overwritten |
| Photos verified by content | JPEG, PNG, WebP sniffed from bytes; byte cap (1-20 MB, default 5) and 25 Mpx header check before decoding; truncated JPEG and SVG refused. | utils/photo_checks.py check_photo (line 46), MAX_PIXELS (25), is_markup_image (40); tests/test_photo_checks.py |
| Safe web fetching | https on 443 only, every resolved and connected address public (incl. mapped/NAT64/6to4), connection pinned to the vetted IP with SNI, up to 3 redirects each re-checked, streamed byte cap, timeouts, honest User-Agent, proxies ignored, generic messages. | utils/web_fetch.py lines 32-231; tests/test_web_fetch.py (11 tests) |
| Plain-language reasons on every line | Nothing is swallowed: each refused photo says why, the run chatter records Check, Apply and Restore counts. | models/hr_employee_photo_import.py _rejection_message (247), _archive_refusal (273), _sheet_refusal (282), message_post (311, 569, 610) |


## 6. New features with no vendor equivalent

| Feature | What it does | Where it lives |
| --- | --- | --- |
| ZIP of photos named by key | The usual hand-over from a photographer or badge system, with no spreadsheet; ZIP bombs, nested and encrypted archives refused. | utils/photo_archive.py (MAX_ENTRIES 11, MAX_TOTAL_SIZE 13, MAX_RATIO 15, read 80); tests/test_archive_and_folder.py |
| Kept photo import record with Check / Apply / Restore | Sequence PHOTO/YYYY/NNNN, Draft > Checked > Applied > Restored, who checked/applied/restored and when, chatter. | models/hr_employee_photo_import.py fields 100-103, action_check (296), action_apply (523), action_restore (582), action_reset_draft (613) |
| Log note on each employee | "Photo replaced by the photo import <reference>" on every employee written. | models/hr_employee_photo_import.py line 566 |
| Import Photos from the employee list | Actions menu entry on the employee list and kanban for HR officers. | views/hr_employee_views.xml lines 4-13 |
| Template download | Two columns headed after the chosen key and source, one example row, key column formatted as text so leading zeros survive. | models/hr_employee_photo_import.py _template_headings (182), action_download_template (621); utils/spreadsheet.py build_template (118) |
| Private runs and files | Officers see only their own runs; the uploaded ZIP, spreadsheet, previews and previous photos are attachments governed by those rules (HTTP download test). | security/photo_import_security.xml lines 7-46; tests/test_tours.py test_uploaded_files_and_photos_cannot_be_downloaded_by_colleagues (line 70) |
| Settings for the risky sources | Photos from Web Addresses switch, Allowed Web Hosts, Web Addresses per Import, Maximum Photo Size; Server Photo Folder shown read-only. | models/res_config_settings.py (lines 17-55); views/res_config_settings_views.xml |


## 7. Independence evidence

| Gate | Result | What the scan measured |
| --- | --- | --- |
| G1 - Module technical name is kx_<feature> | PASS | directory is 'kx_employee_photo_import' |
| G2 - No kx/ks fragment inside identifiers or file names | PASS | 0 leaked identifier(s) |
| G3 - No non-standard identifier shared with the vendor | PASS | none |
| G4 - No non-skeleton file path shared with the vendor | PASS | 0 shared path(s) |
| G5 - No user-facing string survives verbatim | PASS | 0 shared string(s) |
| G6 - No comment survives verbatim | PASS | 0 shared comment(s) |
| G7 - No asset shares a content hash with the vendor | PASS | 0 identical asset(s) |
| G8 - No file pair above the verbatim near-duplicate band | PASS | 0 pair(s) >= 0.25, 4 flagged for review (unrelated-addon control: 2 - see references/plagiarism.md 12.1, this gate still has no usable control and a G8-only BLOCKED is unproven) |
| G9 - Structural similarity is no higher than to unrelated addons | PASS | vendor 0.344 vs control max 0.292 (lift 1.18, limit 1.60) |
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

Standard Odoo vocabulary is excluded from these counts - 2319 names, taken from the built-in list plus every identifier used by the control addons.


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
| verbatim | views/hr_employee_photo_import_views.xml | wizard/import_employee_image_xls_view.xml | 0.213 | investigate | 1-1, 5-7, 27-30, 50-53, 74-74 |
| verbatim | views/hr_employee_views.xml | wizard/import_employee_image_xls_view.xml | 0.185 | investigate | 1-1, 5-7 |
| verbatim | views/hr_employee_photo_import_line_views.xml | wizard/import_employee_image_xls_view.xml | 0.176 | investigate | 1-1, 5-7, 27-30, 59-61, 69-69 |
| verbatim | views/res_config_settings_views.xml | wizard/import_employee_image_xls_view.xml | 0.102 | investigate | 1-7 |
| structural | views/hr_employee_photo_import_views.xml | wizard/import_employee_image_xls_view.xml | 0.566 | investigate | 1-18, 27-33, 50-58, 74-74, 100-100 |
| structural | views/hr_employee_photo_import_line_views.xml | wizard/import_employee_image_xls_view.xml | 0.470 | investigate | 1-7, 12-16, 21-22, 27-32, 39-39 |


### 7.4 Convergence control

Two independent Odoo modules that solve the same problem look alike: same base classes, same view grammar, same access-rule file. The control measures how alike this module is to **unrelated** Odoo addons, so the vendor number has something to mean.

| Compared against | Structural similarity |
| --- | --- |
| Vendor module (the comparison) | 0.344 |
| maintenance (control) | 0.212 |
| fleet (control) | 0.196 |
| lunch (control) | 0.146 |
| sale_margin (control) | 0.292 |
| **Lift over the strongest control** | **1.18x** (limit 1.60x) |

The KX module resembles the vendor module about as much as it resembles an unrelated Odoo addon. That pattern is framework convergence, not copying.


## 8. Residual similarity and why it is unavoidable

| What is similar | Why it could not be otherwise |
| --- | --- |
| G8 investigate band (not a FAIL) - four KX view files vs the vendor wizard view, containment 0.102-0.213 | Below the 0.25 near-duplicate band. The shared shingles are the XML declaration, the <odoo> root, a view record's name/model/arch lines and the window-action fields (name, res_model, view_mode) that every Odoo XML file carries. The scanner's own unrelated-addon control flagged 2 pairs of the same kind against the four core baselines. The KX views are 117-217 lines with list, kanban, search and form views, notebooks and counters; the vendor's is a 34-line pop-up with two fields. |
| G9 - structural similarity 0.344 vs control max 0.292 (lift 1.18 < 1.60, PASS) | Both are Odoo modules over hr.employee with views and an access file; the vendor is 250 lines, almost all Odoo boilerplate. |
| Carried over by design (spec.md section 10) | A spreadsheet with a key column and a photo column, header row skipped; optional web and server-side sources; opening the touched employees at the end. These are behaviours, re-specified in prose and rebuilt around safety; no wording, identifier or layout was taken. |


## 9. Security and quality delta

| Signal | Vendor | KX | Reading |
| --- | --- | --- | --- |
| bare_except | 5 | 0 | improved |
| hardcoded_secret | 0 | 0 | same |
| raw_sql_format | 0 | 0 | same |
| sudo | 1 | 5 | worse - explain |
| t_raw | 0 | 0 | same |

These are counted occurrences, not an audit. `sudo` is not a defect by itself; a large jump either way is what deserves a sentence.

| Issue found in the vendor module | How the KX module handles it |
| --- | --- |
| S1: any non-URL cell opened as a path on the server (arbitrary local file read, existence oracle) | paths removed; optional operator-defined drop folder, real-path confinement, one message for every failure, HR administrators only |
| S2: SSRF - "http" anywhere in the cell, generic opener with file/ftp/data schemes, internal addresses and redirects followed | strict https:443 parsing, public addresses only for every resolution and the connected peer, pinned connection, redirects re-validated, off by default |
| S3: no timeout or size cap | connect/read timeouts, streamed byte cap with Content-Length pre-check, per-run address cap (1-500, default 100) |
| S4: any bytes written as the photo | content sniffing, JPEG/PNG/WebP only, pixel cap, SVG refused |
| S5: a failed download blanks the existing photo; errors swallowed | only Ready lines are written; previous photo kept; Restore Previous Photos |
| S6: update by name writes every namesake; numeric IDs read as 1023.0 | exactly-one-match rule; whole-number cells normalised; template key column as text |
| S7: menu for officers, access for managers only; no rule on who may use web/server sources | officers: upload sources; administrators: risky sources only when separately enabled; enforced in Python on create/write/Check/Apply |
| S8: silent failures | status and message per line, Problems tab, run chatter |
| S9: no row limit, one transaction | 2,000 lines per run; Check and Apply separated; line creation batched |
| S10: spoofed browser User-Agent | fixed honest User-Agent naming Odoo (utils/web_fetch.py line 34) |
| S11: create mode duplicates employees and crashes on a blank name | not applicable: the module does not create employees |
| S12/S13: undeclared reader dependency; editor backups and office lock files in the package | openpyxl/xlrd/xlsxwriter declared in external_dependencies; no backup or lock files in the KX package |
| sudo() in the KX build | exactly one, read-only: _get_policy reads the four named ir.config_parameter keys (models/hr_employee_photo_import.py line 114); employee search, photo write, notes and run/line records all run as the user |


## 10. Before / after screenshots

### Employee list > Actions > Import Photos (HR officer); Photo Imports in the top bar

| Before (vendor 6.2) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module has no Odoo series of its own (manifest version 6.2.1, a commented-out @api.multi removed in 13.0, xlrd-only reading) and there is no 17.0 server with it on this machine; it would not install on 19.0. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/officer-01-employee-action.png) |

Captured 2026-10-22 (stage 3, canvas listing, the listing skill's way: 1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_employee_photo_import_test_capture, a byte copy (database + filestore) of the stage-2 test database prepared by dev_docs/kx_employee_photo_import/scripts/prepare_capture_db.py (fictional company logos, no stale counters, reference sequence restarted after the seeded runs), served on 8436 without cron threads, TZ Europe/London; copy dropped afterwards. Every portrait is drawn by make_sample_files.py, no real person. SHA-256 in static/description/images/screens/manifest.json.

### New import as an officer: only the two upload sources are offered; match key and options

| Before (vendor 6.2) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module has no Odoo series of its own (manifest version 6.2.1, a commented-out @api.multi removed in 13.0, xlrd-only reading) and there is no 17.0 server with it on this machine; it would not install on 19.0. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/officer-02-new-import.png) |

Captured 2026-10-22 (stage 3, canvas listing, the listing skill's way: 1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_employee_photo_import_test_capture, a byte copy (database + filestore) of the stage-2 test database prepared by dev_docs/kx_employee_photo_import/scripts/prepare_capture_db.py (fictional company logos, no stale counters, reference sequence restarted after the seeded runs), served on 8436 without cron threads, TZ Europe/London; copy dropped afterwards. Every portrait is drawn by make_sample_files.py, no real person. SHA-256 in static/description/images/screens/manifest.json.

### After Check: 4 ready, 7 problems, 1 already with a photo; one line per photo, nothing written

| Before (vendor 6.2) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module has no Odoo series of its own (manifest version 6.2.1, a commented-out @api.multi removed in 13.0, xlrd-only reading) and there is no 17.0 server with it on this machine; it would not install on 19.0. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/officer-03-checked.png) |

Captured 2026-10-22 (stage 3, canvas listing, the listing skill's way: 1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_employee_photo_import_test_capture, a byte copy (database + filestore) of the stage-2 test database prepared by dev_docs/kx_employee_photo_import/scripts/prepare_capture_db.py (fictional company logos, no stale counters, reference sequence restarted after the seeded runs), served on 8436 without cron threads, TZ Europe/London; copy dropped afterwards. Every portrait is drawn by make_sample_files.py, no real person. SHA-256 in static/description/images/screens/manifest.json.

### Problems tab: archived-only match, unknown badges, duplicate photos, GIF and text file refused

| Before (vendor 6.2) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module has no Odoo series of its own (manifest version 6.2.1, a commented-out @api.multi removed in 13.0, xlrd-only reading) and there is no 17.0 server with it on this machine; it would not install on 19.0. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/officer-04-problems.png) |

Captured 2026-10-22 (stage 3, canvas listing, the listing skill's way: 1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_employee_photo_import_test_capture, a byte copy (database + filestore) of the stage-2 test database prepared by dev_docs/kx_employee_photo_import/scripts/prepare_capture_db.py (fictional company logos, no stale counters, reference sequence restarted after the seeded runs), served on 8436 without cron threads, TZ Europe/London; copy dropped afterwards. Every portrait is drawn by make_sample_files.py, no real person. SHA-256 in static/description/images/screens/manifest.json.

### Photo Cards: each picture next to the employee it would go to

| Before (vendor 6.2) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module has no Odoo series of its own (manifest version 6.2.1, a commented-out @api.multi removed in 13.0, xlrd-only reading) and there is no 17.0 server with it on this machine; it would not install on 19.0. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/officer-05-photo-cards.png) |

Captured 2026-10-22 (stage 3, canvas listing, the listing skill's way: 1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_employee_photo_import_test_capture, a byte copy (database + filestore) of the stage-2 test database prepared by dev_docs/kx_employee_photo_import/scripts/prepare_capture_db.py (fictional company logos, no stale counters, reference sequence restarted after the seeded runs), served on 8436 without cron threads, TZ Europe/London; copy dropped afterwards. Every portrait is drawn by make_sample_files.py, no real person. SHA-256 in static/description/images/screens/manifest.json.

### Employee after Apply: new photo and the log note naming the import

| Before (vendor 6.2) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module has no Odoo series of its own (manifest version 6.2.1, a commented-out @api.multi removed in 13.0, xlrd-only reading) and there is no 17.0 server with it on this machine; it would not install on 19.0. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/officer-06-log-note.png) |

Captured 2026-10-22 (stage 3, canvas listing, the listing skill's way: 1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_employee_photo_import_test_capture, a byte copy (database + filestore) of the stage-2 test database prepared by dev_docs/kx_employee_photo_import/scripts/prepare_capture_db.py (fictional company logos, no stale counters, reference sequence restarted after the seeded runs), served on 8436 without cron threads, TZ Europe/London; copy dropped afterwards. Every portrait is drawn by make_sample_files.py, no real person. SHA-256 in static/description/images/screens/manifest.json.

### Run undone with Restore Previous Photos; same-name line never applied

| Before (vendor 6.2) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module has no Odoo series of its own (manifest version 6.2.1, a commented-out @api.multi removed in 13.0, xlrd-only reading) and there is no 17.0 server with it on this machine; it would not install on 19.0. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/hradmin-07-restored.png) |

Captured 2026-10-22 (stage 3, canvas listing, the listing skill's way: 1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_employee_photo_import_test_capture, a byte copy (database + filestore) of the stage-2 test database prepared by dev_docs/kx_employee_photo_import/scripts/prepare_capture_db.py (fictional company logos, no stale counters, reference sequence restarted after the seeded runs), served on 8436 without cron threads, TZ Europe/London; copy dropped afterwards. Every portrait is drawn by make_sample_files.py, no real person. SHA-256 in static/description/images/screens/manifest.json.

### Spreadsheet + ZIP matched by Work Email, row numbers, a file missing from the ZIP

| Before (vendor 6.2) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module has no Odoo series of its own (manifest version 6.2.1, a commented-out @api.multi removed in 13.0, xlrd-only reading) and there is no 17.0 server with it on this machine; it would not install on 19.0. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/officer2-spreadsheet-zip.png) |

Captured 2026-10-22 (stage 3, canvas listing, the listing skill's way: 1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_employee_photo_import_test_capture, a byte copy (database + filestore) of the stage-2 test database prepared by dev_docs/kx_employee_photo_import/scripts/prepare_capture_db.py (fictional company logos, no stale counters, reference sequence restarted after the seeded runs), served on 8436 without cron threads, TZ Europe/London; copy dropped afterwards. Every portrait is drawn by make_sample_files.py, no real person. SHA-256 in static/description/images/screens/manifest.json.

### All imports of the company for an HR administrator

| Before (vendor 6.2) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module has no Odoo series of its own (manifest version 6.2.1, a commented-out @api.multi removed in 13.0, xlrd-only reading) and there is no 17.0 server with it on this machine; it would not install on 19.0. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/hradmin-08-all-imports.png) |

Captured 2026-10-22 (stage 3, canvas listing, the listing skill's way: 1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_employee_photo_import_test_capture, a byte copy (database + filestore) of the stage-2 test database prepared by dev_docs/kx_employee_photo_import/scripts/prepare_capture_db.py (fictional company logos, no stale counters, reference sequence restarted after the seeded runs), served on 8436 without cron threads, TZ Europe/London; copy dropped afterwards. Every portrait is drawn by make_sample_files.py, no real person. SHA-256 in static/description/images/screens/manifest.json.

### Settings block: web addresses off by default, allowed hosts, limits, server folder read-only

| Before (vendor 6.2) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module has no Odoo series of its own (manifest version 6.2.1, a commented-out @api.multi removed in 13.0, xlrd-only reading) and there is no 17.0 server with it on this machine; it would not install on 19.0. No vendor marketing image was substituted._ | ![after](../static/description/images/screens/sysadmin-09-settings.png) |

Captured 2026-10-22 (stage 3, canvas listing, the listing skill's way: 1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_employee_photo_import_test_capture, a byte copy (database + filestore) of the stage-2 test database prepared by dev_docs/kx_employee_photo_import/scripts/prepare_capture_db.py (fictional company logos, no stale counters, reference sequence restarted after the seeded runs), served on 8436 without cron threads, TZ Europe/London; copy dropped afterwards. Every portrait is drawn by make_sample_files.py, no real person. SHA-256 in static/description/images/screens/manifest.json.

### Overview GIF: one import from Photo Imports > New to the four employees who got photos

| Before (vendor 6.2) | After (KX 19.0) |
| --- | --- |
| _not captured - the vendor module has no Odoo series of its own (manifest version 6.2.1, a commented-out @api.multi removed in 13.0, xlrd-only reading) and there is no 17.0 server with it on this machine; it would not install on 19.0. No vendor marketing image was substituted._ | ![after](../static/description/images/overview.gif) |

Captured 2026-10-22 (stage 3, canvas listing, the listing skill's way: 1440x1002 viewport at device scale 2, whole browser content area, cover-cropped to 1030x717) from kx_employee_photo_import_test_capture, a byte copy (database + filestore) of the stage-2 test database prepared by dev_docs/kx_employee_photo_import/scripts/prepare_capture_db.py (fictional company logos, no stale counters, reference sequence restarted after the seeded runs), served on 8436 without cron threads, TZ Europe/London; copy dropped afterwards. Every portrait is drawn by make_sample_files.py, no real person. SHA-256 in static/description/images/screens/manifest.json. Built with the listing skill's make_gif.py, 900x626, 9 frames.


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
