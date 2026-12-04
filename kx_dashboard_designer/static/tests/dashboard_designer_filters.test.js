import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { beforeEach, describe, expect, test } from "@odoo/hoot";
import { queryAll, queryAllTexts } from "@odoo/hoot-dom";
import { contains, makeMockEnv, mountWithCleanup } from "@web/../tests/web_test_helpers";
import { ConditionEditor } from "@kx_dashboard_designer/dashboard/condition_editor";
import { FilterBar } from "@kx_dashboard_designer/dashboard/filter_bar";
import { WidgetCard } from "@kx_dashboard_designer/dashboard/widget_card";

/**
 * Step C components: the filter strip, the condition editor and the card's
 * drill-down - what a tour cannot pin down exactly.
 */
describe.current.tags("desktop");
// Business Dashboards depends on mail (alerts, scheduled reports, 1.1.15):
// its services start with every mounted component and need its models.
defineMailModels();

const noop = () => {};

const FIELDS = [
    {
        id: 7,
        name: "Contact type",
        type: "selection",
        operators: ["is", "is_not", "set"],
        selection: [
            ["contact", "Contact"],
            ["invoice", "Invoice"],
        ],
        relation: false,
        models: ["res.partner"],
    },
    {
        id: 8,
        name: "Quantity",
        type: "integer",
        operators: ["=", "!=", ">", ">=", "<", "<="],
        selection: false,
        relation: false,
        models: ["res.partner"],
    },
    {
        id: 9,
        name: "Name",
        type: "char",
        operators: ["contains", "is"],
        selection: false,
        relation: false,
        models: ["res.partner", "res.country"],
    },
    {
        id: 10,
        name: "Active",
        type: "boolean",
        operators: ["is"],
        selection: false,
        relation: false,
        models: ["res.partner"],
    },
];

function barProps(values = {}) {
    return {
        filters: [],
        activeFilters: [],
        conditions: [],
        filterFields: FIELDS,
        onToggle: noop,
        onAddCondition: noop,
        onRemoveCondition: noop,
        onSave: noop,
        onRename: noop,
        onDelete: noop,
        ...values,
    };
}

describe("kx_dashboard_designer filter bar", () => {
    beforeEach(() => makeMockEnv());

    test("kx_dashboard_designer: filters of one group sit together, under its label", async () => {
        await mountWithCleanup(FilterBar, {
            props: barProps({
                filters: [
                    { id: 1, name: "Belgium", group: "Region", personal: false },
                    { id: 2, name: "Open", group: false, personal: false },
                    { id: 3, name: "France", group: "Region", personal: false },
                    { id: 4, name: "Mine", group: false, personal: true, broken: true },
                ],
                activeFilters: [3],
            }),
        });
        expect(".o_dashboard_designer_filter_group").toHaveCount(3);
        expect(queryAllTexts(".o_dashboard_designer_filter_group_label")).toEqual(["Region"]);
        const region = queryAll(".o_dashboard_designer_filter_group[data-group='Region'] .o_dashboard_designer_filter");
        expect(region.map((node) => node.textContent.trim())).toEqual(["Belgium", "France"]);
        expect(".o_dashboard_designer_filter[data-filter-id='3']").toHaveClass("o_dashboard_designer_filter_active");
        expect(".o_dashboard_designer_filter[data-filter-id='1']").not.toHaveClass("o_dashboard_designer_filter_active");
        expect(".o_dashboard_designer_filter[data-filter-id='4'] s").toHaveText("Mine");
        expect(".o_dashboard_designer_filter_menu").toHaveCount(1);
    });

    test("kx_dashboard_designer: a click toggles, a chip's cross removes its condition", async () => {
        const toggled = [];
        const removed = [];
        await mountWithCleanup(FilterBar, {
            props: barProps({
                filters: [{ id: 5, name: "Open", group: false, personal: false }],
                conditions: [
                    { field_ref: 9, operator: "contains", value: "A", label: "Name contains A" },
                    { field_ref: 10, operator: "is", value: true, label: "Active is yes" },
                ],
                onToggle: (id) => toggled.push(id),
                onRemoveCondition: (index) => removed.push(index),
            }),
        });
        await contains(".o_dashboard_designer_filter[data-filter-id='5']").click();
        expect(toggled).toEqual([5]);
        expect(queryAllTexts(".o_dashboard_designer_condition_chip")).toEqual([
            "Name contains A",
            "Active is yes",
        ]);
        await contains(".o_dashboard_designer_condition_chip:eq(1) .o_dashboard_designer_condition_remove").click();
        expect(removed).toEqual([1]);
        expect(".o_dashboard_designer_save_filter").toHaveCount(1);
    });

    test("kx_dashboard_designer: no exposed field, no Add condition", async () => {
        await mountWithCleanup(FilterBar, { props: barProps({ filterFields: [] }) });
        expect(".o_dashboard_designer_add_condition").toHaveCount(0);
        expect(".o_dashboard_designer_save_filter").toHaveCount(0);
    });

    test("kx_dashboard_designer: Add condition opens the editor and hands back the condition", async () => {
        const added = [];
        await mountWithCleanup(FilterBar, {
            props: barProps({ onAddCondition: (condition) => added.push(condition) }),
        });
        await contains(".o_dashboard_designer_add_condition").click();
        expect(".o_dashboard_designer_condition_editor").toHaveCount(1);
        await contains(".o_dashboard_designer_condition_value").select("invoice");
        await contains(".o_dashboard_designer_condition_apply").click();
        expect(added).toEqual([{ field_ref: 7, operator: "is", value: "invoice" }]);
        expect(".o_dashboard_designer_condition_editor").toHaveCount(0);
    });
});

