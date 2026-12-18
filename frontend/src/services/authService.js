const API_BASE = "/api";
export const TOKEN_KEY = "loechat_session_token";

async function authRequest(endpoint, options = {}) {
  const response = await fetch(`${API_BASE}/auth/${endpoint}`, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(options.headers || {})
    }
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.message || "Authentication request failed.");
  }
  return data;
}

export async function loginUser(credentials) {
  const data = await authRequest("login", {
    method: "POST",
    body: JSON.stringify(credentials)
  });
  if (!data.token) throw new Error("The server did not return a session token.");
  sessionStorage.setItem(TOKEN_KEY, data.token);
  return data;
}

export async function registerUser(details) {
  const data = await authRequest("register", {
    method: "POST",
    body: JSON.stringify(details)
  });
  if (!data.token) throw new Error("The server did not return a session token.");
  sessionStorage.setItem(TOKEN_KEY, data.token);
  return data;
}

export async function getCurrentUser() {
  const token = sessionStorage.getItem(TOKEN_KEY);
  if (!token) return null;

  const response = await fetch(`${API_BASE}/auth/me`, {
    headers: { Authorization: `Bearer ${token}` }
  });
  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    sessionStorage.removeItem(TOKEN_KEY);
    throw new Error(data.message || "Your session has expired.");
  }
  return data.user;
}

export async function logoutUser() {
  const token = sessionStorage.getItem(TOKEN_KEY);
  if (!token) return;

  const response = await fetch(`${API_BASE}/auth/logout`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` }
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.message || "Could not revoke the session.");
  }
}
