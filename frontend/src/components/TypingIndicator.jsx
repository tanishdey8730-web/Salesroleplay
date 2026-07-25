import { motion } from 'framer-motion'

export default function TypingIndicator({ label = 'Customer is typing' }) {
  return (
    <div className="flex items-center gap-2 text-sm text-[var(--muted)]">
      <span>{label}</span>
      <span className="flex gap-1">
        {[0, 1, 2].map((i) => (
          <motion.span
            key={i}
            className="h-1.5 w-1.5 rounded-full bg-[var(--brand)]"
            animate={{ y: [0, -4, 0], opacity: [0.4, 1, 0.4] }}
            transition={{ duration: 0.8, repeat: Infinity, delay: i * 0.15 }}
          />
        ))}
      </span>
    </div>
  )
}
