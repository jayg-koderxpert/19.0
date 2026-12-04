import { describe, expect, test } from "@odoo/hoot";
import { buildPalette, contrast, GLASS_ACCENT, KX_ACCENT, normaliseHex } from "@kx_dashboard_designer/dashboard/theme_manager";

/**
 * The theme generated from one colour: whatever the colour, text reads,
 * marks stand out and neighbouring chart series differ - checked for the
 * awkward ones (pure primaries, white, black, a mid grey) in both modes.
 */

describe.current.tags("desktop");

const COLOURS = ["#ff0000", "#00ff88", "#ffff00", "#ffffff", "#000000", "#808080", "#3b82f6"];
const MODES = ["dark", "light"];

/** A translucent "rgba(...)" laid over an opaque [r, g, b]. */
function over(value, base) {
    const [r, g, b, a = 1] = value.match(/[\d.]+/g).map(Number);
    return [r, g, b].map((c, i) => c * a + base[i] * (1 - a));
}

function rgb(value) {
    if (value.startsWith("#")) {
        const v = parseInt(value.slice(1, 7), 16);
        return [(v >> 16) & 255, (v >> 8) & 255, v & 255];
    }
    return value.match(/[\d.]+/g).slice(0, 3).map(Number);
}

describe("kx_dashboard_designer theme colour", () => {
    test("kx_dashboard_designer: hex input is validated", () => {
        expect(normaliseHex("#3B82F6")).toBe("#3b82f6");
        expect(normaliseHex("3b82f6")).toBe("#3b82f6");
        expect(normaliseHex("#abc")).toBe("#aabbcc");
        expect(normaliseHex("#12zz34")).toBe(null);
        expect(normaliseHex("#1234")).toBe(null);
        expect(normaliseHex("")).toBe(null);
        expect(normaliseHex("red")).toBe(null);
    });

    test("kx_dashboard_designer: an invalid colour falls back to the default", () => {
        expect(buildPalette("not a colour", "dark")["--accent"]).toBe("#2f6bff");
    });

    for (const mode of MODES) {
        for (const colour of COLOURS) {
            test(`kx_dashboard_designer: ${colour} in ${mode} mode reads and stands out`, () => {
                const v = buildPalette(colour, mode);
                expect(v["--accent"]).toBe(colour);
                for (const [name, value] of Object.entries(v)) {
                    if (name.startsWith("--") && !["--hue-track", "--scheme", "--link-rgb"].includes(name)) {
                        expect(/^(#[0-9a-f]{6}|rgba\()/.test(value)).toBe(true, { message: name });
                    }
                }
                const backdrops = ["--bg1", "--bg2", "--bg-mid"].map((n) => rgb(v[n]));
                for (const name of ["--text", "--muted"]) {
                    for (const back of backdrops) {
                        expect(contrast(rgb(v[name]), back) >= 4.5).toBe(true, {
                            message: `${name} on a backdrop`,
                        });
                    }
                }
                expect(contrast(rgb(v["--accent-ink"]), rgb(v["--accent-fill"])) >= 4.5).toBe(true);
                for (const back of backdrops) {
                    expect(contrast(rgb(v["--ring"]), back) >= 3).toBe(true, { message: "ring" });
                    // Links ("New Rule", text-primary) read as text.
                    expect(contrast(rgb(v["--link"]), back) >= 4.5).toBe(true, { message: "link" });
                    expect(contrast(rgb(v["--link"]), over(v["--surface"], back)) >= 4.5).toBe(true, { message: "link on a dialog" });
                }
                expect(v["--link-rgb"]).toBe(rgb(v["--link"]).join(", "));
                for (let i = 1; i < 6; i++) {
                    const step = contrast(rgb(v[`--chart-${i}`]), rgb(v[`--chart-${i + 1}`]));
                    expect(step >= 1.3).toBe(true, { message: `chart ${i} and ${i + 1}` });
                }
            });
        }
    }

    test("kx_dashboard_designer: the colour changes every generated colour", () => {
        const red = buildPalette("#ff0000", "dark");
        const green = buildPalette("#00ff88", "dark");
        for (const name of ["--bg1", "--bg2", "--glow", "--glass", "--line", "--hover", "--active", "--chart-1", "--edge-teal"]) {
            expect(red[name] !== green[name]).toBe(true, { message: name });
        }
    });

    test("kx_dashboard_designer: the Glass theme is its own navy glass, whatever the colour and mode", () => {
        const glass = buildPalette("#ff0000", "light", { glass: true });
        // The same theme from any colour and mode underneath.
        expect(buildPalette("#00ff88", "dark", { glass: true })).toEqual(glass);
        expect(glass["--scheme"]).toBe("dark");
        expect(glass["--accent"]).toBe(GLASS_ACCENT);
        expect(glass["--text"]).toBe("#ffffff");
        // Clear white glass with a light edge, not a tint of the theme colour.
        expect(glass["--glass"]).toMatch(/^rgba\(255, 255, 255, /);
        expect(glass["--line"]).toMatch(/^rgba\(255, 255, 255, /);
        // A deep navy backdrop: blue the strongest channel, and dark.
        for (const name of ["--bg1", "--bg2"]) {
            const [r, g, b] = rgb(glass[name]);
            expect(b > g && g > r && b < 120).toBe(true, { message: name });
        }
        const backdrops = ["--bg1", "--bg2", "--bg-mid"].map((n) => rgb(glass[n]));
        for (const name of ["--text", "--muted"]) {
            for (const back of backdrops) {
                expect(contrast(rgb(glass[name]), back) >= 4.5).toBe(true, { message: name });
            }
        }
        expect(contrast(rgb(glass["--accent-ink"]), rgb(glass["--accent-fill"])) >= 4.5).toBe(true);
        for (const back of backdrops) {
            expect(contrast(rgb(glass["--ring"]), back) >= 3).toBe(true, { message: "ring" });
        }
        for (let i = 1; i < 6; i++) {
            const step = contrast(rgb(glass[`--chart-${i}`]), rgb(glass[`--chart-${i + 1}`]));
            expect(step >= 1.3).toBe(true, { message: `chart ${i} and ${i + 1}` });
        }
    });

    test("kx_dashboard_designer: the KX theme is its own light grey, white and magenta, whatever the colour and mode", () => {
        const kx = buildPalette("#00ff88", "dark", { kx: true });
        // The same theme from any colour and mode underneath.
        expect(buildPalette("#ff0000", "light", { kx: true })).toEqual(kx);
        expect(kx["--scheme"]).toBe("light");
        expect(kx["--accent"]).toBe(KX_ACCENT);
        // White cards on a page that is nearly neutral (no channel 12 apart).
        expect(kx["--glass"]).toBe("rgba(255, 255, 255, 1)");
        for (const name of ["--bg1", "--bg2"]) {
            const [r, g, b] = rgb(kx[name]);
            expect(Math.max(r, g, b) - Math.min(r, g, b) < 12 && g > 230).toBe(true, { message: name });
        }
        // What is "on" is ink with white text; the first series is the magenta.
        expect(kx["--accent-fill"]).toBe("#1b1620");
        expect(kx["--accent-ink"]).toBe("#ffffff");
        const [r1, g1, b1] = rgb(kx["--chart-1"]);
        expect(r1 > g1 && b1 > g1).toBe(true, { message: "chart 1 is a magenta" });
        const surfaces = ["--bg1", "--bg2", "--bg-mid"].map((n) => rgb(kx[n])).concat([[255, 255, 255]]);
        for (const name of ["--text", "--muted", "--link", "--positive", "--negative"]) {
            for (const back of surfaces) {
                expect(contrast(rgb(kx[name]), back) >= 4.5).toBe(true, { message: name });
            }
        }
        expect(contrast(rgb(kx["--accent-ink"]), rgb(kx["--accent-fill"])) >= 4.5).toBe(true);
        expect(contrast(rgb(kx["--accent"]), [255, 255, 255]) >= 4.5).toBe(true, { message: "white on magenta" });
        for (const back of surfaces) {
            expect(contrast(rgb(kx["--ring"]), back) >= 3).toBe(true, { message: "ring" });
        }
        // Charts are drawn on the white cards, never on the page.
        for (let i = 1; i <= 6; i++) {
            expect(contrast(rgb(kx[`--chart-${i}`]), [255, 255, 255]) >= 3).toBe(true, { message: `chart ${i}` });
        }
        for (let i = 1; i < 6; i++) {
            const step = contrast(rgb(kx[`--chart-${i}`]), rgb(kx[`--chart-${i + 1}`]));
            expect(step >= 1.3).toBe(true, { message: `chart ${i} and ${i + 1}` });
        }
        // The Glass theme wins if both are asked for.
        expect(buildPalette("#ff0000", "light", { glass: true, kx: true })).toEqual(
            buildPalette("#ff0000", "light", { glass: true })
        );
    });
});
