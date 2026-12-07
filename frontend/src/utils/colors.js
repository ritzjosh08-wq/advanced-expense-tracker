// Categorical palette for charts (validated for colour-vision deficiency and
// contrast on the dark panel colour #0f1729). Colours follow the category, not its rank in the current view:
// the map is built from all-time totals so filtering never repaints a slice.
export const SERIES_COLORS = [
  '#338ced', // blue
  '#e76624', // orange
  '#00a888', // aqua
  '#d28e05', // yellow
  '#e24d8b', // magenta
  '#0aac23', // green
  '#9887ef', // violet
]
export const OTHER_COLOR = '#7c879e' // neutral slate for the folded "Other" group

export function buildCategoryColors(allTimeTotals) {
  const colors = {}
  allTimeTotals
    .filter((row) => row.category !== 'Other') // "Other" always stays neutral
    .slice(0, SERIES_COLORS.length)
    .forEach((row, index) => {
      colors[row.category] = SERIES_COLORS[index]
    })
  return colors
}

export function colorFor(colors, category) {
  return colors[category] ?? OTHER_COLOR
}
