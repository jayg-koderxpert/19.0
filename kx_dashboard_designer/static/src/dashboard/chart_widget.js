import { _t } from "@web/core/l10n/translation";
import { Component, onWillStart, onWillUnmount, useEffect, useRef } from "@odoo/owl";
import { loadBundle } from "@web/core/assets";
import { getColor } from "@web/core/colors/colors";
import { cookie } from "@web/core/browser/cookie";
import { useBus } from "@web/core/utils/hooks";
import { displayLabels, formatExact, formatTick } from "./format";
import { appearanceBus } from "./appearance_store";
import { ThemeManager } from "./theme_manager";

/** How many --chart-N variables the dashboard theme defines (theme_manager.js). */
const SERIES_COLOURS = 6;

/** A colour with an alpha, for the fill under an area chart: "#rrggbb" or "rgb()". */
function withAlpha(colour, alpha) {
    if (typeof colour !== "string" || colour.startsWith("rgba")) {
        return colour;
    }
    if (colour.startsWith("#")) {
        const value = parseInt(colour.slice(1, 7), 16);
        return `rgba(${(value >> 16) & 255}, ${(value >> 8) & 255}, ${value & 255}, ${alpha})`;
    }
    return colour.replace("rgb(", "rgba(").replace(")", `,${alpha})`);
}

/** ``colour`` with its alpha multiplied by ``factor`` (hex, rgb or rgba). */
function fadeColour(colour, factor) {
    if (typeof colour !== "string") {
        return colour;
    }
    const rgba = colour.match(/^rgba?\(([^)]+)\)$/);
    if (rgba) {
        const [r, g, b, a = 1] = rgba[1].split(",").map((part) => parseFloat(part));
        return `rgba(${r}, ${g}, ${b}, ${a * factor})`;
    }
    return withAlpha(colour, factor);
}

/**
 * What Chart.js does not draw itself (1.1.16), drawn after the datasets:
 * - dot columns: each bar (left in place, invisible, as the hover and click
 *   area) becomes a column of dots in its colour; a part of a dot at the top
 *   is a lighter dot;
 * - range charts: each capsule's average as a dot on a stem down to the axis;
 * - a reference line: a dashed line across the chart at a value.
 */
const extrasPlugin = {
    id: "kxExtras",
    afterDatasetsDraw(chart, _args, options) {
        const { ctx, chartArea } = chart;
        if (!chartArea) {
            return;
        }
        ctx.save();
        chart.data.datasets.forEach((dataset, datasetIndex) => {
            const meta = chart.getDatasetMeta(datasetIndex);
            if (meta.hidden || !chart.isDatasetVisible(datasetIndex)) {
                return;
            }
            if (dataset.kxDots) {
                drawDots(ctx, meta, dataset);
            }
            if (dataset.kxAverage) {
                drawAverages(ctx, chart, meta, dataset);
            }
        });
        if (options && options.reference !== null && options.reference !== undefined) {
            drawReference(ctx, chart, options);
        }
        ctx.restore();
    },
};

function drawDots(ctx, meta, dataset) {
    meta.data.forEach((element, index) => {
        const { x, y, base, width } = element.getProps(["x", "y", "base", "width"], true);
        if (!Number.isFinite(y) || !Number.isFinite(base)) {
            return;
        }
        const height = Math.abs(base - y);
        const direction = y <= base ? -1 : 1;
        const diameter = Math.max(3, Math.min(width * 0.9, 26));
        const pitch = diameter * 1.16;
        let count = Math.floor(height / pitch);
        let rest = height / pitch - count;
        if (!count && height > 0) {
            count = 0;
            rest = 1;
        }
        const colour = Array.isArray(dataset.kxDots) ? dataset.kxDots[index] : dataset.kxDots;
        const dot = (position, fill) => {
            ctx.beginPath();
            ctx.fillStyle = fill;
            ctx.arc(x, base + direction * (pitch * position + pitch / 2), diameter / 2, 0, Math.PI * 2);
            ctx.fill();
        };
        for (let position = 0; position < count; position++) {
            dot(position, colour);
        }
        if (rest >= 0.3) {
            dot(count, fadeColour(colour, 0.45));
        }
    });
}

function drawAverages(ctx, chart, meta, dataset) {
    const scale = chart.scales[meta.yAxisID || "y"];
    const bottom = chart.chartArea.bottom;
    meta.data.forEach((element, index) => {
        const average = dataset.kxAverage[index];
        if (average === null || average === undefined) {
            return;
        }
        const x = element.x;
        const y = scale.getPixelForValue(average);
        ctx.strokeStyle = fadeColour(dataset.kxColour, 0.55);
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(x, bottom);
        ctx.stroke();
        ctx.fillStyle = dataset.kxColour;
        ctx.beginPath();
        ctx.arc(x, y, 4, 0, Math.PI * 2);
        ctx.fill();
    });
}

