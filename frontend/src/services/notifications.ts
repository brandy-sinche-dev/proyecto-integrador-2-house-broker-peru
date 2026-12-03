import api from './axios'
import { getWsTicket } from './auth'

export interface AppNotification {
  id: string
  type: string
  channel: string
  subject: string
  body: string
  context: Record<string, unknown>
  appointment_id: string | null
  conversation_id: string | null
  property_id: string | null
  is_read: boolean
  read_at: string | null
  created_at: string
}

export async function getNotifications(unreadOnly = false): Promise<{ results: AppNotification[]; unread_count: number }> {
  const { data } = await api.get<{ results: AppNotification[]; unread_count: number }>('/v1/notifications', {
    params: unreadOnly ? { unread: 'true' } : undefined,
  })
  return data
}

export async function markNotificationRead(id: string): Promise<AppNotification> {
  const { data } = await api.patch<AppNotification>(`/v1/notifications/${encodeURIComponent(id)}/read`)
  return data
}

export async function markAllNotificationsRead(): Promise<{ marked_read: number }> {
  const { data } = await api.post<{ marked_read: number }>('/v1/notifications/read-all')
  return data
}

export function resolveWsBaseUrl(): string {
  const apiUrl = (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://localhost:8000/api'
  if (apiUrl.startsWith('http')) {
    return apiUrl.replace(/^http/, 'ws').replace(/\/api\/?$/, '')
  }
  if (typeof window !== 'undefined') {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    return `${proto}//${window.location.host}`
  }
  return 'ws://localhost:8000'
}

export async function connectNotificationsWs(
  onNotification: (item: AppNotification) => void,
): Promise<WebSocket | null> {
  if (typeof WebSocket === 'undefined' || import.meta.env.VITE_ENABLE_MOCKS === 'true') {
    return null
  }
  try {
    const ticket = await getWsTicket()
    const ws = new WebSocket(`${resolveWsBaseUrl()}/ws/notifications/?ticket=${encodeURIComponent(ticket)}`)
    ws.onmessage = (ev) => {
      try {
        const parsed = JSON.parse(ev.data)
        if (parsed?.type === 'notification' && parsed.data) {
          onNotification(parsed.data)
        }
      } catch {
        // Ignore malformed frame
      }
    }
    return ws
  } catch {
    return null
  }
}
