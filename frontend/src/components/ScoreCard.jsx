import { motion } from 'framer-motion'

const METRICS = [
  ['communication', 'Communication'],
  ['confidence', 'Confidence'],
  ['objection_handling', 'Objection Handling'],
  ['persuasion', 'Persuasion'],
  ['listening_skills', 'Listening'],
  ['closing_skills', 'Closing'],
  ['professionalism', 'Professionalism'],
  ['empathy', 'Empathy'],
  ['product_knowledge', 'Product Knowledge'],
  ['rapport_building', 'Rapport'],
  ['speaking_pace', 'Speaking Pace'],
]

export default function ScoreCard({ score }) {
  return (
    <div className="grid gap-4 lg:grid-cols-[240px_1fr]">
      <motion.div
        initial={{ scale: 0.95, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        className="glass flex flex-col items-center justify-center rounded-3xl p-6 text-center"
      >
        <div className="text-xs uppercase tracking-[0.2em] text-[var(--muted)]">Overall</div>
        <div className="mt-2 text-5xl font-bold text-[var(--brand)]">{Math.round(score.overall)}</div>
        <div className="text-sm text-[var(--muted)]">/ 100</div>
        <p className="mt-4 text-sm text-[var(--muted)]">{score.summary}</p>
      </motion.div>

      <div className="glass rounded-3xl p-5">
        <h3 className="mb-4 text-sm font-semibold uppercase tracking-wider text-[var(--muted)]">
          Performance breakdown
        </h3>
        <div className="space-y-3">
          {METRICS.map(([key, label]) => {
            const value = Number(score[key] || 0)
            return (
              <div key={key}>
                <div className="mb-1 flex justify-between text-xs">
                  <span>{label}</span>
                  <span className="text-[var(--muted)]">{value}</span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-[color-mix(in_oklab,var(--muted)_20%,transparent)]">
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${value}%` }}
                    transition={{ duration: 0.7 }}
                    className="h-full rounded-full bg-gradient-to-r from-[var(--brand)] to-[var(--brand-2)]"
                  />
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
