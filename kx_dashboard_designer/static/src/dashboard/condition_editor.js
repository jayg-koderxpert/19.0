import { Component, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { serializeDate } from "@web/core/l10n/dates";
import { SelectMenu } from "@web/core/select_menu/select_menu";
import { DateTimeInput } from "@web/core/datetime/datetime_input";
import { parseFloat as parseNumber } from "@web/views/fields/parsers";

/** How each operator the server allows reads in the editor. */
export const OPERATOR_LABELS = {
    contains: _t("contains"),
    is: _t("is"),
    is_not: _t("is not"),
    set: _t("is set"),
    "=": "=",
    "!=": "≠",
    ">": ">",
    ">=": "≥",
    "<": "<",
    "<=": "≤",
    before: _t("before"),
    after: _t("after"),
    between: _t("between"),
};

const NUMBER_TYPES = ["integer", "float", "monetary"];
const DATE_TYPES = ["date", "datetime"];

/**
 * "Add condition": one of the fields the designer exposed, an operator its
 * type allows, and a value.
 *
 * The reader never types a domain and never names a field: the editor sends
 * `{field_ref, operator, value}` and the server checks every part against the
 * dashboard's own filterable fields. Records offered for a many2one come from
 * a name search *as the reader*, so only records they can see are choices.
 */
export class ConditionEditor extends Component {
    static template = "kx_dashboard_designer.ConditionEditor";
    static components = { SelectMenu, DateTimeInput };
    static props = {
        fields: Array,
        onAdd: Function,
        onCancel: { type: Function, optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.state = useState({
            fieldId: this.props.fields[0]?.id || false,
            operator: false,
            value: "",
            dateFrom: false,
            dateTo: false,
            recordChoices: [],
            error: "",
        });
        this.reset();
    }

    get field() {
        return this.props.fields.find((field) => field.id === this.state.fieldId) || null;
    }

    get isNumber() {
        return NUMBER_TYPES.includes(this.field?.type);
    }

    get isDate() {
        return DATE_TYPES.includes(this.field?.type);
    }

    get needsValue() {
        return this.state.operator !== "set";
    }

    get placeholders() {
        return { search: _t("Search..."), from: _t("From"), to: _t("To") };
    }

    operatorLabel(operator) {
        return OPERATOR_LABELS[operator] || operator;
    }

    /** A fresh operator and value, for the field just chosen. */
    reset() {
        const field = this.field;
        this.state.operator = field?.operators[0] || false;
        this.state.value = field?.type === "selection" ? field.selection?.[0]?.[0] || "" : "";
        if (field?.type === "boolean") {
            this.state.value = "true";
        }
        this.state.dateFrom = false;
        this.state.dateTo = false;
        this.state.recordChoices = [];
        this.state.error = "";
    }

    onField(event) {
        this.state.fieldId = parseInt(event.target.value, 10);
        this.reset();
    }

    onOperator(event) {
        this.state.operator = event.target.value;
        this.state.error = "";
    }

    async searchRecords(text) {
        const field = this.field;
        if (!field?.relation) {
            return;
        }
        // Only the latest search counts: an answer to an earlier keystroke
        // arriving late must not replace the choices of the current one.
        const token = (this.searchToken = (this.searchToken || 0) + 1);
        try {
            const found = await this.orm.call(field.relation, "name_search", [], {
                name: text || "",
                limit: 8,
            });
            if (token !== this.searchToken) {
                return;
            }
            this.state.recordChoices = found.map(([id, name]) => ({
                value: id,
                label: name || String(id),
            }));
        } catch {
            // Somebody who cannot read the related model gets no choices -
            // and so cannot pick a record they could not see anyway.
            this.state.recordChoices = [];
        }
    }

    onRecord(value) {
        this.state.value = value || "";
    }

    /** `{field_ref, operator, value}`, or null with the reason in `error`. */
    buildCondition() {
        const field = this.field;
        const operator = this.state.operator;
        if (!field || !operator) {
            return null;
        }
        const condition = { field_ref: field.id, operator };
        if (operator === "set") {
            return condition;
        }
        const value = this.state.value;
        if (field.type === "char") {
            if (!String(value).trim()) {
                this.state.error = _t("Type something to look for.");
                return null;
            }
            condition.value = String(value).trim();
        } else if (field.type === "selection") {
            condition.value = value;
        } else if (field.type === "boolean") {
            condition.value = value === true || value === "true";
        } else if (field.type === "many2one") {
            if (!value) {
                this.state.error = _t("Choose a record.");
                return null;
            }
            condition.value = value;
        } else if (this.isNumber) {
            // Read the way every number field reads, in the user's language:
            // "2,5" where a comma is the decimal separator.
            let number;
            try {
                number = String(value).trim() === "" ? NaN : parseNumber(String(value));
            } catch {
                number = NaN;
            }
            if (Number.isNaN(number)) {
                this.state.error = _t("Enter a number.");
                return null;
            }
            if (field.type === "integer" && !Number.isInteger(number)) {
                this.state.error = _t("Enter a whole number.");
                return null;
            }
            condition.value = number;
        } else if (this.isDate) {
            if (operator === "between") {
                if (!this.state.dateFrom || !this.state.dateTo) {
                    this.state.error = _t("Choose both dates.");
                    return null;
                }
                const from = serializeDate(this.state.dateFrom);
                const to = serializeDate(this.state.dateTo);
                if (from > to) {
                    this.state.error = _t("The first date is after the second.");
                    return null;
                }
                condition.value = [from, to];
            } else {
                if (!this.state.dateFrom) {
                    this.state.error = _t("Choose a date.");
                    return null;
                }
                condition.value = serializeDate(this.state.dateFrom);
            }
        }
        return condition;
    }

    get label() {
        const field = this.field;
        if (!field) {
            return "";
        }
        return `${field.name} ${this.operatorLabel(this.state.operator)}`;
    }

    add() {
        this.state.error = "";
        const condition = this.buildCondition();
        if (condition) {
            this.props.onAdd(condition);
        }
    }
}
