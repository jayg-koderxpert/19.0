import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

/**
 * 1.1.0 step D1: a reader in Kolkata who reads German sees a list widget's
 * date-and-time cells in their own zone and their language's date format,
 * never the UTC text the database stores. Run AS that reader, Community and
 * Enterprise: wait for the app name in .o_menu_brand, no home-menu selectors.
 */

const tours = registry.category("web_tour.tours");
const card = (title) => `.o_dashboard_designer_widget:has(.o_dashboard_designer_widget_title:contains('${title}'))`;

tours.add("dashboard_designer_d_dates_tour", {
    steps: () => [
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
        {
            content: "D1 opens",
            trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
        },
        {
            content: "Created at 20:41 UTC reads 02:11 the next day in Kolkata, German format",
            trigger: `${card("Dated contacts")} tr:has(td:contains('DDT One')) td:contains('22.10.2026 02:11')`,
        },
        {
            content: "A date without a time does not move",
            trigger: `${card("Dated contacts")} tr:has(td:contains('DDT One')) td:contains('05.10.2026')`,
        },
        {
            content: "The stored UTC text is nowhere on the card",
            trigger: `${card("Dated contacts")}:not(:has(td:contains('2026-10-21'))):not(:has(td:contains('20:41')))`,
        },
        {
            content: "The hour chart groups by the Kolkata hour",
            trigger: `${card("Created by hour")} canvas`,
            run({ anchor }) {
                // eslint-disable-next-line no-undef
                const labels = Chart.getChart(anchor)?.data.labels || [];
                if (!labels.includes("22.10.2026 02:00")) {
                    throw new Error(`Created by hour shows ${labels}`);
                }
            },
        },
    ],
});
