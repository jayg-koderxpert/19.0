# Enhancement ideas — `kx_dashboard_designer`

Improvements worth making in the KX version, with the reasoning. Numbered so
`spec.md`, the review and the self-audit can refer to them.

Anything marked **rejected** stays rejected; the reason is recorded so it is not
proposed again in six months.

---

## Accepted — build these

### E1. Charting comes from Odoo, not from a bundled library

Odoo 19 ships Chart.js and declares it as `web.chartjs_lib`. Including that
bundle gives nine chart shapes with no third-party licence, no 12 MB of assets,
and — the part that matters over time — no library to re-test and re-ship on
every Odoo release. It is also the same library the standard graph view uses, so
a dashboard chart and a graph view of the same data will agree.

### E2. Items read as the reader, through the ORM

Every item's figure is produced by `_read_group` as the logged-in user. Record
rules apply, multi-company applies, and an item over a model the reader cannot
access says so rather than showing a number.

Worth stating because it is the opposite of row 31's `kx_report_builder`, and
for a good reason: a report is a database view and *cannot* carry record rules,
while a dashboard item is an aggregate query the ORM is perfectly happy to run.
Leaving the ORM there would buy nothing and cost the guarantee.

### E3. One query per item, not one per option

The vendor issues a separate `read_group` per measure, per comparison period and
per goal line. 19.0 has `_read_grouping_sets`, which performs several groupings
in one round trip. A dashboard of twenty items should be twenty queries, not
sixty.

### E4. The grid is CSS grid plus one small drag handler

Positions are (column, row, width, height) on the item, and the layout is
rebuilt from them. gridstack is MIT and would be defensible, but a dashboard
grid is a solved problem in CSS and the drag handling is perhaps 150 lines. One
fewer library to carry.

### E5. Refresh that does not stack

The vendor refreshes on an interval regardless of whether the previous fetch has
returned. A dashboard left open on a wall display accumulates requests. The KX
version fetches once per interval, skips the tick if one is still in flight, and
stops entirely when the tab is hidden.

### E6. A dashboard is removable without trace

The menu, the client action and the dashboard's own records all go together when
the dashboard is deleted, and all of them go when the module is uninstalled —
verified by asking PostgreSQL directly, as row 31 does. A menu pointing at a
deleted action breaks the menu tree for everybody, so this is checked rather
than assumed.

### E7. Say what an item is measuring, on the item

Every tile shows a number; almost none of them say what the number is. The KX
tile carries its measure and period as a subtitle — "Sum of Total, this quarter"
— so a screenshot of a dashboard is still meaningful a month later. Cheap, and
the single most common complaint about dashboards in general.

### E8. A domain that no longer parses fails on its own item

A removed field or an uninstalled model should break one tile, visibly, with the
reason — not the dashboard. Each item is fetched independently and a failure is
rendered in place.

### E9. Group-by that reads properly

A many2one groups by name, a selection by its label, a date by a chosen
interval. All three are things the ORM already knows; the vendor rebuilds them
by hand in several places. Row 31 found the same thing about selection fields
and the fix was ten lines.

### E10. Export the item's data, not a picture of it

XLSX and CSV of the rows behind an item, produced from the same query that drew
it. No canvas rasterising, no jsPDF, no html2canvas. If somebody wants the
picture, the browser prints it.

---

## Considered and deferred

### D1. A dashboard as a portal page

Sharing a read-only dashboard with a customer is a real request, and it is a
different security problem: a portal user has no employee record rules to lean
on. Worth doing deliberately, later, not as a flag on this one.

### D2. Scheduled email of a dashboard

The vendor ships a cron and a KPI-mail model for it. It needs the PDF rendering
this module deliberately does not have, and an emailed dashboard is usually a
report — which row 31 already covers. Revisit only if asked.

### D3. Alternative layouts of one dashboard

The vendor's "child dashboards". A reasonable idea for a screen shown on both a
wall display and a laptop. Not in the first version; the data model should leave
room for it, which it does by keeping geometry on the item rather than in a blob.

---

## Rejected — do not revisit

### R1. Uploading a spreadsheet to create a model

`SECURITY_NOTES.md` #1. Even with the injection fixed, this is a data-import
feature wearing a dashboard's clothes: it creates models and fields at run time,
it needs `ir.model` create access, and Odoo's own importer already does the job
properly. A customer who wants to chart a spreadsheet imports it first.

### R2. Bundling amCharts, or any commercial charting library

`spec.md` §6.1. It carries a licence obligation into every copy of the module we
sell, for chart types that are the least used. If a customer genuinely needs a
funnel or a geographic map, that is a conversation about a licence, not a
default.

### R3. AI narration of a dashboard

It sends business data to a third party, it needs an API key stored in the
database, and the vendor's own version grants every employee write access to
that key. It is also not what row 32 is priced for.

### R4. Widening any of Odoo's access rules

`SECURITY_NOTES.md` #3. Whatever the module needs to do to a menu, it does with
`sudo()` from code that has already checked the caller's role. There is no
circumstance in which shipping a wider `ir.ui.menu` rule is the answer.

### R5. One model with every option on it

The vendor's item model is 4,534 lines and about 250 fields because every option
for all eighteen types lives on one record. It is why forty onchange handlers
exist and why the file cannot be read. Whatever the KX split turns out to be, it
is not this.
