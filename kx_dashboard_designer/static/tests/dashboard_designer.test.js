import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { beforeEach, describe, expect, test } from "@odoo/hoot";
import { queryOne } from "@odoo/hoot-dom";
import {
    makeMockEnv,
    mountWithCleanup,
    patchWithCleanup,
} from "@web/../tests/web_test_helpers";
import { browser } from "@web/core/browser/browser";
import {
    displayLabels,
    formatBucket,
    formatCompact,
    formatExact,
    memory,
} from "@kx_dashboard_designer/dashboard/format";
import { WidgetCard } from "@kx_dashboard_designer/dashboard/widget_card";

/**
 * Client-side units the tours cannot pin down: number and date formatting,
 * remembering a period when the browser refuses storage, and the card the
 * wallboard module mounts with nothing but its six 1.0.0 props.
 */
describe.current.tags("desktop");
// Business Dashboards depends on mail (alerts, scheduled reports, 1.1.15):
// its services start with every mounted component and need its models.
defineMailModels();

const noop = () => {};
const OLD_PROPS = {
    editing: false,
    onOpen: noop,
    onExport: noop,
    onDragStart: noop,
    onResizeStart: noop,
};

function tile(values = {}) {
    return {
        id: 1,
        name: "Orders",
        kind: "tile",
        colour: "indigo",
        icon: "",
        column: 0,
        row: 0,
        width: 3,
        height: 3,
        click_through: true,
        model: "res.partner",
        subtitle: "Number of records",
        error: false,
        value: 3,
        ...values,
    };
}

describe("kx_dashboard_designer formatting", () => {
    // Number formatting reads the language's separators.
    beforeEach(() => makeMockEnv());

    test("kx_dashboard_designer: a figure shortened for a tile", () => {
        const auto = { decimals: null, currency: false };
        expect(formatCompact(3, auto)).toBe("3");
        expect(formatCompact(2.5, auto)).toBe("2.50");
        expect(formatCompact(1284900, auto)).toBe("1.3M");
        expect(formatCompact(12500, auto)).toBe("12.5k");
        expect(formatCompact(2.5, { decimals: 0, currency: false })).toBe("3");
        expect(formatCompact(1284900, { decimals: 2, currency: false })).toBe("1.28M");
    });

    test("kx_dashboard_designer: nothing is a dash, not zero", () => {
        expect(formatCompact(null, { decimals: null })).toBe("–");
        expect(formatExact(undefined, { decimals: null })).toBe("–");
    });

    test("kx_dashboard_designer: the company currency, on its side", () => {
        const before = { decimals: null, currency: { symbol: "$", position: "before", digits: 2 } };
        const after = { decimals: null, currency: { symbol: "€", position: "after", digits: 2 } };
        expect(formatExact(12.5, before)).toBe("$ 12.50");
        expect(formatExact(12.5, after)).toBe("12.50 €");
        expect(formatCompact(25000, after)).toBe("25.0k €");
    });

    test("kx_dashboard_designer: date buckets read in the reader's language", () => {
        expect(formatBucket("2026-07-01", "month", "2026-07")).toBe("Jul 2026");
        expect(formatBucket("2026-07-01", "quarter", "2026 Q3")).toBe("Q3 2026");
        expect(formatBucket("2026-01-01", "year", "2026")).toBe("2026");
        expect(formatBucket("2026-07-01 14:00:00", "hour", "x")).toMatch(/14:00$/);
        expect(formatBucket(null, "month", "None")).toBe("None");
        expect(formatBucket({ others: true }, "month", "Others")).toBe("Others");
        expect(formatBucket("not a date", "month", "fallback")).toBe("fallback");
    });

    test("kx_dashboard_designer: labels of a non-date axis are the server's", () => {
        expect(displayLabels({ labels: ["Contact"], keys: ["contact"], key_interval: false }))
            .toEqual(["Contact"]);
        expect(
            displayLabels({
                labels: ["2026-07", "Others"],
                keys: ["2026-07-01", { others: true }],
                key_interval: "month",
            })
        ).toEqual(["Jul 2026", "Others"]);
    });
});