function drawReference(ctx, chart, options) {
    const area = chart.chartArea;
    const horizontal = chart.options.indexAxis !== "y";
    const scale = horizontal ? chart.scales.y : chart.scales.x;
    if (!scale) {
        return;
    }
    const position = scale.getPixelForValue(options.reference);
    ctx.strokeStyle = options.colour || "rgba(128, 128, 128, 0.8)";
    ctx.lineWidth = 1;
    ctx.setLineDash([5, 5]);
    ctx.beginPath();
    if (horizontal) {
        if (position < area.top || position > area.bottom) {
            return;
        }
        ctx.moveTo(area.left, position);
        ctx.lineTo(area.right, position);
    } else {
        if (position < area.left || position > area.right) {
            return;
        }
        ctx.moveTo(position, area.top);
        ctx.lineTo(position, area.bottom);
    }
    ctx.stroke();
    ctx.setLineDash([]);
}

/**
 * One chart, drawn with the Chart.js that Odoo already ships.
 *
 * `loadBundle("web.chartjs_lib")` is how the standard graph view gets it, and
 * once loaded `Chart` is a global. Nothing is vendored here: the product this
 * replaces bundles amCharts 5 *and* its own copy of Chart.js, about 12 MB of
 * assets carrying a commercial licence, for charts Odoo's own library draws.
 */

/** How each of our kinds maps onto a Chart.js type and its options. */
const KINDS = {
    bar: { type: "bar" },
    // Columns and a line over the same groups (1.1.15): the line is a second
    // measure, on its own axis on the right.
    combo: { type: "bar", combo: true },
    // Dot columns (1.1.16): a column of dots per group; with a Split By the
    // series stack, in tones of one colour.
    dot_column: { type: "bar", dots: true },
    // Range (1.1.16): each group's lowest to highest value as a capsule, its
    // average as a dot on a stem.
    range: { type: "bar", range: true },
    // Columns with each series stacked on the one below (1.1.11): with a
    // Split By, every column is the group's total, cut into its series.
    stacked_bar: { type: "bar", stacked: true },
    horizontal_bar: { type: "bar", indexAxis: "y" },
    line: { type: "line" },
    area: { type: "line", fill: true },
    pie: { type: "pie", perPoint: true },
    doughnut: { type: "doughnut", perPoint: true },
    polar: { type: "polarArea", perPoint: true },
    radar: { type: "radar" },
    // Chart.js gives a scatter chart a numeric horizontal axis and expects
    // {x, y} points. Our figures are one number per named group, which a
    // numeric axis cannot place - every point was skipped and the plot came
    // out empty. On a category axis each group has its own place, so the
    // points are drawn, keep the groups' order, and clicks still say which
    // group was hit.
    scatter: { type: "scatter", categoryX: true },
};

export class ChartWidget extends Component {
    static template = "kx_dashboard_designer.ChartWidget";
    static props = {
        figures: Object,
        onSlice: { type: Function, optional: true },
        // Cross-filtering (1.1.15): what is selected on this chart; the rest
        // is drawn faded.
        selected: { type: [Object, { value: null }], optional: true },
    };

    setup() {
        this.canvasRef = useRef("canvas");
        this.chart = null;

        onWillStart(() => loadBundle("web.chartjs_lib"));

        // Built once, then updated in place.
        //
        // The obvious version is `useEffect(() => this.render_())` with no
        // dependencies, which destroys and recreates the chart after every
        // patch. It looks harmless and is not: dragging a card patches the DOM
        // on every pointer move, so the chart is torn down and rebuilt dozens
        // of times a second, and it comes out of that permanently blank -
        // every chart with an axis, while the doughnuts survived, which is the
        // kind of asymmetry that makes it look like a data problem.
        //
        // Rebuilding on each frame would be wasteful even if it worked.
        useEffect(
            () => {
                this.sync();
            },
            () => [this.props.figures, this.props.selected]
        );
        onWillUnmount(() => this.destroy_());
        // On the dashboard screen, a theme change re-colours the chart in
        // place (theme_manager.js); elsewhere nothing triggers it.
        useBus(appearanceBus, "THEME_CHANGED", () => this.sync());
    }

