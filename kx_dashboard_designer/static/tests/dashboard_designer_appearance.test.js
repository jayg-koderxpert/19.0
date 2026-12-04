import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { beforeEach, describe, expect, test } from "@odoo/hoot";
import {
    appearance,
    cleanSettings,
    clearOverride,
    clearPreview,
    countOverriding,
    FACTORY_DEFAULTS,
    forgetBoards,
    GLASS_DOT,
    KX_DOT,
    replaceSettings,
    resetEverything,
    resolve,
    resolveColour,
    setDefaults,
    setOverride,
    setPreview,
    styleOf,
} from "@kx_dashboard_designer/dashboard/appearance_store";
import { AppearancePanel } from "@kx_dashboard_designer/dashboard/appearance_panel";
import { click } from "@odoo/hoot-dom";
import { animationFrame } from "@odoo/hoot-mock";
import { buildPalette } from "@kx_dashboard_designer/dashboard/theme_manager";
import { LayoutManager } from "@kx_dashboard_designer/dashboard/layout_manager";
import { mountWithCleanup, patchWithCleanup } from "@web/../tests/web_test_helpers";
import { browser } from "@web/core/browser/browser";

/**
 * Appearance per dashboard (1.1.3): the defaults, each dashboard's overrides
 * by id, and what a dashboard resolves to.
 */

describe.current.tags("desktop");
defineMailModels();

beforeEach(() => {
    replaceSettings(null);
    appearance.activeId = null;
    clearPreview();
});

