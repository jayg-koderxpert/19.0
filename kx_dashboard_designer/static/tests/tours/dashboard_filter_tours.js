import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

/**
 * Tours for the 1.1.0 step-C screens - dashboard filters, conditions on the
 * exposed fields, saved filters, drill-down and "Open with" - one per role,
 * each run AS that user, refusals included.
 *
 * Community and Enterprise both: wait for the app name in .o_menu_brand
 * before touching menus, never rely on the Enterprise home menu.
 */

const tours = registry.category("web_tour.tours");

const openDashboardsApp = () => [
    {
        content: "The first screen has loaded (the apps menu may be the dashboard's own)",
        trigger: ".o_action_manager :is(.o_action, .o-mail-Discuss)",
    },
    stepUtils.showAppsMenuItem(),
    {
        content: "Open Business Dashboards",
        trigger: '.o_app[data-menu-xmlid="kx_dashboard_designer.menu_dashboard_root"]',
        run: "click",
    },
    {
        content: "Business Dashboards has loaded",
        trigger: ".o_main_navbar .o_menu_brand:contains('Business Dashboards'), .o_kx_sidenav_brand:contains('Business Dashboards')",
    },
];

const card = (title) => `.o_dashboard_designer_widget:has(.o_dashboard_designer_widget_title:contains('${title}'))`;
const tile = (title, value) => ({
    content: `${title} shows ${value}`,
    trigger: `${card(title)} .o_dashboard_designer_value:contains('${value}')`,
});
const filterButton = (name) => `.o_dashboard_designer_filter_bar .o_dashboard_designer_filter:contains('${name}')`;

const switchTo = (name) => [
    {
        content: "Open the switcher",
        trigger: ".o_dashboard_designer_switcher",
        run: "click",
    },
    {
        content: `Switch to ${name}`,
        trigger: `.o_dashboard_designer_switcher_menu .o_dashboard_designer_switcher_item:contains('${name}')`,
        run: "click",
    },
    {
        content: `${name} opened`,
        trigger: `.o_dashboard_designer_name:contains('${name}')`,
    },
];

/** Pick an option of a plain <select> by its label. */
const selectLabel = (selector, label) => ({
    content: `Choose ${label}`,
    trigger: selector,
    run({ anchor }) {
        const option = [...anchor.options].find((item) => item.textContent.trim() === label);
        if (!option) {
            throw new Error(`No option ${label} in ${anchor.outerHTML}`);
        }
        anchor.value = option.value;
        anchor.dispatchEvent(new Event("change", { bubbles: true }));
    },
});

/** Click one bar of a chart, found through Chart.js itself. */
const clickBar = (title, label) => ({
    content: `Click the ${label} bar of ${title}`,
    trigger: `${card(title)} canvas`,
    async run({ anchor }) {
        // eslint-disable-next-line no-undef
        const chart = Chart.getChart(anchor);
        const index = chart.data.labels.indexOf(label);
        if (index === -1) {
            throw new Error(`No ${label} bar in ${chart.data.labels}`);
        }
        const bar = chart.getDatasetMeta(0).data[index];
        const box = anchor.getBoundingClientRect();
        const horizontal = chart.options.indexAxis === "y";
        const options = {
            bubbles: true,
            cancelable: true,
            clientX: box.left + (horizontal ? (bar.x + bar.base) / 2 : bar.x),
            clientY: box.top + (horizontal ? bar.y : (bar.y + bar.base) / 2),
        };
        anchor.dispatchEvent(new MouseEvent("mousemove", options));
        anchor.dispatchEvent(new MouseEvent("click", options));
    },
});

const chartLabels = (title, labels) => ({
    content: `${title} shows ${labels.join(", ")}`,
    trigger: `${card(title)} canvas`,
    run({ anchor }) {
        // eslint-disable-next-line no-undef
        const chart = Chart.getChart(anchor);
        // Sorted: two groups of the same size come in either order.
        const shown = JSON.stringify([...(chart?.data.labels || [])].sort());
        if (shown !== JSON.stringify([...labels].sort())) {
            throw new Error(`${title} shows ${shown}`);
        }
    },
});

