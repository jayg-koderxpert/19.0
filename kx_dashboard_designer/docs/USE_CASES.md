# Dashboard Designer - Use Cases

**Module:** Dashboard Designer (`kx_dashboard_designer`) · **Version:** 19.0.1.1.0 ·
**Odoo:** 19.0 · **Companion document:** USER_GUIDE (screens, fields, roles, messages)

A numbered list of scenarios a tester works through top to bottom. Each one says
who to log in as, what to type or click, and exactly what should appear. Write
**PASS** or **FAIL** and a note in the *Result* line.

---

## Before you start

| | |
|---|---|
| Database | `kx_dashboard_v2_test` (see USER_GUIDE section 2.3) |
| Address | the address of the test server, for example `http://localhost:8340` |
| Password for every user | `Quill-Pine-2026!` |
| Users | `admin`, `ada`, `dana`, `eli`, `rita`, `uma`, `oscar`, `sam`, `priya`, `paula` |

To start the test server (a developer does this once):

```
cd /home/nikunj/Documents/workspace/V19/odoo
./odoo19e/bin/python odoo-bin -d kx_dashboard_v2_test --db-filter=kx_dashboard_v2_test \
  --addons-path=./addons,/home/nikunj/Documents/workspace/kx_custom_v19/v19_tools_migrated,/home/nikunj/Documents/workspace/kx_custom_v19/git_custom_modules/kx_demo_19_community \
  --http-port=8340 --gevent-port=8341
```

**Conventions used below**

- "Log in as `rita`" means: log out (top-right avatar → **Log out**), then log in
  with login `rita` and the password above. Using a private browser window per
  user avoids remembered settings from another user.
