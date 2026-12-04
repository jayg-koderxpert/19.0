import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";
import { stepUtils } from "@web_tour/tour_utils";

const openEmployees = () => [
    stepUtils.showAppsMenuItem(),
    {
        content: "Open the Employees app",
        trigger: '.o_app[data-menu-xmlid="hr.menu_hr_root"]',
        run: "click",
    },
    {
        content: "Wait until the Employees app is loaded",
        trigger: ".o_menu_brand:contains('Employees')",
    },
];

const openPhotoImports = () => [
    ...openEmployees(),
    {
        content: "Open Photo Imports",
        trigger: ".o_menu_sections .o_nav_entry:contains('Photo Imports')",
        run: "click",
    },
    {
        content: "The list of photo imports is shown",
        trigger: ".o_breadcrumb:contains('Photo Imports')",
    },
];

const chooseOption = (field, label) => [
    {
        content: `Open ${field}`,
        trigger: `.o_field_widget[name=${field}] .o_select_menu_toggler`,
        run: "click",
    },
    {
        content: `Choose ${label}`,
        trigger: `.o_select_menu_item:contains('${label}')`,
        run: "click",
    },
    {
        content: `${label} is chosen`,
        trigger: `.o_field_widget[name=${field}] input:value(${label})`,
    },
];

// Puts a file into a binary field, as choosing it in the file dialog would.
const putFile = (field, fileName, makeFile) => [
    {
        content: `Choose ${fileName}`,
        trigger: `.o_field_widget[name=${field}] input[type=file]:not(:visible)`,
        async run() {
            const file = await makeFile();
            const transfer = new DataTransfer();
            transfer.items.add(file);
            this.anchor.files = transfer.files;
            this.anchor.dispatchEvent(new Event("change", { bubbles: true }));
        },
    },
    {
        content: `${fileName} is attached`,
        trigger: `.o_field_widget[name=${field}] input.o_input:value(${fileName})`,
    },
];

// Reads a file the test prepared as an attachment of the tour user.
const fileFromAttachment = (name, type) => async () => {
    const [attachment] = await rpc("/web/dataset/call_kw/ir.attachment/search_read", {
        model: "ir.attachment",
        method: "search_read",
        args: [[["name", "=", name]], ["id"]],
        kwargs: {},
    });
    const response = await fetch(`/web/content/${attachment.id}`);
    return new File([await response.blob()], name, { type });
};

const lineRow = (field, text, status) => ({
    content: `${text}: ${status}`,
    trigger: `.o_field_widget[name=${field}] .o_data_row:contains("${text}"):contains("${status}")`,
});

const confirmDialog = () => ({
    content: "Confirm",
    trigger: ".modal-footer .btn-primary",
    run: "click",
});

// UC-01 / UC-02 / UC-04: an HR officer starts from the employee list, checks a
// ZIP named by badge ID, reviews the lines and the photo cards, and applies it
registry.category("web_tour.tours").add("photo_import_officer_zip", {
    url: "/odoo",
    steps: () => [
        ...openEmployees(),
        {
            content: "Switch the employees to the list",
            trigger: ".o_switch_view.o_list",
            run: "click",
        },
        {
            content: "Select an employee",
            trigger: ".o_list_view .o_data_row:first .o_list_record_selector input",
            run: "click",
        },
        {
            content: "Open the Actions menu",
            trigger: ".o_cp_action_menus button:contains('Actions')",
            run: "click",
        },
        {
            content: "Import Photos",
            trigger: ".o-dropdown--menu .o_menu_item:contains('Import Photos')",
            run: "click",
        },
        {
            content: "A new photo import opens",
            trigger: ".o_form_view .o_field_widget[name=source]",
        },
        {
            content: "Open the photo sources",
            trigger: ".o_field_widget[name=source] .o_select_menu_toggler",
            run: "click",
        },
        {
            content: "An officer is offered the upload sources only",
            trigger: ".o_select_menu_item:contains('Spreadsheet + ZIP')",
        },
        {
            content: "No web addresses, no server folder",
            trigger: "body:not(:has(.o_select_menu_item:contains('web addresses'))):not(:has(.o_select_menu_item:contains('server folder')))",
        },
        {
            content: "Keep ZIP of photos",
            trigger: ".o_select_menu_item:contains('ZIP of photos')",
            run: "click",
        },
        ...putFile("zip_file", "badge_day.zip", fileFromAttachment("badge_day.zip", "application/zip")),
        {
            content: "Check",
            trigger: ".o_form_view button[name=action_check]",
            run: "click",
        },
        {
            content: "The import is checked",
            trigger: ".o_statusbar_status button[aria-checked=true]:contains('Checked')",
        },
        lineRow("line_ids", "HLB1001.jpg", "Ready"),
        lineRow("line_ids", "HLB1003.jpg", "Has a Photo"),
        lineRow("line_ids", "HLB9999.jpg", "No Match"),
        lineRow("line_ids", "notes.txt", "Invalid Photo"),
        {
            content: "Open the Problems tab",
            trigger: ".o_notebook .nav-link:contains('Problems')",
            run: "click",
        },
        lineRow("problem_line_ids", "HLB9999.jpg", "No Match"),
        {
            content: "Open the photo cards",
            trigger: "button[name=action_open_photo_cards]",
            run: "click",
        },
        {
            content: "Ana Lopez's card",
            trigger: ".o_kanban_record:contains('Ana Lopez'):contains('Ready')",
        },
        {
            content: "Back to the import",
            trigger: ".o_breadcrumb .o_back_button a, .breadcrumb-item.o_back_button",
            run: "click",
        },
        {
            content: "Apply",
            trigger: ".o_form_view button[name=action_apply]",
            run: "click",
        },
        confirmDialog(),
        {
            content: "The updated employee is listed",
            trigger: ".o_kanban_record:contains('Ana Lopez')",
        },
        {
            content: "Only the updated employee",
            trigger: ".o_breadcrumb:contains('Employees updated by')",
        },
    ],
});

