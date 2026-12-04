import { browser } from "@web/core/browser/browser";
import { appearance, appearanceBus, resolve, styleOf, DEFAULT_ACCENT, KX_DOT } from "./appearance_store";

/**
 * The dashboard's colours: every one of them generated from ONE base colour,
 * written as CSS variables on the page root (<html>) while a dashboard is on
 * screen.
 *
 * The root, not the dashboard element, because dropdowns, popovers and
 * dialogs are drawn outside the dashboard (in Odoo's overlay container) and
 * have to read the same variables. They are removed again when the last
 * dashboard leaves the screen, so no other Odoo screen ever sees them.
 *
 * All variables are written in one synchronous pass: there is no frame in
 * which half of them are old.
 *
 *   --bg1, --bg2, --bg-mid   backdrop: very dark (light) shade of the hue, and
 *                            a mid shade with the hue shifted slightly
 *   --glow, --glow-soft      the light behind the glass: the hue, more saturated
 *   --glass, --glass-2       panel fill (top and bottom of its gradient)
 *   --surface                dropdowns, popovers, dialogs: a denser glass
 *   --line, --line-strong    borders and rules, tinted with the hue
 *   --hover, --active        hover and pressed / selected fills, tinted
 *   --text, --muted          text, WCAG AA (4.5:1) on every surface above
 *   --accent                 the chosen colour, as chosen
 *   --accent-fill, --accent-ink   the accent behind text, and the text on it
 *   --ring                   focus ring and indicators, 3:1 on the backdrop
 *   --link, --link-rgb       links and Odoo's "primary" / "info" text in
 *                            dialogs and menus: the hue, 4.5:1 on every
 *                            surface (--link-rgb: "r, g, b", for Bootstrap)
 *   --shadow, --scrim        shadows and the dialog backdrop, from the hue
 *   --positive, --negative, --warning   up / down / caution, readable here
 *   --edge-*                 the six widget colour edges, from the hue
 *   --chart-1 .. --chart-6   chart series, from the hue
 *   --hue-track              the hue slider's track
 */

/**
 * WCAG AA for text is 4.5:1 and for non-text (focus rings, indicators, chart
 * marks, edges) 3:1. Generated with a small margin above both, because the
 * browser rounds the alpha of the translucent colours written to CSS, and a
 * colour generated exactly at the line can land a hair under it.
 */
const AA_TEXT = 4.6;
const AA_UI = 3.1;
const LINK_RATIO = 5.2;
/** The KX theme's link: 4.5:1 even at 75% opacity on its lightest surface. */
const KX_LINK_RATIO = 8.2;
/**
 * The colour of hue `h` that just reaches `ratio` against every surface,
 * found by walking away from the backdrop (lighter on a dark page, darker on
 * a light one) and stopping at the first lightness that does. Every series
 * found this way sits at about the same contrast - a tier - whatever its
 * hue, which "nearest to a preferred lightness" cannot promise.
 */
function tierShade(h, s, surfaces, ratio, dark) {
    for (let sat = s; sat >= 0; sat -= 0.15) {
        for (let step = 0; step <= 90; step++) {
            const l = dark ? 0.08 + step * 0.01 : 0.92 - step * 0.01;
            const rgb = hslToRgb(h, sat, l);
            if (worstContrast(rgb, surfaces) >= ratio) {
                return rgb;
            }
        }
    }
    return dark ? WHITE : INK;
}

/**
 * Chart series alternate between two contrast tiers against the glass -
 * AA_UI, and this much further - so two neighbours differ in lightness as
 * well as in hue (about 1.4:1), for readers who do not see the hue.
 */
