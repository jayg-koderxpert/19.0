import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { useDebounced } from "@web/core/utils/timing";
import { serializeDate } from "@web/core/l10n/dates";
import { useRecordObserver } from "@web/model/relational_model/utils";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";
import { WidgetCard } from "../dashboard/widget_card";

/** Plain values of the form that the server's preview_widget accepts. */
const SCALARS = [
    "name", "kind", "domain", "measure", "group_interval", "limit", "period_mode",
    "period", "compare", "colour", "icon", "click_through", "target_value",
    "target_display", "higher_is_better", "decimals", "unit", "legend",
    "sort_order", "list_order_desc", "page_size", "refresh_interval", "sub_group_path",
    "formula", "measure_formula", "show_as", "line_measure", "line_measure_formula",
    "reference_line", "reference_value",
];
const MANY2ONES = [
    "board_id", "model_id", "measure_field_id", "group_field_id",
    "sub_group_field_id", "sub_group_model_id", "date_field_id", "list_order_field_id",
    "line_measure_field_id",
];
const DATES = ["date_from", "date_to"];

function idOf(value) {
    return (value && value.id) || false;
}

export function previewValues(record) {
    const data = record.data;
    const values = {};
    for (const name of SCALARS) {
        if (name in data) {
            values[name] = data[name];
        }
    }
    for (const name of MANY2ONES) {
        if (name in data) {
            values[name] = idOf(data[name]);
        }
    }
    for (const name of DATES) {
        if (name in data) {
            values[name] = data[name] ? serializeDate(data[name]) : false;
        }
    }
    if (data.column_ids?.records) {
        values.columns = data.column_ids.records
            .map((column) => ({
                field_id: idOf(column.data.field_id),
                label: column.data.label || false,
                sequence: column.data.sequence ?? 10,
            }))
            .filter((column) => column.field_id);
    }
    return values;
}

/**
 * The widget as it will look, while it is being edited.
 *
 * Every change to the form is sent (debounced, about 400 ms) to
 * dashboard.widget.preview_widget, which builds an unsaved record from the
 * values, runs the checks a save would, and reads the figures as the user in
 * a savepoint it rolls back. Nothing is written. The result is drawn by the
 * same card the dashboard uses; an error shows in the frame instead.
 */
export class DashboardWidgetPreview extends Component {
    static template = "kx_dashboard_designer.WidgetPreview";
    static components = { WidgetCard };
    static props = { ...standardWidgetProps };

    setup() {
        this.orm = useService("orm");
        this.state = useState({ figures: null, loading: false, failed: "" });
        this.signature = null;
        this.sequence = 0;
        this.refresh = useDebounced(() => this.load(), 400);
        useRecordObserver((record) => {
            const values = previewValues(record);
            const signature = JSON.stringify(values);
            if (signature !== this.signature) {
                this.signature = signature;
                this.values = values;
                this.refresh();
            }
        });
    }

    async load() {
        const sequence = ++this.sequence;
        this.state.loading = true;
        try {
            const figures = await this.orm.silent.call(
                "dashboard.widget",
                "preview_widget",
                [this.values]
            );
            if (sequence === this.sequence) {
                this.state.figures = figures;
                this.state.failed = "";
            }
        } catch (error) {
            if (sequence === this.sequence) {
                this.state.figures = null;
                this.state.failed =
                    error.data?.message || _t("The preview could not be drawn.");
            }
        } finally {
            if (sequence === this.sequence) {
                this.state.loading = false;
            }
        }
    }

    noop() {}
}

registry.category("view_widgets").add("dashboard_designer_widget_preview", {
    component: DashboardWidgetPreview,
});
