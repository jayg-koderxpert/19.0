import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { SelectMenu } from "@web/core/select_menu/select_menu";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { useRecordObserver } from "@web/model/relational_model/utils";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { CharField, charField } from "@web/views/fields/char/char_field";
import {
    Many2ManyTagsField,
    many2ManyTagsField,
} from "@web/views/fields/many2many_tags/many2many_tags_field";

/**
 * Model and field pickers for the widget form.
 *
 * The standard many2one widget searches ir.model and ir.model.fields as the
 * user - and ordinary employees, designers who are not administrators among
 * them, cannot read either table, so the dropdown fails for exactly the
 * people the Designer role is for. These pickers ask the widget model instead
 * (picker_models / picker_fields), which lists only what the model policy
 * allows and the user may read, using fields_get as the user for the fields.
 */
class PickerBase extends Component {
    static template = "kx_dashboard_designer.PickerField";
    static components = { SelectMenu };
    static props = {
        ...standardFieldProps,
        placeholder: { type: String, optional: true },
        role: { type: String, optional: true },
        modelField: { type: String, optional: true },
        measureField: { type: String, optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.state = useState({ choices: [] });
    }

    get current() {
        return this.props.record.data[this.props.name];
    }

    get value() {
        return this.current ? this.current.id : false;
    }

    get string() {
        return this.current ? this.current.display_name : "";
    }

    /** The choices, plus the current value when the list does not hold it. */
    get choices() {
        const choices = this.state.choices;
        const current = this.current;
        if (current && current.id && !choices.some((choice) => choice.value === current.id)) {
            return [{ value: current.id, label: current.display_name || String(current.id) }, ...choices];
        }
        return choices;
    }

    onSelect(value) {
        if (value === null || value === undefined || value === false) {
            this.props.record.update({ [this.props.name]: false });
            return;
        }
        const choice = this.choices.find((entry) => entry.value === value);
        this.props.record.update({
            [this.props.name]: { id: value, display_name: choice ? choice.label : "" },
        });
    }
}

export class DashboardModelPicker extends PickerBase {
    setup() {
        super.setup();
        onWillStart(async () => {
            if (this.props.readonly) {
                return;
            }
            const entries = await this.orm.call("dashboard.widget", "picker_models", []);
            this.state.choices = entries.map((entry) => ({
                value: entry.id,
                label: entry.label,
            }));
        });
    }
}

export class DashboardFieldPicker extends PickerBase {
    setup() {
        super.setup();
        this.loadedFor = null;
        useRecordObserver(async (record, props) => {
            const model = this.modelOf(record);
            const role = this.roleOf(record, props);
            const key = `${model}/${role}/${props.readonly}`;
            if (key === this.loadedFor) {
                return;
            }
            this.loadedFor = key;
            if (!model || props.readonly) {
                this.state.choices = [];
                return;
            }
            const entries = await this.orm.call("dashboard.widget", "picker_fields", [
                model,
                role,
            ]);
            this.state.choices = entries.map((entry) => ({
                value: entry.id,
                label: entry.label,
            }));
        });
    }

    /**
     * The fields a measure picker offers depend on the measure: numbers for a
     * sum or an average, anything groupable for a distinct count (1.1.15).
     */
    roleOf(record, props) {
        const role = props.role || "column";
        if (role === "measure" && record.data[props.measureField || "measure"] === "count_distinct") {
            return "distinct";
        }
        return role;
    }

    /**
     * The model whose fields are offered: the one named by `model_field` when
     * it is set (Split By: the Split By Model), else the widget's model - on
     * the widget itself, or on the parent of a column.
     */
    modelOf(record) {
        if (this.props.modelField && record.data[this.props.modelField]) {
            return record.data[this.props.modelField];
        }
        if ("model_name" in record.data) {
            return record.data.model_name || false;
        }
        return record._parentRecord?.data?.model_name || false;
    }
}

/**
 * "Open with": the window actions on the widget's model that the designer may
 * use themselves. Employees cannot read ir.actions.act_window, so the list
 * comes from dashboard.widget.picker_actions, names only.
 */
export class DashboardActionPicker extends PickerBase {
    setup() {
        super.setup();
        this.loadedFor = null;
        useRecordObserver(async (record, props) => {
            const model = record.data.model_name || false;
            const key = `${model}/${props.readonly}`;
            if (key === this.loadedFor) {
                return;
            }
            this.loadedFor = key;
            if (!model || props.readonly) {
                this.state.choices = [];
                return;
            }
            const entries = await this.orm.call("dashboard.widget", "picker_actions", [
                model,
            ]);
            this.state.choices = entries.map((entry) => ({
                value: entry.id,
                label: entry.label,
            }));
        });
    }
}

/**
 * Split By Model: the widget's own model, then every model its records lead
 * to through many-to-one fields, each with its route ("via Product > Product
 * Template"). One choice is a model *and* a route - an order's customer and
 * its invoice address are both contacts, and different splits - so picking
 * one sets Split By Model and the hidden Split By Path together, and clears
 * a Split By field that belonged to the previous model.
 */
export class DashboardSplitModelPicker extends PickerBase {
    static template = "kx_dashboard_designer.SplitModelPicker";

    setup() {
        super.setup();
        this.loadedFor = null;
        this.state.entries = [];
        useRecordObserver(async (record, props) => {
            const model = record.data.model_name || false;
            const key = `${model}/${props.readonly}`;
            if (key === this.loadedFor) {
                return;
            }
            this.loadedFor = key;
            if (!model || props.readonly) {
                this.state.entries = [];
                return;
            }
            this.state.entries = await this.orm.call("dashboard.widget", "picker_split_models", [
                model,
            ]);
        });
    }

