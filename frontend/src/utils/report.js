export function formatDuration(seconds = 0) {
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return `${m}m ${String(s).padStart(2, '0')}s`
}

export function downloadReport(score) {
  const lines = [
    'AI Sales Roleplay — Performance Report',
    `Persona: ${score.persona_id}`,
    `Difficulty: ${score.difficulty}`,
    `Overall: ${score.overall}/100`,
    `Duration: ${formatDuration(score.duration_seconds)}`,
    `Messages: ${score.total_messages}`,
    '',
    'Subscores:',
    `- Communication: ${score.communication}`,
    `- Confidence: ${score.confidence}`,
    `- Objection Handling: ${score.objection_handling}`,
    `- Persuasion: ${score.persuasion}`,
    `- Listening: ${score.listening_skills}`,
    `- Closing: ${score.closing_skills}`,
    `- Professionalism: ${score.professionalism}`,
    '',
    `Summary: ${score.summary}`,
    '',
    'Strengths:',
    ...(score.strengths || []).map((s) => `- ${s}`),
    '',
    'Weaknesses:',
    ...(score.weaknesses || []).map((s) => `- ${s}`),
    '',
    'Improvements:',
    ...(score.improvements || []).map((s) => `- ${s}`),
    '',
    'Learning Resources:',
    ...(score.learning_resources || []).map((s) => `- ${s}`),
    '',
    'Transcript:',
    ...(score.transcript || []).map(
      (m) => `${m.role === 'salesperson' ? 'YOU' : 'CUSTOMER'}: ${m.content}`,
    ),
  ]
  const blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `sales-roleplay-report-${score.session_id.slice(0, 8)}.txt`
  a.click()
  URL.revokeObjectURL(url)
}
