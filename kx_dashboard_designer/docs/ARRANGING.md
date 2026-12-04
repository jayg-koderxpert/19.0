# Arranging a dashboard

## The layout

A dashboard's layout is one cell per widget on a 12-column grid with 40 px rows (12 px gaps):

```json
[
  { "id": 44, "x": 0, "y": 0,  "w": 3, "h": 3 },
  { "id": 45, "x": 3, "y": 0,  "w": 5, "h": 6 },
  { "id": 46, "x": 8, "y": 8,  "w": 4, "h": 5 }
]
```

`x` / `y` / `w` / `h` are `dashboard.widget`'s `column` / `row` / `width` / `height`, saved per dashboard by
`dashboard.board.save_layout()` together with the dashboard's `layout_compact` ("Compact blocks"). Every widget
is placed by `grid-column` / `grid-row` from its own cell - no auto-flow, no floats, no masonry - so nothing
moves unless its own cell changes.

## The rules (`static/src/dashboard/layout_engine.js`)

- **Move or resize** (`moveItem(base, target)`): the widget takes exactly the target cell. Any widget it
  overlaps is pushed straight down to just below it; a widget that one now overlaps is pushed below *that*
  one, and so on (a queue, with a loop guard). Widgets that overlap nothing are not touched; nothing moves up
  or sideways. During a drag this is recomputed from the layout as it was when the drag began, each time the
  snapped cell changes - so a widget pushed aside returns as soon as the dragged one moves on, and pushes never
  pile up.
- **Slide into the gap** (`fillVacated()`, 1.1.6): once the moved widget has left its old cell and the cell is
  empty, the widget touching it on the right in the same row slides left into it - only with exactly the same
  width and height. The cell it leaves is filled the same way, along the row. Applied to the live preview, so
  it undoes itself as soon as the dragged widget comes back.
- **Swap** (`swapCandidate()`, `swapItems()`, 1.1.5): a move whose target covers exactly one other widget,
  of exactly the moved widget's size, whose old cell the target does not cover and nothing else occupies,
  swaps the two on drop - the other widget takes the old cell. During the drag nothing moves: the other widget
  is marked and the old cell shown as its destination. Anything else falls back to the push rule below.
- **Compact blocks** (`compactUpLeft()`, 1.1.7; on by default): sorted by y, then x, then id, each widget
  first goes down past any widget already placed that it overlaps, then moves up while the cell above is
  free and left while the cell to its left is free, repeating until it can do neither. So every widget sits as
  high as it can, then as far left as it can, with no gap above or before it; applying it twice changes
  nothing. Run on the live preview after every move, so the placeholder shows where the widget will land. The
  1.1.4 rule (`compactUp()`, straight up only) is still exported for anyone who wants it.
- **Loading** (`resolveOnLoad()`): the saved cells are kept, except a widget that overlaps one placed before it
  (older id first), which goes to the first free cell (`firstFreeCell()`, row by row, left to right). Shown
  only; saved the next time a designer saves.
- **Sizes** (`clampItem()`, `SIZE_LIMITS`): tile and KPI at least 2 x 2, list 3 x 4, chart 4 x 4; never wider
  than the grid.
- **Another kind** (1.1.9, server side, `dashboard.widget.write()` -> `_size_for_kind()`, `_apply_cells()`): a
  widget whose kind changes, without the same write giving it a cell, keeps its place and gets the new kind's
  default size if it still had the old kind's default (tile 3 x 3, KPI 3 x 4, list and chart 6 x 7), or else
  keeps its size, grown to the new kind's minimum (`MIN_SIZES`, the same as `SIZE_LIMITS`). It moves left
  only if it would run off the grid. What it then covers is pushed down (`compact()`) and the layout revision
  moves on; the dashboard reloads its layout after an edit that changed the kind.

The server applies the same overlap-only rule as a safety net on save (`compact()` in `dashboard_board.py`):
a layout without overlaps is stored exactly as sent, gaps included.

## While dragging

The card under the pointer follows it with a CSS transform (no layout work); a dashed placeholder shows the
snapped landing cell; other cards change cell only when the snapped cell changes, and glide there (150 ms, a
FLIP animation; none with reduced motion). Near the top or bottom edge the page scrolls and the drag goes on;
positions are taken relative to the grid, so scrolling never shifts the layout. Arranging needs the 12-column
grid (992 px and up); below that the dashboard shows one column ordered by (y, x) and the saved layout is not
touched.

## Keys

Arrow keys move the focused widget one cell; Shift+arrows resize it (same push rule). Ctrl+Z / Ctrl+Y (or
Ctrl+Shift+Z) undo and redo, up to 50 steps; Discard returns to exactly the layout from before Arrange.
