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

const REASONS = [
  {
    title: 'See every pound',
    text: 'Upload a bank statement (PDF, CSV or Quicken) and each expense is sorted into a category for you.',
    icon: (
      <>
        <path d="M12 3v9l7.8 4.5" />
        <circle cx="12" cy="12" r="9" />
      </>
    ),
  },
  {
    title: 'Stay inside your limits',
    text: 'Set a monthly budget for each category and get a warning before you overspend, not after.',
    icon: (
      <>
        <path d="M4 18a8 8 0 1 1 16 0" />
        <path d="M12 18l4-5" />
      </>
    ),
  },
  {
    title: 'Save with a plan',
    text: 'See next month’s spending forecast, how much you can put aside, and where to cut back.',
    icon: (
      <>
        <path d="M4 17l5-5 4 3 7-8" />
        <path d="M15 7h5v5" />
      </>
    ),
  },
]

// Split screen: on the left, why the app helps; on the right, the form.
// On small screens only the logo and the form are shown.
export default function AuthLayout({ title, subtitle, children, footer }) {
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[minmax(0,6fr)_minmax(0,6fr)]">
      <aside className="relative hidden flex-col justify-between overflow-hidden border-r border-line bg-surface/70 px-12 py-12 lg:flex xl:px-16">
        <div
          className="pointer-events-none absolute -top-40 -left-40 h-[30rem] w-[30rem] rounded-full bg-accent/10 blur-3xl"
          aria-hidden="true"
        />
        <Logo inverted />

        <div className="relative max-w-lg">
          <h2 className="font-serif text-[2.75rem] leading-[1.12] text-fg">
            Where did last month’s money go?
          </h2>
          <p className="mt-5 text-[17px] leading-relaxed text-fg-muted">
            Most of us only find out when the balance is lower than expected. Expense Tracker
            shows you where your money goes, so you can decide where it should go next.
          </p>

          <ul className="mt-10 space-y-6">
            {REASONS.map((reason) => (
              <li key={reason.title} className="flex gap-4">
                <Icon>{reason.icon}</Icon>
                <div>
                  <p className="font-serif text-lg text-fg">{reason.title}</p>
                  <p className="mt-1 text-[15px] leading-relaxed text-fg-muted">{reason.text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <p className="relative text-sm text-fg-subtle">
          Built for students and employees managing their own money.
        </p>
      </aside>

      <main className="flex min-h-screen items-center justify-center px-5 py-10 sm:px-10 lg:min-h-0">
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden">
            <Logo />
            <p className="mt-4 text-[15px] text-fg-muted">
              See where your money goes, stay inside your budgets and save with a plan.
            </p>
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
