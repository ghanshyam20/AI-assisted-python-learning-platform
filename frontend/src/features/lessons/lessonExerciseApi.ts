/**
 * API requests for the six lesson-based coding exercises.
 * Independent Coding Practice uses its own API.
 */

export type LessonExercise = {
  id: number
  title: string
  instructions: string
  starter_code: string
  saved_code: string
  slot: number
  variant_number: number
  hint_level: number
  completed: boolean
  xp_awarded: number
}

function getCsrfCookie(): string | null {
  const cookie = document.cookie
    .split('; ')
    .find((item) => item.startsWith('csrftoken='))

  return cookie
    ? decodeURIComponent(cookie.substring('csrftoken='.length))
    : null
}

async function readApiResponse<T>(response: Response): Promise<T> {
  const contentType = response.headers.get('content-type') || ''
  if (!contentType.toLowerCase().includes('application/json')) {
    throw new Error(
      response.status === 502 || response.status === 503 || response.status === 504
        ? 'The exercise service is temporarily unavailable. Please try again.'
        : `The server returned an unexpected response (${response.status}). Please try again.`,
    )
  }

  let result: unknown
  try {
    result = await response.json()
  } catch {
    throw new Error('The server returned an invalid response. Please try again.')
  }

  if (!response.ok) {
    const message =
      typeof result === 'object' &&
      result !== null &&
      'detail' in result &&
      typeof result.detail === 'string'
        ? result.detail
        : `Exercise request failed (${response.status}).`
    throw new Error(message)
  }

  return result as T
}

async function postLessonExercise<T>(
  path: string,
  body: Record<string, unknown>,
): Promise<T> {
  await fetch('/api/auth/csrf/', {
    credentials: 'include',
  })

  const csrfToken = getCsrfCookie()

  if (!csrfToken) {
    throw new Error('Unable to initialize secure request.')
  }

  const response = await fetch(`/api/learning/${path}`, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': csrfToken,
    },
    body: JSON.stringify(body),
  })

  return readApiResponse<T>(response)
}

export type LessonExerciseHint = {
  hint_level: number
  hint: string
  max_points: number
}

export type LessonExerciseCheck = {
  passed: boolean
  message: string
}

export type LessonExerciseSubmission = {
  passed: boolean
  feedback: string
  xp_awarded: number
  completed: boolean
  next_slot_unlocked: boolean
}

// Saved progress is authoritative: the browser must not decide which
// exercise slot is unlocked or how many points the student earned.
export type LessonExerciseAttempt = {
  id: number
  slot: number
  variant_number: number
  question_title: string
  instructions: string
  submitted_code: string
  passed: boolean
  feedback: string
  xp_awarded: number
  submitted_at: string
  round: number
}

export type LessonExerciseHistory = {
  current_slot: number
  all_completed: boolean
  current_round: number
  total_xp: number
  slots: Array<{
    slot: number
    active_variant: number
    hint_level: number
    completed: boolean
    xp_awarded: number
  }>
  attempts: LessonExerciseAttempt[]
}

// Reading progress must not create exercises or call the AI generator.
async function getLessonExerciseHistory(
  slug: string,
): Promise<LessonExerciseHistory> {
  const response = await fetch(
    `/api/learning/lessons/${encodeURIComponent(slug)}/exercises/history/`,
    { credentials: 'include' },
  )

  return readApiResponse<LessonExerciseHistory>(response)
}

export const lessonExerciseApi = {
  // Restore the student's current slot and previous submissions.
  history: getLessonExerciseHistory,
  practiceAgain: (slug: string): Promise<{ round: number; current_slot: number }> =>
    postLessonExercise(`lessons/${encodeURIComponent(slug)}/exercises/practice-again/`, {}),

  load: (slug: string, slot: number): Promise<LessonExercise> =>
    postLessonExercise<LessonExercise>(
      `lessons/${encodeURIComponent(slug)}/exercises/`,
      { slot },
    ),

  // Switch between the three questions already saved for this slot.
  switchVariant: (
    slug: string,
    slot: number,
    variant: number,
  ): Promise<LessonExercise> =>
    postLessonExercise<LessonExercise>(
      `lessons/${encodeURIComponent(slug)}/exercises/${slot}/variant/`,
      { variant },
    ),

  // The backend records hint usage against the exercise slot so changing
  // question variants cannot restore points already lost to hints.
  revealHint: (
    slug: string,
    slot: number,
  ): Promise<LessonExerciseHint> =>
    postLessonExercise<LessonExerciseHint>(
      `lessons/${encodeURIComponent(slug)}/exercises/${slot}/hint/`,
      {},
    ),

  // Only the server grades answers and awards XP. Running code locally
  // is for practice and must never count as a successful submission.
  checkAnswer: (
    slug: string,
    slot: number,
    code: string,
  ): Promise<LessonExerciseCheck> =>
    postLessonExercise<LessonExerciseCheck>(
      `lessons/${encodeURIComponent(slug)}/exercises/${slot}/check/`,
      { code },
    ),

  submitAnswer: (
    slug: string,
    slot: number,
    code: string,
  ): Promise<LessonExerciseSubmission> =>
    postLessonExercise<LessonExerciseSubmission>(
      `lessons/${encodeURIComponent(slug)}/exercises/${slot}/submit/`,
      { code },
    ),

  // Save the student's current code for the active question.
  saveCode: (
    slug: string,
    slot: number,
    exerciseId: number,
    code: string,
  ): Promise<{ saved_code: string }> =>
    postLessonExercise<{ saved_code: string }>(
      `lessons/${encodeURIComponent(slug)}/exercises/${slot}/code/`,
      { exercise_id: exerciseId, code },
    ),
}
