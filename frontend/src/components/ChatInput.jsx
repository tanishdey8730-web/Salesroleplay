import { useState } from 'react'
import { FiSend } from 'react-icons/fi'

export default function ChatInput({ onSend, disabled }) {
  const [text, setText] = useState('')

  const submit = (e) => {
    e.preventDefault()
    const value = text.trim()
    if (!value || disabled) return
    onSend(value)
    setText('')
  }

  return (
    <form onSubmit={submit} className="glass mt-3 flex items-end gap-2 rounded-3xl p-2">
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={2}
        placeholder="Type your sales message…"
        className="min-h-[56px] flex-1 resize-none rounded-2xl border-0 bg-transparent px-3 py-3 text-sm text-[var(--text)] outline-none placeholder:text-[var(--muted)]"
        disabled={disabled}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault()
            submit(e)
          }
        }}
      />
      <button
        type="submit"
        disabled={disabled || !text.trim()}
        className="inline-flex items-center gap-2 rounded-2xl bg-[var(--brand)] px-4 py-3 text-sm font-semibold text-white transition enabled:hover:brightness-110 disabled:opacity-40"
      >
        <FiSend />
        Send
      </button>
    </form>
  )
}
