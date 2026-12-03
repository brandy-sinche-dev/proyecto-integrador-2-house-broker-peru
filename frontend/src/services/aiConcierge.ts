import api from './axios'
import { isTestEnv } from '../utils/env'
import type { Property } from './types'

export interface RecommendedProperty {
  property: Property
  matchScore: number
  highlightReason: string
  recommendationId?: string
}

export interface AgentTransferInfo {
  name: string
  role: string
  phone: string
  email: string
  whatsappUrl: string
}

export interface ChatMessage {
  id: string
  sender: 'bot' | 'user' | 'agent' | 'system'
  text: string
  recommendations?: RecommendedProperty[]
  agentTransfer?: AgentTransferInfo
  timestamp: string
}

export interface ConciergeResponse {
  reply: string
  recommendations: RecommendedProperty[]
  agentTransfer?: AgentTransferInfo
  conversationId?: string
  conversationStatus?: string
  preferences?: Record<string, unknown>
}

const DEFAULT_AGENT: AgentTransferInfo = {
  name: 'Yohan Nato',
  role: 'Asesor Inmobiliario Senior · House Broker Perú',
  phone: '+51 908 941 175',
  email: 'yohan.nato@housebroker.pe',
  whatsappUrl:
    'https://api.whatsapp.com/send?phone=51908941175&text=Hola%20Yohan,%20te%20contacto%20desde%20el%20portal%20de%20House%20Broker%20Per%C3%BA%20para%20coordinar%20asesor%C3%ADa%20personalizada.',
}

function getGuestSessionId(): string {
  if (typeof window === 'undefined') return 'ssr-guest'
  let id = localStorage.getItem('hb_guest_session_id')
  if (!id) {
    id = `guest-${Math.random().toString(36).slice(2)}-${Date.now()}`
    localStorage.setItem('hb_guest_session_id', id)
  }
  return id
}

function normalize(str: string): string {
  return str
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
}

function wantsHumanAgent(query: string): boolean {
  const q = normalize(query)
  return (
    q.includes('asesor') ||
    q.includes('agente') ||
    q.includes('humano') ||
    q.includes('persona') ||
    q.includes('contacto') ||
    q.includes('hablar')
  )
}

export function matchPropertiesLocally(query: string, properties: Property[]): ConciergeResponse {
  const q = normalize(query)

  if (wantsHumanAgent(query)) {
    return {
      reply:
        '¡Con gusto! Te pongo en contacto directo con Yohan Nato (+51 908 941 175), nuestro asesor inmobiliario senior asignado para que coordines tu visita de inmediato:',
      recommendations: [],
      agentTransfer: DEFAULT_AGENT,
    }
  }

  const districts = [
    'miraflores', 'san isidro', 'surco', 'san borja', 'barranco', 'la molina',
    'magdalena', 'jesus maria', 'lince', 'san miguel', 'comas', 'villa el salvador',
    'pucusana', 'cieneguilla', 'lurin',
  ]
  const matchedDistrict = districts.find((d) => q.includes(d))

  let targetType: string | null = null
  if (q.includes('depa') || q.includes('departamento')) targetType = 'DEPARTAMENTO'
  else if (q.includes('casa') || q.includes('playa') || q.includes('campo')) targetType = 'CASA'
  else if (q.includes('oficina') || q.includes('corporativo')) targetType = 'OFICINA'
  else if (q.includes('terreno') || q.includes('lote') || q.includes('industrial')) targetType = 'TERRENO'

  let targetBedrooms: number | null = null
  const bedMatch = q.match(/(\d+)\s*(dorm|hab|cuarto)/)
  if (bedMatch) targetBedrooms = parseInt(bedMatch[1], 10)

  const scored = properties
    .filter((p) => p.is_active !== false)
    .map((p) => {
      let score = 50
      const addrNorm = normalize(p.address || '')
      const titleNorm = normalize(p.title || '')
      if (matchedDistrict && (addrNorm.includes(matchedDistrict) || titleNorm.includes(matchedDistrict))) score += 30
      if (targetType && p.property_type === targetType) score += 20
      if (targetBedrooms !== null && p.dormitorios === targetBedrooms) score += 15
      if (p.destacado) score += 5
      return { property: p, score }
    })

  scored.sort((a, b) => b.score - a.score)
  const top = scored.slice(0, 3).filter((item) => item.score > 60)

  if (top.length === 0) {
    if (q.includes('hola') || q.includes('buenos') || q.includes('buenas')) {
      return {
        reply:
          '¡Hola! Soy tu Concierge IA de House Broker Perú. Dime en qué distrito buscas, tu presupuesto estimado o dormitorios y te mostraré las mejores opciones.',
        recommendations: [],
      }
    }
    const featured = properties.filter((p) => p.destacado && p.is_active !== false).slice(0, 2)
    return {
      reply:
        'Aquí tienes algunas de nuestras propiedades más destacadas en Lima. Si deseas afinar la búsqueda, puedes indicarme el distrito, presupuesto o tipo de propiedad.',
      recommendations: featured.map((p, idx) => ({
        property: p,
        matchScore: 95 - idx * 4,
        highlightReason: 'Propiedad exclusiva seleccionada por House Broker Perú',
      })),
    }
  }

  const recs: RecommendedProperty[] = top.map((item, idx) => ({
    property: item.property,
    matchScore: Math.min(99, 98 - idx * 3),
    highlightReason: `Excelente coincidencia en ${item.property.address || 'Lima'} para tu búsqueda.`,
  }))

  const locationHint = matchedDistrict ? ` en ${matchedDistrict.toUpperCase()}` : ''
  return {
    reply: `He seleccionado estas ${recs.length} excelentes opciones${locationHint} que se adaptan a lo que estás buscando:`,
    recommendations: recs,
  }
}

