import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import {
  createAdminUser,
  downloadAdminReportsCsv,
  flagAdminMessage,
  getAdminAIMonitoring,
  getAdminAuditLogs,
  getAdminDashboard,
  getAdminReports,
  listAdminConversations,
  listAdminUsers,
  updateAdminUserStatus,
  type AdminDashboardDTO,
  type AdminReportsDTO,
  type AdminUserDTO,
  type AIMonitoringDTO,
  type AuditLogDTO,
} from '../../services/admin'
import { getMe, updateMe } from '../../services/auth'
import { updatePropertyStatus } from '../../services/availability'
import { getConversation, type ConversationDTO } from '../../services/conversations'
import { getProperties } from '../../services/properties'
import type { Property, PropertyStatus } from '../../services/types'
import { AppointmentListTable } from '../crm/AppointmentListTable'
import { Icon } from './icons'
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

const SPRESENCE: Record<string, { color: string; bg: string }> = {
  CONECTADO: { color: '#166534', bg: '#dcfce7' },
  AUSENTE: { color: '#854d0e', bg: '#fef9c3' },
  DESCONECTADO: { color: '#374151', bg: '#f3f4f6' },
}

function Badge({ text, s }: { text: string; s: { color: string; bg: string } }) {
  return (
    <span style={{ background: s.bg, color: s.color, padding: '3px 10px', borderRadius: '999px', fontSize: '0.72rem', fontWeight: 700, whiteSpace: 'nowrap' }}>
      {text}
    </span>
  )
}

function KPICard({ label, value, sub, iconEl, accent = false }: { label: string; value: string | number; sub?: string; iconEl: React.ReactNode; accent?: boolean }) {
  const textMain = accent ? C.gold : C.bronze
  const textSub = accent ? '#f3e5c8' : '#4b5563'
  const textLabel = accent ? C.gold : '#4b5563'
  return (
    <div style={{ background: accent ? C.bronze : 'white', borderRadius: '12px', padding: '1.25rem 1.5rem', boxShadow: '0 1px 4px rgba(0,0,0,0.08)', borderLeft: `4px solid ${C.gold}` }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <p style={{ margin: 0, fontSize: '0.72rem', color: textLabel, textTransform: 'uppercase', letterSpacing: '0.06em' }}>{label}</p>
          <p style={{ margin: '0.5rem 0 0', fontSize: '1.9rem', fontWeight: 800, color: textMain }}>{value}</p>
          {sub && <p style={{ margin: '0.2rem 0 0', fontSize: '0.78rem', color: textSub }}>{sub}</p>}
        </div>
        <div style={{ color: accent ? C.gold : C.bronze, opacity: 0.7 }}>{iconEl}</div>
      </div>
    </div>
  )
}

function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <h1 style={{ margin: '0 0 1.5rem', color: C.bronze, fontSize: '1.2rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.5rem', borderBottom: `2px solid ${C.gold}`, paddingBottom: '0.5rem' }}>
      {children}
    </h1>
  )
}

function Card({ children }: { children: React.ReactNode }) {
  return (
    <div style={{ background: 'white', borderRadius: '12px', padding: '1.5rem', boxShadow: '0 1px 4px rgba(0,0,0,0.08)', marginBottom: '1.25rem' }}>
      {children}
    </div>
  )
}

function Th({ children }: { children: React.ReactNode }) {
  return (
    <th scope="col" style={{ padding: '0.75rem 1rem', textAlign: 'left', fontSize: '0.72rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em', background: C.bronze, color: C.cream, whiteSpace: 'nowrap' }}>
      {children}
    </th>
  )
}

function Td({ children, bold }: { children: React.ReactNode; bold?: boolean }) {
  return (
    <td style={{ padding: '0.8rem 1rem', fontSize: '0.87rem', fontWeight: bold ? 700 : 400, color: bold ? C.bronze : '#374151', verticalAlign: 'middle' }}>
      {children}
    </td>
  )
}

