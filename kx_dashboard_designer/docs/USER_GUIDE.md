# Dashboard Designer - User Guide

**Module:** Dashboard Designer (`kx_dashboard_designer`) · **Version:** 19.0.1.1.0 ·
**Odoo:** 19.0, Community or Enterprise · **Publisher:** KoderXpert Technologies Private Limited

This guide is for the people who build dashboards, the people who read them,
and the testers who check both. It describes the module exactly as it appears on
screen. Every example uses the demo database `kx_dashboard_v2_test` and its users
(see section 2.3). The numbered test scenarios are in the companion document
**USE_CASES**.

---

## 1. What this module does

Dashboard Designer puts the numbers a team watches on one screen, without
programming. You pick a kind of record (sales orders, opportunities, contacts),
say which of them count, what to measure and how to group them, and the result
is a tile, a KPI, a short list or one of nine charts. You arrange these
"widgets" on a grid, share the dashboard with exactly the people who need it,
and add it to a menu when it is ready.

Readers choose the period they want to see, switch filters on and off, add
their own conditions, click a bar to see what it is made of, open the records
behind any figure, and download the data. **Every figure is worked out as the
person looking at it**, so two people may correctly see different numbers on the
same dashboard.

**Who it is for:** managers and team leads who want a screen of figures
(readers); the people in each team who build those screens (designers); and the
administrator who decides who may do what.

---

## 2. Before you start

### 2.1 What must be installed

- Odoo 19.0 with the **Dashboard Designer** module installed. It needs only
  Odoo's own base and web modules.
- The apps whose records you want to chart (for the demo database: Sales, CRM
  and Contacts).
- Developer mode is **not** needed for anything in this guide.

### 2.2 How to check that the module is installed

1. Log in as an administrator.
2. Open the **Apps** menu, remove the "Apps" filter in the search box, and
   search for `Dashboard Designer`.
3. The card says **Installed**. Its version, shown under *Module Info* when you
   open it, is **19.0.1.1.0**.
4. The main menu (the grid of apps) now has an app called
   **Business Dashboards**.

> Do not confuse **Business Dashboards** (this module) with **Dashboards**, an
> app that Odoo itself installs together with Sales and other apps. They are
> unrelated.

The demo database also has the companion module **Dashboard Query Widgets and
Wallboard** installed. It adds an **Open As Wallboard** button and the
**Wallboard Rotation**, **Show The Whole Dashboard**, **From Report** and
**Built From** fields you may notice on the forms. Those belong to the
companion module and are described in its own guide, not here.

### 2.3 The demo database and its users

| | |
|---|---|
| Database | `kx_dashboard_v2_test` |
| Company | Quillfeather & Pine Supply Co. (fictional), Brussels, euros |
| Data | 36 customer companies, 13 contact people, 12 products, 230 sales orders over 20 months, 110 opportunities, sales teams **Benelux** and **International** |
| Password for every user below | `Quill-Pine-2026!` (test data only; never reuse it) |

| Log in as | Name | Role in this module | Other rights |
|---|---|---|---|
| `admin` | Morgan Ellery | Administrator (automatically, as a Settings administrator) | everything |
| `ada` | Ada Lindqvist | Administrator | Sales: Administrator |
| `dana` | Dana Whitfield | Designer; owns Sales Overview, Sales Pipeline and Company Overview | Sales: all documents |
| `eli` | Eli Okafor | Designer; **editor** of Sales Overview and Sales Pipeline; owns Team Leads Weekly | Sales: all documents; member of group *Sales Team Leads* |
| `rita` | Rita Calloway | Reader (in group *Sales Team Leads*) | Sales: all documents |
| `uma` | Uma Brennan | Reader (named personally on two dashboards) | Sales: **own documents only** |
| `oscar` | Oscar Pietersen | Reader with no dashboard shared with him, except the one open to everyone | no Sales rights |
| `sam`, `priya` | Sam Hollis, Priya Natarajan | Readers, not in any audience except the open one | Sales: own documents |
| `paula` | Paula Grant | none - a **portal** user (a customer contact) | no access to the back office |

The four dashboards of the demo database:

| Dashboard | Owner | Who may open it | In a menu? | What it shows off |
|---|---|---|---|---|
| **Sales Overview** | Dana (Eli is an editor) | group *Sales Team Leads*, plus Uma by name | yes - for the team leads, Uma, Dana, Eli and administrators | KPI with target, tiles, a chart that drills Year > Quarter > Month > Day, a chart that drills into customers, a doughnut, a list with dates and "Open with"; filters *Without cancelled* (on by default), *Large orders (5,000+)*, and the group *Team* (Benelux / International); filterable fields Salesperson, Sales team, Customer, Order date |
| **Sales Pipeline** | Dana (Eli is an editor) | group *Sales Team Leads*, plus Uma | no | pipeline by stage drilling into salesperson then customer; a filter group *Priority* |
| **Company Overview** | Dana | everyone in the company | yes, for everyone | customers by country drilling into cities; filterable field Country |
| **Team Leads Weekly** | Eli | group *Sales Team Leads* | no | a designer's own dashboard |

---

## 3. Configuration, in order

Do these once, in this order. Sections 3.4 onwards are per dashboard.

### 3.1 Give each person a role

**Where:** *Settings → Users & Companies → Users →* open the person → the
**Business Dashboards** line in the access rights.

| Choice | What the person can do |
|---|---|
| *(empty - shows "Read only")* | Read the dashboards shared with them. This is every internal user by default. |
| **Designer** | Also build dashboards, and change the ones they own or edit. |
| **Administrator** | Also change and delete every dashboard of their companies, transfer ownership, edit the Model Policy, and put a dashboard under another app's menu. |

- **Default:** empty (reader) for new users.
- Settings administrators are dashboard Administrators automatically; you
  cannot take that away from them on this line.
