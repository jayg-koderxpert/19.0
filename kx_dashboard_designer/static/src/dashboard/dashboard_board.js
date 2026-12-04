import {
    Component,
    onMounted,
    onWillStart,
    onWillUnmount,
    useExternalListener,
    useRef,
    useState,
} from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";
import { browser } from "@web/core/browser/browser";
import { download } from "@web/core/network/download";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { deserializeDate, serializeDate } from "@web/core/l10n/dates";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { DateTimeInput } from "@web/core/datetime/datetime_input";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { FormViewDialog } from "@web/views/view_dialogs/form_view_dialog";
import { useSetupAction } from "@web/search/action_hook";
import { SIZES } from "@web/core/ui/ui_service";
import { WidgetCard } from "./widget_card";
import { FilterBar, SaveFilterDialog } from "./filter_bar";
import { memory } from "./format";
import {
    clampItem,
    cloneLayout,
    compactUpLeft,
    fillVacated,
    firstFreeCell,
    limitsFor,
    moveItem,
    swapCandidate,
    swapItems,
    resolveOnLoad,
    sameLayout,
} from "./layout_engine";
import { DashboardSideMenu } from "./side_menu";
import { SideMenuIcon } from "./side_menu_icon";
import { AppearancePanel } from "./appearance_panel";
import {
    appearance,
    appearanceBus,
    forgetBoards,
    overriddenIds,
    resolveColour,
} from "./appearance_store";
import { applyDashboardAppearance } from "./apply_appearance";
import { LayoutManager } from "./layout_manager";
import { ThemeManager } from "./theme_manager";

/** Settings of dashboards deleted elsewhere are cleared once per page load. */
let staleSettingsChecked = false;

const { DateTime } = luxon;

/** The width of the grid, in columns. Twelve, for the same reason bootstrap is. */
const COLUMNS = 12;
/** One grid row, in pixels: grid-auto-rows in dashboard.scss. */
const ROW_HEIGHT = 40;
/** How long a pushed or dropped card takes to glide to its cell. */
const GLIDE_MS = 150;
/** Undo steps kept while arranging. */
const HISTORY_LIMIT = 50;
/** How close to the top or bottom edge the pointer scrolls the page. */
const SCROLL_EDGE = 56;

function reducedMotion() {
    try {
        return browser.matchMedia("(prefers-reduced-motion: reduce)").matches;
    } catch {
        return false;
    }
}

/** Charts share one set of size limits (layout_engine.js). */
function isChartKind(kind) {
    return !["tile", "kpi", "list"].includes(kind);
}

/** The client action this screen is registered as. */
const TAG = "kx_dashboard_designer.board";

const SECTION_LABELS = {
    mine: _t("Mine"),
    shared: _t("Shared with me"),
    everyone: _t("Everyone"),
    other: _t("Other dashboards"),
};

function gcd(a, b) {
    return b ? gcd(b, a % b) : a;
}

export class DashboardBoard extends Component {
    static template = "kx_dashboard_designer.DashboardBoard";
    static components = {
        WidgetCard,
        Dropdown,
        DropdownItem,
        DateTimeInput,
        FilterBar,
        DashboardSideMenu,
        SideMenuIcon,
        AppearancePanel,
    };
    static props = { ...standardActionServiceProps };
    // Full screen: Odoo's top bar is hidden here and the dashboard's own menu
    // carries everything it held (side_menu.js). Read by the action service
    // for every client action with this tag, however it is opened.
    static target = "fullscreen";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.dialog = useService("dialog");
        this.ui = useState(useService("ui"));

        this.boardId =
            this.props.action.params?.board_id || this.props.action.context?.board_id;

        this.state = useState({
            loading: true,
            editing: false,
            dirty: false,
            board: null,
            period: null,
            dateFrom: null,
            dateTo: null,
            activeFilters: [],
            conditions: [],
            // Cross-filtering (1.1.15): one selection per widget - groups
            // clicked on a chart or a pivot table, values picked in a slicer.
            selections: {},
            skippedConditions: 0,
            drills: {},
            error: null,
            nothingShared: false,
            canDesign: false,
            switcher: [],
            updatedAt: null,
            pages: {},
            appearanceOpen: false,
            // The dashed cell a card being dragged or resized will land in.
            dragPlaceholder: null,
            // During a pending swap: the dragged block's old cell, where the
            // other block will go.
            swapGhost: null,
            canUndo: false,
            canRedo: false,
            // Read out by screen readers after a keyboard move.
            announce: "",
        });

        // Appearance: the managers own the colours and the menu position; the
        // dashboard only tells them when it is on screen and re-renders when
        // the choices change. The theme goes on before the first render, so
        // the first frame already has the reader's colours - no flash of the
        // default theme.
        this.appearance = useState(appearance);
        this.rootRef = useRef("root");
        this.appearanceButtonRef = useRef("appearanceButton");
        ThemeManager.activate();
        // A dashboard named by the menu, the switcher or the link: its own
        // appearance, before the first render. "My Dashboards" names none and
        // applies it in start(), once it knows which one it opens - still
        // before the first render, which waits for start().
        if (this.boardId) {
            applyDashboardAppearance(this.boardId);
        }
        // Another tab saved new settings: follow them.
        useBus(appearanceBus, "SETTINGS_REPLACED", () =>
            applyDashboardAppearance(appearance.activeId)
        );
        onMounted(() => LayoutManager.attach(this.rootRef.el));
        onWillUnmount(() => {
            ThemeManager.deactivate();
            LayoutManager.detach(this.rootRef.el);
        });

        // Whether the reader has chosen filters on this dashboard. Until they
        // have, the server applies the ones that are on by default.
        this.filtersChosen = false;
        this.timer = null;
        this.inFlight = false;
        this.refreshedAt = {};
        this.arrangedFrom = null;
        this.compactFrom = null;
        this.history = { past: [], future: [] };
        this.drag = null;
        // Ctrl+Z / Ctrl+Y while arranging.
        useExternalListener(window, "keydown", (ev) => this.onArrangeShortcut(ev));

        useSetupAction({
            beforeLeave: () => this.beforeLeave(),
            beforeUnload: (event) => {
                if (this.state.editing && this.state.dirty) {
                    event.preventDefault();
                    event.returnValue = "";
                }
            },
        });

