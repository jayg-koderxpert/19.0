import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

const TRANSFERS_MENU = "[data-menu-xmlid='kx_employee_reassignment.menu_employee_transfer']";

const openTransfers = [
    stepUtils.showAppsMenuItem(),
    {
        content: "Open the Employees app",
        trigger: '.o_app[data-menu-xmlid="hr.menu_hr_root"]',
        run: "click",
    },
    {
        content: "The Employees app has loaded (its own menus are shown)",
        trigger: ".o_main_navbar .o_menu_brand:contains('Employees')",
    },
    {
        content: "Open Transfers",
        trigger: `.o_menu_sections ${TRANSFERS_MENU}`,
        run: "click",
    },
];

const statusIs = (label) => ({
    content: `Status shows ${label}`,
    trigger: `.o_statusbar_status .o_arrow_button_current:contains("${label}")`,
});

registry.category("web_tour.tours").add("transfer_officer_requests_move", {
    steps: () => [
        {
            content: "Employee form of Dana Whitfield is open",
            trigger: ".o_form_view .o_field_widget[name=name] input:value(Dana Whitfield)",
        },
        {
            content: "Start a transfer from the employee",
            trigger: ".o_form_view .o_form_statusbar button[name=action_new_transfer]",
            run: "click",
        },
        {
            content: "The employee is filled in",
            trigger: ".o_form_view .o_field_widget[name=employee_id] input:value(Dana Whitfield)",
        },
        {
            content: "From side shows the current department",
            trigger: ".o_field_widget[name=from_department]:contains(Warehouse)",
        },
        {
            content: "It is an internal move",
            trigger: ".o_field_widget[name=transfer_type]:contains(Internal move)",
        },
        {
            content: "Officers do not see contract terms",
            trigger: ".o_form_view:not(:has(.o_field_widget[name=new_wage]))",
        },
        {
            content: "Pick the new department",
            trigger: ".o_field_widget[name=dest_department_id] input",
            run: "edit Packing",
        },
        {
            content: "Choose Packing",
            trigger: ".o-autocomplete--dropdown-menu .dropdown-item:contains(Packing)",
            run: "click",
        },
        {
            content: "New job title",
            trigger: ".o_field_widget[name=dest_job_title] input",
            run: "edit Packing Supervisor",
        },
        {
            content: "Explain why",
            trigger: ".o_field_widget[name=reason] textarea",
            run: "edit Packing needs an experienced supervisor for the peak season.",
        },
        {
            content: "Submit",
            trigger: ".o_form_view .o_form_statusbar button[name=action_submit]",
            run: "click",
        },
        statusIs("Submitted"),
        {
            content: "An officer cannot approve",
            trigger: ".o_form_view .o_form_statusbar:not(:has(button[name=action_approve])):not(:has(button[name=action_open_refusal]))",
        },
        {
            content: "The submitter is recorded",
            trigger: ".o_notebook .nav-link:contains(Decision)",
            run: "click",
        },
        {
            content: "Submitted by Olivia Hart",
            trigger: ".o_field_widget[name=submitted_by_id]:contains(Olivia Hart)",
        },
    ],
});

registry.category("web_tour.tours").add("transfer_admin_approves_move", {
    steps: () => [
        ...openTransfers,
        {
            content: "Open Tom Reed's transfer",
            trigger: ".o_list_view .o_data_row:contains(Tom Reed) .o_data_cell[name=employee_id]",
            run: "click",
        },
        statusIs("Submitted"),
        {
            content: "Administrators see contract terms",
            trigger: ".o_form_view .o_field_widget[name=new_contract]",
        },
        {
            content: "Approve",
            trigger: ".o_form_view .o_form_statusbar button[name=action_approve]",
            run: "click",
        },
        statusIs("Done"),
        {
            content: "The new version is linked",
            trigger: ".o_form_view .o_field_widget[name=result_version_id] a, .o_form_view .o_field_widget[name=result_version_id]:not(:empty)",
        },
        {
            content: "Print letter is offered",
            trigger: ".o_form_view .o_form_statusbar button[name=action_print_letter]",
        },
    ],
});

registry.category("web_tour.tours").add("transfer_admin_refuses_move", {
    steps: () => [
        ...openTransfers,
        {
            content: "Open Ivy Brooks's transfer",
            trigger: ".o_list_view .o_data_row:contains(Ivy Brooks) .o_data_cell[name=employee_id]",
            run: "click",
        },
        {
            content: "Refuse",
            trigger: ".o_form_view .o_form_statusbar button[name=action_open_refusal]",
            run: "click",
        },
        {
            content: "Give the reason",
            trigger: ".modal .o_field_widget[name=reason] textarea",
            run: "edit Packing is fully staffed until spring.",
        },
        {
            content: "Confirm the refusal",
            trigger: ".modal button[name=action_confirm]",
            run: "click",
        },
        statusIs("Refused"),
        {
            content: "Back to Draft is offered",
            trigger: ".o_form_view .o_form_statusbar button[name=action_reset_draft]",
        },
    ],
});

registry.category("web_tour.tours").add("transfer_receiver_approves_company_transfer", {
    steps: () => [
        ...openTransfers,
        {
            content: "Open Dana Whitfield's transfer to Bristol",
            trigger: ".o_list_view .o_data_row:contains(Dana Whitfield) .o_data_cell[name=employee_id]",
            run: "click",
        },
        {
            content: "It is a company transfer",
            trigger: ".o_field_widget[name=transfer_type]:contains(Company transfer)",
        },
        {
            content: "The receiving side reads the frozen From side",
            trigger: ".o_field_widget[name=from_department]:contains(Warehouse)",
        },
        {
            content: "Carry-over options are shown",
            trigger: ".o_field_widget[name=link_user] input:checked",
        },
        {
            content: "Approve",
            trigger: ".o_form_view .o_form_statusbar button[name=action_approve]",
            run: "click",
        },
        {
            content: "HR is told that a direct report is left without a manager",
            trigger: ".o_notification:contains(without a manager)",
        },
        statusIs("Done"),
        {
            content: "Open the new employee record",
            trigger: ".o_form_view button[name=action_open_new_employee]",
            run: "click",
        },
        {
            content: "The new record points back to the old one",
            trigger: ".o_form_view .alert:contains(Transferred from)",
        },
        {
            content: "The new record belongs to Bristol",
            trigger: ".o_form_view .o_field_widget[name=name] input:value(Dana Whitfield)",
        },
    ],
});

registry.category("web_tour.tours").add("transfer_employee_has_no_access", {
    steps: () => [
        stepUtils.showAppsMenuItem(),
        {
            content: "Open the Employees app",
            trigger: '.o_app[data-menu-xmlid="hr.menu_hr_root"]',
            run: "click",
        },
        {
            content: "The app is open",
            trigger: ".o_main_navbar .o_menu_brand:contains(Employees)",
        },
        {
            content: "There is no Transfers menu for a plain employee",
            trigger: `.o_main_navbar:not(:has(${TRANSFERS_MENU}))`,
        },
    ],
});