    /**
     * The theme's colours, read from the CSS variables ThemeManager writes on
     * the page root while a dashboard is on screen - the same ones the cards
     * and text use, so a chart on the dashboard or in its Add/Edit widget
     * dialog always matches. Null where there is no theme (the widget form on
     * its own page, the wallboard): Odoo's own palette and Chart.js's colours.
     */
    get theme() {
        const canvas = this.canvasRef.el;
        if (!canvas || !document.documentElement.classList.contains("o_kx_themed")) {
            return null;
        }
        // The values ThemeManager wrote, not getComputedStyle(): while a
        // dashboard switch fades the colours, computed values are halfway
        // between two themes, and a chart drawn then would keep them.
        const vars = ThemeManager.vars;
        const read = (name) => (vars[name] || "").trim();
        const series = Array.from({ length: SERIES_COLOURS }, (_v, i) => read(`--chart-${i + 1}`));
        if (!series[0]) {
            return null;
        }
        return {
            series,
            text: read("--text"),
            muted: read("--muted"),
            line: read("--line"),
            surface: read("--surface"),
            lineStrong: read("--line-strong"),
        };
    }

    destroy_() {
        if (this.chart) {
            this.chart.destroy();
            this.chart = null;
        }
    }

    /**
     * Odoo's own palette, so a dashboard and a graph view of the same data agree.
     *
     * The third argument matters and is easy to miss: without it `getColor`
     * falls through to the extra-large palette, where adjacent indices are
     * neighbouring shades of one hue - so a three-slice doughnut comes out as
     * three blues. Telling it how many colours are needed gets a palette whose
     * entries are meant to be told apart.
     */
    colourAt(index, count) {
        if (this.currentTheme) {
            return this.currentTheme.series[index % SERIES_COLOURS];
        }
        return getColor(index, cookie.get("color_scheme"), count);
    }

