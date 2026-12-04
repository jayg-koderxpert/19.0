/**
 * The dashboard grid's layout rules, as pure functions on plain data.
 *
 * A layout is an array of items, one per widget, in grid units:
 *
 *     [{ id: 12, x: 0, y: 0, w: 4, h: 4 }, { id: 13, x: 4, y: 0, w: 8, h: 8 }]
 *
 * x is the column (0..11), y the row, w and h the width and height in columns
 * and rows. On the server the same four numbers are dashboard.widget's column,
 * row, width and height.
 *
 * Every item sits exactly where its x and y say: there is no auto-flow. The
 * one rule is that items never overlap, and it is kept in the least
 * disruptive way there is - see moveItem().
 */

export const COLUMNS = 12;
const MAX_ROWS = 400;
/** Size limits per widget kind; anything else is a chart. */
export const SIZE_LIMITS = {
    tile: { minW: 2, minH: 2, maxW: COLUMNS, maxH: 12 },
    kpi: { minW: 2, minH: 2, maxW: COLUMNS, maxH: 12 },
    list: { minW: 3, minH: 4, maxW: COLUMNS, maxH: 30 },
    slicer: { minW: 2, minH: 3, maxW: COLUMNS, maxH: 30 },
    chart: { minW: 4, minH: 4, maxW: COLUMNS, maxH: 30 },
};

export function limitsFor(kind) {
    return SIZE_LIMITS[kind] || SIZE_LIMITS.chart;
}

export function overlaps(a, b) {
    return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
}

/** A copy that a caller may change without touching the original. */
export function cloneLayout(layout) {
    return layout.map((item) => ({ ...item }));
}

export function sameLayout(a, b) {
    const byId = new Map(b.map((item) => [item.id, item]));
    return (
        a.length === b.length &&
        a.every((item) => {
            const other = byId.get(item.id);
            return other && other.x === item.x && other.y === item.y && other.w === item.w && other.h === item.h;
        })
    );
}

/** Inside the grid and within the kind's size limits. */
export function clampItem(item, limits = SIZE_LIMITS.chart) {
    const w = Math.max(limits.minW, Math.min(limits.maxW, COLUMNS, Math.round(item.w)));
    const h = Math.max(limits.minH, Math.min(limits.maxH, Math.round(item.h)));
    return {
        ...item,
        w,
        h,
        x: Math.max(0, Math.min(COLUMNS - w, Math.round(item.x))),
        y: Math.max(0, Math.min(MAX_ROWS, Math.round(item.y))),
    };
}

/**
 * Put `target` (the item with that id, at its new x / y / w / h) into
 * `layout`, and push away only what it would cover.
 *
 * - The moved item keeps exactly the cell asked for.
 * - An item it overlaps is pushed straight down, just below it - no further.
 * - An item that pushed item now overlaps is pushed below *that* one in turn
 *   (a cascade), and so on; nothing else moves.
 * - Items that overlap nothing do not move at all, and nothing moves up or
 *   sideways.
 *
 * Always computed from the layout as it was when the drag began (the caller
 * passes that one, not the last preview), so an item pushed out of the way
 * goes back to its place as soon as the dragged one moves on.
 *
 * Returns a new layout; `layout` is not changed.
 */
export function moveItem(layout, target) {
    const items = cloneLayout(layout);
    const moved = items.find((item) => item.id === target.id);
    if (!moved) {
        return items;
    }
    Object.assign(moved, { x: target.x, y: target.y, w: target.w, h: target.h });
    const queue = [moved];
    let guard = 0;
    while (queue.length && guard++ < 10000) {
        const pusher = queue.shift();
        // Top to bottom, so a cascade keeps the items' order.
        const hit = items
            .filter((item) => item.id !== pusher.id && overlaps(item, pusher))
            .sort((a, b) => a.y - b.y || a.x - b.x || a.id - b.id);
        for (const item of hit) {
            if (item.id === moved.id) {
                continue;
            }
            // Just below the item that hit it: always further down, never up.
            item.y = pusher.y + pusher.h;
            queue.push(item);
        }
    }
    return items;
}

/**
 * A block dragged away leaves its cell empty: the block right next to it in
 * the same row slides left into it - only if it fits that cell exactly (the
 * same width and height, the same row, touching it) and the cell is really
 * empty. The cell that block leaves is filled the same way by the next one,
 * and so on along the row. Nothing else moves; with no exact fit, nothing
 * moves at all.
 *
 * `oldCell` is where the moved item (`movedId`) was; `layout` is the layout
 * after the move. Returns a new layout.
 */
export function fillVacated(layout, movedId, oldCell) {
    const items = cloneLayout(layout);
    let gap = { x: oldCell.x, y: oldCell.y, w: oldCell.w, h: oldCell.h };
    for (let guard = 0; guard < COLUMNS; guard++) {
        if (items.some((item) => overlaps(item, gap))) {
            break;
        }
        const next = items.find(
            (item) =>
                item.id !== movedId &&
                item.y === gap.y &&
                item.x === gap.x + gap.w &&
                item.w === gap.w &&
                item.h === gap.h
        );
        if (!next) {
            break;
        }
        const freed = { x: next.x, y: next.y, w: next.w, h: next.h };
        next.x = gap.x;
        gap = freed;
    }
    return items;
}

