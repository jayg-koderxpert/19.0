# Expense Advance Control & E-Signature

Control an expense advance once the money is out. The employee signs an acknowledgement of the advance through Odoo Sign, pre-filled from the request, and payment can be made to wait for that signature. Every paid advance gets a settle-by date and late ones are chased on a cadence. Expenses recorded against the advance are cleared against it by a reconciled journal entry, so nobody is reimbursed twice, and the unspent balance comes back in cash or through payroll. Team approvers decide for their own people, and a whole team can be given an advance in one document.

> **Requires** KoderXpert's **Expense Advance Requests** module (`kx_expense_advance`, installed automatically as a dependency) and **Odoo 19 Enterprise** (the **Sign** app). It does not run on Community.

- **Technical name:** `kx_expense_advance_sign`
- **Odoo version:** 19.0.1.0.0 · **License:** OPL-1 · **Price:** 130 USD
- **Author:** Koderxpert Technologies Private Limited · https://koderxpert.com
- **Depends on:** `kx_expense_advance` (KoderXpert), `sign` (Enterprise), `mail`; Expenses and Invoicing/Accounting come through `kx_expense_advance`

## Features

| Feature | What it does |
|---|---|
| **Signed acknowledgement** | *Request Signature* on an approved (or paid) advance creates an Odoo Sign request from the policy's template (a one-page template ships with the module), auto-filled with the employee, reference, amount, settle-by date and company; the employee's work contact signs by e-mail link, no Sign rights needed. The signed PDF and certificate land on the advance; status badge and smart button. One waiting request at a time; refusing or cancelling the advance cancels it. |
| **Pay waits for the signature** | Policy switch: *Pay* is refused until the acknowledgement is signed, with a message that says what is missing. |
| **Settle-by dates and reminders** | Paying proposes a settle-by date (policy days); approvers and accountants may move it, never before the payment date. A daily job reminds the employee and gives the approver an overdue to-do, again on the policy's cadence until the advance is settled. *Overdue* menu, filter and ribbon. |
| **One open advance** | Submitting is refused while the employee has another submitted, approved or paid advance; exemptions on the policy (expense administrators) and the employee form (HR officers). |
| **Advance allocations** | One document gives several employees an advance: lines, *Add Department* at a fixed amount, *Approve Immediately* (except the allocator's own), confirm once, cancel until any advance is paid. |
| **Team approvers and to-dos** | Same rules as Odoo 19 expenses: team approvers decide for the employees they approve expenses for, manage or lead; nobody below an expense administrator decides their own advance. *Approve Advance* activity for the right approver, *Pay* activity for the responsible accountant. |
| **Expenses cleared in the ledger** | Posting an employee-paid expense against an advance posts a clearing entry (debit payable, credit the advance account) in the policy's journal and reconciles it with the receipt; reset or reversal undoes it first. Clearing entries cannot be reset by hand. |
| **Close with cash or salary** | Closing with money left asks how it comes back: a posted cash/bank return entry, or recovery from salary (to-do for the payroll responsible). |

Also: optional saved-signature block on the printed request (off by default), and search filters *Overdue*, *Waiting for Signature*, *Signed*, *From an Allocation*, *Settle By* with group-bys for Odoo's export.

Menus: *Expenses > Advances > Overdue* and *Advance Allocations*; *Expenses > Configuration > Advance Policy* (one per company, editable by expense administrators without the Settings right). Employee form: *May Hold Several Open Advances* (HR officers).

## Roles

No new groups; the module uses Odoo's own expense and accounting roles.

| Role | Group | Can |
|---|---|---|
| Employee | internal user | own advances; sign the acknowledgement by e-mail link |
| Team approver | Expenses: Team Approver | approve/refuse and request signatures for their team's advances (record rule), never their own |
| Expense approver | Expenses: All Approver | approve/refuse any advance but their own; allocations; request signatures |
| Expense administrator | Expenses: Administrator | as approver, plus own advances, the policy and exemptions |
| Accountant | Accounting: Accountant/Billing | pay (signature rule permitting), request signatures, close with a cash return |
| HR officer | Employees: Officer | the employee exemption |
| Portal / public | - | nothing |

## Verifying it

```bash
cd /home/nikunj/Documents/workspace/V19/odoo
PYTHONPATH=<dir with websocket-client> ./odoo19e/bin/python odoo-bin \
  --addons-path=./addons,/home/nikunj/Cursor/enterprise,/home/nikunj/Documents/workspace/kx_custom_v19/v19_hr_migrated,/home/nikunj/Documents/workspace/kx_custom_v19/Modules/hr \
  -d <fresh_db> -i kx_expense_advance_sign --test-enable --test-tags /kx_expense_advance_sign \
  --http-port=<free port> --gevent-port=<free port> --stop-after-init
```

Expect `0 failed, 0 error(s) of 66 tests` and eight "tour succeeded" lines (tours are skipped, not failed, without `websocket-client`; check the log for "skipped"). The base module's own suite (`--test-tags /kx_expense_advance`) stays green with this module installed (16/16).

## Documentation and listing

- User guide, use cases, test plan, testing log, self-audit: `kx_custom_v19/dev_docs/kx_expense_advance_sign/`.
- Independence review: `review/changes.md` (scan `review/independence.json`, `review/scan.log`; controls `review/g8_core_control.txt`, `review/control-base-module.txt`).
- Listing page: `static/description/index.html`, the house canvas design, built from `listing-content.json` by the pinned generator `dev_docs/_shared/kx_canvas_generator/scripts/build_index.py` (content converted from the approved copy in `dev_docs/kx_expense_advance_sign/scripts/build_index_page.py` by `dev_docs/_shared/stepcards_to_canvas.py kx_expense_advance_sign --chip Sign`; art: `make_art.py`; logo: `build_logo.py`). The banner shares the feature titles of `listing-content.json`.
- Screens: `static/description/shots.json` (capture with `dev_docs/kx_expense_advance_sign/scripts/capture_shots.py`: 1440x1002 at device scale 2, stills 1030x717, `images/overview.gif` 900x626 by the listing skill's `make_gif.py`), `images/screens/manifest.json` (SHA-256 per capture).
- Banner: `static/description/banner.gif` (750x375, padded); unpadded film `docs/banner/banner-full.gif` (1620x1140), built by the banner kit's `build_banner.py` from `docs/banner/banner-config.json`.
- Non-code files outside Odoo's loading: `listing-content.json`, `review/`, `docs/`, `static/description/shots.json`.

## Support

sales@koderxpert.com · +91 74879 74892 (WhatsApp: https://wa.me/917487974892)
