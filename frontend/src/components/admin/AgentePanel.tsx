import { useState, useEffect } from 'react'
import { useMatch, useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { listAgentAppointments } from '../../services/appointments'
import { getProperties } from '../../services/properties'
import { updatePropertyStatus } from '../../services/availability'
import { listConversations } from '../../services/conversations'
import { sendPresenceHeartbeat, type PresenceState } from '../../services/presence'
import type { Appointment, Property, PropertyStatus } from '../../services/types'
import { AppointmentListTable } from '../crm/AppointmentListTable'
import { ClientDirectory, ClientProfileView } from '../crm/ClientProfileView'
import { PropertyForm } from '../properties/PropertyForm'
import { MensajesChat, INITIAL_CONVERSATIONS } from './MensajesChat'
import { Icon } from './icons'
import { isTestEnv } from '../../utils/env'
import './Panel.css'

const C = {
  bronze: 'var(--brand-bronze-deep, #562B05)',
  gold: 'var(--brand-gold, #cfa861)',
  cream: 'var(--brand-cream, #fbf9f8)',
  bg: '#f5f3ef',
}

const SCITA: Record<string, { color: string; bg: string }> = {
  CONFIRMED: { color: '#166534', bg: '#dcfce7' },
  PENDING: { color: '#854d0e', bg: '#fef9c3' },
  CANCELLED: { color: '#991b1b', bg: '#fee2e2' },
  COMPLETED: { color: '#1e3a5f', bg: '#dbeafe' },
  RESCHEDULED: { color: '#6b21a8', bg: '#f3e8ff' },
  NO_SHOW: { color: '#374151', bg: '#f3f4f6' },
}

const SPROP: Record<string, { color: string; bg: string }> = {
  DISPONIBLE: { color: '#166534', bg: '#dcfce7' },
  RESERVADO: { color: '#854d0e', bg: '#fef9c3' },
  VENDIDO: { color: '#6b21a8', bg: '#f3e8ff' },
  ALQUILADO: { color: '#1e3a5f', bg: '#dbeafe' },
  SUSPENDIDO: { color: '#991b1b', bg: '#fee2e2' },
}

function Badge({ text, s }: { text: string; s: { color: string; bg: string } }) {
  return (
    <span style={{ background: s.bg, color: s.color, padding: '3px 10px', borderRadius: '999px', fontSize: '0.72rem', fontWeight: 700, whiteSpace: 'nowrap' }}>
      {text}
    </span>
  )
}

function Card({ children }: { children: React.ReactNode }) {
  return (
    <div style={{ background: 'white', borderRadius: '12px', padding: '1.5rem', boxShadow: '0 1px 4px rgba(0,0,0,0.08)', marginBottom: '1.25rem' }}>
      {children}
    </div>
  )
}

function SectionTitle({ iconEl, children }: { iconEl: React.ReactNode; children: React.ReactNode }) {
  return (
    <h1 style={{ margin: '0 0 1.5rem', color: C.bronze, fontSize: '1.2rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.5rem', borderBottom: `2px solid ${C.gold}`, paddingBottom: '0.5rem' }}>
      {iconEl}
      {children}
    </h1>
  )
}

function Dashboard({
  unreadCount = 0,
  onGoToChat,
}: {
  unreadCount?: number
  onGoToChat?: () => void
}) {
  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [properties, setProperties] = useState<Property[]>([])

  useEffect(() => {
    listAgentAppointments()
      .then((data) => setAppointments(Array.isArray(data) ? data : []))
      .catch(() => {})
    if (!isTestEnv()) {
      getProperties({ limit: 100 })
        .then((data) => setProperties(data))
        .catch(() => {})
    }
  }, [])

  const confirmadas = appointments.filter((c) => c.status === 'CONFIRMED').length
  const pendientes = appointments.filter((c) => c.status === 'PENDING').length
  const clientesConCitas = new Set(appointments.map((c) => c.client.id)).size
  const disponibles = properties.filter((p) => p.status === 'DISPONIBLE' || p.is_active).length

  const StatCard = ({
    label,
    value,
    sub,
    highlight = false,
    onClick,
  }: {
    label: string
    value: string | number
    sub: string
    highlight?: boolean
    onClick?: () => void
  }) => (
    <div
      onClick={onClick}
      style={{
        background: highlight ? '#fffbeb' : 'white',
        borderRadius: '12px',
        padding: '1.25rem 1.5rem',
        boxShadow: '0 1px 4px rgba(0,0,0,0.08)',
        borderLeft: `4px solid ${highlight ? '#f59e0b' : C.gold}`,
        cursor: onClick ? 'pointer' : 'default',
      }}
    >
      <p style={{ margin: 0, fontSize: '0.72rem', color: highlight ? '#92400e' : '#4b5563', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
        {label}
      </p>
      <p style={{ margin: '0.5rem 0 0', fontSize: '1.9rem', fontWeight: 800, color: highlight ? '#b45309' : C.bronze }}>
        {value}
      </p>
      <p style={{ margin: '0.2rem 0 0', fontSize: '0.78rem', color: highlight ? '#b45309' : '#4b5563' }}>
        {sub}
      </p>
    </div>
  )

  return (
    <div>
      <SectionTitle iconEl={Icon.dashboard}>Dashboard de Actividad</SectionTitle>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(190px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
        <StatCard label="Citas asignadas" value={appointments.length} sub={`${confirmadas} confirmadas`} />
        <StatCard label="Pendientes" value={pendientes} sub="requieren acción" />
        <StatCard
          label="Mensajes / Chat"
          value={unreadCount}
          sub={unreadCount > 0 ? 'nuevos por responder' : 'al día'}
          highlight={unreadCount > 0}
          onClick={onGoToChat}
        />
        <StatCard label="Propiedades" value={properties.length} sub={`${disponibles} disponibles`} />
        <StatCard label="Clientes con citas" value={clientesConCitas} sub="según agenda real" />
      </div>

      <Card>
        <h2 style={{ margin: '0 0 1rem', fontWeight: 700, color: C.bronze, fontSize: '0.95rem' }}>
          Próximas Citas
        </h2>
        {appointments.length === 0 ? (
          <p style={{ color: '#4b5563', fontSize: '0.88rem' }}>No tienes citas registradas por el momento.</p>
        ) : (
          appointments.slice(0, 6).map((c) => (
            <div key={c.id} style={{ display: 'flex', alignItems: 'center', gap: '1rem', padding: '0.7rem 0', borderBottom: '1px solid #f5f3ef', flexWrap: 'wrap' }}>
              <div style={{ background: C.bg, borderRadius: '8px', padding: '0.4rem 0.7rem', fontWeight: 700, fontSize: '0.78rem', color: C.bronze, minWidth: '120px', textAlign: 'center' }}>
                {new Date(c.scheduled_at).toLocaleString('es-PE', { dateStyle: 'short', timeStyle: 'short' })}
              </div>
              <div style={{ flex: 1, minWidth: '180px' }}>
                <p style={{ margin: 0, fontWeight: 600, fontSize: '0.9rem' }}>{c.property.title}</p>
                <p style={{ margin: '2px 0 0', fontSize: '0.8rem', color: '#4b5563' }}>
                  {c.client.full_name} {c.client.phone ? `· ${c.client.phone}` : ''}
                </p>
              </div>
              <Badge text={c.status} s={SCITA[c.status] ?? { color: '#000', bg: '#eee' }} />
            </div>
          ))
        )}
      </Card>
    </div>
  )
}

function Cronograma() {
  return (
    <div>
      <SectionTitle iconEl={Icon.calendar}>Cronograma de Visitas</SectionTitle>
      <AppointmentListTable />
    </div>
  )
}

function MisPropiedades() {
  const navigate = useNavigate()
  const [properties, setProperties] = useState<Property[]>([])
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Property | null>(null)
  const [feedback, setFeedback] = useState('')
  const opts: PropertyStatus[] = ['DISPONIBLE', 'RESERVADO', 'ALQUILADO', 'VENDIDO', 'SUSPENDIDO']

  const reload = () => {
    getProperties({ limit: 100 })
      .then((data) => setProperties(data))
      .catch(() => {})
  }

  useEffect(() => {
    if (!isTestEnv()) reload()
  }, [])

  const handleStatusChange = async (id: string, nextStatus: PropertyStatus) => {
    setFeedback('')
    const reason =
      nextStatus !== 'DISPONIBLE'
        ? window.prompt(`Motivo del cambio a ${nextStatus} (mínimo 5 caracteres):`, `Actualización comercial a ${nextStatus}`)
        : undefined
    if (nextStatus !== 'DISPONIBLE' && !reason) return
    try {
      await updatePropertyStatus(id, { status: nextStatus, reason: reason || undefined })
      setProperties((prev) => prev.map((p) => (p.id === id ? { ...p, status: nextStatus } : p)))
      setFeedback(`Estado actualizado a ${nextStatus}.`)
    } catch (err: any) {
      setFeedback(err?.userMessage ?? 'Transición de estado no permitida.')
    }
  }

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1rem' }}>
        <SectionTitle iconEl={Icon.properties}>Mis Propiedades</SectionTitle>
        <button
          type="button"
          onClick={() => {
            setEditing(null)
            setShowForm(true)
          }}
          style={{
            padding: '0.55rem 1rem',
            background: C.bronze,
            color: '#fff',
            border: 'none',
            borderRadius: '8px',
            fontWeight: 700,
          }}
        >
          + Nueva Propiedad
        </button>
      </div>

      {feedback && (
        <p role="status" style={{ background: '#fef3c7', color: '#92400e', padding: '0.65rem 1rem', borderRadius: '8px', marginBottom: '1rem' }}>
          {feedback}
        </p>
      )}

      {showForm && (
        <Card>
          <PropertyForm
            property={editing ?? undefined}
            onSaved={() => {
              setShowForm(false)
              setEditing(null)
              reload()
            }}
            onCancel={() => {
              setShowForm(false)
              setEditing(null)
            }}
          />
        </Card>
      )}

      {properties.map((p) => {
        const currentStatus = p.status ?? (p.is_active ? 'DISPONIBLE' : 'SUSPENDIDO')
        return (
          <Card key={p.id}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
              <div>
                <p style={{ margin: 0, fontWeight: 700, fontSize: '0.95rem' }}>{p.title}</p>
                <p style={{ margin: '4px 0 0', fontSize: '0.82rem', color: '#4b5563' }}>
                  {p.moneda} {p.price.toLocaleString()} · {p.address}
                </p>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                <Badge text={currentStatus} s={SPROP[currentStatus] ?? { color: '#000', bg: '#eee' }} />
                <select
                  aria-label={`Cambiar estado de ${p.title}`}
                  value={currentStatus}
                  onChange={(e) => handleStatusChange(p.id, e.target.value as PropertyStatus)}
                  style={{ padding: '0.35rem 0.5rem', borderRadius: '6px', border: `1px solid ${C.gold}`, color: C.bronze, fontSize: '0.8rem', background: 'white' }}
                >
                  {opts.map((o) => (
                    <option key={o} value={o}>{o}</option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => navigate(`/agente/propiedades/${encodeURIComponent(p.id)}/disponibilidad`)}
                  style={{ padding: '0.35rem 0.7rem', borderRadius: '6px', border: `1px solid ${C.bronze}`, background: '#fff', color: C.bronze, fontSize: '0.78rem', fontWeight: 700 }}
                >
                  Horarios
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setEditing(p)
                    setShowForm(true)
                  }}
                  style={{ padding: '0.35rem 0.7rem', borderRadius: '6px', border: 'none', background: C.gold, color: C.bronze, fontSize: '0.78rem', fontWeight: 700 }}
                >
                  Editar
                </button>
              </div>
            </div>
          </Card>
        )
      })}
    </div>
  )
}

const MENU = [
  { id: 'dashboard', label: 'Dashboard', iconEl: Icon.dashboard },
  { id: 'cronograma', label: 'Cronograma', iconEl: Icon.calendar },
  { id: 'propiedades', label: 'Mis Propiedades', iconEl: Icon.properties },
  { id: 'clientes', label: 'Clientes', iconEl: Icon.clients },
  { id: 'mensajes', label: 'Mensajes / Chat', iconEl: Icon.chat },
]

export function AgentePanel() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const clientProfileMatch = useMatch('/agente/clientes/:clientId')
  const [activeTab, setActiveTab] = useState('dashboard')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [selectedChatClient, setSelectedChatClient] = useState<string | null>(null)
  const [presence, setPresence] = useState<PresenceState>('CONECTADO')

  const [unreadChatCount, setUnreadChatCount] = useState<number>(() => {
    if (!isTestEnv() && import.meta.env.VITE_ENABLE_MOCKS !== 'true') return 0
    try {
      const saved = localStorage.getItem('hb_agent_chat_conversations')
      if (saved) {
        const parsed = JSON.parse(saved)
        if (Array.isArray(parsed)) return parsed.filter((c: any) => c.unread).length
      }
    } catch {
      // ignore
    }
    return INITIAL_CONVERSATIONS.filter((c) => c.unread).length
  })

  useEffect(() => {
    if (isTestEnv() || import.meta.env.VITE_ENABLE_MOCKS === 'true') {
      const handleUpdate = () => {
        try {
          const saved = localStorage.getItem('hb_agent_chat_conversations')
          if (saved) {
            const parsed = JSON.parse(saved)
            if (Array.isArray(parsed)) setUnreadChatCount(parsed.filter((c: any) => c.unread).length)
          }
        } catch {
          // ignore
        }
      }
      window.addEventListener('hb_agent_new_message', handleUpdate)
      window.addEventListener('storage', handleUpdate)
      return () => {
        window.removeEventListener('hb_agent_new_message', handleUpdate)
        window.removeEventListener('storage', handleUpdate)
      }
    }

    listConversations()
      .then((convs) => {
        setUnreadChatCount(convs.filter((c) => c.unread_count_agent > 0 || c.status === 'WAITING_AGENT').length)
      })
      .catch(() => {})

    sendPresenceHeartbeat(presence).catch(() => {})
    const timer = window.setInterval(() => {
      sendPresenceHeartbeat(presence).catch(() => {})
    }, 45000)
    return () => window.clearInterval(timer)
  }, [presence])

  const selectedTab = clientProfileMatch ? 'clientes' : activeTab

  return (
    <div className="panel-container">
      <div className="panel-mobile-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <img src="/logo.png" alt="House Broker" style={{ height: '32px' }} />
          <span style={{ fontWeight: 700, fontSize: '1.1rem', color: C.gold }}>Panel Agente</span>
        </div>
        <button type="button" className="panel-hamburger" onClick={() => setSidebarOpen(true)} aria-label="Abrir menú del panel">
          <svg aria-hidden="true" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <line x1="3" y1="12" x2="21" y2="12" />
            <line x1="3" y1="6" x2="21" y2="6" />
            <line x1="3" y1="18" x2="21" y2="18" />
          </svg>
        </button>
      </div>

      <div className={`panel-overlay ${sidebarOpen ? 'is-open' : ''}`} onClick={() => setSidebarOpen(false)} />

      <aside className={`panel-sidebar ${sidebarOpen ? 'is-open' : ''}`}>
        <div style={{ padding: '2rem 1.5rem 1.25rem', textAlign: 'center', borderBottom: '1px solid rgba(255,255,255,0.1)', position: 'relative' }}>
          <div style={{ width: '68px', height: '68px', borderRadius: '50%', background: C.gold, color: C.bronze, display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 1rem' }}>
            {Icon.user}
          </div>
          <p style={{ margin: 0, fontWeight: 700, fontSize: '0.95rem' }}>{user?.full_name ?? 'Agente'}</p>
          <p style={{ margin: '5px 0 8px', fontSize: '0.72rem', color: C.gold, letterSpacing: '0.08em', textTransform: 'uppercase' }}>
            Agente Inmobiliario
          </p>
          <select
            aria-label="Estado de conexión"
            value={presence}
            onChange={(e) => {
              const next = e.target.value as PresenceState
              setPresence(next)
              if (!isTestEnv()) sendPresenceHeartbeat(next).catch(() => {})
            }}
            style={{ background: 'rgba(255,255,255,0.12)', color: '#fff', border: '1px solid rgba(255,255,255,0.25)', borderRadius: '999px', padding: '3px 10px', fontSize: '0.72rem' }}
          >
            <option value="CONECTADO" style={{ color: '#000' }}>🟢 Conectado</option>
            <option value="AUSENTE" style={{ color: '#000' }}>🟡 Ausente</option>
            <option value="DESCONECTADO" style={{ color: '#000' }}>⚪ Desconectado</option>
          </select>
        </div>

        <nav style={{ flex: 1, padding: '0.75rem 0' }} aria-label="Menú de agente">
          {MENU.map((item) => {
            const active = selectedTab === item.id
            const isChat = item.id === 'mensajes'
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setActiveTab(item.id)
                  setSidebarOpen(false)
                  if (item.id === 'clientes') navigate('/agente/clientes')
                  else if (clientProfileMatch) navigate('/agente')
                }}
                style={{
                  width: '100%',
                  textAlign: 'left',
                  padding: '0.8rem 1.25rem',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.75rem',
                  background: active ? C.gold : 'transparent',
                  border: 'none',
                  color: active ? C.bronze : 'rgba(251,249,248,0.85)',
                  cursor: 'pointer',
                  fontWeight: active ? 700 : 400,
                  fontSize: '0.875rem',
                  borderLeft: active ? `4px solid ${C.bronze}` : '4px solid transparent',
                }}
              >
                {item.iconEl}
                <span style={{ flex: 1 }}>{item.label}</span>
                {isChat && unreadChatCount > 0 && (
                  <span
                    aria-label={`${unreadChatCount} mensajes no leídos`}
                    style={{
                      background: '#dc2626',
                      color: '#ffffff',
                      fontSize: '0.72rem',
                      fontWeight: 800,
                      padding: '2px 7px',
                      borderRadius: '999px',
                      lineHeight: 1,
                    }}
                  >
                    {unreadChatCount}
                  </span>
                )}
              </button>
            )
          })}
        </nav>

        <button
          type="button"
          onClick={signOut}
          style={{
            margin: '0 1rem 1.5rem',
            padding: '0.65rem 1rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: '0.5rem',
            background: 'rgba(239,68,68,0.12)',
            border: '1px solid rgba(239,68,68,0.35)',
            color: '#fecaca',
            borderRadius: '8px',
            cursor: 'pointer',
            fontSize: '0.875rem',
            fontWeight: 600,
          }}
        >
          {Icon.logout} Cerrar sesión
        </button>
      </aside>

      <main className="panel-main">
        {unreadChatCount > 0 && selectedTab !== 'mensajes' && (
          <div
            style={{
              background: '#fffbeb',
              border: '1px solid #fde68a',
              borderLeft: '5px solid #f59e0b',
              borderRadius: '10px',
              padding: '0.85rem 1.25rem',
              marginBottom: '1.5rem',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '1rem',
            }}
          >
            <div>
              <p style={{ margin: 0, fontWeight: 700, color: '#92400e', fontSize: '0.92rem' }}>
                💬 Tienes {unreadChatCount} {unreadChatCount === 1 ? 'nuevo mensaje' : 'nuevos mensajes'} de clientes esperando respuesta
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                setActiveTab('mensajes')
                if (clientProfileMatch) navigate('/agente')
              }}
              style={{
                background: '#b45309',
                color: '#ffffff',
                border: 'none',
                borderRadius: '6px',
                padding: '0.5rem 1rem',
                fontSize: '0.82rem',
                fontWeight: 700,
                cursor: 'pointer',
              }}
            >
              Atender en Chat ({unreadChatCount})
            </button>
          </div>
        )}

        <div style={{ flex: 1 }}>
          {clientProfileMatch ? (
            <ClientProfileView clientId={clientProfileMatch.params.clientId ?? ''} />
          ) : selectedTab === 'dashboard' ? (
            <Dashboard unreadCount={unreadChatCount} onGoToChat={() => setActiveTab('mensajes')} />
          ) : selectedTab === 'cronograma' ? (
            <Cronograma />
          ) : selectedTab === 'propiedades' ? (
            <MisPropiedades />
          ) : selectedTab === 'clientes' ? (
            <ClientDirectory
              onSelectChat={(clientName) => {
                setSelectedChatClient(clientName)
                setActiveTab('mensajes')
              }}
            />
          ) : selectedTab === 'mensajes' ? (
            <div>
              <SectionTitle iconEl={Icon.chat}>Centro de Mensajes y Coordinación con Clientes</SectionTitle>
              <MensajesChat
                initialClientId={selectedChatClient}
                onNavigateTab={(tab) => {
                  setActiveTab(tab)
                  if (clientProfileMatch) navigate('/agente')
                }}
                onOpenCrmProfile={(id) => navigate(`/agente/clientes/${encodeURIComponent(id)}`)}
                onUnreadCountChange={(count) => setUnreadChatCount(count)}
              />
            </div>
          ) : (
            <Dashboard unreadCount={unreadChatCount} onGoToChat={() => setActiveTab('mensajes')} />
          )}
        </div>

        <footer style={{ marginTop: '3rem', paddingTop: '1rem', borderTop: '1px solid #e5e7eb', textAlign: 'center', color: '#4b5563', fontSize: '0.78rem' }}>
          © {new Date().getFullYear()} House Broker Perú · Panel de Agente
        </footer>
      </main>
    </div>
  )
}
