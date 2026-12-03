import React, { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { passwordReset, passwordResetConfirm } from '../../services/auth'

export function PasswordResetView() {
  const [searchParams] = useSearchParams()
  const initialToken = searchParams.get('token') ?? ''
  const [step, setStep] = useState<'request' | 'confirm'>(initialToken ? 'confirm' : 'request')
  const [email, setEmail] = useState('')
  const [token, setToken] = useState(initialToken)
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setMessage('')
    setLoading(true)
    try {
      const res = await passwordReset(email)
      setMessage(res.detail)
      setStep('confirm')
    } catch (err: any) {
      setError(err?.userMessage ?? 'No se pudo solicitar la recuperación.')
    } finally {
      setLoading(false)
    }
  }

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setMessage('')
    setLoading(true)
    try {
      const res = await passwordResetConfirm(token, password)
      setMessage(`${res.detail} Ya puedes iniciar sesión con tu nueva contraseña.`)
    } catch (err: any) {
      setError(err?.userMessage ?? 'El token es inválido o expiró.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="hmain" style={{ maxWidth: '460px', margin: '2.5rem auto', padding: '0 1rem' }}>
      <section
        aria-labelledby="reset-heading"
        style={{
          background: '#fff',
          borderRadius: '14px',
          padding: '2rem',
          boxShadow: '0 4px 12px rgba(0,0,0,0.08)',
        }}
      >
        <h1 id="reset-heading" style={{ margin: '0 0 0.5rem', color: 'var(--brand-bronze-deep, #562B05)', fontSize: '1.4rem' }}>
          Recuperar contraseña
        </h1>
        <p style={{ margin: '0 0 1.5rem', color: '#4b5563', fontSize: '0.9rem' }}>
          {step === 'request'
            ? 'Ingresa tu correo registrado para recibir un código de recuperación.'
            : 'Ingresa el código recibido y define tu nueva contraseña (mín. 10 caracteres, mayúscula, minúscula y dígito).'}
        </p>

        {message && (
          <p role="status" style={{ background: '#dcfce7', color: '#166534', padding: '0.75rem', borderRadius: '8px', marginBottom: '1rem', fontSize: '0.9rem' }}>
            {message}
          </p>
        )}
        {error && (
          <p role="alert" style={{ background: '#fee2e2', color: '#991b1b', padding: '0.75rem', borderRadius: '8px', marginBottom: '1rem', fontSize: '0.9rem' }}>
            {error}
          </p>
        )}

        {step === 'request' ? (
          <form onSubmit={handleRequest} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div>
              <label htmlFor="reset-email" style={{ display: 'block', fontWeight: 600, fontSize: '0.9rem', marginBottom: '0.35rem' }}>
                Correo electrónico
              </label>
              <input
                id="reset-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                placeholder="tucorreo@email.com"
                style={{ width: '100%', padding: '0.75rem', border: '1px solid #d1d5db', borderRadius: '8px' }}
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              style={{
                padding: '0.8rem',
                background: 'var(--brand-gold, #cfa861)',
                color: 'var(--brand-bronze-deep, #562B05)',
                border: 'none',
                borderRadius: '8px',
                fontWeight: 700,
              }}
            >
              {loading ? 'Enviando...' : 'Enviar código de recuperación'}
            </button>
            <button
              type="button"
              onClick={() => setStep('confirm')}
              style={{ background: 'none', border: 'none', color: '#92400e', fontWeight: 600, textDecoration: 'underline' }}
            >
              Ya tengo un código
            </button>
          </form>
        ) : (
          <form onSubmit={handleConfirm} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div>
              <label htmlFor="reset-token" style={{ display: 'block', fontWeight: 600, fontSize: '0.9rem', marginBottom: '0.35rem' }}>
                Código / Token
              </label>
              <input
                id="reset-token"
                type="text"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                required
                style={{ width: '100%', padding: '0.75rem', border: '1px solid #d1d5db', borderRadius: '8px' }}
              />
            </div>
            <div>
              <label htmlFor="reset-password" style={{ display: 'block', fontWeight: 600, fontSize: '0.9rem', marginBottom: '0.35rem' }}>
                Nueva contraseña
              </label>
              <div style={{ position: 'relative' }}>
                <input
                  id="reset-password"
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  style={{ width: '100%', padding: '0.75rem 3rem 0.75rem 0.75rem', border: '1px solid #d1d5db', borderRadius: '8px' }}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
                  aria-pressed={showPassword}
                  style={{ position: 'absolute', right: '10px', top: '50%', transform: 'translateY(-50%)', background: 'none', border: 'none', color: '#4b5563' }}
                >
                  {showPassword ? 'Ocultar' : 'Ver'}
                </button>
              </div>
            </div>
            <button
              type="submit"
              disabled={loading}
              style={{
                padding: '0.8rem',
                background: 'var(--brand-gold, #cfa861)',
                color: 'var(--brand-bronze-deep, #562B05)',
                border: 'none',
                borderRadius: '8px',
                fontWeight: 700,
              }}
            >
              {loading ? 'Guardando...' : 'Actualizar contraseña'}
            </button>
          </form>
        )}

        <div style={{ marginTop: '1.25rem', textAlign: 'center' }}>
          <button
            type="button"
            onClick={() => navigate('/')}
            style={{ background: 'none', border: 'none', color: '#4b5563', textDecoration: 'underline' }}
          >
            Volver al inicio
          </button>
        </div>
      </section>
    </main>
  )
}
