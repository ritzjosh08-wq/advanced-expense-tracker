import { lazy, Suspense, useRef, useState } from 'react'
import { formatDate, formatMoney } from '../utils/format'
import CurrencySelect from './CurrencySelect'

// Loaded only when an import finishes: it brings Motion with it.
const ImportReveal = lazy(() => import('./ImportReveal'))

const UNCATEGORISED = 'Uncategorised'
const cellInput =
  'w-full min-w-32 rounded-md border border-line-strong bg-surface-2 px-2 py-1 text-sm text-fg focus:border-accent focus:outline-none'

// Upload a statement (CSV, Excel, PDF, QIF/MIF or OFX), set categories in the preview, then import.
export default function ImportPanel({ baseCurrency = 'GBP', colors = {}, categories = [], onPreview, onImport }) {
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [currency, setCurrency] = useState(null) // null: let the file decide
  const [reveal, setReveal] = useState(null)
  const [choices, setChoices] = useState({}) // { row: category } set in the preview
  const [selected, setSelected] = useState(() => new Set())
  const [bulk, setBulk] = useState('')

  function reset() {
    setFile(null)
    setPreview(null)
    setCurrency(null)
    setChoices({})
    setSelected(new Set())
    setBulk('')
    if (inputRef.current) inputRef.current.value = ''
  }

  async function handleFile(event) {
    const chosen = event.target.files?.[0]
    setError('')
    setResult(null)
    setPreview(null)
    setCurrency(null)
    setChoices({})
    setSelected(new Set())
    setFile(chosen ?? null)
    if (chosen) await loadPreview(chosen, null)
  }

  async function loadPreview(chosen, chosenCurrency) {
    setBusy(true)
    setError('')
    try {
      setPreview(await onPreview(chosen, chosenCurrency))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function handleCurrency(code) {
    setCurrency(code)
    loadPreview(file, code)
  }

  const categoryOf = (row) => choices[row.row] ?? row.category
  const setCategory = (rowNumber, value) => setChoices((now) => ({ ...now, [rowNumber]: value }))

  function toggle(rowNumber) {
    setSelected((now) => {
      const next = new Set(now)
      if (next.has(rowNumber)) next.delete(rowNumber)
      else next.add(rowNumber)
      return next
    })
  }

  function toggleAll() {
    setSelected((now) =>
      now.size === preview.rows.length ? new Set() : new Set(preview.rows.map((r) => r.row)),
    )
  }

  function applyBulk() {
    const name = bulk.trim()
    if (!name) return
    setChoices((now) => {
      const next = { ...now }
      for (const rowNumber of selected) next[rowNumber] = name
      return next
    })
    setSelected(new Set())
    setBulk('')
  }

  async function handleImport() {
    setBusy(true)
    setError('')
    try {
      const picked = {}
      for (const row of preview.rows) {
        const name = categoryOf(row).trim()
        if (name && name !== row.category) picked[row.row] = name
      }
      const imported = await onImport(file, currency ?? preview.currency, picked)
      setResult(imported)
      if (imported.imported > 0) setReveal(imported)
      reset()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const uncategorised = preview ? preview.rows.filter((r) => categoryOf(r).trim() === UNCATEGORISED).length : 0
  const allSelected = preview && preview.rows.length > 0 && selected.size === preview.rows.length

  return (
    <section className="panel space-y-4 p-5" aria-labelledby="import-heading">
      {reveal && (
        <Suspense fallback={null}>
          <ImportReveal result={reveal} colors={colors} onClose={() => setReveal(null)} />
        </Suspense>
      )}
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="import-heading" className="text-lg font-semibold text-fg">
          Import statement
        </h2>
        <span className="text-xs text-fg-subtle">PDF, CSV, Excel, QIF, OFX</span>
      </div>

      <datalist id="import-category-options">
        {categories.map((c) => (
          <option key={c.id} value={c.name} />
        ))}
      </datalist>

      <input
        ref={inputRef}
        type="file"
        aria-label="Statement file"
        accept=".csv,.xlsx,.pdf,.qif,.mif,.ofx,.qfx,text/csv,application/pdf,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        onChange={handleFile}
        disabled={busy}
        className="block w-full text-sm text-fg-muted file:mr-4 file:rounded-md file:border-0 file:bg-accent file:px-4 file:py-2 file:font-medium file:text-accent-ink hover:file:bg-accent-strong"
      />

      {error && <p role="alert" className="notice-negative">{error}</p>}
      {busy && <p className="text-sm text-fg-subtle">Reading…</p>}

      {result && (
        <p className="notice-positive">
          {result.imported} imported
          {result.skipped.length > 0 && ` · ${result.skipped.length} skipped`}
        </p>
      )}

      {preview && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-fg-muted">
            <span className="tabular-nums">
              {preview.rows.length} {preview.rows.length === 1 ? 'row' : 'rows'}
              {preview.skipped.length > 0 && ` · ${preview.skipped.length} skipped`}
              {uncategorised > 0 && ` · ${uncategorised} uncategorised`}
            </span>
            <label className="flex items-center gap-2">
              Currency
              <CurrencySelect
                id="import-currency"
                value={preview.currency}
                onChange={handleCurrency}
                disabled={busy}
                className="w-24 rounded-md border border-line-strong bg-surface-2 px-2 py-1 text-fg"
              />
            </label>
          </div>

          {selected.size > 0 && (
            <div className="flex flex-wrap items-center gap-2 rounded-md border border-line bg-surface-2/60 px-3 py-2 text-sm">
              <span className="text-fg-muted tabular-nums">{selected.size} selected</span>
              <input
                list="import-category-options"
                aria-label="Category for selected rows"
                placeholder="Category"
                value={bulk}
                maxLength={50}
                onChange={(e) => setBulk(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && applyBulk()}
                className={`${cellInput} max-w-48`}
              />
              <button type="button" onClick={applyBulk} disabled={!bulk.trim()} className="btn-secondary">
                Apply
              </button>
            </div>
          )}

          {preview.rows.length > 0 && (
            <div className="max-h-96 overflow-auto rounded-md border border-line">
              <table className="w-full text-left text-sm">
                <thead className="sticky top-0 z-10 bg-surface-2 text-fg-subtle">
                  <tr>
                    <th className="w-8 px-3 py-2">
                      <input
                        type="checkbox"
                        aria-label="Select all rows"
                        checked={allSelected}
                        onChange={toggleAll}
                        className="accent-[var(--color-accent)]"
                      />
                    </th>
                    <th className="px-3 py-2 font-medium">Date</th>
                    <th className="px-3 py-2 font-medium">Description</th>
                    <th className="px-3 py-2 font-medium">Category</th>
                    <th className="px-3 py-2 text-right font-medium">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.rows.map((row) => {
                    const category = categoryOf(row)
                    return (
                      <tr key={row.row} className="border-t border-line">
                        <td className="px-3 py-2">
                          <input
                            type="checkbox"
                            aria-label={`Select ${row.note ?? `row ${row.row}`}`}
                            checked={selected.has(row.row)}
                            onChange={() => toggle(row.row)}
                            className="accent-[var(--color-accent)]"
                          />
                        </td>
                        <td className="px-3 py-2 whitespace-nowrap text-fg-muted tabular-nums">
                          {formatDate(row.expense_date)}
                        </td>
                        <td className="px-3 py-2 text-fg">{row.note}</td>
                        <td className="px-3 py-2">
                          <input
                            list="import-category-options"
                            aria-label={`Category for ${row.note ?? `row ${row.row}`}`}
                            value={category}
                            maxLength={50}
                            onChange={(e) => setCategory(row.row, e.target.value)}
                            onFocus={(e) => category === UNCATEGORISED && e.target.select()}
                            className={`${cellInput} ${category === UNCATEGORISED ? 'text-fg-subtle italic' : ''}`}
                          />
                        </td>
                        <td className="px-3 py-2 text-right font-medium whitespace-nowrap text-fg tabular-nums">
                          {formatMoney(row.amount, row.currency)}
                          {row.currency !== baseCurrency && (
                            <span className="block text-xs font-normal text-fg-subtle">
                              ≈ {formatMoney(row.base_amount, baseCurrency)}
                            </span>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}

          {preview.skipped.length > 0 && (
            <details className="text-sm text-fg-muted">
              <summary className="cursor-pointer">Skipped rows</summary>
              <ul className="mt-2 space-y-1 pl-1">
                {preview.skipped.map((row) => (
                  <li key={row.row} className="tabular-nums">
                    Line {row.row}: {row.reason}
                  </li>
                ))}
              </ul>
            </details>
          )}

          <div className="flex gap-2">
            <button
              type="button"
              onClick={handleImport}
              disabled={busy || preview.rows.length === 0}
              className="btn-primary"
            >
              Import {preview.rows.length}
            </button>
            <button type="button" onClick={reset} className="btn-secondary">
              Cancel
            </button>
          </div>
        </div>
      )}
    </section>
  )
}
