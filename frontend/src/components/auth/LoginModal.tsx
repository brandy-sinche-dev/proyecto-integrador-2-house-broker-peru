import React, { useState, useEffect, useRef } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'

interface LoginModalProps {
  isOpen: boolean
  onClose: () => void
}

export function LoginModal({ isOpen, onClose }: LoginModalProps) {
  const [mode, setMode] = useState<'login' | 'register'>('login')

  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const dialogRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLElement | null>(null)
  const emailInputRef = useRef<HTMLInputElement>(null)

  const { signIn, signUp } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const from = location.state?.from?.pathname || '/'

  useEffect(() => {
    if (isOpen) {
      triggerRef.current = document.activeElement as HTMLElement | null
      setName('')
      setPhone('')
      setEmail('')
      setPassword('')
      setError('')
      setShowPassword(false)
      setMode('login')
      setTimeout(() => {
        emailInputRef.current?.focus()
      }, 0)
    } else if (triggerRef.current) {
      triggerRef.current.focus?.()
      triggerRef.current = null
    }
  }, [isOpen])

  useEffect(() => {
    if (!isOpen) return
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        onClose()
        return
      }
      if (e.key !== 'Tab' || !dialogRef.current) return
      const focusables = Array.from(
        dialogRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      )
      if (focusables.length === 0) return
      const first = focusables[0]
      const last = focusables[focusables.length - 1]
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault()
        last.focus()
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault()
        first.focus()
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, onClose])

  if (!isOpen) return null

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      if (mode === 'login') {
        const loggedUser = await signIn(email, password)
        onClose()
        if (loggedUser.role === 'ADMINISTRADOR') {
          navigate('/admin', { replace: true })
        } else if (loggedUser.role === 'AGENTE') {
          navigate('/agente', { replace: true })
        } else {
          navigate(from, { replace: true })
        }
      } else {
        if (signUp) {
          await signUp({ full_name: name, email, password, phone })
        }
        await signIn(email, password)
        onClose()
        navigate(from, { replace: true })
      }
    } catch (err: any) {
      setError(
        err?.response?.data?.detail ??
          (mode === 'login'
            ? 'Credenciales incorrectas o error en el servidor.'
            : 'Error al registrar la cuenta.'),
      )
    } finally {
      setLoading(false)
    }
  }

  const toggleMode = (e: React.MouseEvent) => {
    e.preventDefault()
    setMode(mode === 'login' ? 'register' : 'login')
    setError('')
  }

  return (
    <div
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.6)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 9999,
        padding: '1rem',
        backdropFilter: 'blur(4px)',
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="login-modal-title"
        style={{
          background: 'white',
          borderRadius: '16px',
          width: '100%',
          maxWidth: '420px',
          position: 'relative',
          boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 10px 10px -5px rgba(0, 0, 0, 0.04)',
          overflow: 'hidden',
        }}
      >
        <button
          type="button"
          onClick={onClose}
          style={{
            position: 'absolute',
            top: '16px',
            right: '16px',
            background: 'none',
            border: 'none',
            fontSize: '24px',
            cursor: 'pointer',
            color: 'white',
            zIndex: 10,
          }}
          aria-label="Cerrar"
        >
          &times;
        </button>

        <div
          style={{
            textAlign: 'center',
            backgroundColor: 'var(--brand-bronze-deep, #562B05)',
            padding: '2rem 1rem 1.5rem 1rem',
          }}
        >
          <img
            src="/logo.png"
            alt="House Broker Logo"
            style={{ height: '60px', objectFit: 'contain', marginBottom: '0.5rem' }}
          />
          <h2
            id="login-modal-title"
            style={{
              margin: 0,
              fontSize: '1.15rem',
              color: 'var(--brand-cream, #fbf9f8)',
              fontWeight: 600,
            }}
          >
            {mode === 'login' ? '¡Bienvenido a HOUSE BROKER!' : 'Únete a HOUSE BROKER'}
          </h2>
        </div>

        <div style={{ padding: '2rem' }}>
          {error && (
            <div
              role="alert"
              style={{
                backgroundColor: '#fee2e2',
                color: '#991b1b',
                padding: '0.75rem',
                borderRadius: '8px',
                marginBottom: '1.5rem',
                fontSize: '14px',
                textAlign: 'center',
              }}
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            {mode === 'register' && (
              <>
                <div>
                  <label
                    htmlFor="login-modal-name"
                    style={{ display: 'block', marginBottom: '0.5rem', fontWeight: 600, fontSize: '14px', color: '#374151' }}
                  >
                    Nombres completos
                  </label>
                  <input
                    id="login-modal-name"
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Juan Pérez"
                    required
                    style={{
                      width: '100%',
                      padding: '0.875rem',
                      border: '1px solid #d1d5db',
                      borderRadius: '8px',
                      fontSize: '14px',
                      boxSizing: 'border-box',
                    }}
                  />
                </div>
                <div>
                  <label
                    htmlFor="login-modal-phone"
                    style={{ display: 'block', marginBottom: '0.5rem', fontWeight: 600, fontSize: '14px', color: '#374151' }}
                  >
                    Teléfono
                  </label>
                  <input
                    id="login-modal-phone"
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="999 888 777"
                    required
                    style={{
                      width: '100%',
                      padding: '0.875rem',
                      border: '1px solid #d1d5db',
                      borderRadius: '8px',
                      fontSize: '14px',
                      boxSizing: 'border-box',
                    }}
                  />
                </div>
              </>
            )}

            <div>
              <label
                htmlFor="login-modal-email"
                style={{ display: 'block', marginBottom: '0.5rem', fontWeight: 600, fontSize: '14px', color: '#374151' }}
              >
                Correo electrónico
              </label>
              <input
                ref={emailInputRef}
                id="login-modal-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="tucorreo@email.com"
                required
                style={{
                  width: '100%',
                  padding: '0.875rem',
                  border: '1px solid #d1d5db',
                  borderRadius: '8px',
                  fontSize: '14px',
                  boxSizing: 'border-box',
                }}
              />
            </div>

            <div>
              <label
                htmlFor="login-modal-password"
                style={{ display: 'block', marginBottom: '0.5rem', fontWeight: 600, fontSize: '14px', color: '#374151' }}
              >
                Contraseña
              </label>
              <div style={{ position: 'relative' }}>
                <input
                  id="login-modal-password"
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  required
                  style={{
                    width: '100%',
                    padding: '0.875rem 2.75rem 0.875rem 0.875rem',
                    border: '1px solid #d1d5db',
                    borderRadius: '8px',
                    fontSize: '14px',
                    boxSizing: 'border-box',
                  }}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
                  aria-pressed={showPassword}
                  style={{
                    position: 'absolute',
                    right: '10px',
                    top: '50%',
                    transform: 'translateY(-50%)',
                    background: 'none',
                    border: 'none',
                    cursor: 'pointer',
                    color: '#4b5563',
                    padding: '4px',
                  }}
                >
                  <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    {showPassword ? (
                      <>
                        <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"></path>
                        <line x1="1" y1="1" x2="23" y2="23"></line>
                      </>
                    ) : (
                      <>
                        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path>
                        <circle cx="12" cy="12" r="3"></circle>
                      </>
                    )}
                  </svg>
                </button>
              </div>
              {mode === 'login' && (
                <div style={{ textAlign: 'right', marginTop: '0.5rem' }}>
                  <button
                    type="button"
                    onClick={() => {
                      onClose()
                      navigate('/recuperar-contrasena')
                    }}
                    style={{
                      background: 'none',
                      border: 'none',
                      padding: 0,
                      fontSize: '12px',
                      color: '#92400e',
                      textDecoration: 'underline',
                      fontWeight: 600,
                      cursor: 'pointer',
                    }}
                  >
                    Recuperar contraseña
                  </button>
                </div>
              )}
            </div>

            <button
              type="submit"
              disabled={loading}
              style={{
                marginTop: '0.5rem',
                padding: '0.875rem',
                backgroundColor: 'var(--brand-gold, #cfa861)',
                color: 'var(--brand-bronze-deep, #562B05)',
                border: 'none',
                borderRadius: '8px',
                cursor: loading ? 'not-allowed' : 'pointer',
                fontWeight: 'bold',
                fontSize: '15px',
                opacity: loading ? 0.7 : 1,
              }}
            >
              {loading ? (mode === 'login' ? 'Ingresando...' : 'Creando cuenta...') : mode === 'login' ? 'Ingresar' : 'Crear cuenta'}
            </button>

            {mode === 'login' && (
              <button
                type="button"
                onClick={onClose}
                style={{
                  padding: '0.875rem',
                  backgroundColor: 'transparent',
                  color: '#92400e',
                  border: 'none',
                  borderRadius: '8px',
                  cursor: 'pointer',
                  fontWeight: 600,
                  fontSize: '14px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '8px',
                }}
              >
                <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
                  <circle cx="12" cy="7" r="4"></circle>
                </svg>
                Continuar como invitado
              </button>
            )}

            <div style={{ textAlign: 'center', marginTop: '0.5rem', fontSize: '13px', color: '#4b5563' }}>
              {mode === 'login' ? (
                <>
                  ¿No tienes cuenta?{' '}
                  <a href="#registro" onClick={toggleMode} style={{ color: '#92400e', fontWeight: 700 }}>
                    Regístrate aquí
                  </a>
                </>
              ) : (
                <>
                  ¿Ya tienes cuenta?{' '}
                  <a href="#login" onClick={toggleMode} style={{ color: '#92400e', fontWeight: 700 }}>
                    Inicia sesión
                  </a>
                </>
              )}
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}
