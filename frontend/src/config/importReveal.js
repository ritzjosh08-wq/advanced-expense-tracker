// Settings for the summary shown after a statement is imported. Each category's icon and
// colour come from config/categories.js.

// Timing of the summary, in seconds (none of it runs with reduced motion).
export const REVEAL_TIMING = {
  countUp: 1.0, // the total counting up from zero
  firstCard: 0.3, // when the first category card appears
  betweenCards: 0.06, // gap between cards
}

// Show at most this many category cards; the rest are folded into one "N more" card.
export const MAX_CARDS = 8