- The demo data is dated around **21 October 2026**. Where a figure is given,
  the period selector must be set to **All Time** first (step "Period: All
  Time"), so the figures do not depend on today's date.
- Numbers on tiles may be shortened (`25.0k`); hover over a tile to see the
  exact figure.
- Use cases that change data end with a **Clean-up** step. Do it, so later use
  cases see the data they expect. (A developer can always rebuild the database
  with the seed script named in TEST_PLAN.md.)

### Index

| | Area | Use cases |
|---|---|---|
| A | Getting in, and being kept out | UC-01 to UC-04 |
| B | Reading a dashboard | UC-05 to UC-22 |
| C | Designing dashboards | UC-23 to UC-35 |
| D | Administration and configuration changes | UC-36 to UC-42 |

---

## A. Getting in, and being kept out

```
UC-01 — The module is installed and has its own app
Goal:          Confirm version 1.1.0 is installed and the app is reachable.
Log in as:     admin
Setup needed:  none
Input:         Apps search "Dashboard Designer".
Steps:         1. Open the main menu (grid icon). Look for "Business Dashboards".
               2. Open Apps, remove the "Apps" filter, search "Dashboard Designer".
               3. Open the card, look at Module Info.
Expected:      Step 1: an app called "Business Dashboards" is present (separate from
               Odoo's own "Dashboards" app).
               Step 2: the card says "Installed".
               Step 3: Version 19.0.1.1.0, author KoderXpert Technologies Private Limited,
               licence OPL-1.
Result:        PASS / FAIL  — ______________________
```

```
UC-02 — A portal user cannot reach any dashboard
Goal:          Confirm a customer contact with a portal login sees nothing of the module.
Log in as:     paula
Setup needed:  none
Input:         none
Steps:         1. Log in as paula.
               2. In the address bar, replace everything after the server address
                  with /odoo/action-kx_dashboard_designer.action_my_dashboards and press Enter.
Expected:      Step 1: the customer portal ("My Account" style page) opens; there is no
               main menu and no "Business Dashboards" app.
               Step 2: no dashboard appears - Odoo keeps paula on the portal (or shows its
               own "you do not have access" page). No figure, widget or dashboard name is
               shown.
Result:        PASS / FAIL  — ______________________
```

```
UC-03 — Someone outside every audience sees only the open dashboard
Goal:          Confirm an internal user sees only dashboards shared with them.
Log in as:     oscar  (no sales rights, not in any dashboard's audience)
Setup needed:  none
Input:         none
Steps:         1. Open Business Dashboards → My Dashboards.
               2. Click the dashboard's name at the top left (the switcher).
               3. Look at the menu bar of the Business Dashboards app.
Expected:      Step 1: "Company Overview" opens with the tiles Customers = 37 and
               Contacts = 13, and the chart "Customers by country".
               Step 2: the switcher lists only "Company Overview", under "Everyone".
               Step 3: the menus are "My Dashboards" and "Company Overview". There is NO
               "Sales Overview" entry and NO "Configuration" menu. There is no "Add widget",
               "Arrange" or gear button on the dashboard.
Result:        PASS / FAIL  — ______________________
```

```
UC-04 — A direct link to a dashboard that is not shared is refused
Goal:          Confirm the audience is enforced even when someone has the address.
Log in as:     oscar
Setup needed:  none (Sales Overview's own menu action has the number 406 in the demo
               database; if your database differs, log in as rita, open
               Business Dashboards → Sales Overview and copy the address instead)
Input:         address  <server>/odoo/action-406
Steps:         1. Paste the address into the address bar and press Enter.
Expected:      A red box: "This dashboard could not be opened." with the line
               "This dashboard is not shared with you."
               No widget, no figure and no filter of Sales Overview is shown.
               Repeat as sam (a salesperson not in the audience): same result.
Result:        PASS / FAIL  — ______________________
```

---

## B. Reading a dashboard

```
UC-05 — A reader by group opens a published dashboard
Goal:          Confirm a member of an audience group gets the menu and a read-only screen.
Log in as:     rita  (member of group "Sales Team Leads")
Setup needed:  none
Input:         Period: All Time
Steps:         1. Open Business Dashboards → Sales Overview.
               2. Set the period selector (next to the name) to "All Time".
               3. Click the dashboard's name (the switcher).
Expected:      Step 1: the dashboard opens with eight widgets: Revenue this month (KPI),
               Confirmed orders, Open quotations, Average order value, Revenue over time,
               Revenue by salesperson, Orders by status, Latest orders.
               The filter bar shows "Without cancelled" switched on (blue),
               "Large orders (5,000+)", a framed group "Team" with "Benelux" and
               "International", and your own filter "My own orders" (person icon).
               Step 2: Confirmed orders = 182, Open quotations = 22; Latest orders' pager
               reads "1-8 of 204".
               Step 3: "Shared with me": Sales Overview, Sales Pipeline, Team Leads Weekly;
               "Everyone": Company Overview.
               There is no "Add widget", "Arrange" or gear button, and no Configuration menu.
Result:        PASS / FAIL  — ______________________
```

```
UC-06 — Same dashboard, different numbers: each reader sees their own records
Goal:          Confirm figures are read with each person's own rights.
Log in as:     uma  (Sales: own documents only; shared with her by name)
Setup needed:  UC-05 done (to compare)
Input:         Period: All Time
Steps:         1. Open Business Dashboards → My Dashboards; switch to "Sales Overview".
               2. Set the period to "All Time".
Expected:      Confirmed orders = 56 (rita saw 182). Open quotations = 7.
               "Revenue by salesperson" shows ONE bar, "Uma Brennan".
               "Orders by status" shows Sales Order 56 and Quotation Sent 7.
               Latest orders' pager reads "1-8 of 63" and every row's Salesperson is
               Uma Brennan.
               When Sales Overview is in the menu (UC-42), Uma has a "Sales Overview"
               entry too - she is shared with by name - as well as My Dashboards.
Result:        PASS / FAIL  — ______________________
```

```
UC-07 — Between Two Dates, and widgets without a date
Goal:          Confirm a custom date range filters the dated widgets only.
Log in as:     rita
Setup needed:  none
Input:         Period: Between Two Dates; From 09/01/2026; To 09/30/2026
Steps:         1. Open Sales Overview. Choose "Between Two Dates" in the period selector.
               2. Leave both date boxes empty and look at "Confirmed orders".
               3. Enter From 09/01/2026 and To 09/30/2026.
               4. Change From to 10/15/2026 (after the To).
               5. Set the period back to "All Time".
Expected:      Step 2: Confirmed orders = 182 with the line "Number of records, custom
               range not set".
               Step 3: Confirmed orders = 12, subtitle "Number of records, 09/01/2026 to
               09/30/2026"; Latest orders "1-8 of 14"; Open quotations stays 22 (it has no
               date field, so it ignores the period); "Revenue over time" still shows 2025
               and 2026 (it ignores the period by design).
               Step 4: a message "The first date is after the second." and the figures do
               not change.
Result:        PASS / FAIL  — ______________________
```

```
UC-08 — A filter on by default, and a filter group combining with OR
Goal:          Confirm default filters and grouped filters.
Log in as:     rita
Setup needed:  none
Input:         Period: All Time; filters Benelux, then International
Steps:         1. Open Sales Overview, period All Time. Note "Without cancelled" is blue.
               2. Click "Benelux".
               3. Also click "International".
               4. Click "Benelux" and "International" again to switch both off.
Expected:      Step 2: Confirmed orders = 113, Open quotations = 14, Latest orders
               "1-8 of 127"; "Revenue by salesperson" shows only Uma Brennan and
               Rita Calloway.
               Step 3: Benelux OR International = everything again: Confirmed orders = 182,
               Latest orders "1-8 of 204", four salespeople.
               Step 4: back to the figures of step 1.
Result:        PASS / FAIL  — ______________________
```

```
UC-09 — A filter that leaves nothing to show
Goal:          Confirm empty results are shown as empty, not as errors.
Log in as:     rita
Setup needed:  none
Input:         Period: All Time; filter "Large orders (5,000+)"
Steps:         1. Open Sales Overview, period All Time, click "Large orders (5,000+)".
               2. Click it again to switch it off.
Expected:      Step 1 (no order in the demo data reaches 5,000): Confirmed orders = 0,
               Open quotations = 0, Average order value shows a dash "–" (not 0), the three
               charts say "No data for this period", Latest orders says "Nothing to show".
               No red error appears.
               Step 2: the figures of UC-05 return.
Result:        PASS / FAIL  — ______________________
```

```
UC-10 — A reader adds a condition and saves it as their own filter
Goal:          Confirm readers filter without typing a domain, and save filters privately.
Log in as:     rita
Setup needed:  none
Input:         Condition: Customer is Harbor Lane Bakery; filter name "Harbor Lane orders"
Steps:         1. Open Sales Overview, period All Time.
               2. Click "Add condition". Choose field "Customer", operator "is".
               3. Click the value box, type "Harbor", pick "Harbor Lane Bakery". Click Apply.
               4. Click "Save as filter". Type the name "Harbor Lane orders". Click Save.
               5. Switch the new filter off and on again.
Expected:      Step 3: a grey chip "Customer is Harbor Lane Bakery" appears.
               Confirmed orders = 4, Open quotations = 1, Latest orders "1-5 of 5",
               Revenue by salesperson shows Rita Calloway, Priya Natarajan and Sam Hollis.
               Step 4: the dialog has a Name box and the text "Only you will see this filter."
               - there is NO "Offer it to everyone" box for rita. After Save, a new button
               "Harbor Lane orders" with a person icon appears on the bar.
               Step 5: switching it on gives the same figures as step 3.
Clean-up:      Click the small arrow next to "Harbor Lane orders" → Delete → confirm "Delete".
               Remove the chip with its x.
Result:        PASS / FAIL  — ______________________
```

```
UC-11 — Personal filters are private
Goal:          Confirm one reader never sees another reader's own filters.
Log in as:     rita, then uma
Setup needed:  none
Input:         filter "My own orders" (rita's own, provided by the demo data)
Steps:         1. As rita: open Sales Overview, period All Time, click "My own orders".
               2. As uma: open Sales Overview and look at the filter bar.
Expected:      Step 1: the button "My own orders" turns blue; Confirmed orders = 57,
               Revenue by salesperson shows only Rita Calloway.
               Step 2: uma's bar has Without cancelled, Large orders (5,000+), the Team
               group - and NO "My own orders".
Result:        PASS / FAIL  — ______________________
```

```
UC-12 — A condition on a date applies to every widget mapped to it
Goal:          Confirm a date condition differs from the period (it also narrows widgets
               without a date field).
Log in as:     rita
Setup needed:  none
Input:         Condition: Order date between 09/01/2026 and 09/30/2026
Steps:         1. Open Sales Overview, period All Time.
               2. Add condition → "Order date" → "between" → pick 09/01/2026 and 09/30/2026
                  → Apply.
Expected:      A chip "Order date between 09/01/2026 and 09/30/2026".
               Confirmed orders = 12, Open quotations = 2 (compare UC-07, where it stayed 22),
               Latest orders "1-8 of 14", first row S00177, Malabar Book Corner,
               Priya Natarajan, 09/27/2026 10:20 AM.
Clean-up:      Remove the chip with its x.
Result:        PASS / FAIL  — ______________________
```

```
UC-13 — Clicking a tile and a slice opens exactly those records
Goal:          Confirm click-through opens the records behind the figure.
Log in as:     rita
Setup needed:  none
Input:         Period: All Time
Steps:         1. Open Sales Overview, period All Time. Click the "Confirmed orders" tile.
               2. Use the breadcrumb at the top to go back to the dashboard.
               3. Click the "Quotation Sent" slice of the "Orders by status" doughnut.
Expected:      Step 1: a list titled "Confirmed orders" with 182 records.
               Step 2: the dashboard returns with period All Time and "Without cancelled"
               still on.
               Step 3: a list titled "Orders by status - Quotation Sent" with 21 records,
               all with Status "Quotation Sent".
Result:        PASS / FAIL  — ______________________
```

```
UC-14 — Drilling down by date: year, quarter, month, day
Goal:          Confirm drill-down levels and the breadcrumb on the card.
Log in as:     rita
Setup needed:  none
Input:         chart "Revenue over time"
Steps:         1. Open Sales Overview. Look at "Revenue over time" (a small drill-down arrow
                  sits beside its title).
               2. Click the "2026" bar.
               3. Click the "Q3 2026" bar.
               4. Click the "Sep 2026" point of the line.
               5. Click "All" in the card's breadcrumb.
Expected:      Step 1: two bars, 2025 and 2026 (whatever the period - this widget ignores it).
               Step 2: four bars Q1 2026 … Q4 2026; card breadcrumb "All > 2026".
               Step 3: a line with three points Jul 2026, Aug 2026, Sep 2026 (this level is
               drawn as a line); breadcrumb "All > 2026 > 2026 Q3".
               Step 4: a line of September days (Sep 2, 2026 … Sep 27, 2026); breadcrumb
               "All > 2026 > 2026 Q3 > 2026-09". This is the last level: clicking a day
               opens that day's orders instead of drilling further.
               Step 5: back to 2025 and 2026.
Result:        PASS / FAIL  — ______________________
```

```
UC-15 — Drilling into a salesperson, then opening one customer's orders
Goal:          Confirm the last drill level opens the records of that segment only.
Log in as:     rita
Setup needed:  none
Input:         Period: All Time; bar "Uma Brennan", then "Leuvense Leeszaal"
Steps:         1. Open Sales Overview, period All Time.
               2. In "Revenue by salesperson" click the "Uma Brennan" bar.
               3. Click the "Leuvense Leeszaal" bar.
Expected:      Step 2: the card shows Uma's customers (largest first, at most 10, the first
               being Leuvense Leeszaal and Indigo Loom Studio); breadcrumb "All > Uma Brennan".
               Step 3: a list titled "Revenue by salesperson - Uma Brennan / Leuvense Leeszaal"
               with 4 orders, all for Leuvense Leeszaal and salesperson Uma Brennan.
Result:        PASS / FAIL  — ______________________
```

```
UC-16 — Drilling into a country, then a city (a reader with no sales rights)
Goal:          Confirm drill-down and click-through for a reader of the open dashboard.
Log in as:     oscar
Setup needed:  none
Input:         bar "Belgium", then slice "Brussels"
Steps:         1. Open Company Overview. In "Customers by country" click the "Belgium" bar.
               2. Click the "Brussels" slice.
Expected:      Step 1: the card becomes a pie of Belgian cities - Brussels 2, Antwerp 2, and
               one each for Durbuy, Mechelen, Leuven, Hasselt, Bruges, Liège, Kortrijk,
               Namur, plus "Others" 1; breadcrumb "All > Belgium".
               Step 2: a list titled "Customers by country - Belgium / Brussels" with
               2 records: Brasserie du Sablon and Quillfeather & Pine Supply Co.
Result:        PASS / FAIL  — ______________________
```

```
UC-17 — A reader's own condition on the open dashboard
Goal:          Confirm a condition narrows every widget of the matching kind of record.
Log in as:     oscar
Setup needed:  none
Input:         Condition: Country is Belgium; then Country is Germany
Steps:         1. Open Company Overview. Add condition → "Country" → "is" → type "Belg",
                  pick "Belgium" → Apply.
               2. Remove the chip, then add "Country is Germany".
Expected:      Step 1: Customers = 13, Contacts = 1; "Customers by country" shows only
               Belgium.
               Step 2: Customers = 5, Contacts = 3.
               oscar has no "Save as filter" sharing option (only a private filter).
Clean-up:      Remove the chip.
Result:        PASS / FAIL  — ______________________
```

```
UC-18 — "Open with": records open in the designer's chosen view
Goal:          Confirm the list widget opens in the Sales Orders action.
Log in as:     rita
Setup needed:  none
Input:         Period: All Time
Steps:         1. Open Sales Overview, period All Time. In "Latest orders" click "See all".
               2. Go back. Click the first row of "Latest orders".
Expected:      Step 1: the orders open in the Sales "Quotations/Orders" views (with its
               list/kanban switch), titled "Latest orders", 204 records.
               Step 2: the form of order S00143 (Monsoon Craft House) opens.
Result:        PASS / FAIL  — ______________________
```

```
UC-19 — Dates and times appear in the reader's own time zone (configuration change)
Goal:          Confirm list dates follow the reader's Timezone preference, not UTC.
Log in as:     uma
Setup needed:  uma's Timezone is Europe/Brussels (as seeded)
Input:         Timezone: Asia/Kolkata, then back to Europe/Brussels
Steps:         1. Open Sales Overview, period All Time. Read the "Order Date" of the first two
                  rows of "Latest orders".
               2. Avatar (top right) → My Preferences → Timezone: "Asia/Kolkata" → Save.
               3. Reload the page (F5) and read the same two rows again.
               4. Avatar → My Preferences → Timezone: "Europe/Brussels" → Save; reload.
Expected:      Step 1: S00048 "10/01/2026 10:51 AM"; S00211 "09/18/2026 03:58 AM".
               Neither shows seconds, and neither reads like "2026-10-01 08:51:00".
               Step 3: S00048 "10/01/2026 02:21 PM"; S00211 "09/18/2026 07:28 AM"
               (3 hours 30 minutes later, the difference between Brussels and Kolkata in
               September/October).
               Step 4: the values of step 1 return.
Result:        PASS / FAIL  — ______________________
```

```
UC-20 — Dates follow the reader's language date format (configuration change)
Goal:          Confirm the list uses the date format of the reader's language.
Log in as:     admin, then uma
Setup needed:  UC-19 finished (uma back on Europe/Brussels)
Input:         Language English (UK)
Steps:         1. As admin: Settings → General Settings → Languages → "Add Languages" →
                  choose "English (UK)" → Add. (Skip if already active.)
               2. As uma: My Preferences → Language "English (UK)" → Save; reload.
               3. Open Sales Overview, period All Time; read row S00048's Order Date.
Expected:      "01/10/2026 10:51" (day/month/year and a 24-hour clock - English (UK)'s
               format), instead of "10/01/2026 10:51 AM".
Clean-up:      As uma: My Preferences → Language "English (US)" → Save.
Result:        PASS / FAIL  — ______________________
```

```
UC-21 — Downloads: CSV as text on screen, spreadsheet with real dates
Goal:          Confirm the downloads hold the data on screen and dates in the reader's time.
Log in as:     uma
Setup needed:  UC-19 and UC-20 clean-ups done (Brussels, English (US))
Input:         Period: All Time; widget "Latest orders"
Steps:         1. Open Sales Overview, period All Time. Hover over "Latest orders" and click
                  "Download as CSV" (page icon). Open the file in a text editor.
               2. Click "Download as a spreadsheet" (Excel icon). Open it in a spreadsheet
                  program and click cell D2.
Expected:      Step 1: the first line is "Order Reference","Customer","Salesperson",
               "Order Date","Total","Status"; the second is "S00048","Leuvense Leeszaal",
               "Uma Brennan","10/01/2026 10:51 AM","3030.2","Quotation Sent". 8 data lines
               (the page on screen), all for Uma Brennan.
               Step 2: D2 shows 10/01/2026 10:51 AM and is a real date (the program can
               sort it and change its format; its cell format is a date format, not text).
               E2 is the number 3030.2.
Result:        PASS / FAIL  — ______________________
```

```
UC-22 — A filter group in another dashboard, and record rules again
Goal:          Confirm grouped filters on the pipeline, as two readers.
Log in as:     rita, then uma
Setup needed:  none
Input:         Period: All Time; filters "High priority", "Normal priority"
Steps:         1. As rita: open Sales Pipeline (switcher), period All Time. Note
                  "Open opportunities".
               2. Click "High priority". 3. Also click "Normal priority".
               4. As uma: open Sales Pipeline, period All Time, click "High priority".
Expected:      Step 1: 78. Step 2: 28. Step 3: 78 (High OR Normal).
               Step 4: 10 (uma only sees her own opportunities).
Clean-up:      Switch the filters off.
Result:        PASS / FAIL  — ______________________
```

---

## C. Designing dashboards

```
UC-23 — A designer creates a dashboard and adds a widget with a live preview
Goal:          Confirm a designer builds a dashboard they own.
Log in as:     dana  (Designer)
Setup needed:  none
Input:         Dashboard "UC Test Board"; widget "Countries", Model "Country", Tile
Steps:         1. Business Dashboards → Configuration → Dashboards → New.
               2. Name: "UC Test Board". Save. Open the Sharing page.
               3. Click "Open" at the top.
               4. Click "Add widget". Name: "Countries". Model: type "Country", pick
                  "Country (res.country)". Shown As: Tile. Watch the preview on the right.
               5. Click Save.
Expected:      Step 2: Owner = Dana Whitfield; Shared With Users / Groups empty;
               Visible To "Everyone in the company"; Shown In Menu unticked.
               Step 3: the empty dashboard says "Nothing on this dashboard yet" with an
               "Add widget" button.
               Step 4: the preview shows a tile "Countries" with 251 before anything is saved.
               Step 5: the tile appears on the dashboard with 251.
Clean-up:      Keep it for UC-24 to UC-27; deleted in UC-27.
Result:        PASS / FAIL  — ______________________
```

```
UC-24 — Arranging: Discard, leave without saving, Save
Goal:          Confirm the layout is saved only on Save.
Log in as:     dana
Setup needed:  UC-23 (UC Test Board with the Countries tile)
Input:         none
Steps:         1. On UC Test Board, add a second widget: Add widget → Name "Contacts",
                  Model "Contact", Shown As Tile → Save.
               2. Click "Arrange". Drag "Contacts" by its title to the right. Click "Discard".
               3. Click "Arrange", drag it again, then click "My Dashboards" in the menu.
               4. Click "Stay", then "Save".
               5. Reload the page (F5).
Expected:      Step 2: the card jumps back to where it was.
               Step 3: a dialog "Unsaved layout - You moved widgets without saving. Leave and
               discard the changes?" with "Discard and leave" and "Stay".
               Step 4: a green notice "Layout saved."
               Step 5: the card is where you saved it.
Result:        PASS / FAIL  — ______________________
```

```
UC-25 — Showing a dashboard in the menu, and who sees it
Goal:          Confirm publication is a deliberate step and follows the audience.
Log in as:     dana, then oscar
Setup needed:  UC-23
Input:         none
Steps:         1. As dana: Configuration → Dashboards → UC Test Board → Sharing page.
                  Open "Under Menu": note the choices.
               2. Click "Show In Menu" (top of the form).
               3. As oscar: open Business Dashboards.
Expected:      Step 1: the only choice is "Business Dashboards" (designers cannot publish
               under another app).
               Step 2: a blue ribbon "In Menu"; Shown In Menu is ticked; "Remove From Menu"
               replaces the button.
               Step 3: oscar sees a new menu entry "UC Test Board" (an empty audience means
               every internal user) and can open it, read-only.
Result:        PASS / FAIL  — ______________________
```

```
UC-26 — Sharing with named people only: the menu follows those people
Goal:          Confirm the menu entry follows the audience exactly (configuration change).
Log in as:     dana, then oscar, then uma
Setup needed:  UC-25 (UC Test Board in the menu)
Input:         Shared With Users: Uma Brennan
Steps:         1. Configuration → Dashboards → UC Test Board → Sharing page.
               2. Shared With Users: add "Uma Brennan". Leave Shared With Groups empty.
                  Save.
               3. As oscar: reload Business Dashboards.
               4. As uma: open Business Dashboards.
Expected:      Step 2: no warning; the "In Menu" ribbon stays and Shown In Menu stays
               ticked.
               Step 3: oscar no longer has the "UC Test Board" entry (and no longer sees
               the dashboard at all).
               Step 4: uma has a "UC Test Board" entry and it opens. dana, the owner, keeps
               her entry although she is not named.
Result:        PASS / FAIL  — ______________________
```

```
UC-27 — The owner deletes their dashboard
Goal:          Confirm the owner may delete, and everything it made goes with it.
Log in as:     dana
Setup needed:  UC-23 to UC-26
Input:         none
Steps:         1. Open UC Test Board (switcher). Click the gear button →
                  "Delete dashboard". Confirm.
Expected:      A confirmation is asked first. Afterwards UC Test Board is gone from the
               switcher and from Configuration → Dashboards; no "UC Test Board" menu entry
               remains for anyone.
Result:        PASS / FAIL  — ______________________
```

```
UC-28 — An editor changes the dashboard but cannot delete it or change its sharing
Goal:          Confirm the editor's rights and their limits.
Log in as:     eli  (Designer, editor of Sales Overview)
Setup needed:  none
Input:         widget "Open quotations" renamed to "Open quotes"
Steps:         1. Open Sales Overview. Click the gear button (top right).
               2. Hover over "Open quotations", click the three-dot button → Edit. Change Name to "Open quotes".
                  Save.
               3. Gear button → Settings. Open the Sharing page.
Expected:      Step 1: the menu has "Settings" and "Export definition" - NO "Delete dashboard".
               "Add widget" and "Arrange" are present.
               Step 2: the tile is now titled "Open quotes".
               Step 3: Owner and Editors are read-only for eli.
Clean-up:      Rename the widget back to "Open quotations".
Result:        PASS / FAIL  — ______________________
```

```
UC-29 — A designer cannot change someone else's dashboard (refusal)
Goal:          Confirm being a Designer does not open other designers' dashboards.
Log in as:     eli
Setup needed:  none
Input:         Description "Changed by Eli"
Steps:         1. Open Company Overview (owned by dana, open to everyone).
               2. Business Dashboards → Configuration → Dashboards → Company Overview.
                  Type "Changed by Eli" in Description. Save.
Expected:      Step 1: no "Add widget", "Arrange" or gear button on Company Overview.
               Step 2: refused with "Only the owner of Company Overview, its editors and
               dashboard administrators may change it." Nothing is saved.
Clean-up:      Click "Discard" on the form.
Result:        PASS / FAIL  — ______________________
```

```
UC-30 — A designer does not even see another designer's private dashboard
Goal:          Confirm a dashboard outside a designer's audience is invisible to them.
Log in as:     dana
Setup needed:  none
Input:         none
Steps:         1. Click the switcher on any dashboard.
               2. Business Dashboards → Configuration → Dashboards.
Expected:      Neither the switcher (section "Mine": Company Overview, Sales Overview, Sales
               Pipeline) nor the Dashboards list contains "Team Leads Weekly" (eli's, shared
               only with Sales Team Leads).
               Log in as eli: the switcher shows "Team Leads Weekly" under "Mine".
Result:        PASS / FAIL  — ______________________
```

```
UC-31 — The owner offers a filter to everyone, in a group
Goal:          Confirm shared filters, groups and their effect on another reader.
Log in as:     dana, then oscar
Setup needed:  none
Input:         Condition Country is Germany; filter "Germany", group "Region"
Steps:         1. As dana: open Company Overview. Add condition → Country is Germany → Apply.
               2. "Save as filter". Name "Germany". Tick "Offer it to everyone who opens this
                  dashboard". Group: "Region". Leave "On by default" unticked. Save.
               3. As oscar: open Company Overview. Click "Germany".
Expected:      Step 1: Customers = 5, Contacts = 3.
               Step 2: a framed group "Region" with the button "Germany" (no person icon).
               Step 3: oscar sees the "Region" group with "Germany"; clicking it gives
               Customers = 5, Contacts = 3. oscar has no Rename/Delete on it.
Clean-up:      As dana: Configuration → Dashboards → Company Overview → Filters page →
               delete the "Germany" line → Save.
Result:        PASS / FAIL  — ______________________
```

```
UC-32 — Adding a drill-down level (configuration change)
Goal:          Confirm a chart drills after a level is added, and opens records before.
Log in as:     dana
Setup needed:  none
Input:         widget "Orders by status", level Group By "Salesperson"
Steps:         1. Open Sales Overview, period All Time. Click the "Sales Order" slice of
                  "Orders by status".
               2. Go back. Three-dot button on "Orders by status" → Edit → Drill-Down page → Add a line →
                  Group By: type "Sales", pick "Salesperson". Save.
               3. Click the "Sales Order" slice again.
Expected:      Step 1: a list "Orders by status - Sales Order" opens (182 records).
               Step 3: the card itself changes to one slice per salesperson for confirmed
               orders, with breadcrumb "All > Sales Order"; no list opens.
Clean-up:      Edit the widget again → Drill-Down page → delete the line → Save.
Result:        PASS / FAIL  — ______________________
```

```
UC-33 — Exporting a definition and importing it back
Goal:          Confirm export/import, and that an import is private and not in a menu.
Log in as:     dana, then oscar
Setup needed:  none
Input:         the file "Company Overview.dashboard.json"
Steps:         1. As dana: open Company Overview → gear button → "Export definition". A file
                  "Company Overview.dashboard.json" downloads.
               2. Configuration → Import. Choose the file. Click "Preview".
               3. Click "Import", then "Open".
               4. Configuration → Dashboards: look at the new line.
               5. As oscar: open the switcher.
Expected:      Step 2: "Nothing has been created yet. Import will create:" followed by the
               line "Company Overview (2): 3 widgets, 0 filters". Nothing exists yet.
               Step 3: "Created, owned by you and visible only to you until you share them:"
               and the same line; "Open" shows "Company Overview (2)" with the same widgets.
               Step 4: Owner Dana Whitfield, Visible To "Visible to: Dana Whitfield", Shown In
               Menu unticked.
               Step 5: oscar sees only "Company Overview", not "Company Overview (2)".
Clean-up:      As dana: delete "Company Overview (2)" (gear button → Delete dashboard).
Result:        PASS / FAIL  — ______________________
```

```
UC-34 — Importing a file that is not a dashboard (refusal)
Goal:          Confirm bad files are refused in words.
Log in as:     dana
Setup needed:  a text file named test.json containing just {"hello": 1}
Input:         test.json
Steps:         1. Configuration → Import → choose test.json → "Preview".
Expected:      Refused with "That file is not a dashboard definition: it does not say which
               version wrote it." No dashboard is created.
Result:        PASS / FAIL  — ______________________
```

```
UC-35 — A reader cannot design (refusal)
Goal:          Confirm readers have no design controls anywhere.
Log in as:     rita
Setup needed:  none
Input:         none
Steps:         1. Open Sales Overview and hover over any card.
               2. Look for a Configuration menu.
Expected:      Cards show only "Download as a spreadsheet" and "Download as CSV" - no three-dot button.
               No "Add widget", "Arrange" or gear button. No Configuration menu.
Result:        PASS / FAIL  — ______________________
```

---

## D. Administration and configuration changes

```
UC-36 — Model Policy: opening a refused model to dashboards (configuration change)
Goal:          Confirm the policy refuses technical models and an exception opens one.
Log in as:     dana, then ada, then dana
Setup needed:  none
Input:         Model "Activity Type (mail.activity.type)"; Why "Activity mix on the sales board"
Steps:         1. As dana: open Sales Overview → Add widget → Model: type "Activity Type".
                  Close the dialog without saving (Discard).
               2. As dana: check the Configuration menu for "Model Policy".
               3. As ada: Configuration → Model Policy → New → Model "Activity Type
                  (mail.activity.type)", Why "Activity mix on the sales board" → Save.
               4. As dana: repeat step 1.
Expected:      Step 1: nothing is found for "Activity Type".
               Step 2: there is no "Model Policy" menu for dana (Administrators only).
               Step 3: the line is saved.
               Step 4: "Activity Type (mail.activity.type)" is now offered.
Clean-up:      As ada: delete the Model Policy line.
Result:        PASS / FAIL  — ______________________
```

```
UC-37 — A dashboard administrator sees and manages every dashboard
Goal:          Confirm the Administrator role.
Log in as:     ada  (Business Dashboards: Administrator, in no dashboard's audience)
Setup needed:  none
Input:         none
Steps:         1. Open the switcher.
               2. Open Team Leads Weekly. Click the gear button.
               3. Configuration → Dashboards → Team Leads Weekly → Sharing page → open
                  "Under Menu".
Expected:      Step 1: "Everyone": Company Overview; "Other dashboards": Sales Overview,
               Sales Pipeline, Team Leads Weekly.
               Step 2: Settings, Export definition AND "Delete dashboard" (do not confirm).
               Step 3: the choices include Business Dashboards and the top menus of other
               apps such as Sales, CRM, Contacts.
               Configuration also has "Model Policy".
Result:        PASS / FAIL  — ______________________
```

```
UC-38 — Transferring ownership, and refusing a non-designer owner
Goal:          Confirm transfer rules.
Log in as:     ada
Setup needed:  none
Input:         Owner: Rita Calloway (refused), then Dana Whitfield
Steps:         1. Configuration → Dashboards → Team Leads Weekly → Sharing page.
               2. Owner: "Rita Calloway". Save.
               3. Discard. Owner: "Dana Whitfield". Save.
Expected:      Step 2: refused: "Rita Calloway cannot own a dashboard: the owner must hold
               the Dashboard Designer role."
               Step 3: saved; Owner = Dana Whitfield and Editors now lists Eli Okafor (the
               previous owner is kept as an editor).
Clean-up:      Owner back to "Eli Okafor", remove Dana Whitfield from Editors if listed,
               remove Eli from Editors, Save.
Result:        PASS / FAIL  — ______________________
```

```
UC-39 — Giving and taking the Designer role (configuration change)
Goal:          Confirm the role controls the Configuration menu, and a lapsed editor is shown.
Log in as:     admin, then oscar, then eli
Setup needed:  none
Input:         oscar: Business Dashboards = Designer; eli: Business Dashboards = empty
Steps:         1. As admin: Settings → Users & Companies → Users → Oscar Pietersen →
                  Business Dashboards: "Designer" → Save.
               2. As oscar: open Business Dashboards.
               3. As admin: set Oscar back to empty (Read only). Open Eli Okafor → Business
                  Dashboards: empty → Save.
               4. As admin: Configuration → Dashboards → Sales Overview → Sharing page.
               5. As eli: open Sales Overview.
Expected:      Step 2: a "Configuration" menu with Dashboards, Widgets and Import (no Model
               Policy).
               Step 4: "Eli Okafor" is shown struck through in Editors, with the note
               "Editors shown struck through no longer hold the Designer role…".
               Step 5: eli (now a reader in Sales Team Leads) sees Sales Overview without
               "Add widget", "Arrange" or gear button.
Clean-up:      As admin: give Eli Okafor "Designer" again. Check Sales Overview's Editors is no
               longer struck through.
Result:        PASS / FAIL  — ______________________
```

```
UC-40 — An editor cannot delete (refusal through the form)
Goal:          Confirm deletion is for the owner and administrators only.
Log in as:     eli
Setup needed:  UC-39 clean-up done (eli is a Designer again)
Input:         none
Steps:         1. Configuration → Dashboards → tick Sales Overview → Actions (gear icon) → Delete →
                  confirm.
Expected:      Refused: "Only the owner of Sales Overview and dashboard administrators may
               delete it. Editors can archive it instead." Sales Overview still exists.
Result:        PASS / FAIL  — ______________________
```

```
UC-41 — The phone layout
Goal:          Confirm a dashboard is one column on a phone.
Log in as:     dana
Setup needed:  none
Input:         browser window 375 pixels wide (or the browser's device toolbar, "iPhone SE")
Steps:         1. Open Sales Overview with a phone-sized window.
Expected:      Widgets are stacked in one column, in reading order (first row left to
               right, then the next). There is no "Arrange" button and no three-dot button on the
               cards; the period selector still works.
Result:        PASS / FAIL  — ______________________
```

```
UC-42 — A published dashboard's menu reaches its owner, editors and administrators
Goal:          Confirm the menu entry is shown to everyone who may open the dashboard,
               not only to its groups.
Log in as:     dana, then admin, eli, uma, rita, oscar
Setup needed:  none
Input:         none
Steps:         1. As dana: Configuration → Dashboards → Sales Overview. If "Show In Menu"
                  is offered, click it (no confirmation is asked).
               2. As admin (not in "Sales Team Leads"): open Business Dashboards.
               3. Repeat step 2 as eli (editor), uma (shared by name), rita (Sales Team
                  Leads) and oscar (not in the audience).
Expected:      Step 2: the menu bar has "My Dashboards" and "Sales Overview"; clicking
               "Sales Overview" opens it.
               Step 3: eli, uma and rita have the "Sales Overview" entry too; oscar does not.
               dana (step 1, after the page reloads) has it as well.
Result:        PASS / FAIL  — ______________________
```

---

## Coverage

| Role | Use cases (refusals in bold) |
|---|---|
| Portal user (paula) | **UC-02** |
| No access to a dashboard (oscar, sam) | UC-03, **UC-04**, UC-16, UC-17 |
| Reader by group (rita) | UC-05, UC-07 to UC-15, UC-18, UC-22, **UC-35** |
| Reader by name, own records only (uma) | UC-06, UC-11, UC-19, UC-20, UC-21, UC-22, UC-26, UC-42 |
| Designer / owner (dana) | UC-23 to UC-27, **UC-30**, UC-31 to UC-34, UC-41, UC-42 |
| Editor (eli) | UC-28, **UC-29**, **UC-40**, UC-42 |
| Administrator (ada, admin) | UC-01, UC-36 to UC-39, **UC-38**, UC-42 |

Configuration changes: UC-19 (time zone), UC-20 (language), UC-26 (audience), UC-32
(drill-down level), UC-36 (Model Policy), UC-39 (roles).
