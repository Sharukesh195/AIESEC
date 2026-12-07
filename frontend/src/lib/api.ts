const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** Splits what a guest typed ("a@x.com, b@x.com") into lowercase emails, as the backend stores them. */
export function parseEmailList(text: string): string[] {
  return text
    .split(/[,\s]+/)
    .map((e) => e.trim().toLowerCase())
    .filter(Boolean)
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })

  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const errData = await res.json()
      if (typeof errData?.detail === 'string') {
        message = errData.detail
      } else if (Array.isArray(errData?.detail) && errData.detail[0]?.msg) {
        message = errData.detail[0].msg
      }
    } catch {
      // ignore non-json
    }
    throw new ApiError(res.status, message)
  }

  const contentType = res.headers.get('content-type') || ''
  if (contentType.includes('text/csv')) {
    return (await res.text()) as unknown as T
  }
  return (await res.json()) as T
}