describe("kx_dashboard_designer memory", () => {
    test("kx_dashboard_designer: a browser that refuses storage costs a setting, not the dashboard", () => {
        patchWithCleanup(browser, {
            localStorage: {
                getItem() {
                    throw new Error("SecurityError");
                },
                setItem() {
                    throw new Error("QuotaExceededError");
                },
            },
        });
        expect(memory.get("anything", "fallback")).toBe("fallback");
        expect(() => memory.set("anything", { period: "custom" })).not.toThrow();
    });

    test("kx_dashboard_designer: what is remembered comes back", () => {
        const store = {};
        patchWithCleanup(browser, {
            localStorage: {
                getItem: (key) => (key in store ? store[key] : null),
                setItem: (key, value) => {
                    store[key] = value;
                },
            },
        });
        memory.set("period", { period: "custom", date_from: "2026-01-01" });
        expect(memory.get("period")).toEqual({ period: "custom", date_from: "2026-01-01" });
        store.broken = "{not json";
        expect(memory.get("broken", "fallback")).toBe("fallback");
    });

    test("kx_dashboard_designer: a setting under the old key moves to the new one, once", () => {
        const store = {};
        patchWithCleanup(browser, {
            localStorage: {
                getItem: (key) => (key in store ? store[key] : null),
                setItem: (key, value) => {
                    store[key] = value;
                },
                removeItem: (key) => {
                    delete store[key];
                },
            },
        });
        store["old.7.last"] = "42";
        memory.adopt("old.7.last", "new.7.last");
        expect(memory.get("new.7.last")).toBe(42);
        expect("old.7.last" in store).toBe(false);
        // A value already under the new key wins, and the old one still goes.
        store["old.7.period.42"] = JSON.stringify({ period: "year" });
        memory.set("new.7.period.42", { period: "month" });
        memory.adopt("old.7.period.42", "new.7.period.42");
        expect(memory.get("new.7.period.42")).toEqual({ period: "month" });
        expect("old.7.period.42" in store).toBe(false);
        // Nothing under the old key: nothing happens.
        memory.adopt("old.7.filters.42", "new.7.filters.42");
        expect(memory.get("new.7.filters.42", "none")).toBe("none");
    });
});

