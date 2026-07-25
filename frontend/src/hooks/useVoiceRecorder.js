import { useCallback, useRef, useState } from 'react'

/**
 * useVoiceRecorder — thin wrapper around getUserMedia + MediaRecorder.
 *
 * Exposes a hold-to-talk model:
 *   start() -> user speaks -> stop() resolves with an audio Blob (webm/opus).
 *
 * Handles the obvious failure modes explicitly:
 *   - mic permission denied  -> error='permission'
 *   - no mic / insecure ctx  -> error='unsupported'
 * The caller decides how to degrade (we show a banner + text fallback).
 */
export function useVoiceRecorder() {
  const [recording, setRecording] = useState(false)
  const [error, setError] = useState(null)
  const mediaRecorderRef = useRef(null)
  const chunksRef = useRef([])
  const streamRef = useRef(null)
  const resolveRef = useRef(null)

  const start = useCallback(async () => {
    setError(null)
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError('unsupported')
      return false
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      chunksRef.current = []

      const mime = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : 'audio/webm'
      const recorder = new MediaRecorder(stream, { mimeType: mime })
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data)
      }
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: 'audio/webm' })
        streamRef.current?.getTracks().forEach((t) => t.stop())
        streamRef.current = null
        resolveRef.current?.(blob)
        resolveRef.current = null
      }
      mediaRecorderRef.current = recorder
      recorder.start()
      setRecording(true)
      return true
    } catch (err) {
      if (err?.name === 'NotAllowedError' || err?.name === 'SecurityError') {
        setError('permission')
      } else if (err?.name === 'NotFoundError') {
        setError('nodevice')
      } else {
        setError('unknown')
      }
      return false
    }
  }, [])

  const stop = useCallback(() => {
    return new Promise((resolve) => {
      const recorder = mediaRecorderRef.current
      if (!recorder || recorder.state === 'inactive') {
        resolve(null)
        return
      }
      resolveRef.current = resolve
      recorder.stop()
      setRecording(false)
    })
  }, [])

  const cancel = useCallback(() => {
    const recorder = mediaRecorderRef.current
    if (recorder && recorder.state !== 'inactive') recorder.stop()
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
    setRecording(false)
  }, [])

  return { recording, error, start, stop, cancel }
}