        onWillStart(() => this.start());
        onWillUnmount(() => {
            this.stopRefreshing();
            this.endDrag();
        });
    }

    // ---------------------------------------------------------------- data

    get memoryKey() {
        return `dashboard_designer.${user.userId}`;
    }

    /**
     * Settings remembered under the key the 1.1.0 pre-release used (the module
     * name as prefix) move to the current key the first time they are needed,
     * so a reader keeps the dashboard, period and filters they last chose.
     */
    adoptMemory(suffix) {
        memory.adopt(
            `kx_dashboard_designer.${user.userId}.${suffix}`,
            `${this.memoryKey}.${suffix}`
        );
    }

    /**
     * Which dashboard to show. A published menu names one; "My Dashboards"
     * names none and opens the one used last on this browser, when the reader
     * may still open it, else the first they may.
     */
    async start() {
        this.adoptMemory("last");
        if (!this.boardId) {
            const home = await this.orm.call("dashboard.board", "resolve_home", [
                memory.get(`${this.memoryKey}.last`),
            ]);
            this.state.canDesign = home.can_design;
            this.boardId = home.board_id;
            if (!this.boardId) {
                this.state.nothingShared = true;
                applyDashboardAppearance(null);
                this.state.loading = false;
                return;
            }
        }
        applyDashboardAppearance(this.boardId);
        memory.set(`${this.memoryKey}.last`, this.boardId);
        this.adoptMemory(`period.${this.boardId}`);
        this.adoptMemory(`filters.${this.boardId}`);
        const remembered = memory.get(`${this.memoryKey}.period.${this.boardId}`);
        if (remembered && typeof remembered.period === "string") {
            this.state.period = remembered.period;
            this.state.dateFrom = remembered.date_from ?? null;
            this.state.dateTo = remembered.date_to ?? null;
        }
        const filters = memory.get(this.filtersKey);
        if (filters && Array.isArray(filters.filter_ids)) {
            this.state.activeFilters = filters.filter_ids.filter(Number.isInteger);
            this.state.conditions = Array.isArray(filters.conditions) ? filters.conditions : [];
            this.filtersChosen = true;
        }
        await this.load();
        if (this.state.error && (remembered || filters)) {
            // A remembered period or filter this dashboard refuses (dates that
            // no longer make sense, a condition on a field it no longer
            // offers): forget them and show the dashboard's own.
            this.state.period = null;
            this.state.dateFrom = null;
            this.state.dateTo = null;
            this.state.activeFilters = [];
            this.state.conditions = [];
            this.filtersChosen = false;
            memory.set(this.filtersKey, null);
            await this.load();
        }
        this.loadSwitcher();
        this.forgetDeletedBoards();
    }

    /**
     * Overrides kept for dashboards that no longer exist (deleted in another
     * tab, by somebody else, or before this version) are dropped - once per
     * page load, and never blocking the screen.
     */
    async forgetDeletedBoards() {
        const ids = overriddenIds();
        if (staleSettingsChecked || !ids.length) {
            return;
        }
        staleSettingsChecked = true;
        try {
            const existing = await this.orm.call("dashboard.board", "existing_board_ids", [ids]);
            forgetBoards(ids.filter((id) => !existing.includes(id)));
        } catch {
            // Tidying up can wait for the next page load.
        }
    }

    get filtersKey() {
        return `${this.memoryKey}.filters.${this.boardId}`;
    }

    /** The conditions as the server takes them: no labels. */
    get plainConditions() {
        return this.state.conditions.map(({ field_ref, operator, value }) => ({
            field_ref,
            operator,
            value,
        }));
    }

    /** What every read sends besides the period: dates, conditions, drills. */
    get readKwargs() {
        return {
            ...this.dateKwargs,
            conditions: this.plainConditions,
            selections: this.selectionList,
        };
    }

    /** The selections as the server takes them (the labels stay here). */
    get selectionList() {
        return Object.values(this.state.selections).map(({ label, ...selection }) => selection);
    }

    get selectionChips() {
        return Object.values(this.state.selections);
    }

    /**
     * Select on a widget (cross-filtering): a chart's or a pivot table's
     * clicked group - clicked again, it is unselected - or a slicer's picked
     * values. Every other widget the selection fits is read again, narrowed
     * by it; the widget itself shows it instead.
     */
    async select(widget, payload) {
        const selections = { ...this.state.selections };
        const current = selections[widget.id];
        if (!payload) {
            delete selections[widget.id];
        } else if (widget.kind === "slicer") {
            selections[widget.id] = {
                widget_id: widget.id,
                keys: payload.keys,
                label: this.selectionLabel(widget, payload),
            };
        } else {
            const entry = {
                widget_id: widget.id,
                keys: "key" in payload ? [payload.key] : [],
                level: widget.drill?.level || 0,
            };
            if ("series_key" in payload) {
                entry.series_key = payload.series_key;
            }
            const same =
                current &&
                JSON.stringify([current.keys, current.series_key ?? null, current.level]) ===
                    JSON.stringify([entry.keys, entry.series_key ?? null, entry.level]);
            if (same) {
                delete selections[widget.id];
            } else {
                entry.label = this.selectionLabel(widget, payload);
                selections[widget.id] = entry;
            }
        }
        this.state.selections = selections;
        await this.refreshWidgets(this.state.board.widgets.map((item) => item.id));
    }

    /** "Sales by customer: Elbufer · Cancelled" - what the chip says. */
    selectionLabel(widget, payload) {
        const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
        const parts = [];
        if (widget.kind === "slicer") {
            for (const key of payload.keys || []) {
                const value = (widget.values || []).find((item) => same(item.key, key));
                parts.push(value ? value.label : String(key));
            }
        } else {
            const rows = widget.pivot ? widget.pivot.rows.map((row) => row.label) : widget.labels || [];
            const columns = widget.pivot
                ? widget.pivot.columns.map((column) => column.label)
                : (widget.series || []).map((entry) => entry.label);
            if ("key" in payload) {
                const index = (widget.keys || []).findIndex((key) => same(key, payload.key));
                parts.push(index >= 0 ? rows[index] : String(payload.key));
            }
            if ("series_key" in payload) {
                const index = (widget.series_keys || []).findIndex((key) => same(key, payload.series_key));
                parts.push(index >= 0 ? columns[index] : String(payload.series_key));
            }
        }
        return `${widget.name}: ${parts.join(" · ")}`;
    }

    async clearSelection(widgetId = null) {
        if (widgetId === null) {
            this.state.selections = {};
        } else {
            const selections = { ...this.state.selections };
            delete selections[widgetId];
            this.state.selections = selections;
        }
        await this.refreshWidgets(this.state.board.widgets.map((item) => item.id));
    }

    // ------------------------------------------------ alerts and schedules

    /** A widget that re-reads itself on a timer: its own interval, else the dashboard's. */
    isLive(widget) {
        const own = widget.refresh;
        const interval = own === null || own === undefined ? this.state.board?.refresh_interval : own;
        return Boolean(interval && interval > 0);
    }

    /** "Set an alert" on a tile or a KPI: the person's own alert. */
    setAlert(widget) {
        this.dialog.add(FormViewDialog, {
            resModel: "dashboard.alert",
            title: _t("Set an alert"),
            context: { default_widget_id: widget.id },
        });
    }

    /** "Email this dashboard": a scheduled report, for oneself by default. */
    scheduleEmail() {
        this.dialog.add(FormViewDialog, {
            resModel: "dashboard.schedule",
            title: _t("Email this dashboard"),
            context: { default_board_id: this.boardId },
        });
    }

    get dateKwargs() {
        return { date_from: this.state.dateFrom, date_to: this.state.dateTo };
    }

    async load() {
        this.state.loading = true;
        this.state.error = null;
        try {
            const board = await this.orm.call(
                "dashboard.board",
                "load_board",
                [
                    this.boardId,
                    this.state.period,
                    this.filtersChosen ? this.state.activeFilters : null,
                ],
                { ...this.readKwargs, drills: this.state.drills }
            );
            // Saved cells, made safe once (overlaps, new widgets); on screen only.
            this.placeWidgets(board.widgets, board.layout_compact);
            this.state.board = board;
            this.state.period = board.period;
            this.state.dateFrom = board.date_from;
            this.state.dateTo = board.date_to;
            this.state.canDesign = board.is_designer;
            this.state.activeFilters = board.active_filter_ids || [];
            this.state.conditions = board.conditions || [];
            this.state.skippedConditions = board.skipped_conditions || 0;
            this.state.pages = {};
            this.syncDrills(board.widgets);
            this.markRefreshed(board.widgets);
            this.startRefreshing();
        } catch (error) {
            this.state.error = error.data?.message || error.message || String(error);
        } finally {
            this.state.loading = false;
        }
    }

    async loadSwitcher() {
        try {
            this.state.switcher = await this.orm.call(
                "dashboard.board",
                "switcher_entries",
                []
            );
        } catch {
            this.state.switcher = [];
        }
    }

    get switcherSections() {
        const sections = [];
        for (const key of ["mine", "shared", "everyone", "other"]) {
            const entries = this.state.switcher.filter((entry) => entry.section === key);
            if (entries.length) {
                sections.push({ key, label: SECTION_LABELS[key], entries });
            }
        }
        return sections;
    }

    async openBoard(boardId) {
        if (boardId === this.boardId) {
            return;
        }
        memory.set(`${this.memoryKey}.last`, boardId);
        const entry = this.state.switcher.find((item) => item.id === boardId);
        await this.action.doAction(
            {
                type: "ir.actions.client",
                tag: TAG,
                name: entry?.name || _t("Dashboard"),
                params: { board_id: boardId },
            },
            { stackPosition: "replaceCurrentAction" }
        );
    }

    markRefreshed(widgets) {
        const now = Date.now();
        for (const widget of widgets) {
            this.refreshedAt[widget.id] = now;
        }
        this.state.updatedAt = DateTime.now().toFormat("HH:mm");
    }

    // ------------------------------------------------------------- refresh

    /** Seconds between refreshes of one widget: its own, else the dashboard's. */
    intervalOf(widget) {
        const own = widget.refresh;
        if (own !== null && own !== undefined) {
            return own;
        }
        return this.state.board?.refresh_interval || 0;
    }

    /**
     * Refresh on one timer, without stacking.
     *
     * Each widget may keep its own interval; the timer ticks at their greatest
     * common divisor and re-reads only the widgets that are due, all of them in
     * one call. The rules from 1.0.0 still hold: never overlap a fetch, never
     * fetch while the tab is hidden or the layout is being arranged, and stop
     * altogether when the component goes away.
     */
    startRefreshing() {
        this.stopRefreshing();
        const intervals = (this.state.board?.widgets || [])
            .map((widget) => this.intervalOf(widget))
            .filter((seconds) => seconds > 0);
        if (!intervals.length) {
            return;
        }
        const tick = intervals.reduce(gcd);
        this.timer = browser.setInterval(() => this.onTick(), tick * 1000);
    }

    async onTick() {
        if (this.inFlight || document.hidden || this.state.editing || !this.state.board) {
            return;
        }
        const now = Date.now();
        const due = this.state.board.widgets.filter((widget) => {
            const seconds = this.intervalOf(widget);
            return seconds > 0 && now - (this.refreshedAt[widget.id] || 0) >= seconds * 1000 - 500;
        });
        if (!due.length) {
            return;
        }
        this.inFlight = true;
        try {
            await this.refreshWidgets(due.map((widget) => widget.id));
        } finally {
            this.inFlight = false;
        }
    }

    stopRefreshing() {
        if (this.timer) {
            browser.clearInterval(this.timer);
            this.timer = null;
        }
    }

    /** Re-read some widgets' figures, keeping the layout the reader is looking at. */
    async refreshWidgets(widgetIds) {
        const rendered = await this.orm.call(
            "dashboard.board",
            "load_widgets",
            [this.boardId, widgetIds, this.state.period, this.state.activeFilters],
            { ...this.readKwargs, pages: this.state.pages, drills: this.state.drills }
        );
        this.replaceWidgets(rendered);
        this.syncDrills(rendered);
        this.markRefreshed(rendered);
    }

    /**
     * New figures for some widgets. Each keeps the cell it has on screen -
     * the figures change, not the layout (and a layout being arranged is not
     * undone by a refresh). A widget not on screen yet goes to the first free
     * cell, without moving anything else.
     */
    replaceWidgets(rendered) {
        const widgets = this.state.board.widgets;
        for (const fresh of rendered) {
            const index = widgets.findIndex((widget) => widget.id === fresh.id);
            if (index === -1) {
                const cell = firstFreeCell(this.layout, fresh.width, fresh.height);
                widgets.push({ ...fresh, column: cell.x, row: cell.y });
            } else {
                const { column, row, width, height } = widgets[index];
                widgets[index] = { ...fresh, column, row, width, height };
            }
        }
    }

    async refreshAll() {
        await this.load();
    }

    // ------------------------------------------------------------- filters

    rememberPeriod() {
        memory.set(`${this.memoryKey}.period.${this.boardId}`, {
            period: this.state.period,
            date_from: this.state.dateFrom,
            date_to: this.state.dateTo,
        });
    }

    async onPeriodChange(event) {
        this.state.period = event.target.value;
        this.rememberPeriod();
        await this.load();
    }

    get isCustom() {
        return this.state.period === "custom";
    }

    dateValue(iso) {
        return iso ? deserializeDate(iso) : false;
    }

    async onDateChange(bound, value) {
        const iso = value ? serializeDate(value) : "";
        if (bound === "from") {
            this.state.dateFrom = iso;
        } else {
            this.state.dateTo = iso;
        }
        if (this.state.dateFrom && this.state.dateTo && this.state.dateFrom > this.state.dateTo) {
            this.notification.add(_t("The first date is after the second."), {
                type: "warning",
            });
            return;
        }
        this.rememberPeriod();
        await this.load();
    }

    /** Filters and conditions are remembered per dashboard, and checked
     * again by the server at every load. */
    rememberFilters() {
        this.filtersChosen = true;
        memory.set(this.filtersKey, {
            filter_ids: [...this.state.activeFilters],
            conditions: this.plainConditions,
        });
    }

    async toggleFilter(filterId) {
        const active = this.state.activeFilters;
        const at = active.indexOf(filterId);
        if (at === -1) {
            active.push(filterId);
        } else {
            active.splice(at, 1);
        }
        this.rememberFilters();
        await this.load();
    }

    isFilterActive(filterId) {
        return this.state.activeFilters.includes(filterId);
    }

    async addCondition(condition) {
        this.state.conditions.push(condition);
        this.rememberFilters();
        await this.load();
    }

    async removeCondition(index) {
        this.state.conditions.splice(index, 1);
        this.rememberFilters();
        await this.load();
    }

    get hasFilterStrip() {
        const board = this.state.board;
        return Boolean(
            board &&
                (board.filters.length ||
                    board.filter_fields?.length ||
                    this.state.conditions.length ||
                    this.state.skippedConditions)
        );
    }

    /** "Save as filter": the reader's own - or, for whoever may change the
     * dashboard, one of its filters, for everyone. */
    saveFilter() {
        this.dialog.add(SaveFilterDialog, {
            title: _t("Save as filter"),
            canShare: Boolean(this.state.board?.can_share_filters),
            onSave: async ({ name, shared, group, defaultActive }) => {
                const conditions = this.plainConditions;
                const filterId = shared
                    ? await this.orm.call("dashboard.filter", "save_shared", [
                          this.boardId,
                          name,
                          conditions,
                          group || false,
                          defaultActive,
                      ])
                    : await this.orm.call("dashboard.filter", "save_personal", [
                          this.boardId,
                          name,
                          conditions,
                      ]);
                // The saved filter replaces the conditions it was made from.
                this.state.conditions = [];
                this.state.activeFilters.push(filterId);
                this.rememberFilters();
                await this.load();
            },
        });
    }

    renameFilter(filter) {
        this.dialog.add(SaveFilterDialog, {
            title: _t("Rename %(filter)s", { filter: filter.name }),
            name: filter.name,
            onSave: async ({ name }) => {
                await this.orm.write("dashboard.filter", [filter.id], { name });
                await this.load();
            },
        });
    }

    deleteFilter(filter) {
        this.dialog.add(ConfirmationDialog, {
            title: _t("Delete a filter"),
            body: _t("Delete your filter %(filter)s?", { filter: filter.name }),
            confirmLabel: _t("Delete"),
            confirmClass: "btn-danger",
            confirm: async () => {
                await this.orm.unlink("dashboard.filter", [filter.id]);
                this.state.activeFilters = this.state.activeFilters.filter(
                    (id) => id !== filter.id
                );
                this.rememberFilters();
                await this.load();
            },
            cancel: () => {},
        });
    }

    // ---------------------------------------------------------- drill-down

    /**
     * Keep each card's drill path as the server confirmed it. A path the
     * server sent back to the top level (the segment is gone after another
     * period or filter) is said once, on a small notice.
     */
    syncDrills(widgets) {
        let reset = false;
        for (const widget of widgets) {
            if (!widget.drill) {
                delete this.state.drills[widget.id];
                continue;
            }
            if (widget.drill.reset && this.state.drills[widget.id]?.length) {
                reset = true;
            }
            this.state.drills[widget.id] = widget.drill.path || [];
        }
        if (reset) {
            this.notification.add(
                _t("A chart went back to its top level: the part you had opened is no longer there."),
                { type: "info" }
            );
        }
    }

    async reloadWidget(widget, extra = {}) {
        const fresh = await this.orm.call(
            "dashboard.board",
            "load_widget",
            [widget.id, this.state.period, this.state.activeFilters],
            {
                ...this.readKwargs,
                page: this.state.pages[widget.id] || 0,
                drill: this.state.drills[widget.id] || [],
                ...extra,
            }
        );
        this.replaceWidgets([fresh]);
        this.syncDrills([fresh]);
        return fresh;
    }

    async drill(widget, segment) {
        this.state.drills[widget.id] = [...(this.state.drills[widget.id] || []), segment];
        await this.reloadWidget(widget);
    }

    async drillUp(widget, level) {
        this.state.drills[widget.id] = (this.state.drills[widget.id] || []).slice(0, level);
        await this.reloadWidget(widget);
    }

    // ------------------------------------------------------- click-through

    /**
     * Open what was clicked: a tile's records, one bar or slice's records, or
     * one row of a list. The segment travels as the raw keys the server sent
     * with the figures; the server checks them before building the domain.
     */
    async openRecords(widget, hit) {
        if (!widget.click_through || widget.error) {
            return;
        }
        if (hit?.recordId) {
            await this.action.doAction({
                type: "ir.actions.act_window",
                res_model: widget.model,
                res_id: hit.recordId,
                views: [[false, "form"]],
                target: "current",
            });
            return;
        }
        const kwargs = { ...this.readKwargs, drill: this.state.drills[widget.id] || [] };
        if (hit?.segment) {
            kwargs.segment = hit.segment;
        }
        const action = await this.orm.call(
            "dashboard.widget",
            "action_open_records",
            [[widget.id], this.state.period, this.state.activeFilters],
            kwargs
        );
        if (action.dashboard_designer_open_with) {
            await this.openWith(action);
            return;
        }
        await this.action.doAction(action);
    }

    /**
     * "Open with": the server returned the action's id and the records'
     * domain, nothing else. The action is loaded through the action service,
     * which evaluates its context the way Odoo always does; if it cannot be
     * loaded, the plain list opens instead.
     */
    async openWith(action) {
        const { dashboard_designer_open_with: actionId, ...fallback } = action;
        let loaded;
        try {
            loaded = await this.action.loadAction(actionId);
        } catch {
            loaded = null;
        }
        if (!loaded || loaded.type !== "ir.actions.act_window" || loaded.res_model !== action.res_model) {
            await this.action.doAction(fallback);
            return;
        }
        await this.action.doAction({
            ...loaded,
            domain: action.domain,
            name: action.name,
            target: "current",
        });
    }

    async exportWidget(widget, format) {
        await download({
            url: `/kx_dashboard_designer/export/${format}`,
            data: {
                widget_id: widget.id,
                period: this.state.period || "",
                filter_ids: JSON.stringify(this.state.activeFilters),
                selections: JSON.stringify(this.selectionList),
                date_from: this.state.dateFrom || "",
                date_to: this.state.dateTo || "",
                page: this.state.pages[widget.id] || 0,
                conditions: JSON.stringify(this.plainConditions),
                drill: JSON.stringify(this.state.drills[widget.id] || []),
            },
        });
    }

    async exportDashboard() {
        await download({
            url: "/kx_dashboard_designer/export/dashboard",
            data: { board_id: this.boardId },
        });
    }

    async goToPage(widget, page) {
        this.state.pages[widget.id] = Math.max(0, page);
        await this.reloadWidget(widget);
    }

    // ------------------------------------------------------------- widgets

    get placeholders() {
        return { from: _t("From"), to: _t("To") };
    }

    get addWidgetTitle() {
        return this.canAddWidget
            ? _t("Add a widget")
            : _t("This dashboard already holds the most widgets it can.");
    }

    get canAddWidget() {
        const board = this.state.board;
        return Boolean(board?.can_edit && board.widget_count < board.widget_limit);
    }

    addWidget() {
        this.dialog.add(FormViewDialog, {
            resModel: "dashboard.widget",
            title: _t("Add a widget"),
            // Settings and the live preview side by side need the room.
            size: "xl",
            context: {
                default_board_id: this.boardId,
                dashboard_designer_hide_board: true,
                // The server places it in the first free slot, at the
                // default size of its kind.
                dashboard_designer_place: true,
            },
            onRecordSaved: () => this.load(),
        });
    }

    editWidget(widget) {
        this.dialog.add(FormViewDialog, {
            resModel: "dashboard.widget",
            resId: widget.id,
            size: "xl",
            context: { dashboard_designer_hide_board: true },
            title: _t("Edit %(widget)s", { widget: widget.name }),
            onRecordSaved: async () => {
                // Its levels may have changed: start again from the top.
                this.state.drills[widget.id] = [];
                const kind = widget.kind;
                const fresh = await this.reloadWidget(widget);
                if (fresh.kind !== kind) {
                    // Shown as another kind, it was given a size that fits
                    // it, and what it now covers moved down (server side):
                    // the whole layout again, not just this card.
                    await this.load();
                }
                this.startRefreshing();
            },
        });
    }

    async duplicateWidget(widget) {
        await this.orm.call("dashboard.widget", "action_duplicate_on_board", [[widget.id]]);
        await this.load();
    }

    removeWidget(widget) {
        this.dialog.add(ConfirmationDialog, {
            title: _t("Remove a widget"),
            body: _t("Remove %(widget)s from this dashboard? This cannot be undone.", {
                widget: widget.name,
            }),
            confirmLabel: _t("Remove"),
            confirmClass: "btn-danger",
            confirm: async () => {
                await this.orm.unlink("dashboard.widget", [widget.id]);
                await this.load();
            },
            cancel: () => {},
        });
    }

    // ----------------------------------------------------------- dashboard

    editDashboard() {
        this.dialog.add(FormViewDialog, {
            resModel: "dashboard.board",
            resId: this.boardId,
            title: _t("Dashboard settings"),
            onRecordSaved: async () => {
                await this.load();
                await this.loadSwitcher();
            },
        });
    }

    deleteDashboard() {
        this.dialog.add(ConfirmationDialog, {
            title: _t("Delete this dashboard"),
            body: _t(
                "Delete %(board)s and its widgets for everybody? This cannot be undone. Archiving it instead keeps it for later.",
                { board: this.state.board.name }
            ),
            confirmLabel: _t("Delete"),
            confirmClass: "btn-danger",
            confirm: async () => {
                await this.orm.unlink("dashboard.board", [this.boardId]);
                memory.set(`${this.memoryKey}.last`, null);
                // Its appearance settings go with it.
                forgetBoards([this.boardId]);
                await this.action.doAction("kx_dashboard_designer.action_my_dashboards", {
                    clearBreadcrumbs: true,
                });
            },
            cancel: () => {},
        });
    }

    createDashboard() {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "dashboard.board",
            views: [[false, "form"]],
            target: "current",
        });
    }

    // -------------------------------------------------------------- layout

    // ----------------------------------------------------------- appearance

    /** This dashboard's own position: it keeps it until it leaves the screen. */
    get navPosition() {
        return LayoutManager.positionFor(this.appearance, this.boardId);
    }

    /** The theme colour each dashboard uses, for the dot beside it in the switcher. */
    dotStyle(boardId) {
        return `--kx-dot: ${resolveColour(this.appearance, boardId)}`;
    }

    get companyName() {
        return user.activeCompany?.name || "";
    }

    toggleAppearance() {
        this.state.appearanceOpen = !this.state.appearanceOpen;
    }

    closeAppearance() {
        this.state.appearanceOpen = false;
        // Back to the button that opened it, for whoever is on the keyboard.
        // preventScroll: the button is at the top of the page, and focusing it
        // would otherwise scroll the reader back up there.
        this.appearanceButtonRef.el?.focus({ preventScroll: true });
    }

    get isPhone() {
        return this.ui.isSmall;
    }

    /** Phones read one column, top to bottom, left to right. */
    get orderedWidgets() {
        const widgets = this.state.board?.widgets || [];
        if (!this.isPhone) {
            return widgets;
        }
        return [...widgets].sort((a, b) => a.row - b.row || a.column - b.column);
    }

    // -------------------------------------------------------------- layout
    //
    // Where each widget sits is its own column / row / width / height (x, y,
    // w, h in layout_engine.js) - there is no auto-flow. Arranging changes
    // the widgets in place and keeps a copy of the layout from before, for
    // Discard, and a history, for Ctrl+Z / Ctrl+Y.

    /** The widgets' cells, as layout items. */
    get layout() {
        return (this.state.board?.widgets || []).map((widget) => ({
            id: widget.id,
            x: widget.column,
            y: widget.row,
            w: widget.width,
            h: widget.height,
        }));
    }

    /**
     * Write a layout onto the widgets. With `animate`, the cards that move
     * glide to their new cells (150ms) instead of jumping; `except` is a card
     * that is animated otherwise (the one under the pointer).
     */
    applyLayout(layout, { animate = true, except = null } = {}) {
        const before = animate ? this.cardRects() : null;
        const byId = new Map(layout.map((item) => [item.id, item]));
        for (const widget of this.state.board.widgets) {
            const item = byId.get(widget.id);
            if (item && widget.id !== except) {
                widget.column = item.x;
                widget.row = item.y;
                widget.width = item.w;
                widget.height = item.h;
            }
        }
        if (before) {
            this.glide(before, except);
        }
    }

    /**
     * The layout as loaded, made safe once: a widget that overlaps another
     * (added outside the dashboard, at the corner) goes to the first free
     * cell; nothing else moves. "Compact blocks" floats everything up. On
     * screen only - nothing is saved until a designer saves.
     */
    placeWidgets(widgets, compact) {
        const items = widgets.map((widget) => ({
            id: widget.id,
            x: widget.column,
            y: widget.row,
            w: widget.width,
            h: widget.height,
        }));
        let layout = resolveOnLoad(items);
        if (compact) {
            layout = compactUpLeft(layout);
        }
        const byId = new Map(layout.map((item) => [item.id, item]));
        for (const widget of widgets) {
            const item = byId.get(widget.id);
            widget.column = item.x;
            widget.row = item.y;
        }
    }

    cardRects() {
        const rects = new Map();
        for (const el of this.gridEl()?.querySelectorAll("[data-widget-id]") || []) {
            rects.set(Number(el.dataset.widgetId), el.getBoundingClientRect());
        }
        return rects;
    }

    /**
     * Pushed cards glide from where they were to their new cell (a "FLIP"
     * animation: the cell changes at once, a transform makes up the
     * difference and fades to nothing). Owl patches on the next animation
     * frame; this runs right after it, before the browser paints.
     */
    glide(before, except) {
        if (reducedMotion()) {
            return;
        }
        browser.requestAnimationFrame(() => {
            for (const el of this.gridEl()?.querySelectorAll("[data-widget-id]") || []) {
                const id = Number(el.dataset.widgetId);
                const from = before.get(id);
                if (!from || id === except) {
                    continue;
                }
                const to = el.getBoundingClientRect();
                const dx = from.left - to.left;
                const dy = from.top - to.top;
                if (Math.abs(dx) + Math.abs(dy) > 1) {
                    el.animate(
                        [{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }],
                        { duration: GLIDE_MS, easing: "ease-out" }
                    );
                }
            }
        });
    }

    gridEl() {
        return this.rootRef.el?.querySelector(".o_dashboard_designer_grid");
    }

    /** Arranging needs the twelve-column grid: from 992px up. */
    get canArrangeHere() {
        return !this.isPhone && this.ui.size >= SIZES.LG;
    }

    startArranging() {
        this.arrangedFrom = cloneLayout(this.layout);
        this.compactFrom = Boolean(this.state.board.layout_compact);
        this.history = { past: [], future: [] };
        this.syncHistory();
        this.state.dirty = false;
        this.state.editing = true;
    }

    /** Back to exactly the layout from before arranging began. */
    discardLayout() {
        this.endDrag();
        if (this.arrangedFrom) {
            this.applyLayout(this.arrangedFrom);
        }
        this.state.board.layout_compact = this.compactFrom ?? this.state.board.layout_compact;
        this.state.editing = false;
        this.state.dirty = false;
    }

    /** A finished change: applied, and undoable. */
    commit(layout, options = {}) {
        const current = this.layout;
        if (sameLayout(current, layout)) {
            return;
        }
        this.history.past.push(current);
        if (this.history.past.length > HISTORY_LIMIT) {
            this.history.past.shift();
        }
        this.history.future = [];
        this.syncHistory();
        this.applyLayout(layout, options);
        this.state.dirty = true;
    }

    undo() {
        const previous = this.history?.past.pop();
        if (previous) {
            this.history.future.push(this.layout);
            this.syncHistory();
            this.applyLayout(previous);
            this.state.dirty = true;
        }
    }

    redo() {
        const next = this.history?.future.pop();
        if (next) {
            this.history.past.push(this.layout);
            this.syncHistory();
            this.applyLayout(next);
            this.state.dirty = true;
        }
    }

    syncHistory() {
        this.state.canUndo = this.history.past.length > 0;
        this.state.canRedo = this.history.future.length > 0;
    }

    /** "Compact blocks": on, every block floats to the top, then left; off leaves them where they are. */
    toggleCompact() {
        const compact = !this.state.board.layout_compact;
        this.state.board.layout_compact = compact;
        this.state.dirty = true;
        if (compact) {
            this.commit(compactUpLeft(this.layout));
        }
    }

    /** Ctrl+Z / Ctrl+Y (or Ctrl+Shift+Z) while arranging. */
    onArrangeShortcut(ev) {
        if (!this.state.editing || !(ev.ctrlKey || ev.metaKey) || ev.altKey) {
            return;
        }
        if (ev.target.closest?.("input, textarea, select, .modal") || document.querySelector(".modal")) {
            return;
        }
        const key = ev.key.toLowerCase();
        if (key === "z" && !ev.shiftKey) {
            ev.preventDefault();
            this.undo();
        } else if (key === "y" || (key === "z" && ev.shiftKey)) {
            ev.preventDefault();
            this.redo();
        }
    }

    async saveLayout(force = false) {
        this.endDrag();
        const layout = this.state.board.widgets.map((widget) => ({
            id: widget.id,
            column: widget.column,
            row: widget.row,
            width: widget.width,
            height: widget.height,
        }));
        let result;
        try {
            result = await this.orm.call(
                "dashboard.board",
                "save_layout",
                [this.boardId, layout, this.state.board.layout_revision, force],
                { layout_compact: Boolean(this.state.board.layout_compact) }
            );
        } catch (error) {
            this.notification.add(
                error.data?.message || _t("The layout could not be saved."),
                { type: "danger" }
            );
            return;
        }
        if (result && result.stale) {
            this.onStaleLayout();
            return;
        }
        this.state.board.layout_revision = result?.revision ?? this.state.board.layout_revision;
        this.state.editing = false;
        this.state.dirty = false;
        this.notification.add(_t("Layout saved."), { type: "success" });
    }

    /** Somebody else saved this layout after it was loaded here. */
    onStaleLayout() {
        this.dialog.add(ConfirmationDialog, {
            title: _t("The layout has changed"),
            body: _t(
                "Somebody else saved this dashboard's layout after you opened it. Reload to see their layout and lose your changes, or overwrite theirs with yours."
            ),
            confirmLabel: _t("Overwrite"),
            confirmClass: "btn-danger",
            confirm: () => this.saveLayout(true),
            cancelLabel: _t("Reload"),
            cancel: async () => {
                this.state.editing = false;
                this.state.dirty = false;
                await this.load();
            },
        });
    }

    /** Leaving with an unsaved layout asks first. */
    beforeLeave() {
        if (!this.state.editing || !this.state.dirty) {
            return true;
        }
        return new Promise((resolve) => {
            this.dialog.add(
                ConfirmationDialog,
                {
                    title: _t("Unsaved layout"),
                    body: _t("You moved widgets without saving. Leave and discard the changes?"),
                    confirmLabel: _t("Discard and leave"),
                    confirm: () => {
                        this.discardLayout();
                        resolve(true);
                    },
                    cancelLabel: _t("Stay"),
                    cancel: () => resolve(false),
                },
                { onClose: () => resolve(false) }
            );
        });
    }

    // ------------------------------------------------------ drag and resize
    //
    // Pointer events, so a mouse, a pen and a finger take the same path.
    // While the pointer moves, the card under it follows with a transform
    // (no layout work); the cell it would land in is shown as a dashed
    // placeholder, and the layout is recomputed only when that cell changes -
    // always from the layout as it was when the drag began, so a card pushed
    // aside goes back as soon as the dragged one moves on. On release the
    // card takes the placeholder's cell; nothing else is re-arranged.

    onDragStart(widget, event) {
        this.beginPointer(widget, event, "move");
    }

    onResizeStart(widget, event) {
        this.beginPointer(widget, event, "resize");
    }

    beginPointer(widget, event, mode) {
        if (!this.state.editing || (event.button !== undefined && event.button > 0)) {
            return;
        }
        const grid = this.gridEl();
        const card = event.currentTarget.closest("[data-widget-id]");
        if (!grid || !card) {
            return;
        }
        event.preventDefault();
        event.stopPropagation();
        const base = cloneLayout(this.layout);
        const item = base.find((entry) => entry.id === widget.id);
        const metrics = this.gridMetrics(grid);
        this.drag = {
            mode,
            id: widget.id,
            kind: widget.kind,
            base,
            item,
            card,
            // Where the pointer went down, in the grid's own coordinates: the
            // grid scrolls with the page, so these stay right while it does.
            originX: event.clientX - metrics.left,
            originY: event.clientY - metrics.top,
            pointerX: event.clientX,
            pointerY: event.clientY,
            key: null,
            preview: base,
            scrollFrame: null,
        };
        card.classList.add("o_kx_dragging");
        this.state.dragPlaceholder = { ...item };
        this.pointerListeners = {
            move: (ev) => this.onPointerMove(ev),
            up: () => this.onPointerUp(),
        };
        browser.addEventListener("pointermove", this.pointerListeners.move);
        browser.addEventListener("pointerup", this.pointerListeners.up);
        browser.addEventListener("pointercancel", this.pointerListeners.up);
    }

    /** The grid's position and the size of one column and one row step, in pixels. */
    gridMetrics(grid = this.gridEl()) {
        const rect = grid.getBoundingClientRect();
        const style = getComputedStyle(grid);
        const gapX = parseFloat(style.columnGap) || 0;
        const gapY = parseFloat(style.rowGap) || 0;
        const row = parseFloat(style.gridAutoRows) || ROW_HEIGHT;
        return {
            left: rect.left,
            top: rect.top,
            colStep: (rect.width + gapX) / COLUMNS,
            rowStep: row + gapY,
        };
    }

    onPointerMove(event) {
        if (!this.drag) {
            return;
        }
        this.drag.pointerX = event.clientX;
        this.drag.pointerY = event.clientY;
        this.trackPointer();
        this.autoScroll();
    }

    /** Follow the pointer: move the card, and the placeholder when its cell changes. */
    trackPointer() {
        const drag = this.drag;
        const metrics = this.gridMetrics();
        const dx = drag.pointerX - metrics.left - drag.originX;
        const dy = drag.pointerY - metrics.top - drag.originY;
        const limits = limitsFor(isChartKind(drag.kind) ? "chart" : drag.kind);
        let target;
        if (drag.mode === "move") {
            drag.card.style.transform = `translate(${dx}px, ${dy}px)`;
            target = clampItem(
                {
                    ...drag.item,
                    x: drag.item.x + Math.round(dx / metrics.colStep),
                    y: drag.item.y + Math.round(dy / metrics.rowStep),
                },
                limits
            );
        } else {
            target = clampItem(
                {
                    ...drag.item,
                    w: drag.item.w + Math.round(dx / metrics.colStep),
                    h: drag.item.h + Math.round(dy / metrics.rowStep),
                },
                limits
            );
            target.x = drag.item.x;
            target.w = Math.min(target.w, COLUMNS - target.x);
        }
        const key = `${target.x}/${target.y}/${target.w}/${target.h}`;
        if (key === drag.key) {
            return;
        }
        drag.key = key;
        // Over a block of the same size whose own cell it would leave free:
        // a swap, made on drop. Until then nothing moves - the other block
        // only shows it will take the dragged one's place.
        const swapWith = drag.mode === "move" ? swapCandidate(drag.base, target) : null;
        this.markSwapTarget(swapWith);
        this.state.swapGhost = swapWith ? { ...drag.item } : null;
        let preview;
        if (swapWith) {
            drag.swap = swapItems(drag.base, target, swapWith);
            preview = cloneLayout(drag.base);
            Object.assign(preview.find((entry) => entry.id === drag.id), target);
        } else {
            drag.swap = null;
            preview = moveItem(drag.base, target);
            if (drag.mode === "move") {
                // The next block in the row slides into the cell left empty,
                // if it fits it exactly.
                preview = fillVacated(preview, drag.id, drag.item);
            }
        }
        if (this.state.board.layout_compact) {
            preview = compactUpLeft(preview);
            drag.swap = drag.swap && compactUpLeft(drag.swap);
        }
        drag.preview = preview;
        const landing = preview.find((entry) => entry.id === drag.id);
        this.state.dragPlaceholder = { ...landing };
        // The dragged card stays in its starting cell under its transform
        // while moving; when resizing it takes its new size at once.
        this.applyLayout(preview, { except: drag.mode === "move" ? drag.id : null });
    }

    /** Near the top or bottom of the scrolling area, scroll it - the drag goes on. */
    autoScroll() {
        const drag = this.drag;
        const main = this.rootRef.el?.querySelector(".o_kx_dashboard_main");
        if (!drag || !main) {
            return;
        }
        const box = main.getBoundingClientRect();
        let speed = 0;
        if (drag.pointerY < box.top + SCROLL_EDGE) {
            speed = -Math.ceil((box.top + SCROLL_EDGE - drag.pointerY) / 4);
        } else if (drag.pointerY > box.bottom - SCROLL_EDGE) {
            speed = Math.ceil((drag.pointerY - (box.bottom - SCROLL_EDGE)) / 4);
        }
        if (!speed || drag.scrollFrame) {
            return;
        }
        const step = () => {
            if (!this.drag) {
                return;
            }
            const before = main.scrollTop;
            main.scrollTop += speed;
            this.drag.scrollFrame = null;
            if (main.scrollTop !== before) {
                this.trackPointer();
                this.autoScroll();
            }
        };
        drag.scrollFrame = browser.requestAnimationFrame(step);
    }

    onPointerUp() {
        const drag = this.drag;
        if (!drag) {
            return;
        }
        // The card glides from under the pointer into its cell.
        const from = drag.card.getBoundingClientRect();
        this.endDrag();
        // A pending swap is made now: the other block takes the old cell.
        const final = drag.swap || drag.preview;
        const changed = !sameLayout(drag.base, final);
        if (changed) {
            // Undo goes back to the layout from before this drag.
            this.history.past.push(drag.base);
            if (this.history.past.length > HISTORY_LIMIT) {
                this.history.past.shift();
            }
            this.history.future = [];
            this.syncHistory();
            this.state.dirty = true;
        }
        // A swapped block glides to its new cell; the dropped one below.
        this.applyLayout(final, { except: drag.id });
        const dropped = final.find((entry) => entry.id === drag.id);
        const widget = this.state.board.widgets.find((entry) => entry.id === drag.id);
        Object.assign(widget, { column: dropped.x, row: dropped.y, width: dropped.w, height: dropped.h });
        if (!reducedMotion()) {
            browser.requestAnimationFrame(() => {
                const to = drag.card.getBoundingClientRect();
                const dx = from.left - to.left;
                const dy = from.top - to.top;
                if (Math.abs(dx) + Math.abs(dy) > 1) {
                    drag.card.animate(
                        [{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }],
                        { duration: GLIDE_MS, easing: "ease-out" }
                    );
                }
            });
        }
    }

    /** Show (or clear) which block a drop would swap with. */
    markSwapTarget(id) {
        for (const el of this.gridEl()?.querySelectorAll(".o_kx_swap_target") || []) {
            el.classList.remove("o_kx_swap_target");
        }
        if (id) {
            this.gridEl()?.querySelector(`[data-widget-id="${id}"]`)?.classList.add("o_kx_swap_target");
        }
    }

    /** Stop listening and tidy up; the layout is left as it is. */
    endDrag() {
        const drag = this.drag;
        if (!drag) {
            return;
        }
        browser.removeEventListener("pointermove", this.pointerListeners.move);
        browser.removeEventListener("pointerup", this.pointerListeners.up);
        browser.removeEventListener("pointercancel", this.pointerListeners.up);
        if (drag.scrollFrame) {
            browser.cancelAnimationFrame(drag.scrollFrame);
        }
        drag.card.style.transform = "";
        drag.card.classList.remove("o_kx_dragging");
        this.markSwapTarget(null);
        this.state.swapGhost = null;
        this.drag = null;
        this.state.dragPlaceholder = null;
    }

    /**
     * The keyboard, on a focused card while arranging: arrows move it one
     * cell, Shift+arrows resize it - with the same push rule as the pointer.
     */
    onArrangeKey(widget, event) {
        if (!this.state.editing) {
            return;
        }
        const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
        if (!step) {
            return;
        }
        event.preventDefault();
        const current = this.layout;
        const item = current.find((entry) => entry.id === widget.id);
        const limits = limitsFor(isChartKind(widget.kind) ? "chart" : widget.kind);
        const target = event.shiftKey
            ? clampItem({ ...item, w: item.w + step[0], h: item.h + step[1] }, limits)
            : clampItem({ ...item, x: item.x + step[0], y: item.y + step[1] }, limits);
        if (event.shiftKey) {
            target.x = item.x;
            target.w = Math.min(target.w, COLUMNS - target.x);
        }
        let next = moveItem(current, target);
        if (!event.shiftKey) {
            next = fillVacated(next, widget.id, item);
        }
        if (this.state.board.layout_compact) {
            next = compactUpLeft(next);
        }
        this.commit(next);
        const placed = next.find((entry) => entry.id === widget.id);
        this.state.announce = _t("%(name)s: column %(x)s, row %(y)s, %(w)s by %(h)s", {
            name: widget.name,
            x: placed.x + 1,
            y: placed.y + 1,
            w: placed.w,
            h: placed.h,
        });
    }

    get swapGhostStyle() {
        const item = this.state.swapGhost;
        return item
            ? `grid-column: ${item.x + 1} / span ${item.w}; grid-row: ${item.y + 1} / span ${item.h};`
            : "";
    }

    /** Where the dashed placeholder sits, as a grid area. */
    get placeholderStyle() {
        const item = this.state.dragPlaceholder;
        if (!item) {
            return "";
        }
        return `grid-column: ${item.x + 1} / span ${item.w}; grid-row: ${item.y + 1} / span ${item.h};`;
    }

    // --------------------------------------------------------------- other

    get gridStyle() {
        if (this.isPhone) {
            return "";
        }
        return `grid-template-columns: repeat(${COLUMNS}, minmax(0, 1fr));`;
    }
}

registry.category("actions").add(TAG, DashboardBoard);
