import { EventBus, reactive } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";

/**
 * Appearance settings: global defaults, and per-dashboard overrides keyed by
 * the dashboard's id.
 *
 *   {
 *     defaults:  { navPosition: "left", themeColor: "#2f6bff", mode: "auto", glass: false, kx: false,
 *                  navCollapsed: false },
 *     overrides: { "12": { navPosition: "top", themeColor: "#e53935" },
 *                  "17": { themeColor: "#fdd835" } }
 *   }
 *
 * An override holds only the fields changed for that dashboard; everything
 * else comes from the defaults: resolved = { ...defaults, ...overrides[id] }.
 * The key is the dashboard's database id, so renaming or reordering
 * dashboards changes nothing, and a new dashboard (no override) follows the
 * defaults.
 *
 * "navCollapsed" (the side menu folded to icons) is global only: it is about
 * the reader's screen, not about a dashboard.
 *
 * Components read `appearance` through useState() and re-render on a change.
 */

export const NAV_KEYS = ["left", "right", "top"];
export const MODE_KEYS = ["light", "dark", "auto"];
/** The fields a dashboard may override. */
export const OVERRIDABLE = ["navPosition", "themeColor", "mode", "glass", "kx"];

export const FACTORY_DEFAULTS = Object.freeze({
    navPosition: "left",
    themeColor: "#2f6bff",
    mode: "auto",
    /** The Glass theme (1.1.8): its own navy glass colours instead of the theme colour and mode. */
    glass: false,
    /**
     * The KX theme (1.1.17): light cards on a soft grey page, a dark header
     * with a magenta glow. Like the Glass theme it has its own colours; the
     * two are never on together (turning one on turns the other off).
     */
    kx: false,
    navCollapsed: false,
});
/** The dot beside a dashboard in the menus while it uses the Glass theme. */
export const GLASS_DOT = "#8fb0d6";
/** The dot beside a dashboard in the menus while it uses the KX theme. */
export const KX_DOT = "#b62fa6";
/** The colour every theme falls back to: never an empty or broken theme. */
export const DEFAULT_ACCENT = FACTORY_DEFAULTS.themeColor;

const STORAGE_KEY = "dashAppearance:v1";
/** 1.1.x kept one global setting under this key; read once, then dropped. */
const LEGACY_KEY = "kx_dashboard_designer.appearance";
const LEGACY_COLLAPSED_KEY = "kx_dashboard_designer.side_menu_collapsed";
const LEGACY_PRESETS = {
    ocean: "#3b82f6",
    violet: "#8b5cf6",
    emerald: "#10b981",
    sunset: "#f97316",
    rose: "#f43f5e",
    slate: "#64748b",
};
/** Saving while a colour is dragged waits this long for the drag to stop. */
const SAVE_DELAY = 300;

// ------------------------------------------------------------- validation

function validColour(value) {
    return typeof value === "string" && /^#[0-9a-f]{6}$/i.test(value) ? value.toLowerCase() : null;
}

/** Only the known fields, only valid values; anything else is dropped. */
function cleanFields(raw, fields) {
    const clean = {};
    if (!raw || typeof raw !== "object") {
        return clean;
    }
    if (fields.includes("navPosition") && NAV_KEYS.includes(raw.navPosition)) {
        clean.navPosition = raw.navPosition;
    }
    if (fields.includes("themeColor") && validColour(raw.themeColor)) {
        clean.themeColor = validColour(raw.themeColor);
    }
    if (fields.includes("mode") && MODE_KEYS.includes(raw.mode)) {
        clean.mode = raw.mode;
    }
    if (fields.includes("glass") && typeof raw.glass === "boolean") {
        clean.glass = raw.glass;
    }
    if (fields.includes("kx") && typeof raw.kx === "boolean") {
        clean.kx = raw.kx;
    }
    if (fields.includes("navCollapsed") && typeof raw.navCollapsed === "boolean") {
        clean.navCollapsed = raw.navCollapsed;
    }
    return clean;
}

/** A dashboard id as the key it is stored under ("12"); null if it is not one. */
export function boardKey(id) {
    const number = Number(id);
    return Number.isInteger(number) && number > 0 ? String(number) : null;
}

/** Settings read from anywhere (storage, a backend, another tab), made safe. */
export function cleanSettings(raw) {
    const defaults = {
        ...FACTORY_DEFAULTS,
        ...cleanFields(raw?.defaults, Object.keys(FACTORY_DEFAULTS)),
    };
    const overrides = {};
    for (const [id, value] of Object.entries(raw?.overrides || {})) {
        const key = boardKey(id);
        const fields = cleanFields(value, OVERRIDABLE);
        if (key && Object.keys(fields).length) {
            overrides[key] = fields;
        }
    }
    return { defaults, overrides };
}

