import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

/**
 * 1.1.0 step D3 - what step D2's screenshots found:
 *
 * - a drill-down level is drawn as the kind configured for it (a bar chart by
 *   year drills into a line by month, then a pie by day), and going back up
 *   draws the parent's kind again (D2-1);
 * - a scatter chart draws one point per group, on axes, with a tooltip (D2-2);
 * - the widget form asks for an Interval only when grouping by a date (O-2).
 *
 * Run AS the reader (by group) and AS the owning designer, Community and
 * Enterprise: wait for the app name in .o_menu_brand, no home-menu selectors.
 */

const tours = registry.category("web_tour.tours");
const card = (title) => `.o_dashboard_designer_widget:has(.o_dashboard_designer_widget_title:contains('${title}'))`;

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
    {
        content: "D1 opens",
        trigger: ".o_dashboard_designer_name:contains('Fixture D1 Restricted')",
    },
];

/** The chart on a card is drawn as `type`, with `count` segments placed. */
const drawnAs = (title, type, count) => ({
    content: `${title} is drawn as ${type} with ${count} segments`,
    trigger: `${card(title)} canvas`,
    run({ anchor }) {
        // eslint-disable-next-line no-undef
        const chart = Chart.getChart(anchor);
        if (!chart) {
            throw new Error(`${title}: no chart on the canvas`);
        }
        if (chart.config.type !== type) {
            throw new Error(`${title} is drawn as ${chart.config.type}, not ${type}`);
        }
        const placed = chart
            .getDatasetMeta(0)
            .data.filter((item) => !item.skip && Number.isFinite(item.x) && Number.isFinite(item.y));
        if (placed.length !== count) {
            throw new Error(`${title} places ${placed.length} segments, not ${count}`);
        }
    },
});

/**
 * Wait until a chart element has stopped moving. A chart rebuilt for another
 * kind animates its points into place (a quarter of a second); a pointer event
 * is hit-tested against where a point *is*, so clicking before it arrives
 * misses a line's small points.
 */
async function settled(element) {
    for (let tries = 0; tries < 40; tries++) {
        const moving = Object.values(element.$animations || {}).some((item) => item.active());
        if (!moving) {
            return;
        }
        await new Promise((resolve) => setTimeout(resolve, 50));
    }
    throw new Error("The chart never stopped animating");
}

/** Click one bar, point or slice of a card's chart, by its position. */
const clickSegment = (title, index) => ({
    content: `Click segment ${index} of ${title}`,
    trigger: `${card(title)} canvas`,
    async run({ anchor }) {
        // eslint-disable-next-line no-undef
        const chart = Chart.getChart(anchor);
        const element = chart.getDatasetMeta(0).data[index];
        if (!element) {
            throw new Error(`${title} has no segment ${index}`);
        }
        await settled(element);
        let x, y;
        if (chart.config.type === "bar") {
            const horizontal = chart.options.indexAxis === "y";
            x = horizontal ? (element.x + element.base) / 2 : element.x;
            y = horizontal ? element.y : (element.y + element.base) / 2;
        } else {
            ({ x, y } = element.getCenterPoint());
        }
        const box = anchor.getBoundingClientRect();
        const options = {
            bubbles: true,
            cancelable: true,
            clientX: box.left + x,
            clientY: box.top + y,
        };
        anchor.dispatchEvent(new MouseEvent("mousemove", options));
        anchor.dispatchEvent(new MouseEvent("click", options));
    },
});

