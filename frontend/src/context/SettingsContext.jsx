import { createContext, useContext, useMemo, useState } from 'react'

const SettingsContext = createContext(null)

const DEFAULTS = {
  llmProvider: '', // empty = use server .env default
  voiceRate: 1,
  voicePitch: 1,
  voiceVolume: 1,
  voiceURI: '',
  muted: false,
  continuousListening: false,
  language: 'en-US',
  defaultDifficulty: 'medium',
  preferredIndustry: '',
}

function load() {
  try {
    return { ...DEFAULTS, ...JSON.parse(localStorage.getItem('app_settings') || '{}') }
  } catch {
    return DEFAULTS
  }
}

export function SettingsProvider({ children }) {
  const [settings, setSettingsState] = useState(load)

  const setSettings = (patch) => {
    setSettingsState((prev) => {
      const next = { ...prev, ...patch }
      localStorage.setItem('app_settings', JSON.stringify(next))
      return next
    })
  }

  const value = useMemo(() => ({ settings, setSettings }), [settings])
  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>
}

export function useSettings() {
  const ctx = useContext(SettingsContext)
  if (!ctx) throw new Error('useSettings must be used within SettingsProvider')
  return ctx
}
