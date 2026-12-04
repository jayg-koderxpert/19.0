import { Component } from "@odoo/owl";

/**
 * Outline icons for the side menu, drawn here on a 24px grid.
 *
 * Font Awesome 4, which Odoo ships, is almost all solid glyphs, and the side
 * menu's look is thin strokes. Hand-drawn rather than taken from an icon set,
 * for the same reason no chart library is bundled: nothing in this module
 * carries a third-party licence.
 *
 * Keyed by the stored values of dashboard.board.icon (see ICON_SELECTION),
 * which are Font Awesome names because they predate this drawing.
 */
const SHAPES = {
    "fa-th-large": [
        { rect: { x: 4, y: 4, width: 6.5, height: 6.5, rx: 1.5 } },
        { rect: { x: 13.5, y: 4, width: 6.5, height: 6.5, rx: 1.5 } },
        { rect: { x: 4, y: 13.5, width: 6.5, height: 6.5, rx: 1.5 } },
        { rect: { x: 13.5, y: 13.5, width: 6.5, height: 6.5, rx: 1.5 } },
    ],
    "fa-home": [{ path: "M4 11.5 12 4.5l8 7M6 9.8V20h12V9.8M10 20v-5.5h4V20" }],
    "fa-line-chart": [{ path: "M4 4v16h16M7.5 15l4-4.5 3 3L19 8" }],
    "fa-bar-chart": [{ path: "M4 20h16M7.5 20v-6M12 20V6.5M16.5 20v-9" }],
    "fa-pie-chart": [
        { path: "M11 4.1A8 8 0 1 0 19.9 13H11z" },
        { path: "M14 3.6A7 7 0 0 1 20.4 10H14z" },
    ],
    "fa-area-chart": [{ path: "M4 4v16h16M6.5 17l4-5 3.5 2.5 5-6V17z" }],
    "fa-tachometer": [
        { path: "M4.5 17.5a7.5 7.5 0 1 1 15 0M12 17.5l3.5-5" },
        { circle: { cx: 12, cy: 17.5, r: 1.2 } },
    ],
    "fa-money": [
        { rect: { x: 3, y: 6, width: 18, height: 12, rx: 2 } },
        { circle: { cx: 12, cy: 12, r: 2.6 } },
        { path: "M6.5 9.5v.01M17.5 14.5v.01" },
    ],
    "fa-shopping-cart": [
        { path: "M3 4.5h2.2l2.3 10.5h10.3L20 8H6.3" },
        { circle: { cx: 9, cy: 19, r: 1.3 } },
        { circle: { cx: 16.5, cy: 19, r: 1.3 } },
    ],
    "fa-users": [
        { circle: { cx: 9, cy: 8.5, r: 3.2 } },
        { path: "M3.5 19.5a5.5 5.5 0 0 1 11 0M15.5 5.6a3 3 0 0 1 0 5.8M17 14.4a5 5 0 0 1 3.5 5.1" },
    ],
    "fa-user": [
        { circle: { cx: 12, cy: 8, r: 3.6 } },
        { path: "M5 20a7 7 0 0 1 14 0" },
    ],
    "fa-briefcase": [
        { rect: { x: 3, y: 7, width: 18, height: 13, rx: 2 } },
        { path: "M9 7V5h6v2M3 12.5h18" },
    ],
    "fa-truck": [
        { path: "M3 6h11v10.5H3zM14 10h4l3 3.2v3.3h-7" },
        { circle: { cx: 7, cy: 18.3, r: 1.7 } },
        { circle: { cx: 17, cy: 18.3, r: 1.7 } },
    ],
    "fa-cubes": [{ path: "M12 3.5l8 4.3v8.4L12 20.5l-8-4.3V7.8zM4 7.8l8 4.3 8-4.3M12 12.1v8.4" }],
    "fa-calendar": [
        { rect: { x: 4, y: 5.5, width: 16, height: 14.5, rx: 2 } },
        { path: "M4 10h16M8.5 3.5v4M15.5 3.5v4" },
    ],
    "fa-bell": [{ path: "M6.5 16v-5a5.5 5.5 0 0 1 11 0v5l1.5 2h-14zM10 20.5a2 2 0 0 0 4 0" }],
    "fa-comments": [{ path: "M4 5h16v11H10l-4.5 3.5V16H4z" }],
    "fa-star": [{ path: "M12 3.8l2.5 5.2 5.6.7-4.1 3.9 1 5.6L12 16.5l-5 2.7 1-5.6-4.1-3.9 5.6-.7z" }],
    "fa-filter": [{ path: "M4 5h16l-6.2 7.6v5.6L10.2 20v-7.4z" }],
    // Not dashboard icons: the side menu's own controls.
    settings: [
        { circle: { cx: 12, cy: 12, r: 3.3 } },
        {
            path:
                "M12 3v2.2M12 18.8V21M3 12h2.2M18.8 12H21M5.6 5.6l1.6 1.6M16.8 16.8l1.6 1.6" +
                "M5.6 18.4l1.6-1.6M16.8 7.2l1.6-1.6",
        },
    ],
    logout: [{ path: "M10 4H5v16h5M14.5 8l4 4-4 4M18.5 12H9" }],
    search: [
        { circle: { cx: 11, cy: 11, r: 6.5 } },
        { path: "M16 16l4.5 4.5" },
    ],
    palette: [
        {
            path:
                "M12 3.5a8.5 8.5 0 1 0 0 17c1.2 0 1.8-.8 1.8-1.7 0-1.1-.9-1.5-.9-2.5 " +
                "0-1 .8-1.6 1.8-1.6h2.1a3.7 3.7 0 0 0 3.7-3.7C20.5 7 16.7 3.5 12 3.5z",
        },
        { circle: { cx: 7.8, cy: 11, r: 1.1 } },
        { circle: { cx: 10.5, cy: 7.3, r: 1.1 } },
        { circle: { cx: 15, cy: 7.8, r: 1.1 } },
    ],
    // The three menu positions, for the Appearance panel.
    nav_left: [{ rect: { x: 3.5, y: 4.5, width: 17, height: 15, rx: 2 } }, { path: "M9 4.5v15" }],
    nav_right: [{ rect: { x: 3.5, y: 4.5, width: 17, height: 15, rx: 2 } }, { path: "M15 4.5v15" }],
    nav_top: [{ rect: { x: 3.5, y: 4.5, width: 17, height: 15, rx: 2 } }, { path: "M3.5 9.5h17" }],
    // Two frosted panes, one over the other, with a glint: the Glass theme.
    glass: [
        { rect: { x: 3.5, y: 8, width: 12, height: 12, rx: 2.5 } },
        { rect: { x: 8.5, y: 4, width: 12, height: 12, rx: 2.5 } },
        { path: "M11.5 9.5l3-3M11.5 12.5l6-6" },
    ],
    // A board with a dark band across the top and three bars: the KX theme.
    kx: [
        { rect: { x: 3.5, y: 4.5, width: 17, height: 15, rx: 2.5 } },
        { path: "M3.5 9.5h17M6.5 7h4" },
        { path: "M8 16.5v-3M12 16.5v-4.5M16 16.5v-2" },
    ],
    chevron_left: [{ path: "M14 7l-5 5 5 5" }],
    chevron_right: [{ path: "M10 7l5 5-5 5" }],
};

export class SideMenuIcon extends Component {
    static template = "kx_dashboard_designer.SideMenuIcon";
    static props = { name: String };

    get shapes() {
        return SHAPES[this.props.name] || SHAPES["fa-th-large"];
    }
}
