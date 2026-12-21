const base = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api"
).replace(/\/$/, "");
const store = sessionStorage;
let refreshing;

export function signOut() {
  store.removeItem("ck-access");
  store.removeItem("ck-refresh");
  store.removeItem("ck-name");
  window.dispatchEvent(new Event("ck-logout"));
}

export function currentUser() {
  return store.getItem("ck-name");
}

async function send(path, method, body, token, signal) {
  const headers = {};
  if (token) headers.Authorization = "Bearer " + token;
  if (body) headers["Content-Type"] = "application/json";
  const response = await fetch(base + path, {
    method,
    headers,
    signal,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.ok && response.headers?.get("content-type")?.includes("application/pdf")) {
    return response.blob();
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const message =
      data?.detail ||
      (data &&
        Object.entries(data)
          .map(
            ([key, val]) =>
              key.replaceAll("_", " ") + ": " + [val].flat().join(" "),
          )
          .join(" ")) ||
      "Request failed (" + response.status + ")";
    throw Object.assign(new Error(message), { status: response.status });
  }
  return data;
}

export async function login({ username, password, email }) {
  username = username.trim();
  if (email !== undefined)
    await send("/auth/register", "POST", {
      username,
      email: email.trim(),
      password,
    });
  const tokens = await send("/auth/login", "POST", { username, password });
  store.setItem("ck-access", tokens.access);
  store.setItem("ck-refresh", tokens.refresh);
  store.setItem("ck-name", username);
  return username;
}

async function renew() {
  const refresh = store.getItem("ck-refresh");
  try {
    const result = await send("/auth/refresh", "POST", { refresh });
    if (refresh !== store.getItem("ck-refresh"))
      throw new Error("Session changed");
    store.setItem("ck-access", result.access);
    return result.access;
  } catch (e) {
    if (e.status === 401 && refresh === store.getItem("ck-refresh")) signOut();
    throw e;
  } finally {
    refreshing = null;
  }
}

export async function api(path, method = "GET", body, signal) {
  const token = store.getItem("ck-access");
  try {
    return await send(path, method, body, token, signal);
  } catch (e) {
    if (e.status !== 401 || !currentUser()) throw e;
    const fresh =
      token !== store.getItem("ck-access")
        ? store.getItem("ck-access")
        : await (refreshing ??= renew());
    return send(path, method, body, fresh, signal);
  }
}

export async function canManage() {
  // DRF checks IsAdminUser on OPTIONS without performing a seat update.
  try {
    await api("/events/0/add-seats", "OPTIONS");
    return true;
  } catch (e) {
    if (e.status === 403) return false;
    throw e;
  }
}
