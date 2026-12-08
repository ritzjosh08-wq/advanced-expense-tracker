import { useCurrencies } from '../utils/currencies'

// The most used currencies first; the full ISO 4217 list follows.
const COMMON = ['GBP', 'EUR', 'USD', 'INR', 'JPY', 'CNY', 'AUD', 'CAD', 'CHF', 'AED']

// Closed, it shows just the code ("EUR"); open, the full names. The native select sits
// invisibly on top, so keyboard, screen readers and mobile pickers work as usual.
export default function CurrencySelect({ value, onChange, className = '', disabled, ...props }) {
  const currencies = useCurrencies()
  const common = COMMON.map((code) => currencies.find((c) => c.code === code)).filter(Boolean)

  const option = (c) => (
    <option key={c.code} value={c.code}>
      {c.code} {c.name}
    </option>
  )

  return (
    <span
      className={`relative inline-flex items-center justify-between gap-1 focus-within:border-accent ${
        disabled ? 'opacity-50' : ''
      } ${className}`}
    >
      <span aria-hidden="true">{value}</span>
      <svg aria-hidden="true" viewBox="0 0 12 12" className="h-3 w-3 text-fg-subtle">
        <path d="M3 4.5 6 7.5l3-3" fill="none" stroke="currentColor" strokeWidth="1.5" />
      </svg>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        disabled={disabled}
        className="absolute inset-0 cursor-pointer opacity-0 disabled:cursor-default"
        {...props}
      >
        {/* Until the list loads, keep the current value selectable. */}
        {currencies.length === 0 && <option value={value}>{value}</option>}
        {common.length > 0 && <optgroup label="Common">{common.map(option)}</optgroup>}
        {currencies.length > 0 && <optgroup label="All currencies">{currencies.map(option)}</optgroup>}
      </select>
    </span>
  )
}
