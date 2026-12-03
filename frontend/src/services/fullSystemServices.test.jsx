import MockAdapter from 'axios-mock-adapter'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import api from './axios'
import {
  createAdminUser,
  flagAdminMessage,
  getAdminAIMonitoring,
  getAdminAuditLogs,
  getAdminDashboard,
  getAdminReports,
  listAdminConversations,
  listAdminUsers,
  updateAdminUserStatus,
} from './admin'
import {
  createClientNote,
  deleteClientNote,
  getClientHistory,
  getClientProfile,
  listClientNotes,
  listClients,
  updateClientProfile,
} from './clients'
import { getNotifications, markAllNotificationsRead, markNotificationRead } from './notifications'
import { getAgentsPresence, sendPresenceHeartbeat } from './presence'
import {
  acceptAgentConversation,
  closeAgentConversation,
  getConversation,
  listConversations,
  markConversationRead,
  sendConversationMessage,
} from './conversations'
import { PasswordResetView } from '../components/auth/PasswordResetView'
import { UserSettingsView } from '../components/auth/UserSettingsView'
import * as AuthContextModule from '../context/AuthContext'

jest.mock('../context/AuthContext')

describe('Full System Services & Auth Views', () => {
  let mock

  beforeEach(() => {
    mock = new MockAdapter(api)
    AuthContextModule.useAuth.mockReturnValue({
      user: { id: 'u-1', email: 'cliente@hb.pe', full_name: 'Cliente Demo', role: 'CLIENTE' },
      loading: false,
      signIn: jest.fn(),
      signUp: jest.fn(),
      signOut: jest.fn(),
    })
  })

  afterEach(() => {
    mock.restore()
  })

  it('cubre servicios de admin, reportes, auditoría e IA monitoring', async () => {
    mock.onGet('/v1/admin/dashboard').reply(200, { kpis: { total_properties: 25 }, upcoming_appointments: [], agent_performance: [], top_properties: [] })
    mock.onGet('/v1/admin/reports').reply(200, { properties_by_status: [], properties_by_mode: [], appointments_by_status: [], appointments_by_source: [], generated_at: '2026-12-01' })
    mock.onGet('/v1/admin/audit').reply(200, { results: [{ id: 1, action: 'USER_CREATED' }] })
    mock.onGet('/v1/admin/ai-monitoring').reply(200, { metrics: { total_sessions: 3 }, recent_sessions: [] })
    mock.onGet('/v1/admin/users').reply(200, { results: [{ id: 'u1', full_name: 'Agente' }] })
    mock.onPost('/v1/admin/users').reply(201, { id: 'u2', full_name: 'Nuevo' })
    mock.onPatch('/v1/admin/users/u2/status').reply(200, { id: 'u2', is_active: false })
    mock.onGet('/v1/admin/conversations').reply(200, { results: [{ id: 'c1' }] })
    mock.onPatch('/v1/admin/conversations/messages/m1/flag').reply(200, { id: 'm1', is_flagged: true })

    expect((await getAdminDashboard()).kpis.total_properties).toBe(25)
    expect((await getAdminReports()).generated_at).toBe('2026-12-01')
    expect((await getAdminAuditLogs())[0].action).toBe('USER_CREATED')
    expect((await getAdminAIMonitoring()).metrics.total_sessions).toBe(3)
    expect((await listAdminUsers()).length).toBe(1)
    expect((await createAdminUser({ email: 'a@b.pe', full_name: 'A', password: 'Password1234!', role: 'AGENTE' })).id).toBe('u2')
    expect((await updateAdminUserStatus('u2', false)).is_active).toBe(false)
    expect((await listAdminConversations()).length).toBe(1)
    expect((await flagAdminMessage('m1', true, 'Audit')).is_flagged).toBe(true)
  })

  it('cubre servicios de CRM clientes, notificaciones, presencia y conversaciones', async () => {
    mock.onGet('/v1/clients').reply(200, { results: [{ id: 'c1', lead_stage: 'NUEVO' }] })
    mock.onGet('/v1/clients/c1/profile').reply(200, { id: 'c1', full_name: 'Cliente' })
    mock.onPatch('/v1/clients/c1/profile').reply(200, { id: 'c1', preferences: { lead_stage: 'GANADO' } })
    mock.onGet('/v1/clients/c1/history').reply(200, { results: [{ id: 'h1' }] })
    mock.onGet('/v1/clients/c1/notes').reply(200, { results: [{ id: 'n1', body: 'Nota' }] })
    mock.onPost('/v1/clients/c1/notes').reply(201, { id: 'n2', body: 'Nueva' })
    mock.onDelete('/v1/clients/c1/notes/n2').reply(204)

    mock.onGet('/v1/notifications').reply(200, { results: [{ id: 'nt1' }], unread_count: 1 })
    mock.onPatch('/v1/notifications/nt1/read').reply(200, { id: 'nt1', is_read: true })
    mock.onPost('/v1/notifications/read-all').reply(200, { marked_read: 1 })

    mock.onPost('/v1/presence/heartbeat').reply(200, { user_id: 'u-1', presence: 'CONECTADO' })
    mock.onGet('/v1/admin/agents/presence').reply(200, { results: [{ id: 'a1', presence: 'CONECTADO' }] })

    mock.onGet('/v1/conversations').reply(200, { results: [{ id: 'cv1' }] })
    mock.onGet('/v1/conversations/cv1').reply(200, { id: 'cv1', messages: [] })
    mock.onPost('/v1/conversations/cv1/messages').reply(201, { id: 'ms1', content: 'Hola' })
    mock.onPost('/v1/conversations/cv1/read').reply(200, { marked_read: 1 })
    mock.onPost('/v1/agent/conversations/cv1/accept').reply(200, { id: 'cv1', status: 'HUMAN_ACTIVE' })
    mock.onPost('/v1/agent/conversations/cv1/close').reply(200, { id: 'cv1', status: 'CLOSED' })

    expect((await listClients())[0].lead_stage).toBe('NUEVO')
    expect((await getClientProfile('c1')).full_name).toBe('Cliente')
    expect((await updateClientProfile('c1', { lead_stage: 'GANADO' })).preferences.lead_stage).toBe('GANADO')
    expect((await getClientHistory('c1')).length).toBe(1)
    expect((await listClientNotes('c1')).length).toBe(1)
    expect((await createClientNote('c1', { body: 'Nueva' })).id).toBe('n2')
    await deleteClientNote('c1', 'n2')

    expect((await getNotifications()).unread_count).toBe(1)
    expect((await markNotificationRead('nt1')).is_read).toBe(true)
    expect((await markAllNotificationsRead()).marked_read).toBe(1)

    expect((await sendPresenceHeartbeat('CONECTADO')).presence).toBe('CONECTADO')
    expect((await getAgentsPresence())[0].presence).toBe('CONECTADO')

    expect((await listConversations()).length).toBe(1)
    expect((await getConversation('cv1')).id).toBe('cv1')
    expect((await sendConversationMessage('cv1', 'Hola')).content).toBe('Hola')
    await markConversationRead('cv1')
    expect((await acceptAgentConversation('cv1')).status).toBe('HUMAN_ACTIVE')
    expect((await closeAgentConversation('cv1')).status).toBe('CLOSED')
  })

  it('PasswordResetView permite solicitar código y confirmar cambio', async () => {
    const user = userEvent.setup()
    mock.onPost('/v1/auth/password-reset/').reply(202, { detail: 'Correo enviado.' })
    mock.onPost('/v1/auth/password-reset-confirm/').reply(200, { detail: 'Contraseña actualizada.' })

    render(
      <MemoryRouter>
        <PasswordResetView />
      </MemoryRouter>,
    )

    await user.type(screen.getByLabelText('Correo electrónico'), 'cliente@hb.pe')
    await user.click(screen.getByRole('button', { name: 'Enviar código de recuperación' }))
    expect(await screen.findByText('Correo enviado.')).toBeInTheDocument()

    await user.type(screen.getByLabelText('Código / Token'), 'tok-123')
    await user.type(screen.getByLabelText('Nueva contraseña'), 'HouseBroker2026!')
    await user.click(screen.getByRole('button', { name: 'Actualizar contraseña' }))
    expect(await screen.findByText(/Contraseña actualizada/)).toBeInTheDocument()
  })

  it('UserSettingsView carga y guarda perfil y preferencias IA', async () => {
    const user = userEvent.setup()
    mock.onGet('/v1/auth/me').reply(200, { id: 'u-1', full_name: 'Cliente Demo', phone: '999111222' })
    mock.onGet('/v1/ai/preferences').reply(200, { preferences: { distrito: 'Miraflores', operacion: 'VENTA', moneda: 'PEN' } })
    mock.onPatch('/v1/auth/me').reply(200, { id: 'u-1', full_name: 'Cliente Actualizado', phone: '999111222' })
    mock.onPatch('/v1/ai/preferences').reply(200, { preferences: { distrito: 'Miraflores' } })

    render(
      <MemoryRouter>
        <UserSettingsView />
      </MemoryRouter>,
    )

    await waitFor(() => expect(screen.getByLabelText('Nombre completo')).toHaveValue('Cliente Demo'))
    await user.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Perfil y preferencias guardados correctamente.')).toBeInTheDocument()
  })
})
