import { useSearchParams } from 'react-router-dom'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { PropertyCard } from './PropertyCard'
import { FilterSidebar } from './FilterSidebar'
import type { Filters } from './filters'
import { Pagination } from './Pagination'
import { getProperties } from '../../services/properties'
import { getAIRecommendations, trackRecommendationClick, type RecommendedProperty } from '../../services/aiConcierge'
import { getErrorMessage } from '../../services/axios'
import { formatMoney } from './money'
import type { Property } from '../../services/types'
import type { NavTarget, Section } from '../../components/Header'
import './PropertyList.css'
import { useFilterParams } from './useFilterParams'
import { useDebounce } from '../../hooks/useDebounce'
import { isTestEnv } from '../../utils/env'

interface PropertyListProps {
  mode: Section
  saved: string[]
  visits: string[]
  favoriteList?: Property[]
  onToggleSave: (property: Property) => void
  onToggleVisit: (id: string) => void
  onNavigate: (target: NavTarget) => void
  onOpen?: (id: string) => void
  onBookVisit?: (title: string, id?: string) => void // <-- Corregido para aceptar title e id opcional
}

type Status = 'loading' | 'error' | 'ready'
type Sort = 'recent' | 'price-asc' | 'price-desc' | 'area-desc'
type ViewMode = 'grid3' | 'grid2' | 'list'

const PAGE_SIZE = 6

const SEARCH_DEBOUNCE_MS = 300

const TITLES: Record<Section, string> = {
  inicio: 'Propiedades en Perú',
  propiedades: 'Propiedades en Perú',
  guardados: 'Mis guardados',
  visitas: 'Mis visitas',
}

const SORT_OPTIONS: { value: Sort; label: string }[] = [
  { value: 'recent', label: 'Más recientes' },
  { value: 'price-asc', label: 'Menor precio' },
  { value: 'price-desc', label: 'Mayor precio' },
  { value: 'area-desc', label: 'Mayor área' },
]

const METRAJE_LABEL: Record<Filters['metraje'], string> = {
  '': '',
  small: 'Hasta 80 m²',
  mid: '80–150 m²',
  large: 'Más de 150 m²',
}

const VIEW_MODES: { value: ViewMode; label: string; path: string }[] = [
  { value: 'grid3', label: 'Cuadrícula 3 columnas', path: 'M2 2h4v4H2zM8 2h4v4H8zM14 2h4v4h-4zM2 8h4v4H2zM8 8h4v4H8zM14 8h4v4h-4z' },
  { value: 'grid2', label: 'Cuadrícula 2 columnas', path: 'M2 2h7v4H2zM11 2h7v4h-7zM2 8h7v4H2zM11 8h7v4h-7z' },
  { value: 'list', label: 'Lista', path: 'M2 3h16v3H2zM2 9h16v3H2zM2 15h16v3H2z' },
]

const areaOf = (p: Property) => p.area_construida ?? p.area_total ?? 0

function IconSearch() {
  return (
    <svg className="hsearch__icon" viewBox="0 0 16 16" aria-hidden="true">
      <circle cx="7" cy="7" r="5" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="m11 11 3.2 3.2" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  )
}

