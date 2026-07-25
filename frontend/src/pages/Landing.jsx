import { motion } from 'framer-motion'
import { useEffect, useMemo, useState } from 'react'
import { FiArrowRight, FiLoader, FiMic, FiRefreshCw } from 'react-icons/fi'
import { useNavigate } from 'react-router-dom'
import { getPersonas } from '../api/client'
import DifficultySelector from '../components/DifficultySelector'
import PersonaCard from '../components/PersonaCard'
import { useSession } from '../context/SessionContext'
import { useSettings } from '../context/SettingsContext'
import { normalizeIndustries, normalizePersonaList } from '../utils/personas'

export default function Landing() {
  const navigate = useNavigate()
  const { setSetup } = useSession()
  const { settings } = useSettings()
  const [personas, setPersonas] = useState([])
  const [industries, setIndustries] = useState([])
  const [industry, setIndustry] = useState(settings.preferredIndustry || '')
  const [persona, setPersona] = useState(null)
  const [difficulty, setDifficulty] = useState(settings.defaultDifficulty || 'medium')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadPersonas = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await getPersonas()
      // Defensive: never store a non-array in state (prevents .map crashes).
      const personaList = Array.isArray(data)
        ? data
        : Array.isArray(data?.personas)
          ? data.personas
          : Array.isArray(data?.data)
            ? data.data
            : normalizePersonaList(data)

      const industryList = normalizeIndustries(data, personaList)

      setPersonas(personaList)
      setIndustries(Array.isArray(industryList) ? industryList : [])
      setPersona(personaList[0] || null)
      if (!personaList.length) {
        setError('No personas were returned. Check the backend /personas endpoint.')
      }
    } catch (err) {
      setPersonas([])
      setIndustries([])
      setPersona(null)
      setError(err.message || 'Failed to load personas. Is the backend running?')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadPersonas()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Always derive a safe array before any .map / .filter
  const personaList = Array.isArray(personas)
    ? personas
    : Array.isArray(personas?.data)
      ? personas.data
      : Array.isArray(personas?.personas)
        ? personas.personas
        : []

  const industryList = Array.isArray(industries) ? industries : []

  const filtered = useMemo(() => {
    if (!industry) return personaList
    const needle = industry.toLowerCase()
    return personaList.filter((p) => p?.industry?.toLowerCase().includes(needle))
  }, [personaList, industry])

  useEffect(() => {
    if (filtered.length && !filtered.find((p) => p.id === persona?.id)) {
      setPersona(filtered[0])
    }
  }, [filtered, persona])

  const start = (mode) => {
    if (!persona) return
    setSetup({ persona, difficulty, industry: persona.industry })
    navigate(mode === 'voice' ? '/voice' : '/chat')
  }

  return (
    <main className="mx-auto w-full max-w-6xl px-4 pb-16">
      <section className="grid items-center gap-8 py-8 lg:grid-cols-[1.1fr_0.9fr]">
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
          <p className="text-sm font-semibold uppercase tracking-[0.22em] text-[var(--brand)]">
            Automation Engineer Assignment
          </p>
          <h1 className="mt-3 text-4xl font-bold leading-tight tracking-tight sm:text-5xl">
            AI Sales Roleplay Chatbot
          </h1>
          <p className="mt-4 max-w-xl text-base leading-relaxed text-[var(--muted)]">
            Practice real sales conversations against configurable customer personas. The AI stays in
            character, raises objections, negotiates, and scores your performance when you finish.
          </p>
          <div className="mt-6 flex flex-wrap gap-3 text-xs text-[var(--muted)]">
            <span className="glass rounded-full px-3 py-1">Prompt-engineered personas</span>
            <span className="glass rounded-full px-3 py-1">Conversation memory</span>
            <span className="glass rounded-full px-3 py-1">Structured scoring</span>
          </div>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, scale: 0.98 }}
          animate={{ opacity: 1, scale: 1 }}
          className="glass-strong rounded-[2rem] p-6"
        >
          <h2 className="text-lg font-semibold">Conversation setup</h2>
          <p className="mt-1 text-sm text-[var(--muted)]">Choose difficulty, then a customer persona.</p>

          <div className="mt-5">
            <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--muted)]">
              Difficulty
            </div>
            <DifficultySelector value={difficulty} onChange={setDifficulty} />
          </div>

          <div className="mt-4">
            <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--muted)]">
              Industry filter
            </div>
            <select
              className="glass w-full rounded-2xl px-4 py-3 text-sm"
              value={industry}
              onChange={(e) => setIndustry(e.target.value)}
              disabled={loading || Boolean(error)}
            >
              <option value="">All industries</option>
              {industryList.map((i) => (
                <option key={i} value={i}>
                  {i}
                </option>
              ))}
            </select>
          </div>

          <div className="mt-6 grid gap-3 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => start('voice')}
              disabled={!persona || loading || Boolean(error)}
              className="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-[var(--brand)] px-4 py-3 text-sm font-semibold text-white transition enabled:hover:brightness-110 disabled:opacity-50"
            >
              <FiMic /> Start Voice Call
            </button>
            <button
              type="button"
              onClick={() => start('chat')}
              disabled={!persona || loading || Boolean(error)}
              className="glass inline-flex w-full items-center justify-center gap-2 rounded-2xl px-4 py-3 text-sm font-semibold transition enabled:hover:brightness-110 disabled:opacity-50"
            >
              Text Chat <FiArrowRight />
            </button>
          </div>
          {error && (
            <div className="mt-3 flex flex-wrap items-center gap-3 text-sm text-[var(--danger)]">
              <span>{error}</span>
              <button
                type="button"
                onClick={loadPersonas}
                className="inline-flex items-center gap-1 rounded-xl border border-[var(--border)] px-3 py-1 font-semibold text-[var(--text)]"
              >
                <FiRefreshCw size={14} /> Retry
              </button>
            </div>
          )}
        </motion.div>
      </section>

      <section className="mt-4">
        <div className="mb-4 flex items-end justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold">Customer personas</h2>
            <p className="text-sm text-[var(--muted)]">
              Each persona injects industry, goals, and objections into the prompt.
            </p>
          </div>
        </div>

        {loading && (
          <div className="glass flex items-center gap-2 rounded-3xl p-6 text-[var(--muted)]">
            <FiLoader className="animate-spin" /> Loading personas…
          </div>
        )}

        {!loading && error && (
          <div className="glass rounded-3xl border border-[var(--danger)] p-6 text-sm">
            <p className="text-[var(--danger)]">{error}</p>
            <button
              type="button"
              onClick={loadPersonas}
              className="mt-3 inline-flex items-center gap-2 rounded-2xl bg-[var(--brand)] px-4 py-2 text-white"
            >
              <FiRefreshCw /> Retry loading
            </button>
          </div>
        )}

        {!loading && !error && filtered.length === 0 && (
          <div className="glass rounded-3xl p-6 text-sm text-[var(--muted)]">
            No personas match this industry filter. Clear the filter or add persona JSON files.
          </div>
        )}

        {!loading && !error && filtered.length > 0 && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {filtered.map((p) => (
              <PersonaCard
                key={p.id}
                persona={p}
                selected={persona?.id === p.id}
                onSelect={setPersona}
              />
            ))}
          </div>
        )}
      </section>
    </main>
  )
}
