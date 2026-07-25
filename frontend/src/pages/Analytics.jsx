import { motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getAnalytics, getLeaderboard } from '../api/client'
import { useAuth } from '../context/AuthContext'

export default function Analytics() {
  const { isAuthenticated } = useAuth()
  const [data, setData] = useState(null)
  const [board, setBoard] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([getAnalytics(), getLeaderboard()])
      .then(([a, l]) => {
        setData(a)
        setBoard(l.leaderboard || [])
      })
      .catch((err) => setError(err.message))
  }, [])

  if (error) {
    return <main className="mx-auto max-w-5xl px-4 py-10 text-[var(--danger)]">{error}</main>
  }
  if (!data) {
    return (
      <main className="mx-auto max-w-5xl px-4 py-10">
        <div className="glass h-40 animate-pulse rounded-3xl" />
      </main>
    )
  }

  const cards = [
    ['Total calls', data.total_calls],
    ['Practice streak', `${data.practice_streak}d`],
    ['Total score', data.total_score],
    ['Average score', data.average_score],
  ]

  return (
    <main className="mx-auto max-w-5xl px-4 pb-16">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">Practice dashboard</h1>
          <p className="text-sm text-[var(--muted)]">
            {isAuthenticated
              ? 'Your personal analytics'
              : 'Global demo analytics — sign up to track your own streak'}
          </p>
        </div>
        <Link to="/" className="glass rounded-2xl px-4 py-2 text-sm font-semibold">
          New call
        </Link>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map(([label, value]) => (
          <motion.div
            key={label}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            className="glass rounded-3xl p-4"
          >
            <div className="text-xs uppercase tracking-wider text-[var(--muted)]">{label}</div>
            <div className="mt-2 text-3xl font-bold text-[var(--brand)]">{value}</div>
          </motion.div>
        ))}
      </div>

      <section className="glass mt-6 rounded-3xl p-5">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-[var(--muted)]">
          Improvement graph
        </h2>
        <div className="flex h-40 items-end gap-2">
          {(data.improvement_graph || []).map((p) => (
            <div key={p.session_id} className="flex flex-1 flex-col items-center gap-1">
              <div
                className="w-full rounded-t-lg bg-gradient-to-t from-[var(--brand)] to-[var(--brand-2)]"
                style={{ height: `${Math.max(8, p.overall)}%` }}
                title={`${p.overall}`}
              />
              <span className="text-[10px] text-[var(--muted)]">{Math.round(p.overall)}</span>
            </div>
          ))}
          {(data.improvement_graph || []).length === 0 && (
            <p className="text-sm text-[var(--muted)]">Complete scored calls to see progress.</p>
          )}
        </div>
      </section>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <section className="glass rounded-3xl p-5">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[var(--muted)]">
            Weekly analytics
          </h2>
          <ul className="space-y-2 text-sm">
            {(data.weekly_analytics || []).map((w) => (
              <li key={w.week} className="flex justify-between">
                <span>{w.week}</span>
                <span className="text-[var(--muted)]">
                  avg {w.avg_score} · {w.calls} calls
                </span>
              </li>
            ))}
            {!data.weekly_analytics?.length && <li className="text-[var(--muted)]">No data yet</li>}
          </ul>
        </section>
        <section className="glass rounded-3xl p-5">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[var(--muted)]">
            Leaderboard
          </h2>
          <ul className="space-y-2 text-sm">
            {board.map((row, i) => (
              <li key={row.user_id} className="flex justify-between">
                <span>
                  #{i + 1} {row.name}
                </span>
                <span className="text-[var(--muted)]">
                  {row.avg_score} avg · {row.calls} calls
                </span>
              </li>
            ))}
            {!board.length && (
              <li className="text-[var(--muted)]">Sign up and score calls to appear here.</li>
            )}
          </ul>
        </section>
      </div>

      <section className="glass mt-6 rounded-3xl p-5">
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[var(--muted)]">
          Recent sessions
        </h2>
        <div className="space-y-2">
          {(data.recent_sessions || []).map((s) => (
            <div
              key={s.session_id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[var(--border)] px-4 py-3 text-sm"
            >
              <span>
                {s.persona_id} · {s.difficulty}
              </span>
              <span className="text-[var(--muted)]">
                {s.overall != null ? `${s.overall}/100` : s.status} · {s.messages} msgs
              </span>
            </div>
          ))}
        </div>
      </section>
    </main>
  )
}
