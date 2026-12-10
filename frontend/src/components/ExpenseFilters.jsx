import { categoryEmoji } from '../config/categories'
import { useCategoryIcons } from '../hooks/useCategoryIcons'
const inputClass =
  'mt-1 w-full rounded-lg border border-line-strong px-3 py-2 focus:border-accent focus:outline-none'

export default function ExpenseFilters({ filters, categories, onChange }) {
  const customFor = useCategoryIcons()
  function update(field, value) {
    onChange({ ...filters, [field]: value })
  }

  const hasFilters = Object.values(filters).some(Boolean)

  return (
    <div className="flex flex-wrap items-end gap-4 glass rounded-2xl p-5">
      <label className="block min-w-40 flex-1">
        <span className="text-sm text-fg-muted">Category</span>
        <select
          value={filters.category}
          onChange={(event) => update('category', event.target.value)}
          className={inputClass}
        >
          <option value="">All</option>
          {categories.map((c) => (
            <option key={c.id} value={c.name}>
              {[categoryEmoji(c.name, customFor(c.name)), c.name].filter(Boolean).join(' ')}
            </option>
          ))}
        </select>
      </label>

      <label className="block flex-1">
        <span className="text-sm text-fg-muted">From</span>
        <input
          type="date"
          value={filters.start_date}
          onChange={(event) => update('start_date', event.target.value)}
          className={inputClass}
        />
      </label>

      <label className="block flex-1">
        <span className="text-sm text-fg-muted">To</span>
        <input
          type="date"
          value={filters.end_date}
          onChange={(event) => update('end_date', event.target.value)}
          className={inputClass}
        />
      </label>

      {hasFilters && (
        <button
          type="button"
          onClick={() => onChange({ category: '', start_date: '', end_date: '' })}
          className="rounded-lg border border-line-strong px-4 py-2 hover:bg-surface-2"
        >
          Clear
        </button>
      )}
    </div>
  )
}