const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api";

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.split("; ").find((part) => part.startsWith(name + "="));
  return match ? decodeURIComponent(match.split("=").slice(1).join("=")) : null;
}

async function ensureCsrfCookie(): Promise<string> {
  let token = readCookie("csrftoken");
  if (!token) {
    const response = await fetch(`${API_BASE}/auth/csrf/`, { credentials: "include" });
    if (!response.ok) throw new Error("Could not initialize secure session.");
    token = readCookie("csrftoken");
  }
  if (!token) throw new Error("Security token is unavailable. Refresh and try again.");
  return token;
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (!["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)) {
    headers.set("X-CSRFToken", await ensureCsrfCookie());
  }
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    method,
    headers,
    credentials: "include",
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = typeof payload.detail === "string" ? payload.detail : `Request failed (${response.status}).`;
    throw new Error(message);
  }
  return payload as T;
}

export async function signIn(username: string, password: string) {
  return apiRequest<{ authenticated: boolean; user: { username: string; is_staff: boolean; is_client:boolean; client_accounts:Array<{id:number;name:string;slug:string;role:string;has_access:boolean}> } }>(
    "/auth/login/",
    { method: "POST", body: JSON.stringify({ username, password }) },
  );
}

export async function signOut() {
  return apiRequest<{ authenticated: boolean }>("/auth/logout/", { method: "POST" });
}

export { API_BASE };
