import { useRef, useState } from 'react'
import { formatDate, formatMoney } from '../utils/format'

const SOURCE_LABEL = {
  file: 'from file',
  predicted: 'auto',
  default: 'default',
}

const FORMATS = [
  { name: 'Bank statement (PDF)', detail: 'Text-based PDF statements downloaded from online banking' },
  { name: 'CSV', detail: 'Spreadsheet export with date, amount and description columns' },
  { name: 'Quicken / Microsoft Money', detail: 'QIF or .mif export; OFX/QFX files work too' },
]

// Upload a bank statement (CSV, PDF, QIF/MIF or OFX), preview what will be created, then import it.
export default function ImportPanel({ onPreview, onImport }) {
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function reset() {
    setFile(null)
    setPreview(null)
    if (inputRef.current) inputRef.current.value = ''
  }

  async function handleFile(event) {
    const chosen = event.target.files?.[0]
    setError('')
    setResult(null)
    setPreview(null)
    setFile(chosen ?? null)
    if (!chosen) return
    setBusy(true)
    try {
      setPreview(await onPreview(chosen))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function handleImport() {
    setBusy(true)
    setError('')
    try {
      setResult(await onImport(file))
      reset()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="space-y-4 rounded-2xl bg-surface p-5 border border-line">
      <div>
        <h2 className="text-lg font-semibold text-fg">Import a bank statement</h2>
        <p className="text-sm text-fg-subtle">
          Upload a statement from your bank or money app. Money in is skipped, categories are
          filled in automatically, and expenses you already have are not added twice.
        </p>
      </div>

      <ul className="grid gap-2 text-sm sm:grid-cols-3">
        {FORMATS.map((format) => (
          <li key={format.name} className="rounded-lg border border-line bg-surface-2/50 px-3 py-2">
            <span className="block font-medium text-fg">{format.name}</span>
            <span className="block text-xs text-fg-subtle">{format.detail}</span>
          </li>
        ))}
      </ul>

      <input
        ref={inputRef}
        type="file"
        accept=".csv,.pdf,.qif,.mif,.ofx,.qfx,text/csv,application/pdf"
        onChange={handleFile}
        disabled={busy}
        className="block w-full text-sm text-fg-muted file:mr-4 file:rounded-lg file:border-0 file:bg-accent file:px-4 file:py-2 file:font-medium file:text-accent-ink hover:file:bg-accent-strong"
      />

      {error && <p className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-300">{error}</p>}
      {busy && <p className="text-sm text-fg-subtle">Reading file…</p>}

      {result && (
        <p className="rounded-lg bg-emerald-500/10 px-3 py-2 text-sm text-emerald-300">
          Imported {result.imported} {result.imported === 1 ? 'expense' : 'expenses'}
          {result.skipped.length > 0 &&
            `, skipped ${result.skipped.length} ${result.skipped.length === 1 ? 'row' : 'rows'}`}.
        </p>
      )}

      {preview && (
        <div className="space-y-3">
          <p className="text-sm text-fg-muted">
            <strong>{preview.rows.length}</strong> {preview.rows.length === 1 ? 'expense' : 'expenses'}{' '}
            ready to import
            {preview.skipped.length > 0 && (
              <>
                , <strong>{preview.skipped.length}</strong>{' '}
                {preview.skipped.length === 1 ? 'row' : 'rows'} will be skipped
              </>
            )}
            .
          </p>

          {preview.rows.length > 0 && (
            <div className="max-h-80 overflow-auto rounded-lg border border-line">
              <table className="w-full text-left text-sm">
                <thead className="sticky top-0 bg-surface-2 text-fg-subtle">
                  <tr>
                    <th className="px-3 py-2 font-medium">Date</th>
                    <th className="px-3 py-2 font-medium">Description</th>
                    <th className="px-3 py-2 font-medium">Category</th>
                    <th className="px-3 py-2 text-right font-medium">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.rows.map((row) => (
                    <tr key={row.row} className="border-t border-line">
                      <td className="px-3 py-2 whitespace-nowrap text-fg-muted">
                        {formatDate(row.expense_date)}
                      </td>
                      <td className="px-3 py-2 text-fg-muted">{row.note}</td>
                      <td className="px-3 py-2 whitespace-nowrap">
                        <span className="rounded-full bg-surface-2 px-2 py-1 text-xs font-medium text-fg-muted">
                          {row.category}
                        </span>{' '}
                        <span className="text-xs text-fg-subtle">{SOURCE_LABEL[row.category_source]}</span>
                      </td>
                      <td className="px-3 py-2 text-right font-medium text-fg tabular-nums">
                        {formatMoney(row.amount)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {preview.skipped.length > 0 && (
            <details className="text-sm text-fg-muted">
              <summary className="cursor-pointer">Why rows are skipped</summary>
              <ul className="mt-2 list-disc space-y-1 pl-5">
                {preview.skipped.map((row) => (
                  <li key={row.row}>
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
              className="rounded-lg bg-accent px-4 py-2 font-medium text-accent-ink hover:bg-accent-strong disabled:opacity-50"
            >
              Import {preview.rows.length} {preview.rows.length === 1 ? 'expense' : 'expenses'}
            </button>
            <button
              type="button"
              onClick={reset}
              className="rounded-lg border border-line-strong px-4 py-2 hover:bg-surface-2"
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </section>
  )
}