// ---------------------------------------------------------- storage adapter

/**
 * Where the settings live. Today: this browser's localStorage, one key.
 *
 * To keep them per user on the server instead, replace these two functions
 * and nothing else - the UI only ever calls getSettings() and saveSettings():
 *
 *   async getSettings() {
 *       // e.g. rpc("/kx_dashboard_designer/appearance") returning
 *       // { defaults, overrides } for the current user
 *   },
 *   async saveSettings(settings) {
 *       // e.g. rpc("/kx_dashboard_designer/appearance/save", { settings })
 *   },
 *
 * Both may be async: loadSettings() and the debounced save await them.
 * Whatever comes back is passed through cleanSettings(), so a bad or partial
 * answer can never break the theme.
 */
export const storageAdapter = {
    getSettings() {
        try {
            const raw = browser.localStorage.getItem(STORAGE_KEY);
            if (raw) {
                return JSON.parse(raw);
            }
            return migrateLegacy();
        } catch {
            // Unreadable or blocked: the defaults stand.
            return null;
        }
    },
    saveSettings(settings) {
        try {
            browser.localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
        } catch {
            // Remembering is a convenience; the change itself has been applied.
        }
    },
};

/**
 * 1.1.x saved one setting for every dashboard; it becomes the defaults, so
 * nobody loses what they chose. Read once, then dropped.
 */
function migrateLegacy() {
    const raw = JSON.parse(browser.localStorage.getItem(LEGACY_KEY) || "null");
    const collapsed = browser.localStorage.getItem(LEGACY_COLLAPSED_KEY);
    if (!raw && collapsed === null) {
        return null;
    }
    const defaults = {};
    if (raw) {
        defaults.navPosition = raw.nav;
        defaults.themeColor = validColour(raw.accent) || LEGACY_PRESETS[raw.theme];
        defaults.mode = raw.mode;
        defaults.navCollapsed = raw.collapsed;
    }
    if (typeof defaults.navCollapsed !== "boolean" && collapsed !== null) {
        defaults.navCollapsed = collapsed === "1";
    }
    const settings = cleanSettings({ defaults, overrides: {} });
    storageAdapter.saveSettings(settings);
    browser.localStorage.removeItem(LEGACY_KEY);
    browser.localStorage.removeItem(LEGACY_COLLAPSED_KEY);
    return settings;
}

// -------------------------------------------------------------------- state

// A backend adapter answers with a promise: the defaults apply until it
// does, then its answer replaces them (replaceSettings, below).
const loaded = storageAdapter.getSettings();
const pending = loaded && typeof loaded.then === "function";
const initial = cleanSettings(pending ? null : loaded);

export const appearance = reactive({
    defaults: initial.defaults,
    overrides: initial.overrides,
    /** The dashboard on screen (its key), or null: the defaults apply. */
    activeId: null,
    /**
     * Shown on the dashboard on screen but not saved: a change waiting for
     * "Apply to all dashboards" to be confirmed.
     */
    preview: {},
    /** Not a setting: whether the screen is phone-sized (LayoutManager). */
    isMobile: false,
});

/** "THEME_CHANGED" once new colours are on the page (charts redraw on it). */
export const appearanceBus = new EventBus();

/**
 * The settings one dashboard uses: its overrides over the defaults - and, for
 * the dashboard on screen, any change being previewed.
 */
export function resolve(state, id) {
    const key = boardKey(id);
    const own = (key && state.overrides[key]) || {};
    const onScreen = key === state.activeId;
    return { ...state.defaults, ...own, ...(onScreen ? state.preview : {}) };
}

/** Show a change on the dashboard on screen without saving it. */
export function setPreview(patch) {
    appearance.preview = cleanFields({ ...appearance.preview, ...patch }, OVERRIDABLE);
}

export function clearPreview() {
    appearance.preview = {};
}

/** How many dashboards set any of `fields` themselves (and would lose it). */
export function countOverriding(fields) {
    return Object.values(appearance.overrides).filter((own) =>
        fields.some((name) => name in own)
    ).length;
}

/**
 * The named theme a dashboard's settings use: "glass", "kx", or null (the
 * theme colour and mode). The panel never leaves both on; settings stored
 * by hand with both on get the Glass theme, the older of the two.
 */
export function styleOf(settings) {
    if (settings?.glass) {
        return "glass";
    }
    return settings?.kx ? "kx" : null;
}

