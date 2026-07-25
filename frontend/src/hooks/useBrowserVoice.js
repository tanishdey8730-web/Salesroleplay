import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * useBrowserVoice — robust, zero-API-key voice via the browser's Web Speech API.
 *
 * Public API:
 *   speak(text)                 -> Promise<boolean>   (Text-to-Speech)
 *   startRecognition(onFinal)   -> Promise<boolean>   (Speech-to-Text; onFinal(transcript) fires once)
 *   stopRecognition()           -> void               (asks recognizer to finalize)
 *   cancelSpeak()               -> void
 *
 * Reliability features (these fix the "stuck on Listening / no transcript" bugs):
 *   - Captures INTERIM results, not just final ones, so short utterances aren't lost.
 *   - Guarantees onFinal fires EXACTLY once via a `settled` guard.
 *   - Safety timeout after stop(): if the recognizer never emits `onend`, we
 *     settle with whatever text we have so the UI can't hang.
 *   - Max-listen timeout auto-stops a forgotten open mic.
 *   - Verbose console logging at every stage.
 */
export function useBrowserVoice() {
  const synthesisSupported =
    typeof window !== 'undefined' && 'speechSynthesis' in window
  const SpeechRecognition =
    typeof window !== 'undefined' &&
    (window.SpeechRecognition || window.webkitSpeechRecognition)
  const recognitionSupported = Boolean(SpeechRecognition)

  const [listening, setListening] = useState(false)
  const [interim, setInterim] = useState('')
  const [recognitionError, setRecognitionError] = useState(null)

  const recRef = useRef(null)
  const finalRef = useRef('')
  const interimRef = useRef('')
  const onFinalRef = useRef(null)
  const settledRef = useRef(false)
  const stopTimerRef = useRef(null)
  const maxTimerRef = useRef(null)
  const voicesRef = useRef([])

  useEffect(() => {
    if (!synthesisSupported) return undefined
    const load = () => {
      voicesRef.current = window.speechSynthesis.getVoices()
    }
    load()
    window.speechSynthesis.onvoiceschanged = load
    return () => {
      if (synthesisSupported) window.speechSynthesis.onvoiceschanged = null
    }
  }, [synthesisSupported])

  const clearTimers = () => {
    if (stopTimerRef.current) clearTimeout(stopTimerRef.current)
    if (maxTimerRef.current) clearTimeout(maxTimerRef.current)
    stopTimerRef.current = null
    maxTimerRef.current = null
  }

  // Settle the recognition exactly once and hand the transcript to the caller.
  const settle = useCallback((reason) => {
    if (settledRef.current) return
    settledRef.current = true
    clearTimers()
    const transcript = (finalRef.current || interimRef.current).trim()
    console.debug('[voice] recognition settled:', reason, '| transcript:', JSON.stringify(transcript))
    setListening(false)
    setInterim('')
    const rec = recRef.current
    recRef.current = null
    if (rec) {
      try {
        rec.onend = null
        rec.onerror = null
        rec.onresult = null
        rec.abort()
      } catch {
        /* ignore */
      }
    }
    const cb = onFinalRef.current
    onFinalRef.current = null
    cb?.(transcript)
  }, [])

  const ensureMicPermission = useCallback(async () => {
    if (!navigator.mediaDevices?.getUserMedia) return true
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      stream.getTracks().forEach((t) => t.stop())
      console.debug('[voice] mic permission granted')
      return true
    } catch (err) {
      console.error('[voice] mic permission error:', err?.name)
      if (err?.name === 'NotAllowedError' || err?.name === 'SecurityError') {
        setRecognitionError('not-allowed')
      } else if (err?.name === 'NotFoundError') {
        setRecognitionError('audio-capture')
      } else {
        setRecognitionError('unknown')
      }
      return false
    }
  }, [])

  const startRecognition = useCallback(
    async (onFinal) => {
      if (!recognitionSupported) return false
      setRecognitionError(null)
      setInterim('')

      const granted = await ensureMicPermission()
      if (!granted) return false

      // Clean any previous instance.
      if (recRef.current) {
        try {
          recRef.current.abort()
        } catch {
          /* ignore */
        }
        recRef.current = null
      }

      try {
        const rec = new SpeechRecognition()
        rec.lang = 'en-US'
        rec.continuous = true
        rec.interimResults = true

        finalRef.current = ''
        interimRef.current = ''
        onFinalRef.current = onFinal
        settledRef.current = false

        rec.onstart = () => console.debug('[voice] microphone started, listening…')
        rec.onresult = (event) => {
          let interimText = ''
          for (let i = event.resultIndex; i < event.results.length; i += 1) {
            const res = event.results[i]
            if (res.isFinal) finalRef.current += `${res[0].transcript} `
            else interimText += res[0].transcript
          }
          interimRef.current = interimText
          setInterim((finalRef.current + interimText).trim())
        }
        rec.onspeechend = () => console.debug('[voice] speech ended (silence detected)')
        rec.onerror = (event) => {
          console.error('[voice] recognition error:', event.error)
          if (['not-allowed', 'service-not-allowed', 'audio-capture', 'network'].includes(event.error)) {
            setRecognitionError(event.error)
            settle(`error:${event.error}`)
          }
          // 'no-speech' / 'aborted' fall through to onend.
        }
        rec.onend = () => {
          console.debug('[voice] recognizer onend')
          settle('onend')
        }

        recRef.current = rec
        rec.start()
        setListening(true)

        // Auto-stop a forgotten open mic after 20s.
        maxTimerRef.current = setTimeout(() => {
          console.debug('[voice] max-listen timeout reached, stopping')
          try {
            rec.stop()
          } catch {
            settle('max-timeout')
          }
        }, 20000)

        return true
      } catch (err) {
        console.error('[voice] failed to start recognition:', err)
        setRecognitionError('unknown')
        setListening(false)
        recRef.current = null
        return false
      }
    },
    [recognitionSupported, SpeechRecognition, ensureMicPermission, settle],
  )

  const stopRecognition = useCallback(() => {
    const rec = recRef.current
    if (!rec || settledRef.current) return
    console.debug('[voice] stopRecognition requested')
    try {
      rec.stop()
    } catch {
      /* ignore */
    }
    // Safety net: if onend doesn't arrive quickly, settle anyway so the UI
    // never hangs on "Listening…".
    if (stopTimerRef.current) clearTimeout(stopTimerRef.current)
    stopTimerRef.current = setTimeout(() => settle('stop-safety-timeout'), 2500)
  }, [settle])

  const speak = useCallback(
    (text, { voiceHint, rate = 1, pitch = 1, volume = 1, voiceURI } = {}) =>
      new Promise((resolve) => {
        if (!synthesisSupported || !text) {
          resolve(false)
          return
        }
        try {
          window.speechSynthesis.cancel()
          const utter = new SpeechSynthesisUtterance(text)
          utter.rate = rate
          utter.pitch = pitch
          utter.volume = volume
          const voices = voicesRef.current.length
            ? voicesRef.current
            : window.speechSynthesis.getVoices()
          const preferred =
            (voiceURI && voices.find((v) => v.voiceURI === voiceURI)) ||
            voices.find((v) => voiceHint && v.name.toLowerCase().includes(voiceHint)) ||
            voices.find((v) => /en[-_]/i.test(v.lang))
          if (preferred) utter.voice = preferred
          utter.onstart = () => console.debug('[voice] TTS playback started')
          utter.onend = () => {
            console.debug('[voice] TTS playback finished')
            resolve(true)
          }
          utter.onerror = () => resolve(false)
          window.speechSynthesis.speak(utter)
        } catch (err) {
          console.error('[voice] TTS error:', err)
          resolve(false)
        }
      }),
    [synthesisSupported],
  )

  const cancelSpeak = useCallback(() => {
    if (synthesisSupported) window.speechSynthesis.cancel()
  }, [synthesisSupported])

  // Cleanup on unmount: stop mic + speech, clear timers (prevents memory leaks).
  useEffect(() => {
    return () => {
      clearTimers()
      try {
        recRef.current?.abort()
      } catch {
        /* ignore */
      }
      recRef.current = null
      if (synthesisSupported) window.speechSynthesis.cancel()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return {
    synthesisSupported,
    recognitionSupported,
    listening,
    interim,
    recognitionError,
    speak,
    cancelSpeak,
    startRecognition,
    stopRecognition,
  }
}
