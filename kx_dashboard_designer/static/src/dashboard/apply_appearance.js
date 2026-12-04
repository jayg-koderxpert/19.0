import { appearance, boardKey, clearPreview } from "./appearance_store";
import { LayoutManager } from "./layout_manager";
import { ThemeManager } from "./theme_manager";

/**
 * Make `dashboardId` the dashboard on screen: resolve its settings (its own
 * overrides over the defaults) and apply them - the theme variables on <html>
 * and data-nav on the dashboard - in one synchronous pass, so no frame shows
 * half of one dashboard's settings and half of another's.
 *
 * Called by the dashboard screen every time the dashboard on it changes:
 * opened from a menu, the switcher or a direct link, reached by the browser's
 * back / forward, or reloaded (dashboard_board.js, before its first render,
 * so the first frame already has the right colours). `null` - no dashboard,
 * "nothing shared with you" - applies the defaults.
 */
export function applyDashboardAppearance(dashboardId) {
    appearance.activeId = boardKey(dashboardId);
    clearPreview();
    ThemeManager.apply();
    LayoutManager.apply();
}
