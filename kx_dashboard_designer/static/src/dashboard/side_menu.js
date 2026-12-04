import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { browser } from "@web/core/browser/browser";
import { ErrorHandler } from "@web/core/utils/components";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { UserMenu } from "@web/webclient/user_menu/user_menu";
import { SideMenuIcon } from "./side_menu_icon";
import { appearance, resolveColour } from "./appearance_store";
import { LayoutManager } from "./layout_manager";

/**
 * Systray entries the side menu draws itself, or that make no sense in it: the
 * user menu is the avatar at the top, and the burger menu is the phone
 * navigation the side menu replaces.
 */
const OWN_ENTRIES = ["web.user_menu", "burger_menu"];

/**
 * Odoo's own user menu - preferences, documentation, dark mode, log out, and
 * whatever installed apps add - opened from the side menu's large avatar
 * instead of the top bar's small one.
 */
export class SideUserMenu extends UserMenu {
    static template = "kx_dashboard_designer.SideUserMenu";
    // Which way the menu opens: away from the bar, wherever the bar is.
    static props = { position: { type: String, optional: true } };
}

/**
 * Everything the top bar carries, in a menu along whichever edge the reader
 * chose (LayoutManager): left, right, a bar across the top, or a tab bar along
 * the bottom on a phone. One markup for all four; the stylesheet lays it out
 * from the data-nav attribute on the dashboard's root.
 *
 * The dashboard opens full screen (DashboardBoard.target), which hides Odoo's
 * top bar; this panel takes over its whole job rather than part of it. The
 * apps, the current app's menus and the systray all come from the same
 * registries and service the top bar reads, so a menu added by a designer, or
 * a systray icon added by an installed app such as Discuss, appears here
 * without this module knowing about it.
 */