describe("kx_dashboard_designer condition editor", () => {
    beforeEach(() => makeMockEnv());

    async function editor() {
        const added = [];
        await mountWithCleanup(ConditionEditor, {
            props: { fields: FIELDS, onAdd: (condition) => added.push(condition) },
        });
        return added;
    }

    test("kx_dashboard_designer: the operators are the field type's", async () => {
        await editor();
        expect(queryAllTexts(".o_dashboard_designer_condition_operator option")).toEqual([
            "is",
            "is not",
            "is set",
        ]);
        await contains(".o_dashboard_designer_condition_field").select("8");
        expect(queryAllTexts(".o_dashboard_designer_condition_operator option")).toEqual([
            "=",
            "≠",
            ">",
            "≥",
            "<",
            "≤",
        ]);
    });

    test("kx_dashboard_designer: a whole number is a whole number", async () => {
        const added = await editor();
        await contains(".o_dashboard_designer_condition_field").select("8");
        await contains(".o_dashboard_designer_condition_operator").select(">=");
        await contains(".o_dashboard_designer_condition_value").edit("2.5");
        await contains(".o_dashboard_designer_condition_apply").click();
        expect(added).toEqual([]);
        expect(".o_dashboard_designer_condition_error").toHaveText("Enter a whole number.");
        await contains(".o_dashboard_designer_condition_value").edit("3");
        await contains(".o_dashboard_designer_condition_apply").click();
        expect(added).toEqual([{ field_ref: 8, operator: ">=", value: 3 }]);
    });

    test("kx_dashboard_designer: text is trimmed, yes/no is a boolean, is set needs no value", async () => {
        const added = await editor();
        await contains(".o_dashboard_designer_condition_field").select("9");
        await contains(".o_dashboard_designer_condition_apply").click();
        expect(".o_dashboard_designer_condition_error").toHaveText("Type something to look for.");
        await contains(".o_dashboard_designer_condition_value").edit("  Alpha ");
        await contains(".o_dashboard_designer_condition_apply").click();
        await contains(".o_dashboard_designer_condition_field").select("10");
        await contains(".o_dashboard_designer_condition_value").select("false");
        await contains(".o_dashboard_designer_condition_apply").click();
        await contains(".o_dashboard_designer_condition_field").select("7");
        await contains(".o_dashboard_designer_condition_operator").select("set");
        expect(".o_dashboard_designer_condition_value").toHaveCount(0);
        await contains(".o_dashboard_designer_condition_apply").click();
        expect(added).toEqual([
            { field_ref: 9, operator: "contains", value: "Alpha" },
            { field_ref: 10, operator: "is", value: false },
            { field_ref: 7, operator: "set" },
        ]);
    });
});

