import api from './axios'
import type { ConversationDTO, ConversationMessageDTO } from './conversations'
import type { PresenceState } from './presence'

export interface AdminUserDTO {
  id: string
  email: string
  full_name: string
  phone: string | null
  role: 'CLIENTE' | 'AGENTE' | 'ADMINISTRADOR'
  is_active: boolean
  created_at: string
  appointments_count?: number
  presence?: PresenceState
}

export interface AdminDashboardDTO {
  kpis: {
    active_agents: number
    total_agents: number
    total_clients: number
    appointments_month: number
    appointments_pending: number
    appointments_confirmed: number
    appointments_completed: number
    conversion_rate: number
    total_properties: number
    available_properties: number
    closed_properties: number
    active_conversations: number
    waiting_handoffs: number
    flagged_messages: number
  }
  upcoming_appointments: Array<{
    id: string
    property_title: string
    client_name: string
    agent_name: string
    scheduled_at: string
    status: string
    source: string
  }>
  agent_performance: Array<{
    id: string
    full_name: string
    email: string
    is_active: boolean
    presence: PresenceState
    appointments_count: number
    completed_appointments: number
    properties_count: number
  }>
  top_properties: Array<{
    id: string
    title: string
    mode: string
    status: string
    price: number
    currency: 'PEN' | 'USD'
    appointments_count: number
  }>
}

export interface AdminReportsDTO {
  properties_by_status: Array<{ status: string; count: number }>
  properties_by_mode: Array<{ mode: string; count: number; total_value: number }>
  appointments_by_status: Array<{ status: string; count: number }>
  appointments_by_source: Array<{ source: string; count: number }>
  generated_at: string
}

export interface AuditLogDTO {
  id: number
  actor: string
  actor_role: string
  action: string
  entity_type: string
  entity_id: string
  before_snapshot: Record<string, unknown> | null
  after_snapshot: Record<string, unknown> | null
  created_at: string
}

export interface AIMonitoringDTO {
  metrics: {
    total_sessions: number
    fallback_sessions: number
    total_recommendations: number
    clicked_recommendations: number
    click_through_rate: number
    appointment_conversions: number
    avg_latency_ms: number
    total_prompt_tokens: number
    total_completion_tokens: number
    hallucination_count: number
    fallback_event_count: number
    total_handoffs: number
    avg_handoff_wait_seconds: number
  }
  recent_sessions: Array<{
    id: string
    conversation_id: string
    client_name: string
    provider: string
    model_name: string
    status: string
    turns_count: number
    preferences: Record<string, unknown>
    fallback_reason: string | null
    started_at: string
  }>
}

export async function getAdminDashboard(): Promise<AdminDashboardDTO> {
  const { data } = await api.get<AdminDashboardDTO>('/v1/admin/dashboard')
  return data
}

export async function getAdminReports(): Promise<AdminReportsDTO> {
  const { data } = await api.get<AdminReportsDTO>('/v1/admin/reports')
  return data
}

export async function downloadAdminReportsCsv(): Promise<Blob> {
  const { data } = await api.get<Blob>('/v1/admin/reports/export', { responseType: 'blob' })
  return data
}

export async function getAdminAuditLogs(): Promise<AuditLogDTO[]> {
  const { data } = await api.get<{ results: AuditLogDTO[] }>('/v1/admin/audit')
  return data.results
}

export async function getAdminAIMonitoring(): Promise<AIMonitoringDTO> {
  const { data } = await api.get<AIMonitoringDTO>('/v1/admin/ai-monitoring')
  return data
}

export async function listAdminUsers(params?: { role?: string; is_active?: string; search?: string }): Promise<AdminUserDTO[]> {
  const { data } = await api.get<{ results: AdminUserDTO[] }>('/v1/admin/users', { params })
  return data.results
}

export async function createAdminUser(payload: {
  email: string
  full_name: string
  password: string
  phone?: string
  role: 'AGENTE' | 'ADMINISTRADOR' | 'CLIENTE'
}): Promise<AdminUserDTO> {
  const { data } = await api.post<AdminUserDTO>('/v1/admin/users', payload)
  return data
}

export async function updateAdminUserStatus(id: string, is_active: boolean): Promise<AdminUserDTO> {
  const { data } = await api.patch<AdminUserDTO>(`/v1/admin/users/${encodeURIComponent(id)}/status`, { is_active })
  return data
}

export async function listAdminConversations(params?: { status?: string; unanswered?: string; flagged?: string }): Promise<ConversationDTO[]> {
  const { data } = await api.get<{ results: ConversationDTO[] }>('/v1/admin/conversations', { params })
  return data.results
}

export async function flagAdminMessage(
  messageId: string,
  is_flagged: boolean,
  flag_reason?: string,
): Promise<ConversationMessageDTO> {
  const { data } = await api.patch<ConversationMessageDTO>(
    `/v1/admin/conversations/messages/${encodeURIComponent(messageId)}/flag`,
    { is_flagged, flag_reason },
  )
  return data
}
