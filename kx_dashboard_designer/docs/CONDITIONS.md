# Data Conditions (1.1.14)

A widget keeps only the records that pass its **Data Conditions**: rules, a formula, or both (the
rules and the formula are joined with AND). They narrow every figure the widget shows - tile and KPI
values and their comparison with the period before, chart groups, Split By series (own or related
model), drill-down levels, lists, totals and counts, exports - and the records a click opens. The
dashboard's period and filters apply on top, as before.

## In the form

| Part | What it does |
|---|---|
| **Add a condition on** | Lists the widget's model, then every model its records lead to - directly, two or three steps away, through many-to-one, one-to-many and many-to-many fields - each with its route ("Product Category · via Product › Product Template › Product Category"). A pick adds a rule on that model's name ("contains", nothing typed yet, so it keeps everything until a value is written), ANDed with the rules already there. |
| **Rules** | Odoo's own rule editor: any field of the model or of a related one (the field picker follows relations), operators by field type (text: is / is not / contains / does not contain; numbers: = ≠ > < ≥ ≤ and between; dates: before / after / between; yes/no: set / not set; choices: is / is not / is in / is not in; relations: is in / is not in, or a field of the related records), values, AND / OR, nested groups, New Rule, the trash button per rule, and the live record count. |
| **Formula** | Arithmetic between fields, which a rule cannot express - see below. |
| **Preview** | Under the formula: the formula written back as the dashboard reads it, and how many of the records the rules keep also match it (before the dashboard's period and filters). A formula that does not read says what is wrong and where. |
| **Clear all conditions** | No rules, no formula. Undone by Discard. |

Through a "many" field a condition means "any of them": *Product Attribute name is Color* keeps the
lines whose product has an attribute value of the attribute Color.

## Formulas

```
price_unit * product_uom_qty > 50000
product_uom_qty > 5 and price_subtotal > 10000
discount > 10 or not (state == 'sale')
product_id.product_tmpl_id.list_price - price_unit >= 10
order_id.date_order >= '2026-01-01' and order_id.date_order < '2026-07-01 00:00'
order_partner_id == 7
```

- **Values:** numbers, text in quotes, `true` / `false`, dates as `'2026-01-31'` (date and time:
  `'2026-01-31 14:30'`, UTC as Odoo stores them).
- **Fields:** of the widget's model, or of a model reached through many-to-one fields
  (`product_id.product_tmpl_id.categ_id.name`), at most three steps; stored fields only.
- **Arithmetic:** `+ - * /` on numbers, unary minus, parentheses. A division by zero gives "no value",
  so that record does not match.
- **Comparisons:** `== != > < >= <=` (`=` and `<>` too). Numbers with numbers, dates with dates or a
  date in quotes, text and choices with text (`==` / `!=`; a choice must be one of the field's values),
  yes/no with `true` / `false`, a record field with a record id.
- **Logic:** `and`, `or`, `not` (also `&&`, `||`, `!`), on comparisons or yes/no fields.
- **Empty values:** an unset number counts as 0 and an unset yes/no as no, as Odoo shows them; an unset
  text, choice or date is "no value", which only `!=` matches.

## How it is evaluated (`models/formula.py`)

- **Never as Python.** A tokenizer and a recursive-descent parser know only the constructs above;
  anything else is refused with its position (`__import__(...)`, `;`, unknown words). Length, node count
  and depth are capped.
- **Checked against the model** on save, in the preview and before every read: each field exists, is
  stored, each step is a many-to-one, and each value is used with the type it has.
- **Compiled to one SQL expression** with `odoo.tools.SQL` - values as parameters, columns through the
  model's `_field_to_sql`, which also checks the user may read the field - and handed to the ORM as
  `Domain.custom`. PostgreSQL does the filtering; no record is read into Python to filter it.
- **Security:** the widget's model is searched as the reader, so access rights and record rules apply
  as for any condition. A step to a related model joins only the rows the reader may see (the same
  subselect Odoo's own group-by uses), so a formula cannot test a value of a record the reader cannot
  read. The joins have aliases of their own (`kxf_`), so they never meet the joins of a Split By.
- **Clicking a figure:** an action's domain travels to the browser, SQL cannot, so the formula is
  replaced there by the ids of the records it keeps, read as the reader.

## Routes ("Add a condition on", Split By Model)

Breadth first from the widget's model, through stored relational fields only (many-to-one for Split
By; any relation for conditions), models the policy allows and the designer may read; a model keeps the
routes of the distance it is first reached at (at most six), and `create_uid` / `write_uid` come last.
Models with no table and a search of their own (`account.code.mapping`) are never a step: they cannot
be searched through a path. Every route offered on `sale.order.line`, `res.partner`,
`account.move.line` and `crm.lead` was run as a condition: all valid.
