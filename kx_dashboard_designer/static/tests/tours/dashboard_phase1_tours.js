import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

/**
 * Tours for the 1.1.0 step-B screens, one per role, each run AS that user.
 *
 * Community and Enterprise both: wait for the app name in .o_menu_brand
 * before touching menus, never rely on the Enterprise home menu.
 */

const tours = registry.category("web_tour.tours");

const HOSTILE = "<img src=x onerror=alert(1)>";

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

const openConfiguration = (item) => [
    {
        content: "Open Configuration",
        trigger: ".o_menu_sections button:contains('Configuration'), .o_kx_sidenav_items .o_kx_sidenav_item:contains('Configuration')",
        run: "click",
    },
    {
        content: `Go to ${item}`,
        trigger: `.dropdown-menu .dropdown-item:contains('${item}')`,
        run: "click",
    },
];

const card = (title) => `.o_dashboard_designer_widget:has(.o_dashboard_designer_widget_title:contains('${title}'))`;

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

/** Drag a card's title by a number of grid rows, with pointer events. */
const dragDown = (title, rows) => ({
    content: `Drag ${title} down ${rows} rows`,
    trigger: `${card(title)} .o_dashboard_designer_widget_head`,
    async run({ anchor }) {
        const box = anchor.getBoundingClientRect();
        // One grid row is the row height plus the gap between rows.
        const grid = getComputedStyle(anchor.closest(".o_dashboard_designer_grid"));
        const step = parseFloat(grid.gridAutoRows) + parseFloat(grid.rowGap);
        const at = (dy) => ({
            bubbles: true,
            cancelable: true,
            pointerId: 1,
            button: 0,
            clientX: box.left + 20,
            clientY: box.top + 8 + dy,
        });
        anchor.dispatchEvent(new PointerEvent("pointerdown", at(0)));
        window.dispatchEvent(new PointerEvent("pointermove", at(rows * step)));
        window.dispatchEvent(new PointerEvent("pointerup", at(rows * step)));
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
        const options = {
            bubbles: true,
            cancelable: true,
            clientX: box.left + bar.x,
            clientY: box.top + (bar.y + bar.base) / 2,
        };
        anchor.dispatchEvent(new MouseEvent("mousemove", options));
        anchor.dispatchEvent(new MouseEvent("click", options));
    },
});

const noEditControls = {
    content: "A reader gets no Add widget, Arrange or Configure control",
    trigger:
        ".o_dashboard_designer_bar:not(:has(.o_dashboard_designer_add_widget)):not(:has(.o_dashboard_designer_arrange)):not(:has(.o_dashboard_designer_configure))",
};

// --------------------------------------------------------------------- reader

