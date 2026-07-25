import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

export default function Signup() {
  const { signup } = useAuth()
  const { push } = useToast()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)

  const onSubmit = async (e) => {
    e.preventDefault()
    setBusy(true)
    try {
      await signup(email, password, name)
      push('Account created')
      navigate('/')
    } catch (err) {
      push(err.message || 'Signup failed', 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-12">
      <div className="glass-strong rounded-3xl p-6">
        <h1 className="text-2xl font-bold">Create account</h1>
        <p className="mt-1 text-sm text-[var(--muted)]">Save sessions and unlock analytics.</p>
        <form onSubmit={onSubmit} className="mt-6 space-y-3">
          <input
            className="glass w-full rounded-2xl px-4 py-3 text-sm outline-none"
            placeholder="Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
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
            placeholder="Password (min 6)"
            type="password"
            minLength={6}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-2xl bg-[var(--brand)] py-3 text-sm font-semibold text-white disabled:opacity-50"
          >
            {busy ? 'Creating…' : 'Sign up'}
          </button>
        </form>
        <p className="mt-4 text-sm text-[var(--muted)]">
          Already have an account?{' '}
          <Link to="/login" className="text-[var(--brand)]">
            Log in
          </Link>
        </p>
      </div>
    </main>
  )
}