/** Add a condition on a selection or yes/no field, from the bar. */
const addSelectCondition = (field, operator, value) => [
    {
        content: "Add condition",
        trigger: ".o_dashboard_designer_filter_bar .o_dashboard_designer_add_condition",
        run: "click",
    },
    selectLabel(".o_dashboard_designer_condition_editor .o_dashboard_designer_condition_field", field),
    selectLabel(".o_dashboard_designer_condition_editor .o_dashboard_designer_condition_operator", operator),
    selectLabel(".o_dashboard_designer_condition_editor .o_dashboard_designer_condition_value", value),
    {
        content: "Apply",
        trigger: ".o_dashboard_designer_condition_editor .o_dashboard_designer_condition_apply",
        run: "click",
    },
    {
        content: "The condition is a chip on the bar",
        trigger: `.o_dashboard_designer_condition_chip:contains('${field} ${operator} ${value}')`,
    },
];

/** Add "<field> is <record>", the record searched as the reader. */
const addRecordCondition = (field, search, record) => [
    {
        content: "Add condition",
        trigger: ".o_dashboard_designer_filter_bar .o_dashboard_designer_add_condition",
        run: "click",
    },
    selectLabel(".o_dashboard_designer_condition_editor .o_dashboard_designer_condition_field", field),
    {
        // One step: "edit" clicks the field (which opens the search) and
        // types. A separate click first would close it again.
        content: `Search ${search}`,
        trigger: ".o_dashboard_designer_condition_editor .o_dashboard_designer_condition_record input",
        run: `edit ${search}`,
    },
    {
        content: `Pick ${record}, offered by a search as me`,
        trigger: `.o_select_menu_item:contains('${record}')`,
        run: "click",
    },
    {
        content: "Apply",
        trigger: ".o_dashboard_designer_condition_editor .o_dashboard_designer_condition_apply",
        run: "click",
    },
    {
        content: "The condition is a chip on the bar",
        trigger: `.o_dashboard_designer_condition_chip:contains('${field} is ${record}')`,
    },
];

const saveAsFilter = (name, { share = false, group = "", byDefault = false } = {}) => {
    const steps = [
        {
            content: "Save as filter",
            trigger: ".o_dashboard_designer_filter_bar .o_dashboard_designer_save_filter",
            run: "click",
        },
        {
            content: "Name it",
            trigger: ".modal .o_dashboard_designer_filter_name",
            run: `edit ${name}`,
        },
    ];
    if (share) {
        steps.push({
            content: "Offer it to everyone",
            trigger: ".modal .o_dashboard_designer_filter_shared",
            run: "click",
        });
        if (group) {
            steps.push({
                content: `In the group ${group}`,
                trigger: ".modal .o_dashboard_designer_filter_group_input",
                run: `edit ${group}`,
            });
        }
        if (byDefault) {
            steps.push({
                content: "On by default",
                trigger: ".modal .o_dashboard_designer_filter_default",
                run: "click",
            });
        }
    }
    steps.push(
        {
            content: "Save",
            trigger: ".modal .o_dashboard_designer_filter_save_confirm",
            run: "click",
        },
        {
            content: "The filter is on the bar, switched on, and the chips are gone",
            trigger: `body:not(:has(.modal)) ${filterButton(name)}.o_dashboard_designer_filter_active`,
        },
        {
            content: "No condition chip left",
            trigger: ".o_dashboard_designer_filter_bar:not(:has(.o_dashboard_designer_condition_chip))",
        }
    );
    return steps;
};

// ---------------------------------------------------------- reader by group

