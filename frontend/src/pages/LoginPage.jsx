import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { api } from '../api'
import { useAuth } from '../auth'
import AuthLayout from '../components/AuthLayout'
import { FormError, PasswordField, SubmitButton, TextField } from '../components/FormFields'

export default function LoginPage() {
  const { login, loginDemo } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const notice = location.state?.notice

  const [email, setEmail] = useState(location.state?.email ?? '')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [demoEnabled, setDemoEnabled] = useState(false)
  const [demoBusy, setDemoBusy] = useState(false)

  // Ask the API whether the demo account exists. This also wakes a sleeping
  // free-tier server while the visitor is still reading the page.
  useEffect(() => {
    let cancelled = false
    api
      .getDemoStatus()
      .then((status) => {
        if (!cancelled) setDemoEnabled(status.enabled)
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [])

  async function handleDemo() {
    setError('')
    setDemoBusy(true)
    try {
      await loginDemo()
      navigate('/')
    } catch (err) {
      setError(err.message)
    } finally {
      setDemoBusy(false)
    }
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login(email, password)
      navigate('/')
    } catch (err) {
      setError(err.status === 401 ? 'That email and password don’t match an account.' : err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout
      title="Log in"
      subtitle="Welcome back. Log in to see your spending, budgets and savings plan."
      footer={
        <>
          New to Expense Tracker?{' '}
          <Link to="/register" className="font-medium text-accent underline underline-offset-4">
            Create an account
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-5" noValidate={false}>
        {notice && (
          <p role="status" className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-3 py-2.5 text-sm text-emerald-300">
            {notice}
          </p>
        )}
        <FormError>{error}</FormError>

        <TextField
          label="Email address"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />

        <PasswordField
          label="Password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          action={
            <Link
              to="/forgot-password"
              state={{ email }}
              className="text-sm font-medium text-accent underline-offset-4 hover:underline"
            >
              Forgot password?
            </Link>
          }
        />

        <SubmitButton busy={busy} busyLabel="Logging in…">
          Log in
        </SubmitButton>

        {demoEnabled && (
          <div className="space-y-3 pt-1">
            <div className="flex items-center gap-3 text-xs text-fg-subtle">
              <span className="h-px flex-1 bg-line" />
              or
              <span className="h-px flex-1 bg-line" />
            </div>
            <button
              type="button"
              onClick={handleDemo}
              disabled={demoBusy}
              className="w-full rounded-lg border border-accent/50 px-4 py-2.5 font-medium text-accent hover:bg-accent/10 disabled:opacity-60"
            >
              {demoBusy ? 'Opening the demo…' : 'Explore the live demo'}
            </button>
            <p className="text-center text-xs text-fg-subtle">
              No sign-up needed: a shared account with sample data.
            </p>
          </div>
        )}
      </form>
    </AuthLayout>
  )
}
