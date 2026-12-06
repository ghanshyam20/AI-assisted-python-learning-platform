export type ConsentChoice = 'accepted' | 'rejected'

export interface ConsentRecord {
  version: 1
  choice: ConsentChoice
  updatedAt: string
}

const CONSENT_KEY = 'pylearn-cookie-consent'
const LEGACY_KEY = 'pylearn-cookie-choice'
const CONSENT_VERSION = 1

const OPTIONAL_LOCAL_KEYS = ['pylearn:last-opened-lesson']
const OPTIONAL_SESSION_KEYS = ['pylearn-admin-section']

export function readConsent(): ConsentRecord | null {
  try {
    const raw = localStorage.getItem(CONSENT_KEY)

    if (!raw) return null

    const record: unknown = JSON.parse(raw)

    if (
      typeof record !== 'object' ||
      record === null ||
      !('version' in record) ||
      record.version !== CONSENT_VERSION ||
      !('choice' in record) ||
      (record.choice !== 'accepted' && record.choice !== 'rejected') ||
      !('updatedAt' in record) ||
      typeof record.updatedAt !== 'string'
    ) {
      return null
    }

    return record as ConsentRecord
  } catch {
    return null
  }
}

export function allowsConvenienceStorage(): boolean {
  return readConsent()?.choice === 'accepted'
}

export function clearConvenienceStorage(): void {
  try {
    for (const key of OPTIONAL_LOCAL_KEYS) {
      localStorage.removeItem(key)
    }
  } catch {
    // Storage may be unavailable.
  }

  try {
    for (const key of OPTIONAL_SESSION_KEYS) {
      sessionStorage.removeItem(key)
    }
  } catch {
    // Storage may be unavailable.
  }
}

export function saveConsent(choice: ConsentChoice): ConsentRecord {
  const record: ConsentRecord = {
    version: CONSENT_VERSION,
    choice,
    updatedAt: new Date().toISOString(),
  }

  if (choice === 'rejected') {
    clearConvenienceStorage()
  }

  try {
    localStorage.setItem(CONSENT_KEY, JSON.stringify(record))
    localStorage.removeItem(LEGACY_KEY)
  } catch {
    // Storage may be unavailable.
  }

  return record
}
