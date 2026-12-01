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
                      <button type="button" className="user-view-button" onClick={() => setSelectedId(user.id)}>
                        View
                      </button>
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
        </div>
      )}
    </section>
  );
}
