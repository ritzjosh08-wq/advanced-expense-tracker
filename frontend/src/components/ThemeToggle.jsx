import { Monitor, Moon, Sun } from 'lucide-react'
import { useEffect, useState } from 'react'

const OPTIONS = [
  { id: 'light', label: 'Light', Icon: Sun },
  { id: 'dark', label: 'Dark', Icon: Moon },
  { id: 'system', label: 'System', Icon: Monitor },
]
const lightQuery = () => window.matchMedia('(prefers-color-scheme: light)')

function savedChoice() {
  try {
    const choice = localStorage.getItem('theme')
    return OPTIONS.some((o) => o.id === choice) ? choice : 'system'
  } catch {
    return 'system'
  }
}

// Sets the .dark / .light class on <html> (index.html does the same before first paint).
function apply(choice) {
  const dark = choice === 'dark' || (choice === 'system' && !lightQuery().matches)
  document.documentElement.classList.toggle('dark', dark)
  document.documentElement.classList.toggle('light', !dark)
}

// Light / Dark / System, remembered on this device. System follows the device setting live.
export default function ThemeToggle({ className = '' }) {
  const [choice, setChoice] = useState(savedChoice)

  useEffect(() => {
    apply(choice)
    if (choice !== 'system') return
    const query = lightQuery()
    const follow = () => apply('system')
    query.addEventListener('change', follow)
    return () => query.removeEventListener('change', follow)
  }, [choice])

  function choose(id) {
    try {
      localStorage.setItem('theme', id)
    } catch {
      // Private mode: the choice lasts for this visit only.
    }
    setChoice(id)
  }

  return (
    <div
      role="radiogroup"
      aria-label="Theme"
      className={`flex rounded-lg border border-line-strong p-0.5 ${className}`}
    >
      {OPTIONS.map(({ id, label, Icon }) => (
        <button
          key={id}
          type="button"
          role="radio"
          aria-checked={choice === id}
          aria-label={label}
          title={label}
          onClick={() => choose(id)}
          className={`flex h-7 w-7 items-center justify-center rounded-md transition-colors ${
            choice === id ? 'bg-accent text-accent-ink' : 'text-fg-subtle hover:text-fg'
          }`}
        >
          <Icon size={15} strokeWidth={1.75} aria-hidden="true" />
        </button>
      ))}
    </div>
  )
}