/**
 * Dropping one item on another of the same size swaps them.
 *
 * The item with id `id` is moved from its cell in `layout` to `target`. If
 * the target covers exactly one other item, and that item has exactly the
 * size of the moved item's old cell, and nothing else is in that old cell
 * (the moved item at its new place included), that item is the one to swap
 * with: it takes the old cell. Returns its id, or null - in which case the
 * drop pushes down as usual (moveItem).
 */
export function swapCandidate(layout, target) {
    const moving = layout.find((item) => item.id === target.id);
    if (!moving) {
        return null;
    }
    const hit = layout.filter((item) => item.id !== moving.id && overlaps(item, target));
    if (hit.length !== 1) {
        return null;
    }
    const other = hit[0];
    if (other.w !== moving.w || other.h !== moving.h) {
        return null;
    }
    const oldCell = { x: moving.x, y: moving.y, w: other.w, h: other.h };
    if (overlaps(oldCell, target)) {
        return null;
    }
    const blocked = layout.some(
        (item) => item.id !== moving.id && item.id !== other.id && overlaps(item, oldCell)
    );
    return blocked ? null : other.id;
}

/**
 * The layout after dropping `target` with a swap: the moved item at its
 * target, the swapped item in the moved item's old cell, nothing else moved.
 */
export function swapItems(layout, target, otherId) {
    const items = cloneLayout(layout);
    const moving = items.find((item) => item.id === target.id);
    const other = items.find((item) => item.id === otherId);
    const oldCell = { x: moving.x, y: moving.y };
    Object.assign(moving, { x: target.x, y: target.y, w: target.w, h: target.h });
    Object.assign(other, oldCell);
    return items;
}

/**
 * "Compact blocks": every item floats up as far as it can without
 * overlapping the ones above it - straight up, never sideways - in a stable
 * order (top to bottom, then left to right, then id).
 */
export function compactUp(layout) {
    const items = cloneLayout(layout).sort((a, b) => a.y - b.y || a.x - b.x || a.id - b.id);
    const placed = [];
    for (const item of items) {
        while (item.y > 0 && !placed.some((other) => overlaps({ ...item, y: item.y - 1 }, other))) {
            item.y -= 1;
        }
        placed.push(item);
    }
    const byId = new Map(items.map((item) => [item.id, item]));
    return layout.map((item) => byId.get(item.id));
}

/**
 * "Compact blocks" (1.1.7): gravity towards the top-left corner. In reading
 * order (top to bottom, then left to right, then id) each item first moves
 * down off anything already placed that it overlaps, then floats up as far
 * as it can, then left as far as it can - and again, until it can go no
 * further. Nothing is left with empty space above it or to its left that it
 * could fill. Applying it twice changes nothing.
 */
export function compactUpLeft(layout) {
    const items = cloneLayout(layout).sort((a, b) => a.y - b.y || a.x - b.x || a.id - b.id);
    const placed = [];
    const free = (item) => !placed.some((other) => overlaps(item, other));
    for (const item of items) {
        let guard = 0;
        while (!free(item) && guard++ < MAX_ROWS) {
            item.y += 1;
        }
        for (let moved = true; moved; ) {
            moved = false;
            while (item.y > 0 && free({ ...item, y: item.y - 1 })) {
                item.y -= 1;
                moved = true;
            }
            while (item.x > 0 && free({ ...item, x: item.x - 1 })) {
                item.x -= 1;
                moved = true;
            }
        }
        placed.push(item);
    }
    const byId = new Map(items.map((item) => [item.id, item]));
    return layout.map((item) => byId.get(item.id));
}

/** The first cell, row by row and left to right, where a w x h item overlaps nothing. */
export function firstFreeCell(layout, w, h) {
    const bottom = Math.max(0, ...layout.map((item) => item.y + item.h));
    for (let y = 0; y <= bottom; y++) {
        for (let x = 0; x + w <= COLUMNS; x++) {
            if (!layout.some((item) => overlaps({ x, y, w, h }, item))) {
                return { x, y };
            }
        }
    }
    return { x: 0, y: bottom };
}

/**
 * A layout as loaded, made safe once: items keep their saved cells, except an
 * item that overlaps one placed before it (oldest id first) - a widget added
 * outside the dashboard, at the corner, or a layout saved by an older
 * version - which goes to the first free cell. Nothing else moves.
 */
export function resolveOnLoad(layout) {
    const ordered = cloneLayout(layout).sort((a, b) => a.id - b.id);
    const placed = [];
    for (const item of ordered) {
        if (placed.some((other) => overlaps(item, other))) {
            Object.assign(item, firstFreeCell(placed, item.w, item.h));
        }
        placed.push(item);
    }
    const byId = new Map(placed.map((item) => [item.id, item]));
    return layout.map((item) => byId.get(item.id));
}

/** True if no two items overlap. */
export function isValid(layout) {
    return layout.every((a, i) => layout.slice(i + 1).every((b) => !overlaps(a, b)));
}
