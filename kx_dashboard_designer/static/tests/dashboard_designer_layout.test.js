import { describe, expect, test } from "@odoo/hoot";
import {
    clampItem,
    compactUp,
    compactUpLeft,
    fillVacated,
    firstFreeCell,
    isValid,
    limitsFor,
    moveItem,
    resolveOnLoad,
    swapCandidate,
    swapItems,
} from "@kx_dashboard_designer/dashboard/layout_engine";

/**
 * Arranging (1.1.4): only the moved block and the blocks it would cover
 * change; nothing else moves, gaps stay, "Compact blocks" floats up in order.
 */

describe.current.tags("desktop");

// A: a KPI top left; B: a chart beside it; C: a chart further down on the right.
const LAYOUT = () => [
    { id: 1, x: 0, y: 0, w: 3, h: 3 },
    { id: 2, x: 3, y: 0, w: 5, h: 6 },
    { id: 3, x: 8, y: 8, w: 4, h: 5 },
];
const cell = (layout, id) => {
    const { x, y, w, h } = layout.find((item) => item.id === id);
    return { x, y, w, h };
};

describe("kx_dashboard_designer layout engine", () => {
    test("kx_dashboard_designer: a block moved into empty space moves nothing else", () => {
        const after = moveItem(LAYOUT(), { id: 3, x: 0, y: 20, w: 4, h: 5 });
        expect(cell(after, 3)).toEqual({ x: 0, y: 20, w: 4, h: 5 });
        expect(cell(after, 1)).toEqual(cell(LAYOUT(), 1));
        expect(cell(after, 2)).toEqual(cell(LAYOUT(), 2));
    });

    test("kx_dashboard_designer: a block dropped on another pushes only that one", () => {
        // A onto B: B goes down just below A; C does not touch either and stays.
        const after = moveItem(LAYOUT(), { id: 1, x: 4, y: 1, w: 3, h: 3 });
        expect(cell(after, 1)).toEqual({ x: 4, y: 1, w: 3, h: 3 });
        expect(cell(after, 2)).toEqual({ x: 3, y: 4, w: 5, h: 6 });
        expect(cell(after, 3)).toEqual(cell(LAYOUT(), 3));
        expect(isValid(after)).toBe(true);
    });

    test("kx_dashboard_designer: a push cascades only to what it hits", () => {
        const layout = [
            { id: 1, x: 0, y: 0, w: 4, h: 4 },
            { id: 2, x: 0, y: 4, w: 4, h: 4 },
            { id: 3, x: 0, y: 8, w: 4, h: 4 },
            { id: 4, x: 6, y: 4, w: 4, h: 4 },
        ];
        const after = moveItem(layout, { id: 1, x: 0, y: 3, w: 4, h: 4 });
        expect(cell(after, 2).y).toBe(7);
        expect(cell(after, 3).y).toBe(11);
        expect(cell(after, 4)).toEqual(cell(layout, 4));
    });

    test("kx_dashboard_designer: a pushed block returns when the drag moves on", () => {
        // Always computed from the layout the drag began with.
        const base = LAYOUT();
        moveItem(base, { id: 1, x: 4, y: 1, w: 3, h: 3 });
        const later = moveItem(base, { id: 1, x: 0, y: 14, w: 3, h: 3 });
        expect(cell(later, 2)).toEqual(cell(LAYOUT(), 2));
        expect(cell(base, 2)).toEqual(cell(LAYOUT(), 2));
    });

    test("kx_dashboard_designer: resizing a KPI wider pushes only what it covers", () => {
        const after = moveItem(LAYOUT(), { id: 1, x: 0, y: 0, w: 6, h: 3 });
        expect(cell(after, 1)).toEqual({ x: 0, y: 0, w: 6, h: 3 });
        expect(cell(after, 2).y).toBe(3);
        expect(cell(after, 3)).toEqual(cell(LAYOUT(), 3));
    });

    test("kx_dashboard_designer: Compact blocks floats up, in order, never sideways", () => {
        const after = compactUp(LAYOUT());
        expect(after.map((item) => item.x)).toEqual(LAYOUT().map((item) => item.x));
        expect(cell(after, 3).y).toBe(0);
        expect(cell(after, 1).y).toBe(0);
        // Order kept: what was above stays above.
        const stacked = compactUp([
            { id: 1, x: 0, y: 5, w: 4, h: 2 },
            { id: 2, x: 0, y: 9, w: 4, h: 2 },
        ]);
        expect([cell(stacked, 1).y, cell(stacked, 2).y]).toEqual([0, 2]);
        // Twice is once.
        expect(compactUp(after)).toEqual(after);
    });

    test("kx_dashboard_designer: a new widget goes to the first free cell", () => {
        expect(firstFreeCell(LAYOUT(), 4, 4)).toEqual({ x: 8, y: 0 });
        const loaded = resolveOnLoad([...LAYOUT(), { id: 9, x: 0, y: 0, w: 3, h: 3 }]);
        expect(cell(loaded, 9)).toEqual({ x: 8, y: 0, w: 3, h: 3 });
        for (const id of [1, 2, 3]) {
            expect(cell(loaded, id)).toEqual(cell(LAYOUT(), id));
        }
        expect(isValid(loaded)).toBe(true);
    });

    test("kx_dashboard_designer: sizes stay within each kind's limits", () => {
        expect(clampItem({ id: 1, x: 11, y: -2, w: 1, h: 1 }, limitsFor("kpi"))).toEqual({
            id: 1,
            x: 10,
            y: 0,
            w: 2,
            h: 2,
        });
        const chart = clampItem({ id: 2, x: 0, y: 0, w: 2, h: 2 }, limitsFor("chart"));
        expect([chart.w, chart.h]).toEqual([4, 4]);
        expect(clampItem({ id: 3, x: 0, y: 0, w: 40, h: 4 }, limitsFor("list")).w).toBe(12);
    });

    test("kx_dashboard_designer: a block dropped on one of the same size swaps with it", () => {
        // Two KPIs side by side: A onto B - B takes A's old place.
        const pair = [
            { id: 1, x: 0, y: 0, w: 4, h: 4 },
            { id: 2, x: 4, y: 0, w: 4, h: 4 },
            { id: 3, x: 0, y: 6, w: 4, h: 4 },
        ];
        const target = { id: 1, x: 4, y: 0, w: 4, h: 4 };
        expect(swapCandidate(pair, target)).toBe(2);
        const after = swapItems(pair, target, 2);
        expect(cell(after, 1)).toEqual({ x: 4, y: 0, w: 4, h: 4 });
        expect(cell(after, 2)).toEqual({ x: 0, y: 0, w: 4, h: 4 });
        expect(cell(after, 3)).toEqual(cell(pair, 3));
        // Partly over it is enough.
        expect(swapCandidate(pair, { id: 1, x: 5, y: 1, w: 4, h: 4 })).toBe(2);
    });

    test("kx_dashboard_designer: no swap unless the other block fits the old place", () => {
        // A different size: pushed down instead.
        expect(swapCandidate(LAYOUT(), { id: 1, x: 4, y: 1, w: 3, h: 3 })).toBe(null);
        // Moved only a little: the old place is still under the dragged block.
        const pair = [
            { id: 1, x: 0, y: 0, w: 4, h: 4 },
            { id: 2, x: 4, y: 0, w: 4, h: 4 },
        ];
        expect(swapCandidate(pair, { id: 1, x: 2, y: 0, w: 4, h: 4 })).toBe(null);
        // Over two blocks at once: pushed.
        const three = [...pair, { id: 3, x: 8, y: 0, w: 4, h: 4 }];
        expect(swapCandidate(three, { id: 1, x: 6, y: 0, w: 4, h: 4 })).toBe(null);
        // Something else in the old place: pushed.
        const crowded = [
            { id: 1, x: 0, y: 0, w: 4, h: 4 },
            { id: 2, x: 4, y: 0, w: 4, h: 4 },
            { id: 3, x: 0, y: 0, w: 2, h: 2 },
        ];
        expect(swapCandidate(crowded, { id: 1, x: 4, y: 0, w: 4, h: 4 })).toBe(null);
    });

    test("kx_dashboard_designer: the next block of the same size slides into the place left", () => {
        // Team Leads Weekly: two 4 x 4 KPIs side by side; the first dragged down.
        const pair = [
            { id: 1, x: 0, y: 0, w: 4, h: 4 },
            { id: 2, x: 4, y: 0, w: 4, h: 4 },
        ];
        const moved = moveItem(pair, { id: 1, x: 0, y: 8, w: 4, h: 4 });
        const after = fillVacated(moved, 1, pair[0]);
        expect(cell(after, 2)).toEqual({ x: 0, y: 0, w: 4, h: 4 });
        expect(cell(after, 1)).toEqual({ x: 0, y: 8, w: 4, h: 4 });
        // A row of three: each slides one place along.
        const row = [...pair, { id: 3, x: 8, y: 0, w: 4, h: 4 }];
        const three = fillVacated(moveItem(row, { id: 1, x: 0, y: 8, w: 4, h: 4 }), 1, row[0]);
        expect([cell(three, 2).x, cell(three, 3).x]).toEqual([0, 4]);
    });

    test("kx_dashboard_designer: nothing slides without an exact fit", () => {
        // The neighbour is a different size: the place stays empty.
        const moved = moveItem(LAYOUT(), { id: 1, x: 0, y: 20, w: 3, h: 3 });
        expect(cell(fillVacated(moved, 1, LAYOUT()[0]), 2)).toEqual(cell(LAYOUT(), 2));
        // The neighbour is not touching: nothing slides.
        const apart = [
            { id: 1, x: 0, y: 0, w: 4, h: 4 },
            { id: 2, x: 5, y: 0, w: 4, h: 4 },
        ];
        const gone = moveItem(apart, { id: 1, x: 0, y: 8, w: 4, h: 4 });
        expect(cell(fillVacated(gone, 1, apart[0]), 2).x).toBe(5);
        // The dragged block still covers its old place: nothing slides.
        const pair = [
            { id: 1, x: 0, y: 0, w: 4, h: 4 },
            { id: 2, x: 4, y: 0, w: 4, h: 4 },
        ];
        const nudged = moveItem(pair, { id: 1, x: 0, y: 2, w: 4, h: 4 });
        expect(cell(fillVacated(nudged, 1, pair[0]), 2)).toEqual(cell(pair, 2));
    });

    test("kx_dashboard_designer: Compact blocks moves every block to the top, then left", () => {
        // The layout from the screenshot: both KPIs left with space above and to the left.
        const loose = [
            { id: 1, x: 1, y: 2, w: 4, h: 4 },
            { id: 2, x: 4, y: 6, w: 4, h: 4 },
        ];
        const packed = compactUpLeft(loose);
        expect(cell(packed, 1)).toEqual({ x: 0, y: 0, w: 4, h: 4 });
        expect(cell(packed, 2)).toEqual({ x: 4, y: 0, w: 4, h: 4 });
        expect(compactUpLeft(packed)).toEqual(packed);
    });

    test("kx_dashboard_designer: with Compact blocks a drop changes the order, never leaves a gap", () => {
        const pair = [
            { id: 1, x: 0, y: 0, w: 4, h: 4 },
            { id: 2, x: 4, y: 0, w: 4, h: 4 },
        ];
        // Orders dragged below Quotations: Quotations takes the first place.
        const below = compactUpLeft(moveItem(pair, { id: 1, x: 4, y: 6, w: 4, h: 4 }));
        expect(cell(below, 2)).toEqual({ x: 0, y: 0, w: 4, h: 4 });
        expect(cell(below, 1)).toEqual({ x: 4, y: 0, w: 4, h: 4 });
        // Dragged far down on its own column: Quotations is higher, so it goes
        // first - left into the empty place - and Orders lands right under it.
        const down = compactUpLeft(moveItem(pair, { id: 1, x: 0, y: 12, w: 4, h: 4 }));
        expect(cell(down, 2)).toEqual({ x: 0, y: 0, w: 4, h: 4 });
        expect(cell(down, 1)).toEqual({ x: 0, y: 4, w: 4, h: 4 });
        // A full row stays a row; what does not fit goes underneath, at the left.
        const row = [
            { id: 1, x: 0, y: 0, w: 4, h: 3 },
            { id: 2, x: 4, y: 0, w: 4, h: 3 },
            { id: 3, x: 8, y: 0, w: 4, h: 3 },
            { id: 4, x: 7, y: 9, w: 6, h: 4 },
        ];
        const packedRow = compactUpLeft(row);
        expect(cell(packedRow, 4)).toEqual({ x: 0, y: 3, w: 6, h: 4 });
        expect(isValid(packedRow)).toBe(true);
    });

    test("kx_dashboard_designer: Compact blocks resolves overlaps too", () => {
        const piled = [
            { id: 1, x: 0, y: 0, w: 6, h: 4 },
            { id: 2, x: 0, y: 0, w: 6, h: 4 },
            { id: 3, x: 3, y: 2, w: 6, h: 4 },
        ];
        const packed = compactUpLeft(piled);
        expect(isValid(packed)).toBe(true);
        expect(cell(packed, 1)).toEqual({ x: 0, y: 0, w: 6, h: 4 });
        // Overlapping blocks are moved down first, then float up and left.
        expect(cell(packed, 2)).toEqual({ x: 0, y: 4, w: 6, h: 4 });
        expect(cell(packed, 3)).toEqual({ x: 0, y: 8, w: 6, h: 4 });
    });
});
