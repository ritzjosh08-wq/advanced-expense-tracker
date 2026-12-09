import {
  BookOpen, Briefcase, Bus, Car, Clapperboard, Coffee, Dumbbell, Gamepad2, Gift, GraduationCap,
  HeartPulse, House, Lightbulb, PawPrint, Pizza, Plane, Puzzle, Receipt, Repeat, Shirt, ShoppingBag,
  ShoppingCart, Smartphone, Sparkles, Utensils, Wifi, Wine, Wrench,
} from 'lucide-react'

// Every category's look, in one place: a lucide icon, an accent colour, a few emoji (the
// import reveal and the icon picker use them) and a short line for the import reveal.
// Names match case-insensitively, through SYNONYMS too; anything else gets FALLBACK.
// Colours are the validated chart series (index.css), so a category has the same colour
// in badges and charts (see utils/colors.js for how clashes are avoided).
export const CATEGORIES = {
  Food: { icon: ShoppingCart, color: 'var(--series-1)', emoji: ['🛒', '🥗', '🍝'], line: 'Groceries and meals' },
  Rent: { icon: House, color: 'var(--series-4)', emoji: ['🏠', '🔑', '🛋️'], line: 'A roof over your head' },
  Bills: { icon: Lightbulb, color: 'var(--series-5)', emoji: ['💡', '🔌', '📄'], line: 'Keeping the lights on' },
  Transport: { icon: Bus, color: 'var(--series-2)', emoji: ['🚇', '🚌', '🚲'], line: 'Getting around town' },
  Travel: { icon: Plane, color: 'var(--series-6)', emoji: ['✈️', '🧳', '🗺️'], line: 'Trips further afield' },
  Entertainment: { icon: Clapperboard, color: 'var(--series-8)', emoji: ['🎬', '🎟️', '🎮'], line: 'Time off, well spent' },
  Shopping: { icon: ShoppingBag, color: 'var(--series-7)', emoji: ['🛍️', '👟', '🎀'], line: 'Things you picked up' },
  Health: { icon: HeartPulse, color: 'var(--series-3)', emoji: ['🩺', '💊', '🏃'], line: 'Looking after yourself' },
  Education: { icon: GraduationCap, color: 'var(--series-2)', emoji: ['📚', '🎓', '✏️'], line: 'Learning something new' },
  Subscriptions: { icon: Repeat, color: 'var(--series-8)', emoji: ['🔁', '📺', '🎧'], line: 'Every month, like clockwork' },
  Coffee: { icon: Coffee, color: 'var(--series-1)', emoji: ['☕', '🥐', '🧁'], line: 'Small cups, adding up' },
  Gifts: { icon: Gift, color: 'var(--series-7)', emoji: ['🎁', '💐', '🎉'], line: 'For the people you like' },
  Other: { icon: Puzzle, color: 'var(--series-other)', emoji: ['🧩', '📦', '🔖'], line: 'Everything else' },
}

export const FALLBACK = { icon: Sparkles, color: 'var(--series-other)', emoji: ['✨'], line: 'A new category' }

// Other names people use for the same thing (lower case, singular).
const SYNONYMS = {
  Food: ['grocery', 'groceries', 'supermarket', 'dining', 'restaurant', 'eating out', 'takeaway', 'meal', 'lunch', 'dinner'],
  Rent: ['housing', 'home', 'mortgage', 'accommodation'],
  Bills: ['utility', 'utilities', 'electricity', 'gas', 'water', 'phone', 'internet', 'broadband', 'council tax'],
  Transport: ['transportation', 'commute', 'taxi', 'uber', 'fuel', 'petrol', 'car', 'parking', 'bus', 'train'],
  Travel: ['flight', 'hotel', 'holiday', 'vacation', 'trip'],
  Entertainment: ['fun', 'leisure', 'movie', 'cinema', 'game', 'gaming', 'music', 'going out'],
  Shopping: ['clothes', 'clothing', 'fashion', 'retail', 'amazon'],
  Health: ['healthcare', 'medical', 'pharmacy', 'doctor', 'dentist', 'fitness', 'gym', 'wellbeing'],
  Education: ['school', 'tuition', 'course', 'book', 'university', 'learning'],
  Subscriptions: ['subscription', 'streaming', 'membership'],
  Coffee: ['cafe', 'café', 'coffee shop'],
  Gifts: ['gift', 'present', 'donation', 'charity'],
  Other: ['misc', 'miscellaneous', 'uncategorised', 'uncategorized', 'general'],
}

const LOOKUP = new Map()
for (const [key, names] of Object.entries(SYNONYMS)) {
  for (const name of [key.toLowerCase(), ...names]) LOOKUP.set(name, key)
}

// The canonical key for a category name ("groceries" -> "Food"), or null if unknown.
export function canonicalCategory(name) {
  const clean = String(name ?? '').trim().toLowerCase()
  if (!clean) return null
  if (clean.startsWith('other')) return 'Other' // "Other (3 categories)" in charts
  return LOOKUP.get(clean) ?? LOOKUP.get(clean.replace(/s$/, '')) ?? null
}

export function categoryTheme(name) {
  return CATEGORIES[canonicalCategory(name)] ?? FALLBACK
}

// Icons offered in the picker for a user's own choice, stored as "lucide:<name>".
export const ICON_CHOICES = {
  'shopping-cart': ShoppingCart, utensils: Utensils, pizza: Pizza, coffee: Coffee, wine: Wine,
  house: House, lightbulb: Lightbulb, wifi: Wifi, smartphone: Smartphone, bus: Bus, car: Car,
  plane: Plane, clapperboard: Clapperboard, 'gamepad-2': Gamepad2, 'shopping-bag': ShoppingBag,
  shirt: Shirt, 'heart-pulse': HeartPulse, dumbbell: Dumbbell, 'graduation-cap': GraduationCap,
  'book-open': BookOpen, repeat: Repeat, gift: Gift, 'paw-print': PawPrint, briefcase: Briefcase,
  wrench: Wrench, receipt: Receipt, puzzle: Puzzle, sparkles: Sparkles,
}

export const EMOJI_CHOICES = [
  '🛒', '🍜', '🍕', '☕', '🍷', '🏠', '💡', '📱', '🚇', '🚗', '✈️', '🎬', '🎮', '🛍️', '👕', '💊',
  '🏋️', '📚', '🎓', '🔁', '🎁', '🐶', '👶', '💼', '🛠️', '🌱', '💈', '🎵', '⚽', '🧾', '🧩', '✨',
]

// What to draw for a category: the user's own pick if any, else the default.
// Returns { Icon } for a lucide icon or { emoji } for an emoji.
export function categoryGlyph(name, custom) {
  if (custom?.startsWith('lucide:')) {
    const Icon = ICON_CHOICES[custom.slice(7)]
    if (Icon) return { Icon }
  } else if (custom) {
    return { emoji: custom }
  }
  return { Icon: categoryTheme(name).icon }
}

// A plain-text marker for places that can't show components (<option> labels, alerts).
export function categoryEmoji(name, custom) {
  if (custom && !custom.startsWith('lucide:')) return custom
  return categoryTheme(name).emoji[0]
}
