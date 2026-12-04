import { Component, onMounted, useRef, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { Dialog } from "@web/core/dialog/dialog";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { ConditionEditor } from "./condition_editor";

/** Ad-hoc conditions per request (spec section 7). Mirrored by the server. */
export const MAX_CONDITIONS = 10;

/**
 * The dashboard's filter strip: the designer's filters, clustered by group
 * (OR inside a group, AND across), the reader's own saved filters with Rename
 * and Delete, the reader's ad-hoc conditions as removable chips, and "Add
 * condition" / "Save as filter".
 *
 * Display only: every change goes back to the board through a callback, and
 * the server decides what the filters mean.
 */
export class FilterBar extends Component {
    static template = "kx_dashboard_designer.FilterBar";
    static components = { ConditionEditor, Dropdown, DropdownItem };
    static props = {
        filters: Array,
        activeFilters: Array,
        conditions: Array,
        filterFields: Array,
        skippedConditions: { type: Number, optional: true },
        disabled: { type: Boolean, optional: true },
        onToggle: Function,
        onAddCondition: Function,
        onRemoveCondition: Function,
        onSave: Function,
        onRename: Function,
        onDelete: Function,
    };

    setup() {
        this.state = useState({ editor: false });
    }

    get maxConditions() {
        return MAX_CONDITIONS;
    }

    /**
     * Filters in bar order: each group once, where its first filter sits,
     * holding all of the group's filters; ungrouped and personal filters each
     * on their own.
     */
    get clusters() {
        const clusters = [];
        const byGroup = {};
        for (const filter of this.props.filters) {
            if (filter.group && !filter.personal) {
                if (!byGroup[filter.group]) {
                    byGroup[filter.group] = {
                        key: `group:${filter.group}`,
                        label: filter.group,
                        filters: [],
                    };
                    clusters.push(byGroup[filter.group]);
                }
                byGroup[filter.group].filters.push(filter);
            } else {
                clusters.push({ key: `filter:${filter.id}`, label: "", filters: [filter] });
            }
        }
        return clusters;
    }

    isActive(filter) {
        return this.props.activeFilters.includes(filter.id);
    }

    get brokenTitle() {
        return _t("A field this filter used is no longer offered on this dashboard, so it is skipped.");
    }

    get menuTitle() {
        return _t("Rename or delete your filter");
    }

    get skippedText() {
        return _t(
            "%(count)s condition(s) left out: their field is no longer offered on this dashboard.",
            { count: this.props.skippedConditions }
        );
    }

    addCondition(condition) {
        this.state.editor = false;
        this.props.onAddCondition(condition);
    }
}

/**
 * Name a filter - and, for the dashboard's owner, editors and administrators,
 * offer it to everyone, in a group, on by default.
 */
export class SaveFilterDialog extends Component {
    static template = "kx_dashboard_designer.SaveFilterDialog";
    static components = { Dialog };
    static props = {
        title: String,
        name: { type: String, optional: true },
        canShare: { type: Boolean, optional: true },
        onSave: Function,
        close: Function,
    };

    setup() {
        this.state = useState({
            name: this.props.name || "",
            shared: false,
            group: "",
            defaultActive: false,
            error: "",
        });
        this.nameRef = useRef("name");
        onMounted(() => this.nameRef.el?.focus());
    }

    async confirm() {
        const name = this.state.name.trim();
        if (!name) {
            this.state.error = _t("Give the filter a name.");
            return;
        }
        try {
            await this.props.onSave({
                name,
                shared: Boolean(this.props.canShare && this.state.shared),
                group: this.state.group.trim(),
                defaultActive: this.state.defaultActive,
            });
        } catch (error) {
            this.state.error = error.data?.message || error.message || String(error);
            return;
        }
        this.props.close();
    }
}
