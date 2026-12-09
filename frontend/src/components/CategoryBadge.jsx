import { categoryGlyph, categoryTheme } from '../config/categories'
import { useCategoryIcons } from '../hooks/useCategoryIcons'

const SIZES = {
  xs: { box: 'h-6 w-6 rounded-md', icon: 13, emoji: 'text-[14px]' },
  sm: { box: 'h-7 w-7 rounded-lg', icon: 15, emoji: 'text-base' },
  md: { box: 'h-9 w-9 rounded-xl', icon: 18, emoji: 'text-xl' },
  lg: { box: 'h-11 w-11 rounded-xl', icon: 22, emoji: 'text-2xl' },
}

// The category's emoji (or the user's own emoji/icon) on a tile tinted with its colour.
// `color` overrides the category's own colour, e.g. to match a chart. Emoji sit on a light
// tile in both themes (--emoji-tile), so dark emoji such as 🐾 stay visible at night.
export function CategoryIcon({ name, size = 'sm', color, className = '' }) {
  const customFor = useCategoryIcons()
  const { Icon, emoji } = categoryGlyph(name, customFor(name))
  const tint = color ?? categoryTheme(name).color
  const s = SIZES[size]
  return (
    <span
      aria-hidden="true"
      className={`category-wiggle inline-flex shrink-0 items-center justify-center ${s.box} ${className}`}
      style={
        Icon
          ? { backgroundColor: `color-mix(in srgb, ${tint} 18%, transparent)`, color: tint }
          : {
              backgroundColor: `color-mix(in srgb, ${tint} 22%, var(--emoji-tile))`,
              boxShadow: `inset 0 0 0 1px color-mix(in srgb, ${tint} 45%, transparent)`,
            }
      }
    >
      {Icon ? <Icon size={s.icon} strokeWidth={2} /> : <span className={`leading-none ${s.emoji}`}>{emoji}</span>}
    </span>
  )
}

// Icon and name together; the name is ordinary text, so colour never carries meaning alone.
export default function CategoryBadge({ name, size = 'xs', color, className = '', textClassName = 'text-fg-muted' }) {
  return (
    <span className={`category-hover inline-flex min-w-0 items-center gap-1.5 ${className}`}>
      <CategoryIcon name={name} size={size} color={color} />
      <span className={`truncate ${textClassName}`}>{name}</span>
    </span>
  )
}
