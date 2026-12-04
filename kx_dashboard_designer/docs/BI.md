# Analysis features (1.1.15)

Five features that bring the dashboard closer to a BI tool, all read live from Odoo as the person
looking (or the person a report or alert is for): access rights and record rules apply everywhere.

## 1. Measures

| Measure | What it gives | Notes |
|---|---|---|
| **Distinct count** | How many different values a field takes: customers, orders, products | Any field a chart can group by. Does not add up across groups, so a split chart never folds it into "Others" |
| **Calculated (formula)** | Aggregates combined with `+ - * /` | See below |
| Count, Sum, Average, Min, Max | As before | |

**Calculated measures** - `sum(price_subtotal) / count_distinct(order_id)` (average order value),
`sum(margin) / sum(price_subtotal) * 100` (margin %), `sum(price_subtotal) / sum(product_uom_qty)`
(average price). Aggregates: `count()`, `count_distinct(field)`, `sum`, `avg`, `min`, `max` of a stored
number field of the widget's model. Read by the module's own parser (never `eval`); each aggregate is
one aggregate of a single `_read_group`, so a group costs one query whatever the formula. A division by
zero is "no value". Groups are sorted after reading (at most 2,000 per chart). A pie's "Others" and a
split chart's "Others" series are exact when the formula is made of sums and counts only.

**Show values as** (charts and pivot tables, for counts and sums): *Value*; *% of total* - each figure
as a share of the total of every record the widget counts, groups not shown included; *Running total*
- each figure plus all before it along the axis (not for pie, polar or radar).

**Periods**: Week, Month, Quarter and Year to Date were already there, with the same span a period
earlier for a KPI's comparison.

## 2. Pivot tables and combo charts

**Pivot Table** (Shown As): rows from Group By (dates by interval), columns from Split By - the widget's
own model or a related one (Product Category through Product) - the measure in every cell, and a
total per row, per column and overall. The totals are read, not added: a row's average is the average
of its records, a column's distinct count counts each value once. Up to Groups Shown rows and twelve
columns. A cell, a row or a column header opens its records (or selects, see 4). Exports with its totals.

**Combo Chart (Columns and Line)**: the measure as columns, a second measure - the **Line** measure,
any kind including a formula - as a line on its own axis on the right, over the same groups.

## 3. Cross-filtering and slicers

**Slicer** (Shown As): the values of one field (Group By) with how many records have each - the fifty
most common, dates in order. Picking values (several at once) filters every other widget.

**Clicks Filter The Dashboard** (dashboard Settings): clicking a bar, slice, point or pivot cell
selects it; clicking it again unselects. Ctrl or Cmd + click still opens the records or drills down.

Either way, what is selected shows as a chip in the filter row (remove one, or Clear selection), every
download follows it, and so does every click-through. The widget a selection was made on is not
narrowed by it - it shows it (the rest of a chart fades, a pivot cell is lit, a slicer value is on).

A selection reaches other widgets by field: on the same model as is; on another model through the field
of the same name, type and related model when it is stored there (a slicer on contacts' Country also
filters a widget on states). Where it cannot apply, the card says "Filter not applied: ...". Keys are
checked against their field as a click-through checks them; a selection that no longer fits its widget
is left out.

## 4. Data alerts

The **bell** on a tile or a KPI: "tell me when this figure is above / at least / below / at most /
equals / is not ...", checked every hour or every day (Configuration > Alerts to see and change them). The figure
is read **as the person notified** - their rights, the dashboard's period and its filters that are on
by default - and they are told once in Odoo (inbox or email, as their preferences say), linked to the
dashboard, when the condition becomes true; again only after it has been false in between. Alerts are
personal (dashboard administrators see all). Scheduled job: *Business Dashboards: check alerts*.

## 5. Scheduled reports

The **envelope** in the dashboard's header (Configuration > Scheduled Reports): every day, week (which day) or
month (which day), at an hour in a time zone, each recipient gets an email with an Excel workbook - one
sheet per widget, the same table the download gives (pivot totals included) - read **with their own
rights**, the dashboard's period and its default filters. Anyone who can open a dashboard can schedule
it for themselves; its owner, editors and administrators can add other people. Someone who can no longer
open it is skipped, and the schedule says so. Send Now sends at once. Scheduled job: *Business
Dashboards: send scheduled reports*; the emails go through Odoo's outgoing mail queue.

## 6. Dot column and range charts (1.1.16)

**Dot Column Chart**: a column chart whose columns are stacks of dots, with the widget's figure for all
its records as a headline above. Same measures, Split By, sorting, clicks and selections as a bar chart.
Split series stack in tones of the theme colour (up to three; more take the palette). No value axis -
hover a column for its value.

**Range Chart (Min, Max and Average)**: needs a number field (the measure is that field). For each group,
a capsule from the lowest to the highest value and a dot on a stem at the average; with a Split By, up to
four series side by side (the largest). The headline is the overall average. Clicking a capsule opens its
records (or selects it). Not for "% of total" or running totals.

**Reference Line** (charts with a value axis): a dashed line at a value; the scale always reaches it.

## Requirements and limits

- Depends on Odoo's **mail** app (installed with most apps already) for alerts and reports.
- A calculated measure reads fields of the widget's own model; for a related model's numbers, build the
  widget on that model, or use a Split By / condition through the relation.
- A slicer lists fifty values; a pivot table twelve columns; at most twenty selections at once.
