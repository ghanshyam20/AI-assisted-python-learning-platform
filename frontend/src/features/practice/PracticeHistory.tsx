import { useState } from 'react'
import { ArrowLeft, ChevronDown, ChevronUp, History, RefreshCw } from 'lucide-react'
import {
  type PracticeHistory as PracticeHistoryData,
} from './practiceApi'

type Props = {
  history: PracticeHistoryData
  onBack: () => void
  onRefresh: () => void
  refreshing: boolean
}

export function PracticeHistory({
  history,
  onBack,
  onRefresh,
  refreshing,
}: Props) {
  const [expanded, setExpanded] = useState<number | null>(null)

  return (
    <section className="practice-history">
      <div className="practice-history__heading">
        <div>
          <button type="button" className="practice-history__back" onClick={onBack}>
            <ArrowLeft size={17} /> Back to practice
          </button>
          <h2>My Attempts</h2>
          <p>Review your questions, submitted solutions and earned XP.</p>
        </div>
        <button
          type="button"
          className="practice-history__refresh"
          onClick={onRefresh}
          disabled={refreshing}
        >
          <RefreshCw size={16} /> {refreshing ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      <div className="practice-history__stats">
        {[
          ['Questions', history.total_exercises],
          ['Completed', history.completed_exercises],
          ['Submissions', history.total_attempts],
          ['Practice XP', history.practice_xp],
        ].map(([label, value]) => (
          <div className="practice-history__stat" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>

      {history.exercises.length === 0 ? (
        <div className="practice-history__empty">
          <History size={28} />
          <h3>No questions yet</h3>
          <p>Generate your first coding challenge to start building your history.</p>
        </div>
      ) : (
        <div className="practice-history__list">
          {history.exercises.map((exercise) => {
            const isOpen = expanded === exercise.id

            return (
              <article className="practice-history__item" key={exercise.id}>
                <button
                  type="button"
                  className="practice-history__item-toggle"
                  onClick={() => setExpanded(isOpen ? null : exercise.id)}
                  aria-expanded={isOpen}
                >
                  <span className="practice-history__item-info">
                    <strong>{exercise.title}</strong>
                    <small>
                      {exercise.topic.replaceAll('_', ' ')} · {exercise.difficulty}
                      {' · '}{exercise.attempts.length} submissions
                    </small>
                  </span>
                  <span className="practice-history__item-right">
                    <span className={exercise.completed ? 'practice-history__status--done' : 'practice-history__status--pending'}>
                      {exercise.completed ? 'Completed' : 'Not completed'}
                    </span>
                    <b>+{exercise.xp_awarded} XP</b>
                    {isOpen ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
                  </span>
                </button>

                {isOpen && (
                  <div className="practice-history__details">
                    <div className="practice-history__question">
                      <strong>Question</strong>
                      <p>{exercise.instructions}</p>
                    </div>

                    <p className="practice-history__hints">
                      Hints revealed: {exercise.hint_level} of 3
                    </p>

                    {exercise.attempts.length === 0 ? (
                      <p>No code submitted for this question yet.</p>
                    ) : (
                      exercise.attempts.map((attempt, index) => (
                        <div className="practice-history__attempt" key={attempt.id}>
                          <div className="practice-history__attempt-heading">
                            <strong>Submission {exercise.attempts.length - index}</strong>
                            <span>{attempt.passed ? 'Passed' : 'Needs improvement'} · +{attempt.xp_awarded} XP</span>
                          </div>
                          <time dateTime={attempt.submitted_at}>
                            {new Date(attempt.submitted_at).toLocaleString()}
                          </time>
                          <h4>Your submitted code</h4>
                          <pre><code>{attempt.submitted_code}</code></pre>
                          <h4>Feedback</h4>
                          <p>{attempt.feedback || 'No feedback available.'}</p>
                        </div>
                      ))
                    )}
                  </div>
                )}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
