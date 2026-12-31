export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

let memoryAccessToken: string | null = null;

export function setAccessToken(token: string | null) {
  memoryAccessToken = token;
}

export function getAccessToken(): string | null {
  return memoryAccessToken;
}

export function saveGuestToken(analysisId: string, token: string) {
  if (typeof window !== "undefined") {
    localStorage.setItem(`guest_token:${analysisId}`, token);
  }
}

export function getGuestToken(analysisId: string): string | null {
  if (typeof window !== "undefined") {
    return localStorage.getItem(`guest_token:${analysisId}`);
  }
  return null;
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function parseError(res: Response): Promise<ApiError> {
  try {
    const data = await res.json();
    const err = data?.error;
    return new ApiError(res.status, err?.code || "ERROR", err?.message || `HTTP ${res.status}`);
  } catch {
    return new ApiError(res.status, "ERROR", `Request failed with status ${res.status}`);
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  guestToken?: string | null,
  retryOn401 = true
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (memoryAccessToken) {
    headers.set("Authorization", `Bearer ${memoryAccessToken}`);
  }
  if (guestToken) {
    headers.set("X-Guest-Token", guestToken);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (res.status === 401 && retryOn401 && !path.startsWith("/auth/")) {
    const refreshed = await fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    });
    if (refreshed.ok) {
      const data = await refreshed.json();
      setAccessToken(data.access_token);
      return apiFetch<T>(path, options, guestToken, false);
    }
    setAccessToken(null);
  }

  if (!res.ok) {
    throw await parseError(res);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}