tours.add("dashboard_designer_c_reader_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "D1 opens",
            trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
        {
            content: "The Kind group is one labelled cluster",
            trigger: ".o_dashboard_designer_filter_group[data-group='Kind']:has(.o_dashboard_designer_filter:contains('Contacts')):has(.o_dashboard_designer_filter:contains('Invoice addresses'))",
        },
        {
            content: "Contacts is on by default",
            trigger: `${filterButton("Contacts")}.o_dashboard_designer_filter_active`,
        },
        tile("Contacts", "2"),
        {
            content: "The countries widget says the Kind filter means nothing to it",
            trigger: `${card("Countries")} .o_dashboard_designer_not_filtered:contains('Kind')`,
        },
        {
            content: "Switch on Invoice addresses too",
            trigger: filterButton("Invoice addresses"),
            run: "click",
        },
        {
            content: "One group: contacts OR invoice addresses",
            trigger: `${filterButton("Invoice addresses")}.o_dashboard_designer_filter_active`,
        },
        tile("Contacts", "3"),
        ...addRecordCondition("Country", "Belg", "Belgium"),
        tile("Contacts", "2"),
        ...saveAsFilter("Belgians"),
        {
            content: "A reader's filter is their own: no way to offer it to others was shown",
            trigger: `${filterButton("Belgians")} .fa-user-o`,
        },
        tile("Contacts", "2"),
        // --- drill down, and back up -------------------------------------
        {
            content: "The chart says a click drills",
            trigger: `${card("By type")} .o_dashboard_designer_drill_hint`,
        },
        clickBar("By type", "Contact"),
        {
            content: "The breadcrumb names the bar",
            trigger: `${card("By type")} .o_dashboard_designer_drill_crumbs:contains('All'):contains('Contact')`,
        },
        chartLabels("By type", ["Belgium"]),
        {
            content: "Back to the top",
            trigger: `${card("By type")} .o_dashboard_designer_drill_up:contains('All')`,
            run: "click",
        },
        {
            content: "No breadcrumb at the top level",
            trigger: `${card("By type")}:not(:has(.o_dashboard_designer_drill_crumbs))`,
        },
        clickBar("By type", "Invoice"),
        {
            content: "The last level: a click opens the records",
            trigger: `${card("By type")} .o_dashboard_designer_drill_current:contains('Invoice')`,
        },
        chartLabels("By type", ["Belgium"]),
        clickBar("By type", "Belgium"),
        {
            content: "The one invoice address in Belgium opens",
            trigger: ".o_form_view .o_breadcrumb:contains('DDX Beta')",
        },
        {
            content: "Back to the dashboard",
            trigger: ".o_breadcrumb .o_back_button",
            run: "click",
        },
        {
            content: "The filters were remembered",
            trigger: `${filterButton("Belgians")}.o_dashboard_designer_filter_active`,
        },
        // --- rename and delete my own filters ------------------------------
        {
            content: "Open my older filter's menu",
            trigger: `.o_dashboard_designer_filter_bar .btn-group:has(.o_dashboard_designer_filter:contains('My contacts')) .o_dashboard_designer_filter_menu`,
            run: "click",
        },
        {
            content: "Rename",
            trigger: ".dropdown-menu .o_dashboard_designer_filter_rename",
            run: "click",
        },
        {
            content: "A new name",
            trigger: ".modal .o_dashboard_designer_filter_name",
            run: "edit My contact people",
        },
        {
            content: "Save",
            trigger: ".modal .o_dashboard_designer_filter_save_confirm",
            run: "click",
        },
        {
            content: "Renamed",
            trigger: `body:not(:has(.modal)) ${filterButton("My contact people")}`,
        },
        {
            content: "Open the menu of Belgians",
            trigger: `.o_dashboard_designer_filter_bar .btn-group:has(.o_dashboard_designer_filter:contains('Belgians')) .o_dashboard_designer_filter_menu`,
            run: "click",
        },
        {
            content: "Delete",
            trigger: ".dropdown-menu .o_dashboard_designer_filter_delete",
            run: "click",
        },
        {
            content: "Confirm",
            trigger: ".modal .modal-footer .btn-danger",
            run: "click",
        },
        {
            content: "Gone, and the figures with it",
            trigger: ".o_dashboard_designer_filter_bar:not(:has(.o_dashboard_designer_filter:contains('Belgians')))",
        },
        tile("Contacts", "3"),
    ],
});

// ----------------------------------------------------------- reader by name

tours.add("dashboard_designer_c_reader_user_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "D1 opens",
            trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
        {
            content: "Another reader's own filter is not on my bar",
            trigger: ".o_dashboard_designer_filter_bar:has(.o_dashboard_designer_filter:contains('Contacts')):not(:has(.o_dashboard_designer_filter:contains('My contacts')))",
        },
        ...addSelectCondition("Contact type", "is", "Invoice"),
        {
            content: "The countries widget says the condition did not apply to it",
            trigger: `${card("Countries")} .o_dashboard_designer_not_filtered:contains('Contact type is Invoice')`,
        },
        {
            content: "Remove the condition",
            trigger: ".o_dashboard_designer_condition_chip .o_dashboard_designer_condition_remove",
            run: "click",
        },
        {
            content: "No chip",
            trigger: ".o_dashboard_designer_filter_bar:not(:has(.o_dashboard_designer_condition_chip))",
        },
        tile("Contacts", "2"),
    ],
});

// ------------------------------------------------------------------ outsider