tours.add("dashboard_designer_b_reader_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "My Dashboards opens the first dashboard shared with me",
            trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
        {
            content: "Open the switcher",
            trigger: ".o_dashboard_designer_switcher",
            run: "click",
        },
        {
            content: "It lists the open dashboard, under Everyone",
            trigger: ".o_dashboard_designer_switcher_menu .o_dashboard_designer_switcher_item:contains('Fixture D2 Open')",
        },
        {
            content: "And neither another company's nor a users-only one",
            trigger:
                ".o_dashboard_designer_switcher_menu:not(:has(.o_dashboard_designer_switcher_item:contains('Fixture D3'))):not(:has(.o_dashboard_designer_switcher_item:contains('Fixture D4')))",
        },
        {
            content: "Close the switcher",
            trigger: ".o_dashboard_designer_switcher",
            run: "click",
        },
        ...switchTo("Fixture D2 Open"),
        ...switchTo("Fixture D1 Restricted"),
        {
            content: "The dated tile counts the three contacts",
            trigger: `${card("Dated contacts")} .o_dashboard_designer_value:contains('3')`,
        },
        {
            content: "Choose Between Two Dates",
            trigger: "select.o_dashboard_designer_period",
            run: "select custom",
        },
        {
            content: "No dates yet: everything, and the widget says so",
            trigger: `${card("Dated contacts")} .o_dashboard_designer_subtitle:contains('custom range not set')`,
        },
        {
            content: "From",
            trigger: ".o_dashboard_designer_custom_range .o_dashboard_designer_date_from",
            run: "edit 01/01/2000 && press Enter",
        },
        {
            content: "To",
            trigger: ".o_dashboard_designer_custom_range .o_dashboard_designer_date_to",
            run: "edit 01/31/2000 && press Enter",
        },
        {
            content: "January 2000 holds none of them: it really filters",
            trigger: `${card("Dated contacts")} .o_dashboard_designer_value:contains('0')`,
        },
        {
            content: "The subtitle names the dates",
            trigger: `${card("Dated contacts")} .o_dashboard_designer_subtitle:contains('01/31/2000')`,
        },
        {
            content: "Clear the end date: from 1 January 2000 onwards",
            trigger: ".o_dashboard_designer_custom_range .o_dashboard_designer_date_to",
            run: "clear && press Enter",
        },
        {
            content: "Open on one side",
            trigger: `${card("Dated contacts")} .o_dashboard_designer_subtitle:contains('from')`,
        },
        {
            content: "All three again",
            trigger: `${card("Dated contacts")} .o_dashboard_designer_value:contains('3')`,
        },
        noEditControls,
        clickBar("By type", "Contact"),
        {
            content: "The list opens on the clicked bar's records only",
            trigger: ".o_list_view .o_data_row:contains('DDX Alpha')",
        },
        {
            content: "Gamma is a contact too; Beta is an invoice address and is not here",
            trigger:
                ".o_list_view:has(.o_data_row:contains('DDX Gamma')):not(:has(.o_data_row:contains('DDX Beta')))",
        },
        {
            content: "The breadcrumb names the widget and the segment",
            trigger: ".o_breadcrumb:contains('By type - Contact')",
        },
        {
            content: "Back to the dashboard",
            trigger: ".o_breadcrumb .o_back_button",
            run: "click",
        },
        {
            content: "The dashboard is back, period remembered",
            trigger: "select.o_dashboard_designer_period",
            run({ anchor }) {
                if (anchor.value !== "custom") {
                    throw new Error(`The period came back as ${anchor.value}`);
                }
            },
        },
        {
            content: "And its dates",
            trigger: ".o_dashboard_designer_custom_range .o_dashboard_designer_date_from:value('01/01/2000')",
        },
    ],
});

// ------------------------------------------------------------------- outsider

tours.add("dashboard_designer_b_outsider_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "My Dashboards opens the open dashboard, not the restricted one",
            trigger: ".o_dashboard_designer_name:contains('Fixture D2 Open')",
        },
        {
            content: "Open the switcher",
            trigger: ".o_dashboard_designer_switcher",
            run: "click",
        },
        {
            content: "D1 is not listed",
            trigger:
                ".o_dashboard_designer_switcher_menu:has(.o_dashboard_designer_switcher_item):not(:has(.o_dashboard_designer_switcher_item:contains('Fixture D1')))",
        },
    ],
});

// ---------------------------------------------------------------------- owner

/** A dashboard file whose one widget has a name that would be markup. */
const IMPORT_FILE = JSON.stringify({
    version: 2,
    dashboards: [
        {
            name: "Tour import",
            widgets: [
                { name: HOSTILE, kind: "tile", model: "res.partner" },
                { name: "Secrets", kind: "tile", model: "ir.config_parameter" },
            ],
        },
    ],
});

