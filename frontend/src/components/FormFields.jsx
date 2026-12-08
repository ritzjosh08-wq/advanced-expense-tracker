import { useId, useState } from 'react'
import { passwordStrength } from '../utils/password'

export const inputClass =
  'block w-full rounded-md border border-line-strong bg-surface px-3 py-2.5 text-[15px] text-fg placeholder:text-fg-subtle focus:border-accent focus:ring-2 focus:ring-accent/25 focus:outline-none aria-invalid:border-negative'

export function Field({ label, hint, error, action, children }) {
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between gap-4">
        {label}
        {action}
      </div>
      {children}
      {error ? (
        <p className="mt-1.5 text-sm text-negative">{error}</p>
      ) : (
        hint && <p className="mt-1.5 text-sm text-fg-subtle">{hint}</p>
      )}
    </div>
  )
}

export function Label({ htmlFor, children }) {
  return (
    <label htmlFor={htmlFor} className="text-sm font-medium text-fg-muted">
      {children}
    </label>
  )
}

export function TextField({ label, hint, error, action, ...props }) {
  const id = useId()
  return (
    <Field label={<Label htmlFor={id}>{label}</Label>} hint={hint} error={error} action={action}>
      <input id={id} aria-invalid={Boolean(error)} className={inputClass} {...props} />
    </Field>
  )
}

export function PasswordField({ label, hint, error, action, children, ...props }) {
  const id = useId()
  const [visible, setVisible] = useState(false)
  return (
    <Field label={<Label htmlFor={id}>{label}</Label>} hint={hint} error={error} action={action}>
      <div className="relative">
        <input
          id={id}
          type={visible ? 'text' : 'password'}
          aria-invalid={Boolean(error)}
          className={`${inputClass} pr-16`}
          {...props}
        />
        <button
          type="button"
          onClick={() => setVisible((v) => !v)}
          className="absolute inset-y-0 right-0 px-3 text-sm font-medium text-fg-subtle hover:text-fg focus-visible:text-fg focus-visible:outline-none"
          aria-label={visible ? 'Hide password' : 'Show password'}
        >
          {visible ? 'Hide' : 'Show'}
        </button>
      </div>
      {children}
    </Field>
  )
}

export function SubmitButton({ busy, busyLabel = 'Please wait…', children }) {
  return (
    <button
      type="submit"
      disabled={busy}
      className="w-full rounded-md bg-accent px-4 py-2.5 text-[15px] font-semibold text-accent-ink hover:bg-accent-strong focus-visible:ring-2 focus-visible:ring-accent/40 focus-visible:ring-offset-2 focus-visible:ring-offset-canvas focus-visible:outline-none disabled:opacity-60"
    >
      {busy ? busyLabel : children}
    </button>
  )
}

export function FormError({ children }) {
  if (!children) return null
  return (
    <p role="alert" className="rounded-md border border-negative/30 bg-negative/10 px-3 py-2.5 text-sm text-negative">
      {children}
    </p>
  )
}

export function StrengthMeter({ password }) {
  const strength = passwordStrength(password)
  if (!strength) return null
  return (
    <div className="mt-2 flex items-center gap-3" aria-live="polite">
      <div className="flex flex-1 gap-1" aria-hidden="true">
        {[1, 2, 3, 4].map((step) => (
          <span
            key={step}
            className={`h-1.5 flex-1 rounded-full ${step <= strength.score ? strength.color : 'bg-line'}`}
          />
        ))}
      </div>
      <span className={`w-16 text-right text-xs font-medium ${strength.text}`}>{strength.label}</span>
    </div>
  )
}
