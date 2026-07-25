import { createContext, useCallback, useContext, useMemo, useState } from 'react'

const SessionContext = createContext(null)

const empty = {
  sessionId: null,
  persona: null,
  difficulty: 'medium',
  industry: '',
  messages: [],
  score: null,
}

function loadInitial() {
  try {
    const raw = sessionStorage.getItem('roleplay_session')
    return raw ? { ...empty, ...JSON.parse(raw) } : empty
  } catch {
    return empty
  }
}

export function SessionProvider({ children }) {
  const [state, setState] = useState(loadInitial)

  const persist = useCallback((updater) => {
    setState((prev) => {
      const next = typeof updater === 'function' ? updater(prev) : updater
      sessionStorage.setItem('roleplay_session', JSON.stringify(next))
      return next
    })
  }, [])

  const value = useMemo(
    () => ({
      ...state,
      setSetup: ({ persona, difficulty, industry }) =>
        persist({ ...empty, persona, difficulty, industry: industry || persona?.industry || '' }),
      appendMessages: (msgs, sessionId) =>
        persist((prev) => ({
          ...prev,
          sessionId: sessionId || prev.sessionId,
          messages: [...prev.messages, ...msgs],
        })),
      setScore: (score) => persist((prev) => ({ ...prev, score })),
      resetLocal: () => {
        sessionStorage.removeItem('roleplay_session')
        setState(empty)
      },
    }),
    [state, persist],
  )

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}

export function useSession() {
  const ctx = useContext(SessionContext)
  if (!ctx) throw new Error('useSession must be used within SessionProvider')
  return ctx
}
