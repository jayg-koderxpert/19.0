import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

/**
 * 1.1.0 step D4 - the widget form, opened from a dashboard:
 *
 * - it opens as an extra-large dialog and shows one field per line, so the
 *   model, group-by and date pickers show their whole value and the domain
 *   editor's "Match all of the following rules:" stays on one line;
 * - choosing List opens the Columns tab by itself, and the preview says that
 *   a column is to be added there.
 *
 * Run AS the owning designer, Community and Enterprise: wait for the app name
 * in .o_menu_brand, no home-menu selectors.
 */

const tours = registry.category("web_tour.tours");
const card = (title) => `.o_dashboard_designer_widget:has(.o_dashboard_designer_widget_title:contains('${title}'))`;

/** The picker shows `part` and its whole text fits in a box at least 300 px wide. */
const shownWhole = (name, part) => ({
    content: `${name} shows its whole value`,
    trigger: `.modal .o_field_widget[name=${name}] input:value(${part})`,
    run({ anchor }) {
        if (anchor.clientWidth < 300) {
            throw new Error(`${name} is ${anchor.clientWidth} px wide, under 300`);
        }
        if (anchor.scrollWidth > anchor.clientWidth) {
            throw new Error(
                `${name} "${anchor.value}" needs ${anchor.scrollWidth} px, has ${anchor.clientWidth}`
            );
        }
    },
});

/**
 * `element` is laid out on one line: one line of text, or of 24 px controls,
 * is about 23 px high; a second line doubles it.
 */
const oneLine = (element, what) => {
    const height = element.getBoundingClientRect().height;
    const line = parseFloat(getComputedStyle(element).lineHeight) || 21;
    if (height > Math.max(line, 24) * 1.5) {
        throw new Error(`${what} wraps: ${Math.round(height)} px high`);
    }
};

tours.add("dashboard_designer_d4_widget_form_tour", {
    steps: () => [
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
        {
            content: "Open the Contacts by country card's menu",
            trigger: `${card("Contacts by country")} .o_dashboard_designer_widget_menu`,
            run: "click",
        },
        {
            content: "Edit",
            trigger: ".dropdown-menu .o_dashboard_designer_widget_edit",
            run: "click",
        },
        {
            content: "The widget form is open",
            trigger: ".modal .o_field_widget[name=name] input:value(Contacts by country)",
        },
        {
            content: "It is an extra-large dialog",
            trigger: ".modal .modal-dialog.modal-xl",
        },
        shownWhole("model_id", "res.partner"),
        shownWhole("group_field_id", "country_id"),
        shownWhole("date_field_id", "write_date"),
        {
            content: "The domain editor runs the whole width of the form",
            trigger: ".modal .o_field_widget[name=domain] .o_tree_editor_condition",
            run({ anchor }) {
                const editor = anchor.closest(".o_field_widget[name=domain]");
                if (editor.getBoundingClientRect().width < 450) {
                    throw new Error(
                        `The domain editor is ${Math.round(editor.getBoundingClientRect().width)} px wide`
                    );
                }
                const match = editor.querySelector(".o_tree_editor_connector > div");
                const text = match.textContent.replace(/\s+/g, " ").trim();
                if (!/^Match\s*all\s*of the following rules:$/.test(text)) {
                    throw new Error(`Unexpected heading: ${text}`);
                }
                oneLine(match, '"Match all of the following rules:"');
                oneLine(anchor, "The rule");
            },
        },
        {
            content: "The preview draws the chart beside the settings",
            trigger: ".modal .o_dashboard_designer_widget_preview canvas",
            run({ anchor }) {
                const settings = document.querySelector(".modal .o_dashboard_designer_settings");
                const preview = anchor.closest(".o_dashboard_designer_preview_column");
                const left = settings.getBoundingClientRect();
                const right = preview.getBoundingClientRect();
                if (right.left < left.right - 1) {
                    throw new Error("The preview is not beside the settings");
                }
            },
        },
        {
            content: "Look at the Appearance tab first",
            trigger: ".modal .o_notebook .nav-link:contains('Appearance')",
            run: "click",
        },
        {
            content: "Appearance is open",
            trigger: ".modal .o_notebook .nav-link.active:contains('Appearance')",
        },
        {
            content: "Shown As",
            trigger: ".modal .o_field_widget[name=kind] input",
            run: "click",
        },
        {
            content: "List",
            trigger: ".o_select_menu_item:contains('List')",
            run: "click",
        },
        {
            content: "The Columns tab opened by itself",
            trigger: ".modal .o_notebook .nav-link.active:contains('Columns')",
        },
        {
            content: "The preview says where to add a column",
            trigger:
                ".modal .o_dashboard_designer_widget_preview .o_dashboard_designer_widget_error:contains('Add at least one column on the Columns tab below')",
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
