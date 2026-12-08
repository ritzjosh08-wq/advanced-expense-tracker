import { useEffect, useId, useState } from 'react'

// Autocomplete for stocks and ETFs: arrow keys move, Enter picks, Escape closes.
export default function SymbolSearch({ onSearch, onPick, placeholder = 'Search stocks and ETFs' }) {
  const listId = useId()
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const [error, setError] = useState('')

  useEffect(() => {
    const q = query.trim()
    if (!q) return
    let cancelled = false
    const timer = window.setTimeout(() => {
      onSearch(q)
        .then((found) => {
          if (cancelled) return
          setResults(found)
          setError('')
          setActive(-1)
          setOpen(true)
        })
        .catch((err) => !cancelled && setError(err.message))
    }, 300)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [query, onSearch])

  function pick(result) {
    onPick(result)
    setQuery('')
    setResults([])
    setOpen(false)
  }

  function onKeyDown(event) {
    if (!open || results.length === 0) return
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActive((i) => (i + 1) % results.length)
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActive((i) => (i <= 0 ? results.length - 1 : i - 1))
    } else if (event.key === 'Enter' && active >= 0) {
      event.preventDefault()
      pick(results[active])
    } else if (event.key === 'Escape') {
      setOpen(false)
    }
  }

  const showList = open && query.trim() !== ''

  return (
    <div className="relative">
      <label className="sr-only" htmlFor={`${listId}-input`}>
        Search
      </label>
      <input
        id={`${listId}-input`}
        type="search"
        role="combobox"
        aria-expanded={showList}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
        autoComplete="off"
        value={query}
        placeholder={placeholder}
        onChange={(event) => {
          setQuery(event.target.value)
          if (!event.target.value.trim()) setOpen(false)
        }}
        onFocus={() => results.length && setOpen(true)}
        onBlur={() => window.setTimeout(() => setOpen(false), 120)}
        onKeyDown={onKeyDown}
        className="field"
      />
      {error && <p className="mt-1 text-xs text-negative">{error}</p>}
      {showList && (
        <ul
          id={listId}
          role="listbox"
          className="absolute z-20 mt-1 max-h-80 w-full overflow-auto rounded-lg border border-line-strong bg-surface-2 py-1 shadow-xl shadow-black/40"
        >
          {results.length === 0 && <li className="px-3 py-2 text-sm text-fg-subtle">No matches</li>}
          {results.map((result, index) => (
            <li
              key={result.symbol}
              id={`${listId}-${index}`}
              role="option"
              aria-selected={index === active}
              onMouseDown={(event) => {
                event.preventDefault()
                pick(result)
              }}
              onMouseEnter={() => setActive(index)}
              className={`flex cursor-pointer items-baseline gap-3 px-3 py-2 text-sm ${
                index === active ? 'bg-surface-3' : ''
              }`}
            >
              <span className="w-24 shrink-0 font-medium text-fg">{result.symbol}</span>
              <span className="flex-1 truncate text-fg-muted">{result.name}</span>
              <span className="shrink-0 text-xs text-fg-subtle">{result.exchange}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
