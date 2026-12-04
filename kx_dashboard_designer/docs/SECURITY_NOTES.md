# Security notes — `ks_dashboard_ninja` 17.0.1.9.0

What the vendor module does that the KX rebuild must not. Prose and file
references only; no vendor code is reproduced here.

Ordered by how much damage the finding permits, not by how interesting it is.

---

## 1. SQL injection in the spreadsheet import — every cell is executed

**Where:** `models/ks_dashboard_ninja_items.py`, `insert_data_into_table`
(around line 1170) and the CSV twin `insert_data_into_csv_table` (around line
1395).

**What happens.** When a dashboard item's data source is Excel or CSV, the
module creates a model for the upload, then inserts the rows. It builds the
insert statement by string formatting: the column list is joined into the
statement as text, and **each cell value is wrapped in single quotes by
`"'{}'".format(…)`** with no escaping of any kind. The result is handed to
`cr.execute` on the main cursor, and `commit()` is called immediately
afterwards.

A cell whose text closes the quote and continues the statement is therefore
executed and committed. This is not a subtle failure of an escaping routine —
there is no escaping routine.

**Who can reach it.** The upload runs as the logged-in user, and creating the
backing model needs create access on `ir.model`, which Odoo core grants to
`base.group_system` only. So the injection is reachable by an administrator, not
by an ordinary employee. That is not much comfort: the payload arrives in a
**spreadsheet**, which is exactly the kind of file an administrator is sent and
asked to load, and nothing in the interface suggests the contents will be run.

**What KX does instead.** The spreadsheet data sources are dropped entirely
(`spec.md` §6.5). They are a data-import product inside a dashboard product, and
the safe version of them is Odoo's own importer, which already exists. No
statement in the KX module is built by formatting a value into it; identifiers
go through Odoo's `SQL.identifier` and values are parameters.

## 2. Every internal employee can create, change and delete every dashboard

**Where:** `security/ir.model.access.csv`.

Every model the module defines — the dashboard, the item, the filters, the
actions, the goals, the to-do records, the wizards — is granted
`1,1,1,1` to `base.group_user`.

The module's one group, "Show Full Dashboard Features"
(`security/ks_security_groups.xml`), is implied from `base.group_system` and is
consulted only to decide which controls the interface draws. It restricts
nothing: the access rules are what a direct RPC obeys, and they permit
everything to everybody.

So any logged-in employee can delete the finance dashboard, re-point another
one at a model they should not see, or add an item to somebody else's screen.

**What KX does instead.** A Dashboard Designer role for defining dashboards,
read for everyone else, and per-dashboard group access deciding who may open
one. The check that matters is applied in the method that acts, so it holds
against a direct RPC and not only against a hidden button — the pattern row 31
established and tested.

## 3. Two of Odoo's own access rules are widened, one of them badly

**Where:** the same file.

```
ir.ui.menu     → base.group_user   read + WRITE
ir.model       → base.group_user   read
ir.model.fields→ base.group_user   read
```

Odoo core grants `base.group_user` **read only** on `ir.ui.menu`, and write to
`base.group_system` (`odoo/addons/base/security/ir.model.access.csv`). This
module hands write to every internal user.

That is a privilege escalation with a dashboard label on it. An employee with
write on `ir.ui.menu` can rename any menu in the database, move it under
another, change which action it points at, or point Settings somewhere else.
None of it requires the dashboard interface — one RPC call does it.

The reason it is there is mundane: creating a dashboard creates a menu, and the
menu is created as the user rather than with `sudo()`.

**What KX does instead.** Menus are created with `sudo()` from a method that has
already established the caller holds the designer role, so no access rule needs
widening and nothing outside this module's own models is granted to anyone.
A test asserts that installing the module does not change what `base.group_user`
may do to `ir.ui.menu`.

## 4. Dashboards are not company-separated

**Where:** `security/ks_security_groups.xml`.

There is a record rule restricting **items** by `ks_company_id`, and none on the
dashboard itself. A dashboard is therefore visible across companies while its
items are filtered — a combination that produces a dashboard with holes in it
rather than an error, which is the harder failure to notice.

**What KX does instead.** The company rule is applied at the level users
actually navigate — the dashboard — and consistently with its items.

## 5. Group access is applied by writing to the menu, from a user-supplied list

**Where:** `models/ks_dashboard_ninja.py`, `write` (around line 170).

Changing a dashboard's group access writes `groups_id` onto the menu record with
`sudo()`, and in one branch writes it onto the module's **root** menu — so a
change to one dashboard's audience can alter who sees the whole app. The value
written is whatever came in on the record, and the caller's right to grant those
groups is not checked.

**What KX does instead.** A dashboard's audience is a field on the dashboard,
applied to that dashboard's own menu and to the generated screen's access rules
together, and only by a designer.

## 6. The AI feature sends business data to a third party

**Where:** `models/ks_ai_ninja_dashboard.py`, `models/ks_key_fetch.py`,
`views/ks_key_fetch.xml`.

An API key and endpoint are read from `ir.config_parameter` with `sudo()` and
used to send dashboard contents to an external service for narration, with
`gTTS` reading the reply aloud. The key model is granted `1,1,1,1` to
`base.group_user`, so every employee can read and change it.

**What KX does instead.** The feature is not carried over (`spec.md` §7). No
part of the KX module sends anything anywhere.

## 7. Smaller things, recorded for completeness

- **`safe_eval` on stored domains** is used throughout and is the right call —
  this is one thing the vendor gets right, and the KX module does the same.
- **`_cr.commit()` inside a model method** (the import path) breaks the caller's
  transaction boundary: a later failure cannot roll the import back.
- **A bare `except:`** around the import loop swallows every error, including
  the ones a user needs to see.
- **`compute_sudo=False`** is set on two computed fields but the surrounding
  reads are not similarly constrained, so the intent does not carry.
- **6,273 lines of the module's own JavaScript are shipped but commented out of
  the asset bundle**, and about 5 MB of `.map` files ship with it. Neither is a
  vulnerability; both are supply-chain surface and download weight for no
  benefit, and both are the kind of thing an audit will ask about.
- **amCharts 5 is bundled** (`spec.md` §6.1). Not a security defect, a licensing
  one, and it is the reason the KX module uses the Chart.js that Odoo 19 already
  ships.
