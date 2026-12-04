import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { describe, expect, test } from "@odoo/hoot";
import { hover, queryOne } from "@odoo/hoot-dom";
import { animationFrame } from "@odoo/hoot-mock";
import { Component, useState, xml } from "@odoo/owl";
import { mountWithCleanup } from "@web/../tests/web_test_helpers";
import { setupChartJsForTests } from "@web/../tests/views/graph/graph_test_helpers";
import { WidgetCard } from "@kx_dashboard_designer/dashboard/widget_card";

/**
 * Charts actually drawn by Chart.js (the one Odoo ships), for what only the
 * canvas shows: the chart type of each drill-down level (D2-1) and points on
 * a scatter chart (D2-2).
 */
describe.current.tags("desktop");
// Business Dashboards depends on mail (alerts, scheduled reports, 1.1.15):
// its services start with every mounted component and need its models.
defineMailModels();
setupChartJsForTests();

function chart(values = {}) {
    return {
        id: 5,
        name: "Revenue over time",
        kind: "bar",
        colour: "indigo",
        icon: "",
        column: 0,
        row: 0,
        width: 6,
        height: 7,
        click_through: true,
        model: "sale.order",
        subtitle: "Sum of Total",
        error: false,
        decimals: null,
        currency: false,
        legend: "auto",
        measure: "sum",
        key_interval: false,
        labels: ["2025", "2026"],
        keys: ["2025-01-01", "2026-01-01"],
        series: [{ label: "Revenue over time", data: [1200, 3400] }],
        empty: false,
        ...values,
    };
}

/** A dashboard in miniature: it hands the card new figures, as a drill does. */
class Host extends Component {
    static template = xml`
        <div style="width: 640px; height: 420px;">
            <WidgetCard widget="state.widget" editing="false" onOpen="noop"
                        onExport="noop" onDragStart="noop" onResizeStart="noop"
                        onDrill="noop" onDrillUp="noop"/>
        </div>`;
    static components = { WidgetCard };
    static props = ["*"];

    setup() {
        this.state = useState({ widget: this.props.widget });
        this.noop = () => {};
    }
}

function drawn() {
    // eslint-disable-next-line no-undef
    return Chart.getChart(queryOne(".o_dashboard_designer_chart canvas"));
}

/** Points Chart.js placed on the canvas, not skipped for want of a position. */
function placedPoints(instance, datasetIndex = 0) {
    return instance
        .getDatasetMeta(datasetIndex)
        .data.filter((point) => !point.skip && Number.isFinite(point.x) && Number.isFinite(point.y));
}