tours.add("dashboard_designer_c_outsider_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "My Dashboards opens the open dashboard",
            trigger: ".o_dashboard_designer_name:contains('Fixture D2 Open')",
        },
        {
            content: "D2's own filter is offered, none of D1's",
            trigger: ".o_dashboard_designer_filter_bar:has(.o_dashboard_designer_filter:contains('Countries only')):not(:has(.o_dashboard_designer_filter:contains('Contacts'))):not(:has(.o_dashboard_designer_filter:contains('Invoice addresses')))",
        },
        {
            content: "Add condition",
            trigger: ".o_dashboard_designer_filter_bar .o_dashboard_designer_add_condition",
            run: "click",
        },
        {
            content: "Only D2's own filterable field is offered - none of D1's",
            trigger: ".o_dashboard_designer_condition_editor .o_dashboard_designer_condition_field",
            run({ anchor }) {
                const names = [...anchor.options].map((option) => option.textContent.trim());
                if (JSON.stringify(names) !== JSON.stringify(["Kind"])) {
                    throw new Error(`Offered: ${names}`);
                }
            },
        },
    ],
});

// --------------------------------------------------------------------- owner

tours.add("dashboard_designer_c_owner_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "Open Configuration",
            trigger: ".o_menu_sections button:contains('Configuration'), .o_kx_sidenav_items .o_kx_sidenav_item:contains('Configuration')",
            run: "click",
        },
        {
            content: "Dashboards",
            trigger: ".dropdown-menu .dropdown-item:contains('Dashboards')",
            run: "click",
        },
        {
            content: "Open D2",
            trigger: ".o_list_view .o_data_row td:contains('Fixture D2 Open')",
            run: "click",
        },
        {
            content: "Filterable Fields",
            trigger: ".o_notebook .nav-link:contains('Filterable Fields')",
            run: "click",
        },
        {
            content: "Add one",
            trigger: ".o_field_widget[name=filter_field_ids] .o_field_x2many_list_row_add a",
            run: "click",
        },
        {
            content: "Call it Type",
            trigger: ".modal .o_field_widget[name=name] input",
            run: "edit Type",
        },
        {
            content: "Add the field it means on a model",
            trigger: ".modal .o_field_widget[name=mapping_ids] .o_field_x2many_list_row_add a",
            run: "click",
        },
        {
            content: "Open the model picker",
            trigger: ".modal .o_data_row .o_field_widget[name=model_id] input",
            run: "click",
        },
        {
            content: "Narrow it to contacts",
            trigger: ".modal .o_data_row .o_field_widget[name=model_id] input",
            run: "edit res.partner",
        },
        {
            content: "Contact",
            trigger: ".o_select_menu_item:contains('(res.partner)')",
            run: "click",
        },
        {
            content: "Open the field picker",
            trigger: ".modal .o_data_row .o_field_widget[name=field_id] input",
            run: "click",
        },
        {
            content: "Narrow it",
            trigger: ".modal .o_data_row .o_field_widget[name=field_id] input",
            run: "edit (type)",
        },
        {
            content: "Address Type, offered as a field readers may filter on",
            trigger: ".o_select_menu_item:contains('(type)')",
            run: "click",
        },
        {
            content: "Save the filterable field",
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        {
            content: "It is listed",
            trigger: "body:not(:has(.modal)) .o_field_widget[name=filter_field_ids] .o_data_row:contains('Type')",
        },
        {
            content: "Open it (the form saves first)",
            trigger: ".o_form_view button[name=action_open]",
            run: "click",
        },
        {
            content: "D2 opens",
            trigger: ".o_dashboard_designer_name:contains('Fixture D2 Open')",
        },
        // --- a drill-down level, from the card ----------------------------
        {
            content: "Open the By type card's menu",
            trigger: `${card("By type")} .o_dashboard_designer_widget_menu`,
            run: "click",
        },
        {
            content: "Edit",
            trigger: ".dropdown-menu .o_dashboard_designer_widget_edit",
            run: "click",
        },
        {
            content: "Drill-Down",
            trigger: ".modal .o_notebook .nav-link:contains('Drill-Down')",
            run: "click",
        },
        {
            content: "Add a level",
            trigger: ".modal .o_field_widget[name=drill_ids] .o_field_x2many_list_row_add a",
            run: "click",
        },
        {
            content: "Open the field picker",
            trigger: ".modal .o_field_widget[name=drill_ids] .o_data_row .o_field_widget[name=group_field_id] input",
            run: "click",
        },
        {
            content: "Narrow it",
            trigger: ".modal .o_field_widget[name=drill_ids] .o_data_row .o_field_widget[name=group_field_id] input",
            run: "edit (country_id)",
        },
        {
            content: "Country",
            trigger: ".o_select_menu_item:contains('(country_id)')",
            run: "click",
        },
        {
            content: "Save the widget",
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        {
            content: "The chart now drills",
            trigger: `body:not(:has(.modal)) ${card("By type")} .o_dashboard_designer_drill_hint`,
        },
        clickBar("By type", "Contact"),
        {
            content: "The level below Contact",
            trigger: `${card("By type")} .o_dashboard_designer_drill_crumbs:contains('Contact')`,
        },
        chartLabels("By type", ["Belgium", "France"]),
        // --- a condition, saved as one of the dashboard's filters ----------
        ...addSelectCondition("Type", "is", "Contact"),
        ...saveAsFilter("Only contacts", { share: true, group: "Kind", byDefault: true }),
        {
            content: "It sits in its group, labelled",
            trigger: ".o_dashboard_designer_filter_group[data-group='Kind'] .o_dashboard_designer_filter:contains('Only contacts')",
        },
        {
            content: "And is not a personal one",
            trigger: `${filterButton("Only contacts")}:not(:has(.fa-user-o))`,
        },
    ],
});

