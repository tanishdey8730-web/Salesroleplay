import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import ErrorBoundary from './components/ErrorBoundary'
import Navbar from './components/Navbar'
import { AuthProvider } from './context/AuthContext'
import { SessionProvider } from './context/SessionContext'
import { SettingsProvider } from './context/SettingsContext'
import { ThemeProvider } from './context/ThemeContext'
import { ToastProvider } from './context/ToastContext'
import Analytics from './pages/Analytics'
import Chat from './pages/Chat'
import Dashboard from './pages/Dashboard'
import Landing from './pages/Landing'
import Login from './pages/Login'
import Settings from './pages/Settings'
import Signup from './pages/Signup'
import Voice from './pages/Voice'

export default function App() {
  return (
    <ErrorBoundary>
      <ThemeProvider>
        <SettingsProvider>
          <AuthProvider>
            <SessionProvider>
              <ToastProvider>
                <BrowserRouter>
                  <div className="min-h-screen">
                    <Navbar />
                    <Routes>
                      <Route path="/" element={<Landing />} />
                      <Route path="/chat" element={<Chat />} />
                      <Route path="/voice" element={<Voice />} />
                      <Route path="/dashboard" element={<Dashboard />} />
                      <Route path="/analytics" element={<Analytics />} />
                      <Route path="/settings" element={<Settings />} />
                      <Route path="/login" element={<Login />} />
                      <Route path="/signup" element={<Signup />} />
                      <Route path="*" element={<Navigate to="/" replace />} />
                    </Routes>
                  </div>
                </BrowserRouter>
              </ToastProvider>
            </SessionProvider>
          </AuthProvider>
        </SettingsProvider>
      </ThemeProvider>
    </ErrorBoundary>
  )
}