describe("kx_dashboard_designer charts drawn", () => {
    test("kx_dashboard_designer: a dot column chart keeps its bars as hit areas and draws dots", async () => {
        await mountWithCleanup(Host, { props: { widget: chart({ kind: "dot_column" }) } });
        const instance = drawn();
        const dataset = instance.data.datasets[0];
        expect(dataset.backgroundColor).toBe("rgba(0, 0, 0, 0)");
        expect(Boolean(dataset.kxDots)).toBe(true);
        expect(instance.options.scales.y.display).toBe(false);
    });

    test("kx_dashboard_designer: a range chart draws capsules from lowest to highest", async () => {
        await mountWithCleanup(Host, {
            props: {
                widget: chart({
                    kind: "range",
                    reference: 2000,
                    series: [{ label: "Total", data: [1500, 2500], low: [1000, 2000], high: [2000, 3400] }],
                }),
            },
        });
        const instance = drawn();
        expect(instance.data.datasets[0].data).toEqual([[1000, 2000], [2000, 3400]]);
        expect(instance.data.datasets[0].kxAverage).toEqual([1500, 2500]);
        expect(instance.options.plugins.kxExtras.reference).toBe(2000);
    });

    test("kx_dashboard_designer: a combo chart draws its line on an axis of its own", async () => {
        await mountWithCleanup(Host, {
            props: {
                widget: chart({
                    kind: "combo",
                    series: [
                        { label: "Sum of Total", data: [1200, 3400], type: "bar" },
                        { label: "Number of records", data: [3, 7], type: "line", axis: "line" },
                    ],
                }),
            },
        });
        const instance = drawn();
        expect(instance.data.datasets.map((dataset) => dataset.type || "bar")).toEqual(["bar", "line"]);
        expect(instance.data.datasets[1].yAxisID).toBe("y1");
        expect(instance.options.scales.y1.position).toBe("right");
    });

    test("kx_dashboard_designer: % of total reads in percent", async () => {
        await mountWithCleanup(Host, {
            props: { widget: chart({ measure: "sum", show_as: "percent", series: [{ label: "S", data: [25, 75] }] }) },
        });
        expect(String(drawn().options.scales.y.ticks.callback(25))).toInclude("%");
    });

    test("kx_dashboard_designer: a stacked column chart stacks its series in one column per group", async () => {
        await mountWithCleanup(Host, {
            props: {
                widget: chart({
                    kind: "stacked_bar",
                    labels: ["Elbufer", "Zeeland"],
                    keys: [1, 2],
                    series_keys: ["sale", "cancel"],
                    series: [
                        { label: "Sales Order", data: [20, 12] },
                        { label: "Cancelled", data: [3, 1] },
                    ],
                }),
            },
        });
        const instance = drawn();
        expect(instance.config.type).toBe("bar");
        expect(instance.options.indexAxis).toBe("x");
        expect(instance.options.scales.x.stacked).toBe(true);
        expect(instance.options.scales.y.stacked).toBe(true);
        // Stacked: the second series starts where the first ends, in the same column.
        const first = instance.getDatasetMeta(0).data[0];
        const second = instance.getDatasetMeta(1).data[0];
        expect(Math.round(second.x)).toBe(Math.round(first.x));
        expect(second.y < first.y).toBe(true);
        expect(instance.scales.y.max >= 23).toBe(true);
        // The tooltip adds up the column.
        const footer = instance.options.plugins.tooltip.callbacks.footer([
            { dataIndex: 0, chart: instance },
        ]);
        expect(String(footer)).toInclude("23");
    });

    test("kx_dashboard_designer: a plain bar chart is not stacked", async () => {
        await mountWithCleanup(Host, { props: { widget: chart() } });
        expect(Boolean(drawn().options.scales.x.stacked)).toBe(false);
    });

    test("kx_dashboard_designer: a drill level is drawn as its own kind, and going up restores the parent's", async () => {
        const host = await mountWithCleanup(Host, { props: { widget: chart() } });
        const top = drawn();
        expect(top.config.type).toBe("bar");

        // Drilled into 2026: the month level is configured as a line.
        host.state.widget = chart({
            kind: "line",
            labels: ["2026-01", "2026-02", "2026-03"],
            keys: ["2026-01-01", "2026-02-01", "2026-03-01"],
            key_interval: "month",
            series: [{ label: "Revenue over time", data: [900, 1100, 1400] }],
            drill: { level: 1, levels: 3, can_drill: true, crumbs: ["All", "2026"], path: [{ key: "2026-01-01" }] },
        });
        await animationFrame();
        const month = drawn();
        expect(month.config.type).toBe("line");
        expect(month === top).toBe(false);
        expect(top.canvas).toBe(null); // the bar chart was destroyed, not reused
        expect(placedPoints(month)).toHaveLength(3);

        // One level further: a pie, one colour per slice and no axes.
        host.state.widget = chart({
            kind: "pie",
            labels: ["Harbor Lane", "Norden"],
            keys: [11, 12],
            series: [{ label: "Revenue over time", data: [600, 300] }],
            drill: { level: 2, levels: 3, can_drill: false, crumbs: ["All", "2026", "Mar 2026"], path: [] },
        });
        await animationFrame();
        const pie = drawn();
        expect(pie.config.type).toBe("pie");
        expect(pie.getDatasetMeta(0).data).toHaveLength(2);
        expect(Object.keys(pie.scales)).toEqual([]);

        // Back up to "All": the parent's bars again.
        host.state.widget = chart();
        await animationFrame();
        expect(drawn().config.type).toBe("bar");
        expect(drawn().options.indexAxis).toBe("x");
    });

    test("kx_dashboard_designer: new figures of the same kind update the chart in place", async () => {
        const host = await mountWithCleanup(Host, { props: { widget: chart() } });
        const first = drawn();
        host.state.widget = chart({ series: [{ label: "Revenue over time", data: [5, 6] }] });
        await animationFrame();
        expect(drawn() === first).toBe(true);
        expect(first.data.datasets[0].data).toEqual([5, 6]);
    });

    test("kx_dashboard_designer: a bar level under a horizontal bar chart turns upright", async () => {
        const host = await mountWithCleanup(Host, {
            props: { widget: chart({ kind: "horizontal_bar" }) },
        });
        expect(drawn().options.indexAxis).toBe("y");
        host.state.widget = chart({ kind: "bar" });
        await animationFrame();
        expect(drawn().config.type).toBe("bar");
        expect(drawn().options.indexAxis).toBe("x");
    });

    test("kx_dashboard_designer: a scatter chart draws one point per group, on axes, with tooltips", async () => {
        await mountWithCleanup(Host, {
            props: {
                widget: chart({
                    kind: "scatter",
                    name: "Amounts by customer",
                    labels: ["Alpha", "Beta", "Gamma", "Delta"],
                    keys: [1, 2, 3, 4],
                    series: [{ label: "Amounts by customer", data: [120, 80, 310, 45] }],
                    currency: { symbol: "€", position: "after", digits: 2 },
                }),
            },
        });
        const scatter = drawn();
        expect(scatter.config.type).toBe("scatter");
        const points = placedPoints(scatter);
        expect(points).toHaveLength(4);
        // One point per group, left to right, higher for a larger figure.
        expect(points[0].x < points[1].x && points[1].x < points[2].x).toBe(true);
        expect(points[2].y < points[0].y).toBe(true);
        expect(scatter.scales.x.type).toBe("category");
        expect(scatter.scales.x.getLabels()).toEqual(["Alpha", "Beta", "Gamma", "Delta"]);
        expect(scatter.scales.y.type).toBe("linear");

        // Hovering a point names its group and gives the exact figure.
        await hover(".o_dashboard_designer_chart canvas", {
            position: { x: points[2].x, y: points[2].y },
            relative: true,
        });
        await animationFrame();
        expect(scatter.tooltip.getActiveElements().map((item) => item.index)).toEqual([2]);
        expect(scatter.tooltip.opacity).toBeGreaterThan(0);
        expect(scatter.tooltip.title).toEqual(["Gamma"]);
        // Spaces normalised: the number formatter may use a no-break space.
        expect(scatter.tooltip.body[0].lines[0].replace(/\s+/g, " ")).toBe(
            "Amounts by customer: 310.00 €"
        );
    });

    test("kx_dashboard_designer: a scatter chart split in series draws every series", async () => {
        await mountWithCleanup(Host, {
            props: {
                widget: chart({
                    kind: "scatter",
                    labels: ["Q1", "Q2", "Q3"],
                    keys: ["2026-01-01", "2026-04-01", "2026-07-01"],
                    series: [
                        { label: "Benelux", data: [3, 5, 2] },
                        { label: "International", data: [1, 4, 6] },
                    ],
                    series_keys: [1, 2],
                }),
            },
        });
        const scatter = drawn();
        expect(placedPoints(scatter, 0)).toHaveLength(3);
        expect(placedPoints(scatter, 1)).toHaveLength(3);
    });
});