export interface BackendRecommendationDTO {
  id: string
  recommendation_id?: string
  title: string
  price: number
  currency: 'PEN' | 'USD'
  mode: 'VENTA' | 'ALQUILER'
  property_type: 'CASA' | 'DEPARTAMENTO' | 'TERRENO' | 'OFICINA'
  district: string | null
  address: string
  bedrooms: number | null
  bathrooms: number | null
  parking_spaces: number | null
  area_total: number | null
  image_url: string | null
  match_score: number
  explanation: string
}

function mapBackendRecommendation(rec: BackendRecommendationDTO, catalog: Property[]): RecommendedProperty {
  const existing = catalog.find((p) => p.id === rec.id)
  const prop: Property = existing ?? {
    id: rec.id,
    title: rec.title,
    price: rec.price,
    moneda: rec.currency,
    mode: rec.mode,
    address: rec.address,
    property_type: rec.property_type,
    dormitorios: rec.bedrooms ?? undefined,
    banos: rec.bathrooms ?? undefined,
    estacionamientos: rec.parking_spaces ?? undefined,
    area_total: rec.area_total ?? undefined,
    link_galeria: rec.image_url ?? undefined,
    is_active: true,
    created_at: new Date().toISOString(),
  }
  return {
    property: prop,
    matchScore: rec.match_score,
    highlightReason: rec.explanation,
    recommendationId: rec.recommendation_id,
  }
}

export async function getAIPreferences(): Promise<Record<string, unknown>> {
  const { data } = await api.get<{ preferences: Record<string, unknown> }>('/v1/ai/preferences')
  return data.preferences
}

export async function updateAIPreferences(preferences: Record<string, unknown>): Promise<Record<string, unknown>> {
  const { data } = await api.patch<{ preferences: Record<string, unknown> }>('/v1/ai/preferences', preferences)
  return data.preferences
}

export async function getAIRecommendations(catalog: Property[] = []): Promise<RecommendedProperty[]> {
  try {
    const { data } = await api.get<{ results: BackendRecommendationDTO[] }>('/v1/ai/recommendations')
    return (data.results ?? []).map((r) => mapBackendRecommendation(r, catalog))
  } catch {
    return []
  }
}

export async function trackRecommendationClick(recommendationId?: string): Promise<void> {
  if (!recommendationId) return
  try {
    await api.post(`/v1/ai/recommendations/${encodeURIComponent(recommendationId)}/click`)
  } catch {
    // Telemetry should never block UX
  }
}

export async function requestAIHandoff(conversationId?: string): Promise<{ conversationId: string; summary: string }> {
  const { data } = await api.post<{ conversation: { id: string }; summary: string }>('/v1/ai/handoff', {
    conversation_id: conversationId,
    guest_session_id: getGuestSessionId(),
  })
  return { conversationId: data.conversation.id, summary: data.summary }
}

/**
 * Orquestador del Asistente IA: usa el backend Django (`/api/v1/ai/*` con `AIService`/`GeminiAdapter`)
 * cuando el entorno real está activo, con fallback local determinístico para modo mock o pruebas unitarias.
 */
export async function askConciergeAI(
  userPrompt: string,
  _history: ChatMessage[],
  properties: Property[],
  conversationId?: string,
): Promise<ConciergeResponse> {
  const isTestOrMock =
    import.meta.env.VITE_ENABLE_MOCKS === 'true' || isTestEnv()

  if (isTestOrMock) {
    return matchPropertiesLocally(userPrompt, properties)
  }

  try {
    const guestSessionId = getGuestSessionId()
    const { data } = await api.post<{
      conversation: { id: string; status: string; agent?: { full_name: string; email: string } | null }
      bot_message: { content: string } | null
      preferences: Record<string, unknown>
      recommendations: BackendRecommendationDTO[]
      mode: 'VIRTUAL' | 'HUMAN'
    }>('/v1/ai/assistant/chat', {
      message: userPrompt,
      guest_session_id: guestSessionId,
    })

    if (wantsHumanAgent(userPrompt)) {
      const handoff = await requestAIHandoff(data.conversation?.id ?? conversationId)
      return {
        reply:
          '¡Con gusto! He transferido tu conversación y preferencias a nuestro equipo de asesores. Un asesor inmobiliario continuará atendiéndote aquí mismo en breve:',
        recommendations: [],
        agentTransfer: DEFAULT_AGENT,
        conversationId: handoff.conversationId,
        conversationStatus: 'WAITING_AGENT',
        preferences: data.preferences,
      }
    }

    const mappedRecs = (data.recommendations ?? []).map((r) => mapBackendRecommendation(r, properties))
    return {
      reply:
        data.bot_message?.content ??
        'Tu mensaje fue enviado al asesor asignado en esta misma conversación.',
      recommendations: mappedRecs,
      conversationId: data.conversation?.id,
      conversationStatus: data.conversation?.status,
      preferences: data.preferences,
    }
  } catch {
    return matchPropertiesLocally(userPrompt, properties)
  }
}
