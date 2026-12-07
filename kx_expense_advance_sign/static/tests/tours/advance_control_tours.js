import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

const openExpensesMenu = (section, item) => [
    stepUtils.showAppsMenuItem(),
    {
        content: "Open the Expenses app",
        trigger: '.o_app[data-menu-xmlid="hr_expense.menu_hr_expense_root"]',
        run: "click",
    },
    {
        content: `Open the ${section} menu`,
        trigger: `.o_menu_sections button:contains('${section}')`,
        run: "click",
    },
    {
        content: `Go to ${item}`,
        trigger: `.dropdown-menu .dropdown-item:contains('${item}')`,
        run: "click",
    },
];

const statusIs = (label) => ({
    content: `Status shows ${label}`,
    trigger: `.o_statusbar_status .o_arrow_button_current:contains("${label}")`,
});

const openRow = (text) => ({
    content: `Open ${text}`,
    trigger: `.o_list_view .o_data_row td:contains('${text}')`,
    run: "click",
});

const closeErrorSaying = (text) => [
    {
        content: `Refused: ${text}`,
        trigger: `.modal .modal-body:contains('${text}')`,
    },
    {
        content: "Close the message",
        trigger: ".modal .modal-footer .btn-primary",
        run: "click",
    },
];

// UC-03 - a team lead approves a report's advance and sends the acknowledgement
registry.category("web_tour.tours").add("advance_sign_lead_approves_and_requests", {
    url: "/odoo",
    steps: () => [
        ...openExpensesMenu("Advances", "To Approve"),
        openRow("Nadia Brennan"),
        statusIs("Submitted"),
        {
            content: "A team lead cannot pay",
            trigger: ".o_form_statusbar:not(:has(button[name=action_pay]))",
        },
        {
            content: "Approve",
            trigger: ".o_form_view button[name=action_approve]",
            run: "click",
        },
        statusIs("Approved"),
        {
            content: "Send the acknowledgement for signature",
            trigger: ".o_form_view button[name=action_request_acknowledgement]",
            run: "click",
        },
        {
            content: "It now waits for Nadia's signature",
            trigger: ".o_field_widget[name=acknowledgement_state]:contains('Waiting for Signature')",
        },
        {
            content: "The button is gone while a request waits",
            trigger: ".o_form_statusbar:not(:has(button[name=action_request_acknowledgement]))",
        },
    ],
});

// UC-08 - payment is refused until the acknowledgement is signed
registry.category("web_tour.tours").add("advance_sign_accountant_blocked", {
    url: "/odoo",
    steps: () => [
        ...openExpensesMenu("Advances", "To Pay"),
        openRow("Nadia Brennan"),
        statusIs("Approved"),
        {
            content: "Try to pay",
            trigger: ".o_form_view button[name=action_pay]",
            run: "click",
        },
        ...closeErrorSaying("signed the advance acknowledgement"),
        statusIs("Approved"),
    ],
});

// UC-09 - once signed, the accountant pays and a settle-by date appears
registry.category("web_tour.tours").add("advance_sign_accountant_pays_signed", {
    url: "/odoo",
    steps: () => [
        ...openExpensesMenu("Advances", "To Pay"),
        openRow("Nadia Brennan"),
        {
            content: "The acknowledgement is signed",
            trigger: ".o_field_widget[name=acknowledgement_state]:contains('Signed')",
        },
        {
            content: "Pay",
            trigger: ".o_form_view button[name=action_pay]",
            run: "click",
        },
        statusIs("Paid"),
        {
            content: "A settle-by date was proposed",
            trigger: ".o_field_widget[name=settle_by_date] button, .o_field_widget[name=settle_by_date] input",
        },
    ],
});

// A Sign user who did not send the request still opens the advance and pays it
registry.category("web_tour.tours").add("advance_sign_sign_user_pays", {
    url: "/odoo",
    steps: () => [
        ...openExpensesMenu("Advances", "To Pay"),
        openRow("Nadia Brennan"),
        {
            content: "The acknowledgement is signed",
            trigger: ".o_field_widget[name=acknowledgement_state]:contains('Signed')",
        },
        {
            content: "Open the Sign request from the smart button",
            trigger: "button[name=action_open_acknowledgement]",
            run: "click",
        },
        ...closeErrorSaying("signed document and its certificate are attached"),
        {
            content: "Settlement tab",
            trigger: ".o_notebook .nav-link:contains('Settlement')",
            run: "click",
        },
        {
            content: "The request is named without opening it",
            trigger: ".o_field_widget[name=acknowledgement_reference]:contains('Advance Acknowledgement')",
        },
        {
            content: "Pay",
            trigger: ".o_form_view button[name=action_pay]",
            run: "click",
        },
        statusIs("Paid"),
    ],
});

