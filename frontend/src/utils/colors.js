// Categorical chart palette: CSS variables set per theme in index.css (validated for
// colour-blind separation on the card colour). Colours follow the category, not its rank
// in the current view: the map is built from all-time totals so filtering never repaints.
export const SERIES_COLORS = Array.from({ length: 8 }, (_, i) => `var(--series-${i + 1})`)
export const OTHER_COLOR = 'var(--series-other)' // neutral for the folded "Other" group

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
