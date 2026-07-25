import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useRef, useState } from 'react'
import { FiFlag, FiMic, FiMicOff, FiRefreshCw, FiSquare } from 'react-icons/fi'
import { useNavigate } from 'react-router-dom'
import { scoreSession, sendChat, sendVoice } from '../api/client'
import { useSession } from '../context/SessionContext'
import { useSettings } from '../context/SettingsContext'
import { useBrowserVoice } from '../hooks/useBrowserVoice'
import { useVoiceRecorder } from '../hooks/useVoiceRecorder'

// Call state machine: idle -> listening -> thinking -> speaking -> idle
const STATE_LABEL = {
  idle: 'Tap the mic to talk',
  listening: 'Listening… tap again to send',
  thinking: 'Customer is thinking…',
  speaking: 'Customer is speaking…',
}

const RECOGNITION_ERROR_TEXT = {
  'not-allowed': 'Microphone permission was blocked. Allow it in the address bar, then retry.',
  'service-not-allowed': 'Speech service blocked by the browser. Use Chrome or Edge.',
  'audio-capture': 'No microphone was found. Plug one in and retry.',
  network: 'Speech recognition needs internet and could not reach the service.',
  unknown: 'Could not start the microphone. Use Chrome/Edge, or switch to text chat.',
}

export default function Voice() {
  const navigate = useNavigate()
  const { persona, difficulty, sessionId, messages, appendMessages, setScore } = useSession()
  const { settings } = useSettings()

  const browser = useBrowserVoice()
  const recorder = useVoiceRecorder()
  const useBrowserSTT = browser.recognitionSupported

  const [callState, setCallState] = useState('idle')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [ending, setEnding] = useState(false)
  const audioRef = useRef(null)
  const sessionRef = useRef(sessionId)

  useEffect(() => {
    sessionRef.current = sessionId
  }, [sessionId])

  useEffect(() => {
    if (!persona) navigate('/')
  }, [persona, navigate])

  useEffect(() => {
    return () => {
      browser.cancelSpeak()
      audioRef.current?.pause?.()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  if (!persona) return null

  const listening = browser.listening || recorder.recording || callState === 'listening'
  const busy = callState === 'thinking' || callState === 'speaking' || ending

  const micBlocked =
    ['not-allowed', 'service-not-allowed', 'audio-capture'].includes(browser.recognitionError) ||
    (!useBrowserSTT && ['permission', 'unsupported', 'nodevice'].includes(recorder.error))

  // Speak reply: prefer real server audio, else browser TTS (respect mute/volume/rate).
  const playReply = async (reply, audioBase64, audioType) => {
    if (settings.muted) {
      setCallState('idle')
      return
    }
    if (audioBase64) {
      setCallState('speaking')
      const src = `data:${audioType || 'audio/mpeg'};base64,${audioBase64}`
      const audio = new Audio(src)
      audio.volume = settings.voiceVolume
      audioRef.current = audio
      await new Promise((resolve) => {
        audio.onended = resolve
        audio.onerror = resolve
        audio.play().catch(resolve)
      })
      setCallState('idle')
      if (settings.continuousListening) setTimeout(() => startListening(), 400)
      return
    }
    if (browser.synthesisSupported) {
      setCallState('speaking')
      await browser.speak(reply, {
        voiceHint: persona.voice,
        rate: settings.voiceRate,
        pitch: settings.voicePitch,
        volume: settings.voiceVolume,
        voiceURI: settings.voiceURI,
      })
      setCallState('idle')
      if (settings.continuousListening) setTimeout(() => startListening(), 400)
      return
    }
    setCallState('idle')
    setNotice('Voice output is not supported in this browser — showing captions.')
  }

  const processTranscript = async (transcript) => {
    console.debug('[voice] processing transcript:', JSON.stringify(transcript))
    if (!transcript) {
      setCallState('idle')
      setNotice("Didn't catch that — tap the mic and speak clearly.")
      return
    }
    setNotice('')
    setCallState('thinking')
    try {
      const data = await sendChat({
        sessionId: sessionRef.current,
        personaId: persona.id,
        difficulty,
        message: transcript,
        provider: settings.llmProvider || null,
      })
      appendMessages(
        [
          { role: 'salesperson', content: transcript },
          { role: 'customer', content: data.reply },
        ],
        data.session_id,
      )
      await playReply(data.reply, null, null)
    } catch (err) {
      console.error('[voice] chat failed:', err)
      setError(err.message || 'Voice turn failed. Tap retry.')
      setCallState('idle')
    }
  }

  const startListening = async () => {
    if (busy || micBlocked) return
    setError('')
    setNotice('')
    // Barge-in: stop any customer speech when user takes the floor
    browser.cancelSpeak()
    audioRef.current?.pause?.()
    console.debug('[voice] start listening (mode:', useBrowserSTT ? 'browser' : 'recorder', ')')

    if (useBrowserSTT) {
      const ok = await browser.startRecognition(processTranscript)
      setCallState(ok ? 'listening' : 'idle')
      return
    }
    const ok = await recorder.start()
    setCallState(ok ? 'listening' : 'idle')
  }

  const stopListening = async () => {
    if (useBrowserSTT) {
      browser.stopRecognition() // processTranscript fires via onFinal
      return
    }
    const blob = await recorder.stop()
    if (!blob || blob.size === 0) {
      setCallState('idle')
      setNotice('No audio captured — try again.')
      return
    }
    setCallState('thinking')
    try {
      const data = await sendVoice({
        sessionId: sessionRef.current,
        personaId: persona.id,
        difficulty,
        audioBlob: blob,
      })
      if (data.needs_retry) {
        setNotice(data.notice || "Didn't catch that — try again.")
        setCallState('idle')
        return
      }
      appendMessages(
        [
          { role: 'salesperson', content: data.user_transcript },
          { role: 'customer', content: data.reply },
        ],
        data.session_id,
      )
      await playReply(data.reply, data.audio_base64, data.audio_content_type)
    } catch (err) {
      console.error('[voice] /voice failed:', err)
      setError(err.message || 'Voice turn failed. Tap retry.')
      setCallState('idle')
    }
  }

  const toggleMic = () => {
    if (listening) stopListening()
    else startListening()
  }

  const retry = () => {
    setError('')
    setNotice('')
    setCallState('idle')
    browser.cancelSpeak()
    audioRef.current?.pause?.()
  }

  const onEnd = async () => {
    if (!sessionRef.current) {
      setError('Say at least one thing before ending the call.')
      return
    }
    browser.cancelSpeak()
    setEnding(true)
    try {
      const report = await scoreSession(sessionRef.current)
      setScore(report)
      navigate('/dashboard')
    } catch (err) {
      setError(err.message || 'Failed to score conversation')
    } finally {
      setEnding(false)
    }
  }

  const voiceModeLabel = useBrowserSTT
    ? 'Browser voice · no API key needed'
    : 'Server voice · Whisper'

  return (
    <main className="mx-auto w-full max-w-3xl px-4 pb-16">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Voice roleplay</h1>
          <p className="text-sm text-[var(--muted)]">
            Talking to {persona.name} · {difficulty} · {persona.industry}
          </p>
        </div>
        <button
          type="button"
          onClick={onEnd}
          disabled={ending || busy}
          className="inline-flex items-center gap-2 rounded-2xl border border-[var(--danger)] px-4 py-2 text-sm font-semibold text-[var(--danger)] transition hover:bg-[color-mix(in_oklab,var(--danger)_10%,transparent)] disabled:opacity-50"
        >
          <FiFlag />
          {ending ? 'Scoring…' : 'End Call & Score'}
        </button>
      </div>

      {micBlocked && (
        <div className="glass mb-4 rounded-2xl border border-[var(--danger)] p-4 text-sm">
          <strong className="text-[var(--danger)]">Microphone blocked.</strong>{' '}
          {RECOGNITION_ERROR_TEXT[browser.recognitionError] ||
            'Allow mic access in your browser and reload.'}{' '}
          You can also practice via{' '}
          <button className="underline" onClick={() => navigate('/chat')}>
            text chat
          </button>
          .
        </div>
      )}

      {/* Mic orb + call state */}
      <div className="glass flex flex-col items-center justify-center rounded-3xl p-10">
        <motion.button
          type="button"
          disabled={busy || micBlocked}
          onClick={toggleMic}
          whileTap={{ scale: 0.95 }}
          className={`relative flex h-32 w-32 items-center justify-center rounded-full text-white transition disabled:opacity-40 ${
            listening ? 'bg-[var(--danger)]' : 'bg-[var(--brand)]'
          }`}
        >
          {listening && (
            <motion.span
              className="absolute inset-0 rounded-full bg-[var(--danger)]"
              animate={{ scale: [1, 1.35], opacity: [0.5, 0] }}
              transition={{ duration: 1.2, repeat: Infinity }}
            />
          )}
          {busy && callState === 'thinking' ? (
            <FiRefreshCw size={36} className="animate-spin" />
          ) : micBlocked ? (
            <FiMicOff size={40} />
          ) : listening ? (
            <FiSquare size={36} />
          ) : (
            <FiMic size={40} />
          )}
        </motion.button>

        <div className="mt-6 text-sm font-medium text-[var(--muted)]">
          {STATE_LABEL[listening ? 'listening' : callState]}
        </div>

        {/* Live interim caption while speaking */}
        {listening && browser.interim && (
          <div className="mt-2 max-w-md text-center text-sm italic text-[var(--text)]">
            “{browser.interim}”
          </div>
        )}

        <div className="mt-3 rounded-full bg-[color-mix(in_oklab,var(--brand-2)_16%,transparent)] px-3 py-1 text-[10px] uppercase tracking-wider text-[var(--brand-2)]">
          {voiceModeLabel}
        </div>
      </div>

      {notice && <p className="mt-3 text-center text-sm text-[var(--brand-2)]">{notice}</p>}
      {error && (
        <div className="mt-3 flex items-center justify-center gap-3 text-sm">
          <span className="text-[var(--danger)]">{error}</span>
          <button
            type="button"
            onClick={retry}
            className="inline-flex items-center gap-1 rounded-xl border border-[var(--border)] px-3 py-1 font-semibold"
          >
            <FiRefreshCw size={14} /> Retry
          </button>
        </div>
      )}

      {/* Transcript */}
      <div className="glass mt-6 max-h-[38vh] space-y-3 overflow-y-auto rounded-3xl p-4">
        {messages.length === 0 && (
          <p className="text-center text-sm text-[var(--muted)]">
            Transcript will appear here as you talk.
          </p>
        )}
        <AnimatePresence initial={false}>
          {messages.map((m, i) => (
            <motion.div
              key={`${i}-${m.content.slice(0, 10)}`}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className={`flex ${m.role === 'salesperson' ? 'justify-end' : 'justify-start'}`}
            >
              <div
                className={`max-w-[85%] rounded-2xl px-4 py-2 text-sm ${
                  m.role === 'salesperson'
                    ? 'bg-[var(--brand)] text-white'
                    : 'glass-strong text-[var(--text)]'
                }`}
              >
                <div className="mb-0.5 text-[10px] uppercase tracking-wider opacity-70">
                  {m.role === 'salesperson' ? 'You' : 'Customer'}
                </div>
                {m.content}
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </main>
  )
}
