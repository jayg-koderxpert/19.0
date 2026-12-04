import { Component, onMounted, onWillUnmount, useExternalListener, useRef, useState } from "@odoo/owl";
import {
    appearance,
    boardKey,
    clearOverride,
    clearPreview,
    countOverriding,
    MODE_KEYS,
    overridesOf,
    resetEverything,
    resolve,
    setDefaults,
    setOverride,
    setPreview,
    styleOf,
} from "./appearance_store";
import { LayoutManager } from "./layout_manager";
import { ThemeManager, hslToRgb, normaliseHex, rgbToHsl } from "./theme_manager";
import { SideMenuIcon } from "./side_menu_icon";

const MODE_LABELS = { light: "Light", dark: "Dark", auto: "Auto" };
// The Glass and KX themes are one setting to the reader: the style.
const FIELD_LABELS = { navPosition: "menu position", themeColor: "colour", mode: "mode", glass: "style", kx: "style" };

/** "#rrggbb" for an [r, g, b]. */
function toHex(rgb) {
    return "#" + rgb.map((c) => Math.round(c).toString(16).padStart(2, "0")).join("");
}

function hexToRgb(hex) {
    const value = parseInt(hex.slice(1), 16);
    return [(value >> 16) & 255, (value >> 8) & 255, value & 255];
}

/**
 * The Appearance panel. It edits the dashboard on screen by default; the
 * scope switch makes the same controls edit the defaults for every
 * dashboard instead.
 *
 * - This dashboard only: every change is saved as this dashboard's override
 *   at once (a colour being dragged: shown live, saved when the drag pauses).
 * - All dashboards: changes are shown on this dashboard and staged; nothing
 *   is saved until "Apply to all dashboards" is confirmed, which sets the
 *   defaults and removes those fields from every dashboard's overrides.
 *
 * Native radio buttons, so the arrow keys move through each group. Esc
 * closes; Tab stays inside while it is open.
 */
export class AppearancePanel extends Component {
    static template = "kx_dashboard_designer.AppearancePanel";
    static components = { SideMenuIcon };
    static props = {
        close: Function,
        boardId: { type: [Number, Boolean], optional: true },
        boardName: { type: String, optional: true },
    };

    setup() {
        this.appearance = useState(appearance);
        this.panelRef = useRef("panel");
        this.layout = LayoutManager;
        this.modes = MODE_KEYS.map((key) => ({ key, label: MODE_LABELS[key] }));
        this.ui = useState({
            // No dashboard on screen ("nothing shared"): only the defaults.
            scope: this.hasBoard ? "board" : "all",
            /** Staged for "All dashboards", waiting for confirmation. */
            staged: {},
            confirmReset: false,
            /** What is typed in the hex field while it is typed; null shows the colour. */
            draft: null,
            invalid: false,
        });
        useExternalListener(window, "keydown", (ev) => this.onKeydown(ev), { capture: true });
        onMounted(() => {
            const panel = this.panelRef.el;
            const first = panel?.querySelector("input:checked") || panel?.querySelector("input, button");
            first?.focus({ preventScroll: true });
        });
        // Closing with an unconfirmed "All dashboards" change drops it.
        onWillUnmount(() => this.discardStaged());
    }

    get hasBoard() {
        return Boolean(boardKey(this.props.boardId));
    }

    get title() {
        return this.hasBoard ? this.props.boardName : "All dashboards";
    }

    /** What the controls show: this dashboard's settings, with anything staged. */
    get settings() {
        return resolve(this.appearance, this.appearance.activeId);
    }

    /**
     * Whether a field is this dashboard's own, or follows the default.
     * "style": the Glass or the KX theme, either.
     */
    isOwn(field) {
        const own = overridesOf(this.appearance, this.props.boardId);
        return field === "style" ? "glass" in own || "kx" in own : field in own;
    }

    /** The named theme on screen: "glass", "kx", or null. */
    get style() {
        return styleOf(this.settings);
    }

    get isVertical() {
        return LayoutManager.isVertical(this.appearance, this.appearance.activeId);
    }

    // ------------------------------------------------------------ changing

    /**
     * One change, in the chosen scope. `soon`: a colour being dragged -
     * shown at once, saved when the drag pauses.
     */
    change(patch, { soon = false } = {}) {
        const moves = "navPosition" in patch && patch.navPosition !== this.settings.navPosition;
        const update = () => {
            if (this.ui.scope === "board") {
                setOverride(this.props.boardId, patch, { soon });
            } else {
                this.ui.staged = { ...this.ui.staged, ...patch };
                setPreview(this.ui.staged);
            }
            ThemeManager.apply();
        };
        if (moves) {
            LayoutManager.change(update);
        } else {
            update();
        }
    }

    get stagedFields() {
        return [...new Set(Object.keys(this.ui.staged).map((name) => FIELD_LABELS[name]))];
    }

    /** How many dashboards set the staged fields themselves and would follow the default. */
    get stagedOverriding() {
        return countOverriding(Object.keys(this.ui.staged));
    }

