import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { Domain } from "@web/core/domain";
import { useService } from "@web/core/utils/hooks";
import { SelectMenu } from "@web/core/select_menu/select_menu";
import { useRecordObserver } from "@web/model/relational_model/utils";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";

/**
 * The widget form's Data Conditions (1.1.14): two helpers around Odoo's own
 * rule editor, which does the rest - operators by field type, values,
 * AND / OR, nested groups, removing a rule.
 *
 * - "Add a condition on": the widget's model, or any model its records lead
 *   to (one, two or three steps away, through many-to-one, one-to-many and
 *   many-to-many fields), each with its route. A pick adds a rule on that
 *   model, path and all, ANDed with the rules already there: its name
 *   "contains" a value still to write, so it keeps everything until then.
 *   The rule's field can then be changed in its picker, which opens on that
 *   model.
 * - "Clear all conditions": no rules, no formula.
 */
export class ConditionAdder extends Component {
    static template = "kx_dashboard_designer.ConditionAdder";
    static components = { SelectMenu };
    static props = { ...standardWidgetProps };

    setup() {
        this.orm = useService("orm");
        this.state = useState({ entries: [] });
        this.loadedFor = null;
        useRecordObserver(async (record) => {
            const model = record.data.model_name || false;
            if (model === this.loadedFor) {
                return;
            }
            this.loadedFor = model;
            this.state.entries = model
                ? await this.orm.call("dashboard.widget", "picker_condition_models", [model])
                : [];
        });
    }

    get groups() {
        const titles = [
            _t("This model"),
            _t("Directly related"),
            _t("Two steps away"),
            _t("Three steps away"),
        ];
        const groups = [];
        titles.forEach((label, depth) => {
            const choices = this.state.entries
                .map((entry, index) => ({ entry, index }))
                .filter(({ entry }) => entry.depth === depth)
                .map(({ entry, index }) => ({ value: index, label: entry.label }));
            if (choices.length) {
                groups.push({ label, choices });
            }
        });
        return groups;
    }

    get readonly() {
        return Boolean(this.props.readonly);
    }

    add(index) {
        const entry = this.state.entries[index];
        if (!entry) {
            return;
        }
        const record = this.props.record;
        const current = new Domain(record.data.domain || "[]");
        const rule = new Domain([entry.rule]);
        const isEmpty = !current.ast.value.length;
        record.update({
            domain: (isEmpty ? rule : Domain.and([current, rule])).toString(),
        });
    }

    get hasConditions() {
        const data = this.props.record.data;
        let rules = false;
        try {
            rules = new Domain(data.domain || "[]").ast.value.length > 0;
        } catch {
            rules = Boolean(data.domain && data.domain !== "[]");
        }
        return rules || Boolean(data.formula && data.formula.trim());
    }

    clearAll() {
        this.props.record.update({ domain: "[]", formula: false });
    }
}

registry.category("view_widgets").add("dashboard_designer_conditions", {
    component: ConditionAdder,
});
