# Appearance: menu position and theme

The dashboard screen has an **Appearance** panel (palette button in the header card) with the menu
position (Left, Right, Top), the theme colour (any colour: picker, hex field, hue slider), Light / Dark /
Auto, and "Icons only" for the side menu. Position, colour and mode are kept **per dashboard**; "Icons
only" is the reader's, for all of them.

## Storage

One key, `localStorage["dashAppearance:v1"]`:

```json
{
  "defaults":  { "navPosition": "left", "themeColor": "#2f6bff", "mode": "auto", "glass": false, "navCollapsed": false },
  "overrides": {
    "8":  { "navPosition": "top", "themeColor": "#e53935" },
    "9":  { "themeColor": "#fdd835" },
    "12": { "glass": true }
  }
}
```

- Keys of `overrides` are dashboard ids (`dashboard.board`). An override holds only the fields changed
  for that dashboard; the rest come from `defaults` (`resolve()` in `appearance_store.js`).
- Valid values only: `navPosition` left / right / top, `themeColor` `#rrggbb`, `mode` light / dark / auto,
  `glass` true / false (1.1.8).
  Anything else - on load, from another tab, from a backend - is dropped by `cleanSettings()`.
- Saved at once, except while a colour is dragged: shown live, saved 300 ms after the drag pauses.
- 1.1.x's `kx_dashboard_designer.appearance` key is read once into `defaults` and removed.

### Moving the storage to the server

Everything goes through `storageAdapter` in `appearance_store.js`; replace its two functions and nothing
else changes:

```js
export const storageAdapter = {
    async getSettings() {
        return rpc("/kx_dashboard_designer/appearance");            // { defaults, overrides } for this user
    },
    async saveSettings(settings) {
        await rpc("/kx_dashboard_designer/appearance/save", { settings });
    },
};
```

Both may be async: the defaults apply until `getSettings()` answers, then its answer replaces them. On the
server, a JSON field on `res.users.settings` (one row per user) is the natural home; validate it with the
same rules. The "storage" event (other tabs) is localStorage's own; with a server, another tab would pick
changes up on its next load, or through Odoo's bus.

## Applying

`applyDashboardAppearance(id)` (`apply_appearance.js`) resolves a dashboard's settings and writes the theme
variables on `<html>` and `data-nav` on the dashboard in one pass. The dashboard screen calls it whenever
the dashboard on it changes, before its first render. Switching fades the colours over about 250 ms
(registered `@property` colours) and fades the new layout in when the menu moves; nothing moves with
reduced motion. Charts read the final colours from `ThemeManager.vars`, never a half-faded computed value.

## Where it lives

| File | Job |
|---|---|
| `static/src/dashboard/appearance_store.js` | The choices (reactive), load/save/reset, the `THEME_CHANGED` bus |
| `static/src/dashboard/theme_manager.js` | `buildPalette()`: every colour from one base colour, with the WCAG checks; writes the variables on `<html>` while a dashboard is on screen |
| `static/src/dashboard/layout_manager.js` | `NAV_POSITIONS`, `data-nav` on the root, phone detection, the animated switch |
| `static/src/dashboard/appearance_panel.js` | The panel (template `kx_dashboard_designer.AppearancePanel` in `side_menu.xml`) |
| `static/src/dashboard/side_menu.js` | The menu: Odoo's apps, menus, systray and user menu (templates in `side_menu.xml`) |
| `static/src/dashboard/dashboard.scss` | 1.1.0's layout rules, then "The dashboard screen's look": only the variables, scoped to `.o_kx_dashboard`; one `[data-nav="…"]` block per position |