// -------------------------------------------------------------------- editor

tours.add("dashboard_designer_c_editor_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "D1, which I edit",
            trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
        ...addSelectCondition("Contact type", "is", "Invoice"),
        {
            content: "Save as filter",
            trigger: ".o_dashboard_designer_filter_bar .o_dashboard_designer_save_filter",
            run: "click",
        },
        {
            content: "An editor may offer it to everyone",
            trigger: ".modal .o_dashboard_designer_filter_shared",
            run: "click",
        },
        {
            content: "Name it",
            trigger: ".modal .o_dashboard_designer_filter_name",
            run: "edit Invoices for all",
        },
        {
            content: "Save",
            trigger: ".modal .o_dashboard_designer_filter_save_confirm",
            run: "click",
        },
        {
            content: "It is one of the dashboard's filters now",
            trigger: `body:not(:has(.modal)) ${filterButton("Invoices for all")}.o_dashboard_designer_filter_active:not(:has(.fa-user-o))`,
        },
    ],
});

// ------------------------------------------------- designer, not an editor

tours.add("dashboard_designer_c_designer_other_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "D2 opens (open to everyone, not mine)",
            trigger: ".o_dashboard_designer_name:contains('Fixture D2 Open')",
        },
        ...addSelectCondition("Kind", "is", "Contact"),
        {
            content: "Save as filter",
            trigger: ".o_dashboard_designer_filter_bar .o_dashboard_designer_save_filter",
            run: "click",
        },
        {
            content: "Not an editor of D2: the filter can only be my own",
            trigger: ".modal:not(:has(.o_dashboard_designer_filter_shared)) .o_dashboard_designer_filter_name",
            run: "edit Mine on D2",
        },
        {
            content: "Save",
            trigger: ".modal .o_dashboard_designer_filter_save_confirm",
            run: "click",
        },
        {
            content: "My own filter",
            trigger: `body:not(:has(.modal)) ${filterButton("Mine on D2")} .fa-user-o`,
        },
    ],
});

// --------------------------------------------------------------------- admin

tours.add("dashboard_designer_c_admin_tour", {
    steps: () => [
        ...openDashboardsApp(),
        ...switchTo("Fixture D2 Open"),
        {
            content: "Open the Contacts tile's menu",
            trigger: `${card("Contacts")} .o_dashboard_designer_widget_menu`,
            run: "click",
        },
        {
            content: "Edit",
            trigger: ".dropdown-menu .o_dashboard_designer_widget_edit",
            run: "click",
        },
        {
            content: "Appearance",
            trigger: ".modal .o_notebook .nav-link:contains('Appearance')",
            run: "click",
        },
        {
            content: "Open the Open With picker",
            trigger: ".modal .o_field_widget[name=open_action_id] input",
            run: "click",
        },
        {
            content: "Narrow it",
            trigger: ".modal .o_field_widget[name=open_action_id] input",
            run: "edit DD contacts board",
        },
        {
            content: "Offered: an action on contacts I may use",
            trigger: ".o_select_menu_item:contains('DD contacts board')",
            run: "click",
        },
        {
            content: "Save",
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        {
            content: "Back on the dashboard",
            trigger: "body:not(:has(.modal)) .o_dashboard_designer_name:contains('Fixture D2 Open')",
        },
        {
            content: "Click the tile",
            trigger: `${card("Contacts")} .o_dashboard_designer_number`,
            run: "click",
        },
        {
            content: "The chosen action's own view opens, on the tile's records",
            trigger: ".o_kanban_view .o_kanban_record:contains('DDX Alpha')",
        },
        {
            content: "Named after the widget",
            trigger: ".o_breadcrumb:contains('Contacts')",
        },
    ],
});
