const inputClass =
  'mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-slate-900 focus:outline-none'

export default function ExpenseFilters({ filters, categories, onChange }) {
  function update(field, value) {
    onChange({ ...filters, [field]: value })
  }

  const hasFilters = Object.values(filters).some(Boolean)

  return (
    <div className="flex flex-wrap items-end gap-4 rounded-2xl bg-white p-5 shadow-sm">
      <label className="block min-w-40 flex-1">
        <span className="text-sm text-slate-600">Category</span>
        <select
          value={filters.category}
          onChange={(event) => update('category', event.target.value)}
          className={inputClass}
        >
          <option value="">All</option>
          {categories.map((c) => (
            <option key={c.id} value={c.name}>
              {c.name}
            </option>
          ))}
        </select>
      </label>

      <label className="block flex-1">
        <span className="text-sm text-slate-600">From</span>
        <input
          type="date"
          value={filters.start_date}
          onChange={(event) => update('start_date', event.target.value)}
          className={inputClass}
        />
      </label>

      <label className="block flex-1">
        <span className="text-sm text-slate-600">To</span>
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
          className="rounded-lg border border-slate-300 px-4 py-2 hover:bg-slate-50"
        >
          Clear
        </button>
      )}
    </div>
  )
}