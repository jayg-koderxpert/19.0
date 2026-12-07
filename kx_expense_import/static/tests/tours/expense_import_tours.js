import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

const HEADINGS = "Date,Description,Category,Amount,Currency,Employee,Notes";

const openExpenses = () => [
    stepUtils.showAppsMenuItem(),
    {
        content: "Open the Expenses app",
        trigger: '.o_app[data-menu-xmlid="hr_expense.menu_hr_expense_root"]',
        run: "click",
    },
    {
        content: "Wait until the Expenses app is loaded",
        trigger: ".o_menu_brand:contains('Expenses')",
    },
];

const openMenu = (item) => [
    ...openExpenses(),
    {
        content: "Open the My Expenses menu",
        trigger: ".o_menu_sections button:contains('My Expenses')",
        run: "click",
    },
    {
        content: `Go to ${item}`,
        trigger: `.dropdown-menu .dropdown-item:contains('${item}')`,
        run: "click",
    },
];

// Puts a CSV file into the wizard's file field, as choosing it in the file dialog would.
const uploadCsv = (fileName, lines) => [
    {
        content: `Choose ${fileName}`,
        trigger: ".modal .o_field_widget[name=data_file] input[type=file]:not(:visible)",
        run() {
            const input = this.anchor;
            const transfer = new DataTransfer();
            transfer.items.add(new File([lines.join("\n")], fileName, { type: "text/csv" }));
            input.files = transfer.files;
            input.dispatchEvent(new Event("change", { bubbles: true }));
        },
    },
    {
        content: `${fileName} is attached`,
        trigger: `.modal .o_field_widget[name=data_file] input.o_input:value(${fileName})`,
    },
];

const problemListed = (text) => ({
    content: `Problem listed: ${text}`,
    trigger: `.modal .o_field_widget[name=issue_ids] .o_data_row:contains("${text}")`,
});

// UC-02 / UC-03 - an all approver checks a trade-fair file, fixes it, imports and submits it
registry.category("web_tour.tours").add("expense_import_coordinator", {
    url: "/odoo",
    steps: () => [
        ...openMenu("Import from Spreadsheet"),
        ...uploadCsv("lyon_fair_draft.csv", [
            HEADINGS,
            "2026-09-14,Hotel Lyon 2 nights,TRANS & ACC,318.40,EUR,maya.lindqvist@calderfinch.example,Fair week",
            "14th of Sept,Client dinner,FOOD,86.50,EUR,Jonas Weber,",
            "2026-09-16,Stand furniture,Gadgets,120,,Priya Nair,",
        ]),
        {
            content: "Check the file only",
            trigger: ".modal button[name=action_check]",
            run: "click",
        },
        {
            content: "Nothing was imported",
            trigger: ".modal .alert-danger:contains('Nothing was imported')",
        },
        problemListed("Not a date"),
        problemListed("No expense category with this reference or name"),
        ...uploadCsv("lyon_fair.csv", [
            HEADINGS,
            "2026-09-14,Hotel Lyon 2 nights,TRANS & ACC,318.40,EUR,maya.lindqvist@calderfinch.example,Fair week",
            "2026-09-15,Client dinner,FOOD,86.50,EUR,Jonas Weber,",
            "2026-09-16,Stand furniture,TRANS & ACC,120,,Priya Nair,",
        ]),
        {
            content: "Name the batch",
            trigger: ".modal .o_field_widget[name=batch_title] input",
            run: "edit Lyon trade fair",
        },
        {
            content: "Import",
            trigger: ".modal button[name=action_import]",
            run: "click",
        },
        {
            content: "The import batch opens",
            trigger: ".o_form_view .o_field_widget[name=name] input:value(Lyon trade fair)",
        },
        {
            content: "Three expenses in the batch",
            trigger: ".o_form_view .oe_stat_button:contains('3')",
        },
        {
            content: "Status is Draft",
            trigger: ".o_statusbar_status .o_arrow_button_current:contains('Draft')",
        },
        {
            content: "Submit the expenses",
            trigger: ".o_form_view button[name=action_submit_expenses]",
            run: "click",
        },
        {
            content: "Status is In Progress",
            trigger: ".o_statusbar_status .o_arrow_button_current:contains('In Progress')",
        },
        {
            content: "The expenses are submitted",
            trigger: ".o_field_widget[name=expense_ids] .o_data_row:contains('Submitted')",
        },
    ],
});

