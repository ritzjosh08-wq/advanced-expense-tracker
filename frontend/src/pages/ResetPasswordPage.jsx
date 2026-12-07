import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { api } from '../api'
import AuthLayout from '../components/AuthLayout'
import { FormError, PasswordField, StrengthMeter, SubmitButton } from '../components/FormFields'

export default function ResetPasswordPage() {
  const [searchParams] = useSearchParams()
  const token = searchParams.get('token') ?? ''
  const navigate = useNavigate()

  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState({})
  const [serverError, setServerError] = useState('')
  const [busy, setBusy] = useState(false)

  if (!token) {
    return (
      <AuthLayout
        title="This link isn’t complete"
        subtitle="Open the link from your email again, or request a new one."
        footer={
          <Link to="/forgot-password" className="font-medium text-accent underline underline-offset-4">
            Request a new link
          </Link>
        }
      />
    )
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setServerError('')
    const found = {}
    if (password.length < 8) found.password = 'Use at least 8 characters.'
    if (confirm !== password) found.confirm = 'The passwords don’t match.'
    setErrors(found)
    if (Object.keys(found).length > 0) return

    setBusy(true)
    try {
      const result = await api.resetPassword(token, password)
      navigate('/login', { replace: true, state: { notice: result.detail } })
    } catch (err) {
      setServerError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout
      title="Choose a new password"
      subtitle="You’ll be logged out everywhere else once it’s changed."
      footer={
        <Link to="/forgot-password" className="font-medium text-accent underline underline-offset-4">
          Request a new link
        </Link>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        <FormError>{serverError}</FormError>
        <PasswordField
          label="New password"
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={errors.password}
          hint="At least 8 characters. Letters, numbers, symbols and spaces are all allowed."
          maxLength={128}
        >
          <StrengthMeter password={password} />
        </PasswordField>
        <PasswordField
          label="Confirm new password"
          autoComplete="new-password"
          value={confirm}
          onChange={(event) => setConfirm(event.target.value)}
          error={errors.confirm}
          maxLength={128}
        />
        <SubmitButton busy={busy} busyLabel="Saving…">
          Save new password
        </SubmitButton>
      </form>
    </AuthLayout>
  )
}
