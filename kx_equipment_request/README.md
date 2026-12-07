# Equipment Requests and Handover

Equipment Requests and Handover puts a request in front of Odoo's equipment register. An employee asks for equipment, stock items or software access and says why; the reporting manager approves; IT fulfils each line from the right source - a specific unit from the Maintenance register assigned to the employee through Odoo's own fields, stock items on one confirmed internal transfer, or access marked as provided. The employee confirms receipt and a handover form with model, serial numbers and signature lines can be printed. A line can replace a unit the employee holds (damaged units go to repair, lost ones are archived, upgrades return to the pool), and repair costs are logged as normal expenses from the maintenance request. Odoo 19 Community.

- **Technical name:** `kx_equipment_request`
- **Odoo version:** 19.0.1.0.0 · **License:** OPL-1 · **Price:** 29 USD
- **Author:** Koderxpert Technologies Private Limited
- **Depends on:** `hr_maintenance`, `stock`, `hr_expense` (Community; `stock_maintenance` auto-installs alongside). Menus live inside the **Maintenance** app.

## What it does

Odoo Maintenance keeps the register of company equipment and who holds it, but nothing leads into it: there is no way for an employee to ask, no approval, and assigning a unit is a manual edit with no record of why. Repair bills paid through Expenses have no link to the machine. This module adds the request-and-handover layer and leaves the register, maintenance requests, transfers and expenses to the core apps that already do them.

## Features

| Feature | What it does |
|---|---|
| **Mixed requests** | One request (EQR/year/####) with a reason and a *Needed By* date holds lines of three types: *Equipment* (a register category and details, one unit per line), *Stock Item* (a storable product, quantity and unit) and *Access / Software* (a description). Each line shows availability: free units of the category, or quantity on hand at the source location. |
| **Manager approval** | The *Approver* comes from the reporting line (employee's manager, else the department manager, read through `hr.employee.public`) and gets a to-do. Nobody approves a request that is for them or that they raised, whatever their group; when nobody in the line can decide, an Officer does. *Refuse* asks for a reason; *Reset to Draft* clears the decision trail. The policy can switch approval off per company. |
| **Register handover** | *Hand Over* offers only free units of the line's category in the request's company, searchable by name or serial, showing model and serial and warning about an expired warranty or open repairs. The unit is assigned with Maintenance's own fields (employee, assignment date) and links back via *Assigned Through*. |
| **Stock issue** | *Issue Stock Items* creates one confirmed internal transfer for all pending stock lines, with the policy's operation type and locations (an *Issued to employees* location is created on first use) and the employee's work contact as partner. Lines settle with the quantity actually validated; backorders keep them pending, cancellations return them to pending. Needs Inventory: User as well. |
| **Access lines** | *Provided* (with a note that must never hold passwords or licence keys) or *Not Provided* with a reason, for any line. The request becomes *Delivered* when every line is settled. |
| **Replacement** | An equipment line can replace a unit the employee holds: *Damaged* raises a corrective maintenance request, *Lost or stolen* archives it after confirmation, *Upgrade* returns it to the pool - all at handover. |
| **Receipt & handover form** | The employee confirms receipt (an officer can confirm on behalf of staff without a login). *Print Handover Form* lists items handed over with model and serial, items taken back, the receipt stamp and signature lines. |
| **Repair costs** | *Log Repair Expense* on a maintenance request opens a normal expense pre-filled with the employee, description and link; it follows the usual expense approval. Repair totals show on the maintenance request and the equipment (counted with the reader's own expense rights). |
| **Policy & analysis** | *Maintenance > Configuration > Equipment Request Policy* per company (approval, stock operation type and locations, default IT contact for handover to-dos). *Analysis* pivot/graph of items by department, type, category, month and days to deliver. Handover to-dos go to each category's responsible technician, else the default IT contact. |

Views: *Maintenance > Equipment Requests* - My Requests, To Approve, To Fulfil, All Requests (list, kanban by status, form with Items and Decision and Receipt tabs, chatter), Analysis. Smart buttons on the request (Transfers, Equipment), the employee (Equipment Requests), the equipment and the maintenance request (Repair Expenses); the transfer shows its Equipment Request.

## Roles

| Role | Group | Sees / can |
|---|---|---|
| Employee | internal user | own requests (as employee or creator); create, edit Draft, submit, cancel before approval, reset, confirm receipt, print the form, delete own Draft/Cancelled, log a repair expense on own maintenance request |
| Approver | none - derived from the reporting line | as Employee, plus requests waiting for them: approve, refuse, cancel; never their own; no handover |
| Equipment Requests: Officer | implies Maintenance: Equipment Manager | all requests of allowed companies; hand over units, mark lines provided / not provided, decide requests nobody in the line can, cancel approved requests with nothing handed over, Analysis. **Issuing stock also needs Inventory: User** (not implied, on purpose) |
| Equipment Requests: Administrator | implies Officer | as Officer, plus the policy (no Settings right needed) and deleting anyone's Draft/Cancelled requests |
| Portal / public | - | nothing |

## Design decisions worth knowing

**The register is core's.** Units are assigned through `hr_maintenance`'s own fields, so the employee's Equipment smart button, maintenance requests and the departure wizard keep working; the module only records which request assigned a unit.

**Expenses are the employee's claim.** The module never creates expenses. *Log Repair Expense* pre-fills a draft through the form context and core expense approval does the rest.

**Rights on the server.** Every transition checks the caller in Python; workflow and decision fields cannot be written directly. Elevated calls are limited to workflow writes after those checks, to-do scheduling, counts and the replaced-unit take-back (`dev_docs/kx_equipment_request/SECURITY_NOTES.md`, build addendum). Repair-cost totals deliberately use the reader's own expense rights, so an IT officer without expense rights sees 0.

**A policy record, not Settings.** IT or HR administrators rarely hold the system Settings right, so per-company policy lives on its own record the module Administrator can edit.

## Verifying it

```bash
cd /home/nikunj/Documents/workspace/V19/odoo
PYTHONPATH=<dir with websocket-client> ./odoo19e/bin/python odoo-bin \
  --addons-path=./addons,/home/nikunj/Cursor/enterprise,/home/nikunj/Documents/workspace/kx_custom_v19/v19_hr_migrated \
  -d <fresh_db> -i kx_equipment_request --test-enable \
  --test-tags /kx_equipment_request --http-port=<free port> --gevent-port=<free port> --stop-after-init
```

Expect `0 failed, 0 error(s) of 55 tests` (47 unit + 8 tours) and eight "tour succeeded" lines. Tours are skipped, not failed, when `websocket-client` is missing from the Python that runs Odoo; check the log for "skipped".

## Documentation

User guide, use cases, test plan and testing log: `kx_custom_v19/dev_docs/kx_equipment_request/`. Independence review: `review/changes.md` (scan `review/independence.json`, `review/scan.log`, G8 control `review/g8_core_control.txt`, judgement `review/review-content.json`). Listing page: `static/description/index.html`, the house canvas design, built by the pinned generator `dev_docs/_shared/kx_canvas_generator/scripts/build_index.py` from `listing-content.json` (converted with `dev_docs/_shared/stepcards_to_canvas.py kx_equipment_request --chip EQUIP` from the approved copy in `dev_docs/kx_equipment_request/scripts/build_index_page.py`; art by `make_art.py`, logo by `build_logo.py`). Screens: `static/description/shots.json` + `images/screens/manifest.json`. Banner: `static/description/banner.gif` (750x375, padded, uniform scale); unpadded film in `docs/banner/banner-full.gif`, built by frame surgery (`docs/banner/banner-report.json`).
