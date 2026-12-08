import Logo from './Logo'

function Icon({ children }) {
  return (
    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-accent/30 bg-accent/10 text-accent">
      <svg
        viewBox="0 0 24 24"
        width="20"
        height="20"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        {children}
      </svg>
    </span>
  )
}

const FEATURES = [
  {
    title: 'Spending',
    icon: (
      <>
        <path d="M12 3v9l7.8 4.5" />
        <circle cx="12" cy="12" r="9" />
      </>
    ),
  },
  {
    title: 'Budgets',
    icon: (
      <>
        <path d="M4 18a8 8 0 1 1 16 0" />
        <path d="M12 18l4-5" />
      </>
    ),
  },
  {
    title: 'Markets and portfolio',
    icon: (
      <>
        <path d="M4 17l5-5 4 3 7-8" />
        <path d="M15 7h5v5" />
      </>
    ),
  },
]

// Split screen: on the left, the product; on the right, the form.
// On small screens only the logo and the form are shown.
export default function AuthLayout({ title, subtitle, children, footer }) {
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[minmax(0,6fr)_minmax(0,6fr)]">
      <aside className="relative hidden flex-col justify-between overflow-hidden border-r border-line bg-surface px-12 py-12 lg:flex xl:px-16">
        <Logo inverted />

        <div className="relative max-w-lg">
          <h2 className="font-serif text-[2.5rem] leading-[1.15] text-fg">
            Your money, in one ledger.
          </h2>
          <ul className="mt-10 space-y-4">
            {FEATURES.map((feature) => (
              <li key={feature.title} className="flex items-center gap-4">
                <Icon>{feature.icon}</Icon>
                <span className="text-lg text-fg">{feature.title}</span>
              </li>
            ))}
          </ul>
        </div>

        <span aria-hidden="true" />
      </aside>

      <main className="flex min-h-screen items-center justify-center px-5 py-10 sm:px-10 lg:min-h-0">
        <div className="panel w-full max-w-md animate-rise px-6 py-8 sm:px-9 sm:py-10">
          <div className="mb-8 lg:hidden">
            <Logo />
          </div>
          <h1 className="font-serif text-3xl text-fg">{title}</h1>
          {subtitle && <p className="mt-2 text-[15px] text-fg-muted">{subtitle}</p>}
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-8 border-t border-line pt-6 text-sm text-fg-muted">{footer}</div>}
        </div>
      </main>
    </div>
  )
}
