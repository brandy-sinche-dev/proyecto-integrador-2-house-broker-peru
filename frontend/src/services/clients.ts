import api from './axios'

export type LeadStage = 'NUEVO' | 'CONTACTADO' | 'VISITA_AGENDADA' | 'GANADO' | 'PERDIDO'

export interface ClientDirectoryEntry {
  id: string
  full_name: string
  email: string
  phone: string | null
  is_active: boolean
  preferred_district: string | null
  budget_min: number | null
  budget_max: number | null
  budget_currency: 'PEN' | 'USD'
  interest_level: number | null
  lead_stage: LeadStage
  appointments_count: number
}

export interface ClientProfileDetail {
  id: string
  full_name: string
  email: string | null
  phone: string | null
  is_active: boolean
  created_at: string
  updated_at: string
  budget_min: number | null
  budget_max: number | null
  budget_currency: 'PEN' | 'USD'
  preferred_district: string | null
  preferences: Record<string, unknown> | null
  interest_level: number | null
  summary: {
    appointments_total: number
    appointments_upcoming: number
    appointments_completed: number
    appointments_cancelled: number
    appointments_no_show: number
    properties_total: number
    favorite_properties_total: number
    last_appointment_at: string | null
    next_appointment_at: string | null
  }
  associated_properties: Array<{
    id: string
    title: string
    district: string | null
    address: string
    price: number
    currency: 'PEN' | 'USD'
    property_type: string
    status: string
    appointments_count: number
  }>
}

export interface ClientNoteDTO {
  id: string
  client_id: string
  author: { id: string; full_name: string }
  appointment_id: string | null
  body: string
  interest_level: number | null
  client_showed_up: boolean | null
  counteroffer_amount: number | null
  counteroffer_currency: 'PEN' | 'USD' | null
  followup_at: string | null
  created_at: string
}

export interface ClientHistoryEntryDTO {
  id: string
  type: 'APPOINTMENT' | 'STATUS_CHANGE'
  occurred_at: string
  status: string
  previous_status?: string | null
  scheduled_at: string
  reason?: string | null
  appointment: {
    id: string
    property: { id: string; title: string }
  }
}

export async function listClients(): Promise<ClientDirectoryEntry[]> {
  const { data } = await api.get<{ results: ClientDirectoryEntry[] }>('/v1/clients')
  return data.results
}

export async function getClientProfile(id: string): Promise<ClientProfileDetail> {
  const { data } = await api.get<ClientProfileDetail>(`/v1/clients/${encodeURIComponent(id)}/profile`)
  return data
}

export async function updateClientProfile(
  id: string,
  payload: {
    preferred_district?: string | null
    budget_min?: number | null
    budget_max?: number | null
    budget_currency?: 'PEN' | 'USD'
    interest_level?: number | null
    lead_stage?: LeadStage
    preferences?: Record<string, unknown>
  },
): Promise<ClientProfileDetail> {
  const { data } = await api.patch<ClientProfileDetail>(`/v1/clients/${encodeURIComponent(id)}/profile`, payload)
  return data
}

export async function getClientHistory(id: string): Promise<ClientHistoryEntryDTO[]> {
  const { data } = await api.get<ClientHistoryEntryDTO[] | { results: ClientHistoryEntryDTO[] }>(
    `/v1/clients/${encodeURIComponent(id)}/history`,
  )
  return Array.isArray(data) ? data : data.results
}

export async function listClientNotes(id: string): Promise<ClientNoteDTO[]> {
  const { data } = await api.get<ClientNoteDTO[] | { results: ClientNoteDTO[] }>(
    `/v1/clients/${encodeURIComponent(id)}/notes`,
  )
  return Array.isArray(data) ? data : data.results
}

export async function createClientNote(
  id: string,
  payload: {
    body: string
    appointment_id?: string | null
    interest_level?: number | null
    client_showed_up?: boolean | null
    counteroffer_amount?: number | null
    counteroffer_currency?: 'PEN' | 'USD' | null
    followup_at?: string | null
  },
): Promise<ClientNoteDTO> {
  const { data } = await api.post<ClientNoteDTO>(`/v1/clients/${encodeURIComponent(id)}/notes`, payload)
  return data
}

export async function deleteClientNote(clientId: string, noteId: string): Promise<void> {
  await api.delete(`/v1/clients/${encodeURIComponent(clientId)}/notes/${encodeURIComponent(noteId)}`)
}