- Nothing has to be set first.
- Taking the Designer role away from an editor does not remove them from the
  dashboard's Editors list; they are shown struck through and can no longer
  change it until the role is given back.

### 3.2 The Model Policy (administrators)

**Where:** *Business Dashboards → Configuration → Model Policy* (only
Administrators see this menu).

Dashboards are never allowed to read Odoo's technical and security-sensitive
records: system settings, access rules, API keys, login logs, devices, the mail
plumbing and similar. The Model Policy is a short list of **exceptions** to
that rule.

- **Default:** empty - no exceptions.
- **Add an exception:** press **New**, choose the **Model** (only the refused
  ones are offered), write **Why** (for whoever reviews the list later), save.
- **Effect:** designers can now choose that model for a widget, if they can read
  it themselves. Every figure is still read as each reader, under that model's
  own access rules.
- **Remove an exception:** delete the line. Widgets already built on that model
  stay, but their card says the model is not allowed.

### 3.3 Each person's time zone and language

**Where:** each user, top-right avatar → **My Preferences** → **Timezone** and
**Language**. (Administrators can also set them on the user's form.)

These decide how dates and times appear on dashboards:

- Periods such as *Today* and *This Week* start at midnight **in the reader's
  time zone**, and charts by day or hour group in that zone.
- A **date and time** in a list widget (for example the *Order Date* of an
  order) is shown in the reader's time zone, in the date format of their
  language, without seconds - exactly as on Odoo's own lists. A reader in
  Brussels sees `10/01/2026 10:51 AM` where a reader in Kolkata sees
  `10/01/2026 02:21 PM` for the same order. A plain **date** (no time) never
  moves with the time zone.
- The same applies to the day and hour labels a chart writes in its breadcrumb,
  to the title of the list that opens when you click a day or an hour, and to
  downloads (section 5.9).
- **Default:** whatever was set when the user was created (Europe/Brussels and
  English (US) for every demo user).

### 3.4 A dashboard's own settings

**Where:** *Business Dashboards → Configuration → Dashboards →* open one (or
**New**); or, on the dashboard itself, the ⚙ button → **Settings**.

| Setting | What it does | Default |
|---|---|---|
| **Name** | Shown in the switcher, the menu and the page | - (required) |
| **Description** | A sentence about what the dashboard is for, shown under the widgets | empty |
| **Default Period** | The period every widget with a date follows when someone opens the dashboard; each reader can change it for themselves | All Time |
| **From** / **To** | Only with *Between Two Dates*: the first and last day included. Leave either empty to leave that side open | empty |
| **Refresh** | How often the dashboard re-reads its figures while open: Never, Every minute, 5, 15, 30 minutes, Every hour | Never |
| **Active** | Switch off to archive the dashboard (hidden everywhere, kept) | on |

Who may change them: the owner, the editors and Administrators.

### 3.5 Sharing: who may change it, who may open it

**Where:** the dashboard form → **Sharing** page.

| Setting | What it does | Default |
|---|---|---|
| **Owner** | The person responsible. Must be a Designer. Only the owner and Administrators may change the owner or the editors, or delete the dashboard | whoever created it |
| **Editors** | Designers who may change the dashboard with the owner. They may archive it but not delete it | empty |
| **Shared With Users** | People who may open it | empty |
| **Shared With Groups** | Members of these groups may open it | empty |
| **Company** | (multi-company databases only) The company the dashboard belongs to; empty = every company | current company |

**Leave both "Shared With" lists empty and every internal user of the company
may open the dashboard.** Anybody outside the audience can neither open it nor
read its definition (its widgets and filters) any other way.

When you hand a dashboard to a new owner, the previous owner is added as an
editor (remove them afterwards if they should not keep it). A copy made with
*Duplicate* belongs to whoever copied it, keeps the same audience, has no menu,
and is called "… (copy)".

### 3.6 Showing a dashboard in a menu

**Where:** the dashboard form → **Sharing** page → *Menu* block, and the
**Show In Menu** / **Remove From Menu** buttons at the top of the form.

| Setting | What it does | Default |
|---|---|---|
| **Shown In Menu** | Ticked automatically when the dashboard is in a menu. You cannot tick it yourself | off |
| **Menu Name** | The menu entry's text | the dashboard's name |
| **Under Menu** | Where the entry goes. Designers can only choose *Business Dashboards*; Administrators may also choose the top menu of another app (for example *Sales*) | Business Dashboards |
| **Order in Menu** | Position among the other entries (lower comes first) | 10 |
| **Menu Outside Policy** | Shown only for a menu that an older version put somewhere the current rules would not allow. Only Administrators can move or remove it | - |

A dashboard appears in a menu **only** when someone presses **Show In Menu** -
never because it was created, copied or imported. **The menu entry is shown to
exactly the people who may open the dashboard:**

- the members of its **Shared With Groups**;
- the people in its **Shared With Users** (named people only is fine);
- its **owner** and its **editors**, whether or not they are in those groups;
- **dashboard administrators** (and Settings administrators);
- and of those, only people with access to the dashboard's **Company** - a user
  of another company never gets the entry.

When both *Shared With* lists are empty (everyone in the company may open it),
the entry is shown to every internal user, as before.

Nothing needs to be done to keep this right. Behind the scenes each published
dashboard has a hidden group, *Dashboard menu #… : <name>*, that Odoo uses to show
the entry to those people. It is updated by itself whenever the owner, editors,
audience or company change, when someone joins or leaves an audience group,
gains or loses the Administrator role or access to a company, or is archived,
and it is removed with the menu (*Remove From Menu*, or deleting the
dashboard). It grants nothing but the menu entry. It does not appear on a
user's *Access Rights* page; in developer mode it is listed under *Extra
Rights* like Odoo's other technical groups - leave it alone: hand changes are
undone at once.

Three things to know:

- An editor who has lost the Designer role can still open the dashboard (and
  so keeps its menu entry); they just cannot change it any more.
- A dashboard open to **everyone in a company**, in a database where some
  users have no access to that company, shows its entry to them too - they get
  *This dashboard is not shared with you* if they click it. A yellow warning on
  the Sharing page says how many such users there are, and **Show In Menu**
  asks for confirmation first. Share the dashboard with groups or people
  instead to show the entry to exactly them.
- The entry is shown whichever company is currently selected in the company
  switcher. A person who may open a dashboard of company B but is working in
  company A sees the entry; switch to company B to open it.

### 3.7 Filters offered on the dashboard

**Where:** the dashboard form → **Filters** page.

These are the buttons on the dashboard's filter bar. Readers switch them on and
off for themselves.

| Column | What it does | Default |
|---|---|---|
| **Name** | The button's text | - (required) |
| **Group** | Filters switched on together that share a group are combined with **OR** (Benelux *or* International). Different groups, and filters without a group, are combined with **AND** | empty |
| **On By Default** | The filter starts switched on when someone opens the dashboard; each reader can switch it off | off |
| **Applies To** | The kind of record the filter is about (technical name, such as `sale.order`). It only affects widgets over that kind of record; leave empty to apply to every widget whose records have the fields the filter uses | empty |
| **Domain** | The filter's condition, in Odoo's filter notation, for example `[('state', '!=', 'cancel')]` | `[]` |
| **Conditions** | Read-only summary of a filter that was saved from the dashboard with **Save as filter** | - |
| **Private To** | Filled in when a reader saved the filter for themselves; nobody else sees it | empty |

A widget whose records a filter does not fit says so on its card:
*Filter not applied: …*. A group of filters either applies to a widget as a
whole or not at all.

### 3.8 Filterable fields (readers' own conditions)

**Where:** the dashboard form → **Filterable Fields** page → **Add a line**.

A filterable field is a field readers may use in **Add condition** on the
dashboard - without ever typing a filter themselves.

| Setting | What it does |
|---|---|
| **Shown As** | What readers pick, for example *Salesperson* |
| **On Models** | One line per kind of record the dashboard reads: the **Model** and the **Field** it means there (Salesperson is the *Salesperson* field on sales orders and on opportunities). Every line must be the same kind of thing (a person, a date, a number…) |
| **Type** / **Models** (in the list) | Filled in automatically: the kind of value, and the models it is mapped onto |

Only stored fields of these kinds can be offered: text, choice, record (such as
a customer or salesperson), yes/no, date, date and time, whole number, number,
amount. At most 20 per dashboard, each on at most 10 models.

### 3.9 Widgets

Widgets are added from the dashboard itself (**Add widget**) or from the
dashboard form's **Widgets** page. Every setting is listed in section 4.2.

---

## 4. Field reference

"Who can edit" means: the owner, the editors and Administrators, unless the
table says otherwise. Readers never edit any of these.

### 4.1 Dashboard (Configuration → Dashboards → a dashboard)

| Field (as shown) | Where you'll see it | What to enter | Required? | Default | What it changes | Who can edit it |
|---|---|---|---|---|---|---|
| Name | top of the form | e.g. `Sales` | Yes | - | name everywhere | owner, editors, admins |
| Description | under the name | a sentence | No | empty | text under the widgets | owner, editors, admins |
| Default Period | main block | one of the periods (section 5.4) | Yes | All Time | period every dated widget starts with | owner, editors, admins |
| From / To | main block, only with *Between Two Dates* | dates | No | empty | the dashboard's own date range | owner, editors, admins |
| Refresh | main block | Never … Every hour | Yes | Never | automatic re-reading while open | owner, editors, admins |
| Active | main block | on/off | - | on | off = archived | owner, editors, admins |
| Widgets | main block | - | - | - | read-only count | nobody (automatic) |
| Visible To | main block, and the Dashboards list | - | - | - | read-only summary of the audience, e.g. "Visible to: Sales Team Leads, plus Uma Brennan" or "Everyone in the company" | nobody (automatic) |
| Widgets page | notebook | widget lines | No | empty | the widgets | owner, editors, admins |
| Filters page | notebook | filter lines (section 3.7) | No | empty | the filter bar | owner, editors, admins |
| Filterable Fields page | notebook | field lines (section 3.8) | No | empty | what **Add condition** offers | owner, editors, admins |
| Owner | Sharing page | a Designer | Yes | creator | who is responsible; who may delete | owner, admins |
| Editors | Sharing page | Designers | No | empty | who else may change it | owner, admins |
| Shared With Users | Sharing page | users | No | empty | who may open it | owner, editors, admins |
| Shared With Groups | Sharing page | groups | No | empty | who may open it; who sees its menu | owner, editors, admins |
| Company | Sharing page (multi-company only) | a company | No | current | which company sees it | owner, editors, admins |
| Shown In Menu | Sharing page | - | - | off | read-only; set by Show In Menu | nobody directly |
| Menu Name | Sharing page | text | No | dashboard name | the menu entry's text | owner, editors, admins |
| Under Menu | Sharing page | Business Dashboards (designers); also another app's top menu (admins) | No | Business Dashboards | where the menu entry goes | owner, editors, admins |
| Order in Menu | Sharing page | a number | No | 10 | position of the entry | owner, editors, admins |
| Menu Outside Policy | Sharing page, only when set | - | - | - | read-only flag on a menu from an older version | nobody (admins move it) |
| Menu / Action | Sharing page, only once published | - | - | - | read-only links to what was created | nobody |

### 4.2 Widget (Add widget, Edit, or Configuration → Widgets)

| Field (as shown) | Where you'll see it | What to enter | Required? | Default | What it changes | Who can edit it |
|---|---|---|---|---|---|---|
| Name | top | e.g. `Orders this quarter` | Yes | - | the card's title | owner, editors, admins |
| Dashboard | *What it reads* (hidden when the dashboard is obvious) | a dashboard | Yes | the current one | where the widget lives | owner, editors, admins |
| Model | *What it reads* | a kind of record; the list offers only what the Model Policy allows **and** you can read | Yes | - | what is counted | owner, editors, admins |
| Domain | *What it reads* | which records count, built with Odoo's filter editor | No | all records | the records counted | owner, editors, admins |
| Shown As | *What it shows* | Tile, KPI, List, Bar, Horizontal Bar, Line, Area, Pie, Doughnut, Polar Area, Radar, Scatter Chart | Yes | Tile | the widget's shape | owner, editors, admins |
| Measure | *What it shows* | Count of records, Sum, Average, Minimum, Maximum | Yes | Count of records | the figure | owner, editors, admins |
| Measure Field | *What it shows*, unless counting | a number or amount field | when not counting | - | what is added up | owner, editors, admins |
| Group By | *Grouping* (not for Tile/KPI) | a field | for charts | - | the chart's axis | owner, editors, admins |
| Interval | *Grouping*, when Group By is a date | Hour (date-and-time only), Day, Week, Month, Quarter, Year | No | Month | size of each date group | owner, editors, admins |
| Split By Model | *Grouping* (bar, line, area, radar, scatter) | the widget's model, or a model its records lead to (one to three steps, shown with the route) | No | empty | which model's field splits the chart; Split By appears once it is chosen | owner, editors, admins |
| Split By | *Grouping*, once a Split By Model is chosen | a record, choice, yes/no or text field of the Split By Model | Yes, with a Split By Model | empty | separate series per value | owner, editors, admins |
| Groups Shown | *Grouping* (charts) | 1-366 | No | 12 | how many bars/points are drawn (pies: at most 10 plus *Others*) | owner, editors, admins |
| Order | *Grouping* (charts) | Automatic, Largest first, Smallest first, By label ascending/descending | Yes | Automatic | order of the groups (Automatic = largest first, or oldest first for dates) | owner, editors, admins |
| Rows Per Page | *Grouping* (lists) | 5-50 | No | 10 | rows per page on the card | owner, editors, admins |
| Sort Rows By / Descending | *Grouping* (lists) | a field, and a tick | No | empty | row order | owner, editors, admins |
| Date Field | *Period* | a date or date-and-time field | No | empty | which date the period applies to; empty = the widget ignores periods | owner, editors, admins |
| Period | *Period*, with a date field | Follow the dashboard, Its own period, Its own dates, Ignore the period | Yes | Follow the dashboard | how the period applies | owner, editors, admins |
| Pinned Period | *Period*, with *Its own period* | one period | with *Its own period* | - | the widget's fixed period | owner, editors, admins |
| From / To | *Period*, with *Its own dates* | dates (To included to the end of the day) | No | empty | the widget's fixed dates | owner, editors, admins |
| Compare With Previous | *Period* (tiles and KPIs with a date field) | tick | No | off | shows the period before and the change | owner, editors, admins |
| Show Target | *Target* (KPIs) | No target, As a number, As a progress bar | Yes | No target | target display | owner, editors, admins |
| Target | *Target* (KPIs) | a number | No | - | the figure to reach | owner, editors, admins |
| Higher Is Better | *Target* (KPIs) | tick | No | on | whether a rise is green (good) or red (bad) | owner, editors, admins |
| Preview | right-hand side | - | - | - | draws the widget as you change it, read as **you**; nothing is saved | - |
| Columns page | lists only | lines of **Field** and **Shown As** (a heading of your own) | at least one for a list | - | the list's columns | owner, editors, admins |
| Drill-Down page | charts only | up to 4 lines: **Group By**, **Interval** (dates), **Shown As** (empty = as the widget), **Order**, **Groups Shown** | No | empty | what a click on a bar shows next | owner, editors, admins |
| Colour | Appearance | Slate, Indigo, Teal, Amber, Rose, Emerald | Yes | Indigo | card colour | owner, editors, admins |
| Icon | Appearance (tiles) | pick from the list, or a Font Awesome name such as `fa-shopping-cart` | No | empty | the tile's icon | owner, editors, admins |
| Decimals | Appearance | Automatic, None, One … Four | Yes | Automatic | decimals shown (Automatic: whole numbers bare, others with two) | owner, editors, admins |
| Unit | Appearance | None, Company currency | Yes | None | adds the currency: the records' own when they all share one, otherwise the company's (amount fields only) | owner, editors, admins |
| Legend | Appearance (charts) | Automatic, Always, Never | Yes | Automatic | the chart legend | owner, editors, admins |
| Open Records On Click | Appearance | tick | No | on | clicking opens the records behind the figure | owner, editors, admins |
| Open With | Appearance, when clicking opens records | a window action on the same model that you may use yourself | No | empty | opens the records in that action's views instead of a plain list (if the reader may use it) | owner, editors, admins |
| Refresh | Appearance | As the dashboard, Never … Every hour | Yes | As the dashboard | this widget's own refresh | owner, editors, admins |
| Active | Appearance | on/off | - | on | off = hidden from the dashboard | owner, editors, admins |
| Column / Row / Width / Height | Appearance → *Position on the grid* | numbers (12 columns across) | No | 0 / 0 / 3 / 4 | position; normally set by dragging | owner, editors, admins |

### 4.3 Model Policy line (Configuration → Model Policy)

| Field (as shown) | Where | What to enter | Required? | Default | What it changes | Who can edit it |
|---|---|---|---|---|---|---|
| Model | list | a refused model, e.g. *Activity Type (mail.activity.type)* | Yes | - | opens it to dashboards | Administrators only |
| Why | list | the reason | No | empty | nothing; a note for reviewers | Administrators only |

### 4.4 Import Dashboards (Configuration → Import)

| Field (as shown) | Where | What to enter | Required? | Default | What it changes | Who can edit it |
|---|---|---|---|---|---|---|
| Dashboard File | first step | a `.json` file exported from Business Dashboards (at most 5 MB) | Yes | - | what will be imported | Designers, Administrators |
| Preview | second step | - | - | - | read-only list of what will be created and what will be left out, with reasons | - |

### 4.5 Save as filter dialog (on the dashboard)

| Field (as shown) | What to enter | Default | Who sees it |
|---|---|---|---|
| Name | e.g. `Harbor Lane orders` | empty (required) | everyone who can save |
| Offer it to everyone who opens this dashboard | tick | off | owner, editors, Administrators only |
| Group | a group name such as `Region` | empty | only when offering to everyone |
| On by default | tick | off | only when offering to everyone |

---

## 5. Screens, one by one

### 5.1 My Dashboards (the dashboard screen)

**How to reach it:** *Business Dashboards → My Dashboards*, or a published
dashboard's own menu entry (for example *Business Dashboards → Sales Overview*).
It opens the dashboard you used last on this browser, or else the first one you
may open.

<!-- IMAGE PLACEHOLDER: Rita's Sales Overview at 1920x1080 with the filter bar visible, period "All Time", the "Revenue over time" chart showing 2025 and 2026 bars -->

**The top bar, left to right:**

- **The dashboard's name** - this is the **switcher**. Click it to see every
  dashboard you may open, under *Mine*, *Shared with me*, *Everyone* and (for
  Administrators) *Other dashboards*. Click one to open it.
- **The period selector** - *All Time*, *Today*, *This Month*, *Last 30 Days*,
  *Between Two Dates* and so on (section 5.4). It changes the period for you
  only, on this browser.
- **From - To date boxes** - only with *Between Two Dates*.
- **Updated hh:mm** - when the figures were last read.
- **Refresh** (circular arrow) - read every figure again now.
- For the owner, editors and Administrators only:
    - **Add widget** - opens the widget form in a dialog (section 5.3). Greyed
      out when the dashboard already holds 60 widgets.
    - **Arrange** - lets you drag and resize cards (section 5.2). Not on phones.
    - **⚙** (gear button) - **Settings** (the dashboard form in a dialog),
      **Export definition** (a `.json` file of the dashboard), and **Delete
      dashboard** (owner and Administrators only; asks for confirmation).

**The filter bar** (only when the dashboard has filters or filterable fields):

- One button per filter. A blue button is switched on. Filters of the same
  **group** sit together in a framed cluster with the group's name.
- Your own filters show a small person icon and a ▾ menu with **Rename** and
  **Delete**. A filter shown struck through uses a field that is no longer
  offered and is skipped.
- **Add condition** - pick a field, an operator and a value, then **Apply**.
  The condition appears as a grey chip; **×** removes it. At most 10 at once.
  For a record field (such as Customer) you type a few letters and pick from
  the records **you** can see.
- **Save as filter** - appears once you have at least one condition; saves the
  conditions as a filter (section 4.5).

**The cards (widgets):**

| Kind | What it shows | Click |
|---|---|---|
| **Tile** | One figure, with its icon. The exact figure appears when you hover over it; large numbers are shortened (25.0k) | opens the records counted |
| **KPI** | One figure, the change against the previous period (green or red arrow, "new", "no change"), and the target as a number or a progress bar | opens the records counted |
| **List** | A table of records, with a pager ("1-8 of 63") and **See all** | a row opens that record; **See all** opens them all |
| **Chart** | Bars, lines, areas, slices… with a legend | a bar opens its records, or drills down (section 5.5) |

Under each figure a small grey line says what it is, for example
*Sum of Total, This Month* or *Number of records*.

Each card has, in its top-right corner (clearer when you hover):
**Download as a spreadsheet**, **Download as CSV** and, for the owner, editors
and Administrators, a **⋮** (three-dot) menu with **Edit**, **Duplicate on this dashboard**
and **Remove**.

Other things a card may show: a red message instead of a figure (section 8); a
⚠ beside the title when amounts in several currencies were added together;
*Filter not applied: …*; *Only the first N groups are shown.*; *No data for
this period*; a ↓ hint when a click drills down; a breadcrumb *All > …* while
drilled down.

**Empty states:** *No dashboard has been shared with you yet* (with
**Create one** for designers); *Nothing on this dashboard yet* (with **Add
widget** for those who may).

**On a phone** the dashboard is one column, in reading order, without Arrange
and without the ⋮ menu.

### 5.2 Arranging the grid

1. Press **Arrange**. A blue note explains what to do.
2. Drag a card by its title bar. Drag its bottom-right corner to resize it.
   Cards push each other down instead of overlapping.
3. Press **Save** to keep the layout ("Layout saved."), or **Discard** to put
   everything back.

If you try to leave with unsaved changes: *Unsaved layout - You moved widgets
without saving. Leave and discard the changes?* with **Discard and leave** or
**Stay**. If someone else saved the layout after you opened the dashboard, Save
asks *The layout has changed*: **Reload** shows theirs, **Overwrite** keeps
yours.

### 5.3 Adding or editing a widget

**Add widget** (or ⋮ → **Edit**) opens the widget form in a dialog. The right
half is the **Preview**: it redraws the widget as you change the form, read as
you. Mistakes appear in the preview in words, before you save. Press **Save**;
a new widget lands in the first free space of the grid.

<!-- IMAGE PLACEHOLDER: Dana's "Add a widget" dialog on Company Overview, Model "Contact", Shown As "Bar Chart", Group By "Country", with the preview drawing the bars -->

The **Model** and field boxes are search lists: type a few letters and pick.
They only offer what you may use: models the Model Policy allows and that you
can read; fields of the right kind for the box (numbers for Measure Field,
dates for Date Field…).

**Duplicate on this dashboard** makes a copy of the widget next to it;
**Remove** asks *Remove … from this dashboard? This cannot be undone.*

### 5.4 Periods and dates

The period selector offers: All Time; Today, Yesterday, Tomorrow; This / Last /
Next Week, Month, Quarter, Year; Week / Month / Quarter / Year to Date; Last
and Next 7, 30, 90 days; Last 365 Days; Everything Before Now / Before Today /
After Now / From Tomorrow; **Between Two Dates**.

- Only widgets with a **Date Field** follow the period. A widget without one
  always shows everything.
- A widget may keep **its own period** (for example a KPI that always shows
  *This Month*), use **its own dates**, or **ignore the period** (a chart over
  all years).
- **Between Two Dates** includes From from its first moment and To up to the
  end of that day. Either may be empty. If both are empty the widgets say
  *custom range not set*. A From after the To is refused: *The first date is
  after the second.*
- **Compare With Previous** shows the previous period's figure: the period
  before *This Quarter* is the previous calendar quarter.
- Your choice is remembered on this browser, per dashboard.

### 5.5 Clicking through and drilling down

- **Click a tile or KPI:** the records it counted open in a list, with every
  period, filter and condition you had on.
- **Click one bar, point or slice:** only that group's records open. The list's
  title (in the breadcrumb at the top) is *widget name - group*, for example
  *Customers by country - Belgium*. When exactly one record matches, its form
  opens instead. The *Others* slice opens everything the chart does not name.
- **Drill-down:** on a chart with drill-down levels (a ↓ hint beside the title),
  a click shows the next level **for that bar only**: *Revenue over time* goes
  2026 → its quarters → the months of one quarter → the days of one month. A
  breadcrumb *All > 2026 > 2026 Q3 > 2026-09* lets you go back up. A click on
  the last level opens the records. *Others* cannot be drilled into; clicking it
  opens its records.
- **Open with:** when the designer chose an action (for example *Sales Orders*
  for *Latest orders*), the records open in that action's views instead of a
  plain list - if you may use that action.
- **Back:** use the breadcrumb at the top; the dashboard returns with your
  period, dates, filters and drill-down as you left them.

### 5.6 Configuration → Dashboards (list and form)

The list shows Name, Owner, Visible To, Widgets, Shown In Menu (Period, Refresh
and Company can be added from the optional columns). The search has the filters
**My Dashboards**, **I Edit**, **Shared With Me**, **In A Menu**, **Menu Outside
Policy**, **No Active Owner**, **Archived**, and a grouping **Owner**.

Select one or more dashboards and press **Export Definitions** to download them
as one `.json` file. Opening a line shows the dashboard form described in
sections 3.4-3.8, with the buttons **Open** (show the dashboard),
**Show In Menu** and **Remove From Menu**. A blue ribbon **In Menu** marks a
published dashboard. The Action menu (⚙ at the top) offers *Duplicate*,
*Archive* and *Delete* to those allowed.

### 5.7 Configuration → Widgets

Every widget of the dashboards you may see, with Name, Shown As, Model,
Measure, Group By. Group by Dashboard, Shown As or Model from the search.

### 5.8 Configuration → Import

1. **Dashboard File**: choose a `.json` file.
2. **Preview**: the screen lists *Nothing has been created yet. Import will
   create:* followed by each dashboard and its widgets, and *Skipped: …* lines
   for anything left out with the reason (a model this database lacks, a model
   the policy refuses, a value it does not know).
3. **Import** creates them (or **Choose Another File**). The list then starts
   *Created, owned by you and visible only to you until you share them:*.
4. **Open** shows the imported dashboard.

Imported dashboards belong to you, are visible only to you until you share
them, and are never put in a menu. A dashboard whose name already exists
arrives as *Name (2)*.

### 5.9 Downloads (CSV and spreadsheet)

The two buttons on a card download **that widget's data as you see it**: your
period, dates, filters, conditions, the drill-down level on screen and, for a
list, the page on screen. Nothing is included that you could not see.

| | CSV (`.csv`) | Spreadsheet (`.xlsx`) |
|---|---|---|
| Dates and times | **Text**, written exactly as on screen: your time zone, your language's date format, no seconds (`10/01/2026 10:51 AM`) | **Real date cells** (sortable, usable in formulas), holding your local date and time, formatted in your language's date format (`mm/dd/yyyy hh:mm AM/PM` for English (US)) |
| Plain dates | text in your date format (`10/05/2026`) | real date cells |
| A chart by day or by hour | the day / hour as text, as on screen | real date cells |
| A chart by week, month, quarter or year | the period's label (`2026-09`, `2026 Q3`) | the same label, as text |
| Numbers | numbers | number cells |
| Text that looks like a formula (`=`, `+`, `-`, `@`) | prefixed with `'` so a spreadsheet never runs it | the same, and always stored as text |

The CSV starts with a byte-order mark so Excel reads accented names correctly.

### 5.10 The dashboard form's Sharing page warnings

- *Editors shown struck through no longer hold the Designer role.* (an editor
  lost the role)
- Yellow: *Everyone in … may open this dashboard, so its menu is shown to every
  internal user. Users without access to … (N) see the menu but cannot open the
  dashboard. Share it with groups or people to show the menu to exactly them.*
  (a dashboard open to everyone in its company, while some users have no access
  to that company; section 3.6). **Show In Menu** then asks: *Some internal users
  have no access to this dashboard's company: they will see its menu but cannot
  open it. Show it in the menu anyway?*

---

## 6. Roles and access

| Role | How to give it to someone | What they can see | What they can do | What they're blocked from |
|---|---|---|---|---|
| **No access** (portal user, e.g. `paula`) | they are a portal or public user | nothing of the back office; no Business Dashboards app | nothing in this module | every dashboard, widget, filter and export, by any route |
| **Reader, not in the audience** (e.g. `oscar` for Sales Overview) | any internal user | Business Dashboards → My Dashboards; only dashboards open to everyone, or shared with them | read those | opening or seeing the name of any other dashboard; its menu is not shown to them |
| **Reader** (e.g. `rita`, `uma`) | internal user named in **Shared With Users**, or member of a group in **Shared With Groups** | the dashboards shared with them, in the switcher and in the menu once published | change period, dates, filters and conditions for themselves; save, rename and delete **their own** filters; click through; drill down; download | Add widget, Arrange, ⚙, Configuration menu, offering a filter to everyone; figures beyond their own rights (Uma sees only her own orders) |
| **Designer** (e.g. `dana`) | Settings → Users → **Business Dashboards: Designer** | as a reader, plus Configuration → Dashboards, Widgets, Import | create dashboards (they own them); change, arrange, duplicate, publish under Business Dashboards, export and share the ones they own; delete the ones they own | other designers' dashboards (they cannot even see them unless in the audience); publishing under another app; the Model Policy |
| **Editor** (a Designer listed in **Editors**, e.g. `eli` on Sales Overview) | the owner or an Administrator adds them on the Sharing page | as the owner, for that dashboard | everything the owner can **except** delete it, or change its owner or editors | Delete dashboard (not in the ⚙ menu); changing owner/editors |
| **Administrator** (e.g. `ada`) | **Business Dashboards: Administrator** | every dashboard of their companies, even ones not shared with them (under *Other dashboards* in the switcher), Configuration → Model Policy | everything: change and delete any dashboard, transfer ownership, publish under another app's top menu, edit the Model Policy | dashboards of a company they do not work in |
| **Settings administrator** (e.g. `admin`) | Settings → Users → Administration: Settings | as Administrator | as Administrator (automatic) | - |

Whatever the role, **the figures are always read with the person's own rights**:
a designer cannot use a dashboard to show someone records they could not open
themselves.

---

## 7. Glossary

| Term | Meaning |
|---|---|
| **Dashboard** | One screen of widgets, with its own name, period, filters and audience |
| **Widget** | One card on a dashboard: a tile, KPI, list or chart |
| **Tile** | A widget showing one number |
| **KPI** | A tile that also shows the change against the previous period and, optionally, a target |
| **Model** | A kind of record in Odoo: Sales Order, Contact, Opportunity… |
| **Field** | One piece of information on a record: Salesperson, Order Date, Total… |
| **Domain** | Odoo's written form of a filter, such as `[('state', '=', 'sale')]`. The widget form builds it for you with Odoo's filter editor |
| **Measure** | What a widget works out: a count of records, or the sum, average, minimum or maximum of a number field |
| **Group By** | The field a chart puts along its axis: one bar per salesperson, per month… |
| **Split By** | A second grouping drawn as separate series (colours) |
| **Stacked Column Chart** | Columns whose series sit on top of each other: each column is its group's total, cut into the Split By series |
| **Backspace in Domain** | In a rule's field picker with an empty search: removes the last field of the path, one per press; at the first field it removes the rule |
| **Data Conditions** | Rules (Odoo's rule editor), a Formula and "Add a condition on" a related model; together they decide which records a widget counts. See docs/CONDITIONS.md |
| **Formula** | A condition with arithmetic between fields, such as `price_unit * product_uom_qty > 50000` |
| **Distinct Count** | How many different values a field takes (customers, orders) |
| **Calculated Measure** | Aggregates combined with + - * /, such as `sum(price_subtotal) / count_distinct(order_id)` |
| **Show Values As** | Value, % of total, or running total |
| **Pivot Table** | Rows × columns with totals |
| **Combo Chart** | Columns and a line of a second measure |
| **Slicer** | Values to pick that filter the whole dashboard |
| **Clicks Filter The Dashboard** | A click on a chart selects and filters the other widgets (Ctrl/Cmd + click opens) |
| **Alert** | The bell on a tile/KPI: be told when its figure crosses a value |
| **Scheduled Report** | The envelope: the dashboard's data emailed as a workbook every day, week or month |
| **Dot Column Chart** | Columns of dots with a big headline figure above |
| **Range Chart** | Each group's lowest to highest value as a capsule, its average as a dot |
| **Reference Line** | A dashed line across a chart at a value, such as a target |
| **Split By Model** | The model the Split By field belongs to: the widget's own, or a related one such as a sale order line's product category (via Product › Product Template › Product Category) |
| **Interval** | For a date axis, how big each group is: hour, day, week, month, quarter, year |
| **Period** | The time window a widget looks at, such as *This Month* |
| **Audience** | The people and groups a dashboard is shared with |
| **Owner / Editor** | The designer responsible for a dashboard / other designers allowed to change it |
| **Publish (Show In Menu)** | Add a menu entry that opens the dashboard |
| **Filter** | A button on the dashboard's filter bar that narrows the figures |
| **Filter group** | Filters that are combined with OR when switched on together |
| **Filterable field** | A field the designer lets readers build their own conditions on |
| **Condition** | A reader's own narrowing, such as *Country is Belgium* |
| **Click-through** | Clicking a figure to open the records behind it |
| **Drill-down** | Clicking a bar to see the same figure split one level further, for that bar only |
| **Breadcrumb** | The trail *All > 2026 > 2026 Q3* (on a card) or at the top of the page, to go back |
| **Model Policy** | The list of exceptions that opens a normally-refused model to dashboards |
| **Access rights / record rules** | Odoo's own rules about who may see which records. Dashboards always obey them |
| **Time zone** | The reader's local time setting in My Preferences; dates and times are shown in it |
| **Portal user** | A customer or supplier contact who can log in to the website portal but not to the back office |

---

## 8. If something looks wrong

### 8.1 On a widget card

| What you see | What it means | What to do |
|---|---|---|
| *You do not have access to Sales Order.* | You may not open that kind of record in Odoo. **Not a bug**: the dashboard is fine and honest | Ask for Sales rights if you need them |
| *Sales Order is not allowed by the dashboard model policy. An administrator can add an exception under Configuration > Model Policy.* | The model is closed to dashboards | An Administrator adds an exception (section 3.2) |
| *This widget could not be read (error reference 1a2b3c4d).* | Something unexpected went wrong | Give the reference to your administrator; details are in the server log |
| *This widget took longer than 15 seconds and was stopped. Narrow its period or filter.* | Too much data for one widget | Choose a shorter period or add a filter |
| *… is a chart, so it needs a field to group by - that is what the chart's axis is.* | A chart without Group By | Choose a Group By, or make it a tile |
| *… is a list, so it needs at least one column.* | A list without columns | Add a column on the Columns page |
| *… measures a Sum, so it needs a field to measure.* | Measure Field missing | Choose one |
| *custom range not set* | *Between Two Dates* with no dates | Enter From and/or To |
| *No data for this period* / *Nothing to show* | Nothing matches the period and filters | Widen the period or switch filters off |
| *Filter not applied: …* | A filter or condition does not fit this widget's records. **Not a bug** | Nothing; the other widgets are filtered |
| *Only the first 12 groups are shown.* | The chart was cut at Groups Shown | Raise Groups Shown, or drill down |
| ⚠ beside the title | Amounts in more than one currency were added as plain numbers | Filter to one currency |
| *A chart went back to its top level: the part you had opened is no longer there.* | The bar you had drilled into is empty under the new period or filters | Drill again |
| A list date looks different from a colleague's | Each reader sees their own time zone and date format. **Not a bug** (section 3.3) | Check *My Preferences → Timezone / Language* |

### 8.2 When opening a dashboard

| What you see | What it means |
|---|---|
| *No dashboard has been shared with you yet* | You are in no dashboard's audience. **Not a bug** |
| *This dashboard could not be opened. This dashboard is not shared with you.* | A link to a dashboard outside your audience. **Deliberate refusal** |
| *This dashboard no longer exists. It may have been deleted - choose another one from the list of dashboards.* | It was deleted |
| A published dashboard is not in your menu | You may not open it: you are not its owner, an editor, named in it or in one of its groups, not an Administrator, or you have no access to its company (section 3.6). **Deliberate**. Reload the page if you were added a moment ago |

### 8.3 Deliberate refusals when changing things

These are permission checks working as intended, not bugs.

| Message | When |
|---|---|
| *Only the owner of Company Overview, its editors and dashboard administrators may change it.* | A designer changes someone else's dashboard |
| *Only the owner of Sales Overview and dashboard administrators may delete it. Editors can archive it instead.* | An editor deletes |
| *Only the owner of … or a dashboard administrator may change its owner or its editors.* | An editor changes the Sharing *Who may change it* block |
| *… cannot own a dashboard: the owner must hold the Dashboard Designer role.* | Transfer to a non-designer |
| *Editors must hold the Dashboard Designer role: …* | Adding a non-designer as editor |
| *Designing a dashboard needs the Dashboard Designer role.* | A reader tries to create or change a dashboard (for example through a link) |
| *Designers publish dashboards under Business Dashboards only. A dashboard administrator can place one under another app.* | A designer chooses another parent menu |
| *Use Show in menu and Remove from menu to publish a dashboard.* | Ticking Shown In Menu directly |
| *Dashboard menu #… only shows a dashboard's menu and cannot be chosen to share a dashboard with.* | Choosing a dashboard's hidden menu group in *Shared With Groups* (only possible by typing its exact name through the API) |
| *You cannot read Sales Order yourself, so you cannot build a widget on it.* | A designer without rights to a model |
| *You can only filter on records you can see.* | A condition on a record the reader cannot see |
| *You already keep 20 filters on this dashboard. Delete one first.* | 21st personal filter |
| *A dashboard holds at most 60 widgets. Split … into two dashboards.* | 61st widget |
| *The icon must be a Font Awesome name such as fa-shopping-cart, and nothing else.* | Invalid icon |
| *Rows Per Page must be between 5 and 50.* | List page size out of range |
| *That file is not a dashboard definition.* / *That file is 6 MB. Dashboard files are limited to 5 MB.* / *That file was made by a newer version of the dashboard designer…* | Import of a wrong, too large or too new file |
| *The first date is after the second.* | From after To |

### 8.4 When the whole app is missing

- No **Business Dashboards** app: you are a portal user, or the module is not
  installed (section 2.2).
- No **Configuration** menu: you are a reader; ask for the Designer role.
- No **Model Policy** menu: you are a Designer, not an Administrator.

---

## 9. Limits worth knowing

| | Limit |
|---|---|
| Widgets per dashboard | a warning above 30 (owners and editors see it), at most 60 |
| Slices of a pie, doughnut or polar chart | 10, plus an exact *Others* |
| Series of a split chart | 10, plus an exact *Others* |
| Groups along an axis | 1-366 (Groups Shown) |
| Rows per list page | 5-50 |
| Drill-down levels per chart | 4 |
| Filters offered on a dashboard | 30 |
| Filterable fields per dashboard / models per field | 20 / 10 |
| Conditions at once | 10 |
| Personal filters per person per dashboard | 20 |
| One widget's reading time | 15 seconds, then it stops and says so; the others carry on |
| Import file | 5 MB, 20 dashboards, 60 widgets each |

Not included in this version: a PDF of the whole dashboard (use the browser's
print), scheduled e-mails, extra measures on one widget, and dashboard
templates.

---

## Appendix: technical names (for developers only)

| On screen | Technical name |
|---|---|
| Business Dashboards: Designer / Administrator | `kx_dashboard_designer.group_dashboard_designer` / `kx_dashboard_designer.group_dashboard_admin` |
| Dashboard / Widget / Filter | `dashboard.board` / `dashboard.widget` / `dashboard.filter` |
| List column / Drill-down level | `dashboard.widget.column` / `dashboard.widget.drill` |
| Filterable field / its model lines | `dashboard.filter.field` / `dashboard.filter.field.mapping` |
| Model Policy / Import | `dashboard.model.policy` / `dashboard.import.wizard` |
| Downloads | `/kx_dashboard_designer/export/csv`, `/xlsx`, `/dashboard` |
