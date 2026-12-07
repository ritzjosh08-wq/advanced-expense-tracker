import { useId, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api } from '../api'
import { useAuth } from '../auth'
import AuthLayout from '../components/AuthLayout'
import {
  Field,
  FormError,
  inputClass,
  Label,
  PasswordField,
  StrengthMeter,
  SubmitButton,
  TextField,
} from '../components/FormFields'

const TITLES = ['Mr', 'Mrs', 'Ms', 'Miss', 'Mx', 'Dr', 'Prof']
const OCCUPATIONS = [
  { value: 'employee', label: 'Employee', hint: 'Working, salaried or self-employed' },
  { value: 'student', label: 'Student', hint: 'At school, college or university' },
]

const EMPTY = {
  title: '',
  first_name: '',
  last_name: '',
  occupation: '',
  email: '',
  password: '',
  confirm: '',
}

function validate(form) {
  const errors = {}
  if (!form.title) errors.title = 'Choose a title.'
  if (!form.first_name.trim()) errors.first_name = 'Enter your first name.'
  if (!form.last_name.trim()) errors.last_name = 'Enter your last name.'
  if (!form.occupation) errors.occupation = 'Choose employee or student.'
  if (!/^\S+@\S+\.\S+$/.test(form.email)) errors.email = 'Enter a valid email address.'
  if (form.password.length < 8) errors.password = 'Use at least 8 characters.'
  else if (form.password.length > 128) errors.password = 'Use 128 characters or fewer.'
  if (form.confirm !== form.password) errors.confirm = 'The passwords don’t match.'
  return errors
}

export default function RegisterPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const titleId = useId()

  const [form, setForm] = useState(EMPTY)
  const [errors, setErrors] = useState({})
  const [submitted, setSubmitted] = useState(false)
  const [serverError, setServerError] = useState('')
  const [busy, setBusy] = useState(false)

  function update(field, value) {
    const next = { ...form, [field]: value }
    setForm(next)
    if (submitted) setErrors(validate(next))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setSubmitted(true)
    setServerError('')
    const found = validate(form)
    setErrors(found)
    if (Object.keys(found).length > 0) return

    setBusy(true)
    try {
      const { confirm: _confirm, ...profile } = form
      await api.register(profile)
      await login(form.email, form.password)
      navigate('/')
    } catch (err) {
      if (err.status === 409) {
        setErrors({ email: 'An account with this email already exists. Log in instead.' })
      } else {
        setServerError(err.message)
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout
      title="Create your account"
      subtitle="It takes a minute. You’ll go straight to your dashboard afterwards."
      footer={
        <>
          Already have an account?{' '}
          <Link to="/login" className="font-medium text-accent underline underline-offset-4">
            Log in
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        <FormError>{serverError}</FormError>

        <div className="grid grid-cols-[6.5rem_1fr] gap-3 sm:grid-cols-[6.5rem_1fr_1fr]">
          <Field label={<Label htmlFor={titleId}>Title</Label>} error={errors.title}>
            <select
              id={titleId}
              value={form.title}
              onChange={(event) => update('title', event.target.value)}
              aria-invalid={Boolean(errors.title)}
              className={inputClass}
            >
              <option value="" disabled>
                Select
              </option>
              {TITLES.map((title) => (
                <option key={title} value={title}>
                  {title}
                </option>
              ))}
            </select>
          </Field>
          <TextField
            label="First name"
            autoComplete="given-name"
            value={form.first_name}
            onChange={(event) => update('first_name', event.target.value)}
            error={errors.first_name}
            maxLength={50}
          />
          <div className="col-span-2 sm:col-span-1">
            <TextField
              label="Last name"
              autoComplete="family-name"
              value={form.last_name}
              onChange={(event) => update('last_name', event.target.value)}
              error={errors.last_name}
              maxLength={50}
            />
          </div>
        </div>

        <fieldset>
          <legend className="mb-1.5 text-sm font-medium text-fg-muted">Are you an employee or a student?</legend>
          <div className="grid grid-cols-2 gap-3">
            {OCCUPATIONS.map((option) => (
              <label
                key={option.value}
                className={`cursor-pointer rounded-md border bg-surface px-4 py-3 transition-colors has-focus-visible:ring-2 has-focus-visible:ring-accent/40 ${
                  form.occupation === option.value
                    ? 'border-accent ring-1 ring-accent bg-accent/10'
                    : errors.occupation
                      ? 'border-red-400'
                      : 'border-line-strong hover:border-fg-subtle'
                }`}
              >
                <input
                  type="radio"
                  name="occupation"
                  value={option.value}
                  checked={form.occupation === option.value}
                  onChange={(event) => update('occupation', event.target.value)}
                  className="sr-only"
                />
                <span className="block text-[15px] font-medium text-fg">{option.label}</span>
                <span className="block text-xs text-fg-subtle">{option.hint}</span>
              </label>
            ))}
          </div>
          {errors.occupation && <p className="mt-1.5 text-sm text-red-300">{errors.occupation}</p>}
        </fieldset>

        <TextField
          label="Email address"
          type="email"
          autoComplete="email"
          value={form.email}
          onChange={(event) => update('email', event.target.value)}
          error={errors.email}
          hint="Password-reset links are sent here."
        />

        <PasswordField
          label="Password"
          autoComplete="new-password"
          value={form.password}
          onChange={(event) => update('password', event.target.value)}
          error={errors.password}
          hint="At least 8 characters. Letters, numbers, symbols and spaces are all allowed."
          maxLength={128}
        >
          <StrengthMeter password={form.password} />
        </PasswordField>

        <PasswordField
          label="Confirm password"
          autoComplete="new-password"
          value={form.confirm}
          onChange={(event) => update('confirm', event.target.value)}
          error={errors.confirm}
          maxLength={128}
        />

        <SubmitButton busy={busy} busyLabel="Creating account…">
          Create account
        </SubmitButton>
      </form>
    </AuthLayout>
  )
}
