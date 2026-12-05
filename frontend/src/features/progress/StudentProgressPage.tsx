import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Award, BookOpen, CheckCircle2, ChevronRight, Clock3, Code2, RefreshCw } from 'lucide-react'
import { learningApi, type Lesson } from '../lessons/learningApi'
import { lessonExerciseApi, type LessonExerciseHistory } from '../lessons/lessonExerciseApi'
import { getPracticeHistory, type PracticeHistory } from '../practice/practiceApi'
import './studentProgress.css'

type LessonRecord = { lesson: Lesson; history: LessonExerciseHistory }
type ProgressState = { records: LessonRecord[]; unavailable: number; practice: PracticeHistory | null }

export function StudentProgressPage() {
  const [data, setData] = useState<ProgressState | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    async function load() {
      setLoading(true)
      setError('')
      try {
        const chapters = await learningApi.chapters()
        if (controller.signal.aborted) return
        const lessons = Array.from(new Map(chapters.flatMap(chapter => chapter.lessons).map(lesson => [lesson.slug, lesson])).values())
        // Read saved history only. Opening progress must never generate AI exercises.
        const results = await Promise.allSettled(lessons.map(lesson => lessonExerciseApi.history(lesson.slug)))
        if (!active) return
        const records = results.flatMap((result, index) => result.status === 'fulfilled' ? [{ lesson: lessons[index], history: result.value }] : [])
        const unavailable = results.filter(result => result.status === 'rejected').length
        let practice: PracticeHistory | null = null
        try {
          practice = await getPracticeHistory()
        } catch {
          // Lesson progress remains available if practice history cannot load.
        }
        if (!active) return
        setData({ records, unavailable, practice })
      } catch {
        if (active) setError('Could not load your learning progress. Please try again.')
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => { active = false; controller.abort() }
  }, [revision])

  const chaptersWithProgress = useMemo(() => {
    const groups = new Map<string, LessonRecord[]>()

    for (const record of data?.records ?? []) {
      const chapter = record.lesson.chapter_title || 'Other lessons'
      const records = groups.get(chapter) ?? []
      records.push(record)
      groups.set(chapter, records)
    }

    return Array.from(groups, ([title, records]) => ({
      title,
      records,
      completed: records.reduce(
        (total, record) =>
          total + record.history.slots.filter(slot => slot.completed).length,
        0
      ),
      total: records.length * 6,
    }))
  }, [data])

  const summary = useMemo(() => {
    const records = data?.records ?? []
    const practice = data?.practice

    const lessonCompleted = records.reduce(
      (sum, record) => sum + record.history.slots.filter(slot => slot.completed).length,
      0
    )
    const lessonXp = records.reduce(
      (sum, record) => sum + record.history.attempts.reduce(
        (points, attempt) => points + attempt.xp_awarded, 0
      ),
      0
    )
    const lessonAttempts = records.reduce(
      (sum, record) => sum + record.history.attempts.length, 0
    )
    const started = records.filter(
      record => record.history.slots.length > 0 || record.history.attempts.length > 0
    ).length

    const lessonRecent = records.flatMap(record =>
      record.history.attempts.map(attempt => ({
        id: `lesson-${record.lesson.slug}-${attempt.id}`,
        title: attempt.question_title,
        source: `Lesson: ${record.lesson.title}`,
        detail: `Exercise ${attempt.slot}`,
        passed: attempt.passed,
        xp: attempt.xp_awarded,
        submittedAt: attempt.submitted_at,
        url: `/lessons/${encodeURIComponent(record.lesson.slug)}`,
      }))
    )

    const practiceRecent = (practice?.exercises ?? []).flatMap(exercise =>
      exercise.attempts.map(attempt => ({
        id: `practice-${attempt.id}`,
        title: exercise.title,
        source: 'Free practice',
        detail: `${exercise.topic.replaceAll('_', ' ')} · ${exercise.difficulty}`,
        passed: attempt.passed,
        xp: attempt.xp_awarded,
        submittedAt: attempt.submitted_at,
        url: '/practice',
      }))
    )

    const recent = [...lessonRecent, ...practiceRecent]
      .sort((a, b) => Date.parse(b.submittedAt) - Date.parse(a.submittedAt))
      .slice(0, 5)

    const practiceXp = practice?.practice_xp ?? 0

    return {
      lessonCompleted,
      lessonXp,
      practiceXp,
      totalXp: lessonXp + practiceXp,
      completed: lessonCompleted + (practice?.completed_exercises ?? 0),
      attempts: lessonAttempts + (practice?.total_attempts ?? 0),
      started,
      recent,
    }
  }, [data])

  const activity = useMemo(() => {
    const days = Array.from({ length: 7 }, (_, index) => {
      const date = new Date()
      date.setHours(0, 0, 0, 0)
      date.setDate(date.getDate() - (6 - index))

      return {
        key: `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`,
        label: date.toLocaleDateString(undefined, { weekday: 'short' }),
        lessons: 0,
        practice: 0,
      }
    })

    const byDay = new Map(days.map(day => [day.key, day]))

    for (const record of data?.records ?? []) {
      for (const attempt of record.history.attempts) {
        const date = new Date(attempt.submitted_at)
        if (Number.isNaN(date.getTime())) continue
        const key = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
        const day = byDay.get(key)
        if (day) day.lessons += attempt.xp_awarded
      }
    }

    for (const exercise of data?.practice?.exercises ?? []) {
      for (const attempt of exercise.attempts) {
        const date = new Date(attempt.submitted_at)
        if (Number.isNaN(date.getTime())) continue
        const key = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
        const day = byDay.get(key)
        if (day) day.practice += attempt.xp_awarded
      }
    }

    return days
  }, [data])

  const learningInsight = useMemo(() => {
    const records = data?.records ?? []
    const slots = records.flatMap(record => record.history.slots)
    const completed = slots.filter(slot => slot.completed)
    const usedHints = completed.filter(slot => slot.hint_level > 0).length

    if (completed.length === 0) {
      return 'Complete a few exercises to start seeing learning insights.'
    }

    const hintPercent = Math.round(usedHints / completed.length * 100)

    if (hintPercent >= 50) {
      return `You used hints in ${usedHints} of ${completed.length} completed lesson exercises. Try solving your next challenge before revealing a hint.`
    }

    const needsPractice = records
      .map(record => ({
        title: record.lesson.title,
        failed: record.history.attempts.filter(attempt => !attempt.passed).length,
      }))
      .filter(record => record.failed > 0)
      .sort((a, b) => b.failed - a.failed)[0]

    if (needsPractice) {
      return `You have made several attempts in your lessons. ${needsPractice.title} may be worth reviewing before moving forward.`
    }

    return 'You are completing exercises with fewer difficulties. Keep practicing and try a more challenging question when ready.'
  }, [data])

  return (
    <section className="student-progress-page" aria-labelledby="student-progress-title">
      <header className="student-progress-heading">
        <div className="student-progress-heading-copy"><span className="student-progress-eyebrow"><span className="student-progress-eyebrow-dot" /> PYLEARN / LEARNING JOURNAL</span><h1 id="student-progress-title">Your progress, <em>in motion.</em></h1><p>A clear view of your Python journey. See what you have mastered and pick up right where you left off.</p></div>
        <button type="button" className="student-progress-refresh" onClick={() => setRevision(value => value + 1)} disabled={loading}><RefreshCw size={16} aria-hidden="true" /> Refresh</button>
      </header>
      {loading && <div className="student-progress-message" role="status">Loading your learning record…</div>}
      {error && <div className="student-progress-message" role="alert">{error} <button type="button" onClick={() => setRevision(value => value + 1)}>Try again</button></div>}
      {!loading && !error && data && <>
        {data.unavailable > 0 && <p className="student-progress-warning" role="status">Progress for {data.unavailable} {data.unavailable === 1 ? 'lesson' : 'lessons'} could not be loaded. The totals below cover available records only.</p>}
        <div className="student-progress-compact-summary">
          <div>
            <span>LEARNING OVERVIEW</span>
            <h2>Track your Python progress</h2>
            <div className="student-progress-overview-metrics">
              <span>{summary.completed} exercises completed</span>
              <span>{summary.totalXp} total XP</span>
              <span>{summary.started} lessons started</span>
            </div>
          </div>
          <Link to="/lessons">
            Explore lessons <ChevronRight size={16} />
          </Link>
        </div>
        <div className="student-progress-stats" aria-label="Learning totals">
          <Stat icon={<CheckCircle2 size={20}/>} label="Exercises completed" value={summary.completed} accent="blue" />
          <Stat icon={<Award size={20}/>} label="Total XP earned" value={summary.totalXp} accent="amber" />
          <Stat icon={<Code2 size={20}/>} label="Submissions" value={summary.attempts} accent="violet" />
          <Stat icon={<BookOpen size={20}/>} label="Lessons started" value={summary.started} accent="teal" />
        </div>
        <section className="student-progress-xp-breakdown" aria-label="XP earned by learning activity">
          <div className="student-progress-xp-heading">
            <h2>Where your XP comes from</h2>
            <strong>{summary.totalXp} XP total</strong>
          </div>
          <div className="student-progress-xp-track">
            {summary.totalXp > 0 && (
              <>
                <span
                  className="student-progress-xp-lessons"
                  style={{ width: `${summary.lessonXp / summary.totalXp * 100}%` }}
                />
                <span
                  className="student-progress-xp-practice"
                  style={{ width: `${summary.practiceXp / summary.totalXp * 100}%` }}
                />
              </>
            )}
          </div>
          <div className="student-progress-xp-sources">
            <span><i className="student-progress-xp-dot student-progress-xp-dot--lessons" /> Lessons <strong>{summary.lessonXp} XP</strong></span>
            <span><i className="student-progress-xp-dot student-progress-xp-dot--practice" /> Free practice <strong>{summary.practiceXp} XP</strong></span>
          </div>
        </section>

        <section className="student-progress-panel" aria-labelledby="lesson-progress-heading">
          <div className="student-progress-panel-title"><div><h2 id="lesson-progress-heading">Lesson progress</h2><p>Your learning path, one coding challenge at a time.</p></div><Link to="/lessons">Browse lessons <ChevronRight size={16}/></Link></div>
          {data.records.length === 0 && <div className="student-progress-empty">No published lessons are available yet.</div>}
          {data.records.length > 0 && summary.started === 0 && <p className="student-progress-empty">You haven't started any lesson exercises yet. Choose a lesson to begin.</p>}
          <div className="student-progress-chapters">
            {chaptersWithProgress.map(chapter => {
              const percent = chapter.total
                ? Math.round(chapter.completed / chapter.total * 100)
                : 0

              return (
                <details
                  className="student-progress-chapter-group"
                  key={chapter.title}
                >
                  <summary className="student-progress-chapter-toggle">
                    <div>
                      <h3>{chapter.title}</h3>
                      <p>
                        {chapter.records.length} lessons · {chapter.completed}
                        {' '}of {chapter.total} exercises completed
                      </p>
                    </div>
                    <div className="student-progress-chapter-result">
                      <strong>{percent}%</strong>
                      <ChevronRight size={18} />
                    </div>
                  </summary>

                  <div className="student-progress-lessons">
                    {chapter.records.map(({ lesson, history }) => {
                      const completed = history.slots.filter(
                        slot => slot.completed
                      ).length
                      const earned = history.slots.reduce(
                        (sum, slot) =>
                          sum + (slot.completed ? slot.xp_awarded : 0),
                        0
                      )
                      const progress = Math.round(completed / 6 * 100)

                      return (
                        <article className="student-progress-lesson" key={lesson.slug}>
                          <div className="student-progress-lesson-heading">
                            <div className="student-progress-lesson-identity">
                              <h3>{lesson.title}</h3>
                            </div>
                            <span className={
                              completed === 6
                                ? 'student-progress-status is-complete'
                                : 'student-progress-status'
                            }>
                              {completed === 6
                                ? 'Completed'
                                : completed ? 'In progress' : 'Not started'}
                            </span>
                          </div>

                          <div className="student-progress-track-label">
                            <span>{completed} of 6 exercises</span>
                            <strong>{progress}%</strong>
                          </div>

                          <div
                            className="student-progress-track"
                            role="progressbar"
                            aria-label={lesson.title + ' exercises completed'}
                            aria-valuenow={completed}
                            aria-valuemin={0}
                            aria-valuemax={6}
                          >
                            <div style={{ width: progress + '%' }} />
                          </div>

                          <div className="student-progress-lesson-footer">
                            <span>
                              <Award size={15} />
                              {earned} XP earned · {history.attempts.length} submissions
                            </span>
                            <Link to={'/lessons/' + encodeURIComponent(lesson.slug)}>
                              {completed === 6
                                ? 'Review lesson'
                                : completed ? 'Continue learning' : 'Start lesson'}
                              <ChevronRight size={16} />
                            </Link>
                          </div>
                        </article>
                      )
                    })}
                  </div>
                </details>
              )
            })}
          </div>
        </section>
        <details className="student-progress-panel student-progress-recent-details"><summary className="student-progress-recent-toggle"><div><h2>Recent submissions</h2><p>Review your latest coding attempts</p></div><ChevronRight size={18} /></summary>
          {summary.recent.length === 0 ? (
            <p className="student-progress-empty">Your submitted answers will appear here after you start practicing.</p>
          ) : (
            <div className="student-progress-activity">
              {summary.recent.map(item => (
                <Link className="student-progress-activity-row" to={item.url} key={item.id}>
                  <span className={item.passed ? 'student-progress-activity-icon is-passed' : 'student-progress-activity-icon'}>
                    {item.passed ? <CheckCircle2 size={18}/> : <Clock3 size={18}/>}
                  </span>
                  <span className="student-progress-activity-description">
                    <strong>{item.title}</strong>
                    <small>{item.source} · {item.detail} · {item.passed ? 'Correct' : 'Needs another try'}</small>
                  </span>
                  <span className="student-progress-activity-right">
                    <strong>+{item.xp} XP</strong>
                    <small>{Number.isNaN(Date.parse(item.submittedAt)) ? 'Saved attempt' : new Date(item.submittedAt).toLocaleDateString()}</small>
                  </span>
                </Link>
              ))}
            </div>
          )}
        </details>

        <section className="student-progress-panel student-progress-learning-activity">
          <div className="student-progress-panel-title">
            <div>
              <h2>Learning activity</h2>
              <p>XP earned over the last 7 days, from lessons and free practice.</p>
            </div>
          </div>

          <div className="student-progress-chart" role="img" aria-label="Daily XP from lessons and free practice over the last seven days">
            {activity.map(day => {
              const max = Math.max(3, ...activity.map(item => item.lessons + item.practice))
              const total = day.lessons + day.practice

              return (
                <div className="student-progress-chart-day" key={day.key}>
                  <strong>{total > 0 ? total : ''}</strong>
                  <div className="student-progress-chart-column">
                    {total > 0 && (
                      <div
                        className="student-progress-chart-stack"
                        style={{ height: `${total / max * 100}%` }}
                        title={`${day.label}: ${day.lessons} lesson XP, ${day.practice} practice XP`}
                      >
                        {day.practice > 0 && (
                          <span
                            className="student-progress-chart-practice"
                            style={{ flex: day.practice }}
                          />
                        )}
                        {day.lessons > 0 && (
                          <span
                            className="student-progress-chart-lessons"
                            style={{ flex: day.lessons }}
                          />
                        )}
                      </div>
                    )}
                  </div>
                  <small>{day.label}</small>
                </div>
              )
            })}
          </div>

          <div className="student-progress-chart-legend">
            <span><i className="student-progress-xp-dot student-progress-xp-dot--lessons" /> Lessons</span>
            <span><i className="student-progress-xp-dot student-progress-xp-dot--practice" /> Free practice</span>
          </div>

          <div className="student-progress-learning-insight">
            <strong>Learning insight</strong>
            <p>{learningInsight}</p>
          </div>
        </section>
      </>}
    </section>
  )
}

function Stat({ icon, label, value, accent }: { icon: React.ReactNode; label: string; value: number; accent: string }) {
  return <div className={`student-progress-stat student-progress-stat--${accent}`}><div className="student-progress-stat-icon" aria-hidden="true">{icon}</div><span>{label}</span><strong>{value.toLocaleString()}</strong></div>
}