/** The theme colour one dashboard uses (for the dot beside it in the menus). */
export function resolveColour(state, id) {
    const settings = resolve(state, id);
    const style = styleOf(settings);
    return style === "glass" ? GLASS_DOT : style === "kx" ? KX_DOT : settings.themeColor;
}

/** The fields this dashboard sets itself (the rest follow the defaults). */
export function overridesOf(state, id) {
    const key = boardKey(id);
    return (key && state.overrides[key]) || {};
}

// ------------------------------------------------------------------ saving

let saveTimer = null;

function snapshot() {
    return {
        defaults: { ...appearance.defaults },
        overrides: Object.fromEntries(
            Object.entries(appearance.overrides).map(([id, value]) => [id, { ...value }])
        ),
    };
}

/** Save now. */
export function saveNow() {
    browser.clearTimeout(saveTimer);
    saveTimer = null;
    return storageAdapter.saveSettings(snapshot());
}

/** Save once changes stop for SAVE_DELAY (a colour being dragged). */
export function saveSoon() {
    browser.clearTimeout(saveTimer);
    saveTimer = browser.setTimeout(saveNow, SAVE_DELAY);
}

function save(soon) {
    if (soon) {
        saveSoon();
    } else {
        saveNow();
    }
}

// Leaving the page inside the delay still saves the last colour.
browser.addEventListener("pagehide", () => saveTimer && saveNow());

// ---------------------------------------------------------------- changing

/** Set fields for one dashboard only. A value equal to the default is still kept. */
export function setOverride(id, patch, { soon = false } = {}) {
    const key = boardKey(id);
    if (!key) {
        return setDefaults(patch, { soon });
    }
    const fields = cleanFields(patch, OVERRIDABLE);
    if (!Object.keys(fields).length) {
        return;
    }
    appearance.overrides[key] = { ...(appearance.overrides[key] || {}), ...fields };
    save(soon);
}

/**
 * Set the defaults. With `forAll`, the same fields are removed from every
 * dashboard's overrides, so every dashboard follows the new value.
 */
export function setDefaults(patch, { forAll = false, soon = false } = {}) {
    const fields = cleanFields(patch, Object.keys(FACTORY_DEFAULTS));
    if (!Object.keys(fields).length) {
        return;
    }
    Object.assign(appearance.defaults, fields);
    if (forAll) {
        for (const key of Object.keys(appearance.overrides)) {
            const kept = { ...appearance.overrides[key] };
            for (const name of Object.keys(fields)) {
                delete kept[name];
            }
            if (Object.keys(kept).length) {
                appearance.overrides[key] = kept;
            } else {
                delete appearance.overrides[key];
            }
        }
    }
    save(soon);
}

/** This dashboard follows the defaults again. */
export function clearOverride(id) {
    const key = boardKey(id);
    if (key && appearance.overrides[key]) {
        delete appearance.overrides[key];
        saveNow();
    }
}

/** Factory defaults, no overrides. */
export function resetEverything() {
    Object.assign(appearance.defaults, FACTORY_DEFAULTS);
    for (const key of Object.keys(appearance.overrides)) {
        delete appearance.overrides[key];
    }
    saveNow();
}

/** Deleted dashboards: their overrides go with them. */
export function forgetBoards(ids) {
    let changed = false;
    for (const id of ids) {
        const key = boardKey(id);
        if (key && appearance.overrides[key]) {
            delete appearance.overrides[key];
            changed = true;
        }
    }
    if (changed) {
        saveNow();
    }
}

/** The ids that have overrides (for the clean-up of deleted dashboards). */
export function overriddenIds() {
    return Object.keys(appearance.overrides).map(Number);
}

/** Replace the settings in memory (another tab, a backend answer). */
export function replaceSettings(raw) {
    const clean = cleanSettings(raw);
    Object.assign(appearance.defaults, clean.defaults);
    for (const key of Object.keys(appearance.overrides)) {
        if (!(key in clean.overrides)) {
            delete appearance.overrides[key];
        }
    }
    Object.assign(appearance.overrides, clean.overrides);
    appearanceBus.trigger("SETTINGS_REPLACED");
}

if (pending) {
    loaded.then(replaceSettings, () => {});
}

// Another tab saved: follow it live.
browser.addEventListener("storage", (ev) => {
    if (ev.key === STORAGE_KEY) {
        try {
            replaceSettings(ev.newValue ? JSON.parse(ev.newValue) : null);
        } catch {
            replaceSettings(null);
        }
    }
});
