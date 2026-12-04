import { Component } from "@odoo/owl";
import { formatFloat } from "@web/views/fields/formatters";
import { _t } from "@web/core/l10n/translation";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { ChartWidget } from "./chart_widget";
import { formatCompact, formatExact, digitsFor, withUnit } from "./format";

/**
 * The card's 1.0.0 class names, kept on a display card only.
 *
 * 1.1.0 renamed every class of this module. The wallboard of
 * kx_dashboard_query_widgets, which this module must not change, still styles
 * the card it borrows by the 1.0.0 names (a centred figure readable across a
 * room), so a display card (the wallboard, the widget form's preview) carries
 * those names as well; that stylesheet is scoped to the wallboard, so the
 * preview looks the same either way. The dashboard's own cards never carry
 * them. Drop this map once the wallboard uses the new names.
 */
const WALLBOARD_CLASSES = {
    card: "o_kx_widget",
    head: "o_kx_widget_head",
    number: "o_kx_number",
    value: "o_kx_value",
    subtitle: "o_kx_subtitle",
    list: "o_kx_list",
};

/**
 * One thing on the grid: a number, a short list or a chart.
 *
 * The card knows nothing about how its figures were produced - it is handed a
 * dictionary from the server and draws it. That is what lets a widget whose
 * domain no longer parses render as a message in its own frame while every
 * other widget on the dashboard carries on.
 *
 * The six 1.0.0 props are unchanged and still required, because the wallboard
 * module passes exactly those. Everything 1.1.0 added is optional.
 */
export class WidgetCard extends Component {
    static template = "kx_dashboard_designer.WidgetCard";
    static components = { ChartWidget, Dropdown, DropdownItem };
    static props = {
        widget: Object,
        editing: Boolean,
        onOpen: Function,
        onExport: Function,
        onDragStart: Function,
        onResizeStart: Function,
        // A pure display - a wallboard, a preview - shows no export buttons
        // and follows no clicks. One optional flag, so every screen shares
        // one card component instead of a fork that would drift.
        display: { type: Boolean, optional: true },
        // Arranging with the keyboard: arrows move, Shift+arrows resize.
        onArrangeKey: { type: Function, optional: true },
        // Designer controls, for the owner, editors and administrators.
        canEdit: { type: Boolean, optional: true },
        onEdit: { type: Function, optional: true },
        onDuplicate: { type: Function, optional: true },
        onRemove: { type: Function, optional: true },
        // Paging of a list widget.
        onPage: { type: Function, optional: true },
        // Drill-down: a click on a segment goes one level down, a breadcrumb
        // goes back up. Without them (the wallboard) a click opens records.
        onDrill: { type: Function, optional: true },
        onDrillUp: { type: Function, optional: true },
        // Cross-filtering (1.1.15): this widget's selection, what selecting
        // does, and whether a plain click selects (the dashboard's option).
        selection: { type: [Object, { value: null }], optional: true },
        onSelect: { type: Function, optional: true },
        clickFilters: { type: Boolean, optional: true },
        // Data alerts (1.1.15): "Set an alert" on a tile or a KPI.
        onAlert: { type: Function, optional: true },
        // 1.1.16: the widget re-reads itself on a timer - a "Live" badge.
        live: { type: Boolean, optional: true },
    };

    /** The 1.0.0 class name of one part of the card, on a display card only. */
    wallboardClass(part) {
        return this.props.display ? WALLBOARD_CLASSES[part] : "";
    }

    /** Arranging: the keys go to the dashboard, which owns the layout. */
    onKeydown(ev) {
        if (this.props.editing && this.props.onArrangeKey && ev.target === ev.currentTarget) {
            this.props.onArrangeKey(ev);
        }
    }

    get arrangeLabel() {
        const widget = this.props.widget;
        return `${widget.name}: column ${widget.column + 1}, row ${widget.row + 1}, ${widget.width} by ${widget.height}. Arrows move it, Shift+arrows resize it.`;
    }

    get isChart() {
        return !["tile", "kpi", "list"].includes(this.props.widget.kind);
    }

    /**
     * Large numbers, shortened.
     *
     * A tile is a few centimetres wide and 1,284,900.00 does not fit in it. The
     * full figure stays in the title attribute, so hovering gives the number
     * somebody is about to put in a report. An average over nothing is not
     * zero: it is a dash.
     */
    get display() {
        return formatCompact(this.props.widget.value ?? null, this.props.widget);
    }

