import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { api } from '../api'
import { useAuth } from '../auth'

// TrueLayer sends the person back here with a one-time code; the API swaps it for tokens.
export default function BankCallbackPage() {
  const { token } = useAuth()
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const code = searchParams.get('code')
  const state = searchParams.get('state')
  const declined = searchParams.get('error')
  const [error, setError] = useState(
    declined ? 'The bank connection was cancelled.' : !code || !state ? 'This link isn’t complete.' : '',
  )
  const sent = useRef(false) // a code works once, so never post it twice

  useEffect(() => {
    if (sent.current || declined || !code || !state) return
    sent.current = true
    api
      .bankCallback(token, code, state)
      .then((connection) =>
        navigate('/?tab=import', {
          replace: true,
          state: { bankNotice: `Connected ${connection.provider}. Press “Sync now” to bring in your spending.` },
        }),
      )
      .catch((err) => setError(err.message))
  }, [token, code, state, declined, navigate])

  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <section className="glass w-full max-w-md space-y-3 rounded-2xl p-6 text-center">
        <h1 className="font-serif text-2xl text-fg">
          {error ? 'Your bank wasn’t connected' : 'Connecting your bank…'}
        </h1>
        {error ? (
          <>
            <p className="text-sm text-fg-muted">{error}</p>
            <Link
              to="/?tab=import"
              className="inline-block rounded-lg bg-accent px-4 py-2 font-medium text-accent-ink hover:bg-accent-strong"
            >
              Back to import
            </Link>
          </>
        ) : (
          <p className="text-sm text-fg-muted">Saving the connection. This takes a moment.</p>
        )}
      </section>
    </main>
  )
}