    applyToAll() {
        const staged = this.ui.staged;
        this.ui.staged = {};
        LayoutManager.change(() => {
            clearPreview();
            setDefaults(staged, { forAll: true });
            ThemeManager.apply();
        });
    }

    discardStaged() {
        if (!Object.keys(this.ui.staged).length) {
            return;
        }
        this.ui.staged = {};
        LayoutManager.change(() => {
            clearPreview();
            ThemeManager.apply();
        });
    }

    setScope(scope) {
        this.discardStaged();
        this.ui.scope = scope;
    }

    resetThisDashboard() {
        LayoutManager.change(() => {
            clearOverride(this.props.boardId);
            ThemeManager.apply();
        });
    }

    resetEverything() {
        this.ui.confirmReset = false;
        this.ui.staged = {};
        this.ui.draft = null;
        this.ui.invalid = false;
        LayoutManager.change(() => {
            clearPreview();
            resetEverything();
            ThemeManager.apply();
        });
    }

    /** Whether this dashboard sets any appearance of its own (for "Reset this dashboard"). */
    get hasOwnSettings() {
        return Object.keys(overridesOf(this.appearance, this.props.boardId)).length > 0;
    }

    // ------------------------------------------------------- the styles

    /**
     * A named theme - "glass" or "kx" - on or off, in the chosen scope like
     * every other setting. It replaces the theme colour and mode while it is
     * on; they are kept, and come back when it is turned off. Turning one on
     * turns the other off, so a dashboard has one look.
     */
    toggleStyle(name) {
        const other = name === "glass" ? "kx" : "glass";
        this.change(this.style === name ? { [name]: false } : { [name]: true, [other]: false });
    }

    toggleGlass() {
        this.toggleStyle("glass");
    }

    toggleKx() {
        this.toggleStyle("kx");
    }

    // ---------------------------------------------------------- the colour

    get colour() {
        return normaliseHex(this.settings.themeColor) || "#2f6bff";
    }

    get hexValue() {
        return this.ui.draft ?? this.colour;
    }

    get hue() {
        return Math.round(rgbToHsl(hexToRgb(this.colour))[0]);
    }

    onPickerInput(ev) {
        this.ui.draft = null;
        this.change({ themeColor: ev.target.value.toLowerCase() }, { soon: true });
    }

    onPickerChange(ev) {
        this.change({ themeColor: ev.target.value.toLowerCase() });
    }

    /** Typed hex: a valid colour applies at once; anything else is flagged and ignored. */
    onHexInput(ev) {
        this.ui.draft = ev.target.value;
        const hex = normaliseHex(ev.target.value);
        this.ui.invalid = !hex;
        if (hex) {
            this.change({ themeColor: hex }, { soon: true });
        }
    }

    onHexChange(ev) {
        const hex = normaliseHex(ev.target.value);
        if (hex) {
            this.change({ themeColor: hex });
        }
        // Back to showing the colour in force (an invalid entry changed nothing).
        this.ui.draft = null;
        this.ui.invalid = false;
    }

    /** The hue slider keeps the colour's saturation and lightness. */
    hueColour(hue) {
        let [, s, l] = rgbToHsl(hexToRgb(this.colour));
        if (s < 0.08) {
            // A grey has no hue to turn: give the slider a colour to move.
            s = 0.7;
            l = 0.55;
        }
        return toHex(hslToRgb(Number(hue), s, l));
    }

    onHueInput(ev) {
        this.ui.draft = null;
        this.change({ themeColor: this.hueColour(ev.target.value) }, { soon: true });
    }

    onHueChange(ev) {
        this.change({ themeColor: this.hueColour(ev.target.value) });
    }

    // ---------------------------------------------------------- keyboard

    onKeydown(ev) {
        // A dialog above the panel handles its own keys.
        if (document.querySelector(".modal")) {
            return;
        }
        if (ev.key === "Escape") {
            ev.preventDefault();
            ev.stopPropagation();
            this.props.close();
        } else if (ev.key === "Tab") {
            this.keepFocusInside(ev);
        }
    }

    keepFocusInside(ev) {
        const panel = this.panelRef.el;
        if (!panel) {
            return;
        }
        const focusable = [
            ...panel.querySelectorAll("button:not([disabled]), input:not([disabled]), [tabindex='0']"),
        ].filter(
            (el) =>
                (el.offsetParent !== null || el.type === "radio") &&
                // The colour and mode stand aside while the Glass theme is on.
                !el.closest("fieldset[disabled]")
        );
        // One stop per radio group, as the browser tabs through them.
        const stops = focusable.filter(
            (el) =>
                el.type !== "radio" ||
                el.checked ||
                !panel.querySelector(`input[name='${el.name}']:checked`)
        );
        if (!stops.length) {
            return;
        }
        const first = stops[0];
        const last = stops[stops.length - 1];
        if (!panel.contains(document.activeElement)) {
            ev.preventDefault();
            first.focus();
        } else if (ev.shiftKey && document.activeElement === first) {
            ev.preventDefault();
            last.focus();
        } else if (!ev.shiftKey && document.activeElement === last) {
            ev.preventDefault();
            first.focus();
        }
    }
}
