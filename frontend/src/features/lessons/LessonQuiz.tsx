import { useEffect, useState } from 'react'
import { CheckCircle2, ChevronRight, RotateCcw, Trophy } from 'lucide-react'
import './LessonQuiz.css'

type QuizQuestion = {
  number: number
  question: string
  options: string[]
  multiple: boolean
  answered: boolean
  selected_answers?: number[]
  correct_answers?: number[]
  correct?: boolean
  explanation?: string
}

type QuizAttempt = {
  id: number
  questions: QuizQuestion[]
  answered_count: number
  score: number
  completed: boolean
  completed_at: string | null
}

type QuizHistory = {
  id: number
  score: number
  total: number
  completed_at: string
}

function csrfToken() {
  const cookie = document.cookie.split('; ').find(item => item.startsWith('csrftoken='))
  return cookie ? decodeURIComponent(cookie.slice('csrftoken='.length)) : ''
}

async function request<T>(url: string, method: 'GET' | 'POST' = 'GET', body?: object): Promise<T> {
  const response = await fetch(url, {
    method,
    credentials: 'include',
    headers: method === 'POST'
      ? { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() }
      : undefined,
    ...(body ? { body: JSON.stringify(body) } : {}),
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`)
  return data as T
}

export function LessonQuiz({ slug }: { slug: string }) {
  const base = `/api/learning/lessons/${encodeURIComponent(slug)}/quiz/`
  const [attempt, setAttempt] = useState<QuizAttempt | null>(null)
  const [history, setHistory] = useState<QuizHistory[]>([])
  const [selected, setSelected] = useState<number[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [showResult, setShowResult] = useState(false)

  useEffect(() => {
    let active = true

    Promise.all([
      request<{ attempt: QuizAttempt | null }>(base),
      request<{ history: QuizHistory[] }>(`${base}history/`),
    ]).then(([current, previous]) => {
      if (!active) return
      setAttempt(current.attempt)
      setHistory(previous.history)
      setSelected([])
      setShowResult(false)
    }).catch(err => {
      if (active) setError(err instanceof Error ? err.message : 'Could not load quiz.')
    })

    return () => { active = false }
  }, [base])

  async function startQuiz() {
    setLoading(true)
    setError('')
    try {
      const result = await request<{ attempt: QuizAttempt }>(base, 'POST')
      setAttempt(result.attempt)
      setSelected([])
      setShowResult(false)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not generate quiz.')
    } finally {
      setLoading(false)
    }
  }

  async function submitAnswer() {
    if (!attempt || selected.length === 0 || loading) return

    setLoading(true)
    setError('')
    try {
      const number = attempt.answered_count + 1
      const result = await request<{ attempt: QuizAttempt }>(
        `${base}${attempt.id}/questions/${number}/answer/`,
        'POST',
        { answers: selected },
      )
      setAttempt(result.attempt)
      setShowResult(true)
      if (result.attempt.completed) {
        const previous = await request<{ history: QuizHistory[] }>(`${base}history/`)
        setHistory(previous.history)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not submit answer.')
    } finally {
      setLoading(false)
    }
  }

  function nextQuestion() {
    setSelected([])
    setShowResult(false)
  }

  const questionIndex = attempt
    ? showResult
      ? Math.max(0, attempt.answered_count - 1)
      : attempt.answered_count
    : 0
  const question = attempt?.questions[questionIndex]

  return (
    <div className="lesson-quiz">
      <div className="lesson-quiz__heading">
        <div>
          <strong>Knowledge check</strong>
          <p>10 AI-generated questions based on this lesson. No XP awarded.</p>
        </div>
        {attempt && !attempt.completed && (
          <span>{Math.min(attempt.answered_count + 1, 10)} / 10</span>
        )}
      </div>

      {error && <p className="lesson-quiz__error" role="alert">{error}</p>}

      {!attempt && (
        <div className="lesson-quiz__welcome">
          <Trophy size={30} />
          <h3>Ready to test what you've learned?</h3>
          <p>Choose all correct answers, get feedback, and track your results.</p>
          <button type="button" onClick={() => void startQuiz()} disabled={loading}>
            {loading ? 'Generating your questions...' : 'Start 10-question quiz'}
          </button>
        </div>
      )}

      {attempt && question && (!attempt.completed || showResult) && (
        <div className="lesson-quiz__question">
          <div className="lesson-quiz__progress">
            <div style={{ width: `${(attempt.answered_count / 10) * 100}%` }} />
          </div>

          <span className="lesson-quiz__eyebrow">
            Question {question.number} of 10
          </span>
          <h3>{question.question}</h3>
          <p className="lesson-quiz__hint">
            {question.multiple ? 'Select all correct answers.' : 'Select the correct answer.'}
          </p>

          <div className="lesson-quiz__options">
            {question.options.map((option, index) => {
              const chosen = showResult
                ? question.selected_answers?.includes(index) ?? false
                : selected.includes(index)
              const correct = showResult && question.correct_answers?.includes(index)

              return (
                <button
                  type="button"
                  key={index}
                  disabled={showResult || loading}
                  className={[
                    'lesson-quiz__option',
                    chosen ? 'is-selected' : '',
                    correct ? 'is-correct' : '',
                    showResult && chosen && !correct ? 'is-incorrect' : '',
                  ].filter(Boolean).join(' ')}
                  onClick={() => {
                    setSelected(previous => previous.includes(index)
                      ? previous.filter(value => value !== index)
                      : [...previous, index])
                  }}
                >
                  <span className="lesson-quiz__letter">{String.fromCharCode(65 + index)}</span>
                  <span>{option}</span>
                  {correct && <CheckCircle2 size={17} />}
                </button>
              )
            })}
          </div>

          {showResult && (
            <div className={`lesson-quiz__feedback ${question.correct ? 'is-correct' : 'is-incorrect'}`}>
              <strong>{question.correct ? 'Correct answer!' : 'Not quite — keep learning!'}</strong>
              <p>{question.explanation}</p>
            </div>
          )}

          {showResult ? (
            <button type="button" className="lesson-quiz__primary" onClick={nextQuestion}>
              Next question <ChevronRight size={17} />
            </button>
          ) : (
            <button
              type="button"
              className="lesson-quiz__primary"
              disabled={selected.length === 0 || loading}
              onClick={() => void submitAnswer()}
            >
              {loading ? 'Checking...' : 'Check answer'}
            </button>
          )}
        </div>
      )}

      {attempt?.completed && !showResult && (
        <div className="lesson-quiz__complete">
          <Trophy size={34} />
          <h3>Quiz completed!</h3>
          <strong>{attempt.score} / 10</strong>
          <p>You answered {attempt.score} out of 10 questions correctly.</p>
          <button type="button" onClick={() => void startQuiz()} disabled={loading}>
            <RotateCcw size={16} />
            {loading ? 'Generating...' : 'Try another quiz'}
          </button>
        </div>
      )}

      {history.length > 0 && (
        <div className="lesson-quiz__history">
          <h3>Your previous results</h3>
          {history.slice(0, 5).map(item => (
            <div key={item.id}>
              <span>{new Date(item.completed_at).toLocaleDateString()}</span>
              <strong>{item.score} / {item.total}</strong>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