// UC-05 / UC-08 - an employee imports her own and her trainee's expenses, then undoes it
registry.category("web_tour.tours").add("expense_import_employee", {
    url: "/odoo",
    steps: () => [
        ...openExpenses(),
        {
            content: "Import from the My Expenses list",
            trigger: ".o_control_panel button:contains('Import Spreadsheet')",
            run: "click",
        },
        ...uploadCsv("card_statement.csv", [
            HEADINGS,
            "2026-09-21,Train to Leeds,TRANS & ACC,64.20,,,",
            "2026-09-21,Trainee lunch,FOOD,18.90,,Leo Brandt,",
        ]),
        {
            content: "Import",
            trigger: ".modal button[name=action_import]",
            run: "click",
        },
        {
            content: "Two expenses in the batch",
            trigger: ".o_form_view .oe_stat_button:contains('2')",
        },
        {
            content: "Undo the import",
            trigger: ".o_form_view button[name=action_undo_import]",
            run: "click",
        },
        {
            content: "Confirm",
            trigger: ".modal-footer .btn-primary",
            run: "click",
        },
        {
            content: "Back on the batch list, now empty",
            trigger: ".o_action_manager .o_view_nocontent:contains('No import batch yet')",
        },
    ],
});

// UC-06 - a team approver is refused for someone outside the team
registry.category("web_tour.tours").add("expense_import_team_refused", {
    url: "/odoo",
    steps: () => [
        ...openMenu("Import from Spreadsheet"),
        ...uploadCsv("team_taxis.csv", [
            HEADINGS,
            "2026-09-22,Taxi to the client,TRANS & ACC,31.00,,Maya Lindqvist,",
            "2026-09-22,Taxi to the depot,TRANS & ACC,27.00,,Greta Holm,",
        ]),
        {
            content: "Import",
            trigger: ".modal button[name=action_import]",
            run: "click",
        },
        problemListed("You may not record expenses for Greta Holm"),
        {
            content: "Maya's row is fine",
            trigger: ".modal .o_field_widget[name=issue_ids]:not(:has(.o_data_row:contains('Maya')))",
        },
        {
            content: "Close",
            trigger: ".modal button.btn-secondary:contains('Close')",
            run: "click",
        },
        {
            content: "The window is closed",
            trigger: "body:not(:has(.modal))",
        },
    ],
});

// UC-11 - a user with no employee record is told why the import is not available
registry.category("web_tour.tours").add("expense_import_no_employee", {
    url: "/odoo",
    steps: () => [
        ...openMenu("Import from Spreadsheet"),
        {
            content: "The reason is shown",
            trigger: ".modal .alert-warning:contains('not linked to an employee')",
        },
        {
            content: "No import buttons",
            trigger: ".modal .modal-footer:not(:has(button[name=action_import])):not(:has(button[name=action_check]))",
        },
    ],
});

// UC-09 - the expense administrator undoes a batch somebody else imported
registry.category("web_tour.tours").add("expense_import_admin_undo", {
    url: "/odoo",
    steps: () => [
        ...openMenu("Import Batches"),
        {
            content: "Open Maya's batch",
            trigger: ".o_list_view .o_data_row td:contains('Card statement September')",
            run: "click",
        },
        {
            content: "Imported by Maya",
            trigger: ".o_form_view .o_field_widget[name=user_id]:contains('Maya Lindqvist')",
        },
        {
            content: "Undo the import",
            trigger: ".o_form_view button[name=action_undo_import]",
            run: "click",
        },
        {
            content: "Confirm",
            trigger: ".modal-footer .btn-primary",
            run: "click",
        },
        {
            content: "Only Jonas's batch is left",
            trigger: ".o_list_view:not(:has(td:contains('Card statement September'))) .o_data_row td:contains('Jonas receipts')",
        },
    ],
});
