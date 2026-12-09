// Settings for the "results reveal" shown after a statement is imported. Each category's
// icon, colour, emoji and line come from config/categories.js.

// Timing of the reveal, in seconds.
export const REVEAL_TIMING = {
  countUp: 1.2, // the total counting up from zero
  firstCard: 0.5, // when the first category card appears
  betweenCards: 0.18, // gap between cards
  confettiAfterLastCard: 0.35,
}

// Show at most this many category cards; the rest are folded into one "and N more" card.
export const MAX_CARDS = 8
