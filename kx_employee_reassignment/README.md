# Employee Transfers

Employee Transfers turns every change of an employee's post into a document that HR requests, an HR Administrator approves and the system carries out on the effective date. A move inside a company (department, job, title, manager, work address, location, working hours, contract terms) becomes a new dated version of the employee. A move to another company or branch closes the old employee record the day before with a "Transfer" departure and opens a new employee in the destination company carrying the person's data, photo, tags, bank accounts, user, badge and PIN, while every past version stays with the company it happened in. Odoo 19 Community.

- **Technical name:** `kx_employee_reassignment`
- **Odoo version:** 19.0.1.0.0 · **License:** OPL-1 · **Price:** not set yet (no `price`/`currency` in the manifest)
- **Author:** Koderxpert Technologies Private Limited
- **Depends on:** `hr` only. No new security group; menus live inside the Employees app.

## What it does

Odoo 19 records history as employee versions, but a change is typed straight onto the employee with no request, reason or approval, and the manager is not versioned. Changing an employee's company is worse: the version's company follows the employee, so every past contract is relabelled to the new company, and Odoo itself advises creating a new employee instead without offering a tool for it. This module adds the transfer process and executes it through Odoo's own building blocks (versions, departure fields, one employee per company).

## Features

| Feature | What it does |
|---|---|
| **Internal moves** | The destination company equals the employee's: on the effective date the core version API creates (or reuses) the version for that date, named after the transfer, with the new department, job, title, work address, location, working hours and, for administrators, a new contract, type and wage. The new manager is set on the employee. |
| **Company transfers** | Another company or branch: the old employee's contract ends the day before, departure reason *Transfer* (no country, visible everywhere), date and description are recorded, the old record is archived; a new employee opens in the destination from the effective date. |
| **Full carry-over** | Name, photo, private address and contacts, birth data, nationality, ID/passport, family details, emergency contact, tags, work contact details, bank accounts (the contact is shared, not copied); badge and PIN (*Move Badge ID and PIN*) and the user (*Link the User Account*) when ticked. Direct reports can be given a *New Manager for Direct Reports*. |
| **History kept** | Past versions keep their company; old and new records show "Transferred to" / "Transferred from" bands linking each other; *Transfers* smart button on the employee. |
| **Destination approves** | HR Officers create and submit; the proposed *Approver* is an HR Administrator of the destination and gets a to-do. Approval needs the destination company (and, for an internal move, the source); nobody approves their own transfer. *Refuse* asks for a reason; *Back to Draft* reopens. |
| **Effective dates** | Approving a due transfer carries it out at once; future ones stay *Approved* and a daily scheduled action carries them out, each in its own savepoint, posting any failure on the transfer. *Carry Out Now* for administrators. |
| **Checks first** | Reason and approver required; no date before the latest version; one open transfer per person; something must change; destination values must belong to the destination company; the user must be allowed in the destination (the module never edits user rights); badge/PIN clashes; contracts starting after the date; a wage when the destination pays in another currency. Approval warns when the person manages a department or leaves reports without a manager. |
| **Letter & analysis** | *Print Letter* (PDF, destination company layout) for approved and done transfers; *Employees > Reporting > Transfers* pivot/graph by kind, company, department and month (administrators). |

Views: *Employees > Transfers* (list, kanban by status in workflow order, form with a frozen *From* block, *To*, *Contract Terms*, *Carry Over*, *Result*, Reason / Internal Notes / Decision tabs, chatter); employee form *Transfer* header button.

## Roles

| Role | Group (core) | Sees / can |
|---|---|---|
| Employee | internal user | nothing of the module, not even their own transfer |
| HR Officer | Employees: Officer | transfers whose source or destination company is allowed; create, edit Draft, submit, cancel/reopen their own, delete Draft/Cancelled, print. No decisions, no contract terms |
| HR Administrator | Employees: Administrator | as Officer, plus contract terms, approve/refuse (allowed in the destination), Carry Out Now, cancel any open transfer, analysis. Never their own transfer, never edit a Done one |
| Scheduled action | superuser | carries out approved transfers that are due |
| Portal / public | - | nothing |

## Design decisions worth knowing

**A new employee per company, not a company change.** In Odoo 19 `hr.version.company_id` follows the employee, so writing the company would relabel the history. The old record keeps its versions, contract and departure; payroll keeps working from them.

**The receiving side decides without source access.** The *From* side is a snapshot frozen at submission, readable by a destination administrator who is not allowed in the source company. The source-side writes (end contract, departure, badge/PIN/user, direct reports, archive) then run elevated, only after the caller's decision checks on an Approved transfer (`dev_docs/kx_employee_reassignment/SECURITY_NOTES.md`, "Elevated access").

**User rights are never edited.** If the linked user is not allowed in the destination company, the transfer refuses to proceed and says so; granting the company is a Settings decision.

**No new groups.** The Employees Officer / Administrator split already matches request / decide; one global record rule limits transfers to those whose source or destination company the user may access.

## Verifying it

```bash
cd /home/nikunj/Documents/workspace/V19/odoo
PYTHONPATH=<dir with websocket-client> ./odoo19e/bin/python odoo-bin \
  --addons-path=./addons,/home/nikunj/Cursor/enterprise,/home/nikunj/Documents/workspace/kx_custom_v19/v19_hr_migrated \
  -d <fresh_db> -i kx_employee_reassignment --test-enable \
  --test-tags /kx_employee_reassignment --http-port=<free port> --gevent-port=<free port> --stop-after-init
```

Expect `0 failed, 0 error(s) of 39 tests` (34 unit + 5 tours) and five "tour succeeded" lines. Tours are skipped, not failed, when `websocket-client` is missing from the Python that runs Odoo; check the log for "skipped".

## Documentation

User guide, use cases, test plan and testing log: `kx_custom_v19/dev_docs/kx_employee_reassignment/`. Independence review: `review/changes.md` (scan `review/independence.json`, `review/scan.log`, G8 control `review/g8_core_control.txt`, judgement `review/review-content.json`). Listing page: `static/description/index.html`, the house canvas design (2026-10-16), built from `listing-content.json` by the pinned generator `dev_docs/_shared/kx_canvas_generator/scripts/build_index.py`; `listing-content.json` is written by `dev_docs/_shared/stepcards_to_canvas.py kx_employee_reassignment --chip Moves` from the approved copy in `dev_docs/kx_employee_reassignment/scripts/build_index_page.py` (art by `make_art.py`, logo by `build_logo.py` into `docs/banner/logo.*`); never edit the built page by hand. Screens: `static/description/shots.json` + `images/screens/manifest.json` (15 stills at 1440x1002, device scale 2, saved 1030x717; `images/overview.gif` 900x626 by the listing skill's `make_gif.py`; recapture with `dev_docs/kx_employee_reassignment/scripts/prepare_capture_db.py` + `capture_shots.py` on a DB copy, steps in shots.json `_recapture`). Banner: `static/description/banner.gif` (750x375, padded); unpadded film in `docs/banner/banner-full.gif`, built by frame surgery (`docs/banner/banner-report.json`).
