import { useState } from 'react'
import { Link, useLocation } from 'react-router'
import { api } from '../api'
import AuthLayout from '../components/AuthLayout'
import { FormError, SubmitButton, TextField } from '../components/FormFields'

export default function ForgotPasswordPage() {
  const location = useLocation()
  const [email, setEmail] = useState(location.state?.email ?? '')
  const [sentTo, setSentTo] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      await api.forgotPassword(email)
      setSentTo(email)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const backToLogin = (
    <Link to="/login" className="font-medium text-accent underline underline-offset-4">
      Back to log in
    </Link>
  )

  if (sentTo) {
    return (
      <AuthLayout title="Check your email" footer={backToLogin}>
        <div className="space-y-4 text-[15px] leading-relaxed text-fg-muted">
          <p>
            If <strong className="font-medium text-fg">{sentTo}</strong> has an account, a
            reset link is on its way. It expires in 30 minutes.
          </p>
          <p className="text-sm text-fg-subtle">
            Nothing yet? Check spam, or{' '}
            <button
              type="button"
              onClick={() => setSentTo('')}
              className="font-medium text-accent underline underline-offset-4"
            >
              try again
            </button>
            .
          </p>
        </div>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      title="Reset your password"
      subtitle="We’ll email you a reset link."
      footer={backToLogin}
    >
      <form onSubmit={handleSubmit} className="space-y-5">
        <FormError>{error}</FormError>
        <TextField
          label="Email address"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <SubmitButton busy={busy} busyLabel="Sending…">
          Send reset link
        </SubmitButton>
      </form>
    </AuthLayout>
  )
}
