import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw, Search, UserRound, Users } from "lucide-react";
import "./UserManagement.css";

// Only account fields explicitly returned by the staff-only Django endpoint.
// Never request password hashes, authentication tokens or other private fields.
type ManagedUser = {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  is_active: boolean;
  is_staff: boolean;
  date_joined: string;
};

const USERS_ENDPOINT = "/api/auth/manage/users/";

type StudentActivity = {
  user: ManagedUser;
  summary: {
    xp: number;
    current_streak: number;
    longest_streak: number;
    last_active_date: string | null;
    lessons_with_activity: number;
    generated_exercises: number;
    coding_attempts: number;
    passed_attempts: number;
    completed_lesson_slots: number;
    quiz_attempts: number;
    completed_quizzes: number;
    ai_tutor_questions: number;
    ai_generation_requests: number;
  };
  recent_attempts: {
    exercise_title: string;
    lesson_title: string | null;
    passed: boolean;
    xp_awarded: number;
    created_at: string;
  }[];
  recent_quizzes: {
    lesson_title: string;
    score: number;
    completed: boolean;
    created_at: string;
  }[];
};

function displayName(user: ManagedUser): string {
  return `${user.first_name} ${user.last_name}`.trim() || user.email;
}

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Not available" : date.toLocaleDateString();
}

// Reject unexpected API responses rather than silently displaying incorrect data.
function isManagedUser(value: unknown): value is ManagedUser {
  if (!value || typeof value !== "object") return false;
  const user = value as Record<string, unknown>;
  return (
    typeof user.id === "number" &&
    typeof user.email === "string" &&
    typeof user.first_name === "string" &&
    typeof user.last_name === "string" &&
    typeof user.is_active === "boolean" &&
    typeof user.is_staff === "boolean" &&
    typeof user.date_joined === "string"
  );
}