function Dashboard() {
  const [data, setData] = useState<AdminDashboardDTO | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    getAdminDashboard()
      .then(setData)
      .catch((err) => setError(err?.userMessage ?? 'No se pudo cargar el resumen ejecutivo.'))
  }, [])

  if (error) return <p role="alert" style={{ color: '#991b1b' }}>{error}</p>
  if (!data) return <p role="status">Cargando resumen ejecutivo...</p>

  const { kpis, upcoming_appointments, agent_performance, top_properties } = data

  return (
    <div>
      <SectionTitle>{Icon.dashboard} Dashboard — Resumen Ejecutivo</SectionTitle>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(190px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
        <KPICard label="Agentes Activos" value={`${kpis.active_agents}/${kpis.total_agents}`} sub="en plataforma" iconEl={Icon.agents} />
        <KPICard label="Clientes" value={kpis.total_clients} sub="cuentas registradas" iconEl={Icon.clients} />
        <KPICard label="Citas del mes" value={kpis.appointments_month} sub={`${kpis.appointments_pending} pendientes · ${kpis.conversion_rate}% conv.`} iconEl={Icon.calendar} />
        <KPICard label="Propiedades" value={kpis.total_properties} sub={`${kpis.available_properties} disponibles · ${kpis.closed_properties} cerradas`} iconEl={Icon.properties} />
        <KPICard label="Chats activos" value={kpis.active_conversations} sub={`${kpis.waiting_handoffs} en cola humana`} iconEl={Icon.chat} />
        <KPICard label="Alertas Auditoría" value={kpis.flagged_messages} sub="mensajes marcados" iconEl={Icon.eye} accent />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1.25rem' }}>
        <Card>
          <h2 style={{ margin: '0 0 1rem', fontWeight: 700, color: C.bronze, fontSize: '0.95rem' }}>Próximas Citas</h2>
          {upcoming_appointments.length === 0 ? (
            <p style={{ color: '#4b5563', fontSize: '0.85rem' }}>Sin citas próximas.</p>
          ) : (
            upcoming_appointments.map((c) => (
              <div key={c.id} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.65rem 0', borderBottom: '1px solid #f5f3ef' }}>
                <div style={{ background: C.bg, borderRadius: '6px', padding: '0.35rem 0.6rem', fontWeight: 700, fontSize: '0.74rem', color: C.bronze }}>
                  {new Date(c.scheduled_at).toLocaleString('es-PE', { dateStyle: 'short', timeStyle: 'short' })}
                </div>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <p style={{ margin: 0, fontWeight: 600, fontSize: '0.86rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{c.property_title}</p>
                  <p style={{ margin: '1px 0 0', fontSize: '0.77rem', color: '#4b5563' }}>{c.client_name} · {c.agent_name}</p>
                </div>
                <Badge text={c.status} s={SCITA[c.status] ?? { color: '#000', bg: '#eee' }} />
              </div>
            ))
          )}
        </Card>

        <Card>
          <h2 style={{ margin: '0 0 1rem', fontWeight: 700, color: C.bronze, fontSize: '0.95rem' }}>Rendimiento y Presencia de Agentes</h2>
          {agent_performance.map((a, i) => (
            <div key={a.id} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.6rem 0', borderBottom: '1px solid #f5f3ef' }}>
              <span style={{ fontWeight: 800, color: i === 0 ? '#b45309' : '#4b5563', minWidth: '20px', fontSize: '0.85rem' }}>#{i + 1}</span>
              <div style={{ flex: 1 }}>
                <p style={{ margin: 0, fontWeight: 600, fontSize: '0.86rem' }}>{a.full_name}</p>
                <p style={{ margin: '1px 0 0', fontSize: '0.77rem', color: '#4b5563' }}>{a.properties_count} inmuebles · {a.completed_appointments} completadas</p>
              </div>
              <span style={{ fontWeight: 700, color: C.bronze, fontSize: '0.84rem' }}>{a.appointments_count} citas</span>
              <Badge text={a.presence} s={SPRESENCE[a.presence] ?? SPRESENCE.DESCONECTADO} />
            </div>
          ))}
        </Card>
      </div>

      <Card>
        <h2 style={{ margin: '0 0 1rem', fontWeight: 700, color: C.bronze, fontSize: '0.95rem' }}>Inmuebles Más Visitados</h2>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr><Th>Propiedad</Th><Th>Modalidad</Th><Th>Precio</Th><Th>Estado</Th><Th>Citas</Th></tr></thead>
            <tbody>
              {top_properties.map((p) => (
                <tr key={p.id}>
                  <Td bold>{p.title}</Td>
                  <Td>{p.mode}</Td>
                  <Td>{p.currency} {p.price.toLocaleString()}</Td>
                  <Td><Badge text={p.status} s={SPROP[p.status] ?? { color: '#000', bg: '#eee' }} /></Td>
                  <Td bold>{p.appointments_count}</Td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function GestionAgentes() {
  const [agentes, setAgentes] = useState<AdminUserDTO[]>([])
  const [email, setEmail] = useState('')
  const [fullName, setFullName] = useState('')
  const [password, setPassword] = useState('')
  const [msg, setMsg] = useState('')

  const reload = () => {
    listAdminUsers({ role: 'AGENTE' }).then(setAgentes).catch(() => {})
  }
  useEffect(() => {
    reload()
  }, [])

  const toggle = async (id: string, currentActive: boolean) => {
    const updated = await updateAdminUserStatus(id, !currentActive)
    setAgentes((prev) => prev.map((a) => (a.id === id ? { ...a, is_active: updated.is_active } : a)))
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    setMsg('')
    try {
      await createAdminUser({ email, full_name: fullName, password, role: 'AGENTE' })
      setEmail('')
      setFullName('')
      setPassword('')
      setMsg('Agente creado correctamente.')
      reload()
    } catch (err: any) {
      setMsg(err?.userMessage ?? 'No se pudo crear el agente.')
    }
  }

  return (
    <div>
      <SectionTitle>{Icon.agents} Gestión de Agentes</SectionTitle>
      <Card>
        <form onSubmit={handleCreate} style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap', alignItems: 'center', marginBottom: '1rem' }}>
          <input type="text" placeholder="Nombre completo" value={fullName} onChange={(e) => setFullName(e.target.value)} required style={{ padding: '0.5rem', border: '1px solid #d1d5db', borderRadius: '6px' }} />
          <input type="email" placeholder="Correo corporativo" value={email} onChange={(e) => setEmail(e.target.value)} required style={{ padding: '0.5rem', border: '1px solid #d1d5db', borderRadius: '6px' }} />
          <input type="password" placeholder="Contraseña segura (10+)" value={password} onChange={(e) => setPassword(e.target.value)} required style={{ padding: '0.5rem', border: '1px solid #d1d5db', borderRadius: '6px' }} />
          <button type="submit" style={{ padding: '0.55rem 1rem', background: C.bronze, color: '#fff', border: 'none', borderRadius: '6px', fontWeight: 700 }}>
            + Nuevo Agente
          </button>
        </form>
        {msg && <p role="status" style={{ fontSize: '0.85rem', color: C.bronze }}>{msg}</p>}

        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>{['Nombre', 'Email', 'Presencia', 'Citas', 'Estado', 'Acción'].map((h) => <Th key={h}>{h}</Th>)}</tr></thead>
            <tbody>
              {agentes.map((a, i) => (
                <tr key={a.id} style={{ background: i % 2 === 0 ? 'white' : '#faf9f7' }}>
                  <Td bold>{a.full_name}</Td>
                  <Td>{a.email}</Td>
                  <Td><Badge text={a.presence ?? 'DESCONECTADO'} s={SPRESENCE[a.presence ?? 'DESCONECTADO']} /></Td>
                  <Td bold>{a.appointments_count ?? 0}</Td>
                  <Td><Badge text={a.is_active ? 'Activo' : 'Suspendido'} s={a.is_active ? { color: '#166534', bg: '#dcfce7' } : { color: '#991b1b', bg: '#fee2e2' }} /></Td>
                  <Td>
                    <button
                      type="button"
                      onClick={() => toggle(a.id, a.is_active)}
                      style={{ display: 'flex', alignItems: 'center', gap: '4px', padding: '0.3rem 0.65rem', borderRadius: '6px', border: `1px solid ${a.is_active ? '#dc2626' : '#166534'}`, background: 'white', color: a.is_active ? '#dc2626' : '#166534', fontSize: '0.78rem', fontWeight: 700 }}
                    >
                      {a.is_active ? 'Suspender' : 'Activar'}
                    </button>
                  </Td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function GestionPropiedades() {
  const navigate = useNavigate()
  const opts: PropertyStatus[] = ['DISPONIBLE', 'RESERVADO', 'ALQUILADO', 'VENDIDO', 'SUSPENDIDO']
  const [props, setProps] = useState<Property[]>([])
  const [msg, setMsg] = useState('')

  useEffect(() => {
    getProperties({ limit: 100 }).then(setProps).catch(() => {})
  }, [])

  const cambiar = async (id: string, v: PropertyStatus) => {
    setMsg('')
    const reason = v !== 'DISPONIBLE' ? window.prompt(`Motivo para ${v}:`, `Cambio administrativo a ${v}`) : undefined
    if (v !== 'DISPONIBLE' && !reason) return
    try {
      await updatePropertyStatus(id, { status: v, reason: reason || undefined })
      setProps((p) => p.map((x) => (x.id === id ? { ...x, status: v } : x)))
      setMsg(`Propiedad actualizada a ${v}.`)
    } catch (err: any) {
      setMsg(err?.userMessage ?? 'Transición no permitida.')
    }
  }

  return (
    <div>
      <SectionTitle>{Icon.properties} Gestión de Propiedades</SectionTitle>
      {msg && <p role="status" style={{ background: '#fef3c7', color: '#92400e', padding: '0.6rem 1rem', borderRadius: '8px', marginBottom: '1rem' }}>{msg}</p>}
      <Card>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>{['Propiedad', 'Tipo', 'Modalidad', 'Precio', 'Estado', 'Cambiar', 'Horarios'].map((h) => <Th key={h}>{h}</Th>)}</tr></thead>
            <tbody>
              {props.map((p, i) => {
                const st = p.status ?? (p.is_active ? 'DISPONIBLE' : 'SUSPENDIDO')
                return (
                  <tr key={p.id} style={{ background: i % 2 === 0 ? 'white' : '#faf9f7' }}>
                    <Td bold>{p.title}</Td>
                    <Td>{p.property_type}</Td>
                    <Td>{p.mode}</Td>
                    <Td bold>{p.moneda} {p.price.toLocaleString()}</Td>
                    <Td><Badge text={st} s={SPROP[st] ?? { color: '#000', bg: '#eee' }} /></Td>
                    <Td>
                      <select
                        aria-label={`Estado de ${p.title}`}
                        value={st}
                        onChange={(e) => cambiar(p.id, e.target.value as PropertyStatus)}
                        style={{ padding: '0.3rem 0.5rem', borderRadius: '6px', border: `1px solid ${C.gold}`, color: C.bronze, fontSize: '0.8rem', background: 'white' }}
                      >
                        {opts.map((o) => <option key={o} value={o}>{o}</option>)}
                      </select>
                    </Td>
                    <Td>
                      <button
                        type="button"
                        onClick={() => navigate(`/agente/propiedades/${encodeURIComponent(p.id)}/disponibilidad`)}
                        style={{ padding: '0.3rem 0.6rem', borderRadius: '6px', border: `1px solid ${C.bronze}`, background: '#fff', color: C.bronze, fontSize: '0.78rem', fontWeight: 700 }}
                      >
                        Agenda
                      </button>
                    </Td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function GestionCitas() {
  return (
    <div>
      <SectionTitle>{Icon.calendar} Citas / CRM</SectionTitle>
      <AppointmentListTable />
    </div>
  )
}

function GestionClientes() {
  const [clientes, setClientes] = useState<AdminUserDTO[]>([])
  useEffect(() => {
    listAdminUsers({ role: 'CLIENTE' }).then(setClientes).catch(() => {})
  }, [])

  const toggle = async (id: string, is_active: boolean) => {
    const updated = await updateAdminUserStatus(id, !is_active)
    setClientes((prev) => prev.map((c) => (c.id === id ? { ...c, is_active: updated.is_active } : c)))
  }

  return (
    <div>
      <SectionTitle>{Icon.clients} Cartera de Clientes</SectionTitle>
      <Card>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>{['Cliente', 'Email', 'Teléfono', 'Registro', 'Estado', 'Acción'].map((h) => <Th key={h}>{h}</Th>)}</tr></thead>
            <tbody>
              {clientes.map((cl, i) => (
                <tr key={cl.id} style={{ background: i % 2 === 0 ? 'white' : '#faf9f7' }}>
                  <Td bold>{cl.full_name}</Td>
                  <Td>{cl.email}</Td>
                  <Td>{cl.phone ?? '—'}</Td>
                  <Td>{new Date(cl.created_at).toLocaleDateString('es-PE')}</Td>
                  <Td><Badge text={cl.is_active ? 'Activo' : 'Suspendido'} s={cl.is_active ? { color: '#166534', bg: '#dcfce7' } : { color: '#991b1b', bg: '#fee2e2' }} /></Td>
                  <Td>
                    <button
                      type="button"
                      onClick={() => toggle(cl.id, cl.is_active)}
                      style={{ padding: '0.3rem 0.65rem', borderRadius: '6px', border: `1px solid ${cl.is_active ? '#dc2626' : '#166534'}`, background: 'white', color: cl.is_active ? '#dc2626' : '#166534', fontSize: '0.78rem', fontWeight: 700 }}
                    >
                      {cl.is_active ? 'Suspender' : 'Activar'}
                    </button>
                  </Td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function SupervisionChats() {
  const [convs, setConvs] = useState<ConversationDTO[]>([])
  const [selected, setSelected] = useState<ConversationDTO | null>(null)

  useEffect(() => {
    listAdminConversations().then(setConvs).catch(() => {})
  }, [])

  const inspect = async (id: string) => {
    const full = await getConversation(id)
    setSelected(full)
  }

  const toggleFlag = async (msgId: string, currentFlag: boolean) => {
    const reason = !currentFlag ? window.prompt('Motivo de alerta/auditoría:', 'Revisión de calidad') ?? 'Revisión' : undefined
    const updated = await flagAdminMessage(msgId, !currentFlag, reason)
    setSelected((prev) =>
      prev
        ? { ...prev, messages: prev.messages?.map((m) => (m.id === msgId ? updated : m)) }
        : prev,
    )
  }

  return (
    <div>
      <SectionTitle>{Icon.chat} Supervisión y Auditoría de Conversaciones</SectionTitle>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1.25rem' }}>
        <Card>
          <h2 style={{ margin: '0 0 1rem', fontSize: '0.95rem', color: C.bronze }}>Conversaciones Registradas</h2>
          {convs.length === 0 ? (
            <p style={{ color: '#4b5563' }}>Sin conversaciones registradas.</p>
          ) : (
            convs.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => inspect(c.id)}
                style={{ display: 'block', width: '100%', textAlign: 'left', padding: '0.65rem', marginBottom: '0.5rem', borderRadius: '8px', border: '1px solid #e5e7eb', background: selected?.id === c.id ? '#fffbeb' : '#fff' }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <strong>{c.client?.full_name ?? 'Visitante Web'}</strong>
                  <Badge text={c.status} s={{ color: '#562B05', bg: '#fef3c7' }} />
                </div>
                <span style={{ fontSize: '0.78rem', color: '#4b5563' }}>
                  Agente: {c.agent?.full_name ?? 'Sin asignar'} · Marcados: {c.flagged_messages_count}
                </span>
              </button>
            ))
          )}
        </Card>

        <Card>
          <h2 style={{ margin: '0 0 1rem', fontSize: '0.95rem', color: C.bronze }}>Transcripción y Moderación</h2>
          {!selected ? (
            <p style={{ color: '#4b5563' }}>Selecciona una conversación para auditar mensajes.</p>
          ) : (
            <div style={{ display: 'grid', gap: '0.6rem', maxHeight: '420px', overflowY: 'auto' }}>
              {(selected.messages ?? []).map((m) => (
                <div key={m.id} style={{ padding: '0.6rem', borderRadius: '8px', border: m.is_flagged ? '2px solid #dc2626' : '1px solid #e5e7eb', background: m.is_flagged ? '#fef2f2' : '#faf9f7' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.25rem' }}>
                    <strong style={{ fontSize: '0.8rem' }}>{m.sender_name} ({m.sender_type})</strong>
                    <button
                      type="button"
                      onClick={() => toggleFlag(m.id, m.is_flagged)}
                      style={{ padding: '2px 8px', fontSize: '0.72rem', borderRadius: '4px', border: '1px solid #dc2626', background: '#fff', color: '#dc2626', fontWeight: 700 }}
                    >
                      {m.is_flagged ? 'Quitar marca' : 'Marcar'}
                    </button>
                  </div>
                  <p style={{ margin: 0, fontSize: '0.85rem' }}>{m.content}</p>
                  {m.flag_reason && <p style={{ margin: '0.25rem 0 0', fontSize: '0.75rem', color: '#991b1b' }}>Motivo: {m.flag_reason}</p>}
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}

function SupervisionIA() {
  const [monitoring, setMonitoring] = useState<AIMonitoringDTO | null>(null)
  useEffect(() => {
    getAdminAIMonitoring().then(setMonitoring).catch(() => {})
  }, [])

  if (!monitoring) return <p role="status">Cargando telemetría IA...</p>
  const { metrics, recent_sessions } = monitoring

  return (
    <div>
      <SectionTitle>{Icon.eye} Supervisión del Asistente IA</SectionTitle>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(190px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
        <KPICard label="Sesiones IA" value={metrics.total_sessions} sub={`${metrics.fallback_sessions} en fallback`} iconEl={Icon.chat} />
        <KPICard label="Recomendaciones" value={metrics.total_recommendations} sub={`${metrics.click_through_rate}% CTR (${metrics.clicked_recommendations} clics)`} iconEl={Icon.properties} />
        <KPICard label="Latencia Media" value={`${metrics.avg_latency_ms} ms`} sub="objetivo < 3000 ms" iconEl={Icon.dashboard} />
        <KPICard label="Tokens Consumidos" value={metrics.total_prompt_tokens + metrics.total_completion_tokens} sub={`${metrics.total_prompt_tokens} prompt / ${metrics.total_completion_tokens} resp.`} iconEl={Icon.settings} />
        <KPICard label="Alucinaciones" value={metrics.hallucination_count} sub="IDs inválidos bloqueados" iconEl={Icon.x} />
        <KPICard label="Escalados a Humano" value={metrics.total_handoffs} sub={`espera prom. ${metrics.avg_handoff_wait_seconds}s`} iconEl={Icon.agents} accent />
      </div>

      <Card>
        <h2 style={{ margin: '0 0 1rem', fontSize: '0.95rem', color: C.bronze }}>Sesiones Recientes de Concierge IA</h2>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>{['Cliente', 'Proveedor', 'Modelo', 'Turnos', 'Estado', 'Fecha'].map((h) => <Th key={h}>{h}</Th>)}</tr></thead>
            <tbody>
              {recent_sessions.map((s) => (
                <tr key={s.id}>
                  <Td bold>{s.client_name}</Td>
                  <Td>{s.provider}</Td>
                  <Td>{s.model_name}</Td>
                  <Td>{s.turns_count}</Td>
                  <Td><Badge text={s.status} s={{ color: '#562B05', bg: '#fef3c7' }} /></Td>
                  <Td>{new Date(s.started_at).toLocaleString('es-PE')}</Td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function ReportesYAuditoria() {
  const [reports, setReports] = useState<AdminReportsDTO | null>(null)
  const [logs, setLogs] = useState<AuditLogDTO[]>([])

  useEffect(() => {
    getAdminReports().then(setReports).catch(() => {})
    getAdminAuditLogs().then(setLogs).catch(() => {})
  }, [])

  const handleExport = async () => {
    const blob = await downloadAdminReportsCsv()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'housebroker_reporte.csv'
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '1rem' }}>
        <SectionTitle>{Icon.dashboard} Reportes Operativos y Auditoría</SectionTitle>
        <button
          type="button"
          onClick={handleExport}
          style={{ padding: '0.55rem 1rem', background: C.bronze, color: '#fff', border: 'none', borderRadius: '8px', fontWeight: 700 }}
        >
          Exportar CSV
        </button>
      </div>

      {reports && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1rem', marginBottom: '1.25rem' }}>
          <Card>
            <h2 style={{ margin: '0 0 0.75rem', fontSize: '0.95rem', color: C.bronze }}>Propiedades por Estado</h2>
            {reports.properties_by_status.map((r) => (
              <div key={r.status} style={{ display: 'flex', justifyContent: 'space-between', padding: '0.4rem 0', borderBottom: '1px solid #f5f3ef' }}>
                <span>{r.status}</span><strong>{r.count}</strong>
              </div>
            ))}
          </Card>
          <Card>
            <h2 style={{ margin: '0 0 0.75rem', fontSize: '0.95rem', color: C.bronze }}>Citas por Estado</h2>
            {reports.appointments_by_status.map((r) => (
              <div key={r.status} style={{ display: 'flex', justifyContent: 'space-between', padding: '0.4rem 0', borderBottom: '1px solid #f5f3ef' }}>
                <span>{r.status}</span><strong>{r.count}</strong>
              </div>
            ))}
          </Card>
        </div>
      )}

      <Card>
        <h2 style={{ margin: '0 0 1rem', fontSize: '0.95rem', color: C.bronze }}>Registro de Auditoría (AuditLog)</h2>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>{['Actor', 'Rol', 'Acción', 'Entidad', 'Fecha'].map((h) => <Th key={h}>{h}</Th>)}</tr></thead>
            <tbody>
              {logs.map((l) => (
                <tr key={l.id}>
                  <Td bold>{l.actor}</Td>
                  <Td>{l.actor_role}</Td>
                  <Td>{l.action}</Td>
                  <Td>{l.entity_type} ({l.entity_id.slice(0, 8)})</Td>
                  <Td>{new Date(l.created_at).toLocaleString('es-PE')}</Td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function AjustesAdmin({ adminProfile, setAdminProfile }: { adminProfile: any; setAdminProfile: any }) {
  const [form, setForm] = useState(adminProfile)
  const [success, setSuccess] = useState(false)

  useEffect(() => {
    getMe()
      .then((me) => setForm((prev: any) => ({ ...prev, nombre: me.full_name ?? prev.nombre, email: me.email ?? prev.email, telefono: me.phone ?? prev.telefono })))
      .catch(() => {})
  }, [])

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    await updateMe({ full_name: form.nombre, phone: form.telefono })
    setAdminProfile(form)
    setSuccess(true)
    setTimeout(() => setSuccess(false), 3000)
  }

  return (
    <div style={{ maxWidth: '600px' }}>
      <SectionTitle>{Icon.settings} Ajustes de Administrador</SectionTitle>
      <Card>
        <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div>
            <label htmlFor="admin-name" style={{ display: 'block', fontSize: '0.85rem', fontWeight: 700, color: '#374151', marginBottom: '0.5rem' }}>Nombre completo</label>
            <input id="admin-name" type="text" value={form.nombre} onChange={(e) => setForm({ ...form, nombre: e.target.value })} style={{ width: '100%', padding: '0.75rem', borderRadius: '6px', border: '1px solid #d1d5db', fontSize: '0.9rem' }} required />
          </div>
          <div>
            <label htmlFor="admin-email" style={{ display: 'block', fontSize: '0.85rem', fontWeight: 700, color: '#374151', marginBottom: '0.5rem' }}>Correo electrónico</label>
            <input id="admin-email" type="email" value={form.email} disabled style={{ width: '100%', padding: '0.75rem', borderRadius: '6px', border: '1px solid #d1d5db', fontSize: '0.9rem', background: '#f3f4f6' }} />
          </div>
          <div>
            <label htmlFor="admin-phone" style={{ display: 'block', fontSize: '0.85rem', fontWeight: 700, color: '#374151', marginBottom: '0.5rem' }}>Teléfono</label>
            <input id="admin-phone" type="text" value={form.telefono} onChange={(e) => setForm({ ...form, telefono: e.target.value })} style={{ width: '100%', padding: '0.75rem', borderRadius: '6px', border: '1px solid #d1d5db', fontSize: '0.9rem' }} />
          </div>
          <button type="submit" style={{ padding: '0.75rem', background: C.bronze, color: 'white', border: 'none', borderRadius: '6px', fontWeight: 700, cursor: 'pointer', fontSize: '0.95rem' }}>
            Guardar cambios
          </button>
          {success && <p role="status" style={{ color: '#166534', background: '#dcfce7', padding: '0.75rem', borderRadius: '6px', margin: 0, fontSize: '0.85rem', fontWeight: 600, textAlign: 'center' }}>¡Cambios guardados correctamente!</p>}
        </form>
      </Card>
    </div>
  )
}

const MENU = [
  { id: 'dashboard', label: 'Dashboard', iconEl: Icon.dashboard, comp: Dashboard },
  { id: 'agentes', label: 'Agentes', iconEl: Icon.agents, comp: GestionAgentes },
  { id: 'propiedades', label: 'Propiedades', iconEl: Icon.properties, comp: GestionPropiedades },
  { id: 'citas', label: 'Citas / CRM', iconEl: Icon.calendar, comp: GestionCitas },
  { id: 'clientes', label: 'Clientes', iconEl: Icon.clients, comp: GestionClientes },
  { id: 'chats', label: 'Auditoría Chats', iconEl: Icon.chat, comp: SupervisionChats },
  { id: 'ia', label: 'Supervisión IA', iconEl: Icon.eye, comp: SupervisionIA },
  { id: 'reportes', label: 'Reportes / Log', iconEl: Icon.dashboard, comp: ReportesYAuditoria },
  { id: 'ajustes', label: 'Ajustes', iconEl: Icon.settings, comp: AjustesAdmin },
]

export function AdminPanel() {
  const { user, signOut } = useAuth()
  const [activeTab, setActiveTab] = useState('dashboard')
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const [adminProfile, setAdminProfile] = useState({
    nombre: user?.full_name ?? 'Administrador Principal',
    email: user?.email ?? 'admin@housebroker.pe',
    telefono: '+51 987 654 321',
    avatarUrl: '',
  })

  const Active = MENU.find((m) => m.id === activeTab)?.comp ?? Dashboard

  return (
    <div className="panel-container">
      <div className="panel-mobile-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <img src="/logo.png" alt="House Broker" style={{ height: '32px' }} />
          <span style={{ fontWeight: 700, fontSize: '1.1rem', color: C.gold }}>Panel Admin</span>
        </div>
        <button type="button" className="panel-hamburger" onClick={() => setSidebarOpen(true)} aria-label="Abrir menú lateral">
          <svg aria-hidden="true" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <line x1="3" y1="12" x2="21" y2="12" />
            <line x1="3" y1="6" x2="21" y2="6" />
            <line x1="3" y1="18" x2="21" y2="18" />
          </svg>
        </button>
      </div>

      <div className={`panel-overlay ${sidebarOpen ? 'is-open' : ''}`} onClick={() => setSidebarOpen(false)} />

      <aside className={`panel-sidebar ${sidebarOpen ? 'is-open' : ''}`}>
        <div style={{ padding: '2rem 1.5rem 1.5rem', textAlign: 'center', borderBottom: '1px solid rgba(255,255,255,0.1)', position: 'relative' }}>
          <div style={{ width: '68px', height: '68px', borderRadius: '50%', background: C.gold, color: C.bronze, display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 1rem' }}>
            {Icon.user}
          </div>
          <p style={{ margin: 0, fontWeight: 700, fontSize: '0.95rem', lineHeight: 1.3 }}>{adminProfile.nombre}</p>
          <p style={{ margin: '5px 0 0', fontSize: '0.72rem', color: C.gold, letterSpacing: '0.08em', textTransform: 'uppercase' }}>Administrador</p>
        </div>

        <nav style={{ flex: 1, padding: '0.75rem 0' }} aria-label="Menú de administración">
          {MENU.map((item) => {
            const active = activeTab === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setActiveTab(item.id)
                  setSidebarOpen(false)
                }}
                style={{
                  width: '100%',
                  textAlign: 'left',
                  padding: '0.75rem 1.25rem',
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
                {item.label}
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
        <div style={{ flex: 1 }}>
          <Active adminProfile={adminProfile} setAdminProfile={setAdminProfile} />
        </div>
        <footer style={{ marginTop: '3rem', paddingTop: '1rem', borderTop: '1px solid #e5e7eb', textAlign: 'center', color: '#4b5563', fontSize: '0.78rem' }}>
          © {new Date().getFullYear()} House Broker Perú · Panel de Administración
        </footer>
      </main>
    </div>
  )
}
