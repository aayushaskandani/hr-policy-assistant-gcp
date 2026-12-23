import type {
  ChatResponse,
  DocumentSummary,
  IngestionReport,
  MessageItem,
  SessionSummary,
  SystemStatus,
  UserProfile,
} from './types'

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    credentials: 'include',
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers ?? {}),
    },
  })
  if (res.status === 401) {
    throw new Error('UNAUTHORIZED')
  }
  if (!res.ok) {
    const errText = await res.text()
    let detail = errText
    try {
      const parsed = JSON.parse(errText)
      detail = parsed.detail ?? errText
    } catch {
      // keep raw
    }
    throw new Error(detail || `HTTP ${res.status}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  getStatus: () => request<SystemStatus>('/api/system/status'),
  getMe: () => request<UserProfile>('/api/auth/me'),
  logout: () => request<{ status: string }>('/api/auth/logout', { method: 'POST' }),
  listSessions: () => request<SessionSummary[]>('/api/sessions'),
  getSessionMessages: (sessionId: string) =>
    request<MessageItem[]>(`/api/sessions/${encodeURIComponent(sessionId)}`),
  deleteSession: (sessionId: string) =>
    request<{ deleted: boolean }>(`/api/sessions/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
    }),
  sendMessage: (message: string, sessionId: string | null, categoryFilter: string | null) =>
    request<ChatResponse>('/api/chat', {
      method: 'POST',
      body: JSON.stringify({
        message,
        session_id: sessionId,
        category_filter: categoryFilter && categoryFilter !== 'All' ? categoryFilter : null,
      }),
    }),
  submitFeedback: (sessionId: string, messageId: string, rating: 'up' | 'down', comment = '') =>
    request<{ saved: boolean }>('/api/feedback', {
      method: 'POST',
      body: JSON.stringify({ session_id: sessionId, message_id: messageId, rating, comment }),
    }),
  listDocuments: () => request<DocumentSummary[]>('/api/documents'),
  listCategories: () => request<string[]>('/api/categories'),
  uploadDocument: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return request<IngestionReport>('/api/documents/upload', {
      method: 'POST',
      body: fd,
    })
  },
  reindexDocuments: (force = false) =>
    request<IngestionReport>(`/api/documents/reindex?force=${force}`, { method: 'POST' }),
}
