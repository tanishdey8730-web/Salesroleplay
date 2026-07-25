import { motion } from 'framer-motion'
import { FiMoon, FiSettings, FiSun } from 'react-icons/fi'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'

export default function Navbar() {
  const { theme, toggleTheme } = useTheme()
  const { user, logout, isAuthenticated } = useAuth()

  return (
    <motion.header
      initial={{ y: -16, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      className="sticky top-0 z-40 mx-auto flex w-full max-w-6xl items-center justify-between gap-3 px-4 py-4"
    >
      <Link to="/" className="glass flex items-center gap-3 rounded-2xl px-4 py-2 no-underline">
        <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--brand)] text-sm font-bold text-white">
          SR
        </span>
        <div>
          <div className="text-sm font-semibold tracking-wide text-[var(--text)]">SalesRoleplay AI</div>
          <div className="text-xs text-[var(--muted)]">Practice closing with realistic buyers</div>
        </div>
      </Link>

      <nav className="glass hidden items-center gap-1 rounded-2xl p-1 text-sm md:flex">
        <Link to="/analytics" className="rounded-xl px-3 py-2 text-[var(--text)] no-underline hover:bg-[color-mix(in_oklab,var(--brand)_12%,transparent)]">
          Dashboard
        </Link>
        <Link to="/settings" className="rounded-xl px-3 py-2 text-[var(--text)] no-underline hover:bg-[color-mix(in_oklab,var(--brand)_12%,transparent)]">
          Settings
        </Link>
        {isAuthenticated ? (
          <button type="button" onClick={logout} className="rounded-xl px-3 py-2">
            Logout ({user?.name || 'you'})
          </button>
        ) : (
          <Link to="/login" className="rounded-xl px-3 py-2 text-[var(--text)] no-underline">
            Login
          </Link>
        )}
      </nav>

      <div className="flex items-center gap-2">
        <Link to="/settings" className="glass rounded-2xl p-3 md:hidden" aria-label="Settings">
          <FiSettings size={18} />
        </Link>
        <button
          type="button"
          onClick={toggleTheme}
          className="glass rounded-2xl p-3 text-[var(--text)] transition hover:scale-105"
          aria-label="Toggle theme"
        >
          {theme === 'dark' ? <FiSun size={18} /> : <FiMoon size={18} />}
        </button>
      </div>
    </motion.header>
  )
}
