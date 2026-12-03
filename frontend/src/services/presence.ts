import api from './axios'

export type PresenceState = 'CONECTADO' | 'AUSENTE' | 'DESCONECTADO'

export interface AgentPresenceItem {
  id: string
  full_name: string
  email: string
  role: string
  is_active: boolean
  presence: PresenceState
  last_login: string | null
}

export async function sendPresenceHeartbeat(status: PresenceState = 'CONECTADO'): Promise<{ user_id: string; presence: PresenceState }> {
  const { data } = await api.post<{ user_id: string; presence: PresenceState }>('/v1/presence/heartbeat', { status })
  return data
}

export async function getAgentsPresence(): Promise<AgentPresenceItem[]> {
  const { data } = await api.get<{ results: AgentPresenceItem[] }>('/v1/admin/agents/presence')
  return data.results
}
