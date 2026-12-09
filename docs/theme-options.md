# Theme options

Three palettes were compared on a temporary `/theme-preview` page (summary cards, a table,
the category chart, buttons and badges, each in dark and light). **Cognac Ledger** was
applied; it is the one in `frontend/src/index.css`. To switch, replace the matching
variables in the `:root, .dark` and `.light` blocks with one of the sets below. The chart
series (`--series-*`), lines, grid and shadows are shared by all three.

Every text token (fg, fg-muted, fg-subtle, accent, positive, negative, warning) passes WCAG
AA (≥ 4.5:1) on canvas, surface and surface-2, and accent-ink passes on accent and
accent-strong, in both modes.

| Token | Cognac Ledger dark | light | Smoked Amber dark | light | Bronze & Verdigris dark | light |
|---|---|---|---|---|---|---|
| canvas | #17120f | #efe5d6 | #141210 | #f1e9dd | #16130f | #ece3d4 |
| surface | #221a15 | #faf5ec | #1f1b18 | #fbf7f1 | #211c17 | #f8f2e8 |
| surface-2 | #2e231c | #e9dccb | #2a2521 | #eadfd0 | #2c261f | #e5d9c7 |
| surface-3 | #3b2d24 | #dccab4 | #36302a | #ddcfbc | #39312a | #d7c8b2 |
| fg | #f1e6d8 | #2b1d14 | #eee6dc | #261c15 | #ece3d6 | #2a1f16 |
| fg-muted | #cdb9a4 | #5b4535 | #c6b9aa | #574638 | #c5b7a5 | #594636 |
| fg-subtle | #a8927f | #6b5444 | #a39584 | #685545 | #a29380 | #685444 |
| accent | #d08a4a | #8c4c1b | #e0a43a | #8a5a0a | #5fae9c | #1a6556 |
| accent-strong | #e0a165 | #743e15 | #ecb95c | #704805 | #7cc2b1 | #135246 |
| accent-ink | #1a0f07 | #fff8ef | #1b1206 | #fffaf2 | #0d1a17 | #f4fbf8 |
| positive | #8fb889 | #3a6b35 | #91b58a | #3b6936 | #93b48a | #3b6936 |
| negative | #e08b7c | #a63c2c | #de8a7b | #a3412f | #de8a7b | #9c3b2a |
| warning | #d8ae5c | #7d5a0c | #d6b062 | #7a560b | #d6ae5f | #7a560b |

- **Cognac Ledger**: ink-brown black and espresso surfaces, a cognac accent; parchment and
  dark roast by day. Warmest and most "leather-bound ledger"; chosen.
- **Smoked Amber**: a cooler smoky graphite with a honey-amber accent; latte by day. The
  highest button contrast, but the amber reads closer to a warning colour.
- **Bronze & Verdigris**: bronze-brown surfaces with a patina-green accent. Distinctive, but
  the green accent competes with the positive (sage) colour.

The theme is chosen with the Light / Dark / System control in the header (System by
default), saved in `localStorage` under `theme`, and applied as a `.dark` or `.light` class
on `<html>` by an inline script in `index.html` before the first paint, so there is no flash.
