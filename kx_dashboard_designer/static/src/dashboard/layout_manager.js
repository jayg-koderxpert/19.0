import { browser } from "@web/core/browser/browser";
import { appearance, resolve, setDefaults } from "./appearance_store";

/**
 * Where the menu sits: one set of menu markup (side_menu.xml's template in
 * dashboard_board.xml), laid out by a data-nav attribute on the dashboard's
 * root element - "left", "right", "top", or "bottom" on a phone.
 *
 * To add a position, add it here (NAV_POSITIONS, plus DROPDOWN_POSITIONS for
 * where its menus open), to NAV_KEYS in appearance_store.js so it can be
 * saved, and a `.o_kx_dashboard[data-nav="..."]` block to dashboard.scss.
 */
export const NAV_POSITIONS = [
    { key: "left", label: "Left" },
    { key: "right", label: "Right" },
    { key: "top", label: "Top" },
];

/** Which way a menu's dropdowns open, so they open away from the bar. */
const DROPDOWN_POSITIONS = {
    left: "right-start",
    right: "left-start",
    top: "bottom-start",
    bottom: "top-start",
};

/** Under 640px the menu is a bar along the bottom, whatever the setting. */
const MOBILE_QUERY = "(max-width: 639.98px)";
const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";
const SWITCH_MS = 250;
/** On <html> while a view transition runs: names the menu and the content. */
const VIEW_TRANSITION_CLASS = "o_kx_view_transition";

function matches(query) {
    try {
        return browser.matchMedia(query).matches;
    } catch {
        return false;
    }
}

/**
 * Plug-in point: the dashboard calls attach(rootElement) when it mounts and
 * detach() when it goes away (dashboard_board.js). Components read
 * positionFor(useState(appearance)) so they re-render on a change.
 */
export const LayoutManager = {
    el: null,
    _media: null,
    _onMediaChange: null,

    positions: NAV_POSITIONS,

    /**
     * The position a dashboard uses: its own setting (or the default), or
     * "bottom" on a phone. Each dashboard asks for its own id, so a dashboard
     * on its way out keeps its layout while the next one loads.
     */
    positionFor(state = appearance, id = state.activeId) {
        return state.isMobile ? "bottom" : resolve(state, id).navPosition;
    },

    isVertical(state = appearance, id = state.activeId) {
        const position = this.positionFor(state, id);
        return position === "left" || position === "right";
    },

    dropdownPosition(state = appearance, id = state.activeId) {
        return DROPDOWN_POSITIONS[this.positionFor(state, id)] || "bottom-start";
    },

    attach(el) {
        const previous = this._lastPosition;
        this.el = el;
        if (!this._media) {
            try {
                this._media = browser.matchMedia(MOBILE_QUERY);
                this._onMediaChange = () => {
                    appearance.isMobile = this._media.matches;
                    this.apply();
                };
                this._media.addEventListener("change", this._onMediaChange);
            } catch {
                this._media = null;
            }
        }
        appearance.isMobile = matches(MOBILE_QUERY);
        this.apply();
        // Another dashboard just left the screen with its menu elsewhere: the
        // new layout fades in rather than jumping (not on a first load, and
        // not for readers who asked for less motion).
        const position = this.positionFor();
        if (previous && previous !== position && !matches(REDUCED_MOTION_QUERY)) {
            el.classList.add("o_kx_nav_switching");
            browser.setTimeout(() => el.classList.remove("o_kx_nav_switching"), SWITCH_MS);
        }
        this._lastPosition = position;
    },

    detach(el) {
        if (this.el !== el) {
            return;
        }
        this.el = null;
        this._media?.removeEventListener("change", this._onMediaChange);
        this._media = null;
    },

    /**
     * Written straight onto the element as well as rendered by the template:
     * the animated switch below needs the new layout in the DOM at once, and
     * cannot wait for Owl - see animate().
     */
    apply() {
        if (this.el) {
            this.el.dataset.nav = this.positionFor();
            this._lastPosition = this.el.dataset.nav;
        }
    },

    /** A settings change that may move the menu: animated, then applied. */
    change(update) {
        this.animate(() => {
            update();
            this.apply();
        });
    },

    /** Folding to icons is the reader's, for every dashboard. */
    setCollapsed(collapsed) {
        setDefaults({ navCollapsed: collapsed });
    },

    /**
     * Run a layout change animated, in about 250ms.
     *
     * A view transition where the browser has one: it cross-fades and slides
     * the menu and the content from the old layout to the new, which CSS alone
     * cannot do when the menu moves from a column to a row. Elsewhere, a short
     * fade-in on the new layout. Nothing moves when the reader has asked for
     * reduced motion. The content is the same DOM before and after, so the
     * page, its filters and its scroll position are untouched.
     */
    animate(update) {
        if (matches(REDUCED_MOTION_QUERY)) {
            update();
            return;
        }
        if (document.startViewTransition) {
            // Synchronous on purpose. The browser stops rendering while the
            // update runs, and Owl renders on animation frames - so waiting
            // for Owl here waits for a frame that never comes, and the
            // transition times out after four seconds. data-nav is written
            // directly (apply()), which is all the layout needs; the few
            // template-drawn details (the fold arrow's direction) follow a
            // frame later.
            //
            // The menu and the content are named for the transition only
            // while it runs (dashboard.scss, html.o_kx_view_transition): a
            // name left on them would stop every glass pane inside from
            // frosting what is behind it.
            const root = document.documentElement;
            root.classList.add(VIEW_TRANSITION_CLASS);
            const transition = document.startViewTransition(update);
            const done = () => root.classList.remove(VIEW_TRANSITION_CLASS);
            // A transition can be skipped (another one starts, the tab is
            // hidden); that is not an error worth a dialog.
            transition.finished.then(done, done);
            for (const promise of [transition.ready, transition.updateCallbackDone]) {
                promise?.catch(() => {});
            }
            return;
        }
        update();
        const el = this.el;
        if (el) {
            el.classList.add("o_kx_nav_switching");
            browser.setTimeout(() => el.classList.remove("o_kx_nav_switching"), SWITCH_MS);
        }
    },
};
