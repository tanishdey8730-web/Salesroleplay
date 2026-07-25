/**
 * Normalize personas API payload into a guaranteed array.
 * Accepts: array | { personas } | { data } | null/undefined
 */
export function normalizePersonaList(payload) {
  if (Array.isArray(payload)) return payload
  if (Array.isArray(payload?.personas)) return payload.personas
  if (Array.isArray(payload?.data)) return payload.data
  return []
}

export function normalizeIndustries(payload, personaList = []) {
  if (Array.isArray(payload?.industries)) return payload.industries
  const fromPersonas = [
    ...new Set(personaList.map((p) => p?.industry).filter(Boolean)),
  ]
  return fromPersonas
}
