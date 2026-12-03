import React, { useEffect, useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { getMe, updateMe } from '../../services/auth'
import { getAIPreferences, updateAIPreferences } from '../../services/aiConcierge'

const DISTRICTS = [
  'Miraflores',
  'San Isidro',
  'Santiago de Surco',
  'Barranco',
  'San Borja',
  'La Molina',
  'San Miguel',
  'Magdalena del Mar',
  'Jesús María',
  'Lince',
]

export function UserSettingsView() {
  const { user } = useAuth()
  const [fullName, setFullName] = useState(user?.full_name ?? '')
  const [phone, setPhone] = useState('')
  const [operacion, setOperacion] = useState('VENTA')
  const [tipoPropiedad, setTipoPropiedad] = useState('DEPARTAMENTO')
  const [distrito, setDistrito] = useState('Miraflores')
  const [presupuestoMax, setPresupuestoMax] = useState('300000')
  const [moneda, setMoneda] = useState<'PEN' | 'USD'>('PEN')
  const [habitaciones, setHabitaciones] = useState('2')
  const [cochera, setCochera] = useState(false)
  const [mascotas, setMascotas] = useState(false)
  const [statusMsg, setStatusMsg] = useState('')
  const [errorMsg, setErrorMsg] = useState('')

  useEffect(() => {
    if (!user) return
    getMe()
      .then((me) => {
        setFullName(me.full_name ?? '')
        setPhone(me.phone ?? '')
      })
      .catch(() => {})
    getAIPreferences()
      .then((prefs) => {
        if (typeof prefs.operacion === 'string') setOperacion(prefs.operacion)
        if (typeof prefs.tipo_propiedad === 'string') setTipoPropiedad(prefs.tipo_propiedad)
        if (typeof prefs.distrito === 'string') setDistrito(prefs.distrito)
        if (prefs.presupuesto_maximo) setPresupuestoMax(String(prefs.presupuesto_maximo))
        if (prefs.moneda === 'USD' || prefs.moneda === 'PEN') setMoneda(prefs.moneda)
        if (prefs.habitaciones) setHabitaciones(String(prefs.habitaciones))
        setCochera(Boolean(prefs.cochera))
        setMascotas(Boolean(prefs.acepta_mascotas))
      })
      .catch(() => {})
  }, [user])

  if (!user) {
    return (
      <main className="hmain" style={{ maxWidth: '640px', margin: '2rem auto', padding: '1rem' }}>
        <h1>Configuración de cuenta</h1>
        <p>Inicia sesión para gestionar tu perfil y preferencias de búsqueda.</p>
      </main>
    )
  }

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault()
    setErrorMsg('')
    setStatusMsg('')
    try {
      await updateMe({ full_name: fullName, phone })
      await updateAIPreferences({
        operacion,
        tipo_propiedad: tipoPropiedad,
        distrito,
        presupuesto_maximo: Number(presupuestoMax) || undefined,
        moneda,
        habitaciones: Number(habitaciones) || undefined,
        cochera,
        acepta_mascotas: mascotas,
      })
      setStatusMsg('Perfil y preferencias guardados correctamente.')
    } catch (err: any) {
      setErrorMsg(err?.userMessage ?? 'No se pudieron guardar los cambios.')
    }
  }

  return (
    <main className="hmain" style={{ maxWidth: '720px', margin: '2rem auto', padding: '0 1rem' }}>
      <h1 style={{ color: 'var(--brand-bronze-deep, #562B05)', marginBottom: '1rem' }}>
        Mi Cuenta y Preferencias IA
      </h1>
      {statusMsg && (
        <p role="status" style={{ background: '#dcfce7', color: '#166534', padding: '0.75rem', borderRadius: '8px', marginBottom: '1rem' }}>
          {statusMsg}
        </p>
      )}
      {errorMsg && (
        <p role="alert" style={{ background: '#fee2e2', color: '#991b1b', padding: '0.75rem', borderRadius: '8px', marginBottom: '1rem' }}>
          {errorMsg}
        </p>
      )}

      <form
        onSubmit={saveProfile}
        style={{
          background: '#fff',
          padding: '1.5rem',
          borderRadius: '12px',
          boxShadow: '0 2px 8px rgba(0,0,0,0.06)',
          display: 'grid',
          gap: '1rem',
        }}
      >
        <h2 style={{ fontSize: '1.05rem', color: '#562B05' }}>Datos Personales</h2>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
          <div>
            <label htmlFor="settings-name" style={{ display: 'block', fontWeight: 600, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
              Nombre completo
            </label>
            <input
              id="settings-name"
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
              style={{ width: '100%', padding: '0.65rem', border: '1px solid #d1d5db', borderRadius: '6px' }}
            />
          </div>
          <div>
            <label htmlFor="settings-phone" style={{ display: 'block', fontWeight: 600, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
              Teléfono
            </label>
            <input
              id="settings-phone"
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              style={{ width: '100%', padding: '0.65rem', border: '1px solid #d1d5db', borderRadius: '6px' }}
            />
          </div>
        </div>

        <h2 style={{ fontSize: '1.05rem', color: '#562B05', marginTop: '0.5rem' }}>Mis Preferencias de Búsqueda (IA)</h2>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '1rem' }}>
          <div>
            <label htmlFor="pref-op" style={{ display: 'block', fontWeight: 600, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
              Modalidad
            </label>
            <select id="pref-op" value={operacion} onChange={(e) => setOperacion(e.target.value)} style={{ width: '100%', padding: '0.6rem', border: '1px solid #d1d5db', borderRadius: '6px' }}>
              <option value="VENTA">Compra / Venta</option>
              <option value="ALQUILER">Alquiler</option>
            </select>
          </div>
          <div>
            <label htmlFor="pref-tipo" style={{ display: 'block', fontWeight: 600, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
              Tipo de inmueble
            </label>
            <select id="pref-tipo" value={tipoPropiedad} onChange={(e) => setTipoPropiedad(e.target.value)} style={{ width: '100%', padding: '0.6rem', border: '1px solid #d1d5db', borderRadius: '6px' }}>
              <option value="DEPARTAMENTO">Departamento</option>
              <option value="CASA">Casa</option>
              <option value="OFICINA">Oficina</option>
              <option value="TERRENO">Terreno</option>
            </select>
          </div>
          <div>
            <label htmlFor="pref-dist" style={{ display: 'block', fontWeight: 600, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
              Distrito preferido
            </label>
            <select id="pref-dist" value={distrito} onChange={(e) => setDistrito(e.target.value)} style={{ width: '100%', padding: '0.6rem', border: '1px solid #d1d5db', borderRadius: '6px' }}>
              {DISTRICTS.map((d) => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="pref-budget" style={{ display: 'block', fontWeight: 600, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
              Presupuesto máximo ({moneda})
            </label>
            <input
              id="pref-budget"
              type="number"
              value={presupuestoMax}
              onChange={(e) => setPresupuestoMax(e.target.value)}
              style={{ width: '100%', padding: '0.6rem', border: '1px solid #d1d5db', borderRadius: '6px' }}
            />
          </div>
          <div>
            <label htmlFor="pref-currency" style={{ display: 'block', fontWeight: 600, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
              Moneda
            </label>
            <select id="pref-currency" value={moneda} onChange={(e) => setMoneda(e.target.value as 'PEN' | 'USD')} style={{ width: '100%', padding: '0.6rem', border: '1px solid #d1d5db', borderRadius: '6px' }}>
              <option value="PEN">Soles (PEN)</option>
              <option value="USD">Dólares (USD)</option>
            </select>
          </div>
          <div>
            <label htmlFor="pref-beds" style={{ display: 'block', fontWeight: 600, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
              Habitaciones mínimas
            </label>
            <input
              id="pref-beds"
              type="number"
              min="0"
              max="10"
              value={habitaciones}
              onChange={(e) => setHabitaciones(e.target.value)}
              style={{ width: '100%', padding: '0.6rem', border: '1px solid #d1d5db', borderRadius: '6px' }}
            />
          </div>
        </div>

        <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 600 }}>
            <input type="checkbox" checked={cochera} onChange={(e) => setCochera(e.target.checked)} />
            Requiere cochera
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 600 }}>
            <input type="checkbox" checked={mascotas} onChange={(e) => setMascotas(e.target.checked)} />
            Acepta mascotas
          </label>
        </div>

        <button
          type="submit"
          style={{
            padding: '0.8rem 1.5rem',
            background: 'var(--brand-bronze-deep, #562B05)',
            color: '#fff',
            border: 'none',
            borderRadius: '8px',
            fontWeight: 700,
            justifySelf: 'start',
          }}
        >
          Guardar cambios
        </button>
      </form>
    </main>
  )
}
