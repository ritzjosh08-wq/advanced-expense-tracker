// The mark: a receipt (torn bottom edge) carrying three rising bars, so it reads
// as "expenses + insight". It stays legible down to favicon size.
export function LogoMark({ size = 40, className = '' }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      className={className}
      role="img"
      aria-label="Expense Tracker logo"
    >
      <rect width="48" height="48" rx="11" fill="#14213D" />
      <path
        d="M13 9.5h22a1.5 1.5 0 0 1 1.5 1.5v27.2l-3.25-2.2-3.25 2.2-3.25-2.2-3.25 2.2-3.25-2.2-3.25 2.2-3.25-2.2-3.25 2.2V11A1.5 1.5 0 0 1 13 9.5Z"
        fill="#FFFFFF"
      />
      <rect x="16" y="26" width="4" height="6" rx="1" fill="#B08D57" />
      <rect x="22" y="21" width="4" height="11" rx="1" fill="#B08D57" />
      <rect x="28" y="15" width="4" height="17" rx="1" fill="#14213D" />
      <rect x="16" y="15" width="9" height="2" rx="1" fill="#CBD5E1" />
    </svg>
  )
}

export default function Logo({ size = 40, inverted = false }) {
  return (
    <span className="inline-flex items-center gap-3">
      <LogoMark size={size} className="rounded-[11px] ring-1 ring-accent/40" />
      <span
        className={`font-serif text-xl leading-none tracking-tight ${
          inverted ? 'text-fg' : 'text-fg'
        }`}
      >
        Expense Tracker
      </span>
    </span>
  )
}
