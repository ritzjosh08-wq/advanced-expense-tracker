// Themes for the "results reveal" shown after a statement is imported.
// Each category gets an icon and a short line; the colour comes from the chart palette
// (utils/colors.js), so a category looks the same here as in the charts.
// Add a category by adding a key; anything not listed uses DEFAULT_THEME.

export const CATEGORY_THEMES = {
  Food: { icon: '🛒', line: 'Groceries and meals' },
  Rent: { icon: '🏠', line: 'A roof over your head' },
  Bills: { icon: '💡', line: 'Keeping the lights on' },
  Transport: { icon: '🚇', line: 'Getting around town' },
  Travel: { icon: '✈️', line: 'Trips further afield' },
  Entertainment: { icon: '🎬', line: 'Time off, well spent' },
  Shopping: { icon: '🛍️', line: 'Things you picked up' },
  Health: { icon: '🩺', line: 'Looking after yourself' },
  Education: { icon: '📚', line: 'Learning something new' },
  Subscriptions: { icon: '🔁', line: 'Every month, like clockwork' },
  Coffee: { icon: '☕', line: 'Small cups, adding up' },
  Gifts: { icon: '🎁', line: 'For the people you like' },
  Other: { icon: '🧩', line: 'Everything else' },
}

export const DEFAULT_THEME = { icon: '🧾', line: 'A new category' }

export function themeFor(category) {
  return CATEGORY_THEMES[category] ?? DEFAULT_THEME
}

// Timing of the reveal, in seconds.
export const REVEAL_TIMING = {
  countUp: 1.2, // the total counting up from zero
  firstCard: 0.5, // when the first category card appears
  betweenCards: 0.18, // gap between cards
  confettiAfterLastCard: 0.35,
}

// Show at most this many category cards; the rest are folded into one "and N more" card.
export const MAX_CARDS = 8