tours.add("dashboard_designer_b_owner_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "My Dashboards opens one of mine",
            trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
        ...switchTo("Fixture D2 Open"),
        // --- Add a widget, as a designer who cannot read ir.model -------------
        {
            content: "Add a widget",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_add_widget",
            run: "click",
        },
        {
            content: "Name it",
            trigger: ".modal .o_field_widget[name=name] input",
            run: "edit Tour tile",
        },
        {
            content: "Open the model picker",
            trigger: ".modal .o_field_widget[name=model_id] .o_select_menu_toggler",
            run: "click",
        },
        {
            content: "Narrow it to countries",
            trigger: ".modal .o_field_widget[name=model_id] input",
            run: "edit res.country",
        },
        {
            content: "Pick Country, offered by the server-side picker",
            trigger: ".o_select_menu_item:contains('(res.country)')",
            run: "click",
        },
        {
            content: "The preview counts the countries, as me",
            trigger: ".modal .o_dashboard_designer_widget_preview .o_dashboard_designer_subtitle:contains('Number of records')",
        },
        {
            content: "Measure a sum instead",
            trigger: ".modal .o_field_widget[name=measure] .o_select_menu_toggler",
            run: "click",
        },
        {
            content: "Sum",
            trigger: ".o_select_menu_item:contains('Sum')",
            run: "click",
        },
        {
            content: "Open the measure field picker",
            trigger: ".modal .o_field_widget[name=measure_field_id] .o_select_menu_toggler",
            run: "click",
        },
        {
            content: "Only numeric fields are offered; pick the calling code",
            trigger: ".o_select_menu_item:contains('(phone_code)')",
            run: "click",
        },
        {
            content: "The preview follows the measure",
            trigger: ".modal .o_dashboard_designer_widget_preview .o_dashboard_designer_subtitle:contains('Sum of')",
        },
        {
            content: "Save the widget",
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        {
            content: "It is on the dashboard",
            trigger: ".o_dashboard_designer_widget_title:contains('Tour tile')",
        },
        // --- Edit it from its card ----------------------------------------------
        {
            content: "Open the card's menu",
            trigger: `${card("Tour tile")} .o_dashboard_designer_widget_menu`,
            run: "click",
        },
        {
            content: "Edit",
            trigger: ".dropdown-menu .o_dashboard_designer_widget_edit",
            run: "click",
        },
        {
            content: "Rename it",
            trigger: ".modal .o_field_widget[name=name] input",
            run: "edit Tour tile renamed",
        },
        {
            content: "Save",
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        {
            content: "The card is renamed",
            trigger: ".o_dashboard_designer_widget_title:contains('Tour tile renamed')",
        },
        // --- The icon dropdown ------------------------------------------------
        {
            content: "Open the card's menu again",
            trigger: `${card("Tour tile renamed")} .o_dashboard_designer_widget_menu`,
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
            content: "Open the icon dropdown",
            trigger: ".modal .o_field_widget[name=icon] .o_dashboard_designer_icon_toggle",
            run: "click",
        },
        {
            content: "Pick the globe",
            trigger: ".o_dashboard_designer_icon_menu .o_dashboard_designer_icon_choice:has(.fa-globe)",
            run: "click",
        },
        {
            content: "The icon field holds the name",
            trigger: ".modal .o_field_widget[name=icon] input:value('fa-globe')",
        },
        {
            content: "Save",
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        {
            content: "The card shows the icon",
            trigger: `${card("Tour tile renamed")} .o_dashboard_designer_widget_head i.fa-globe`,
        },
        // --- Arrange, Discard ------------------------------------------------------
        {
            content: "Arrange",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_arrange",
            run: "click",
        },
        {
            content: "Arranging",
            trigger: ".o_dashboard_designer_arranging",
        },
        {
            // Free placement: Compact blocks (on by default since 1.1.7) would
            // float the widget straight back up.
            content: "Compact blocks off",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_layout_compact.o_kx_on",
            run: "click",
        },
        {
            content: "Compact blocks is off",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_layout_compact:not(.o_kx_on)",
        },
        dragDown("Contacts", 20),
        {
            content: "Contacts moved down",
            trigger: `${card("Contacts")}[style*='grid-row: 21 ']`,
        },
        {
            content: "Discard",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_layout_discard",
            run: "click",
        },
        {
            content: "Contacts is back where it was",
            trigger: `${card("Contacts")}[style*='grid-row: 1 ']`,
        },
        // --- Arrange, Save, reload ------------------------------------------------
        {
            content: "Arrange again",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_arrange",
            run: "click",
        },
        {
            // Free placement: Compact blocks (on by default since 1.1.7) would
            // float the widget straight back up.
            content: "Compact blocks off",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_layout_compact.o_kx_on",
            run: "click",
        },
        {
            content: "Compact blocks is off",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_layout_compact:not(.o_kx_on)",
        },
        dragDown("Contacts", 20),
        {
            content: "Moved",
            trigger: `${card("Contacts")}[style*='grid-row: 21 ']`,
        },
        {
            content: "Try to leave with the layout unsaved",
            trigger: ".o_menu_sections .o_nav_entry:contains('My Dashboards'), .o_kx_sidenav_items .o_kx_sidenav_item:contains('My Dashboards')",
            run: "click",
        },
        {
            content: "Asked first",
            trigger: ".modal:contains('Unsaved layout')",
        },
        {
            content: "Stay",
            trigger: ".modal .modal-footer button:contains('Stay')",
            run: "click",
        },
        {
            content: "Still arranging, the move still there",
            trigger: `.o_dashboard_designer_arranging ~ .o_dashboard_designer_grid ${card("Contacts")}[style*='grid-row: 21 ']`,
        },
        {
            content: "Save the layout",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_layout_save",
            run: "click",
        },
        {
            content: "Saved",
            trigger: ".o_notification:contains('Layout saved')",
        },
        {
            content: "Out of arranging",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_arrange",
        },
        {
            content: "Reload the page",
            trigger: ".o_dashboard_designer_name:contains('Fixture D2 Open')",
            run() {
                window.location.reload();
            },
            expectUnloadPage: true,
        },
        {
            content: "After the reload, the last dashboard used opens",
            trigger: ".o_dashboard_designer_name:contains('Fixture D2 Open')",
        },
        {
            content: "And Contacts is where it was saved",
            trigger: `${card("Contacts")}[style*='grid-row: 21 ']`,
        },
        // --- Import ------------------------------------------------------------------
        ...openConfiguration("Import"),
        {
            content: "Choose the file",
            trigger: ".modal .o_field_widget[name=file]",
            async run({ anchor }) {
                const input = anchor.querySelector("input[type=file]");
                const transfer = new DataTransfer();
                transfer.items.add(
                    new File([IMPORT_FILE], "tour.dashboard.json", {
                        type: "application/json",
                    })
                );
                input.files = transfer.files;
                input.dispatchEvent(new Event("change", { bubbles: true }));
            },
        },
        {
            content: "The file is loaded",
            trigger: ".modal .o_field_widget[name=file] .o_clear_file_button",
        },
        {
            content: "Preview",
            trigger: ".modal button[name=action_preview]",
            run: "click",
        },
        {
            content: "The preview lists the dashboard and the skipped widget",
            trigger: ".modal .o_field_widget[name=preview]:contains('Skipped: Secrets')",
        },
        {
            content: "A widget name that looks like markup is shown as text",
            trigger: ".modal .o_field_widget[name=preview]",
            run({ anchor }) {
                if (anchor.querySelector("img")) {
                    throw new Error("The preview drew markup from the file");
                }
                if (!anchor.textContent.includes("Tour import: 1 widgets")) {
                    throw new Error(`Unexpected preview: ${anchor.textContent}`);
                }
            },
        },
        {
            content: "Import",
            trigger: ".modal button[name=action_import]",
            run: "click",
        },
        {
            content: "Imported",
            trigger: ".modal .o_field_widget[name=preview]:contains('Created')",
        },
        {
            content: "Open it",
            trigger: ".modal button[name=action_open_dashboards]",
            run: "click",
        },
        {
            content: "The imported dashboard opens",
            trigger: ".o_dashboard_designer_name:contains('Tour import')",
        },
        {
            content: "Its widget's name is text on the card",
            trigger: ".o_dashboard_designer_widget_title:contains('onerror')",
            run({ anchor }) {
                if (anchor.querySelector("img")) {
                    throw new Error("The card drew markup from the file");
                }
            },
        },
    ],
});

// --------------------------------------------------------------------- editor

tours.add("dashboard_designer_b_editor_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "My Dashboards opens D1, which I edit",
            trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
        {
            content: "Open the Contacts card's menu",
            trigger: `${card("Contacts")} .o_dashboard_designer_widget_menu`,
            run: "click",
        },
        {
            content: "Edit",
            trigger: ".dropdown-menu .o_dashboard_designer_widget_edit",
            run: "click",
        },
        {
            content: "The model is shown, read-only to nobody but readable as a name",
            trigger: ".modal .o_field_widget[name=model_id] input",
        },
        {
            content: "Rename it",
            trigger: ".modal .o_field_widget[name=name] input",
            run: "edit Contacts edited",
        },
        {
            content: "Save",
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        {
            content: "Renamed on the card",
            trigger: ".o_dashboard_designer_widget_title:contains('Contacts edited')",
        },
        {
            content: "Open the dashboard options",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_configure",
            run: "click",
        },
        {
            content: "Settings and export are offered, Delete is not: editors archive",
            trigger:
                ".dropdown-menu:has(.o_dashboard_designer_settings):has(.o_dashboard_designer_export_definition):not(:has(.o_dashboard_designer_delete_dashboard))",
        },
        {
            content: "Settings",
            trigger: ".dropdown-menu .o_dashboard_designer_settings",
            run: "click",
        },
        {
            content: "The dashboard's form opens in a dialog",
            trigger: ".modal .o_field_widget[name=name] input:value('Fixture D1 Restricted')",
        },
        {
            content: "Close it",
            trigger: ".modal .o_form_button_cancel",
            run: "click",
        },
        {
            content: "Back on the dashboard",
            trigger: "body:not(:has(.modal)) .o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
    ],
});

// ---------------------------------------------------------------------- admin

tours.add("dashboard_designer_b_admin_tour", {
    steps: () => [
        {
            content: "D1's form is open",
            trigger: ".o_field_widget[name=name] input:value('Fixture D1 Restricted')",
        },
        {
            content: "Open the Sharing page",
            trigger: ".o_notebook .nav-link:contains('Sharing')",
            run: "click",
        },
        {
            content: "The editor who lost the Designer role is struck through, not removed",
            trigger: ".o_field_widget[name=editor_ids] .o_tag[data-color='99']:contains('Dd Lapsed')",
        },
        {
            content: "The page says why",
            trigger: ".o_dashboard_designer_lapsed_note:contains('no longer')",
        },
        {
            // [changed in 1.1.0 menu fix] Was: a warning that the owner and
            // editors would not see the menu. The menu reaches them now.
            content: "No menu warning: the owner and editors see the menu too",
            trigger: ".o_notebook:has(.o_dashboard_designer_lapsed_note):not(:has(.o_dashboard_designer_menu_warning))",
        },
    ],
});

// ---------------------------------------------------------------------- phone

tours.add("dashboard_designer_b_phone_tour", {
    steps: () => [
        {
            content: "The dashboard opens",
            trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
        {
            content: "One column on a phone",
            trigger: ".o_dashboard_designer_grid.o_dashboard_designer_phone",
        },
        {
            content: "In reading order: the first card is the top-left one",
            trigger: ".o_dashboard_designer_phone > .o_dashboard_designer_widget:first-child .o_dashboard_designer_widget_title:contains('Contacts')",
        },
        {
            content: "No arranging on a phone, even for the owner",
            trigger: ".o_dashboard_designer_bar:not(:has(.o_dashboard_designer_arrange))",
        },
        {
            content: "The period picker works",
            trigger: "select.o_dashboard_designer_period",
            run: "select this_year",
        },
        {
            content: "The dated tile follows it",
            trigger: `${card("Dated contacts")} .o_dashboard_designer_subtitle:contains('This Year')`,
        },
    ],
});