function IconCalendar() {
  return (
    <svg viewBox="0 0 18 18" aria-hidden="true">
      <path d="M2.5 4.5h13v11h-13zM2.5 8h13M6 2.5V6M12 2.5V6" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function PropertyList({
  mode,
  saved,
  visits,
  favoriteList = [],
  onToggleSave,
  onToggleVisit,
  onNavigate,
  onOpen,
  onBookVisit,
}: PropertyListProps) {
  const [status, setStatus] = useState<Status>('loading')
  const [error, setError] = useState<string | null>(null)
  const [properties, setProperties] = useState<Property[]>([])
  const [sort, setSort] = useState<Sort>('recent')
  const [view, setView] = useState<ViewMode>('grid3')
  const [page, setPage] = useState(1)
  const [recommended, setRecommended] = useState<RecommendedProperty[]>([])

  const source = mode === 'guardados' && favoriteList.length > 0 ? favoriteList : properties

  const [searchParams] = useSearchParams()
  const currentMoneda = searchParams.get('moneda') || ''
  const bounds = { min: 0, max: 1000000 }

  const {
    filters,
    query: urlQuery,
    setQuery: setUrlQuery,
    applyFilters,
    clearFilters: clearUrlFilters,
  } = useFilterParams(bounds)

  const [query, setQuery] = useState(urlQuery)
  const debouncedQuery = useDebounce(query, SEARCH_DEBOUNCE_MS)
  const publishedQuery = useRef(urlQuery)

  const fetchData = useCallback(() => {
    const isTest = isTestEnv()
    getProperties(isTest ? undefined : { limit: 100 })
      .then((data) => {
        const active = data.filter((p) => p.is_active)
        setProperties(active)
        setStatus('ready')
        if (!isTest) {
          getAIRecommendations(active)
            .then((recs) => setRecommended(recs))
            .catch(() => {})
        }
      })
      .catch((err) => {
        setError(getErrorMessage(err, 'No se pudieron cargar las propiedades.'))
        setStatus('error')
      })
  }, [])

  useEffect(() => {
    fetchData()
  }, [fetchData])

  useEffect(() => {
    if (urlQuery === publishedQuery.current) return
    publishedQuery.current = urlQuery
    setQuery(urlQuery)
  }, [urlQuery])

  useEffect(() => {
    if (query !== debouncedQuery) return
    if (debouncedQuery === publishedQuery.current) return
    publishedQuery.current = debouncedQuery
    setUrlQuery(debouncedQuery)
  }, [query, debouncedQuery, setUrlQuery])

  const reload = () => {
    setStatus('loading')
    setError(null)
    fetchData()
  }

  const clearSearch = () => {
    setQuery('')
    setUrlQuery('')
  }

  const clearFilters = () => {
    clearSearch()
    clearUrlFilters()
  }

  const filtered = useMemo(() => {
    const q = urlQuery.trim().toLowerCase()
    const list = source.filter((p) => {
      if (currentMoneda && (p.moneda || 'PEN') !== currentMoneda) return false
      if (mode === 'guardados' && !saved.includes(p.id)) return false
      if (mode === 'visitas' && !visits.includes(p.id)) return false
      if (filters.operacion && p.mode !== filters.operacion) return false
      if (p.price < filters.priceMin || p.price > filters.priceMax) return false
      if (filters.metraje) {
        const a = areaOf(p)
        if (filters.metraje === 'small' && a > 80) return false
        if (filters.metraje === 'mid' && (a <= 80 || a > 150)) return false
        if (filters.metraje === 'large' && a <= 150) return false
      }
      if (filters.habitaciones != null && (p.dormitorios ?? 0) < filters.habitaciones) return false
      if (filters.negociable && !p.negociable) return false
      if (filters.destacado && !p.destacado) return false
      if (filters.cochera && !(p.estacionamientos && p.estacionamientos > 0)) return false
      if (q && !`${p.title} ${p.address} ${p.property_type}`.toLowerCase().includes(q)) return false
      return true
    })
    const sorted = [...list]
    if (sort === 'price-asc') sorted.sort((a, b) => a.price - b.price)
    else if (sort === 'price-desc') sorted.sort((a, b) => b.price - a.price)
    else if (sort === 'area-desc') sorted.sort((a, b) => areaOf(b) - areaOf(a))
    else sorted.sort((a, b) => (a.created_at < b.created_at ? 1 : -1))
    return sorted
  }, [source, urlQuery, sort, mode, saved, visits, filters, currentMoneda])

  const resetKey = `${mode}\u0000${urlQuery}\u0000${sort}\u0000${JSON.stringify(filters)}`
  const [prevResetKey, setPrevResetKey] = useState(resetKey)
  if (prevResetKey !== resetKey) {
    setPrevResetKey(resetKey)
    setPage(1)
  }

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const currentPage = Math.min(page, totalPages)
  const paginated = filtered.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE)

  const chips: { key: string; label: string; onRemove: () => void }[] = []
  if (mode !== 'inicio')
    chips.push({ key: 'mode', label: mode === 'guardados' ? 'Solo guardados' : 'Solo mis visitas', onRemove: () => onNavigate('inicio') })
  if (urlQuery.trim()) chips.push({ key: 'q', label: `“${urlQuery.trim()}”`, onRemove: clearSearch })
  if (filters.operacion)
    chips.push({
      key: 'op',
      label: filters.operacion === 'VENTA' ? 'Venta' : 'Alquiler',
      onRemove: () => applyFilters({ ...filters, operacion: '' }),
    })
  if (filters.priceMin !== bounds.min || filters.priceMax !== bounds.max)
    chips.push({
      key: 'price',
      label: `${formatMoney(filters.priceMin)} – ${formatMoney(filters.priceMax)}`,
      onRemove: () => applyFilters({ ...filters, priceMin: bounds.min, priceMax: bounds.max }),
    })
  if (filters.metraje)
    chips.push({ key: 'm2', label: METRAJE_LABEL[filters.metraje], onRemove: () => applyFilters({ ...filters, metraje: '' }) })
  if (filters.habitaciones != null)
    chips.push({
      key: 'rooms',
      label: `${filters.habitaciones}+ habitaciones`,
      onRemove: () => applyFilters({ ...filters, habitaciones: null }),
    })
  if (filters.negociable) chips.push({ key: 'neg', label: 'Negociable', onRemove: () => applyFilters({ ...filters, negociable: false }) })
  if (filters.destacado) chips.push({ key: 'dest', label: 'Destacado', onRemove: () => applyFilters({ ...filters, destacado: false }) })
  if (filters.cochera) chips.push({ key: 'coch', label: 'Con cochera', onRemove: () => applyFilters({ ...filters, cochera: false }) })

  const hasFilters = chips.length > 0

  const emptyTitle =
    mode === 'guardados' ? 'Aún no guardaste propiedades' : mode === 'visitas' ? 'No tienes visitas agendadas' : hasFilters ? 'Sin resultados' : 'Sin propiedades disponibles'
  const emptySub =
    mode === 'guardados'
      ? 'Toca el corazón de un inmueble para verlo aquí.'
      : mode === 'visitas'
        ? 'Agenda una visita desde cualquier ficha y aparecerá aquí.'
        : hasFilters
          ? 'Ajusta los filtros o intenta otra búsqueda.'
          : 'Vuelve pronto, estamos actualizando el catálogo.'

  return (
    <>
      <section className="hsearch" aria-label="Búsqueda de propiedades">
        <div className="hsearch__inner">
          <form className="hsearch__row" onSubmit={(e) => e.preventDefault()} role="search">
            <div className="hsearch__bar">
              <IconSearch />
              <input
                type="search"
                className="hsearch__input"
                aria-label="Buscar propiedades"
                placeholder="San Isidro & Miraflores, Lima"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <button type="submit" className="hsearch__submit">
                Buscar
              </button>
            </div>

            <div className="hsearch__actions">
              <button type="button" className="hsearch__saved" onClick={() => onNavigate('visitas')}>
                <IconCalendar />
                <span>Visitas</span>
                <span className="hsearch__badge">{visits.length}</span>
              </button>
              
            </div>
          </form>

          <div className="hsearch__chips">
            {chips.map((c) => (
              <span key={c.key} className="hsearch__chip">
                {c.label}
                <button type="button" className="hsearch__chip-x" onClick={c.onRemove} aria-label={`Quitar filtro ${c.label}`}>
                  <svg viewBox="0 0 10 10" aria-hidden="true">
                    <path d="m2 2 6 6M8 2 2 8" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
                  </svg>
                </button>
              </span>
            ))}
            {hasFilters && (
              <button type="button" className="hsearch__clear" onClick={clearFilters}>
                Limpiar
              </button>
            )}
          </div>
        </div>
      </section>

      <main className="hmain">
        {status === 'loading' && (
          <div className="hprops__grid hprops__grid--skeleton" aria-hidden="true">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="hprops__skeleton" />
            ))}
          </div>
        )}

        {status === 'error' && (
          <div className="hprops__state">
            <span className="hprops__state-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24">
                <path d="M12 3 2 20h20L12 3Zm0 6v5m0 3v.5" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </span>
            <p className="hprops__state-title">Ups, algo salió mal</p>
            <p className="hprops__state-sub">{error}</p>
            <div className="hprops__state-actions">
              <button type="button" className="hprops__retry" onClick={reload}>
                Reintentar
              </button>
            </div>
          </div>
        )}

        {status === 'ready' && (
          <>
            <div className="hprops__control">
              <div className="hprops__heading">
                <span className="hprops__accent" aria-hidden="true" />
                <div>
                  <h1 className="hprops__title">{TITLES[mode]}</h1>
                  <p className="hprops__subtitle" aria-live="polite" aria-atomic="true">
                    {filtered.length} {filtered.length === 1 ? 'propiedad encontrada' : 'propiedades encontradas'}
                  </p>
                </div>
              </div>

              <div className="hprops__controls">
                <label className="hprops__sort">
                  <svg viewBox="0 0 14 10" aria-hidden="true">
                    <path d="M1 1.5h12M3 5h8M5 8.5h4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
                  </svg>
                  <span className="hprops__sort-label">Ordenar por</span>
                  <select
                    className="hprops__sort-select"
                    aria-label="Ordenar propiedades"
                    value={sort}
                    onChange={(e) => setSort(e.target.value as Sort)}
                  >
                    {SORT_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                </label>

                <div className="hprops__views" role="group" aria-label="Vista">
                  {VIEW_MODES.map((v) => (
                    <button
                      key={v.value}
                      type="button"
                      className={`hprops__view ${view === v.value ? 'is-active' : ''}`}
                      aria-pressed={view === v.value}
                      aria-label={v.label}
                      onClick={() => setView(v.value)}
                    >
                      <svg viewBox="0 0 20 20" aria-hidden="true">
                        <path d={v.path} fill="currentColor" />
                      </svg>
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="hprops__layout">
              <FilterSidebar
                filters={filters}
                bounds={bounds}
                currency="S/."
                onApply={applyFilters}
                onClear={clearUrlFilters}
              />

              <div className="hprops__results">
                {filtered.length === 0 ? (
                  <div className="hprops__state">
                    <span className="hprops__state-icon" aria-hidden="true">
                      <svg viewBox="0 0 24 24">
                        <path d="M4 10.5 12 4l8 6.5V20a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1v-9.5Z" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
                        <path d="M9.5 21v-6h5v6" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
                      </svg>
                    </span>
                    <p className="hprops__state-title">{emptyTitle}</p>
                    <p className="hprops__state-sub">{emptySub}</p>
                    <div className="hprops__state-actions">
                      {hasFilters ? (
                        <button type="button" className="hprops__retry" onClick={clearFilters}>
                          Limpiar filtros
                        </button>
                      ) : (
                        <button type="button" className="hprops__retry" onClick={() => onNavigate('inicio')}>
                          Ver propiedades
                        </button>
                      )}
                    </div>
                  </div>
                ) : (
                  <>
                    {mode === 'propiedades' && recommended.length > 0 && !hasFilters && (
                      <section
                        aria-label="Propiedades recomendadas para ti por la IA"
                        style={{
                          marginBottom: '1.5rem',
                          padding: '1rem 1.25rem',
                          background: '#fffaf0',
                          border: '1px solid #e9c484',
                          borderRadius: '12px',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
                          <h2 style={{ margin: 0, fontSize: '1rem', color: '#562B05', fontWeight: 700 }}>
                            Recomendadas para ti (Match IA)
                          </h2>
                          <span style={{ fontSize: '0.78rem', color: '#4b4338' }}>Basado en tus preferencias</span>
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.75rem' }}>
                          {recommended.map((rec) => (
                            <article
                              key={rec.property.id}
                              style={{
                                background: '#fff',
                                border: '1px solid #e5e7eb',
                                borderRadius: '10px',
                                padding: '0.85rem',
                                display: 'flex',
                                flexDirection: 'column',
                                gap: '0.4rem',
                              }}
                            >
                              <span
                                aria-label={`Coincidencia del ${rec.matchScore}% según tus preferencias`}
                                style={{
                                  alignSelf: 'flex-start',
                                  background: '#562B05',
                                  color: '#ffdea7',
                                  fontSize: '0.72rem',
                                  fontWeight: 700,
                                  padding: '2px 8px',
                                  borderRadius: '999px',
                                }}
                              >
                                {rec.matchScore}% MATCH AI
                              </span>
                              <strong style={{ fontSize: '0.9rem', color: '#1b1c1c' }}>{rec.property.title}</strong>
                              <span style={{ fontSize: '0.8rem', color: '#4b4338' }}>{rec.highlightReason}</span>
                              <button
                                type="button"
                                onClick={() => {
                                  trackRecommendationClick(rec.recommendationId)
                                  onOpen?.(rec.property.id)
                                }}
                                style={{
                                  marginTop: 'auto',
                                  padding: '0.4rem 0.75rem',
                                  background: '#e9c484',
                                  color: '#562B05',
                                  border: 'none',
                                  borderRadius: '6px',
                                  fontWeight: 700,
                                  fontSize: '0.8rem',
                                }}
                              >
                                Ver detalle
                              </button>
                            </article>
                          ))}
                        </div>
                      </section>
                    )}

                    <div className={`hprops__grid hprops__grid--${view}`}>
                      {paginated.map((p) => (
                        <PropertyCard
                          key={p.id}
                          property={p}
                          saved={saved.includes(p.id)}
                          visit={visits.includes(p.id)}
                          onToggleSave={onToggleSave}
                          onToggleVisit={onToggleVisit}
                          onOpen={onOpen}
                          onBookVisit={onBookVisit}
                        />
                      ))}
                    </div>
                    <Pagination
                      page={currentPage}
                      totalPages={totalPages}
                      total={filtered.length}
                      pageSize={PAGE_SIZE}
                      onChange={setPage}
                    />
                  </>
                )}
              </div>
            </div>
          </>
        )}
      </main>

    </>
  )
}
