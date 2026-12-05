import { useState } from 'react'
import { CheckCircle2, History, LoaderCircle, Sparkles } from 'lucide-react'
import { PythonEditor } from '../lessons/components/PythonEditor'
import { PracticeHistory } from './PracticeHistory'
import {
  generateExercise,
  getPracticeHistory,
  submitPracticeExercise,
  type GeneratedExercise,
  type PracticeHistory as PracticeHistoryData,
  type PracticeSubmission,
} from './practiceApi'
import './PracticePage.css'

const topics = [
  { value: 'introduction', label: 'Introduction to Python' },
  { value: 'variables', label: 'Variables and Data Types' },
  { value: 'operators', label: 'Operators' },
  { value: 'conditions', label: 'Conditional Statements' },
  { value: 'loops', label: 'Loops' },
  { value: 'data_structures', label: 'Data Structures' },
  { value: 'functions', label: 'Functions' },
  { value: 'errors_and_files', label: 'Errors and Files' },
]

const difficulties = [
  { value: 'beginner', label: 'Beginner' },
  { value: 'intermediate', label: 'Intermediate' },
  { value: 'advanced', label: 'Advanced' },
]

export function PracticePage() {
  const [topic, setTopic] = useState('variables')
  const [difficulty, setDifficulty] = useState('beginner')
  const [exercise, setExercise] = useState<GeneratedExercise | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [code, setCode] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [submission, setSubmission] = useState<PracticeSubmission | null>(null)
  const [showHistory, setShowHistory] = useState(false)
  const [history, setHistory] = useState<PracticeHistoryData | null>(null)
  const [historyLoading, setHistoryLoading] = useState(false)
  const [historyError, setHistoryError] = useState('')

  async function handleGenerate() {
    if (loading || submitting) return

    setLoading(true)
    setError('')

    try {
      const result = await generateExercise({ topic, difficulty })
      setExercise(result)
      setCode(result.starter_code)
      setSubmission(null)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to generate an exercise.'
      )
    } finally {
      setLoading(false)
    }
  }

  async function handleSubmit() {
    if (!exercise || submitting || submission?.passed || !code.trim()) return

    setSubmitting(true)
    setError('')

    try {
      const result = await submitPracticeExercise(exercise.id, code)
      setSubmission(result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to submit your code.')
    } finally {
      setSubmitting(false)
    }
  }

  async function loadHistory() {
    setHistoryLoading(true)
    setHistoryError('')

    try {
      setHistory(await getPracticeHistory())
    } catch (err) {
      setHistoryError(
        err instanceof Error ? err.message : 'Unable to load your history.'
      )
    } finally {
      setHistoryLoading(false)
    }
  }

  async function openHistory() {
    setShowHistory(true)
    await loadHistory()
  }

  return (
    <main className="practice-page">
      <div className="practice-page__heading practice-page__heading--actions">
        <div>
          <h1>Coding Practice</h1>
          <p>Choose a topic and solve a new Python challenge.</p>
        </div>
        {!showHistory && (
          <button
            type="button"
            className="practice-history__open"
            onClick={openHistory}
          >
            <History size={17} /> My Attempts
          </button>
        )}
      </div>

      {showHistory ? (
        <>
          {historyError && <p className="practice-page__error" role="alert">{historyError}</p>}
          {history ? (
            <PracticeHistory
              history={history}
              onBack={() => setShowHistory(false)}
              onRefresh={loadHistory}
              refreshing={historyLoading}
            />
          ) : historyLoading ? (
            <p>Loading your practice history...</p>
          ) : (
            <button type="button" onClick={loadHistory}>Try again</button>
          )}
        </>
      ) : (
        <>

      <section className="practice-page__controls">
        <div className="practice-page__field">
          <label htmlFor="practice-topic">Python topic</label>
          <select
            id="practice-topic"
            value={topic}
            onChange={(event) => setTopic(event.target.value)}
          >
            {topics.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div className="practice-page__field">
          <label htmlFor="practice-difficulty">Difficulty</label>
          <select
            id="practice-difficulty"
            value={difficulty}
            onChange={(event) => setDifficulty(event.target.value)}
          >
            {difficulties.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          className="practice-page__generate"
          onClick={handleGenerate}
          disabled={loading || submitting}
        >
          {loading ? (
            <LoaderCircle size={17} />
          ) : (
            <Sparkles size={17} />
          )}
          {loading ? 'Generating...' : 'Generate exercise'}
        </button>
      </section>

      {error && (
        <p className="practice-page__error" role="alert">
          {error}
        </p>
      )}

      {exercise ? (
        <div className="practice-page__exercise">
          <section className="practice-page__question">
            <div className="practice-page__question-top">
              <span className="practice-page__eyebrow">
                CODING CHALLENGE
              </span>
              <div className="practice-page__tags">
                <span>{topics.find(item => item.value === exercise.topic)?.label || exercise.topic}</span>
                <span>{exercise.difficulty}</span>
              </div>
            </div>

            <h2>{exercise.title}</h2>

            <div className="practice-page__instructions">
              <strong>Your task</strong>
              <p>{exercise.instructions}</p>
            </div>
          </section>

          <PythonEditor
            key={exercise.id}
            initialCode={exercise.starter_code}
            exerciseId={exercise.id}
            onCodeChange={(updatedCode) => {
              setCode(updatedCode)
              setSubmission((previous) => previous?.passed ? previous : null)
            }}
            submitAction={
              <button
                type="button"
                className="practice-page__submit"
                onClick={handleSubmit}
                disabled={submitting || submission?.passed === true || !code.trim()}
              >
                {submitting ? <LoaderCircle size={16} /> : <CheckCircle2 size={16} />}
                {submitting ? 'Checking...' : submission?.passed ? 'Completed' : 'Check & Submit'}
              </button>
            }
          />

          {submission && (
            <section
              className={`practice-page__feedback ${submission.passed ? 'practice-page__feedback--passed' : 'practice-page__feedback--failed'}`}
              aria-live="polite"
            >
              <div className="practice-page__feedback-heading">
                <h3>{submission.passed ? 'Challenge completed!' : 'Keep practicing'}</h3>
                <strong>+{submission.xp_awarded} XP</strong>
              </div>
              <p>{submission.feedback}</p>
              {submission.passed && (
                <button
                  type="button"
                  className="practice-page__generate"
                  onClick={handleGenerate}
                  disabled={loading}
                >
                  <Sparkles size={16} />
                  {loading ? 'Generating...' : 'Next Question'}
                </button>
              )}
            </section>
          )}
        </div>
      ) : (
        <section className="practice-page__empty">
          <Sparkles size={28} />
          <h2>Ready to practice?</h2>
          <p>
            Select a Python topic and difficulty to generate
            your first challenge.
          </p>
        </section>
      )}
        </>
      )}
    </main>
  )
}
