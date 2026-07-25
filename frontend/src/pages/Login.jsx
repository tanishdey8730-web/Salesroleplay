import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { forgotPassword } from '../api/client'

export default function Login() {
  const { login } = useAuth()
  const { push } = useToast()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)

  const onSubmit = async (e) => {
    e.preventDefault()
    setBusy(true)
    try {
      await login(email, password)
      push('Welcome back!')
      navigate('/')
    } catch (err) {
      push(err.message || 'Login failed', 'error')
    } finally {
      setBusy(false)
    }
  }

  const onForgot = async () => {
    if (!email) {
      push('Enter your email first', 'error')
      return
    }
    try {
      const res = await forgotPassword(email)
      push(res.message || 'Check your email')
    } catch (err) {
      push(err.message, 'error')
    }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-12">
      <div className="glass-strong rounded-3xl p-6">
        <h1 className="text-2xl font-bold">Log in</h1>
        <p className="mt-1 text-sm text-[var(--muted)]">Optional — guest practice still works.</p>
        <form onSubmit={onSubmit} className="mt-6 space-y-3">
          <input
            className="glass w-full rounded-2xl px-4 py-3 text-sm outline-none"
            placeholder="Email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <input
            className="glass w-full rounded-2xl px-4 py-3 text-sm outline-none"
            placeholder="Password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-2xl bg-[var(--brand)] py-3 text-sm font-semibold text-white disabled:opacity-50"
          >
            {busy ? 'Signing in…' : 'Log in'}
          </button>
        </form>
        <div className="mt-4 flex justify-between text-sm">
          <button type="button" className="text-[var(--muted)] underline" onClick={onForgot}>
            Forgot password
          </button>
          <Link to="/signup" className="text-[var(--brand)]">
            Sign up
          </Link>
        </div>
      </div>
    </main>
  )
}
