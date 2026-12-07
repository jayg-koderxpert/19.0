import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

const tours = registry.category("web_tour.tours");

const openMaintenance = [
    stepUtils.showAppsMenuItem(),
    {
        content: "Open the Maintenance app",
        trigger: '.o_app[data-menu-xmlid="maintenance.menu_maintenance_title"]',
        run: "click",
    },
    {
        content: "The Maintenance app has loaded (its own menus are shown)",
        trigger: ".o_main_navbar .o_menu_brand:contains('Maintenance')",
    },
];

const openRequestsMenu = (item) => [
    {
        content: "Open the Equipment Requests menu",
        trigger: ".o_menu_sections button:contains('Equipment Requests')",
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
    content: `Open the request of ${text}`,
    trigger: `.o_list_view .o_data_row td:contains('${text}')`,
    run: "click",
});

tours.add("equipment_employee_submits_request", {
    url: "/odoo",
    steps: () => [
        ...openMaintenance,
        {
            content: "Open the Equipment Requests menu",
            trigger: ".o_menu_sections button:contains('Equipment Requests')",
            run: "click",
        },
        {
            content: "Employees have no fulfilment or analysis menus",
            trigger: ".dropdown-menu:has(.dropdown-item:contains('My Requests')):not(:has(.dropdown-item:contains('To Fulfil'))):not(:has(.dropdown-item:contains('Analysis')))",
        },
        {
            content: "Go to My Requests",
            trigger: ".dropdown-menu .dropdown-item:contains('My Requests')",
            run: "click",
        },
        {
            content: "Create a request",
            trigger: ".o_control_panel_main_buttons .o_list_button_add",
            run: "click",
        },
        {
            content: "The employee is filled in",
            trigger: ".o_field_widget[name=employee_id] input:value(Daniel Brooks)",
        },
        {
            content: "The approver comes from the reporting line",
            trigger: ".o_field_widget[name=approver_id]:contains('Maya Chen')",
        },
        {
            content: "Needed by",
            trigger: ".o_field_widget[name=date_needed] input",
            run: "edit 12/01/2030",
        },
        {
            content: "Explain why",
            trigger: ".o_field_widget[name=reason] textarea",
            run: "edit Joining the payments squad; my laptop cannot run the test cluster.",
        },
        {
            content: "Add an item",
            trigger: ".o_field_x2many_list_row_add a",
            run: "click",
        },
        {
            content: "Equipment category",
            trigger: ".modal .o_field_widget[name=category_id] input",
            run: "edit Laptops",
        },
        {
            content: "Pick Laptops",
            trigger: ".o-autocomplete--dropdown-item:contains('Laptops')",
            run: "click",
        },
        {
            content: "Details",
            trigger: ".modal .o_field_widget[name=description] input",
            run: "edit 14-inch, 32 GB, Linux",
        },
        {
            content: "Free units are shown",
            trigger: ".modal .o_field_widget[name=availability]:contains('free')",
        },
        {
            content: "Save the item and add another",
            trigger: ".modal .o_form_button_save_new",
            run: "click",
        },
        {
            content: "A fresh item form opens",
            trigger: ".modal .o_form_view:not(:has(.o_field_widget[name=availability])) .o_field_widget[name=kind] input[data-value=equipment]:checked",
        },
        {
            content: "Choose Access / Software",
            trigger: ".modal .o_field_widget[name=kind] input[data-value=access]",
            run: "click",
        },
        {
            content: "The category is no longer asked",
            trigger: ".modal .o_form_view:not(:has(.o_field_widget[name=category_id]))",
        },
        {
            content: "What access",
            trigger: ".modal .o_field_widget[name=description] input",
            run: "edit Design tool seat",
        },
        {
            content: "Save the item",
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        {
            content: "Both items are listed",
            trigger: ".o_field_widget[name=line_ids] .o_data_row:nth-child(2) td:contains('Design tool seat')",
        },
        {
            content: "Submit",
            trigger: ".o_form_view button[name=action_submit]",
            run: "click",
        },
        statusIs("To Approve"),
        {
            content: "The employee cannot approve their own request",
            trigger: ".o_form_view .o_form_statusbar:not(:has(button[name=action_approve]))",
        },
    ],
});

tours.add("equipment_manager_approves_request", {
    url: "/odoo",
    steps: () => [
        ...openMaintenance,
        ...openRequestsMenu("To Approve"),
        openRow("Daniel Brooks"),
        statusIs("To Approve"),
        {
            content: "Approvers do not hand items over",
            trigger: ".o_form_view .o_field_widget[name=line_ids]:not(:has(button[name=action_open_assign]))",
        },
        {
            content: "Approve",
            trigger: ".o_form_view button[name=action_approve]",
            run: "click",
        },
        statusIs("Approved"),
        {
            content: "The decision is recorded",
            trigger: ".o_notebook .nav-link:contains('Decision and Receipt')",
            run: "click",
        },
        {
            content: "Approved by the manager",
            trigger: ".o_field_widget[name=approved_by_id]:contains('Maya Chen')",
        },
    ],
});

tours.add("equipment_manager_refuses_request", {
    url: "/odoo",
    steps: () => [
        ...openMaintenance,
        ...openRequestsMenu("To Approve"),
        openRow("Priya Shah"),
        {
            content: "Refuse",
            trigger: ".o_form_view button[name=action_open_refuse]",
            run: "click",
        },
        {
            content: "Give the reason",
            trigger: ".modal .o_field_widget[name=reason] textarea",
            run: "edit Priya can use the spare monitor in the meeting room.",
        },
        {
            content: "Confirm the refusal",
            trigger: ".modal button[name=action_refuse]",
            run: "click",
        },
        statusIs("Refused"),
    ],
});

tours.add("equipment_it_hands_over", {
    url: "/odoo",
    steps: () => [
        ...openMaintenance,
        ...openRequestsMenu("To Fulfil"),
        openRow("Daniel Brooks"),
        statusIs("Approved"),
        {
            content: "Hand over the laptop",
            trigger: ".o_data_row:has(td:contains('Laptops')) button[name=action_open_assign]",
            run: "click",
        },
        {
            content: "Choose a free unit by serial number",
            trigger: ".modal .o_field_widget[name=equipment_id] input",
            run: "edit QA-LT-1001",
        },
        {
            content: "Pick the unit",
            trigger: ".o-autocomplete--dropdown-item:contains('QA-LT-1001')",
            run: "click",
        },
        {
            content: "Model shown",
            trigger: ".modal .o_field_widget[name=unit_model]:contains('T14 Gen 4')",
        },
        {
            content: "Handover note",
            trigger: ".modal .o_field_widget[name=note] textarea",
            run: "edit Charger and sleeve included.",
        },
        {
            content: "Confirm the handover",
            trigger: ".modal button[name=action_assign]",
            run: "click",
        },
        {
            content: "The laptop line is fulfilled",
            trigger: ".o_data_row:has(td:contains('Laptops')) .o_field_widget[name=state]:contains('Fulfilled')",
        },
        {
            content: "Mark the access as provided",
            trigger: ".o_data_row:has(td:contains('Design tool seat')) button[name=action_open_provided]",
            run: "click",
        },
        {
            content: "Secrets warning",
            trigger: ".modal .alert-warning:contains('Never write passwords')",
        },
        {
            content: "Confirm",
            trigger: ".modal button[name=action_confirm]",
            run: "click",
        },
        statusIs("Delivered"),
        {
            content: "The equipment smart button counts the unit",
            trigger: ".o_form_view button[name=action_view_equipment]:contains('1')",
        },
    ],
});

tours.add("equipment_it_issues_stock", {
    url: "/odoo",
    steps: () => [
        ...openMaintenance,
        ...openRequestsMenu("To Fulfil"),
        openRow("Priya Shah"),
        {
            content: "Stock on hand is shown",
            trigger: ".o_data_row td[name=availability]:contains('on hand')",
        },
        {
            content: "Issue the stock items",
            trigger: ".o_form_view button[name=action_issue_stock]",
            run: "click",
        },
        {
            content: "The transfer is linked",
            trigger: ".o_form_view button[name=action_view_pickings]:contains('1')",
        },
        {
            content: "Nothing left to issue",
            trigger: ".o_form_view .o_form_statusbar:not(:has(button[name=action_issue_stock]))",
        },
        {
            content: "Open the transfer",
            trigger: ".o_form_view button[name=action_view_pickings]",
            run: "click",
        },
        {
            content: "The transfer points back to the equipment request",
            trigger: ".o_form_view .o_field_widget[name=equipment_request_id]:contains('EQR/')",
        },
    ],
});

tours.add("equipment_employee_confirms_receipt", {
    url: "/odoo",
    steps: () => [
        ...openMaintenance,
        ...openRequestsMenu("My Requests"),
        openRow("Delivered"),
        {
            content: "The employee is asked to confirm",
            trigger: ".o_form_view .alert-success:contains('Confirm Receipt')",
        },
        {
            content: "Confirm receipt",
            trigger: ".o_form_view button[name=action_confirm_receipt]",
            run: "click",
        },
        {
            content: "The request shows it was received",
            trigger: ".o_form_view .ribbon:contains('Received')",
        },
        {
            content: "The handover form can be printed",
            trigger: ".o_form_view button[name=action_print_handover]",
        },
    ],
});

tours.add("equipment_admin_sets_policy", {
    url: "/odoo",
    steps: () => [
        ...openMaintenance,
        {
            content: "Open Configuration",
            trigger: ".o_menu_sections button:contains('Configuration')",
            run: "click",
        },
        {
            content: "Open the policy",
            trigger: ".dropdown-menu .dropdown-item:contains('Equipment Request Policy')",
            run: "click",
        },
        {
            content: "Switch manager approval off",
            trigger: ".o_field_widget[name=approval_required] input",
            run: "click",
        },
        {
            content: "Default IT contact",
            trigger: ".o_field_widget[name=default_it_user_id] input",
            run: "edit Ivo",
        },
        {
            content: "Pick Ivo Martins",
            trigger: ".o-autocomplete--dropdown-item:contains('Ivo Martins')",
            run: "click",
        },
        {
            content: "Save",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "Saved",
            trigger: ".o_form_view .o_form_saved",
        },
    ],
});

tours.add("equipment_employee_logs_repair_expense", {
    steps: () => [
        {
            content: "Log a repair expense from the maintenance request",
            trigger: ".o_form_view button[name=action_log_repair_expense]",
            run: "click",
        },
        {
            content: "The expense is pre-filled from the repair",
            trigger: ".o_form_view .o_field_widget[name=name] input:value(Repair of Latitude 5420/QA-LT-0900: Damaged: Latitude 5420)",
        },
        {
            content: "Linked to the maintenance request",
            trigger: ".o_form_view .o_field_widget[name=maintenance_request_id] input:value(Damaged: Latitude 5420)",
        },
        {
            content: "Expense category",
            trigger: ".o_field_widget[name=product_id] input",
            run: "edit Expenses",
        },
        {
            content: "Pick the category",
            trigger: ".o-autocomplete--dropdown-item:contains('Expenses')",
            run: "click",
        },
        {
            content: "Amount",
            trigger: ".o_field_widget[name=total_amount_currency] input",
            run: "edit 85",
        },
        {
            content: "Save",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "Saved as a normal draft expense",
            trigger: ".o_form_view .o_form_saved",
        },
    ],
});
