import { categoryTheme } from '../config/categories'

// Categorical chart palette: CSS variables set per theme in index.css (validated for
// colour-blind separation on the card colour). Colours follow the category, not its rank
// in the current view: the map is built from all-time totals so filtering never repaints.
// Each known category keeps its own colour (config/categories.js) so charts match its
// badge; when two categories share a colour, the smaller takes a free one.
export const SERIES_COLORS = Array.from({ length: 8 }, (_, i) => `var(--series-${i + 1})`)
export const OTHER_COLOR = 'var(--series-other)' // neutral for the folded "Other" group

export function buildCategoryColors(allTimeTotals) {
  const colors = {}
  const top = allTimeTotals
    .filter((row) => row.category !== 'Other') // "Other" always stays neutral
    .slice(0, SERIES_COLORS.length)
    .map((row) => row.category)
  const taken = new Set()
  const waiting = []
  for (const category of top) {
    const own = categoryTheme(category).color
    if (SERIES_COLORS.includes(own) && !taken.has(own)) {
      colors[category] = own
      taken.add(own)
    } else {
      waiting.push(category)
    }
  }
  const free = SERIES_COLORS.filter((c) => !taken.has(c))
  waiting.forEach((category, index) => {
    colors[category] = free[index]
  })
  return colors
}

export function colorFor(colors, category) {
  return colors[category] ?? OTHER_COLOR
}
