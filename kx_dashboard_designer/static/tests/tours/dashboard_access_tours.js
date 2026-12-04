import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

/**
 * Tours for the 1.1.0 access model, one per role. Each runs AS that user, so
 * what the screen offers is what the server allows that user - and nothing
 * more is drawn than the server would accept.
 *
 * Community and Enterprise both: wait for the app name in .o_menu_brand
 * before touching menus, never rely on the Enterprise home menu.
 */

const tours = registry.category("web_tour.tours");

/**
 * Open an app. On Community the apps are behind the navbar's apps button; on
 * Enterprise they are on the home menu, which is already showing at /odoo and
 * must be toggled open from inside another app (``fromApp``).
 */
const openApp = (label, xmlid, fromApp = false) => [
    ...(fromApp ? stepUtils.toggleHomeMenu() : []),
    {
        content: "The first screen has loaded (the apps menu may be the dashboard's own)",
        trigger: ".o_action_manager :is(.o_action, .o-mail-Discuss)",
    },
    stepUtils.showAppsMenuItem(),
    {
        content: `Open the ${label} app`,
        trigger: xmlid
            ? `.o_app[data-menu-xmlid="${xmlid}"]`
            : `.o_app:contains("${label}")`,
        run: "click",
    },
    {
        content: `${label} has loaded`,
        trigger: `.o_main_navbar .o_menu_brand:contains("${label}"), .o_kx_sidenav_brand:contains("${label}")`,
    },
];

const openDashboardsApp = (fromApp = false) =>
    openApp("Business Dashboards", "kx_dashboard_designer.menu_dashboard_root", fromApp);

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

const noEditControls = {
    content: "A reader gets no Arrange, Configure or Export-definition control",
    trigger:
        ".o_dashboard_designer_bar:not(:has(.o_dashboard_designer_arrange)):not(:has(.o_dashboard_designer_configure)):not(:has(.o_dashboard_designer_export_definition))",
};

tours.add("dashboard_designer_reader_tour", {
    url: "/odoo",
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "The restricted dashboard is in this reader's menu",
            trigger: ".o_menu_sections .o_nav_entry:contains('Fixture D1 Restricted'), .o_kx_sidenav_items .o_kx_sidenav_item:contains('Fixture D1 Restricted')",
            run: "click",
        },
        {
            content: "D1 opened",
            trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
        {
            content: "The tile reads three contacts, as this reader",
            trigger: ".o_dashboard_designer_widget:contains('Contacts') .o_dashboard_designer_value:contains('3')",
        },
        noEditControls,
        {
            content: "Data exports stay available to readers",
            trigger: ".o_dashboard_designer_widget:contains('Contacts') .o_dashboard_designer_widget_tools .fa-file-text-o",
        },
        {
            content: "A reader's Configuration holds Alerts and Scheduled Reports",
            trigger: ".o_kx_sidenav_items .o_kx_sidenav_item:contains('Configuration')",
            run: "click",
        },
        {
            content: "Their own alerts and reports, and none of the designer's entries",
            trigger:
                ".dropdown-menu:has(.dropdown-item:contains('Alerts')):has(.dropdown-item:contains('Scheduled Reports'))" +
                ":not(:has(.dropdown-item:contains('Widgets'))):not(:has(.dropdown-item:contains('Import')))" +
                ":not(:has(.dropdown-item:contains('Model Policy')))",
        },
    ],
});

tours.add("dashboard_designer_outsider_tour", {
    steps: () => [
        {
            content: "Opening D1 directly says it is not shared, and shows nothing",
            trigger: ".o_dashboard_designer_error:contains('not shared with you')",
        },
        {
            content: "No widget was drawn",
            trigger: ".o_dashboard_designer:not(:has(.o_dashboard_designer_widget))",
        },
    ],
});

tours.add("dashboard_designer_owner_tour", {
    url: "/odoo",
    steps: () => [
        ...openDashboardsApp(),
        ...openConfiguration("Dashboards"),
        {
            content: "New dashboard",
            trigger: ".o_control_panel_main_buttons .o_list_button_add",
            run: "click",
        },
        {
            content: "Name it",
            trigger: ".o_field_widget[name=name] input",
            run: "edit Tour Dashboard",
        },
        {
            content: "Open the Sharing page",
            trigger: ".o_notebook .nav-link:contains('Sharing')",
            run: "click",
        },
        {
            content: "I am its owner, and may change the owner",
            trigger: ".o_field_widget[name=user_id]:not(.o_readonly_modifier) input:value('Dd Designer Owner')",
        },
        {
            content: "Share it with a person",
            trigger: ".o_field_widget[name=audience_user_ids] input",
            run: "edit Dd Reader User",
        },
        {
            content: "Pick Dd Reader User",
            trigger: ".o-autocomplete--dropdown-menu .dropdown-item:contains('Dd Reader User')",
            run: "click",
        },
        {
            content: "Share it with a group",
            trigger: ".o_field_widget[name=group_ids] input",
            run: "edit DD Sales",
        },
        {
            content: "Pick DD Sales",
            trigger: ".o-autocomplete--dropdown-menu .dropdown-item:contains('DD Sales')",
            run: "click",
        },
        {
            content: "Not in a menu yet",
            trigger: ".o_field_widget[name=menu_published] input:not(:checked)",
        },
        {
            content: "Save",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "Saved",
            trigger: ".o_form_saved",
        },
        {
            content: "Show it in the menu (the page reloads, menus included)",
            trigger: ".o_statusbar_buttons button[name=action_publish_menu]",
            run: "click",
            expectUnloadPage: true,
        },
        {
            content: "After the reload, the dashboard has its own menu entry",
            trigger: ".o_menu_sections .o_nav_entry:contains('Tour Dashboard'), .o_kx_sidenav_items .o_kx_sidenav_item:contains('Tour Dashboard')",
            run: "click",
        },
        {
            content: "And it opens, with the owner's controls",
            trigger: ".o_dashboard_designer_name:contains('Tour Dashboard')",
        },
        {
            content: "The owner may arrange it",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_arrange",
        },
    ],
});