`DashboardBoard` plugs the two managers in: `attach(rootElement)` on mount, `detach()` on unmount. Charts
read `--chart-1..6`, `--muted` and `--line` from the canvas and redraw on `THEME_CHANGED` - on the dashboard
screen only; a chart outside it (the widget form's preview, the wallboard) keeps Odoo's palette.

## How the colours are generated

Everything comes from the one colour the reader picks (`buildPalette(hex, mode)` in `theme_manager.js`):

- **Hue and saturation** are taken from it; each role then gets its own lightness. A grey (saturation
  under 8%) keeps a grey backdrop and draws its charts in a calm blue, since a grey has no hue.
- **Backdrop:** `--bg1` the hue at 10% lightness (light mode 97%), `--bg2` the hue shifted 8° at 24% (88%),
  `--glow` the hue more saturated.
- **Glass, lines, hover, pressed, surfaces, shadows:** translucent tints of the same hue, so borders and
  highlights always belong to the theme.
- **Text and muted text:** white or near-black, whichever reads better, then checked at 4.5:1 against every
  surface (backdrop, glass over each part of it, a pressed item, a dropdown). If the glow is too bright for
  that it is dimmed, then the backdrop is pushed away from the text, until it passes.
- **Links** (1.1.9): `--link` (and `--link-rgb`, the "r, g, b" Bootstrap 5.3 draws links from) is the hue at
  5.2:1 on every surface, dialogs included - used for links, `text-primary` and `text-info` inside the
  dashboard and its dialogs and menus, where Odoo's purple and teal do not read on a dark theme.
- **Accent:** `--accent` is exactly the chosen colour; `--accent-fill` (behind text) and `--ring` (focus,
  indicators) move in lightness only as far as needed to reach 4.5:1 and 3:1.
- **Charts:** hue offsets 0°, 40°, 160°, 200°, 280°, 100° from the base, alternating between two contrast
  tiers (3.1:1 and 4.3:1 against the glass) so neighbours differ in lightness as well as hue. Widget edges
  use offsets too; up / down / caution keep fixed hues and are made readable.
- The checks aim slightly above AA (4.6, 3.1): the browser rounds the alpha of translucent colours.

`static/tests/dashboard_designer_theme.test.js` checks white, black, grey, pure primaries and the default
in both modes.

## The Glass theme (1.1.8)

The **Glass theme** button in the Appearance panel ("Style") turns on a fixed look: clear glass on deep navy,
white text, no strong colour. It is a setting like the others (`glass`): this dashboard only, or every
dashboard once confirmed, and "Reset" clears it.

- **Colours:** `buildPalette(hex, mode, { glass: true })` - the same generator and the same contrast checks,
  with the Glass recipe: a navy backdrop (hue 212°), panels of white at 7% / 3.5%, white edges at 22% / 38%,
  white hover and pressed fills, a softer glow, a near-flat shadow, steel-blue muted text, and "on" states
  in frosted steel blue (`GLASS_ACCENT`) with white text. Always dark, whatever the chosen mode.
- **The chosen colour and mode are kept** underneath and come back when Glass is turned off; their controls
  are disabled while it is on. The dot beside a glass dashboard in the menus is `GLASS_DOT`.
- **Shapes:** `ThemeManager` sets `data-kx-style="glass"` on `<html>`; `dashboard.scss` then gives panels,
  cards and the side menu a 14px corner and buttons a 10px corner.
- **Detail** (1.1.12): the backdrop is the navy plus two layers on the dashboard's own pseudo-elements - a 56px
  grid at 5% white, blurred 0.8px and masked to fade out towards the edges (`::before`), and three pools of
  light at 8-10%, blurred 28px (`::after`). Panes: `backdrop-filter: blur(22px) saturate(140%)`, a 6% sheen
  from the top left, a 4.5% white grain (an inline SVG `feTurbulence`), an edge drawn by a masked
  `::before` (40% white at the top left down to 4% along the sides), a soft double shadow and a top highlight.
  All of it stays under the "glass + pressed fill over the lit backdrop" surface `buildPalette` checks text on.
- **Two traps:** (1) a `view-transition-name` makes its element a backdrop root - nothing inside it can frost
  what lies behind - so the menu and the content are named only while a transition runs
  (`html.o_kx_view_transition`, `LayoutManager.animate`). (2) Odoo's asset bundler rewrites every `url(` in a
  stylesheet, including the one inside a data URI; the grain's SVG writes its filter reference as
  `url%28%23n%29`, and its rect is transparent so a lost filter costs the grain, not the pane.

## The KX theme (1.1.17)

The **KX theme** button sits beside Glass theme under "Style". Another fixed look, after a product-overview
mockup: white cards on a soft grey page, a dark header card with a magenta glow, ink and magenta. It is the
setting `kx`, with the same scopes as every setting.

- **One style at a time:** the panel turns the other theme off in the same change (`{ kx: true, glass: false }`),
  so "All dashboards" stages and confirms one "style". `styleOf(settings)` gives `"glass"`, `"kx"` or `null`;
  settings written by hand with both on get Glass. The origin badge on "Style" covers both fields.
- **Colours:** `buildPalette(hex, mode, { kx: true })`, the same generator and checks with the KX recipe: page
  `#f8f7f9` to `#f1eff3` (hue 270°, 12-16% saturation), opaque white cards and dialogs, hairline lines (11% /
  22% of a dark violet grey), hover and pressed as a 6% / 11% magenta wash, text `#1b1620`, a muted grey as
  light as AA allows, accent `KX_ACCENT` (`#b62fa6`). "On" (`--accent-fill`) is the ink with white text, as the
  mockup's "Submit"; progress bars use `--accent`. Charts are `KX_CHART` (magenta, green, red, ink grey,
  violet, amber), each moved until it stands 3:1 on white with neighbours a tier apart; the six widget
  colours come from fixed hues (`KX_EDGES`). The link is held at 8.2:1 (`KX_LINK_RATIO`): every KX surface is
  near white, and Odoo draws the domain editor's "all / any" at 75% opacity. Always light.
