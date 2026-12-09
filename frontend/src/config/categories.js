import {
  Apple, BookOpen, Briefcase, Bus, Car, Clapperboard, Coffee, Dumbbell, Gamepad2, Gift,
  GraduationCap, HeartPulse, House, Lightbulb, PawPrint, Pill, Pizza, Plane, Puzzle, Receipt, Repeat,
  Shirt, ShoppingBag, ShoppingCart, Smartphone, Sparkles, Utensils, Wifi, Wine, Wrench,
} from 'lucide-react'

// Every category's look, in one place: an emoji shown by default (the first of `emoji`;
// the rest appear in the import reveal), a lucide icon for places that want a line icon,
// an accent colour and a short line for the import reveal.
// Names match case-insensitively, through SYNONYMS too; anything else gets FALLBACK.
// Colours are the validated chart series (index.css), so a category has the same colour
// in badges and charts (see utils/colors.js for how clashes are avoided).
export const CATEGORIES = {
  Groceries: { icon: Apple, color: 'var(--series-3)', emoji: ['🍎', '🍌', '🥦'], line: 'Fruit, veg and the weekly shop' },
  Food: { icon: Utensils, color: 'var(--series-1)', emoji: ['🍔', '🍕', '🍜'], line: 'Meals out and takeaways' },
  Coffee: { icon: Coffee, color: 'var(--series-1)', emoji: ['☕', '🥐', '🧁'], line: 'Small cups, adding up' },
  Rent: { icon: House, color: 'var(--series-4)', emoji: ['🏠', '🔑', '🛋️'], line: 'A roof over your head' },
  Bills: { icon: Lightbulb, color: 'var(--series-5)', emoji: ['💡', '🔌', '🧾'], line: 'Keeping the lights on' },
  Phone: { icon: Smartphone, color: 'var(--series-5)', emoji: ['📱', '📶', '🌐'], line: 'Staying connected' },
  Transport: { icon: Car, color: 'var(--series-2)', emoji: ['🚗', '🚌', '⛽'], line: 'Getting around town' },
  Travel: { icon: Plane, color: 'var(--series-6)', emoji: ['✈️', '🧳', '🗺️'], line: 'Trips further afield' },
  Shopping: { icon: ShoppingBag, color: 'var(--series-7)', emoji: ['🛍️', '👗', '👟'], line: 'Clothes, shoes and treats' },
  Gym: { icon: Dumbbell, color: 'var(--series-2)', emoji: ['🏋️', '💪', '🥇'], line: 'Lifting, running, getting stronger' },
  Health: { icon: Pill, color: 'var(--series-3)', emoji: ['💊', '🩺', '❤️'], line: 'Looking after yourself' },
  Entertainment: { icon: Clapperboard, color: 'var(--series-8)', emoji: ['🎬', '🎮', '🎟️'], line: 'Time off, well spent' },
  Subscriptions: { icon: Repeat, color: 'var(--series-8)', emoji: ['📺', '🎧', '🔁'], line: 'Every month, like clockwork' },
  Education: { icon: GraduationCap, color: 'var(--series-6)', emoji: ['📚', '🎓', '✏️'], line: 'Learning something new' },
  Gifts: { icon: Gift, color: 'var(--series-7)', emoji: ['🎁', '💐', '🎉'], line: 'For the people you like' },
  Pets: { icon: PawPrint, color: 'var(--series-4)', emoji: ['🐾', '🐶', '🐱'], line: 'Treats for the furry ones' },
  Other: { icon: Puzzle, color: 'var(--series-other)', emoji: ['🧩', '📦', '🔖'], line: 'Everything else' },
}

export const FALLBACK = { icon: Sparkles, color: 'var(--series-other)', emoji: ['✨'], line: 'A new category' }