describe("kx_dashboard_designer drill-down card", () => {
    beforeEach(() => makeMockEnv());

    const OLD_PROPS = {
        editing: false,
        onOpen: noop,
        onExport: noop,
        onDragStart: noop,
        onResizeStart: noop,
    };

    function chart(values = {}) {
        return {
            id: 3,
            name: "By type",
            kind: "bar",
            colour: "indigo",
            icon: "",
            column: 0,
            row: 0,
            width: 6,
            height: 7,
            click_through: true,
            model: "res.partner",
            subtitle: "Number of records",
            error: false,
            labels: ["Belgium", "Others"],
            keys: [21, { others: true }],
            series: [{ label: "By type", data: [2, 1] }],
            // Not drawn: the drill-down is the card's, not the canvas's.
            empty: true,
            ...values,
        };
    }

    test("kx_dashboard_designer: the breadcrumb goes back to any level above", async () => {
        const up = [];
        await mountWithCleanup(WidgetCard, {
            props: {
                ...OLD_PROPS,
                widget: chart({
                    drill: {
                        level: 2,
                        levels: 3,
                        can_drill: false,
                        crumbs: ["All", "Contact", "Belgium"],
                        path: [{ key: "contact" }, { key: 21 }],
                    },
                }),
                onDrill: noop,
                onDrillUp: (level) => up.push(level),
            },
        });
        expect(queryAllTexts(".o_dashboard_designer_drill_crumbs .o_dashboard_designer_drill_up")).toEqual(["All", "Contact"]);
        expect(".o_dashboard_designer_drill_current").toHaveText("Belgium");
        await contains(".o_dashboard_designer_drill_up[data-level='1']").click();
        await contains(".o_dashboard_designer_drill_up[data-level='0']").click();
        expect(up).toEqual([1, 0]);
    });

    test("kx_dashboard_designer: a click drills, Others and the last level open records", async () => {
        const drilled = [];
        const opened = [];
        const drill = { level: 0, levels: 2, can_drill: true, crumbs: ["All"], path: [] };
        const card = await mountWithCleanup(WidgetCard, {
            props: {
                ...OLD_PROPS,
                widget: chart({ drill }),
                onOpen: (hit) => opened.push(hit),
                onDrill: (segment) => drilled.push(segment),
                onDrillUp: noop,
            },
        });
        expect(".o_dashboard_designer_drill_hint").toHaveCount(1);
        card.onSegment({ index: 0, datasetIndex: 0 });
        card.onSegment({ index: 1, datasetIndex: 0 });
        expect(drilled).toEqual([{ key: 21 }]);
        expect(opened).toEqual([{ segment: { key: { others: true } } }]);
    });

    test("kx_dashboard_designer: the wallboard's card opens records instead of drilling", async () => {
        const opened = [];
        const card = await mountWithCleanup(WidgetCard, {
            props: {
                ...OLD_PROPS,
                widget: chart({
                    drill: { level: 0, levels: 2, can_drill: true, crumbs: ["All"], path: [] },
                }),
                onOpen: (hit) => opened.push(hit),
            },
        });
        expect(".o_dashboard_designer_drill_hint").toHaveCount(0);
        card.onSegment({ index: 0, datasetIndex: 0 });
        expect(opened).toEqual([{ segment: { key: 21 } }]);
    });

    test("kx_dashboard_designer: a card says which filters did not apply to it", async () => {
        await mountWithCleanup(WidgetCard, {
            props: { ...OLD_PROPS, widget: chart({ not_filtered: ["Region", "Country is Belgium"] }) },
        });
        expect(".o_dashboard_designer_not_filtered").toHaveText("Filter not applied: Region, Country is Belgium");
    });
});
