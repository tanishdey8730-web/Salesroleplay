import { useState } from 'react'
import { FiFlag } from 'react-icons/fi'
import { useNavigate } from 'react-router-dom'
import { scoreSession, sendChat } from '../api/client'
import ChatInput from '../components/ChatInput'
import ChatWindow from '../components/ChatWindow'
import { useSession } from '../context/SessionContext'
import { useSettings } from '../context/SettingsContext'

const MODE_LABEL = {
  customer: 'Customer roleplay',
  sales_coach: 'Sales coach',
  product_expert: 'Product expert',
  interview_coach: 'Interview coach',
}

export default function Chat() {
  const navigate = useNavigate()
  const { persona, difficulty, sessionId, messages, appendMessages, setScore } = useSession()
  const { settings } = useSettings()
  const [thinking, setThinking] = useState(false)
  const [ending, setEnding] = useState(false)
  const [error, setError] = useState('')
  const [mode, setMode] = useState('customer')

  if (!persona) {
    navigate('/')
    return null
  }

  const onSend = async (text) => {
    setError('')
    appendMessages([{ role: 'salesperson', content: text }], sessionId)
    setThinking(true)
    try {
      const data = await sendChat({
        sessionId,
        personaId: persona.id,
        difficulty,
        message: text,
        provider: settings.llmProvider || null,
      })
      if (data.mode) setMode(data.mode)
      appendMessages([{ role: 'customer', content: data.reply }], data.session_id)
    } catch (err) {
      const msg =
        err.code === 'missing_api_key'
          ? 'OpenAI API key is missing. Add OPENAI_API_KEY to your .env and restart the backend.'
          : err.code === 'invalid_api_key'
            ? 'OpenAI API key is invalid. Check OPENAI_API_KEY in .env.'
            : err.message || 'Failed to get a reply'
      setError(msg)
    } finally {
      setThinking(false)
    }
  }

  const onEnd = async () => {
    if (!sessionId) {
      setError('Send at least one message before ending the conversation.')
      return
    }
    setEnding(true)
    setError('')
    try {
      const report = await scoreSession(sessionId)
      setScore(report)
      navigate('/dashboard')
    } catch (err) {
      setError(err.message || 'Failed to score conversation')
    } finally {
      setEnding(false)
    }
  }

  return (
    <main className="mx-auto w-full max-w-4xl px-4 pb-16">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Live roleplay</h1>
          <p className="text-sm text-[var(--muted)]">
            vs {persona.name} · {difficulty} · {persona.industry}
          </p>
          <div className="mt-2 inline-flex rounded-full bg-[color-mix(in_oklab,var(--brand-2)_16%,transparent)] px-3 py-1 text-[10px] uppercase tracking-wider text-[var(--brand-2)]">
            Mode: {MODE_LABEL[mode] || mode}
          </div>
        </div>
        <button
          type="button"
          onClick={onEnd}
          disabled={ending || thinking}
          className="inline-flex items-center gap-2 rounded-2xl border border-[var(--danger)] px-4 py-2 text-sm font-semibold text-[var(--danger)] transition hover:bg-[color-mix(in_oklab,var(--danger)_10%,transparent)] disabled:opacity-50"
        >
          <FiFlag />
          {ending ? 'Scoring…' : 'End Conversation'}
        </button>
      </div>

      <ChatWindow messages={messages} thinking={thinking || ending} />
      <ChatInput onSend={onSend} disabled={thinking || ending} />
      {error && <p className="mt-3 text-sm text-[var(--danger)]">{error}</p>}
      <p className="mt-2 text-xs text-[var(--muted)]">
        Tip: ask for coaching tips, product explanations, or a mock interview — the AI switches modes
        automatically. Say “back to roleplay” to return to the customer.
      </p>
    </main>
  )
}