    get config() {
        this.currentTheme = this.theme;
        const themed = this.currentTheme;
        const figures = this.props.figures;
        const kind = KINDS[figures.kind] || KINDS.bar;
        const labels = displayLabels(figures);
        const series = figures.series || [];

        const datasets = series.map((entry, index) => {
            // A pie has one series and wants a colour per slice; a bar chart
            // has one colour per series and would otherwise be a rainbow.
            const colours = kind.perPoint
                ? labels.map((_label, position) =>
                      this.colourAt(position, labels.length))
                : this.colourAt(index, series.length);
            return {
                label: entry.label,
                data: entry.data,
                backgroundColor: kind.fill
                    ? withAlpha(this.colourAt(index, series.length), 0.25)
                    : colours,
                borderColor: kind.perPoint
                    ? undefined
                    : this.colourAt(index, series.length),
                borderWidth: kind.perPoint ? 0 : 2,
                fill: Boolean(kind.fill),
                tension: figures.kind === "line" || figures.kind === "area" ? 0.3 : 0,
                pointRadius: figures.kind === "scatter" ? 5 : 3,
            };
        });
        // A combo chart's line: its own type and its own axis, drawn over the
        // columns.
        series.forEach((entry, index) => {
            if (entry.type === "line") {
                const colour = this.colourAt(index, series.length);
                Object.assign(datasets[index], {
                    type: "line",
                    yAxisID: "y1",
                    order: 0,
                    fill: false,
                    tension: 0.3,
                    borderWidth: 2,
                    pointRadius: 3,
                    backgroundColor: colour,
                    borderColor: colour,
                });
            } else if (kind.combo) {
                datasets[index].order = 1;
            }
        });
        if (kind.dots) {
            // One colour in tones (as many series as tones), else the palette.
            const tones = [1, 0.45, 0.24];
            const primary = this.colourAt(0, 1);
            datasets.forEach((dataset, index) => {
                dataset.backgroundColor =
                    series.length <= tones.length
                        ? fadeColour(primary, tones[index])
                        : this.colourAt(index, series.length);
                Object.assign(dataset, { barPercentage: 0.94, categoryPercentage: 0.92 });
            });
        }
        if (kind.range) {
            series.forEach((entry, index) => {
                const colour = this.colourAt(index, series.length);
                Object.assign(datasets[index], {
                    data: entry.data.map((_value, point) =>
                        entry.low?.[point] === null || entry.low?.[point] === undefined
                            ? null
                            : [entry.low[point], entry.high[point]]),
                    kxAverage: entry.data,
                    kxColour: colour,
                    backgroundColor: fadeColour(colour, 0.4),
                    hoverBackgroundColor: colour,
                    borderWidth: 0,
                    borderRadius: 999,
                    borderSkipped: false,
                    barPercentage: 0.6,
                    categoryPercentage: 0.55,
                    maxBarThickness: 14,
                    // A group of one record still gets a capsule.
                    minBarLength: 6,
                });
            });
        }
        // Cross-filtering: what is selected keeps its colour, the rest fades.
        const selected = this.props.selected;
        if (selected) {
            const keys = figures.keys || [];
            const seriesKeys = figures.series_keys || [];
            const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
            const picked = (point, datasetIndex) =>
                (!selected.keys?.length || selected.keys.some((key) => same(key, keys[point]))) &&
                (!("series_key" in selected) || same(selected.series_key, seriesKeys[datasetIndex]));
            datasets.forEach((dataset, datasetIndex) => {
                if (dataset.type === "line") {
                    return;
                }
                const base = dataset.backgroundColor;
                dataset.backgroundColor = labels.map((_label, point) => {
                    const colour = Array.isArray(base) ? base[point] : base;
                    return picked(point, datasetIndex) ? colour : withAlpha(colour, 0.22);
                });
            });
        }

        if (kind.dots) {
            // The dots are drawn by the plugin; the bars stay as hit areas.
            for (const dataset of datasets) {
                dataset.kxDots = dataset.backgroundColor;
                dataset.backgroundColor = "rgba(0, 0, 0, 0)";
                dataset.hoverBackgroundColor = "rgba(0, 0, 0, 0)";
                dataset.borderWidth = 0;
            }
        }

        const axes = ["pie", "doughnut", "polar", "radar"].includes(figures.kind);
        // Legend: the designer's choice, else 1.0.0's rule - a legend only
        // when there is more than one series, or slices to tell apart.
        const autoLegend = Boolean(datasets.length > 1 || kind.perPoint);
        const legend =
            figures.legend === "show" ? true : figures.legend === "hide" ? false : autoLegend;
        const valueAxis = kind.indexAxis === "y" ? "x" : "y";
        const scales = axes
            ? {}
            : {
                  [valueAxis]: {
                      beginAtZero: true,
                      ticks: {
                          precision: figures.measure === "count" ? 0 : undefined,
                          callback: (value) => formatTick(value, figures),
                      },
                  },
              };
        if (kind.categoryX) {
            scales.x = { type: "category", offset: true };
        }
        const lineFormat = { ...figures, show_as: false, currency: false, decimals: null };
        if (kind.combo && series.some((entry) => entry.type === "line")) {
            scales.y1 = {
                position: "right",
                beginAtZero: true,
                grid: { drawOnChartArea: false },
                ticks: { callback: (value) => formatTick(value, lineFormat) },
            };
        }
        if (kind.stacked || (kind.dots && series.length > 1)) {
            scales.x = { ...(scales.x || {}), stacked: true };
            scales.y = { ...(scales.y || {}), stacked: true };
        }
        if (kind.range && scales.y) {
            scales.y.beginAtZero = false;
        }
        const reference =
            typeof figures.reference === "number" && !axes ? figures.reference : null;
        if (reference !== null && scales[valueAxis]) {
            // The line is always on the chart, however far from the data.
            scales[valueAxis].suggestedMax = reference;
            if (reference < 0 || kind.range) {
                scales[valueAxis].suggestedMin = reference;
            }
        }
        if (themed) {
            // Text and grid lines in the theme's colours: Chart.js's dark grey
            // on white disappears on a dark backdrop.
            const ink = { color: themed.muted };
            const rule = { color: themed.line };
            if (axes) {
                if (["polar", "radar"].includes(figures.kind)) {
                    scales.r = {
                        grid: rule,
                        angleLines: rule,
                        pointLabels: ink,
                        ticks: { ...ink, backdropColor: "transparent" },
                    };
                }
            } else {
                for (const axis of scales.y1 ? ["x", "y", "y1"] : ["x", "y"]) {
                    scales[axis] = {
                        ...(scales[axis] || {}),
                        grid: rule,
                        border: rule,
                        ticks: { ...(scales[axis]?.ticks || {}), ...ink },
                    };
                }
            }
        }
        if (kind.dots) {
            // A field of dots reads without a value axis or grid; the room on
            // top keeps the highest column's last dot inside the chart.
            scales.y = { ...(scales.y || {}), display: false, grace: "10%" };
            scales.x = { ...(scales.x || {}), grid: { display: false }, border: { display: false } };
        }
        return {
            type: kind.type,
            data: { labels, datasets },
            plugins: [extrasPlugin],
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: kind.indexAxis || "x",
                animation: { duration: 250 },
                plugins: {
                    kxExtras: {
                        reference,
                        colour: themed ? themed.lineStrong || themed.muted : undefined,
                    },
                    // One series carries no information a legend can add - the
                    // widget's own title already says what it is. Boolean() is
                    // not decoration: `kind.perPoint` is undefined for most
                    // kinds, and Chart.js reads undefined as "unset" and falls
                    // back to its default of true, so every single-series chart
                    // drew a legend with exactly one entry in it.
                    legend: {
                        display: legend,
                        position: "bottom",
                        labels: {
                            boxWidth: 12,
                            usePointStyle: true,
                            ...(themed ? { color: themed.muted } : {}),
                            // Dot columns: the bars are invisible, the legend
                            // takes the dots' colours.
                            ...(kind.dots || kind.range
                                ? {
                                      generateLabels: (chart) =>
                                          Chart.defaults.plugins.legend.labels
                                              .generateLabels(chart)
                                              .map((item) => {
                                                  const dataset = chart.data.datasets[item.datasetIndex] || {};
                                                  const dots = dataset.kxDots || dataset.kxColour;
                                                  const colour = Array.isArray(dots) ? dots[0] : dots;
                                                  return { ...item, fillStyle: colour, strokeStyle: colour };
                                              }),
                                  }
                                : {}),
                        },
                    },
                    tooltip: {
                        intersect: false,
                        mode: "nearest",
                        // Chart.js's tooltip is near-black whatever the page.
                        ...(themed
                            ? {
                                  backgroundColor: themed.surface,
                                  titleColor: themed.text,
                                  bodyColor: themed.text,
                                  borderColor: themed.lineStrong,
                                  borderWidth: 1,
                              }
                            : {}),
                        callbacks: {
                            label: (item) => {
                                const name = item.dataset.label || item.label || "";
                                const raw = kind.indexAxis === "y" ? item.parsed.x : item.parsed.y;
                                const value =
                                    typeof item.raw === "number" ? item.raw : raw;
                                const format = item.dataset.type === "line" ? lineFormat : figures;
                                if (item.dataset.kxAverage && Array.isArray(item.raw)) {
                                    const average = item.dataset.kxAverage[item.dataIndex];
                                    return _t("%(name)s: average %(average)s (%(low)s to %(high)s)", {
                                        name,
                                        average: formatExact(average, format),
                                        low: formatExact(item.raw[0], format),
                                        high: formatExact(item.raw[1], format),
                                    });
                                }
                                return `${name}: ${formatExact(value, format)}`;
                            },
                            // A stacked column: what the whole column adds up to.
                            footer: (items) => {
                                if (!kind.stacked || !items.length) {
                                    return "";
                                }
                                const index = items[0].dataIndex;
                                const total = items[0].chart.data.datasets.reduce(
                                    (sum, dataset) => sum + (Number(dataset.data[index]) || 0),
                                    0
                                );
                                return _t("Total: %(total)s", { total: formatExact(total, figures) });
                            },
                        },
                    },
                },
                scales,
                onClick: (event, elements) => this.onClick(elements, event),
            },
        };
    }

    /**
     * The clicked bar, point or slice: which group (`index`) and which series
     * (`datasetIndex`). The card turns that into the raw keys the server
     * returned, and the server checks them before building the domain.
     */
    onClick(elements, event) {
        if (this.props.onSlice && elements.length) {
            const native = event?.native;
            this.props.onSlice({
                index: elements[0].index,
                datasetIndex: elements[0].datasetIndex,
                // Ctrl / Cmd + click: open or drill even where a click filters.
                modifier: Boolean(native && (native.ctrlKey || native.metaKey)),
            });
        }
    }

    sync() {
        const canvas = this.canvasRef.el;
        if (!canvas) {
            return;
        }
        const config = this.config;
        const kind = this.props.figures.kind;
        if (this.chart && this.kind !== kind) {
            // Another kind of chart - a drill-down level drawn as a line under
            // a bar chart, a pie below that, and the bars again on the way back
            // up. Chart.js cannot turn one type into another in place (its
            // controllers, scales and element types are fixed when it is
            // created), so the chart is rebuilt; only a change of kind does
            // this, never a refresh or a drag.
            this.destroy_();
        }
        this.kind = kind;
        if (this.chart) {
            this.chart.data = config.data;
            this.chart.options = config.options;
            // "none" - no animation. The figures have changed, not the story,
            // and a dashboard that re-animates every chart on each refresh is
            // exhausting to sit in front of.
            this.chart.update("none");
            return;
        }
        // eslint-disable-next-line no-undef
        this.chart = new Chart(canvas, config);
    }
}