    get exact() {
        return formatExact(this.props.widget.value ?? null, this.props.widget);
    }

    /**
     * Which way the figure went, and whether that is good news. "new" when
     * there was nothing before; "no change" when both are zero or equal. The
     * colour follows the designer's "higher is better" - a rise in
     * complaints is red.
     */
    get change() {
        const widget = this.props.widget;
        const trend = widget.trend;
        if (trend === "new") {
            return { text: _t("new"), icon: "fa-star", tone: "text-info", note: "" };
        }
        if (trend === "same") {
            return {
                text: _t("no change"),
                icon: "fa-minus",
                tone: "text-muted",
                note: "",
            };
        }
        const change = widget.change;
        if (change === undefined || change === null) {
            return null;
        }
        const up = change >= 0;
        let tone = up ? "text-success" : "text-danger";
        if (widget.trend_good === true) {
            tone = "text-success";
        } else if (widget.trend_good === false) {
            tone = "text-danger";
        }
        return {
            text: `${up ? "+" : ""}${formatFloat(change, { digits: [0, 1] })}%`,
            icon: up ? "fa-arrow-up" : "fa-arrow-down",
            tone,
            note: _t("on the period before"),
        };
    }

    get target() {
        const widget = this.props.widget;
        if (!widget.target_display || widget.target_display === "none") {
            return null;
        }
        const progress =
            widget.target_display === "progress" &&
            widget.progress !== undefined &&
            widget.progress !== null
                ? widget.progress
                : null;
        return {
            text: formatExact(widget.target ?? 0, widget),
            progress,
            width: progress === null ? 0 : Math.max(0, Math.min(100, progress)),
            label:
                progress === null ? "" : `${formatFloat(progress, { digits: [0, 0] })}%`,
        };
    }

    /**
     * A list cell, with numbers formatted the way the rest of Odoo formats
     * them - thousands separated, the widget's decimals, right-aligned by the
     * template. A column of raw 1186.5 next to 415.5 is a column nobody can
     * scan.
     */
    formatCell(value, index) {
        const widget = this.props.widget;
        const column = widget.columns[index];
        if (column && column.numeric && typeof value === "number") {
            const text = formatFloat(value, { digits: [0, digitsFor(widget, value)] });
            return column.monetary ? withUnit(text, widget) : text;
        }
        return value;
    }

    get pager() {
        const widget = this.props.widget;
        if (widget.kind !== "list" || !widget.total || !widget.page_size) {
            return null;
        }
        const first = widget.page * widget.page_size + 1;
        const last = Math.min(widget.total, first + widget.rows.length - 1);
        return {
            text: _t("%(first)s-%(last)s of %(total)s", {
                first,
                last,
                total: widget.total,
            }),
            hasPrevious: widget.page > 0,
            hasNext: last < widget.total,
            show: widget.total > widget.page_size,
        };
    }

    get truncatedNote() {
        const widget = this.props.widget;
        if (!widget.truncated) {
            return "";
        }
        return _t("Only the first %(count)s groups are shown.", {
            count: widget.shown || widget.labels?.length || 0,
        });
    }

    get showTools() {
        const props = this.props;
        return !props.editing && !props.display && (!props.widget.error || props.canEdit);
    }

    get showMenu() {
        return Boolean(this.props.canEdit && this.props.onEdit && !this.props.display);
    }

    page(step) {
        if (this.props.onPage) {
            this.props.onPage(this.props.widget.page + step);
        }
    }

    openRow(index) {
        const widget = this.props.widget;
        if (!widget.click_through || this.props.display) {
            return;
        }
        this.props.onOpen({ recordId: widget.record_ids?.[index] });
    }

    /**
     * A chart segment: turn the clicked index into the keys the server sent.
     * With a drill level below this one the card drills into the segment;
     * on the last level - or on "Others", which cannot be drilled - it opens
     * the records.
     */
    onSegment(hit) {
        const widget = this.props.widget;
        if (this.props.display || !hit) {
            return;
        }
        const segment = {};
        if (widget.keys && hit.index < widget.keys.length) {
            segment.key = widget.keys[hit.index];
        }
        if (widget.series_keys && hit.datasetIndex < widget.series_keys.length) {
            segment.series_key = widget.series_keys[hit.datasetIndex];
        }
        if (this.selects(hit)) {
            if (!this.isOthers(segment.key) && !this.isOthers(segment.series_key)) {
                this.props.onSelect(segment);
            }
            return;
        }
        if (this.canDrillInto(segment)) {
            this.props.onDrill(segment);
            return;
        }
        if (!widget.click_through) {
            return;
        }
        this.props.onOpen(Object.keys(segment).length ? { segment } : undefined);
    }