// Other names people use for the same thing (lower case, singular).
const SYNONYMS = {
  Groceries: ['grocery', 'supermarket', 'fruit', 'vegetables', 'veg', 'tesco', 'sainsbury', "sainsbury's",
    'asda', 'aldi', 'lidl', 'morrisons', 'waitrose', 'co-op', 'coop', 'ocado'],
  Food: ['dining', 'restaurant', 'eating out', 'takeaway', 'take away', 'meal', 'lunch', 'dinner',
    'breakfast', 'fast food', 'deliveroo', 'just eat', 'uber eats'],
  Coffee: ['cafe', 'café', 'coffee shop', 'starbucks', 'costa', 'pret'],
  Rent: ['housing', 'home', 'mortgage', 'accommodation'],
  Bills: ['bill', 'utility', 'utilities', 'electricity', 'gas', 'water', 'council tax', 'energy'],
  Phone: ['mobile', 'phone bill', 'internet', 'broadband', 'wifi', 'sim'],
  Transport: ['transportation', 'commute', 'taxi', 'uber', 'fuel', 'petrol', 'diesel', 'car', 'parking',
    'bus', 'train', 'tube', 'metro', 'tram'],
  Travel: ['flight', 'flights', 'hotel', 'holiday', 'vacation', 'trip', 'airbnb'],
  Shopping: ['clothes', 'clothing', 'fashion', 'shoes', 'retail', 'amazon', 'primark', 'online shopping'],
  Gym: ['fitness', 'workout', 'sport', 'sports', 'exercise', 'gym membership', 'puregym', 'the gym group',
    'protein', 'supplements', 'running', 'yoga', 'swimming'],
  Health: ['healthcare', 'medical', 'medicine', 'pharmacy', 'chemist', 'doctor', 'dentist', 'gp',
    'hospital', 'wellbeing'],
  Entertainment: ['fun', 'leisure', 'movie', 'movies', 'cinema', 'game', 'gaming', 'music', 'going out',
    'concert', 'party'],
  Subscriptions: ['subscription', 'streaming', 'membership', 'netflix', 'spotify', 'prime', 'disney+'],
  Education: ['school', 'tuition', 'course', 'book', 'university', 'learning', 'stationery'],
  Gifts: ['gift', 'present', 'donation', 'charity', 'birthday'],
  Pets: ['pet', 'dog', 'cat', 'vet', 'pet food'],
  Other: ['misc', 'miscellaneous', 'uncategorised', 'uncategorized', 'general'],
}

const LOOKUP = new Map()
for (const [key, names] of Object.entries(SYNONYMS)) {
  for (const name of [key.toLowerCase(), ...names]) LOOKUP.set(name, key)
}

// The canonical key for a category name ("tesco" -> "Groceries"), or null if unknown.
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
  apple: Apple, 'shopping-cart': ShoppingCart, utensils: Utensils, pizza: Pizza, coffee: Coffee, wine: Wine,
  house: House, lightbulb: Lightbulb, wifi: Wifi, smartphone: Smartphone, bus: Bus, car: Car,
  plane: Plane, clapperboard: Clapperboard, 'gamepad-2': Gamepad2, 'shopping-bag': ShoppingBag,
  shirt: Shirt, 'heart-pulse': HeartPulse, pill: Pill, dumbbell: Dumbbell, 'graduation-cap': GraduationCap,
  'book-open': BookOpen, repeat: Repeat, gift: Gift, 'paw-print': PawPrint, briefcase: Briefcase,
  wrench: Wrench, receipt: Receipt, puzzle: Puzzle, sparkles: Sparkles,
}

export const EMOJI_CHOICES = [
  '🍎', '🥦', '🛒', '🍔', '🍜', '🍕', '☕', '🍷', '🏠', '💡', '📱', '🚇', '🚗', '⛽', '✈️', '🎬',
  '🎮', '🛍️', '👗', '👟', '💊', '🏋️', '💪', '🧘', '⚽', '📚', '🎓', '📺', '🎁', '🐾', '👶', '💼',
  '🛠️', '🌱', '💈', '🎵', '🧾', '🧩', '✨',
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
  // A recognisable character (🏋️, 🍎, 🛍️...) by default: friendlier than line icons, and
  // categories that sound alike (Groceries vs Shopping) still look clearly different.
  return { emoji: categoryTheme(name).emoji[0] }
}

// A plain-text marker for places that can't show components (<option> labels, alerts).
export function categoryEmoji(name, custom) {
  if (custom && !custom.startsWith('lucide:')) return custom
  return categoryTheme(name).emoji[0]
}
