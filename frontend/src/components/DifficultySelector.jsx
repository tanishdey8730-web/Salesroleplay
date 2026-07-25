import { motion } from 'framer-motion'

const levels = [
  { id: 'easy', label: 'Easy', blurb: 'Interested buyer, light pushback' },
  { id: 'medium', label: 'Medium', blurb: 'Real objections & negotiation' },
  { id: 'hard', label: 'Hard', blurb: 'Tough, skeptical, high pressure' },
]

export default function DifficultySelector({ value, onChange }) {
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      {levels.map((level) => {
        const active = value === level.id
        return (
          <motion.button
            key={level.id}
            type="button"
            whileHover={{ y: -2 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => onChange(level.id)}
            className={`rounded-2xl border px-4 py-3 text-left transition ${
              active
                ? 'border-[var(--brand)] bg-[color-mix(in_oklab,var(--brand)_14%,transparent)]'
                : 'glass border-[var(--border)]'
            }`}
          >
            <div className="font-semibold">{level.label}</div>
            <div className="mt-1 text-xs text-[var(--muted)]">{level.blurb}</div>
          </motion.button>
        )
      })}
    </div>
  )
}