    /** Whether a click selects (cross-filtering) rather than opens or drills. */
    selects(hit) {
        return Boolean(this.props.onSelect && this.props.clickFilters && !this.props.display
                       && !hit?.modifier);
    }

    isOthers(key) {
        return key !== null && typeof key === "object";
    }

    // ------------------------------------------------------- pivot table

    get pivot() {
        return this.props.widget.pivot || { rows: [], columns: [] };
    }

    formatValue(value) {
        return formatExact(value ?? null, this.props.widget);
    }

    /** A pivot cell, a row or column header, or a total: select or open. */
    onPivot(segment, ev) {
        if (this.props.display) {
            return;
        }
        if (this.selects({ modifier: ev && (ev.ctrlKey || ev.metaKey) })) {
            this.props.onSelect(segment);
            return;
        }
        if (this.props.widget.click_through) {
            this.props.onOpen({ segment });
        }
    }

    isCellPicked(rowKey, columnKey) {
        const selection = this.props.selection;
        if (!selection) {
            return false;
        }
        const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
        const rowOk = !selection.keys?.length || selection.keys.some((key) => same(key, rowKey));
        const columnOk = !("series_key" in selection) || same(selection.series_key, columnKey);
        return rowOk && columnOk;
    }

    get columnsNote() {
        return this.props.widget.columns_truncated
            ? _t("Only the first %(count)s columns are shown.", { count: this.pivot.columns.length })
            : "";
    }

    // ------------------------------------------------------------- slicer

    isPicked(key) {
        const keys = this.props.selection?.keys || [];
        return keys.some((picked) => JSON.stringify(picked ?? null) === JSON.stringify(key ?? null));
    }

    /** A slicer value: picked or unpicked; several may be picked. */
    pick(key) {
        if (!this.props.onSelect || this.props.display) {
            return;
        }
        const keys = this.props.selection?.keys || [];
        const next = this.isPicked(key)
            ? keys.filter((picked) => JSON.stringify(picked ?? null) !== JSON.stringify(key ?? null))
            : [...keys, key];
        this.props.onSelect(next.length ? { keys: next } : null);
    }

    clearPicks() {
        if (this.props.onSelect) {
            this.props.onSelect(null);
        }
    }

    /** The big figure above a dot column or range chart. */
    get headline() {
        const headline = this.props.widget.headline;
        if (!headline) {
            return null;
        }
        return {
            text: formatCompact(headline.value ?? null, this.props.widget),
            exact: formatExact(headline.value ?? null, this.props.widget),
        };
    }

    get showAlert() {
        const props = this.props;
        return Boolean(props.onAlert && !props.display && !props.editing
                       && ["tile", "kpi"].includes(props.widget.kind) && !props.widget.error);
    }

    canDrillInto(segment) {
        const drill = this.props.widget.drill;
        if (!drill?.can_drill || !this.props.onDrill || !("key" in segment)) {
            return false;
        }
        const isOthers = (key) => key !== null && typeof key === "object";
        return !isOthers(segment.key) && !isOthers(segment.series_key);
    }

    /** The breadcrumb strip: "All > Contact > Belgium", every crumb but the
     * last one a way back up. */
    get crumbs() {
        const drill = this.props.widget.drill;
        if (!drill || !drill.level || !drill.crumbs) {
            return [];
        }
        return drill.crumbs.map((label, level) => ({
            label,
            level,
            current: level === drill.crumbs.length - 1,
        }));
    }

    get canDrillHint() {
        const drill = this.props.widget.drill;
        return Boolean(drill?.can_drill && this.props.onDrill && !this.props.display);
    }

    drillUp(level) {
        if (this.props.onDrillUp) {
            this.props.onDrillUp(level);
        }
    }

    get notFiltered() {
        const names = this.props.widget.not_filtered;
        if (!names || !names.length) {
            return "";
        }
        return _t("Filter not applied: %(names)s", { names: names.join(", ") });
    }

    get style() {
        const widget = this.props.widget;
        return (
            `grid-column: ${widget.column + 1} / span ${widget.width};` +
            `grid-row: ${widget.row + 1} / span ${widget.height};` +
            // Read by the dashboard's one-column layout between phone and
            // desktop widths, which drops the grid position but keeps the
            // height (dashboard.scss).
            `--kx-rows: ${widget.height};`
        );
    }
}