// UC-13 - an approver gives a team their advances in one go
registry.category("web_tour.tours").add("advance_sign_allocation", {
    url: "/odoo",
    steps: () => [
        ...openExpensesMenu("Advances", "Advance Allocations"),
        {
            content: "New allocation",
            trigger: ".o_control_panel_main_buttons .o_list_button_add",
            run: "click",
        },
        {
            content: "Purpose",
            trigger: ".o_field_widget[name=purpose] input",
            run: "edit Retail Expo Birmingham",
        },
        {
            content: "Approve them straight away",
            trigger: ".o_field_widget[name=approve_immediately] input",
            run: "click",
        },
        {
            content: "Add a line",
            trigger: ".o_field_widget[name=line_ids] .o_field_x2many_list_row_add a",
            run: "click",
        },
        {
            content: "Employee",
            trigger: ".o_field_widget[name=line_ids] .o_data_row [name=employee_id] input",
            run: "edit Nadia",
        },
        {
            content: "Nadia Brennan",
            trigger: ".o_field_widget[name=line_ids] .o-autocomplete--dropdown-menu li:contains(Nadia Brennan)",
            run: "click",
        },
        {
            content: "Description",
            trigger: ".o_field_widget[name=line_ids] .o_data_row [name=description] input",
            run: "edit Stand and travel",
        },
        {
            content: "Amount",
            trigger: ".o_field_widget[name=line_ids] .o_data_row [name=amount] input",
            run: "edit 450",
        },
        {
            content: "Second line",
            trigger: ".o_field_widget[name=line_ids] .o_field_x2many_list_row_add a",
            run: "click",
        },
        {
            content: "Employee",
            trigger: ".o_field_widget[name=line_ids] .o_data_row:eq(1) [name=employee_id] input",
            run: "edit Tomas",
        },
        {
            content: "Tomas Okafor",
            trigger: ".o_field_widget[name=line_ids] .o-autocomplete--dropdown-menu li:contains(Tomas Okafor)",
            run: "click",
        },
        {
            content: "Description",
            trigger: ".o_field_widget[name=line_ids] .o_data_row:eq(1) [name=description] input",
            run: "edit Stand and travel",
        },
        {
            content: "Amount",
            trigger: ".o_field_widget[name=line_ids] .o_data_row:eq(1) [name=amount] input",
            run: "edit 380",
        },
        {
            content: "Leave the line",
            trigger: ".o_form_sheet .o_field_widget[name=date]",
            run: "click",
        },
        {
            content: "Total",
            trigger: ".o_field_widget[name=amount_total]:contains('830.00')",
        },
        {
            content: "Confirm",
            trigger: ".o_form_view button[name=action_confirm]",
            run: "click",
        },
        {
            content: "Yes, create them",
            trigger: ".modal .modal-footer .btn-primary",
            run: "click",
        },
        statusIs("Confirmed"),
        {
            content: "Two advances were created",
            trigger: "button[name=action_open_advances] .o_stat_value:contains('2')",
        },
    ],
});

// UC-17 - the expense manager sets the policy without the Settings right
registry.category("web_tour.tours").add("advance_sign_policy", {
    url: "/odoo",
    steps: () => [
        ...openExpensesMenu("Configuration", "Advance Policy"),
        openRow("Harbourline"),
        {
            content: "Days to account for an advance",
            trigger: ".o_field_widget[name=settle_days] input",
            run: "edit 21",
        },
        {
            content: "Signature before payment",
            trigger: ".o_field_widget[name=require_signature_before_payment] input",
            run: "click",
        },
        {
            content: "Save",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "Saved",
            trigger: ".o_form_saved",
        },
    ],
});

// UC-22 - closing with money left: the dialog books the cash returned
registry.category("web_tour.tours").add("advance_sign_close_with_return", {
    url: "/odoo",
    steps: () => [
        ...openExpensesMenu("Advances", "Overdue"),
        {
            content: "Show every paid advance, not only overdue ones",
            trigger: ".o_searchview .o_facet_remove",
            run: "click",
        },
        openRow("Nadia Brennan"),
        statusIs("Paid"),
        {
            content: "Close",
            trigger: ".o_form_view button[name=action_mark_settled]",
            run: "click",
        },
        {
            content: "How the balance comes back",
            trigger: ".modal .o_field_widget[name=amount_remaining]:contains('350.00')",
        },
        {
            content: "Returned to the bank journal",
            trigger: ".modal .o_field_widget[name=journal_id] input:value('Bank')",
        },
        {
            content: "Close the advance",
            trigger: ".modal button[name=action_confirm]",
            run: "click",
        },
        statusIs("Settled"),
    ],
});

// UC-05 - the employee cannot open a second advance while one is out
registry.category("web_tour.tours").add("advance_sign_employee_one_open", {
    url: "/odoo",
    steps: () => [
        ...openExpensesMenu("Advances", "My Advance Requests"),
        {
            content: "The employee has no allocation or policy menus",
            trigger: ".o_main_navbar:not(:has(.o_menu_sections button:contains('Configuration')))",
        },
        openRow("Paid"),
        {
            content: "Her signed acknowledgement shows on her advance",
            trigger: ".o_field_widget[name=acknowledgement_state]:contains('Signed')",
        },
        {
            content: "She can neither pay, close nor ask for signatures",
            trigger: ".o_form_statusbar:not(:has(button[name=action_pay])):not(:has(button[name=action_mark_settled])):not(:has(button[name=action_request_acknowledgement]))",
        },
        {
            content: "The settle-by date is read-only for her",
            trigger: ".o_field_widget[name=settle_by_date].o_readonly_modifier",
        },
        {
            content: "Back to the list",
            trigger: ".o_breadcrumb .o_back_button a, .o_breadcrumb li.breadcrumb-item a",
            run: "click",
        },
        {
            content: "Ask for another advance",
            trigger: ".o_control_panel_main_buttons .o_list_button_add",
            run: "click",
        },
        {
            content: "Add a line",
            trigger: ".o_field_widget[name=line_ids] .o_field_x2many_list_row_add a",
            run: "click",
        },
        {
            content: "Description",
            trigger: ".o_field_widget[name=line_ids] .o_data_row [name=description] input",
            run: "edit Taxi to the airport",
        },
        {
            content: "Price",
            trigger: ".o_field_widget[name=line_ids] .o_data_row [name=price_unit] input",
            run: "edit 60",
        },
        {
            content: "Submit",
            trigger: ".o_form_view button[name=action_submit]",
            run: "click",
        },
        ...closeErrorSaying("already has an open advance"),
        statusIs("Draft"),
    ],
});