const NEIGHBOUR_STEP = 1.4;
/** Below this saturation a colour is grey and its hue means nothing. */
const GREY = 0.08;
/** The hue charts use when the base colour is grey: a calm blue. */
const GREY_CHART_HUE = 215;
/** Chart series: the base hue, then neighbours far enough apart to tell. */
const CHART_HUES = [0, 40, 160, 200, 280, 100];
/** The widget colour edges, as hue offsets from the base. */
const EDGE_HUES = { indigo: 0, amber: 40, emerald: 120, teal: 170, rose: 320 };
/** Up, down and caution keep their meaning whatever the theme. */
const SEMANTIC_HUES = { positive: 145, negative: 4, warning: 36 };

/**
 * The Glass theme: a deep navy backdrop, panels of clear frosted glass with a
 * thin light edge, white text, no strong colour anywhere. Its own colours,
 * whatever theme colour or mode is set - turning it off brings those back.
 *   GLASS_ACCENT   selected / "on" states: frosted steel blue, white text on it
 *   GLASS_HUE      the navy every other role is drawn from
 */
export const GLASS_ACCENT = "#4a6a8e";
const GLASS_HUE = 212;

/**
 * The KX theme (1.1.17): white cards with a hairline edge on a soft, nearly
 * neutral grey page; near-black ink; magenta for what is chosen, linked or
 * measured; the dashboard's header a dark card with a magenta glow
 * (dashboard.scss, [data-kx-style="kx"]). Always light.
 *   KX_ACCENT   magenta: progress, links, the focus ring, the first series
 *   KX_NEUTRAL  the faint violet-grey hue of the page, lines and muted text
 *   KX_INK      the text: a warm near-black, not the blue-black of other themes
 *   KX_CHART    series as [hue, saturation]: magenta, green, red, ink grey,
 *               violet, amber - each moved until it stands out from white
 *   KX_EDGES    the six widget colours by their names, not as offsets
 */
export const KX_ACCENT = KX_DOT;
const KX_NEUTRAL = 270;
const KX_INK = [27, 22, 32];
const KX_CHART = [[306, 0.62], [88, 0.62], [352, 0.72], [270, 0.06], [262, 0.6], [34, 0.85]];
const KX_EDGES = {
    indigo: [245, 0.6],
    amber: [36, 0.85],
    emerald: [150, 0.6],
    teal: [182, 0.65],
    rose: [338, 0.68],
    slate: [270, 0.1],
};

const WHITE = [255, 255, 255];
const INK = [11, 18, 32];
const BLACK = [0, 0, 0];

// ------------------------------------------------------------ colour maths

