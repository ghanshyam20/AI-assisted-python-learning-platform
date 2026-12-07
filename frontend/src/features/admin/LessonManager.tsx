import { useState, type FormEvent } from "react";
import { adminApi, type Chapter, type Lesson } from "./adminApi";

type LessonManagerProps = {
  chapters: Chapter[];
  lessons: Lesson[];
  loading: boolean;
  onRefresh: () => Promise<void>;
};

export default function LessonManager({
  chapters,
  lessons,
  loading,
  onRefresh,
}: LessonManagerProps) {
  const [search, setSearch] = useState("");
  const [title, setTitle] = useState("");
  const [chapterId, setChapterId] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");
  const [success, setSuccess] = useState("");
  const [publishingId, setPublishingId] = useState<number | null>(null);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editChapterId, setEditChapterId] = useState("");
  const [editPosition, setEditPosition] = useState(1);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const busy = saving || publishingId !== null || deletingId !== null;

  function startEditing(lesson: Lesson) {
    setEditingId(lesson.id);
    setEditTitle(lesson.title);
    setEditChapterId(String(lesson.chapter));
    setEditPosition(lesson.position);
    setFormError("");
    setSuccess("");
  }

  async function saveLesson(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (editingId === null || busy || loading) return;

    if (
      !editTitle.trim() ||
      !editChapterId ||
      !Number.isInteger(editPosition) ||
      editPosition < 0
    ) {
      setFormError("Enter a lesson title, chapter, and valid position.");
      return;
    }

    setSaving(true);
    setFormError("");
    setSuccess("");

    try {
      await adminApi.lessons.update(editingId, {
        title: editTitle.trim(),
        chapter: Number(editChapterId),
        position: editPosition,
      });
      setEditingId(null);
      await onRefresh();
      setSuccess("Lesson updated successfully.");
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Unable to update lesson.");
    } finally {
      setSaving(false);
    }
  }

  async function deleteLesson(lesson: Lesson) {
    if (busy || loading) return;

    const confirmed = window.confirm(
      `Permanently delete lesson "${lesson.title}" and its pages, content, and associated student activity? This cannot be undone.`
    );
    if (!confirmed) return;

    setDeletingId(lesson.id);
    setFormError("");
    setSuccess("");

    try {
      await adminApi.lessons.remove(lesson.id);
      if (editingId === lesson.id) setEditingId(null);
      await onRefresh();
      setSuccess("Lesson deleted successfully.");
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Unable to delete lesson.");
    } finally {
      setDeletingId(null);
    }
  }

  const filteredLessons = lessons.filter((lesson) =>
    `${lesson.title} ${lesson.chapter_title}`
      .toLowerCase()
      .includes(search.toLowerCase().trim())
  );

  async function createLesson(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!title.trim() || !chapterId) {
      setFormError("Enter a lesson title and select a chapter.");
      return;
    }

    setSaving(true);
    setFormError("");
    setSuccess("");

    try {
      // New lessons are always drafts. Publication will be handled by
      // a separate validated workflow once page editing is complete.
      await adminApi.lessons.create({
        title: title.trim(),
        chapter: Number(chapterId),
        published: false,
      });

      setTitle("");
      setChapterId("");
      setSuccess("Draft lesson created successfully.");

      await onRefresh();
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Unable to create lesson."
      );
    } finally {
      setSaving(false);
    }
  }


  // Update publication status through the existing admin API.
  // Django remains responsible for checking staff permissions.
  async function togglePublish(lesson: Lesson) {
    if (busy || loading) return;
    setPublishingId(lesson.id);
    setFormError("");
    setSuccess("");

    try {
      await adminApi.lessons.update(lesson.id, {
        published: !lesson.published,
      });

      await onRefresh();

      setSuccess(
        lesson.published
          ? "Lesson unpublished successfully."
          : "Lesson published successfully."
      );
    } catch (err) {
      setFormError(
        err instanceof Error
          ? err.message
          : "Unable to update lesson publication status."
      );
    } finally {
      setPublishingId(null);
    }
  }

  return (
    <section id="lessons" className="admin-lessons">
      <div className="admin-section-heading">
        <h2>Lesson Management</h2>
        <span>Database connected</span>
      </div>

      <form onSubmit={createLesson}>
        <h3>Create Draft Lesson</h3>

        <input
          type="text"
          placeholder="Lesson title"
          aria-label="Lesson title"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          disabled={saving || loading}
          required
        />

        <select
          aria-label="Select chapter"
          value={chapterId}
          onChange={(event) => setChapterId(event.target.value)}
          disabled={saving || loading || chapters.length === 0}
          required
        >
          <option value="">Select a chapter</option>
          {chapters.map((chapter) => (
            <option key={chapter.id} value={chapter.id}>
              {chapter.title}
              {!chapter.published ? " (Draft)" : ""}
            </option>
          ))}
        </select>

        {chapters.length === 0 && !loading && (
          <p>No chapters available. Create a chapter first.</p>
        )}

        <button
          type="submit"
          disabled={saving || loading || chapters.length === 0}
        >
          {saving ? "Saving..." : "Create Lesson"}
        </button>

        {formError && <p role="alert" className="admin-error-text">{formError}</p>}
        {success && <p role="status" className="admin-success-text">{success}</p>}
      </form>

      {editingId !== null && (
        <form className="admin-edit-form" onSubmit={saveLesson}>
          <h3>Edit Lesson</h3>

          <label htmlFor="edit-lesson-title">Lesson title</label>
          <input
            id="edit-lesson-title"
            value={editTitle}
            onChange={(event) => setEditTitle(event.target.value)}
            disabled={busy}
            required
          />

          <label htmlFor="edit-lesson-chapter">Chapter</label>
          <select
            id="edit-lesson-chapter"
            value={editChapterId}
            onChange={(event) => setEditChapterId(event.target.value)}
            disabled={busy}
            required
          >
            {chapters.map((chapter) => (
              <option key={chapter.id} value={chapter.id}>
                {chapter.title}
              </option>
            ))}
          </select>

          <label htmlFor="edit-lesson-position">Position</label>
          <input
            id="edit-lesson-position"
            type="number"
            min="0"
            step="1"
            value={editPosition}
            onChange={(event) => setEditPosition(Number(event.target.value))}
            disabled={busy}
            required
          />

          <div className="admin-edit-actions">
            <button type="submit" disabled={busy || loading}>
              {saving ? "Saving..." : "Save Changes"}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => setEditingId(null)}
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      <input
        type="search"
        placeholder="Search lessons..."
        aria-label="Search lessons"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />

      {/* Publication feedback is visible even below the search field. */}
      {formError && <p role="alert" className="admin-error-text">{formError}</p>}
      {success && <p role="status" className="admin-success-text">{success}</p>}

      <div className="admin-table-wrap">
        <table>
          <thead>
            <tr>
              <th>Lesson</th>
              <th>Chapter</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={4}>Loading lessons...</td>
              </tr>
            ) : filteredLessons.length === 0 ? (
              <tr>
                <td colSpan={4}>
                  {lessons.length === 0
                    ? "No lessons created yet."
                    : "No matching lessons found."}
                </td>
              </tr>
            ) : (
              filteredLessons.map((lesson) => (
                <tr key={lesson.id}>
                  <td>{lesson.title}</td>
                  <td>{lesson.chapter_title}</td>
                  <td>
                    <span
                      className={`admin-status ${
                        lesson.published ? "published" : "draft"
                      }`}
                    >
                      {lesson.published ? "Published" : "Draft"}
                    </span>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="admin-action admin-action-edit"
                      disabled={busy || loading}
                      onClick={() => startEditing(lesson)}
                    >
                      Edit
                    </button>
                    {/* Toggle publication without changing lesson content. */}
                    <button
                      type="button"
                      className="admin-action admin-action-edit"
                      disabled={busy || loading}
                      onClick={() => void togglePublish(lesson)}
                    >
                      {publishingId === lesson.id
                        ? "Saving..."
                        : lesson.published
                          ? "Unpublish"
                          : "Publish"}
                    </button>
                    <button
                      type="button"
                      className="admin-action admin-action-delete"
                      disabled={busy || loading}
                      onClick={() => void deleteLesson(lesson)}
                    >
                      {deletingId === lesson.id ? "Deleting..." : "Delete"}
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
