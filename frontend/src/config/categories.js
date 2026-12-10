import {
  Apple, BookOpen, Briefcase, Bus, Car, Clapperboard, Coffee, Dumbbell, Gamepad2, Gift,
  GraduationCap, HeartPulse, House, Landmark, Lightbulb, PawPrint, Pill, Pizza, Plane, Puzzle, Receipt, Repeat,
  Shield, Shirt, ShoppingBag, ShoppingCart, Smartphone, Sparkles, Utensils, Wifi, Wine, Wrench,
} from 'lucide-react'

// Every category's look, in one place: its own lucide line icon (shown on a tile tinted with
// its colour) and an accent colour. Emoji appear only when a user picks one themselves.
// Names match case-insensitively, through SYNONYMS too; anything else gets FALLBACK.
// Colours are the validated chart series (index.css), so a category has the same colour
// in badges and charts (see utils/colors.js for how clashes are avoided).
export const CATEGORIES = {
  Groceries: { icon: Apple, color: 'var(--series-3)' },
  Food: { icon: Utensils, color: 'var(--series-1)' },
  Coffee: { icon: Coffee, color: 'var(--series-1)' },
  Rent: { icon: House, color: 'var(--series-4)' },
  Bills: { icon: Lightbulb, color: 'var(--series-5)' },
  Phone: { icon: Smartphone, color: 'var(--series-5)' },
  Transport: { icon: Car, color: 'var(--series-2)' },
  Travel: { icon: Plane, color: 'var(--series-6)' },
  Shopping: { icon: ShoppingBag, color: 'var(--series-7)' },
  Gym: { icon: Dumbbell, color: 'var(--series-2)' },
  Health: { icon: Pill, color: 'var(--series-3)' },
  Entertainment: { icon: Clapperboard, color: 'var(--series-8)' },
  Subscriptions: { icon: Repeat, color: 'var(--series-8)' },
  Education: { icon: GraduationCap, color: 'var(--series-6)' },
  Gifts: { icon: Gift, color: 'var(--series-7)' },
  Pets: { icon: PawPrint, color: 'var(--series-4)' },
  Insurance: { icon: Shield, color: 'var(--series-5)' },
  Loans: { icon: Landmark, color: 'var(--series-6)' },
  Other: { icon: Puzzle, color: 'var(--series-other)' },
}

export const FALLBACK = { icon: Sparkles, color: 'var(--series-other)' }

// Other names people use for the same thing (lower case, singular).
const SYNONYMS = {
  Groceries: ['grocery', 'supermarket', 'fruit', 'vegetables', 'veg', 'tesco', 'sainsbury', "sainsbury's",
    'asda', 'aldi', 'lidl', 'morrisons', 'waitrose', 'co-op', 'coop', 'ocado'],
  Food: ['dining', 'restaurant', 'eating out', 'takeaway', 'take away', 'meal', 'lunch', 'dinner',
    'breakfast', 'fast food', 'deliveroo', 'just eat', 'uber eats'],
  Coffee: ['cafe', 'café', 'coffee shop', 'starbucks', 'costa', 'pret'],
  Rent: ['housing', 'home', 'accommodation'],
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
  Insurance: ['insurance', 'car insurance', 'home insurance', 'life insurance', 'health insurance'],
  Loans: ['loan', 'mortgage', 'student loan', 'emi', 'credit card', 'debt', 'repayment', 'finance'],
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
  house: House, landmark: Landmark, shield: Shield, lightbulb: Lightbulb, wifi: Wifi, smartphone: Smartphone, bus: Bus, car: Car,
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
  // A clean line icon by default: each category has its own distinct icon and colour
  // (Groceries = apple, Shopping = bag, Gym = dumbbell, Health = pill...).
  return { Icon: categoryTheme(name).icon }
}

// A plain-text marker for places that can't show components (<option> labels, alerts):
// only the user's own emoji, if they picked one; otherwise nothing, for a clean look.
export function categoryEmoji(name, custom) {
  if (custom && !custom.startsWith('lucide:')) return custom
  return ''
}
