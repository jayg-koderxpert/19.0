import { patch } from "@web/core/utils/patch";
import { ModelFieldSelector } from "@web/core/model_field_selector/model_field_selector";
import { ModelFieldSelectorPopover } from "@web/core/model_field_selector/model_field_selector_popover";

/**
 * Backspace in the widget form's domain editor (1.1.13).
 *
 * In the field picker of a rule ("Salesperson > Sales Order > ID"), with the
 * search box empty, Backspace takes the last field off the path - one level
 * per press, the step Odoo's left arrow already takes. Once the path is down
 * to its first field, one more Backspace removes the whole rule: the rule's
 * own trash button is pressed, so the rule editor removes it its own way.
 *
 * Only for the domain of a dashboard widget (inside .o_dashboard_designer_domain):
 * the picker gets the extra key only when it is opened from there, and every
 * other domain editor in Odoo keeps its own keys.
 */

export const BACKSPACE_SCOPE = ".o_dashboard_designer_domain";

patch(ModelFieldSelectorPopover, {
    props: {
        ...ModelFieldSelectorPopover.props,
        onEmptyBackspace: { type: Function, optional: true },
    },
});

patch(ModelFieldSelectorPopover.prototype, {
    async onInputKeydown(ev) {
        if (
            ev.key === "Backspace" &&
            this.props.onEmptyBackspace &&
            !ev.target.value &&
            !(ev.ctrlKey || ev.metaKey || ev.altKey || ev.shiftKey)
        ) {
            ev.preventDefault();
            ev.stopPropagation();
            if (this.state.page?.previousPage) {
                this.goToPreviousPage();
            } else {
                this.props.onEmptyBackspace();
            }
            return;
        }
        return super.onInputKeydown(ev);
    },
});

patch(ModelFieldSelector.prototype, {
    setup() {
        super.setup(...arguments);
        // The popover is opened by the core openPopover(); its props get one
        // more entry when the picker belongs to a dashboard widget's domain.
        const open = this.popover.open;
        this.popover.open = (target, props) => {
            const inScope = !this.props.readonly && target?.closest?.(BACKSPACE_SCOPE);
            return open(
                target,
                inScope ? { ...props, onEmptyBackspace: () => this.removeRuleOf(target) } : props
            );
        };
    },

    /** The rule this picker edits goes, as if its trash button were clicked. */
    removeRuleOf(target) {
        const trash = target
            .closest(".o_tree_editor_node")
            ?.querySelector(".o_tree_editor_node_control_panel .fa-trash")
            ?.closest("button");
        // Nothing to write back on close: the rule is going.
        this.newPath = null;
        this.popover.close();
        trash?.click();
    },
});