- **Shapes** (`[data-kx-style="kx"]` in `dashboard.scss`): 16px cards (20px side menu) without blur and with
  a two-step soft shadow; the header (`.o_kx_dashboard_head`) redefines `--text`, `--muted`, `--line`,
  `--hover`, `--active`, `--accent-fill/-ink`, `--ring`, `--link` and `--bg2` for itself - white on a near
  black with three radial magenta / violet glows and the Glass theme's grain - so its switcher, period,
  filters and buttons follow without rules of their own; what opens from it (dropdowns, date pickers) is
  drawn outside and keeps the page's colours. A widget's colour is `--kx-tile`: a 28px tinted tile behind
  its icon (`color-mix`, 14%), a 10px square when it has none; the left edge is a plain hairline. Figures
  are 700 with -0.02em spacing.
- **Card buttons:** under `@media (hover: hover)` the tools overlay is hidden until the card is hovered or
  holds the focus (or its menu is open), and the header's right padding drops to 20px. Headless Chrome
  reports no hover - to see it in a test, copy the `(hover: hover)` rules into the page.

## Add a menu position

1. `layout_manager.js`: add `{ key, label }` to `NAV_POSITIONS` and its dropdown direction to
   `DROPDOWN_POSITIONS`.
2. `appearance_store.js`: add the key to `NAV_KEYS`, so it can be saved.
3. `side_menu_icon.js`: add an `nav_<key>` icon for the panel.
4. `dashboard.scss`: add a `.o_kx_dashboard[data-nav="<key>"] { … }` block. Lay out the one menu with
   `flex-direction` and `order`; do not add a second menu to the template.

## Tours

The dashboard screen has no Odoo top bar. Tour steps that read it take the menu as an alternative, e.g.
`.o_menu_sections button:contains('Configuration'), .o_kx_sidenav_items .o_kx_sidenav_item:contains('Configuration')`.
The menu's apps button carries `o_navbar_apps_menu`, so `stepUtils.showAppsMenuItem()` works on it; wait
for `.o_action_manager .o_action` first, or the top bar's apps button can be clicked while the first screen is
still loading and open the app a second time.

Under 640px the position is always `bottom` (a tab bar), whatever is saved.
