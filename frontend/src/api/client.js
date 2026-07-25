import axios from 'axios'

// Same-origin '/api' by default: in production Vercel routes it to the FastAPI
// serverless function; in dev, Vite proxies it to the local backend (see
// vite.config.js). Override with VITE_API_URL to point at a remote backend.
const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  timeout: 45000,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  console.debug('[api] →', config.method?.toUpperCase(), config.url)
  return config
})

api.interceptors.response.use(
  (res) => {
    console.debug('[api] ←', res.status, res.config.url)
    return res
  },
  (error) => {
    const timedOut = error.code === 'ECONNABORTED'
    const detail = timedOut
      ? 'The request timed out. Please try again.'
      : error.response?.data?.detail || error.message || 'Something went wrong.'
    const code = timedOut ? 'timeout' : error.response?.data?.code || 'network_error'
    console.error('[api] ✖', code, error.config?.url, detail)
    const err = new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
    err.code = code
    err.status = error.response?.status
    return Promise.reject(err)
  },
)

export async function getHealth() {
  const { data } = await api.get('/health')
  return data
}

export async function getConfig() {
  const { data } = await api.get('/config')
  return data
}

export async function getPersonas() {
  const { data } = await api.get('/personas')
  // Always return a stable shape so callers never .map() the raw object.
  const personas = Array.isArray(data)
    ? data
    : Array.isArray(data?.personas)
      ? data.personas
      : Array.isArray(data?.data)
        ? data.data
        : []
  const industries = Array.isArray(data?.industries)
    ? data.industries
    : [...new Set(personas.map((p) => p?.industry).filter(Boolean))]
  return { personas, industries }
}

export async function sendChat({ sessionId, personaId, difficulty, message, industry, provider }) {
  const { data } = await api.post('/chat', {
    session_id: sessionId || null,
    persona_id: personaId,
    difficulty,
    message,
    industry: industry || null,
    provider: provider || null,
  })
  return data
}

export async function sendVoice({ sessionId, personaId, difficulty, audioBlob }) {
  const form = new FormData()
  form.append('audio', audioBlob, 'speech.webm')
  form.append('persona_id', personaId)
  form.append('difficulty', difficulty)
  if (sessionId) form.append('session_id', sessionId)
  const { data } = await api.post('/voice', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function scoreSession(sessionId) {
  const { data } = await api.post('/score', { session_id: sessionId })
  return data
}

export async function resetSession(sessionId) {
  const { data } = await api.post('/reset', { session_id: sessionId })
  return data
}

export async function signup({ email, password, name }) {
  const { data } = await api.post('/auth/signup', { email, password, name })
  return data
}

export async function login({ email, password }) {
  const { data } = await api.post('/auth/login', { email, password })
  return data
}

export async function me() {
  const { data } = await api.get('/auth/me')
  return data
}

export async function forgotPassword(email) {
  const { data } = await api.post('/auth/forgot-password', { email })
  return data
}

export async function getAnalytics() {
  const { data } = await api.get('/analytics/summary')
  return data
}

export async function getLeaderboard() {
  const { data } = await api.get('/analytics/leaderboard')
  return data
}

export function pdfReportUrl(sessionId) {
  return `${api.defaults.baseURL}/sessions/${sessionId}/report.pdf`
}

export default api