// UC-08 / UC-09 / UC-10: an HR administrator imports from web addresses
// (enabled by the system administrator), one address is refused, applies and undoes
registry.category("web_tour.tours").add("photo_import_admin_web", {
    url: "/odoo",
    steps: () => [
        ...openPhotoImports(),
        {
            content: "New photo import",
            trigger: ".o_list_button_add",
            run: "click",
        },
        ...chooseOption("source", "Spreadsheet with web addresses"),
        ...chooseOption("match_key", "Work Email"),
        {
            content: "The safety note for web addresses is shown",
            trigger: ".alert-warning:contains('Addresses inside your own network are refused')",
        },
        ...putFile("sheet_file", "team_photos.csv", async () => new File([[
            "Work Email,Photo web address (https)",
            "ana.lopez@harbourline.example,https://photos.example.com/staff/ana.jpg",
            "ben.carter@harbourline.example,https://intranet.example.com/ben.jpg",
        ].join("\n")], "team_photos.csv", { type: "text/csv" })),
        {
            content: "Check",
            trigger: ".o_form_view button[name=action_check]",
            run: "click",
        },
        lineRow("line_ids", "https://photos.example.com/staff/ana.jpg", "Ready"),
        lineRow("line_ids", "https://intranet.example.com/ben.jpg", "Address not allowed"),
        {
            content: "Apply",
            trigger: ".o_form_view button[name=action_apply]",
            run: "click",
        },
        confirmDialog(),
        {
            content: "Ana Lopez was updated",
            trigger: ".o_kanban_record:contains('Ana Lopez')",
        },
        {
            content: "Back to the import",
            trigger: ".o_breadcrumb .o_back_button a, .breadcrumb-item.o_back_button",
            run: "click",
        },
        lineRow("line_ids", "https://photos.example.com/staff/ana.jpg", "Applied"),
        {
            content: "Restore Previous Photos",
            trigger: ".o_form_view button[name=action_restore]",
            run: "click",
        },
        confirmDialog(),
        {
            content: "The import is restored",
            trigger: ".o_statusbar_status button[aria-checked=true]:contains('Restored')",
        },
        lineRow("line_ids", "https://photos.example.com/staff/ana.jpg", "Restored"),
    ],
});

// UC-11: the system administrator switches web addresses on, with a host list
registry.category("web_tour.tours").add("photo_import_settings", {
    url: "/odoo/action-hr.hr_config_settings_action",
    steps: () => [
        {
            content: "The photo import block is in the Employees settings",
            trigger: "#employee_photo_web_setting",
        },
        {
            content: "The server folder is shown, not editable",
            trigger: "#employee_photo_folder_setting:contains('employee_photo_import_folder'):contains('Not set')",
        },
        {
            content: "Allow web addresses",
            trigger: "#employee_photo_web_setting .o_field_boolean input",
            run: "click",
        },
        {
            content: "Allowed hosts",
            trigger: "#employee_photo_web_setting .o_field_widget[name=employee_photo_allowed_hosts] input",
            run: "edit photos.example.com",
        },
        {
            content: "Save",
            trigger: ".o_form_button_save",
            run: "click",
            expectUnloadPage: true,
        },
        {
            content: "The setting stays on after the reload",
            trigger: "#employee_photo_web_setting .o_field_boolean input:checked",
        },
    ],
});

// UC-14: an employee without HR rights has no Photo Imports menu
registry.category("web_tour.tours").add("photo_import_no_hr_rights", {
    url: "/odoo",
    steps: () => [
        ...openEmployees(),
        {
            content: "The Directory is there",
            trigger: ".o_menu_sections .o_nav_entry:contains('Directory')",
        },
        {
            content: "No Photo Imports menu",
            trigger: ".o_menu_sections:not(:has(:contains('Photo Imports')))",
        },
    ],
});
