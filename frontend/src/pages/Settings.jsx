import { useEffect, useState } from 'react'
import { getConfig } from '../api/client'
import { useSettings } from '../context/SettingsContext'
import { useTheme } from '../context/ThemeContext'
import { useToast } from '../context/ToastContext'

export default function Settings() {
  const { settings, setSettings } = useSettings()
  const { theme, setTheme } = useTheme()
  const { push } = useToast()
  const [config, setConfig] = useState(null)
  const [voices, setVoices] = useState([])

  useEffect(() => {
    getConfig().then(setConfig).catch(() => {})
    const load = () => setVoices(window.speechSynthesis?.getVoices?.() || [])
    load()
    if (window.speechSynthesis) window.speechSynthesis.onvoiceschanged = load
  }, [])

  const save = (patch) => {
    setSettings(patch)
    push('Settings saved')
  }

  return (
    <main className="mx-auto max-w-3xl px-4 pb-16">
      <h1 className="mb-2 text-3xl font-bold">Settings</h1>
      <p className="mb-6 text-sm text-[var(--muted)]">
        API keys stay on the server (.env). Here you pick provider preference and voice UX.
      </p>

      <section className="glass mb-4 space-y-4 rounded-3xl p-5">
        <h2 className="font-semibold">AI provider</h2>
        <select
          className="glass w-full rounded-2xl px-4 py-3 text-sm"
          value={settings.llmProvider}
          onChange={(e) => save({ llmProvider: e.target.value })}
        >
          <option value="">Server default ({config?.llm_provider || '…'})</option>
          {(config?.supported_providers || ['mock', 'openai', 'gemini', 'groq', 'openrouter', 'anthropic']).map(
            (p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ),
          )}
        </select>
        <p className="text-xs text-[var(--muted)]">
          Keys present: OpenAI {config?.openai_key_present ? '✓' : '✗'} · Gemini{' '}
          {config?.gemini_key_present ? '✓' : '✗'} · Groq {config?.groq_key_present ? '✓' : '✗'} ·
          OpenRouter {config?.openrouter_key_present ? '✓' : '✗'}
        </p>
      </section>

      <section className="glass mb-4 space-y-4 rounded-3xl p-5">
        <h2 className="font-semibold">Voice</h2>
        <label className="block text-sm">
          Voice
          <select
            className="glass mt-1 w-full rounded-2xl px-4 py-3 text-sm"
            value={settings.voiceURI}
            onChange={(e) => save({ voiceURI: e.target.value })}
          >
            <option value="">Browser default</option>
            {voices.map((v) => (
              <option key={v.voiceURI} value={v.voiceURI}>
                {v.name} ({v.lang})
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          Speed ({settings.voiceRate.toFixed(1)}x)
          <input
            type="range"
            min="0.7"
            max="1.4"
            step="0.1"
            value={settings.voiceRate}
            onChange={(e) => save({ voiceRate: Number(e.target.value) })}
            className="mt-1 w-full"
          />
        </label>
        <label className="block text-sm">
          Volume ({Math.round(settings.voiceVolume * 100)}%)
          <input
            type="range"
            min="0"
            max="1"
            step="0.05"
            value={settings.voiceVolume}
            onChange={(e) => save({ voiceVolume: Number(e.target.value) })}
            className="mt-1 w-full"
          />
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={settings.muted}
            onChange={(e) => save({ muted: e.target.checked })}
          />
          Mute TTS
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={settings.continuousListening}
            onChange={(e) => save({ continuousListening: e.target.checked })}
          />
          Continuous listening (auto re-open mic after reply)
        </label>
      </section>

      <section className="glass space-y-4 rounded-3xl p-5">
        <h2 className="font-semibold">Practice defaults</h2>
        <label className="block text-sm">
          Theme
          <select
            className="glass mt-1 w-full rounded-2xl px-4 py-3 text-sm"
            value={theme}
            onChange={(e) => setTheme(e.target.value)}
          >
            <option value="light">Light</option>
            <option value="dark">Dark</option>
          </select>
        </label>
        <label className="block text-sm">
          Default difficulty
          <select
            className="glass mt-1 w-full rounded-2xl px-4 py-3 text-sm"
            value={settings.defaultDifficulty}
            onChange={(e) => save({ defaultDifficulty: e.target.value })}
          >
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
        </label>
        <label className="block text-sm">
          Preferred industry filter
          <input
            className="glass mt-1 w-full rounded-2xl px-4 py-3 text-sm"
            placeholder="e.g. SaaS, Healthcare"
            value={settings.preferredIndustry}
            onChange={(e) => save({ preferredIndustry: e.target.value })}
          />
        </label>
      </section>
    </main>
  )
}
