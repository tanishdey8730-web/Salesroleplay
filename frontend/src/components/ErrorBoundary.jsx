import { Component } from 'react'

/** Catches React render errors so the whole app doesn't white-screen. */
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { error: null }
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  render() {
    if (this.state.error) {
      return (
        <div className="mx-auto max-w-lg p-8 text-center">
          <h1 className="text-xl font-bold">Something went wrong</h1>
          <p className="mt-2 text-sm text-[var(--muted)]">{String(this.state.error.message || this.state.error)}</p>
          <button
            type="button"
            className="mt-4 rounded-2xl bg-[var(--brand)] px-4 py-2 text-sm font-semibold text-white"
            onClick={() => window.location.assign('/')}
          >
            Reload
          </button>
        </div>
      )
    }
    return this.props.children
  }
}
