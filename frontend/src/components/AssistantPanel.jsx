import { useEffect, useRef, useState } from 'react'

const SUGGESTIONS = [
  'How much did I spend on food last month?',
  'What were my five biggest purchases this year?',
  'Am I on track with my budgets this month?',
  'What will I probably spend next month?',
]

// Plain words for the lookups the assistant made, shown under each answer.
const TOOL_NAMES = {
  spending_summary: 'spending summary',
  monthly_totals: 'monthly totals',
  find_expenses: 'expense search',
  budget_status: 'budgets',
  forecast_next_month: 'forecast',
  unusual_expenses: 'unusual expenses',
}

const MAX_HISTORY = 10

export default function AssistantPanel({ status, onAsk }) {
  const [turns, setTurns] = useState([])
  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [error, setError] = useState('')
  const endRef = useRef(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [turns, asking])

  if (!status) {
    return <div className="glass rounded-2xl p-8 text-center text-fg-subtle">Loading…</div>
  }

  if (!status.enabled) {
    return (
      <section className="glass max-w-2xl space-y-3 rounded-2xl p-6">
        <h2 className="font-serif text-2xl text-fg">Ask your data</h2>
        <p className="text-fg-muted">
          Ask questions about your spending in plain English, like “how much did I spend on takeaways
          in November?”, and get answers worked out from your own expenses.
        </p>
        <p className="text-sm text-fg-subtle">
          This isn’t switched on for this site yet. It needs an Anthropic API key on the server
          (<code className="text-fg-muted">ANTHROPIC_API_KEY</code>); see the README.
        </p>
      </section>
    )
  }

  async function send(text) {
    const asked = text.trim()
    if (!asked || asking) return
    const history = turns.slice(-MAX_HISTORY).map(({ role, content }) => ({ role, content }))
    setTurns((current) => [...current, { role: 'user', content: asked }])
    setQuestion('')
    setError('')
    setAsking(true)
    try {
      const result = await onAsk(asked, history)
      setTurns((current) => [
        ...current,
        { role: 'assistant', content: result.answer, tools: result.tools_used },
      ])
    } catch (err) {
      setError(err.message)
      setTurns((current) => current.slice(0, -1)) // take the unanswered question back
      setQuestion(asked)
    } finally {
      setAsking(false)
    }
  }

  return (
    <section className="glass flex flex-col rounded-2xl p-5 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-serif text-2xl text-fg">Ask your data</h2>
        <p className="text-xs text-fg-subtle">
          Answers come from your own expenses · up to {status.hourly_limit} questions an hour
        </p>
      </div>

      <div className="mt-4 min-h-64 space-y-4" aria-live="polite">
        {turns.length === 0 && (
          <div className="space-y-3">
            <p className="text-fg-muted">Try one of these, or ask your own question:</p>
            <div className="flex flex-wrap gap-2">
              {SUGGESTIONS.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => send(suggestion)}
                  className="rounded-full border border-line-strong bg-surface-2/60 px-3.5 py-1.5 text-sm text-fg-muted hover:border-accent/60 hover:text-fg focus-visible:ring-2 focus-visible:ring-accent/50 focus-visible:outline-none"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        )}

        {turns.map((turn, i) =>
          turn.role === 'user' ? (
            <p key={i} className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-accent/15 px-4 py-2.5 text-fg">
              {turn.content}
            </p>
          ) : (
            <div key={i} className="max-w-[90%]">
              <p className="whitespace-pre-line rounded-2xl rounded-bl-md border border-line bg-white/[0.04] px-4 py-3 leading-relaxed text-fg">
                {turn.content}
              </p>
              {turn.tools?.length > 0 && (
                <p className="mt-1 pl-1 text-xs text-fg-subtle">
                  Looked at: {[...new Set(turn.tools.map((t) => TOOL_NAMES[t.name] ?? t.name))].join(', ')}
                </p>
              )}
            </div>
          ),
        )}

        {asking && (
          <p className="w-fit rounded-2xl rounded-bl-md border border-line bg-white/[0.04] px-4 py-3 text-fg-subtle">
            Looking through your expenses…
          </p>
        )}
        <div ref={endRef} />
      </div>

      {error && (
        <p role="alert" className="mt-3 text-sm text-red-300">
          {error}
        </p>
      )}

      <form
        className="mt-4 flex gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          send(question)
        }}
      >
        <label htmlFor="assistant-question" className="sr-only">
          Your question
        </label>
        <input
          id="assistant-question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          maxLength={500}
          placeholder="Ask about your spending…"
          autoComplete="off"
          className="min-w-0 flex-1 rounded-lg border border-line-strong bg-surface-2/60 px-4 py-2.5 text-fg placeholder:text-fg-subtle focus:border-accent/70 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
        />
        <button
          type="submit"
          disabled={asking || !question.trim()}
          className="rounded-lg bg-accent px-5 py-2.5 font-medium text-accent-ink hover:bg-accent-strong disabled:opacity-50"
        >
          Ask
        </button>
      </form>
      <p className="mt-2 text-xs text-fg-subtle">
        Your question and the figures needed to answer it are sent to Anthropic’s Claude to write the
        answer. It reads your data but can’t change anything.
      </p>
    </section>
  )
}
