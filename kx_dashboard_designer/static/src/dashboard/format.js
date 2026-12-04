import { formatFloat } from "@web/views/fields/formatters";
import { _t } from "@web/core/l10n/translation";
import { browser } from "@web/core/browser/browser";

const { DateTime } = luxon;

/**
 * How a figure is written, in one place: the card, the chart's axis and
 * tooltips and the list cells all go through here, so "two decimals, in
 * euros" means the same thing everywhere on a widget.
 *
 * `widget.decimals` is null for "Automatic" (1.0.0's rule: whole numbers bare,
 * anything else to two places) or 0-4. `widget.currency` is false, or the
 * company currency's symbol and position.
 */
export function digitsFor(widget, value) {
    if (widget.decimals !== null && widget.decimals !== undefined) {
        return widget.decimals;
    }
    return Number.isInteger(value) ? 0 : 2;
}

export function withUnit(text, widget) {
    // "% of total" (1.1.15): a share, not an amount.
    if (widget.show_as === "percent") {
        return `${text}%`;
    }
    const currency = widget.currency;
    if (!currency) {
        return text;
    }
    return currency.position === "before"
        ? `${currency.symbol} ${text}`
        : `${text} ${currency.symbol}`;
}

/** The exact figure, as the title of a tile or a tooltip shows it. */
export function formatExact(value, widget) {
    if (value === null || value === undefined) {
        return "–";
    }
    const digits =
        widget.decimals !== null && widget.decimals !== undefined
            ? widget.decimals
            : widget.currency
              ? widget.currency.digits
              : 2;
    return withUnit(formatFloat(value, { digits: [0, digits] }), widget);
}

/**
 * A figure shortened to fit a tile: 1.3M rather than 1,284,900.00. A tile is a
 * few centimetres wide; the exact figure is in its title.
 */
export function formatCompact(value, widget) {
    if (value === null || value === undefined) {
        return "–";
    }
    const magnitude = Math.abs(value);
    const explicit = widget.decimals !== null && widget.decimals !== undefined;
    const short = (scaled, suffix) =>
        withUnit(
            `${formatFloat(scaled, { digits: [0, explicit ? widget.decimals : 1] })}${suffix}`,
            widget
        );
    if (magnitude >= 1e9) {
        return short(value / 1e9, "B");
    }
    if (magnitude >= 1e6) {
        return short(value / 1e6, "M");
    }
    if (magnitude >= 1e4) {
        return short(value / 1e3, "k");
    }
    return withUnit(formatFloat(value, { digits: [0, digitsFor(widget, value)] }), widget);
}

/**
 * An axis tick: short, no trailing zeros, the unit when there is one. A count
 * axis has whole-number ticks only (the chart sets that); anything else shows
 * at most the widget's decimals.
 */
export function formatTick(value, widget) {
    const magnitude = Math.abs(value);
    if (magnitude >= 1e4) {
        return formatCompact(value, widget);
    }
    const digits =
        widget.decimals !== null && widget.decimals !== undefined ? widget.decimals : 2;
    return withUnit(formatFloat(value, { digits: [0, digits], trailingZeros: false }), widget);
}

/**
 * A date bucket's label in the reader's language, from the ISO key the server
 * sends ("2026-07-01" for a month, a quarter or a week; "2026-07-01 14:00:00"
 * for an hour). The server's own label is kept for exports and as the
 * fallback when the key is not a date.
 */
export function formatBucket(key, interval, fallback) {
    if (typeof key !== "string" || !interval) {
        return fallback;
    }
    const value = DateTime.fromSQL(key);
    if (!value.isValid) {
        return fallback;
    }
    switch (interval) {
        case "year":
            return value.toFormat("yyyy");
        case "quarter":
            return String(
                _t("Q%(quarter)s %(year)s", {
                    quarter: value.quarter,
                    year: value.toFormat("yyyy"),
                })
            );
        case "month":
            return value.toFormat("MMM yyyy");
        case "week":
            return String(
                _t("W%(week)s %(year)s", {
                    week: value.toFormat("WW"),
                    year: value.toFormat("kkkk"),
                })
            );
        case "hour":
            return value.toFormat("D HH:00");
        default:
            return value.toLocaleString(DateTime.DATE_MED);
    }
}

/** The labels a chart draws: localised dates where the axis is a date. */
export function displayLabels(widget) {
    const labels = widget.labels || [];
    const keys = widget.keys || [];
    if (!widget.key_interval) {
        return labels;
    }
    return labels.map((label, index) =>
        formatBucket(keys[index], widget.key_interval, label)
    );
}

/**
 * localStorage, read and written without ever throwing: a private window, a
 * full quota or blocked site data must cost the reader a remembered setting,
 * never the dashboard.
 */
export const memory = {
    get(key, fallback = null) {
        try {
            const raw = browser.localStorage.getItem(key);
            return raw === null ? fallback : JSON.parse(raw);
        } catch {
            return fallback;
        }
    },
    set(key, value) {
        try {
            browser.localStorage.setItem(key, JSON.stringify(value));
        } catch {
            // Nothing to do: remembering is a convenience.
        }
    },
    /**
     * Move what an older key remembered to its current key, once. A value
     * already under the current key wins; the old key is removed either way,
     * so the move never repeats and nothing is left behind.
     */
    adopt(oldKey, newKey) {
        try {
            const old = browser.localStorage.getItem(oldKey);
            if (old === null) {
                return;
            }
            if (browser.localStorage.getItem(newKey) === null) {
                browser.localStorage.setItem(newKey, old);
            }
            browser.localStorage.removeItem(oldKey);
        } catch {
            // As above: a refused storage costs the setting, nothing else.
        }
    },
};
