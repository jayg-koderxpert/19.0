import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

/**
 * 1.1.0 menu fix: a published dashboard's menu is shown to exactly the people
 * who may open it. Each tour runs AS its user, Community and Enterprise: wait
 * for the app name in .o_menu_brand before reading the navbar, never rely on
 * the Enterprise home menu.
 */

const tours = registry.category("web_tour.tours");

const openDashboardsApp = () => [
    {
        content: "The first screen has loaded (the apps menu may be the dashboard's own)",
        trigger: ".o_action_manager :is(.o_action, .o-mail-Discuss)",
    },
    stepUtils.showAppsMenuItem(),
    {
        content: "Open the Business Dashboards app",
        trigger: '.o_app[data-menu-xmlid="kx_dashboard_designer.menu_dashboard_root"]',
        run: "click",
    },
    {
        content: "Business Dashboards has loaded",
        trigger: ".o_main_navbar .o_menu_brand:contains('Business Dashboards'), .o_kx_sidenav_brand:contains('Business Dashboards')",
    },
    {
        content: "My Dashboards is in the navbar",
        trigger: ".o_menu_sections .o_nav_entry:contains('My Dashboards'), .o_kx_sidenav_items .o_kx_sidenav_item:contains('My Dashboards')",
    },
];

tours.add("dashboard_designer_menu_named_reader_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "D1 is shared with me by name: its menu is in the navbar",
            trigger: ".o_menu_sections .o_nav_entry:contains('Fixture D1 Restricted'), .o_kx_sidenav_items .o_kx_sidenav_item:contains('Fixture D1 Restricted')",
            run: "click",
        },
        {
            content: "And it opens the dashboard",
            trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
    ],
});

tours.add("dashboard_designer_menu_outsider_tour", {
    steps: () => [
        ...openDashboardsApp(),
        {
            content: "D1 is not shared with me: no menu entry for it",
            trigger: ".o_kx_sidenav_items:not(:has(.o_kx_sidenav_item:contains('Fixture D1 Restricted')))",
        },
    ],
});

tours.add("dashboard_designer_menu_user_form_tour", {
    steps: () => [
        {
            content: "The owner's user form is open",
            trigger: ".o_form_view .o_field_widget[name=login] input:value('dd_designer_owner')",
        },
        {
            content: "Access Rights lists the privileges",
            trigger: ".o_field_res_user_group_ids:contains('Business Dashboards')",
        },
        {
            content: "The dashboard's menu group is not among them",
            trigger: ".o_field_res_user_group_ids:not(:contains('Dashboard menu'))",
        },
    ],
});
