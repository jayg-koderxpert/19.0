# Expense Import from Spreadsheets

Turns one spreadsheet of trips, card spend or mileage into Odoo expenses in a
single pass. The whole file is checked against the expense rules before
anything is saved; every problem is listed with its row, column, value and
reason, and nothing is created while one remains. Each import is kept
together as an import batch that can be submitted for approval or undone
while all of its expenses are still draft.

- **Technical name:** `kx_expense_import`
- **Odoo version:** 19.0.1.0.0 (Community and Enterprise) · **License:** OPL-1 · **Price:** 12.99 USD
- **Author:** KoderXpert Technologies Private Limited
- **Depends on:** `hr_expense` (Python: `openpyxl`, `xlrd`, `xlsxwriter`, all already required by Odoo 19)

## Why not Odoo's generic importer

Odoo's *Import records* can load expenses, but it is built for people who know
field names, and it checks none of the expense rules before loading: zero
totals, fixed-cost categories, foreign currency on fixed-cost categories,
employees the importer may not claim for. It has no template, no "who
imported this file", no undo, no submit-after-import and no protection against
loading the same file twice. Odoo 19 also removed expense reports, so there is
no record that keeps an imported set together. This module fills exactly
those gaps; approval, posting, payment and core's duplicate warning stay
with Odoo.

## Features

| Feature | What it does |
|---|---|
| **Three file formats** | `.xlsx` (openpyxl, read-only), `.xls` (xlrd) and `.csv` (comma or semicolon, UTF-8 with or without BOM). Columns are matched by heading, in any order, with synonyms; unknown headings are reported. |
| **Every problem at once** | The whole file is checked; each problem shows row, column, value and reason. Nothing is created while one remains, and an import core still refuses is rolled back in full. |
| **Check File** | Validate without importing: number of expenses, employees, batches and amounts per currency. |
| **Template** | *Download Template* builds an `.xlsx` with the columns the user may use, an example row and the categories available to them. |
| **Expense rules up front** | Positive totals including taxes, fixed-cost categories (Quantity instead of Amount, company currency), active currencies, vendors only on company-paid rows, analytic only when enabled, accounts in the company. |
| **Import batches** | One per file or per *Group* value: importer, date, file name, totals per currency, status Draft / In Progress / Done, chatter. *Import Batch* filter and group-by on expenses. |
| **Submit or undo** | *Submit after Import* or *Submit Expenses* on the batch use core's submit action; *Undo Import* deletes the batch and its expenses while all are draft. |
| **Odoo rights decide** | Creation runs as the importing user; rows for employees the user may not claim for are listed as problems first. |
| **Duplicate protection** | Repeated rows, matches with existing expenses and the same file imported twice are refused unless *Allow Likely Duplicates* is ticked. |
| **Limits** | 5 MB and 5,000 rows per file. |

## Columns

Required: **Date**, **Description**, **Category**, **Amount** (empty for
fixed-cost categories). Optional: Quantity, Currency, Employee (work email or
exact name; default the importer), Paid By, Vendor, Analytic, Account, Notes,
Group. Taxes come from the category, as when an expense is typed by hand.

## Roles (no new groups; core Expenses roles decide)

| Role | Core group | Can import for | Sees batches |
|---|---|---|---|
| Employee | internal user with an employee | themselves and employees whose expense approver they are | their own |
| Team Approver | Expenses: Team Approver | themselves and their team | their own |
| All Approver | Expenses: All Approver | anyone of the company | all of their companies (read) |
| Administrator | Expenses: Administrator | anyone of the company | all; can undo any all-draft batch |
| Accounting reader | + Accounting: Read-only | may also use the Account column | — |
| No employee / portal | — | nothing (the window says why) / no access | — |

## Design decisions worth knowing

**Created as the user.** Expenses and batches are never created with
`sudo()`; core record rules and company checks are the final word. Two
`sudo()` calls exist and return only a yes/no per row: the rights pre-check on
HR-only reporting-line fields, and the "same file imported by someone else"
check, which never names the other batch (see `review/changes.md`).

**The uploaded file is private and not kept.** Odoo 19 does not limit
transient records to their creator, so record rules keep the import window
and its problem list visible to the uploader only. The batch keeps only the
file name and a fingerprint.

**Out of scope:** recreating expense reports, a taxes column, receipts from
an archive, updating existing expenses, an approver column (future ideas in
`dev_docs/kx_expense_import/ENHANCEMENT_IDEAS.md`).

## Verifying it

```bash
cd /home/nikunj/Documents/workspace/V19/odoo
PYTHONPATH=<dir with websocket-client> ./odoo19e/bin/python odoo-bin \
  --addons-path=./addons,/home/nikunj/Cursor/enterprise,/home/nikunj/Documents/workspace/kx_custom_v19/v19_hr_migrated \
  -d <fresh_db> -i kx_expense_import --test-enable --test-tags /kx_expense_import \
  --http-port=<free port> --gevent-port=<free port> --workers=0 --stop-after-init
```

50 tests (44 unit tests, 5 browser tours as five roles, 1 HTTP privacy test).
The tours are skipped (not failed) when `websocket-client` is missing from the
Python that runs Odoo; check the log for "skipped".

## Documentation

User guide, use cases, test plan, testing log and sample files:
`kx_custom_v19/dev_docs/kx_expense_import/`. Independence review:
`review/changes.md`. Listing page: `static/description/index.html`, built from
`listing-content.json` by the pinned canvas generator
(`dev_docs/_shared/kx_canvas_generator/scripts/build_index.py`); screenshots in
`static/description/images/screens/` (recapture plan `static/description/shots.json`).
Banner source film: `docs/banner/banner-full.gif`.
