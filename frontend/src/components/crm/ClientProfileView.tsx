import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { listAgentAppointments } from '../../services/appointments'
import { getErrorMessage } from '../../services/axios'
import {
  createClientNote,
  deleteClientNote,
  getClientProfile,
  listClientNotes,
  listClients,
  updateClientProfile,
  type ClientDirectoryEntry,
  type LeadStage,
} from '../../services/clients'
import type { Appointment, AppointmentStatus } from '../../services/types'
import './ClientProfileView.css'

const QUERY_KEY = ['agent-client-appointments'] as const

const STATUS_LABELS: Record<AppointmentStatus, string> = {
  PENDING: 'Pendiente',
  CONFIRMED: 'Confirmada',
  RESCHEDULED: 'Reprogramada',
  COMPLETED: 'Realizada',
  CANCELLED: 'Cancelada',
  NO_SHOW: 'No asistió',
}

const LEAD_STAGES: { id: LeadStage; label: string; color: string; bg: string }[] = [
  { id: 'NUEVO', label: 'Nuevo', color: '#1e3a8a', bg: '#dbeafe' },
  { id: 'CONTACTADO', label: 'Contactado', color: '#854d0e', bg: '#fef9c3' },
  { id: 'VISITA_AGENDADA', label: 'Visita Agendada', color: '#6b21a8', bg: '#f3e8ff' },
  { id: 'GANADO', label: 'Ganado', color: '#166534', bg: '#dcfce7' },
  { id: 'PERDIDO', label: 'Perdido', color: '#991b1b', bg: '#fee2e2' },
]

type ActivityFilter = 'ALL' | 'APPOINTMENTS' | 'CONSULTATIONS' | 'INTERACTIONS'

const formatDate = (value: string) =>
  new Intl.DateTimeFormat('es-PE', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'America/Lima',
  }).format(new Date(value))

const queryForAgent = (userId?: string) => ({
  queryKey: [...QUERY_KEY, userId],
  queryFn: listAgentAppointments,
  enabled: Boolean(userId),
})

function LoadingState() {
  return (
    <div className="client-profile__skeletons" role="status" aria-label="Cargando ficha del cliente">
      <span className="client-profile__skeleton client-profile__skeleton--title" />
      <span className="client-profile__skeleton" />
      <span className="client-profile__skeleton" />
      <span className="client-profile__skeleton client-profile__skeleton--wide" />
    </div>
  )
}

function ErrorState({ error }: { error: unknown }) {
  const status = error && typeof error === 'object' && 'status' in error
    ? error.status
    : undefined
  const message = status === 403
    ? 'No tienes permiso para consultar las citas asignadas a esta cuenta.'
    : getErrorMessage(error, 'No se pudo cargar la información del cliente.')

  return (
    <p className="client-profile__alert" role="alert">
      {message}
    </p>
  )
}

function EmptyState({ children }: { children: React.ReactNode }) {
  return <p className="client-profile__empty">{children}</p>
}