/** "#rgb", "#rrggbb", "rgb"... or "rrggbb" to "#rrggbb"; null if not a colour. */
export function normaliseHex(value) {
    const match = String(value || "").trim().match(/^#?([0-9a-f]{3}|[0-9a-f]{6})$/i);
    if (!match) {
        return null;
    }
    let hex = match[1].toLowerCase();
    if (hex.length === 3) {
        hex = hex.split("").map((c) => c + c).join("");
    }
    return `#${hex}`;
}

function hexToRgb(hex) {
    const value = parseInt(hex.slice(1), 16);
    return [(value >> 16) & 255, (value >> 8) & 255, value & 255];
}

function rgbToHex(rgb) {
    return "#" + rgb.map((c) => Math.round(Math.min(255, Math.max(0, c))).toString(16).padStart(2, "0")).join("");
}

function rgba(rgb, alpha) {
    return `rgba(${rgb.map(Math.round).join(", ")}, ${Math.round(alpha * 1000) / 1000})`;
}

export function rgbToHsl([r, g, b]) {
    r /= 255;
    g /= 255;
    b /= 255;
    const max = Math.max(r, g, b);
    const min = Math.min(r, g, b);
    const l = (max + min) / 2;
    if (max === min) {
        return [0, 0, l];
    }
    const d = max - min;
    const s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    let h;
    if (max === r) {
        h = (g - b) / d + (g < b ? 6 : 0);
    } else if (max === g) {
        h = (b - r) / d + 2;
    } else {
        h = (r - g) / d + 4;
    }
    return [h * 60, s, l];
}

export function hslToRgb(h, s, l) {
    h = (((h % 360) + 360) % 360) / 360;
    s = Math.min(1, Math.max(0, s));
    l = Math.min(1, Math.max(0, l));
    if (s === 0) {
        return [l * 255, l * 255, l * 255];
    }
    const hue = (p, q, t) => {
        t = (t + 1) % 1;
        if (t < 1 / 6) {
            return p + (q - p) * 6 * t;
        }
        if (t < 1 / 2) {
            return q;
        }
        if (t < 2 / 3) {
            return p + (q - p) * (2 / 3 - t) * 6;
        }
        return p;
    };
    const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
    const p = 2 * l - q;
    return [hue(p, q, h + 1 / 3), hue(p, q, h), hue(p, q, h - 1 / 3)].map((c) => c * 255);
}

/** `a` moved towards `b` by `t` (0..1). */
function mix(a, b, t) {
    return a.map((c, i) => c + (b[i] - c) * t);
}

/** A translucent colour [rgb, alpha] laid over an opaque one. */
function over([rgb, alpha], base) {
    return mix(base, rgb, alpha);
}

function luminance(rgb) {
    const [r, g, b] = rgb.map((c) => {
        c /= 255;
        return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a, b) {
    const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
    return (hi + 0.05) / (lo + 0.05);
}

function worstContrast(colour, surfaces) {
    return Math.min(...surfaces.map((surface) => contrast(colour, surface)));
}

/** Whichever of white and near-black reads better on every surface. */
function bestInk(surfaces) {
    return worstContrast(WHITE, surfaces) >= worstContrast(INK, surfaces) ? WHITE : INK;
}

/**
 * The colour of hue `h` and saturation `s` whose lightness is nearest to
 * `preferred` while standing out from every surface by `ratio`. Searched
 * rather than computed: the answer moves with the hue (a yellow needs far
 * less lightness than a blue to stand out on a dark page).
 */
function readableShade(h, s, preferred, surfaces, ratio) {
    let best = null;
    // A very saturated colour cannot always get far enough from a mid-tone
    // backdrop; a little less saturation lets it.
    for (let sat = s; sat >= 0; sat -= 0.15) {
        for (let step = 0; step <= 100; step++) {
            for (const sign of step ? [1, -1] : [1]) {
                const l = preferred + sign * step * 0.01;
                if (l < 0 || l > 1) {
                    continue;
                }
                const rgb = hslToRgb(h, sat, l);
                if (worstContrast(rgb, surfaces) >= ratio) {
                    return rgb;
                }
                if (!best || worstContrast(rgb, surfaces) > worstContrast(best, surfaces)) {
                    best = rgb;
                }
            }
        }
    }
    return best;
}


// ----------------------------------------------------------------- palette

/**
 * Every variable for one base colour in one mode.
 *
 * Hue and saturation come from the base colour; lightness is set per role.
 * A grey base (saturation under 8%) keeps a grey backdrop but draws its
 * charts in a calm blue, since a grey has no hue to build a palette on. A
 * very light or very dark base needs nothing special: its hue and saturation
 * are used at the lightness each role needs, and every role that carries
 * text or marks is then checked for contrast and moved until it passes.
 */
export function buildPalette(baseHex, mode, { glass = false, kx = false } = {}) {
    if (glass) {
        // The Glass theme: always its own navy, always dark.
        baseHex = GLASS_ACCENT;
        mode = "dark";
        kx = false;
    } else if (kx) {
        // The KX theme: always its own magenta and grey, always light.
        baseHex = KX_ACCENT;
        mode = "light";
    }
    const accentRgb = hexToRgb(normaliseHex(baseHex) || DEFAULT_ACCENT);
    const [baseHue, rawSat] = rgbToHsl(accentRgb);
    const hue = glass ? GLASS_HUE : baseHue;
    const grey = rawSat < GREY;
    const sat = grey ? rawSat : Math.min(0.85, Math.max(0.35, rawSat));
    const dark = mode === "dark";
    const shift = hue + 8;

    // --- Backdrop: very dark / mid-dark (light: very light / mid-light).
    let bg1 = dark ? hslToRgb(hue, sat * 0.85, 0.1) : hslToRgb(hue, sat * 0.55, 0.97);
    let bg2 = dark ? hslToRgb(shift, sat * 0.9, 0.24) : hslToRgb(shift, sat * 0.6, 0.88);
    let glow = grey
        ? hslToRgb(hue, 0, dark ? 0.45 : 0.8)
        : hslToRgb(hue, Math.min(1, Math.max(0.75, rawSat * 1.25)), dark ? 0.56 : 0.74);
    if (glass) {
        // Deep navy, lighter towards the middle, with a soft light behind it.
        bg1 = hslToRgb(GLASS_HUE + 2, 0.5, 0.17);
        bg2 = hslToRgb(GLASS_HUE - 2, 0.5, 0.26);
        glow = hslToRgb(GLASS_HUE - 4, 0.42, 0.33);
    }
    if (kx) {
        // A soft grey page, barely violet; no coloured light on it.
        bg1 = hslToRgb(KX_NEUTRAL, 0.16, 0.972);
        bg2 = hslToRgb(KX_NEUTRAL, 0.12, 0.945);
        glow = WHITE;
    }

    // --- Glass, lines, hover and pressed: translucent tints of the hue.
    const tint = (l, s = 0.6) => hslToRgb(hue, sat * s, l);
    let glassTop = dark ? [tint(0.72), 0.16] : [tint(0.995, 0.3), 0.64];
    let glassBottom = dark ? [tint(0.16, 0.8), 0.22] : [tint(0.96, 0.4), 0.42];
    let surfaceFill = dark ? [tint(0.15, 0.8), 0.94] : [tint(0.985, 0.3), 0.96];
    let line = dark ? [tint(0.84, 0.5), 0.26] : [tint(0.24, 0.5), 0.16];
    let lineStrong = dark ? [tint(0.88, 0.5), 0.46] : [tint(0.24, 0.6), 0.32];
    let hover = dark ? [tint(0.82), 0.12] : [tint(0.3), 0.07];
    let active = dark ? [tint(0.84, 0.7), 0.22] : [tint(0.3, 0.7), 0.14];
    if (glass) {
        // Clear glass: barely there, white rather than tinted, a crisp edge.
        glassTop = [WHITE, 0.07];
        glassBottom = [WHITE, 0.035];
        surfaceFill = [hslToRgb(GLASS_HUE, 0.42, 0.2), 0.95];
        line = [WHITE, 0.22];
        lineStrong = [WHITE, 0.38];
        hover = [WHITE, 0.06];
        active = [WHITE, 0.11];
    }
    if (kx) {
        // Opaque white cards, hairline grey edges; hover and pressed a wash
        // of the magenta.
        const neutralInk = hslToRgb(KX_NEUTRAL, 0.2, 0.2);
        const wash = hslToRgb(hue, 0.6, 0.45);
        glassTop = [WHITE, 1];
        glassBottom = [WHITE, 1];
        surfaceFill = [WHITE, 0.99];
        line = [neutralInk, 0.11];
        lineStrong = [neutralInk, 0.22];
        hover = [wash, 0.06];
        active = [wash, 0.11];
    }

    // --- Text: checked on every surface it can sit on.
    let glowAlpha = glass ? 0.4 : kx ? 0.3 : dark ? 0.75 : 0.6;
    const surfacesFor = () => {
        const lit = mix(bg2, glow, glowAlpha);
        const backdrops = [bg1, bg2, lit];
        const panels = backdrops.flatMap((b) => [over(glassTop, b), over(glassBottom, b)]);
        return [
            ...backdrops,
            ...panels,
            ...panels.map((p) => over(active, p)),
            ...backdrops.map((b) => over(surfaceFill, b)),
        ];
    };
    let surfaces = surfacesFor();
    let text = bestInk(surfaces);
    if (kx && worstContrast(KX_INK, surfaces) >= AA_TEXT) {
        text = KX_INK;
    }
    // Too bright a glow for the text: dim it; still short: push the
    // backdrop away from the text. Both stop as soon as the text passes.
    while (worstContrast(text, surfaces) < AA_TEXT && glowAlpha > 0.05) {
        glowAlpha -= 0.05;
        surfaces = surfacesFor();
        text = bestInk(surfaces);
    }
    const away = () => (text === WHITE ? BLACK : WHITE);
    for (let i = 0; worstContrast(text, surfaces) < AA_TEXT && i < 20; i++) {
        [bg1, bg2, glow] = [bg1, bg2, glow].map((c) => mix(c, away(), 0.1));
        surfaces = surfacesFor();
    }

    // Muted: as far towards the backdrop as AA allows, and at least a step,
    // or labels read the same as values.
    const findMuted = () => {
        const middle = mix(bg1, bg2, 0.5);
        for (let t = 0.5; t >= 0.15; t -= 0.05) {
            const candidate = mix(text, middle, t);
            if (worstContrast(candidate, surfaces) >= AA_TEXT) {
                return candidate;
            }
        }
        return null;
    };
    let muted = findMuted();
    while (!muted && glowAlpha > 0.2) {
        glowAlpha -= 0.05;
        surfaces = surfacesFor();
        muted = findMuted();
    }
    for (let i = 0; !muted && i < 20; i++) {
        [bg1, bg2, glow] = [bg1, bg2, glow].map((c) => mix(c, away(), 0.1));
        surfaces = surfacesFor();
        muted = findMuted();
    }
    muted = muted || text;
    if (glass) {
        // The glass's secondary text is a pale steel blue, not a grey: as
        // dark as AA allows on every surface, nearest to the image's.
        muted = readableShade(GLASS_HUE, 0.35, 0.8, surfaces, AA_TEXT) || muted;
    }
    if (kx) {
        // A quiet grey, as light as AA allows on every surface.
        muted = readableShade(KX_NEUTRAL, 0.07, 0.5, surfaces, AA_TEXT) || muted;
    }
    const middle = mix(bg1, bg2, 0.5);
    const backdrops = [bg1, bg2, middle];
    // Every backdrop a panel can sit on, the glow included.
    const lit = mix(bg2, glow, glowAlpha);

    // --- Accent: as chosen; behind text it moves until both read.
    const [, , accentL] = rgbToHsl(accentRgb);
    let accentFill = accentRgb;
    let accentInk = bestInk([accentRgb]);
    const fillWorks = (fill, ink) =>
        contrast(ink, fill) >= AA_TEXT && worstContrast(fill, backdrops) >= 1.6;
    if (!fillWorks(accentFill, accentInk)) {
        let found = null;
        for (let step = 1; step <= 100 && !found; step++) {
            for (const sign of [1, -1]) {
                const l = accentL + sign * step * 0.01;
                if (l < 0 || l > 1) {
                    continue;
                }
                const fill = hslToRgb(hue, rawSat, l);
                const ink = bestInk([fill]);
                if (fillWorks(fill, ink)) {
                    found = [fill, ink];
                    break;
                }
            }
        }
        if (found) {
            [accentFill, accentInk] = found;
        }
    }
    if (kx) {
        // What is on or chosen is ink with white text, as the image's
        // "Submit"; magenta stays for progress, links and the first series
        // (dashboard.scss paints progress bars with --accent).
        accentFill = KX_INK;
        accentInk = WHITE;
    }
    const ring = readableShade(hue, grey ? 0 : Math.max(sat, 0.6), dark ? 0.62 : 0.42, backdrops, AA_UI);
    // Text in the hue - a link, "New Rule", Odoo's text-primary - read as
    // text, so held to 4.5:1 on every surface it can sit on, not 3:1; with
    // a margin, as Odoo's forms lay a grey of their own under some of it.
    // The KX theme's surfaces are all near white, so its link would sit just
    // over the line - and Odoo draws some links at 75% opacity (the domain
    // editor's "all" / "any"). Held further from white, it passes faded too.
    const link = readableShade(hue, grey ? 0 : Math.max(sat, 0.6), dark ? 0.74 : 0.36, surfaces,
        kx ? KX_LINK_RATIO : LINK_RATIO);

    // --- Marks on glass: charts, edges, up / down.
    const panels = [...backdrops, lit].flatMap((b) => [over(glassTop, b), over(glassBottom, b)]);
    const chartHue = grey ? GREY_CHART_HUE : hue;
    const chartSat = Math.min(dark ? 0.8 : 0.65, Math.max(sat, 0.55));
    // Even series on the first tier, odd ones on the second: every pair of
    // neighbours is one tier apart.
    const tier = (i) => (i % 2 ? AA_UI * NEIGHBOUR_STEP : AA_UI);
    const chart = kx
        ? KX_CHART.map(([h, s], i) => tierShade(h, s, panels, tier(i), false))
        : CHART_HUES.map((offset, i) => tierShade(chartHue + offset, chartSat, panels, tier(i), dark));
    const edges = {};
    if (kx) {
        for (const [name, [h, s]] of Object.entries(KX_EDGES)) {
            edges[name] = readableShade(h, s, 0.46, panels, AA_UI);
        }
    } else {
        for (const [name, offset] of Object.entries(EDGE_HUES)) {
            edges[name] = readableShade(chartHue + offset, chartSat, dark ? 0.66 : 0.42, panels, AA_UI);
        }
        edges.slate = readableShade(hue, Math.min(sat, 0.2), dark ? 0.7 : 0.42, panels, AA_UI);
    }
    const semantic = {};
    for (const [name, h] of Object.entries(SEMANTIC_HUES)) {
        semantic[name] = readableShade(h, 0.7, dark ? 0.68 : 0.38, surfaces, AA_TEXT);
    }

    // The hue slider's track: the full circle at the base's saturation.
    const trackSat = grey ? 0.7 : rawSat;
    const trackL = Math.min(0.65, Math.max(0.4, accentL));
    const track = [0, 60, 120, 180, 240, 300, 360]
        .map((h) => rgbToHex(hslToRgb(h, trackSat, trackL)))
        .join(", ");

    const vars = {
        "--bg1": rgbToHex(bg1),
        "--bg2": rgbToHex(bg2),
        "--bg-mid": rgbToHex(middle),
        "--glow": rgba(glow, glowAlpha),
        "--glow-soft": rgba(glow, glowAlpha * 0.6),
        "--glass": rgba(...glassTop),
        "--glass-2": rgba(...glassBottom),
        "--surface": rgba(...surfaceFill),
        "--line": rgba(...line),
        "--line-strong": rgba(...lineStrong),
        "--hover": rgba(...hover),
        "--active": rgba(...active),
        "--text": rgbToHex(text),
        "--muted": rgbToHex(muted),
        "--accent": rgbToHex(accentRgb),
        "--accent-fill": rgbToHex(accentFill),
        "--accent-ink": rgbToHex(accentInk),
        "--ring": rgbToHex(ring),
        "--link": rgbToHex(link),
        "--link-rgb": link.map(Math.round).join(", "),
        // Glass is flat: a shadow only just there.
        // KX: a soft grey lift, not a tinted one.
        "--shadow": kx
            ? rgba(hslToRgb(KX_NEUTRAL, 0.3, 0.12), 0.1)
            : rgba(hslToRgb(hue, sat * 0.8, dark ? 0.04 : 0.2), glass ? 0.18 : dark ? 0.45 : 0.14),
        "--scrim": rgba(hslToRgb(hue, sat * 0.6, 0.05), dark ? 0.45 : 0.25),
        "--positive": rgbToHex(semantic.positive),
        "--negative": rgbToHex(semantic.negative),
        "--warning": rgbToHex(semantic.warning),
        "--hue-track": `linear-gradient(to right, ${track})`,
        "--scheme": dark ? "dark" : "light",
    };
    for (const [name, rgb] of Object.entries(edges)) {
        vars[`--edge-${name}`] = rgbToHex(rgb);
    }
    chart.forEach((rgb, index) => {
        vars[`--chart-${index + 1}`] = rgbToHex(rgb);
    });
    return vars;
}

// ----------------------------------------------------------------- manager

const DARK_QUERY = "(prefers-color-scheme: dark)";
/** On <html> while a dashboard is on screen: scopes the overlay styles. */
const THEMED_CLASS = "o_kx_themed";

/**
 * Applies the active dashboard's theme to the page root while a dashboard is
 * on screen.
 *
 * Which dashboard is active is appearance.activeId, set by
 * applyDashboardAppearance() (apply_appearance.js); its colour and mode are
 * its overrides over the defaults. Counted, because switching dashboards
 * mounts the next one before the previous one leaves.
 */
export const ThemeManager = {
    users: 0,
    applied: [],
    /** The variables last written: what the charts read (see chart_widget.js). */
    vars: {},
    _media: null,
    _onSystemChange: null,

    /** The settings on screen: the active dashboard's, with any preview. */
    current(state = appearance) {
        return resolve(state, state.activeId);
    },

    /**
     * "light" or "dark": Auto follows the operating system; the Glass theme
     * is always dark, the KX theme always light. `style`: styleOf(settings).
     */
    modeFor(mode, style = null) {
        if (style === "glass" || style === true) {
            return "dark";
        }
        if (style === "kx") {
            return "light";
        }
        if (mode !== "auto") {
            return mode;
        }
        try {
            return browser.matchMedia(DARK_QUERY).matches ? "dark" : "light";
        } catch {
            return "dark";
        }
    },

    activate() {
        this.users += 1;
        if (this.users === 1) {
            try {
                this._media = browser.matchMedia(DARK_QUERY);
                this._onSystemChange = () => {
                    const settings = this.current();
                    if (settings.mode === "auto" && !styleOf(settings)) {
                        this.apply();
                    }
                };
                this._media.addEventListener("change", this._onSystemChange);
            } catch {
                this._media = null;
            }
        }
        this.apply();
    },

    deactivate() {
        this.users = Math.max(0, this.users - 1);
        if (this.users) {
            return;
        }
        this._media?.removeEventListener("change", this._onSystemChange);
        this._media = null;
        const root = document.documentElement;
        for (const name of this.applied) {
            root.style.removeProperty(name);
        }
        this.applied = [];
        this.vars = {};
        root.classList.remove(THEMED_CLASS);
        delete root.dataset.kxMode;
        delete root.dataset.kxStyle;
    },

    /**
     * Every variable, in one pass, onto <html>. An invalid colour can never
     * get here (the store validates), and buildPalette falls back to the
     * default colour regardless: a theme is never empty or broken.
     */
    apply() {
        if (!this.users) {
            return;
        }
        const settings = this.current();
        const style = styleOf(settings);
        const mode = this.modeFor(settings.mode, style);
        const vars = buildPalette(normaliseHex(settings.themeColor) || DEFAULT_ACCENT, mode, {
            glass: style === "glass",
            kx: style === "kx",
        });
        const root = document.documentElement;
        for (const [name, value] of Object.entries(vars)) {
            root.style.setProperty(name, value);
        }
        this.applied = Object.keys(vars);
        this.vars = vars;
        root.classList.add(THEMED_CLASS);
        root.dataset.kxMode = mode;
        // A named theme's shapes - the Glass theme's panes and grid, the KX
        // theme's flat cards and dark header: dashboard.scss, under
        // [data-kx-style="glass"] and [data-kx-style="kx"].
        if (style) {
            root.dataset.kxStyle = style;
        } else {
            delete root.dataset.kxStyle;
        }
        appearanceBus.trigger("THEME_CHANGED");
    },
};