describe("kx_dashboard_designer appearance per dashboard", () => {
    test("kx_dashboard_designer: the Glass theme is one dashboard's own, or the default", () => {
        expect(FACTORY_DEFAULTS.glass).toBe(false);
        setOverride(1, { themeColor: "#e53935" });
        setOverride(1, { glass: true });
        expect(resolve(appearance, 1).glass).toBe(true);
        expect(resolve(appearance, 2).glass).toBe(false);
        // The colour is kept underneath, for when the glass is turned off.
        expect(appearance.overrides["1"]).toEqual({ themeColor: "#e53935", glass: true });
        // Its dot in the menus is the glass's, not the hidden colour.
        expect(resolveColour(appearance, 1)).toBe(GLASS_DOT);
        setOverride(1, { glass: false });
        expect(resolveColour(appearance, 1)).toBe("#e53935");
        // For every dashboard: the defaults, and dashboards that set it themselves follow.
        setDefaults({ glass: true }, { forAll: true });
        expect(resolve(appearance, 1).glass).toBe(true);
        expect(resolve(appearance, 9).glass).toBe(true);
        expect(appearance.overrides["1"]).toEqual({ themeColor: "#e53935" });
        // Only true or false is kept.
        const clean = cleanSettings({ defaults: { glass: "yes" }, overrides: { 4: { glass: 1 }, 5: { glass: true } } });
        expect(clean.defaults.glass).toBe(false);
        expect(clean.overrides).toEqual({ 5: { glass: true } });
    });

    test("kx_dashboard_designer: the KX theme is a style like the Glass theme, never both", () => {
        expect(FACTORY_DEFAULTS.kx).toBe(false);
        expect(styleOf(resolve(appearance, 1))).toBe(null);
        setOverride(1, { themeColor: "#e53935", kx: true, glass: false });
        expect(styleOf(resolve(appearance, 1))).toBe("kx");
        expect(styleOf(resolve(appearance, 2))).toBe(null);
        expect(resolveColour(appearance, 1)).toBe(KX_DOT);
        // Settings stored by hand with both on: the Glass theme, the older one.
        expect(styleOf({ glass: true, kx: true })).toBe("glass");
        // For every dashboard; only true or false is kept.
        setDefaults({ kx: true }, { forAll: true });
        expect(styleOf(resolve(appearance, 9))).toBe("kx");
        expect(appearance.overrides["1"]).toEqual({ themeColor: "#e53935", glass: false });
        const clean = cleanSettings({ defaults: { kx: "yes" }, overrides: { 4: { kx: 1 }, 5: { kx: true } } });
        expect(clean.defaults.kx).toBe(false);
        expect(clean.overrides).toEqual({ 5: { kx: true } });
    });

    test("kx_dashboard_designer: the Style buttons turn one theme on and the other off", async () => {
        appearance.activeId = "1";
        await mountWithCleanup(AppearancePanel, {
            props: { close: () => {}, boardId: 1, boardName: "Sales" },
        });
        expect(".o_kx_style_glass").toHaveAttribute("aria-pressed", "false");
        expect(".o_kx_style_kx").toHaveAttribute("aria-pressed", "false");
        expect(".o_kx_appearance_off").toHaveCount(0);

        await click(".o_kx_style_kx");
        await animationFrame();
        expect(appearance.overrides["1"]).toEqual({ kx: true, glass: false });
        expect(".o_kx_style_kx").toHaveAttribute("aria-pressed", "true");
        expect(".o_kx_style_kx").toHaveClass("o_kx_on");
        // The colour and mode stand aside, as under the Glass theme.
        expect("fieldset.o_kx_appearance_off").toHaveCount(2);
        expect("fieldset.o_kx_appearance_off[disabled]").toHaveCount(2);
        expect(".o_kx_appearance_hint:contains(magenta glow)").toHaveCount(1);
        expect(".o_kx_origin_own").toHaveCount(1);

        await click(".o_kx_style_glass");
        await animationFrame();
        expect(appearance.overrides["1"]).toEqual({ kx: false, glass: true });
        expect(".o_kx_style_glass").toHaveAttribute("aria-pressed", "true");
        expect(".o_kx_style_kx").toHaveAttribute("aria-pressed", "false");

        await click(".o_kx_style_glass");
        await animationFrame();
        expect(styleOf(resolve(appearance, 1))).toBe(null);
        expect("fieldset.o_kx_appearance_off").toHaveCount(0);
    });

    test("kx_dashboard_designer: a dashboard without overrides follows the defaults", () => {
        expect(resolve(appearance, 3)).toEqual({ ...FACTORY_DEFAULTS });
    });

    test("kx_dashboard_designer: overrides apply to their dashboard only", () => {
        setOverride(1, { navPosition: "top", themeColor: "#e53935" });
        setOverride(2, { navPosition: "left", themeColor: "#fdd835" });
        expect(resolve(appearance, 1).navPosition).toBe("top");
        expect(resolve(appearance, 1).themeColor).toBe("#e53935");
        expect(resolve(appearance, 2).themeColor).toBe("#fdd835");
        expect(resolve(appearance, 3).themeColor).toBe(FACTORY_DEFAULTS.themeColor);
        // Only the fields changed are stored; the rest still follow the defaults.
        expect(appearance.overrides["1"]).toEqual({ navPosition: "top", themeColor: "#e53935" });
        expect(resolve(appearance, 1).mode).toBe(FACTORY_DEFAULTS.mode);
    });

    test("kx_dashboard_designer: bad values are dropped on load", () => {
        const clean = cleanSettings({
            defaults: { navPosition: "middle", themeColor: "blue", mode: "dark", navCollapsed: "yes" },
            overrides: {
                1: { navPosition: "top", themeColor: "#E53935" },
                2: { navPosition: "nowhere", themeColor: "#zzzzzz" },
                abc: { navPosition: "top" },
                "-4": { navPosition: "top" },
            },
        });
        expect(clean.defaults).toEqual({ ...FACTORY_DEFAULTS, mode: "dark" });
        expect(clean.overrides).toEqual({ 1: { navPosition: "top", themeColor: "#e53935" } });
    });

    test("kx_dashboard_designer: an override never breaks a theme", () => {
        replaceSettings({ overrides: { 5: { themeColor: "not-a-colour" } } });
        expect(resolve(appearance, 5).themeColor).toBe(FACTORY_DEFAULTS.themeColor);
        expect(buildPalette(resolve(appearance, 5).themeColor, "dark")["--text"]).toMatch(/^#/);
    });

    test("kx_dashboard_designer: All dashboards sets the default and clears those overrides", () => {
        setOverride(1, { navPosition: "top", themeColor: "#e53935" });
        setOverride(2, { themeColor: "#fdd835" });
        expect(countOverriding(["themeColor"])).toBe(2);
        setDefaults({ themeColor: "#00aa55" }, { forAll: true });
        expect(resolve(appearance, 1).themeColor).toBe("#00aa55");
        expect(resolve(appearance, 2).themeColor).toBe("#00aa55");
        // Other fields a dashboard set itself are kept.
        expect(resolve(appearance, 1).navPosition).toBe("top");
        expect("2" in appearance.overrides).toBe(false);
    });

    test("kx_dashboard_designer: resetting one dashboard leaves the others", () => {
        setOverride(1, { themeColor: "#e53935" });
        setOverride(2, { themeColor: "#fdd835" });
        clearOverride(1);
        expect(resolve(appearance, 1).themeColor).toBe(FACTORY_DEFAULTS.themeColor);
        expect(resolve(appearance, 2).themeColor).toBe("#fdd835");
        resetEverything();
        expect(appearance.overrides).toEqual({});
    });

    test("kx_dashboard_designer: deleting a dashboard drops only its settings", () => {
        setOverride(1, { navPosition: "top", themeColor: "#e53935" });
        setOverride(2, { navPosition: "left", themeColor: "#fdd835" });
        forgetBoards([2]);
        expect(resolve(appearance, 1)).toEqual({
            ...FACTORY_DEFAULTS,
            navPosition: "top",
            themeColor: "#e53935",
        });
        expect("2" in appearance.overrides).toBe(false);
        expect(resolve(appearance, 3)).toEqual({ ...FACTORY_DEFAULTS });
    });

    test("kx_dashboard_designer: a preview shows on the dashboard on screen only", () => {
        setOverride(2, { themeColor: "#fdd835" });
        appearance.activeId = "1";
        setPreview({ themeColor: "#123456" });
        expect(resolve(appearance, 1).themeColor).toBe("#123456");
        expect(resolve(appearance, 2).themeColor).toBe("#fdd835");
        clearPreview();
        expect(resolve(appearance, 1).themeColor).toBe(FACTORY_DEFAULTS.themeColor);
    });

    test("kx_dashboard_designer: the menu dot shows each dashboard's colour", () => {
        setOverride(7, { themeColor: "#e53935" });
        expect(resolveColour(appearance, 7)).toBe("#e53935");
        expect(resolveColour(appearance, 8)).toBe(FACTORY_DEFAULTS.themeColor);
    });
});

/**
 * 1.1.12: the menu and the content carry a view-transition name only while a
 * transition runs. A name left on them makes each a backdrop root, and no
 * glass pane inside frosts anything.
 */
describe("kx_dashboard_designer view transition names", () => {
    // A reader who asked for less motion gets no transition at all; these
    // tests are about the one everybody else gets.
    beforeEach(() => {
        patchWithCleanup(browser, {
            matchMedia: () => ({
                matches: false,
                addEventListener() {},
                removeEventListener() {},
            }),
        });
    });

    test("kx_dashboard_designer: the transition names are on only while the transition runs", async () => {
        const root = document.documentElement;
        let finish;
        let ran = false;
        let during = null;
        patchWithCleanup(document, {
            startViewTransition(update) {
                during = root.classList.contains("o_kx_view_transition");
                update();
                const finished = new Promise((resolve) => (finish = resolve));
                return { finished, ready: Promise.resolve(), updateCallbackDone: Promise.resolve() };
            },
        });
        expect(root.classList.contains("o_kx_view_transition")).toBe(false);
        LayoutManager.animate(() => (ran = true));
        expect(ran).toBe(true);
        expect(during).toBe(true);
        expect(root.classList.contains("o_kx_view_transition")).toBe(true);
        finish();
        await Promise.resolve();
        await Promise.resolve();
        expect(root.classList.contains("o_kx_view_transition")).toBe(false);
    });

    test("kx_dashboard_designer: a skipped transition takes its names away too", async () => {
        const root = document.documentElement;
        let fail;
        patchWithCleanup(document, {
            startViewTransition(update) {
                update();
                const finished = new Promise((_resolve, reject) => (fail = reject));
                return { finished, ready: Promise.resolve(), updateCallbackDone: Promise.resolve() };
            },
        });
        LayoutManager.animate(() => {});
        expect(root.classList.contains("o_kx_view_transition")).toBe(true);
        fail(new Error("skipped"));
        await Promise.resolve();
        await Promise.resolve();
        expect(root.classList.contains("o_kx_view_transition")).toBe(false);
    });
});