export default function UserManagement() {
  const [users, setUsers] = useState<ManagedUser[]>([]);
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [activity, setActivity] = useState<StudentActivity | null>(null);
  const [activityLoading, setActivityLoading] = useState(false);
  const [activityError, setActivityError] = useState("");
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [deleteError, setDeleteError] = useState("");
  const [deleteSuccess, setDeleteSuccess] = useState("");

  async function deleteUser(user: ManagedUser) {
    if (deletingId !== null || user.is_staff) return;

    const confirmed = window.confirm(
      `Permanently delete "${displayName(user)}" (${user.email}) and their learning data? This cannot be undone.`
    );
    if (!confirmed) return;

    setDeletingId(user.id);
    setDeleteError("");
    setDeleteSuccess("");

    try {
      const csrfResponse = await fetch("/api/auth/csrf/", {
        credentials: "include",
      });
      if (!csrfResponse.ok) {
        throw new Error("Unable to verify your session. Please try again.");
      }

      const csrfToken = document.cookie
        .split("; ")
        .find((cookie) => cookie.startsWith("csrftoken="))
        ?.split("=")[1];

      if (!csrfToken) {
        throw new Error("CSRF token is missing. Refresh the page and try again.");
      }

      const response = await fetch(
        `${USERS_ENDPOINT}${user.id}/`,
        {
          method: "DELETE",
          credentials: "include",
          headers: {
            "X-CSRFToken": decodeURIComponent(csrfToken),
          },
        }
      );

      if (!response.ok) {
        throw new Error(
          response.status === 403
            ? "You do not have permission to delete this account."
            : `Unable to delete user (HTTP ${response.status}).`
        );
      }

      if (selectedId === user.id) setSelectedId(null);
      setUsers((current) => current.filter((item) => item.id !== user.id));
      setDeleteSuccess(`User ${user.email} deleted successfully.`);
      refresh();
    } catch (reason) {
      setDeleteError(
        reason instanceof Error ? reason.message : "Unable to delete user."
      );
    } finally {
      setDeletingId(null);
    }
  }

  // Abort obsolete requests when leaving the page or starting a refresh.
  // Django session cookies authenticate the request; staff access is enforced by Django.
  useEffect(() => {
    const controller = new AbortController();
    async function loadUsers() {
      setLoading(true);
      setError("");
      try {
        const response = await fetch(USERS_ENDPOINT, {
          credentials: "include",
          signal: controller.signal,
          headers: { Accept: "application/json" },
        });
        if (!response.ok) {
          if (response.status === 401 || response.status === 403) {
            throw new Error("Administrator access is required to view users.");
          }
          if (response.status === 404) {
            throw new Error("The user management service is not available yet.");
          }
          throw new Error(`Unable to load users (HTTP ${response.status}).`);
        }
        const data: unknown = await response.json();
        if (!Array.isArray(data) || !data.every(isManagedUser)) {
          throw new Error("The server returned an unexpected users response.");
        }
        if (!controller.signal.aborted) setUsers(data);
      } catch (reason) {
        if (!controller.signal.aborted) {
          setUsers([]);
          setError(reason instanceof Error ? reason.message : "Unable to load users.");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void loadUsers();
    return () => controller.abort();
  }, [reloadKey]);

  const refresh = useCallback(() => setReloadKey((key) => key + 1), []);
  const filteredUsers = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return users;
    return users.filter((user) =>
      [displayName(user), user.email].some((value) => value.toLowerCase().includes(query)),
    );
  }, [users, search]);
  const selectedUser = users.find((user) => user.id === selectedId) ?? null;

  useEffect(() => {
    if (selectedId === null) {
      setActivity(null);
      setActivityError("");
      setActivityLoading(false);
      return;
    }

    const controller = new AbortController();
    setActivity(null);
    setActivityError("");
    setActivityLoading(true);

    async function loadActivity() {
      try {
        const response = await fetch(
          `/api/auth/manage/users/${selectedId}/activity/`,
          {
            credentials: "include",
            signal: controller.signal,
            headers: { Accept: "application/json" },
          },
        );

        if (!response.ok) {
          throw new Error(
            response.status === 403
              ? "Administrator access is required."
              : `Unable to load student activity (HTTP ${response.status}).`,
          );
        }

        const data: StudentActivity = await response.json();

        if (!controller.signal.aborted) {
          setActivity(data);
        }
      } catch (reason) {
        if (!controller.signal.aborted) {
          setActivityError(
            reason instanceof Error ? reason.message : "Unable to load activity.",
          );
        }
      } finally {
        if (!controller.signal.aborted) setActivityLoading(false);
      }
    }

    void loadActivity();
    return () => controller.abort();
  }, [selectedId]);

  return (
    <section className="user-management">
      <div className="user-management-heading">
        <div>
          <h2>User Management</h2>
          <p>View registered users and their account information.</p>
        </div>
        <button type="button" className="user-refresh-button" onClick={refresh} disabled={loading}>
          <RefreshCw size={16} /> Refresh Users
        </button>
      </div>

      <div className="user-summary-card">
        <div className="user-summary-icon"><Users size={23} /></div>
        <div>
          <span>Registered Users</span>
          <strong>{loading ? "…" : error ? "—" : users.length}</strong>
        </div>
      </div>

      <div className="user-management-card">
        <div className="user-list-header">
          <div>
            <h3>All Users</h3>
            <p>Search users and select a row to view details.</p>
          </div>
        </div>
        <label className="user-search-field">
          <Search size={18} />
          <input
            type="search"
            placeholder="Search by name or email"
            aria-label="Search users"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            disabled={loading || Boolean(error)}
          />
        </label>

        {deleteError && (
          <div className="user-message user-message-error" role="alert">
            {deleteError}
          </div>
        )}
        {deleteSuccess && (
          <div className="user-message" role="status">
            {deleteSuccess}
          </div>
        )}
        {loading && <div className="user-message" role="status">Loading registered users…</div>}
        {!loading && error && (
          <div className="user-message user-message-error" role="alert">
            <strong>Could not load registered users</strong>
            <p>{error}</p>
            <button type="button" className="user-refresh-button" onClick={refresh}>Try Again</button>
          </div>
        )}
        {!loading && !error && (
          <div className="user-table-scroll">
            <table className="user-table">
              <thead>
                <tr>
                  <th scope="col">User</th>
                  <th scope="col">Email</th>
                  <th scope="col">Role</th>
                  <th scope="col">Status</th>
                  <th scope="col">Joined</th>
                  <th scope="col">Details</th>
                </tr>
              </thead>
              <tbody>
                {filteredUsers.map((user) => (
                  <tr key={user.id}>
                    <td><strong>{displayName(user)}</strong></td>
                    <td>{user.email}</td>
                    <td>{user.is_staff ? "Staff" : "Student"}</td>
                    <td>
                      <span className={user.is_active ? "user-status user-status-active" : "user-status user-status-inactive"}>
                        {user.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td>{formatDate(user.date_joined)}</td>
                    <td>
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <button
                          type="button"
                          className="user-view-button"
                          onClick={() => setSelectedId(user.id)}
                        >
                          View
                        </button>
                        {!user.is_staff && (
                          <button
                            type="button"
                            className="user-view-button"
                            style={{ color: "#dc2626" }}
                            disabled={deletingId !== null}
                            onClick={() => void deleteUser(user)}
                          >
                            {deletingId === user.id ? "Deleting..." : "Delete"}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {filteredUsers.length === 0 && (
              <div className="user-message">
                {search.trim() ? "No users match your search." : "No registered users found."}
              </div>
            )}
          </div>
        )}
      </div>

      {selectedUser && (
        <div className="user-details-card">
          <div className="user-details-heading">
            <h3><UserRound size={19} /> User Details</h3>
            <button type="button" onClick={() => setSelectedId(null)} aria-label="Close user details">Close</button>
          </div>
          <dl className="user-details-grid">
            <div><dt>Full Name</dt><dd>{displayName(selectedUser)}</dd></div>
            <div><dt>Email</dt><dd>{selectedUser.email}</dd></div>
            <div><dt>Role</dt><dd>{selectedUser.is_staff ? "Staff" : "Student"}</dd></div>
            <div><dt>Account Status</dt><dd>{selectedUser.is_active ? "Active" : "Inactive"}</dd></div>
            <div><dt>Joined</dt><dd>{formatDate(selectedUser.date_joined)}</dd></div>
          </dl>

          {activityLoading && (
            <p className="user-activity-message" role="status">
              Loading student activity…
            </p>
          )}

          {activityError && (
            <p className="user-activity-message" role="alert">
              {activityError}
            </p>
          )}

          {activity && activity.user.id === selectedUser.id && (
            <div className="user-activity">
              <h3>Learning Overview</h3>

              <div className="user-activity-stats">
                {[
                  ["Total XP", activity.summary.xp],
                  ["Current Streak", activity.summary.current_streak],
                  ["Longest Streak", activity.summary.longest_streak],
                  ["Lessons with Activity", activity.summary.lessons_with_activity],
                  ["Generated Exercises", activity.summary.generated_exercises],
                  ["Coding Attempts", activity.summary.coding_attempts],
                  ["Passed Attempts", activity.summary.passed_attempts],
                  ["Completed Lesson Slots", activity.summary.completed_lesson_slots],
                  ["Quiz Attempts", activity.summary.quiz_attempts],
                  ["Completed Quizzes", activity.summary.completed_quizzes],
                  ["AI Tutor Questions", activity.summary.ai_tutor_questions],
                  ["AI Generation Requests", activity.summary.ai_generation_requests],
                ].map(([label, value]) => (
                  <div className="user-activity-stat" key={label}>
                    <span>{label}</span>
                    <strong>{value}</strong>
                  </div>
                ))}
              </div>

              <p>
                Last recorded learning date:{" "}
                {activity.summary.last_active_date
                  ? formatDate(activity.summary.last_active_date)
                  : "Not available"}
              </p>

              <h3>Recent Coding Attempts</h3>
              {activity.recent_attempts.length === 0 ? (
                <p>No coding attempts recorded.</p>
              ) : (
                <div className="user-table-scroll">
                  <table className="user-table">
                    <thead>
                      <tr>
                        <th>Exercise</th>
                        <th>Lesson</th>
                        <th>Result</th>
                        <th>XP</th>
                        <th>Date</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activity.recent_attempts.map((attempt, index) => (
                        <tr key={`${attempt.created_at}-${index}`}>
                          <td>{attempt.exercise_title}</td>
                          <td>{attempt.lesson_title || "Independent Practice"}</td>
                          <td>{attempt.passed ? "Passed" : "Failed"}</td>
                          <td>{attempt.xp_awarded}</td>
                          <td>{formatDate(attempt.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <h3>Recent Quiz Attempts</h3>
              {activity.recent_quizzes.length === 0 ? (
                <p>No quiz attempts recorded.</p>
              ) : (
                <div className="user-table-scroll">
                  <table className="user-table">
                    <thead>
                      <tr>
                        <th>Lesson</th>
                        <th>Score</th>
                        <th>Status</th>
                        <th>Date</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activity.recent_quizzes.map((quiz, index) => (
                        <tr key={`${quiz.created_at}-${index}`}>
                          <td>{quiz.lesson_title}</td>
                          <td>{quiz.completed ? `${quiz.score}/10` : "—"}</td>
                          <td>{quiz.completed ? "Completed" : "In Progress"}</td>
                          <td>{formatDate(quiz.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <p className="user-activity-note">
                Learning activity is based on saved exercises, quizzes, and AI tutor
                interactions. Individual lesson-page visits are not tracked.
              </p>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
