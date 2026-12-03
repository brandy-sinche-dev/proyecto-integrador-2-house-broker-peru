// =============================================================
// Pruebas de accesibilidad de la tabla de citas y sus alertas
// TASK-A11Y-CRM-02: semántica de tabla, aria-live y nombres de acción
// =============================================================

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import AxiosMockAdapter from 'axios-mock-adapter'
import { axe, toHaveNoViolations } from 'jest-axe'
import api from '../../services/axios'
import { AppointmentListTable } from './AppointmentListTable'

expect.extend(toHaveNoViolations)

const axeConfig = {
  runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] },
  // JSDOM no calcula contraste; se comprueba con CSS real en navegador.
  rules: { 'color-contrast': { enabled: false } },
}

const appointment = (id, status = 'PENDING') => ({
  id,
  status,
  scheduled_at: '2026-11-02T15:00:00Z',
  duration_minutes: 45,
  property: {
    id: `property-${id}`,
    title: `Propiedad ${id}`,
    address: 'Av. Larco 456, Miraflores',
  },
  client: { id: `client-${id}`, full_name: `Cliente ${id}` },
  agent: { id: 'agent-1', full_name: 'Agente Uno' },
  created_at: '2026-10-01T10:00:00Z',
  updated_at: '2026-10-01T10:00:00Z',
})

const renderTable = () => {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: Infinity }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <AppointmentListTable />
    </QueryClientProvider>,
  )
}

const replyWith = (records) => [200, {
  count: records.length,
  next: null,
  previous: null,
  results: records,
}]

describe('AppointmentListTable: accesibilidad (TASK-A11Y-CRM-02)', () => {
  let mock

  beforeEach(() => {
    mock = new AxiosMockAdapter(api)
    mock.onGet('/v1/appointments').reply(() => replyWith([
      appointment('apt-1', 'PENDING'),
      appointment('apt-2', 'CONFIRMED'),
    ]))
  })

  afterEach(() => mock.restore())

  it('supera AXE A/AA y expone una tabla con título accesible', async () => {
    const { container } = renderTable()

    expect(await screen.findByText('Cliente apt-1')).toBeInTheDocument()
    expect(screen.getByRole('table', { name: /Citas de visitas/ })).toBeInTheDocument()
    expect(await axe(container, axeConfig)).toHaveNoViolations()
  })

  it('usa scope="col" en los encabezados y scope="row" en cada fila', async () => {
    renderTable()

    await screen.findByText('Cliente apt-1')

    const columnHeaders = screen.getAllByRole('columnheader')
    expect(columnHeaders).toHaveLength(6)
    columnHeaders.forEach((header) => expect(header).toHaveAttribute('scope', 'col'))

    const rowHeaders = screen.getAllByRole('rowheader')
    expect(rowHeaders).toHaveLength(2)
    rowHeaders.forEach((header) => expect(header).toHaveAttribute('scope', 'row'))
  })

  it('da a cada botón de acción un nombre accesible con el contexto de la cita', async () => {
    renderTable()

    await screen.findByText('Cliente apt-1')

    expect(
      screen.getByRole('button', { name: 'Confirmar la cita de Cliente apt-1 en Propiedad apt-1' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Cancelar la cita de Cliente apt-1 en Propiedad apt-1' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Realizada la cita de Cliente apt-2 en Propiedad apt-2' }),
    ).toBeInTheDocument()
  })

  it('anuncia el cambio de estado en una región aria-live="polite"', async () => {
    mock.onPatch('/v1/appointments/apt-1/status').reply(() => [200, {
      id: 'apt-1',
      status: 'CONFIRMED',
      previous_status: 'PENDING',
      scheduled_at: '2026-11-02T15:00:00Z',
      previous_scheduled_at: '2026-11-02T15:00:00Z',
      reason: null,
      changed_by: 'agent-1',
      changed_at: '2026-11-01T10:00:00Z',
    }])

    const user = userEvent.setup()
    renderTable()

    await screen.findByText('Cliente apt-1')
    await user.click(
      screen.getByRole('button', { name: 'Confirmar la cita de Cliente apt-1 en Propiedad apt-1' }),
    )

    const liveRegion = await screen.findByRole('status', { name: 'Notificación' })
    expect(liveRegion).toHaveAttribute('aria-live', 'polite')
    expect(liveRegion).toHaveAttribute('aria-atomic', 'true')
    await waitFor(() =>
      expect(liveRegion).toHaveTextContent(
        'Cita de Cliente apt-1 en Propiedad apt-1 actualizada: Confirmada.',
      ),
    )
  })

  it('el diálogo de cancelación no introduce violaciones AXE', async () => {
    const user = userEvent.setup()
    const { container } = renderTable()

    await screen.findByText('Cliente apt-1')
    await user.click(
      screen.getByRole('button', { name: 'Cancelar la cita de Cliente apt-1 en Propiedad apt-1' }),
    )

    const dialog = screen.getByRole('dialog', { name: '¿Cancelar esta cita?' })
    expect(within(dialog).getByLabelText('Motivo de cancelación')).toBeInTheDocument()
    expect(await axe(container, axeConfig)).toHaveNoViolations()
  })
})