describe("kx_dashboard_designer card", () => {
    test("kx_dashboard_designer: the wallboard's six 1.0.0 props still mount a card", async () => {
        await mountWithCleanup(WidgetCard, { props: { widget: tile(), ...OLD_PROPS } });
        expect(".o_dashboard_designer_value").toHaveText("3");
        expect(".o_dashboard_designer_widget_menu").toHaveCount(0);
        expect(".o_dashboard_designer_widget_tools .fa-file-text-o").toHaveCount(1);
    });

    test("kx_dashboard_designer: a display card shows no tools at all", async () => {
        await mountWithCleanup(WidgetCard, {
            props: { widget: tile(), ...OLD_PROPS, display: true },
        });
        expect(".o_dashboard_designer_widget_tools").toHaveCount(0);
    });

    test("kx_dashboard_designer: a display card keeps the class names the wallboard styles", async () => {
        // kx_dashboard_query_widgets' wallboard stylesheet still targets the
        // 1.0.0 names; only a display card carries them.
        const legacy = [".o_kx_widget", ".o_kx_widget_head", ".o_kx_number",
                        ".o_kx_value", ".o_kx_subtitle"];
        await mountWithCleanup(WidgetCard, {
            props: { widget: tile(), ...OLD_PROPS, display: true },
        });
        for (const selector of legacy) {
            expect(selector).toHaveCount(1);
        }
        expect(".o_kx_widget.o_dashboard_designer_widget.o_dashboard_designer_indigo").toHaveCount(1);
        expect(".o_kx_number:not(.o_dashboard_designer_clickable)").toHaveCount(1);
    });

    test("kx_dashboard_designer: an ordinary card carries no 1.0.0 class name", async () => {
        const widget = tile({
            kind: "list",
            columns: [{ name: "name", label: "Name", numeric: false }],
            rows: [["A"]],
            record_ids: [1],
            page: 0,
            page_size: 5,
            total: 1,
        });
        await mountWithCleanup(WidgetCard, { props: { widget, ...OLD_PROPS } });
        expect(".o_dashboard_designer_list").toHaveCount(1);
        expect("[class*='o_kx_']").toHaveCount(0);
    });

    test("kx_dashboard_designer: a display list keeps the wallboard's list class", async () => {
        const widget = tile({
            kind: "list",
            columns: [{ name: "name", label: "Name", numeric: false }],
            rows: [["A"]],
            record_ids: [1],
            page: 0,
            page_size: 5,
            total: 1,
        });
        await mountWithCleanup(WidgetCard, { props: { widget, ...OLD_PROPS, display: true } });
        expect("table.o_kx_list.o_dashboard_designer_list").toHaveCount(1);
    });

    test("kx_dashboard_designer: an average over nothing shows a dash", async () => {
        await mountWithCleanup(WidgetCard, {
            props: { widget: tile({ value: null }), ...OLD_PROPS },
        });
        expect(".o_dashboard_designer_value").toHaveText("–");
    });

    test("kx_dashboard_designer: a rise is red when lower is better", async () => {
        await mountWithCleanup(WidgetCard, {
            props: {
                widget: tile({ kind: "kpi", value: 4, previous: 2, change: 100,
                               trend: "up", trend_good: false }),
                ...OLD_PROPS,
            },
        });
        expect(".o_dashboard_designer_change").toHaveClass("text-danger");
        expect(".o_dashboard_designer_change").toHaveText(/\+100\.0%/);
    });

    test("kx_dashboard_designer: new and no change say so", async () => {
        await mountWithCleanup(WidgetCard, {
            props: {
                widget: tile({ kind: "kpi", value: 4, previous: 0, change: null, trend: "new" }),
                ...OLD_PROPS,
            },
        });
        expect(".o_dashboard_designer_change").toHaveText(/new/);
    });

    test("kx_dashboard_designer: a target as a progress bar", async () => {
        await mountWithCleanup(WidgetCard, {
            props: {
                widget: tile({ kind: "kpi", value: 3, target: 4, target_display: "progress",
                               progress: 75 }),
                ...OLD_PROPS,
            },
        });
        expect(queryOne(".o_dashboard_designer_target .progress-bar").getAttribute("style")).toMatch(/75%/);
        expect(".o_dashboard_designer_progress_label").toHaveText("75%");
    });

    test("kx_dashboard_designer: an empty chart says so instead of drawing nothing", async () => {
        await mountWithCleanup(WidgetCard, {
            props: {
                widget: tile({ kind: "bar", labels: [], keys: [], series: [], empty: true }),
                ...OLD_PROPS,
            },
        });
        expect(".o_dashboard_designer_chart_empty").toHaveText("No data for this period");
        expect("canvas").toHaveCount(0);
    });

    test("kx_dashboard_designer: a long list pages, when the screen can page", async () => {
        const widget = tile({
            kind: "list",
            columns: [{ name: "name", label: "Name", numeric: false }],
            rows: [["A"], ["B"], ["C"], ["D"], ["E"]],
            record_ids: [1, 2, 3, 4, 5],
            page: 0,
            page_size: 5,
            total: 12,
        });
        await mountWithCleanup(WidgetCard, { props: { widget, ...OLD_PROPS } });
        expect(".o_dashboard_designer_pager_value").toHaveText("1-5 of 12");
        expect(".o_dashboard_designer_pager_next").toHaveCount(0);
    });

    test("kx_dashboard_designer: the card menu is for editors only", async () => {
        await mountWithCleanup(WidgetCard, {
            props: { widget: tile(), ...OLD_PROPS, canEdit: true, onEdit: noop },
        });
        expect(".o_dashboard_designer_widget_menu").toHaveCount(1);
    });
});