tours.add("dashboard_designer_editor_tour", {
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
            content: "An editor cannot change the owner",
            trigger: ".o_field_widget[name=user_id].o_readonly_modifier",
        },
        {
            content: "Nor the editors",
            trigger: ".o_field_widget[name=editor_ids].o_readonly_modifier",
        },
        {
            content: "But may change the description",
            trigger: ".o_field_widget[name=note] textarea",
            run: "edit Edited by the editor",
        },
        {
            content: "Save",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "Saved",
            trigger: ".o_form_saved",
        },
        {
            content: "Open the dashboard",
            trigger: ".o_statusbar_buttons button[name=action_open]",
            run: "click",
        },
        {
            content: "D1 opened",
            trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
        {
            content: "The editor may arrange it",
            trigger: ".o_dashboard_designer_bar .o_dashboard_designer_arrange",
        },
    ],
});

tours.add("dashboard_designer_designer_other_tour", {
    url: "/odoo",
    steps: () => [
        ...openDashboardsApp(),
        ...openConfiguration("Dashboards"),
        {
            content: "The open dashboard is listed",
            trigger: ".o_data_row:contains('Fixture D2 Open')",
        },
        {
            content: "The restricted one is not",
            trigger: ".o_list_table:not(:has(.o_data_row:contains('Fixture D1 Restricted')))",
        },
        {
            content: "Open D2's form",
            trigger: ".o_data_row:contains('Fixture D2 Open') td[name=name]",
            run: "click",
        },
        {
            content: "Open the dashboard",
            trigger: ".o_statusbar_buttons button[name=action_open]",
            run: "click",
        },
        {
            content: "D2 opened",
            trigger: ".o_dashboard_designer_name:contains('Fixture D2 Open')",
        },
        {
            content: "Somebody else's dashboard is read-only for this designer",
            trigger:
                ".o_dashboard_designer_bar:not(:has(.o_dashboard_designer_arrange)):not(:has(.o_dashboard_designer_configure)):not(:has(.o_dashboard_designer_export_definition))",
        },
    ],
});

tours.add("dashboard_designer_admin_tour", {
    url: "/odoo",
    steps: () => [
        ...openDashboardsApp(),
        ...openConfiguration("Dashboards"),
        {
            content: "An administrator sees the restricted dashboard too",
            trigger: ".o_data_row:contains('Fixture D1 Restricted')",
        },
        {
            content: "Open D2",
            trigger: ".o_data_row:contains('Fixture D2 Open') td[name=name]",
            run: "click",
        },
        {
            content: "Open the Sharing page",
            trigger: ".o_notebook .nav-link:contains('Sharing')",
            run: "click",
        },
        {
            content: "An administrator may change the owner",
            trigger: ".o_field_widget[name=user_id]:not(.o_readonly_modifier) input",
        },
        {
            content: "Choose another app's top menu as the parent",
            trigger: ".o_field_widget[name=parent_menu_id] input",
            run: "edit DD Reports",
        },
        {
            content: "DD Reports is offered",
            trigger: ".o-autocomplete--dropdown-menu .dropdown-item:contains('DD Reports')",
            run: "click",
        },
        {
            content: "Save",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "Saved",
            trigger: ".o_form_saved",
        },
        {
            // [changed in 1.1.0 menu fix] D2 is open to everyone in company A
            // and the fixture has a company B user, who would see the menu but
            // cannot open D2: the page says so, and publishing asks first.
            content: "The page warns of users outside the dashboard's company",
            trigger: ".o_dashboard_designer_menu_warning:contains('see the menu but cannot open')",
        },
        {
            content: "Show it in the menu",
            trigger: ".o_statusbar_buttons button[name=action_publish_menu]",
            run: "click",
        },
        {
            content: "Confirm (the page reloads, menus included)",
            trigger: ".modal:contains('will see its menu but cannot open it') .modal-footer .btn-primary",
            run: "click",
            expectUnloadPage: true,
        },
        {
            content: "Published",
            trigger: ".o_statusbar_buttons button[name=action_unpublish_menu]",
        },
        ...openApp("DD Reports", null, true),
        {
            content: "D2 is in the other app's menu",
            trigger: ".o_menu_sections .o_nav_entry:contains('Fixture D2 Open'), .o_kx_sidenav_items .o_kx_sidenav_item:contains('Fixture D2 Open')",
            run: "click",
        },
        {
            content: "And opens",
            trigger: ".o_dashboard_designer_name:contains('Fixture D2 Open')",
        },
        ...openDashboardsApp(true),
        ...openConfiguration("Model Policy"),
        {
            content: "Add an exception",
            trigger: ".o_list_button_add",
            run: "click",
        },
        {
            content: "Open the model list",
            trigger: ".o_data_row .o_field_widget[name=model_name] .o_select_menu_toggler",
            run: "click",
        },
        {
            content: "Search for the system parameters",
            trigger: ".o_select_menu_input",
            run: "edit ir.config_parameter",
        },
        {
            content: "Pick it",
            trigger: ".o_select_menu_item:contains('ir.config_parameter')",
            run: "click",
        },
        {
            content: "Say why",
            trigger: ".o_data_row .o_field_widget[name=note] input",
            run: "edit Tour exception",
        },
        {
            content: "Save the line",
            trigger: ".o_list_button_save",
            run: "click",
        },
        {
            content: "The exception is saved",
            trigger: ".o_data_row:not(.o_selected_row):contains('Tour exception')",
        },
    ],
});