export class DashboardSideMenu extends Component {
    static template = "kx_dashboard_designer.DashboardSideMenu";
    static components = { SideMenuIcon, SideUserMenu, Dropdown, DropdownItem, ErrorHandler };
    static props = {
        actionId: { type: [Number, Boolean], optional: true },
        // The dashboard on screen: one opened from the switcher has no stored
        // action, so its menu entry is found by the dashboard instead.
        boardId: { type: [Number, Boolean], optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.menuService = useService("menu");
        this.command = useService("command");
        // Enterprise's home menu, when it is installed: the apps button opens
        // it, as the top bar's does there.
        this.homeMenu = registry.category("services").contains("home_menu")
            ? useService("home_menu")
            : null;
        this.appearance = useState(appearance);
        this.state = useState({
            boards: [],
            canDesign: false,
        });
        onWillStart(() => this.loadBoards());
        // The web client can settle on the current app after this screen is
        // already drawn - after a reload of a dashboard opened from the
        // switcher, it reads the app back from the session only once the
        // action has loaded. The top bar redraws on this event; so does this.
        useBus(this.env.bus, "MENUS:APP-CHANGED", () => this.render());
    }

    async loadBoards() {
        try {
            const result = await this.orm.call("dashboard.board", "load_side_menu", []);
            this.state.boards = result.boards;
            this.state.canDesign = result.can_design;
        } catch {
            // The board's own error says what went wrong; the app menus still show.
        }
    }

    // -------------------------------------------------------------- layout

    /** The position of the dashboard this menu belongs to. */
    get position() {
        return LayoutManager.positionFor(this.appearance, this.props.boardId);
    }

    /** Folding applies to a side menu only; a top or bottom bar is always a row. */
    get collapsed() {
        return (
            this.appearance.defaults.navCollapsed &&
            LayoutManager.isVertical(this.appearance, this.props.boardId)
        );
    }

    get dropdownPosition() {
        return LayoutManager.dropdownPosition(this.appearance, this.props.boardId);
    }

    /** A dashboard entry's theme colour, for the dot beside it. */
    dotStyle(entry) {
        return `--kx-dot: ${resolveColour(this.appearance, entry.board.id)}`;
    }

    /** The fold arrow points the way the menu will move, mirrored on the right. */
    get foldIcon() {
        const towardsEdge = this.collapsed ? "out" : "in";
        if (this.position === "right") {
            return towardsEdge === "in" ? "chevron_right" : "chevron_left";
        }
        return towardsEdge === "in" ? "chevron_left" : "chevron_right";
    }

    toggle() {
        LayoutManager.setCollapsed(!this.appearance.defaults.navCollapsed);
    }

    /** Odoo's own search: menus, records and commands (Ctrl+K). */
    openSearch() {
        this.command.openMainPalette();
    }

    // ---------------------------------------------------------------- apps

    get apps() {
        return this.menuService.getApps();
    }

    /**
     * The app this dashboard belongs to: the one whose menu opens this very
     * action, so a dashboard filed under Sales shows the Sales menus - then
     * whatever the web client last settled on.
     */
    get currentApp() {
        const own = this.menuService
            .getAll()
            .find((menu) => menu.actionID && menu.actionID === this.props.actionId);
        if (own) {
            return this.menuService.getMenu(own.appID);
        }
        return this.menuService.getCurrentApp();
    }

    get title() {
        return this.currentApp?.name || "";
    }

    openHomeMenu() {
        this.homeMenu.toggle(true);
    }

    menuHref(menu) {
        return `/odoo/${menu.actionPath || "action-" + menu.actionID}`;
    }

    selectMenu(menu) {
        if (!menu.actionID) {
            return;
        }
        const board = this.state.boards.find((b) => b.action_id === menu.actionID);
        if (menu.actionID === this.props.actionId || (board && board.id === this.props.boardId)) {
            return;
        }
        if (menu.id) {
            this.menuService.selectMenu(menu);
        } else {
            // A dashboard with no menu in this app: open its action directly,
            // since selectMenu would also make it "the current app".
            this.action.doAction(menu.actionID, { clearBreadcrumbs: true });
        }
    }

    // ------------------------------------------------------------- entries

    /**
     * The current app's menus, as the top bar would show them, with each
     * dashboard's own icon - followed by any dashboard shared with this user
     * that is filed under another app, so none goes missing from the list.
     */
    get entries() {
        const boardsByAction = new Map(
            this.state.boards.map((board) => [board.action_id, board])
        );
        const app = this.currentApp;
        const sections = app ? this.menuService.getMenuAsTree(app.id).childrenTree : [];
        const entries = [];
        const listed = new Set();
        for (const section of sections) {
            const board = boardsByAction.get(section.actionID);
            if (board) {
                listed.add(board.id);
            }
            const children = this.flatten(section.childrenTree);
            entries.push({
                key: `menu_${section.id}`,
                name: section.name,
                menu: section,
                board,
                children,
                icon: board ? board.icon : children.length ? "settings" : "fa-th-large",
            });
        }
        for (const board of this.state.boards) {
            if (!listed.has(board.id)) {
                entries.push({
                    key: `board_${board.id}`,
                    name: board.name,
                    menu: { id: false, actionID: board.action_id, name: board.name },
                    board,
                    children: [],
                    icon: board.icon,
                });
            }
        }
        return entries;
    }

    /** A section's submenus as one list; a nested group becomes a heading. */
    flatten(tree, depth = 0) {
        const items = [];
        for (const menu of tree || []) {
            if (menu.childrenTree?.length) {
                items.push({ id: menu.id, name: menu.name, header: true });
                items.push(...this.flatten(menu.childrenTree, depth + 1));
            } else {
                items.push({ id: menu.id, name: menu.name, menu, depth });
            }
        }
        return items;
    }

    isActive(entry) {
        if (entry.board && this.props.boardId) {
            return entry.board.id === this.props.boardId;
        }
        return Boolean(entry.menu.actionID) && entry.menu.actionID === this.props.actionId;
    }

    // -------------------------------------------------------------- systray

    get trayItems() {
        return registry
            .category("systray")
            .getEntries()
            .filter(([key]) => !OWN_ENTRIES.includes(key))
            .map(([key, value]) => ({ key, ...value }))
            .filter((item) => ("isDisplayed" in item ? item.isDisplayed(this.env) : true))
            .reverse();
    }

    handleItemError(error, item) {
        // As the top bar does: drop the faulty entry, report the error.
        item.isDisplayed = () => false;
        Promise.resolve().then(() => {
            throw error;
        });
    }

    logOut() {
        browser.location.href = `${browser.location.origin}/web/session/logout`;
    }
}