    static keyOf(modelId, path) {
        return `${modelId}|${path || ""}`;
    }

    get path() {
        return this.props.record.data.sub_group_path || "";
    }

    get value() {
        return this.current ? DashboardSplitModelPicker.keyOf(this.current.id, this.path) : false;
    }

    /** The saved choice, as shown when read-only or before the list arrives. */
    get string() {
        if (!this.current) {
            return "";
        }
        const entry = this.state.entries.find(
            (item) => DashboardSplitModelPicker.keyOf(item.id, item.path) === this.value
        );
        return entry ? entry.label : this.current.display_name;
    }

    get groups() {
        const choice = (entry) => ({
            value: DashboardSplitModelPicker.keyOf(entry.id, entry.path),
            label: entry.label,
        });
        // Nearest first: the model itself, then one, two and three steps away
        // (the order the server sends, not the alphabet).
        const titles = [
            _t("This model"),
            _t("Directly related"),
            _t("Two steps away"),
            _t("Three steps away"),
        ];
        const groups = [];
        titles.forEach((label, depth) => {
            const choices = this.state.entries.filter((entry) => entry.depth === depth).map(choice);
            if (choices.length) {
                groups.push({ label, choices });
            }
        });
        const known = this.state.entries.some(
            (entry) => DashboardSplitModelPicker.keyOf(entry.id, entry.path) === this.value
        );
        if (this.value && !known) {
            groups.unshift({ label: "", choices: [{ value: this.value, label: this.string }] });
        }
        return groups;
    }

    onSelect(value) {
        const record = this.props.record;
        if (value === null || value === undefined || value === false) {
            record.update({ sub_group_model_id: false, sub_group_path: false, sub_group_field_id: false });
            return;
        }
        if (value === this.value) {
            return;
        }
        const entry = this.state.entries.find(
            (item) => DashboardSplitModelPicker.keyOf(item.id, item.path) === value
        );
        if (!entry) {
            return;
        }
        record.update({
            sub_group_model_id: { id: entry.id, display_name: entry.label },
            sub_group_path: entry.path || false,
            sub_group_field_id: false,
        });
    }
}

const pickerExtract = ({ options, placeholder }) => ({
    role: options.role,
    modelField: options.model_field,
    measureField: options.measure_field,
    placeholder,
});

registry.category("fields").add("dashboard_designer_model_picker", {
    component: DashboardModelPicker,
    displayName: _t("Dashboard model"),
    supportedTypes: ["many2one"],
    extractProps: pickerExtract,
});

registry.category("fields").add("dashboard_designer_field_picker", {
    component: DashboardFieldPicker,
    displayName: _t("Dashboard field"),
    supportedTypes: ["many2one"],
    extractProps: pickerExtract,
});

registry.category("fields").add("dashboard_designer_split_model_picker", {
    component: DashboardSplitModelPicker,
    supportedTypes: ["many2one"],
    extractProps: pickerExtract,
});

registry.category("fields").add("dashboard_designer_action_picker", {
    component: DashboardActionPicker,
    displayName: _t("Dashboard action"),
    supportedTypes: ["many2one"],
    extractProps: pickerExtract,
});

/**
 * The icon: free text within the pattern the server enforces, plus a dropdown
 * of common Font Awesome names drawn as the icons themselves.
 */
export const COMMON_ICONS = [
    "fa-shopping-cart", "fa-money", "fa-usd", "fa-eur", "fa-credit-card",
    "fa-line-chart", "fa-bar-chart", "fa-pie-chart", "fa-area-chart",
    "fa-users", "fa-user", "fa-user-plus", "fa-handshake-o", "fa-building",
    "fa-truck", "fa-cubes", "fa-cube", "fa-industry", "fa-wrench", "fa-cog",
    "fa-calendar", "fa-clock-o", "fa-tasks", "fa-check-circle", "fa-ticket",
    "fa-exclamation-triangle", "fa-bell", "fa-envelope", "fa-phone",
    "fa-star", "fa-heart", "fa-flag", "fa-trophy", "fa-thumbs-up",
    "fa-file-text-o", "fa-folder", "fa-tag", "fa-globe", "fa-map-marker",
    "fa-life-ring",
];

export class DashboardIconPicker extends CharField {
    static template = "kx_dashboard_designer.IconPicker";
    static components = { ...CharField.components, Dropdown, DropdownItem };

    get icons() {
        return COMMON_ICONS;
    }

    pick(icon) {
        this.props.record.update({ [this.props.name]: icon });
    }
}

registry.category("fields").add("dashboard_designer_icon_picker", {
    ...charField,
    component: DashboardIconPicker,
    displayName: _t("Dashboard icon"),
});

/**
 * Editors as tags, with the ones who lost the Designer role struck through:
 * they stay listed (removing them is the owner's call) but the record rules
 * already ignore them (spec 4.1.5, edge 2).
 */
export class DashboardEditorTags extends Many2ManyTagsField {
    get lapsedIds() {
        const lapsed = this.props.record.data.lapsed_editor_ids;
        return lapsed?.currentIds || [];
    }

    getTagProps(record) {
        const props = super.getTagProps(record);
        if (this.lapsedIds.includes(record.resId)) {
            props.colorIndex = 99;
            props.title = _t("%(user)s no longer holds the Designer role", {
                user: props.text,
            });
        }
        return props;
    }
}

registry.category("fields").add("dashboard_designer_editor_tags", {
    ...many2ManyTagsField,
    component: DashboardEditorTags,
});
