import { motion } from 'framer-motion'
import { FiDownload, FiFileText, FiRefreshCw } from 'react-icons/fi'
import { useNavigate } from 'react-router-dom'
import { pdfReportUrl, resetSession } from '../api/client'
import ScoreCard from '../components/ScoreCard'
import { useSession } from '../context/SessionContext'
import { downloadReport, formatDuration } from '../utils/report'

export default function Dashboard() {
  const navigate = useNavigate()
  const { score, sessionId, resetLocal } = useSession()

  if (!score) {
    navigate('/')
    return null
  }

  const onRestart = async () => {
    try {
      if (sessionId) await resetSession(sessionId)
    } catch {
      // Local reset still proceeds
    }
    resetLocal()
    navigate('/')
  }

  return (
    <main className="mx-auto w-full max-w-5xl px-4 pb-16">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">Performance dashboard</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Persona <strong>{score.persona_id}</strong> · {score.difficulty} ·{' '}
            {formatDuration(score.duration_seconds)} · {score.total_messages} messages
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => downloadReport(score)}
            className="glass inline-flex items-center gap-2 rounded-2xl px-4 py-2 text-sm font-semibold"
          >
            <FiDownload /> Download TXT
          </button>
          <a
            href={pdfReportUrl(score.session_id)}
            className="glass inline-flex items-center gap-2 rounded-2xl px-4 py-2 text-sm font-semibold no-underline"
            target="_blank"
            rel="noreferrer"
          >
            <FiFileText /> Download PDF
          </a>
          <button
            type="button"
            onClick={onRestart}
            className="inline-flex items-center gap-2 rounded-2xl bg-[var(--brand)] px-4 py-2 text-sm font-semibold text-white"
          >
            <FiRefreshCw /> Restart
          </button>
        </div>
      </div>

      <ScoreCard score={score} />

      <div className="mt-6 grid gap-4 md:grid-cols-2">
        <ListCard title="Strengths" items={score.strengths} tone="good" />
        <ListCard title="Weaknesses" items={score.weaknesses} tone="bad" />
        <ListCard title="Improvement suggestions" items={score.improvements} />
        <ListCard title="Recommended learning resources" items={score.learning_resources} />
      </div>

      <motion.section
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="glass mt-6 rounded-3xl p-5"
      >
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[var(--muted)]">
          Conversation transcript
        </h2>
        <div className="space-y-3">
          {(score.transcript || []).map((m, i) => (
            <div key={i} className="rounded-2xl border border-[var(--border)] px-4 py-3 text-sm">
              <div className="mb-1 text-[10px] uppercase tracking-wider text-[var(--muted)]">
                {m.role === 'salesperson' ? 'Salesperson' : 'Customer'}
              </div>
              {m.content}
            </div>
          ))}
        </div>
      </motion.section>
    </main>
  )
}

function ListCard({ title, items = [], tone }) {
  return (
    <div className="glass rounded-3xl p-5">
      <h3 className="text-sm font-semibold uppercase tracking-wider text-[var(--muted)]">{title}</h3>
      <ul className="mt-3 space-y-2 text-sm">
        {items.length === 0 && <li className="text-[var(--muted)]">No items</li>}
        {items.map((item) => (
          <li key={item} className="flex gap-2">
            <span
              className={
                tone === 'good'
                  ? 'text-[var(--brand)]'
                  : tone === 'bad'
                    ? 'text-[var(--danger)]'
                    : 'text-[var(--brand-2)]'
              }
            >
              •
            </span>
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
