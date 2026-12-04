# Employee Photo Import

Puts photos on existing employees in bulk. Upload a ZIP of pictures named
after the badge ID, identification number, work email or name, or a
spreadsheet that lists them, check a preview of which photo goes to which
employee, apply it, and undo the whole run later if needed. Photos are
verified from their content; photos from web addresses or a server folder are
available only when an administrator switches them on, under strict safety
rules.

- **Technical name:** `kx_employee_photo_import`
- **Odoo version:** 19.0.1.0.0 (Community and Enterprise) · **License:** OPL-1 · **Price:** 42.45 USD
- **Author:** KoderXpert Technologies Private Limited
- **Depends on:** `hr` (Python: `openpyxl`, `xlrd`, `xlsxwriter`, all shipped with Odoo 19)

## How it differs from Odoo's own Import records

Odoo's importer can set employee photos only by matching External IDs, writes
without a preview, accepts any web address for administrators and has no
undo. This module matches on the details HR actually has, never guesses
between two people, shows every photo before anything is written, keeps the
previous photos, and treats web addresses and server files as risky sources.
It does **not** create employees; use Odoo's import (or a staff-list import
module) for that first.

## Features

| Feature | What it does |
|---|---|
| **ZIP of named photos** | The default source: each file name without extension is the key (`041000123.jpg`, `Ana Lopez.png`); folders inside the ZIP are fine, OS clutter is ignored, nothing is extracted to disk. |
| **Four ways to match** | *Match Employees By* Badge ID, Identification No, Work Email or Employee Name, one key per import. A photo is used only when exactly one employee matches; duplicates, namesakes and archived-only matches are reported. |
| **Check before Apply** | *Check* builds one line per photo with thumbnail, key, matched employee, status and a plain reason; a *Problems* tab and a *Photo Cards* view. Nothing is written until *Apply*. |
| **Chosen photos kept** | *Only Employees Without a Photo* (default) leaves existing photos alone; Odoo's generated initials avatar counts as no photo. Re-checked at Apply time. |
| **Restore previous photos** | Each run keeps the previous photos; *Restore Previous Photos* puts them back, except where the photo was changed again after the run. |
| **Spreadsheet plus ZIP** | `.xlsx`, `.xls` or `.csv`: key in column 1, file name in the ZIP in column 2, header row skipped, real row numbers in every message. *Download Template* gives the layout with the key column as text. |
| **Photos checked by content** | JPEG, PNG and WebP only, 5 MB each by default (1–20), 25 Mpx; SVG, GIF, truncated files, ZIP bombs, nested or encrypted archives refused. Up to 2,000 photos per import. |
| **Guarded web and folder** | Off by default and for HR administrators only. Web addresses: enabled by a system administrator, https on port 443, public hosts only (every resolved and connected address checked, redirects re-checked), optional host allow-list, size and time caps, 100 addresses per import by default. Server folder: defined only in the server configuration file (`employee_photo_import_folder`), confined to that folder. |
| **A record of every run** | Reference PHOTO/YYYY/NNNN, Draft → Checked → Applied → Restored, who checked, applied and restored it and when, chatter, and a log note on each employee who got a photo. |

Also: *Import Photos* in the Actions menu of the employee list and kanban.

## Roles

| Role | Group (core) | Can |
|---|---|---|
| HR Officer | Employees / Officer | create, check, apply, restore and reset their own imports with the ZIP or Spreadsheet + ZIP sources; delete their own Draft/Checked imports |
| HR Administrator | Employees / Administrator | all imports of their companies; web addresses and the server folder once enabled; delete applied imports |
| System administrator | Administration / Settings | the *Employee Photo Import* settings block (web switch, allowed hosts, limits) |
| Employee | internal user | nothing: no menu, no access |
| Portal | portal | nothing |

No new group is added. Source permissions are enforced in Python on create,
write, Check and Apply, not only in the views. Officers see only their own
imports, which also keeps the uploaded files, previews and previous photos
private. One read-only `sudo()` reads the module's four settings keys
(HR users may not read system parameters); every employee search and photo
write runs as the user.

## Verifying it

```bash
cd /home/nikunj/Documents/workspace/V19/odoo
PYTHONPATH=<dir with websocket-client> ./odoo19e/bin/python odoo-bin \
  --addons-path=./addons,/home/nikunj/Cursor/enterprise,/home/nikunj/Documents/workspace/kx_custom_v19/v19_hr_migrated \
  -d kx_review_employee_photo_import -i kx_employee_photo_import --test-enable --test-tags /kx_employee_photo_import \
  --http-port=8434 --gevent-port=8435 --workers=0 --max-cron-threads=0 --stop-after-init
```

60 tests (55 unit tests, 4 browser tours as four roles, 1 HTTP download
test). The tours are skipped (not failed) when `websocket-client` is missing
from the Python that runs Odoo; check the log for "tour succeeded". Odoo logs
one startup warning for the unknown `employee_photo_import_folder` key when
the server folder is configured; that is expected.

## Documentation

User guide, use cases, test plan and testing log:
`kx_custom_v19/dev_docs/kx_employee_photo_import/`. Independence review:
`review/changes.md`. Listing page: `static/description/index.html`, built from
`listing-content.json` with the pinned canvas generator
(`dev_docs/_shared/kx_canvas_generator/scripts/build_index.py`); screenshots
recaptured by `dev_docs/kx_employee_photo_import/scripts/capture_shots.py` from
`static/description/shots.json`. Banner source film: `docs/banner/banner-full.gif`.
