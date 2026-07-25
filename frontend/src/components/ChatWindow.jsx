import { motion } from 'framer-motion'
import { useEffect, useRef } from 'react'
import TypingIndicator from './TypingIndicator'

export default function ChatWindow({ messages, thinking }) {
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, thinking])

  return (
    <div className="glass flex h-[min(62vh,560px)] flex-col overflow-hidden rounded-3xl">
      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {messages.length === 0 && (
          <div className="rounded-2xl border border-dashed border-[var(--border)] p-6 text-center text-sm text-[var(--muted)]">
            Open with a strong discovery question or value statement. The customer will push back in character.
          </div>
        )}
        {messages.map((m, idx) => {
          const mine = m.role === 'salesperson'
          return (
            <motion.div
              key={`${idx}-${m.content.slice(0, 12)}`}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className={`flex ${mine ? 'justify-end' : 'justify-start'}`}
            >
              <div
                className={`max-w-[85%] rounded-3xl px-4 py-3 text-sm leading-relaxed ${
                  mine
                    ? 'rounded-br-md bg-[var(--brand)] text-white'
                    : 'glass-strong rounded-bl-md text-[var(--text)]'
                }`}
              >
                <div className="mb-1 text-[10px] uppercase tracking-wider opacity-70">
                  {mine ? 'You (Salesperson)' : 'Customer'}
                </div>
                {m.content}
              </div>
            </motion.div>
          )
        })}
        {thinking && (
          <div className="glass-strong inline-flex rounded-2xl px-4 py-3">
            <TypingIndicator label="Customer is thinking" />
          </div>
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