tours.add("dashboard_designer_d3_chart_kinds_tour", {
    steps: () => [
        ...openDashboardsApp(),
        // --- D2-1: each drill level in its own kind ----------------------
        drawnAs("Amounts by year", "bar", 2),
        clickSegment("Amounts by year", 1),
        {
            content: "Drilled into 2026",
            trigger: `${card("Amounts by year")} .o_dashboard_designer_drill_current:contains('2026')`,
        },
        drawnAs("Amounts by year", "line", 2),
        clickSegment("Amounts by year", 0),
        {
            content: "Drilled into March 2026",
            trigger: `${card("Amounts by year")} .o_dashboard_designer_drill_up[data-level='1']`,
        },
        drawnAs("Amounts by year", "pie", 2),
        {
            content: "Back up to the months",
            trigger: `${card("Amounts by year")} .o_dashboard_designer_drill_up[data-level='1']`,
            run: "click",
        },
        {
            content: "The month level again",
            trigger: `${card("Amounts by year")} .o_dashboard_designer_drill_crumbs:not(:has(.o_dashboard_designer_drill_up[data-level='1']))`,
        },
        drawnAs("Amounts by year", "line", 2),
        {
            content: "Back up to All",
            trigger: `${card("Amounts by year")} .o_dashboard_designer_drill_up[data-level='0']`,
            run: "click",
        },
        {
            content: "No breadcrumb at the top level",
            trigger: `${card("Amounts by year")}:not(:has(.o_dashboard_designer_drill_crumbs))`,
        },
        drawnAs("Amounts by year", "bar", 2),
        // --- D2-2: a scatter chart has points ----------------------------
        drawnAs("Amounts scatter", "scatter", 4),
        {
            content: "The scatter chart's groups are on its horizontal axis",
            trigger: `${card("Amounts scatter")} canvas`,
            run({ anchor }) {
                // eslint-disable-next-line no-undef
                const chart = Chart.getChart(anchor);
                const labels = chart.scales.x.getLabels();
                if (chart.scales.x.type !== "category" || labels.length !== 4) {
                    throw new Error(`Scatter x axis: ${chart.scales.x.type} ${labels}`);
                }
            },
        },
        {
            content: "Hovering a point shows its group and figure",
            trigger: `${card("Amounts scatter")} canvas`,
            async run({ anchor }) {
                // eslint-disable-next-line no-undef
                const chart = Chart.getChart(anchor);
                const index = chart.data.labels.indexOf("DK Beta");
                const point = chart.getDatasetMeta(0).data[index];
                await settled(point);
                const box = anchor.getBoundingClientRect();
                anchor.dispatchEvent(
                    new MouseEvent("mousemove", {
                        bubbles: true,
                        cancelable: true,
                        clientX: box.left + point.x,
                        clientY: box.top + point.y,
                    })
                );
                // Chart.js handles pointer moves on the next animation frame.
                await new Promise((resolve) =>
                    requestAnimationFrame(() => requestAnimationFrame(resolve))
                );
                const tooltip = chart.tooltip;
                const line = tooltip.body?.[0]?.lines?.[0] || "";
                if (!tooltip.getActiveElements().length || tooltip.title?.[0] !== "DK Beta"
                        || !line.includes("250")) {
                    throw new Error(`Tooltip: ${tooltip.title} / ${line}`);
                }
            },
        },
    ],
});

const editWidget = (title) => [
    {
        content: `Open the ${title} card's menu`,
        trigger: `${card(title)} .o_dashboard_designer_widget_menu`,
        run: "click",
    },
    {
        content: "Edit",
        trigger: ".dropdown-menu .o_dashboard_designer_widget_edit",
        run: "click",
    },
    {
        content: "The widget form is open",
        trigger: `.modal .o_field_widget[name=name] input:value(${title})`,
    },
];

tours.add("dashboard_designer_d3_interval_tour", {
    steps: () => [
        ...openDashboardsApp(),
        // --- O-2: Interval only for a date group-by ----------------------
        ...editWidget("Amounts by year"),
        {
            content: "Grouped by a date: the Interval is asked",
            trigger: ".modal .o_field_widget[name=group_interval]",
        },
        {
            content: "Close without saving",
            trigger: ".modal .o_form_button_cancel",
            run: "click",
        },
        {
            content: "The form is closed",
            trigger: "body:not(:has(.modal))",
        },
        ...editWidget("Amounts scatter"),
        {
            content: "Grouped by a name: no Interval",
            trigger: ".modal:has(.o_field_widget[name=group_field_id]):not(:has(.o_field_widget[name=group_interval]))",
        },
        {
            content: "Group by the day instead",
            trigger: ".modal .o_field_widget[name=group_field_id] input",
            run: "click",
        },
        {
            content: "Narrow the picker",
            trigger: ".modal .o_field_widget[name=group_field_id] input",
            run: "edit (x_day)",
        },
        {
            content: "Day",
            trigger: ".o_select_menu_item:contains('(x_day)')",
            run: "click",
        },
        {
            content: "Now the Interval is asked",
            trigger: ".modal .o_field_widget[name=group_interval]",
        },
        {
            content: "Close without saving",
            trigger: ".modal .o_form_button_cancel",
            run: "click",
        },
        {
            content: "The form is closed",
            trigger: "body:not(:has(.modal))",
        },
    ],
});
