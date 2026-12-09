import { useEffect, useId, useRef, useState } from 'react'
import { EMOJI_CHOICES, ICON_CHOICES } from '../config/categories'
import { useCategoryIcons, useSetCategoryIcon } from '../hooks/useCategoryIcons'
import { CategoryIcon } from './CategoryBadge'

// A category's icon as a button: click to pick another icon or emoji (saved for this user).
export default function CategoryIconPicker({ name, size = 'sm', color }) {
  const [open, setOpen] = useState(false)
  const customFor = useCategoryIcons()
  const save = useSetCategoryIcon()
  const ref = useRef(null)
  const panelId = useId()
  const current = customFor(name)

  useEffect(() => {
    if (!open) return
    const close = (event) => {
      if (event.type === 'keydown' ? event.key === 'Escape' : !ref.current?.contains(event.target)) setOpen(false)
    }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('pointerdown', close)
      document.removeEventListener('keydown', close)
    }
  }, [open])

  function pick(icon) {
    save.mutate({ name, icon })
    setOpen(false)
  }

  const choice = (value, content, label) => (
    <button
      key={value}
      type="button"
      onClick={() => pick(value)}
      aria-label={label}
      aria-pressed={current === value}
      className={`flex h-8 w-8 items-center justify-center rounded-lg hover:bg-surface-3 ${
        current === value ? 'bg-surface-3 ring-1 ring-accent' : ''
      }`}
    >
      {content}
    </button>
  )

  return (
    <span ref={ref} className="category-hover relative inline-flex">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={`Change the icon for ${name}`}
        title="Change icon"
        className="rounded-lg"
      >
        <CategoryIcon name={name} size={size} color={color} />
      </button>
      {open && (
        <div
          id={panelId}
          role="dialog"
          aria-label={`Icon for ${name}`}
          className="absolute top-full left-0 z-40 mt-2 w-72 rounded-xl border border-line-strong bg-surface-2 p-3 shadow-xl shadow-black/30"
        >
          <p className="text-xs text-fg-subtle">Icons</p>
          <div className="mt-1 grid grid-cols-8 gap-0.5 text-fg-muted">
            {Object.entries(ICON_CHOICES).map(([id, Icon]) =>
              choice(`lucide:${id}`, <Icon size={16} strokeWidth={2} aria-hidden="true" />, id.replace(/-/g, ' ')),
            )}
          </div>
          <p className="mt-3 text-xs text-fg-subtle">Emoji</p>
          <div className="mt-1 grid grid-cols-8 gap-0.5">
            {EMOJI_CHOICES.map((e) => choice(e, <span className="text-base leading-none">{e}</span>, e))}
          </div>
          <div className="mt-3 flex justify-end">
            <button
              type="button"
              onClick={() => pick(null)}
              disabled={!current}
              className="rounded-md px-2 py-1 text-xs text-fg-muted hover:bg-surface-3 hover:text-fg disabled:opacity-40"
            >
              Use default
            </button>
          </div>
        </div>
      )}
    </span>
  )
}
