import { CircleUser, Columns3, RefreshCw, Table2, UserRoundX } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import { api } from '../../api/cliente'
import type { Area, EstadoTicket, Metricas, ServicioBreve, TicketResumen } from '../../api/tipos'
import { useSesion } from '../../auth/Sesion'
import { Aviso, Cargando, InsigniaEstado, Tarjeta } from '../../componentes/ui'
import { ESTADOS, fecha, fechaHora } from '../../utilidades'

const COLUMNAS: EstadoTicket[] = ['recibida', 'en_revision', 'en_proceso', 'concluida']
const PUNTO: Record<EstadoTicket, string> = {
  recibida: 'bg-amber-400', en_revision: 'bg-turquesa-500', en_proceso: 'bg-escom-700',
  concluida: 'bg-emerald-500', cancelada: 'bg-red-500',
}
const CONCLUIDAS_VISIBLES = 8
const ACTUALIZAR_CADA_MS = 30_000

type Vista = 'kanban' | 'tabla'

export default function Bandeja() {
  const { usuario } = useSesion()
  const esAdmin = usuario?.rol === 'administrador'
  const [tickets, setTickets] = useState<TicketResumen[] | null>(null)
  const [metricas, setMetricas] = useState<Metricas | null>(null)
  const [servicios, setServicios] = useState<ServicioBreve[]>([])
  const [areas, setAreas] = useState<Area[]>([])
  const [servicio, setServicio] = useState('')
  const [area, setArea] = useState('')
  const [soloMios, setSoloMios] = useState(false)
  const [vista, setVista] = useState<Vista>(() => (localStorage.getItem('udi.vista') as Vista) ?? 'kanban')
  const [error, setError] = useState('')
  const [actualizando, setActualizando] = useState(false)

  // El estado se actualiza solo al llegar la respuesta, así que puede llamarse desde un efecto
  const cargar = useCallback(() => {
    const params = new URLSearchParams()
    if (servicio) params.set('servicio', servicio)
    if (area) params.set('area', area)
    return Promise.all([
      api.get<TicketResumen[]>(`/tickets?${params}`),
      api.get<Metricas>('/metricas'),
    ])
      .then(([t, m]) => {
        setTickets(t)
        setMetricas(m)
        setError('')
      })
      .catch((e) => setError(e instanceof Error ? e.message : 'No se pudo cargar la bandeja'))
  }, [servicio, area])

  // Botón «Actualizar»: muestra el ícono girando mientras llega la respuesta
  const actualizar = () => {
    setActualizando(true)
    void cargar().finally(() => setActualizando(false))
  }

  useEffect(() => {
    void cargar()
    const intervalo = setInterval(cargar, ACTUALIZAR_CADA_MS)
    return () => clearInterval(intervalo)
  }, [cargar])

  useEffect(() => {
    api.get<ServicioBreve[]>('/servicios').then(setServicios).catch(() => {})
    if (esAdmin) api.get<Area[]>('/areas').then(setAreas).catch(() => {})
  }, [esAdmin])

  const cambiarVista = (v: Vista) => {
    setVista(v)
    localStorage.setItem('udi.vista', v)
  }

  const visibles = useMemo(
    () => (tickets ?? []).filter((t) => !soloMios || t.asignado?.id === usuario?.id),
    [tickets, soloMios, usuario],
  )

  const areasUsuario = usuario?.areas.map((a) => a.nombre).join(', ')

  return (
    <div className="mx-auto max-w-7xl space-y-4 p-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-escom-700">Panel de operaciones</h1>
          <p className="text-sm text-slate-500">{esAdmin ? 'Todas las áreas' : `Área: ${areasUsuario}`} · últimos 30 días</p>
        </div>
        <button onClick={actualizar} className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-escom-700">
          <RefreshCw className={`size-3.5 ${actualizando ? 'animate-spin' : ''}`} /> Actualizar
        </button>
      </div>

      {metricas && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Indicador titulo="Total de tickets" valor={metricas.total} punto="bg-escom-700" />
          <Indicador titulo="Pendientes" valor={metricas.por_estado.recibida} punto="bg-amber-400" />
          <Indicador titulo="En atención" valor={metricas.por_estado.en_revision + metricas.por_estado.en_proceso} punto="bg-turquesa-500" />
          <Indicador titulo="Resueltas hoy" valor={metricas.concluidos_hoy} punto="bg-emerald-500" />
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <Chip activo={servicio === ''} onClick={() => setServicio('')}>Todos</Chip>
        {servicios.map((s) => (
          <Chip key={s.clave} activo={servicio === s.clave} onClick={() => setServicio(s.clave)}>{s.nombre}</Chip>
        ))}
        {esAdmin && (
          <select value={area} onChange={(e) => setArea(e.target.value)} aria-label="Filtrar por área"
            className="rounded-full border-0 bg-white px-3 py-1.5 text-xs text-escom-700 ring-1 ring-escom-100">
            <option value="">Todas las áreas</option>
            {areas.map((a) => <option key={a.clave} value={a.clave}>{a.nombre}</option>)}
          </select>
        )}
        <label className="flex cursor-pointer items-center gap-1.5 rounded-full bg-white px-3 py-1.5 text-xs text-escom-700 ring-1 ring-escom-100">
          <input type="checkbox" checked={soloMios} onChange={(e) => setSoloMios(e.target.checked)} className="accent-turquesa-500" />
          Solo los míos
        </label>
        <div className="ml-auto flex rounded-full bg-white p-0.5 ring-1 ring-escom-100">
          <BotonVista activo={vista === 'kanban'} onClick={() => cambiarVista('kanban')}><Columns3 className="size-3.5" /> Tablero</BotonVista>
          <BotonVista activo={vista === 'tabla'} onClick={() => cambiarVista('tabla')}><Table2 className="size-3.5" /> Tabla</BotonVista>
        </div>
      </div>

      {error && <Aviso>{error}</Aviso>}
      {!tickets && !error && <Cargando />}
      {tickets && (vista === 'kanban' ? <Tablero tickets={visibles} miId={usuario?.id} /> : <Tabla tickets={visibles} miId={usuario?.id} />)}
    </div>
  )
}

function Indicador({ titulo, valor, punto }: { titulo: string; valor: number; punto: string }) {
  return (
    <Tarjeta className="p-4">
      <div className="flex items-center justify-between text-xs text-slate-500">
        {titulo}
        <span className={`size-2 rounded-full ${punto}`} />
      </div>
      <div className="mt-1 text-2xl font-bold text-escom-700">{valor}</div>
    </Tarjeta>
  )
}

function Chip({ activo, onClick, children }: { activo: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button onClick={onClick}
      className={`rounded-full px-3 py-1.5 text-xs font-medium ring-1 transition ${
        activo ? 'bg-escom-700 text-white ring-escom-700' : 'bg-white text-escom-700 ring-escom-100 hover:ring-turquesa-500'
      }`}>
      {children}
    </button>
  )
}

function BotonVista({ activo, onClick, children }: { activo: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button onClick={onClick}
      className={`flex items-center gap-1 rounded-full px-3 py-1 text-xs font-medium ${activo ? 'bg-turquesa-50 text-turquesa-600' : 'text-slate-500'}`}>
      {children}
    </button>
  )
}

function Asignado({ ticket, miId }: { ticket: TicketResumen; miId?: number }) {
  if (!ticket.asignado) {
    return <span className="flex items-center gap-1 text-[11px] font-medium text-amber-700"><UserRoundX className="size-3" /> Sin asignar</span>
  }
  return (
    <span className="flex items-center gap-1 truncate text-[11px] text-slate-500">
      <CircleUser className="size-3 shrink-0" /> {ticket.asignado.id === miId ? 'Tú' : ticket.asignado.nombre}
    </span>
  )
}

function Tablero({ tickets, miId }: { tickets: TicketResumen[]; miId?: number }) {
  return (
    <div className="-mx-4 flex gap-3 overflow-x-auto px-4 pb-2 lg:grid lg:grid-cols-4 lg:overflow-visible">
      {COLUMNAS.map((estado) => {
        let columna = tickets.filter((t) => t.estado === estado)
        if (estado === 'concluida') {
          columna = columna.sort((a, b) => (b.cerrado_en ?? '').localeCompare(a.cerrado_en ?? '')).slice(0, CONCLUIDAS_VISIBLES)
        }
        return (
          <section key={estado} className="w-72 shrink-0 lg:w-auto">
            <h2 className="mb-2 flex items-center gap-2 text-xs font-semibold text-slate-600">
              <span className={`size-2 rounded-full ${PUNTO[estado]}`} />
              {ESTADOS[estado].nombre}
              <span className="ml-auto rounded-full bg-white px-2 py-0.5 text-[11px] ring-1 ring-escom-100">{columna.length}</span>
            </h2>
            <div className="space-y-2">
              {columna.length === 0 && <div className="rounded-2xl border border-dashed border-escom-100 p-4 text-center text-xs text-slate-400">Sin tickets</div>}
              {columna.map((t) => (
                <Link key={t.folio} to={`/panel/tickets/${t.folio}`}
                  className="block rounded-2xl bg-white p-3 shadow-sm ring-1 ring-escom-100 transition hover:ring-turquesa-500">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-slate-500">{t.folio}</span>
                    <span className="text-[11px] text-slate-400">{fecha(t.creado_en)}</span>
                  </div>
                  <div className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-escom-700">
                    {t.servicio.nombre}
                    {t.solicitante.cuenta_verificada === false && (
                      <span className="rounded-full bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800" title="Cuenta personal: verificar identidad">
                        Cuenta personal
                      </span>
                    )}
                  </div>
                  <div className="line-clamp-2 text-xs text-slate-500">{t.descripcion}</div>
                  <div className="mt-2 flex items-center justify-between gap-2">
                    <span className="truncate text-[11px] text-slate-600">{t.solicitante.nombre}</span>
                    <Asignado ticket={t} miId={miId} />
                  </div>
                </Link>
              ))}
            </div>
          </section>
        )
      })}
    </div>
  )
}

function Tabla({ tickets, miId }: { tickets: TicketResumen[]; miId?: number }) {
  if (tickets.length === 0) return <Tarjeta className="p-8 text-center text-sm text-slate-400">No hay tickets con estos filtros.</Tarjeta>
  return (
    <Tarjeta className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-escom-100 text-xs text-slate-500">
          <tr>
            {['Folio', 'Servicio', 'Solicitante', 'Área', 'Estado', 'Atiende', 'Registro'].map((c) => (
              <th key={c} className="px-4 py-3 font-semibold">{c}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-escom-50">
          {[...tickets].reverse().map((t) => (
            <tr key={t.folio} className="hover:bg-escom-50">
              <td className="px-4 py-2.5"><Link to={`/panel/tickets/${t.folio}`} className="font-mono text-xs text-turquesa-600 hover:underline">{t.folio}</Link></td>
              <td className="px-4 py-2.5 font-medium text-escom-700">{t.servicio.nombre}</td>
              <td className="px-4 py-2.5">{t.solicitante.nombre}</td>
              <td className="px-4 py-2.5">{t.area.nombre}</td>
              <td className="px-4 py-2.5"><InsigniaEstado estado={t.estado} /></td>
              <td className="px-4 py-2.5"><Asignado ticket={t} miId={miId} /></td>
              <td className="px-4 py-2.5 whitespace-nowrap text-slate-500">{fechaHora(t.creado_en)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Tarjeta>
  )
}
