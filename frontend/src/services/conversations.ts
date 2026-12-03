import api from './axios'
import { getWsTicket } from './auth'
import { resolveWsBaseUrl } from './notifications'

export type ConversationStatus = 'BOT_ACTIVE' | 'WAITING_AGENT' | 'HUMAN_ACTIVE' | 'CLOSED'

export interface ConversationUserRef {
  id: string
  full_name: string
  email: string
  role: string
  presence?: 'CONECTADO' | 'AUSENTE' | 'DESCONECTADO'
}

export interface ConversationMessageDTO {
  id: string
  conversation_id: string
  sender_id: string | null
  sender_type: 'CLIENT' | 'AGENT' | 'BOT' | 'SYSTEM'
  sender_name: string
  content: string
  attachments: unknown[]
  metadata: Record<string, unknown>
  is_flagged: boolean
  flag_reason: string | null
  delivered_at: string | null
  read_at: string | null
  created_at: string
}

export interface HandoffDTO {
  id: string
  status: 'PENDING' | 'ACCEPTED' | 'CANCELLED' | 'EXPIRED'
  summary: string
  requested_at: string | null
  accepted_at: string | null
  wait_seconds: number | null
  assigned_agent: ConversationUserRef | null
  accepted_by: ConversationUserRef | null
}

export interface ConversationDTO {
  id: string
  status: ConversationStatus
  mode: 'VIRTUAL' | 'HUMAN'
  client: ConversationUserRef | null
  guest_session_id: string | null
  agent: ConversationUserRef | null
  property_id: string | null
  property_title: string | null
  unread_count_client: number
  unread_count_agent: number
  flagged_messages_count: number
  last_message_at: string | null
  last_message: ConversationMessageDTO | null
  handoff: HandoffDTO | null
  created_at: string | null
  updated_at: string | null
  messages?: ConversationMessageDTO[]
}

export async function listConversations(statusFilter?: string): Promise<ConversationDTO[]> {
  const { data } = await api.get<{ results: ConversationDTO[] }>('/v1/conversations', {
    params: statusFilter ? { status: statusFilter } : undefined,
  })
  return data.results
}

export async function getConversation(id: string, guestSessionId?: string): Promise<ConversationDTO> {
  const { data } = await api.get<ConversationDTO>(`/v1/conversations/${encodeURIComponent(id)}`, {
    params: guestSessionId ? { guest_session_id: guestSessionId } : undefined,
  })
  return data
}

export async function sendConversationMessage(id: string, content: string): Promise<ConversationMessageDTO> {
  const { data } = await api.post<ConversationMessageDTO>(`/v1/conversations/${encodeURIComponent(id)}/messages`, { content })
  return data
}

export async function markConversationRead(id: string): Promise<void> {
  await api.post(`/v1/conversations/${encodeURIComponent(id)}/read`)
}

export async function acceptAgentConversation(id: string): Promise<ConversationDTO> {
  const { data } = await api.post<ConversationDTO>(`/v1/agent/conversations/${encodeURIComponent(id)}/accept`)
  return data
}

export async function closeAgentConversation(id: string): Promise<ConversationDTO> {
  const { data } = await api.post<ConversationDTO>(`/v1/agent/conversations/${encodeURIComponent(id)}/close`)
  return data
}

export async function connectConversationWs(
  conversationId: string,
  handlers: {
    onMessage?: (msg: ConversationMessageDTO) => void
    onTyping?: (payload: { user_id: string; is_typing: boolean }) => void
    onRead?: (payload: { reader_role: string; read_at: string }) => void
    onClosed?: () => void
  },
): Promise<WebSocket | null> {
  if (typeof WebSocket === 'undefined' || import.meta.env.VITE_ENABLE_MOCKS === 'true') {
    return null
  }
  try {
    const ticket = await getWsTicket()
    const ws = new WebSocket(
      `${resolveWsBaseUrl()}/ws/conversations/${encodeURIComponent(conversationId)}/?ticket=${encodeURIComponent(ticket)}`,
    )
    ws.onmessage = (ev) => {
      try {
        const parsed = JSON.parse(ev.data)
        if (parsed?.type === 'message' && parsed.data) handlers.onMessage?.(parsed.data)
        else if (parsed?.type === 'typing' && parsed.data) handlers.onTyping?.(parsed.data)
        else if (parsed?.type === 'read' && parsed.data) handlers.onRead?.(parsed.data)
        else if (parsed?.type === 'closed') handlers.onClosed?.()
      } catch {
        // Ignore
      }
    }
    return ws
  } catch {
    return null
  }
}

export async function connectAgentQueueWs(onUpdate: (conv: ConversationDTO) => void): Promise<WebSocket | null> {
  if (typeof WebSocket === 'undefined' || import.meta.env.VITE_ENABLE_MOCKS === 'true') {
    return null
  }
  try {
    const ticket = await getWsTicket()
    const ws = new WebSocket(`${resolveWsBaseUrl()}/ws/agent/queue/?ticket=${encodeURIComponent(ticket)}`)
    ws.onmessage = (ev) => {
      try {
        const parsed = JSON.parse(ev.data)
        if (parsed?.type === 'queue.updated' && parsed.data) onUpdate(parsed.data)
      } catch {
        // Ignore
      }
    }
    return ws
  } catch {
    return null
  }
}