export function ActivityTimeline({ appointments }: { appointments: Appointment[] }) {
  const [filter, setFilter] = useState<ActivityFilter>('ALL')
  const activities = filter === 'ALL' || filter === 'APPOINTMENTS' ? appointments : []
  const filterOptions: Array<{ value: ActivityFilter; label: string }> = [
    { value: 'ALL', label: 'Todas' },
    { value: 'APPOINTMENTS', label: 'Citas' },
    { value: 'CONSULTATIONS', label: 'Consultas' },
    { value: 'INTERACTIONS', label: 'Interacciones' },
  ]

  return (
    <section className="client-profile__section" aria-labelledby="client-activity-title">
      <div className="client-profile__section-heading">
        <div>
          <h2 id="client-activity-title">Historial de actividades</h2>
          <p>Actividad registrada por las citas asignadas a tu cuenta.</p>
        </div>
        <div className="client-profile__filters" role="group" aria-label="Filtrar actividades">
          {filterOptions.map((option) => (
            <button
              key={option.value}
              type="button"
              aria-pressed={filter === option.value}
              onClick={() => setFilter(option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      {activities.length ? (
        <ol className="client-profile__timeline">
          {activities
            .slice()
            .sort((left, right) => right.created_at.localeCompare(left.created_at))
            .map((appointment) => (
              <li key={appointment.id}>
                <span className="client-profile__timeline-dot" aria-hidden="true" />
                <div>
                  <h3>Cita · {STATUS_LABELS[appointment.status]}</h3>
                  <p>{appointment.property.title}</p>
                  <time dateTime={appointment.created_at}>{formatDate(appointment.created_at)}</time>
                  <p className="client-profile__secondary">
                    Visita programada: {formatDate(appointment.scheduled_at)}
                  </p>
                </div>
              </li>
            ))}
        </ol>
      ) : filter === 'CONSULTATIONS' || filter === 'INTERACTIONS' ? (
        <EmptyState>
          La API no ofrece registros de {filter === 'CONSULTATIONS' ? 'consultas' : 'interacciones'} para clientes.
        </EmptyState>
      ) : (
        <EmptyState>No hay citas registradas para este cliente.</EmptyState>
      )}
    </section>
  )
}

export function ClientDirectory({ onSelectChat }: { onSelectChat?: (clientName: string) => void } = {}) {
  const { user } = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [viewMode, setViewMode] = useState<'list' | 'kanban'>('list')
  const appointmentsQuery = useQuery(queryForAgent(user?.id))
  const directoryQuery = useQuery({
    queryKey: ['crm-client-directory', user?.id],
    queryFn: listClients,
    enabled: Boolean(user?.id),
    retry: false,
  })

  const stageMutation = useMutation({
    mutationFn: ({ clientId, lead_stage }: { clientId: string; lead_stage: LeadStage }) =>
      updateClientProfile(clientId, { lead_stage }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm-client-directory'] })
    },
  })

  if (appointmentsQuery.isPending) return <LoadingState />
  if (appointmentsQuery.isError) return <ErrorState error={appointmentsQuery.error} />

  const clients = new Map<string, { appointment: Appointment; count: number }>()
  appointmentsQuery.data.forEach((appointment) => {
    const client = clients.get(appointment.client.id)
    if (client) {
      client.count += 1
      if (appointment.created_at > client.appointment.created_at) client.appointment = appointment
    } else {
      clients.set(appointment.client.id, { appointment, count: 1 })
    }
  })

  const entries = Array.from(clients.entries()).sort(([, left], [, right]) =>
    right.appointment.created_at.localeCompare(left.appointment.created_at),
  )

  const crmList: ClientDirectoryEntry[] = directoryQuery.data ?? entries.map(([id, e]) => ({
    id,
    full_name: e.appointment.client.full_name,
    email: e.appointment.client.email ?? '',
    phone: e.appointment.client.phone ?? null,
    is_active: true,
    preferred_district: null,
    budget_min: null,
    budget_max: null,
    budget_currency: 'PEN',
    interest_level: null,
    lead_stage: 'VISITA_AGENDADA',
    appointments_count: e.count,
  }))

  return (
    <section className="client-profile" aria-labelledby="client-directory-title">
      <header className="client-profile__header" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem', alignItems: 'center' }}>
        <div>
          <h1 id="client-directory-title">Clientes con citas asignadas</h1>
          <p>Cartera CRM sincronizada con citas y embudo comercial de leads.</p>
        </div>
        <div role="group" aria-label="Modo de vista de clientes" style={{ display: 'flex', gap: '0.5rem' }}>
          <button
            type="button"
            aria-pressed={viewMode === 'list'}
            onClick={() => setViewMode('list')}
            style={{
              padding: '0.45rem 0.9rem',
              borderRadius: '6px',
              border: '1px solid #cfa861',
              background: viewMode === 'list' ? '#562B05' : '#fff',
              color: viewMode === 'list' ? '#fff' : '#562B05',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            Directorio
          </button>
          <button
            type="button"
            aria-pressed={viewMode === 'kanban'}
            onClick={() => setViewMode('kanban')}
            style={{
              padding: '0.45rem 0.9rem',
              borderRadius: '6px',
              border: '1px solid #cfa861',
              background: viewMode === 'kanban' ? '#562B05' : '#fff',
              color: viewMode === 'kanban' ? '#fff' : '#562B05',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            Tablero Kanban
          </button>
        </div>
      </header>

      {viewMode === 'kanban' ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '0.85rem', marginTop: '1rem' }}>
          {LEAD_STAGES.map((stage) => {
            const items = crmList.filter((c) => c.lead_stage === stage.id)
            return (
              <div key={stage.id} style={{ background: '#fff', borderRadius: '10px', padding: '0.85rem', borderTop: `4px solid ${stage.color}`, boxShadow: '0 1px 4px rgba(0,0,0,0.06)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
                  <strong style={{ fontSize: '0.85rem', color: stage.color }}>{stage.label}</strong>
                  <span style={{ background: stage.bg, color: stage.color, fontSize: '0.75rem', fontWeight: 700, padding: '2px 8px', borderRadius: '999px' }}>
                    {items.length}
                  </span>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                  {items.map((cl) => (
                    <div key={cl.id} style={{ border: '1px solid #e5e7eb', borderRadius: '8px', padding: '0.65rem', background: '#fbf9f8' }}>
                      <strong style={{ display: 'block', fontSize: '0.85rem', color: '#1b1c1c' }}>{cl.full_name}</strong>
                      <span style={{ display: 'block', fontSize: '0.75rem', color: '#4b5563' }}>
                        {cl.preferred_district || 'Sin distrito'} · {cl.appointments_count} citas
                      </span>
                      <select
                        aria-label={`Cambiar etapa de ${cl.full_name}`}
                        value={cl.lead_stage}
                        onChange={(e) => stageMutation.mutate({ clientId: cl.id, lead_stage: e.target.value as LeadStage })}
                        style={{ marginTop: '0.4rem', width: '100%', padding: '0.25rem', fontSize: '0.75rem', borderRadius: '4px', border: '1px solid #d1d5db' }}
                      >
                        {LEAD_STAGES.map((s) => (
                          <option key={s.id} value={s.id}>{s.label}</option>
                        ))}
                      </select>
                      <button
                        type="button"
                        onClick={() => navigate(`/agente/clientes/${encodeURIComponent(cl.id)}`)}
                        style={{ marginTop: '0.4rem', width: '100%', padding: '0.3rem', background: '#e9c484', color: '#562B05', border: 'none', borderRadius: '4px', fontSize: '0.75rem', fontWeight: 700 }}
                      >
                        Ver Ficha
                      </button>
                    </div>
                  ))}
                  {items.length === 0 && <p style={{ fontSize: '0.78rem', color: '#6b7280', margin: 0 }}>Sin leads</p>}
                </div>
              </div>
            )
          })}
        </div>
      ) : entries.length ? (
        <ul className="client-profile__directory">
          {entries.map(([id, entry]) => (
            <li key={id}>
              <div>
                <h2>{entry.appointment.client.full_name}</h2>
                <p>{entry.appointment.client.email ?? 'Correo no disponible'}</p>
                <p>{entry.appointment.client.phone ?? 'Teléfono no disponible'}</p>
              </div>
              <span>{entry.count} {entry.count === 1 ? 'cita' : 'citas'}</span>
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
                <button
                  type="button"
                  aria-label={`Chatear con ${entry.appointment.client.full_name}`}
                  onClick={() => {
                    if (onSelectChat) {
                      onSelectChat(entry.appointment.client.full_name)
                    } else {
                      navigate(`/agente`)
                    }
                  }}
                  style={{
                    background: 'var(--brand-gold, #cfa861)',
                    color: 'var(--brand-bronze-deep, #562B05)',
                    border: 'none',
                    borderRadius: '5px',
                    padding: '0.4rem 0.75rem',
                    fontWeight: 700,
                    fontSize: '0.8rem',
                    cursor: 'pointer',
                    minHeight: '2.25rem',
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '0.35rem',
                  }}
                >
                  💬 Chatear
                </button>
                <button
                  type="button"
                  aria-label={`Abrir ficha CRM de ${entry.appointment.client.full_name}`}
                  onClick={() => navigate(`/agente/clientes/${encodeURIComponent(id)}`)}
                >
                  Abrir ficha CRM
                </button>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState>No hay clientes en las citas asignadas a tu cuenta.</EmptyState>
      )}
    </section>
  )
}

export function ClientProfileView({ clientId }: { clientId: string }) {
  const { user } = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [noteBody, setNoteBody] = useState('')
  const [interestLevel, setInterestLevel] = useState('4')
  const [counterAmount, setCounterAmount] = useState('')
  const [counterCurrency, setCounterCurrency] = useState<'PEN' | 'USD'>('PEN')

  const appointmentsQuery = useQuery(queryForAgent(user?.id))
  const crmProfileQuery = useQuery({
    queryKey: ['crm-client-profile', clientId],
    queryFn: () => getClientProfile(clientId),
    enabled: Boolean(user?.id && clientId),
    retry: false,
  })
  const notesQuery = useQuery({
    queryKey: ['crm-client-notes', clientId],
    queryFn: () => listClientNotes(clientId),
    enabled: Boolean(user?.id && clientId),
    retry: false,
  })

  const addNoteMutation = useMutation({
    mutationFn: () =>
      createClientNote(clientId, {
        body: noteBody.trim(),
        interest_level: Number(interestLevel) || undefined,
        counteroffer_amount: counterAmount ? Number(counterAmount) : undefined,
        counteroffer_currency: counterAmount ? counterCurrency : undefined,
      }),
    onSuccess: () => {
      setNoteBody('')
      setCounterAmount('')
      queryClient.invalidateQueries({ queryKey: ['crm-client-notes', clientId] })
    },
  })

  const removeNoteMutation = useMutation({
    mutationFn: (noteId: string) => deleteClientNote(clientId, noteId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm-client-notes', clientId] })
    },
  })

  const stageMutation = useMutation({
    mutationFn: (lead_stage: LeadStage) => updateClientProfile(clientId, { lead_stage }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm-client-profile', clientId] })
    },
  })

  if (appointmentsQuery.isPending) return <LoadingState />
  if (appointmentsQuery.isError) return <ErrorState error={appointmentsQuery.error} />

  const appointments = appointmentsQuery.data.filter(({ client }) => client.id === clientId)
  const fallbackClient = appointments[0]?.client
  const crmProfile = crmProfileQuery.data
  const client = crmProfile
    ? { id: crmProfile.id, full_name: crmProfile.full_name, email: crmProfile.email, phone: crmProfile.phone }
    : fallbackClient

  const properties = new Map(appointments.map(({ property }) => [property.id, property]))

  if (!client) {
    return (
      <section className="client-profile" aria-labelledby="client-not-found-title">
        <button className="client-profile__back" type="button" onClick={() => navigate('/agente/clientes')}>
          Volver a clientes
        </button>
        <h1 id="client-not-found-title">Cliente no disponible</h1>
        <p className="client-profile__empty">
          No se encontró este cliente entre las citas que la API autoriza para tu cuenta.
        </p>
      </section>
    )
  }

  const currentStage = ((crmProfile?.preferences?.lead_stage as LeadStage | undefined) ?? 'VISITA_AGENDADA')

  return (
    <section className="client-profile" aria-labelledby="client-profile-name">
      <button className="client-profile__back" type="button" onClick={() => navigate('/agente/clientes')}>
        Volver a clientes
      </button>
      <header className="client-profile__header">
        <h1 id="client-profile-name">{client.full_name}</h1>
        <p>Ficha integral del cliente (CRM, preferencias IA y notas de seguimiento).</p>
      </header>

      <section className="client-profile__section" aria-labelledby="client-contact-title">
        <h2 id="client-contact-title">Información de contacto</h2>
        <dl className="client-profile__contact">
          <div><dt>Correo</dt><dd>{client.email ?? 'No disponible en la API de citas'}</dd></div>
          <div><dt>Teléfono</dt><dd>{client.phone ?? 'No disponible en la API de citas'}</dd></div>
          {crmProfile && (
            <div>
              <dt>Etapa comercial (Kanban)</dt>
              <dd>
                <select
                  aria-label="Etapa comercial"
                  value={currentStage}
                  onChange={(e) => stageMutation.mutate(e.target.value as LeadStage)}
                  style={{ padding: '0.3rem 0.5rem', borderRadius: '6px', border: '1px solid #d1d5db' }}
                >
                  {LEAD_STAGES.map((s) => (
                    <option key={s.id} value={s.id}>{s.label}</option>
                  ))}
                </select>
              </dd>
            </div>
          )}
        </dl>
      </section>

      <section className="client-profile__section" aria-labelledby="client-preferences-title">
        <h2 id="client-preferences-title">Preferencias de búsqueda</h2>
        {crmProfile && (crmProfile.preferred_district || crmProfile.budget_max || crmProfile.preferences) ? (
          <dl className="client-profile__contact">
            <div><dt>Distrito preferido</dt><dd>{crmProfile.preferred_district ?? 'No especificado'}</dd></div>
            <div>
              <dt>Presupuesto</dt>
              <dd>
                {crmProfile.budget_max
                  ? `${crmProfile.budget_currency} ${crmProfile.budget_max.toLocaleString()}`
                  : 'No especificado'}
              </dd>
            </div>
            <div><dt>Nivel de interés</dt><dd>{crmProfile.interest_level ? `${crmProfile.interest_level}/5` : 'Sin calificar'}</dd></div>
          </dl>
        ) : (
          <EmptyState>La API no proporciona preferencias de búsqueda para los clientes.</EmptyState>
        )}
      </section>

      <ActivityTimeline appointments={appointments} />

      <section className="client-profile__section" aria-labelledby="client-properties-title">
        <h2 id="client-properties-title">Propiedades asociadas a sus citas</h2>
        {properties.size ? (
          <ul className="client-profile__properties">
            {Array.from(properties.values()).map((property) => (
              <li key={property.id}>
                <h3>{property.title}</h3>
                <p>{property.district ? `${property.district} · ` : ''}{property.address}</p>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState>No hay propiedades asociadas a las citas de este cliente.</EmptyState>
        )}
      </section>

      <section className="client-profile__section" aria-labelledby="client-notes-title">
        <h2 id="client-notes-title">Seguimiento comercial</h2>
        {notesQuery.data ? (
          <>
            <form
              onSubmit={(e) => {
                e.preventDefault()
                if (noteBody.trim()) addNoteMutation.mutate()
              }}
              style={{ display: 'grid', gap: '0.65rem', marginBottom: '1rem', padding: '0.85rem', background: '#fbf9f8', borderRadius: '8px' }}
            >
              <label htmlFor="crm-note-body" style={{ fontWeight: 600, fontSize: '0.85rem' }}>
                Nueva observación de atención
              </label>
              <textarea
                id="crm-note-body"
                rows={2}
                value={noteBody}
                onChange={(e) => setNoteBody(e.target.value)}
                placeholder="Ej. Cliente interesado, solicita evaluar contraoferta..."
                required
                style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #d1d5db' }}
              />
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
                <label style={{ fontSize: '0.8rem' }}>
                  Interés (1-5):{' '}
                  <input type="number" min={1} max={5} value={interestLevel} onChange={(e) => setInterestLevel(e.target.value)} style={{ width: '52px', padding: '0.25rem' }} />
                </label>
                <label style={{ fontSize: '0.8rem' }}>
                  Contraoferta:{' '}
                  <input type="number" min={1} placeholder="Opcional" value={counterAmount} onChange={(e) => setCounterAmount(e.target.value)} style={{ width: '100px', padding: '0.25rem' }} />
                </label>
                <select aria-label="Moneda contraoferta" value={counterCurrency} onChange={(e) => setCounterCurrency(e.target.value as 'PEN' | 'USD')} style={{ padding: '0.25rem' }}>
                  <option value="PEN">PEN</option>
                  <option value="USD">USD</option>
                </select>
                <button
                  type="submit"
                  disabled={addNoteMutation.isPending}
                  style={{ marginLeft: 'auto', padding: '0.45rem 0.9rem', background: '#562B05', color: '#fff', border: 'none', borderRadius: '6px', fontWeight: 700 }}
                >
                  {addNoteMutation.isPending ? 'Guardando...' : 'Registrar nota'}
                </button>
              </div>
            </form>

            {notesQuery.data.length === 0 ? (
              <EmptyState>Aún no hay notas registradas para este cliente.</EmptyState>
            ) : (
              <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'grid', gap: '0.65rem' }}>
                {notesQuery.data.map((note) => (
                  <li key={note.id} style={{ border: '1px solid #e5e7eb', borderRadius: '8px', padding: '0.75rem', background: '#fff' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.25rem' }}>
                      <strong style={{ fontSize: '0.85rem', color: '#562B05' }}>{note.author.full_name}</strong>
                      <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                        <span style={{ fontSize: '0.75rem', color: '#4b5563' }}>{formatDate(note.created_at)}</span>
                        <button
                          type="button"
                          onClick={() => removeNoteMutation.mutate(note.id)}
                          aria-label="Eliminar nota"
                          style={{ background: 'none', border: '1px solid #ef4444', color: '#dc2626', borderRadius: '4px', padding: '2px 6px', fontSize: '0.72rem' }}
                        >
                          Eliminar
                        </button>
                      </div>
                    </div>
                    <p style={{ margin: 0, fontSize: '0.88rem' }}>{note.body}</p>
                    {(note.interest_level || note.counteroffer_amount) && (
                      <p style={{ margin: '0.35rem 0 0', fontSize: '0.78rem', color: '#4b5563' }}>
                        {note.interest_level ? `Interés: ${note.interest_level}/5` : ''}
                        {note.interest_level && note.counteroffer_amount ? ' · ' : ''}
                        {note.counteroffer_amount ? `Contraoferta: ${note.counteroffer_currency} ${note.counteroffer_amount}` : ''}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </>
        ) : (
          <EmptyState>
            La API no permite consultar ni registrar notas de seguimiento o contraofertas.
          </EmptyState>
        )}
      </section>
    </section>
  )
}
