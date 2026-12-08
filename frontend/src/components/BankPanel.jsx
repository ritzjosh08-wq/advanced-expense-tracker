import { lazy, Suspense, useEffect, useState } from 'react'
import { openPlaidLink } from '../utils/plaid'

// Shared with the statement import: the same animated summary after a sync.
const ImportReveal = lazy(() => import('./ImportReveal'))

function syncedLabel(iso) {
  if (!iso) return 'Not synced yet'
  const when = new Date(iso)
  return `Last synced ${when.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })}, ${when.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}`
}

// Connect a bank with Plaid Link, then pull in new card and account spending.
export default function BankPanel({ colors = {}, onStatus, onConnect, onLinked, onSync, onDisconnect }) {
  const [status, setStatus] = useState(null)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [reveal, setReveal] = useState(null)

  useEffect(() => {
    let cancelled = false
    onStatus()
      .then((data) => !cancelled && setStatus(data))
      .catch(() => !cancelled && setStatus({ unreachable: true, enabled: false, connections: [] }))
    return () => {
      cancelled = true
    }
  }, [onStatus])

  async function run(kind, action) {
    setBusy(kind)
    setError('')
    setMessage('')
    try {
      await action()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  const connect = () =>
    run('connect', async () => {
      const { link_token: linkToken } = await onConnect()
      const linked = await openPlaidLink(linkToken)
      if (!linked) return // closed without connecting
      const connection = await onLinked(linked.publicToken, linked.institution)
      setStatus(await onStatus())
      setMessage(`Connected ${connection.provider}. Press “Sync now” to bring in your spending.`)
    })

  const sync = () =>
    run('sync', async () => {
      const result = await onSync()
      setStatus(await onStatus())
      if (result.imported > 0) setReveal(result)
      const loading = result.still_loading
        ? ' Your bank is still sending older transactions, so sync again in a minute.'
        : ''
      setMessage(
        (result.imported > 0
          ? `Added ${result.imported} ${result.imported === 1 ? 'expense' : 'expenses'}` +
              (result.skipped_duplicates ? `, skipped ${result.skipped_duplicates} you already had.` : '.')
          : 'Nothing new since the last sync.') + loading,
      )
    })

  const disconnect = (connection) =>
    run(`remove-${connection.id}`, async () => {
      await onDisconnect(connection.id)
      setStatus(await onStatus())
      setMessage(`Disconnected ${connection.provider}. Expenses already synced are kept.`)
    })

  if (!status) return null
  const connections = status.connections ?? []

  return (
    <section className="glass space-y-4 rounded-2xl p-5">
      {reveal && (
        <Suspense fallback={null}>
          <ImportReveal result={reveal} colors={colors} onClose={() => setReveal(null)} />
        </Suspense>
      )}
      <div>
        <h2 className="text-lg font-semibold text-fg">Connect your bank</h2>
        <p className="text-sm text-fg-subtle">
          Sync card and account spending straight from your bank with Open Banking, instead of
          uploading statements. Money in is skipped and nothing is added twice.
        </p>
      </div>

      {status.unreachable ? (
        <p className="rounded-lg border border-line bg-surface-2/50 px-3 py-2 text-sm text-fg-muted">
          Bank connections couldn’t be checked just now (the server may be starting up). Reload
          the page in a moment.
        </p>
      ) : !status.enabled ? (
        <p className="rounded-lg border border-line bg-surface-2/50 px-3 py-2 text-sm text-fg-muted">
          Bank connections aren’t switched on for this site yet. Statement upload below works as
          usual.
        </p>
      ) : (
        <>
          {status.sandbox && (
            <p className="rounded-lg border border-line bg-surface-2/50 px-3 py-2 text-sm text-fg-muted">
              This is Plaid’s test environment: pick any bank and sign in with{' '}
              <strong className="text-fg">user_good</strong> /{' '}
              <strong className="text-fg">pass_good</strong>. No real bank data is used.
            </p>
          )}

          {connections.length > 0 && (
            <ul className="divide-y divide-line rounded-lg border border-line">
              {connections.map((connection) => (
                <li key={connection.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                  <div>
                    <span className="block font-medium text-fg">{connection.provider}</span>
                    <span className="block text-xs text-fg-subtle">{syncedLabel(connection.last_synced_at)}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => disconnect(connection)}
                    disabled={busy !== ''}
                    className="rounded-lg border border-line-strong px-3 py-1.5 text-sm hover:bg-surface-2 disabled:opacity-50"
                  >
                    {busy === `remove-${connection.id}` ? 'Disconnecting…' : 'Disconnect'}
                  </button>
                </li>
              ))}
            </ul>
          )}

          <div className="flex flex-wrap gap-3">
            {connections.length > 0 && (
              <button
                type="button"
                onClick={sync}
                disabled={busy !== ''}
                className="rounded-lg bg-accent px-4 py-2 font-medium text-accent-ink hover:bg-accent-strong disabled:opacity-50"
              >
                {busy === 'sync' ? 'Syncing…' : 'Sync now'}
              </button>
            )}
            <button
              type="button"
              onClick={connect}
              disabled={busy !== ''}
              className={
                connections.length > 0
                  ? 'rounded-lg border border-line-strong px-4 py-2 hover:bg-surface-2 disabled:opacity-50'
                  : 'rounded-lg bg-accent px-4 py-2 font-medium text-accent-ink hover:bg-accent-strong disabled:opacity-50'
              }
            >
              {busy === 'connect' ? 'Connecting…' : connections.length > 0 ? 'Connect another bank' : 'Connect a bank'}
            </button>
          </div>
        </>
      )}

      {error && <p className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-300">{error}</p>}
      {message && (
        <p className="rounded-lg bg-emerald-500/10 px-3 py-2 text-sm text-emerald-300">{message}</p>
      )}
    </section>
  )
}
