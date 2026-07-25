import { motion } from 'framer-motion'

export default function PersonaCard({ persona, selected, onSelect }) {
  return (
    <motion.button
      type="button"
      layout
      whileHover={{ y: -3 }}
      whileTap={{ scale: 0.99 }}
      onClick={() => onSelect(persona)}
      className={`rounded-3xl border p-4 text-left transition ${
        selected
          ? 'border-[var(--brand)] bg-[color-mix(in_oklab,var(--brand)_12%,transparent)]'
          : 'glass border-[var(--border)]'
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold">{persona.name}</h3>
          <p className="mt-1 text-xs text-[var(--muted)]">
            {persona.industry} · {persona.company_size}
          </p>
        </div>
        <span className="rounded-full bg-[color-mix(in_oklab,var(--brand-2)_18%,transparent)] px-2 py-1 text-[10px] font-semibold uppercase tracking-wide text-[var(--brand-2)]">
          {Math.round((persona.purchase_probability || 0) * 100)}% intent
        </span>
      </div>
      <p className="mt-3 text-sm text-[var(--muted)]">{persona.tagline || persona.personality}</p>
      <p className="mt-2 text-xs text-[var(--muted)]">{persona.difficulty_hint}</p>
    </motion.button>
  )
}
