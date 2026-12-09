// Placeholders with the same shape as the content, shown until the data arrives.
export function Bone({ className = '', style }) {
  return <div style={style} className={`animate-pulse rounded-md bg-surface-2 motion-reduce:animate-none ${className}`} aria-hidden="true" />
}

export function CardSkeleton({ className = '', lines = 3, tall = false }) {
  return (
    <div className={`panel rounded-2xl p-5 ${className}`} aria-hidden="true">
      <Bone className="h-5 w-40" />
      <Bone className="mt-2 h-3 w-24" />
      {tall ? <Bone className="mt-5 h-48 w-full" /> : null}
      {Array.from({ length: lines }, (_, i) => (
        <Bone key={i} className={`mt-3 h-3 ${i % 2 ? 'w-2/3' : 'w-full'}`} />
      ))}
    </div>
  )
}

export function SummarySkeleton() {
  return (
    <div className="grid gap-4 sm:grid-cols-3" aria-hidden="true">
      {[0, 1, 2].map((i) => (
        <div key={i} className="panel rounded-2xl p-5">
          <Bone className="h-3 w-20" />
          <Bone className="mt-3 h-7 w-32" />
        </div>
      ))}
    </div>
  )
}

// The whole Overview while it loads: the same layout, so nothing jumps when it fills in.
export function OverviewSkeleton() {
  return (
    <div className="space-y-6" role="status" aria-label="Loading your dashboard">
      <SummarySkeleton />
      <CardSkeleton lines={2} />
      <div className="grid gap-6 lg:grid-cols-2">
        <CardSkeleton tall lines={2} />
        <CardSkeleton tall lines={1} />
        <CardSkeleton lines={3} />
        <CardSkeleton lines={3} />
      </div>
    </div>
  )
}

// Shown while the dashboard's own code downloads: header, tabs and the Overview shape.
export function DashboardShellSkeleton() {
  return (
    <div className="min-h-screen">
      <header className="border-b border-line">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <Bone className="h-9 w-44" />
          <Bone className="h-8 w-40" />
        </div>
        <div className="mx-auto flex max-w-5xl gap-3 px-6 pb-3">
          {[64, 72, 64, 64, 56, 40].map((w, i) => (
            <Bone key={i} className="h-4" style={{ width: w }} />
          ))}
        </div>
      </header>
      <main className="mx-auto max-w-5xl p-6">
        <OverviewSkeleton />
      </main>
    </div>
  )
}
